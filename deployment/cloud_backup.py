"""Snapshot the configured PostgreSQL database and optionally restore in an isolated container.
Run with backend/.venv/bin/python; credentials are passed through process environments.
"""
import argparse,json,os,secrets,subprocess,uuid
from pathlib import Path
from dotenv import dotenv_values
from sqlalchemy import create_engine,text
from sqlalchemy.engine import make_url


def command(args,**kwargs):
    result=subprocess.run(args,stderr=subprocess.PIPE,**kwargs)
    if result.returncode:raise RuntimeError('Backup/restore command failed; credentials and database contents were not printed.')
    return result


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--env-file',default='backend/.env');parser.add_argument('--output',required=True);parser.add_argument('--restore-check',action='store_true');args=parser.parse_args()
    values=dotenv_values(args.env_file);url=make_url(values['DATABASE_URL']).set(drivername='postgresql+psycopg')
    engine=create_engine(url,connect_args={'connect_timeout':15})
    try:
        with engine.connect() as connection:major=int(connection.execute(text('SHOW server_version_num')).scalar())//10000
    finally:engine.dispose()
    if not 12<=major<=99:raise RuntimeError('Unsupported PostgreSQL version.')
    image=f'postgres:{major}';environment=os.environ.copy()
    environment.update(PGHOST=url.host or 'localhost',PGPORT=str(url.port or 5432),PGUSER=url.username or '',PGPASSWORD=url.password or '',PGDATABASE=url.database or '',PGSSLMODE=url.query.get('sslmode','require'))
    os.umask(0o077);out=Path(args.output);out.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    source=['docker','run','--rm']
    for key in ['PGHOST','PGPORT','PGUSER','PGPASSWORD','PGDATABASE','PGSSLMODE']:source+=['--env',key]
    try:
        with out.open('xb') as archive:command(source+[image,'pg_dump','--format=custom'],env=environment,stdout=archive)
    except Exception:
        # Keep a partial archive for diagnosis, but never label it successful.
        raise RuntimeError('Cloud backup did not complete. Any partial output must not be used as a verified backup.') from None
    print('Private cloud database archive created:',out)
    if not args.restore_check:return
    name='fieldmrv-restore-'+uuid.uuid4().hex[:12];started=False
    target_env=os.environ.copy();target_env['POSTGRES_PASSWORD']=secrets.token_urlsafe(32)
    try:
        command(['docker','run','-d','--rm','--name',name,'--env','POSTGRES_PASSWORD',image],env=target_env,stdout=subprocess.PIPE);started=True
        command(['docker','exec',name,'sh','-c','for attempt in $(seq 1 30); do pg_isready -h 127.0.0.1 -U postgres >/dev/null 2>&1 && exit 0; sleep 1; done; exit 1'],stdout=subprocess.PIPE)
        with out.open('rb') as archive:command(['docker','exec','-i',name,'pg_restore','--no-owner','--no-acl','-U','postgres','-d','postgres','--exit-on-error'],stdin=archive,stdout=subprocess.PIPE)
        sql="SELECT json_build_object('activities',(SELECT count(*) FROM activities),'photos',(SELECT count(*) FROM photos),'migration',(SELECT version_num FROM alembic_version),'bad_photo_hashes',(SELECT count(*) FROM photos WHERE sha256 IS NOT NULL AND encode(digest(decode(split_part(storage_key,'|',2),'base64'),'sha256'),'hex')<>sha256));"
        result=command(['docker','exec',name,'psql','-U','postgres','-d','postgres','-Atqc',sql],stdout=subprocess.PIPE)
        report=json.loads(result.stdout)
        if report['bad_photo_hashes']:raise RuntimeError('Restored photo hashes do not match.')
        print('Isolated cloud restore rehearsal passed:',json.dumps(report))
    finally:
        if started:command(['docker','stop',name],stdout=subprocess.PIPE)


if __name__=='__main__':
    try:main()
    except Exception as error:raise SystemExit('Backup failed ('+type(error).__name__+'). Source database was not modified; verify archive status before use.') from None
