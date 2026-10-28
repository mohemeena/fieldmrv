"""Private PostgreSQL archive plus optional restore rehearsal in a disposable database."""
import argparse,json,os,subprocess,uuid
from pathlib import Path


def checked(command,**kwargs):
    result=subprocess.run(command,stderr=subprocess.PIPE,**kwargs)
    if result.returncode:raise RuntimeError('Database maintenance command failed with exit code '+str(result.returncode)+'. No credentials or database contents are printed.')
    return result


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--compose',default='deployment/compose.yml');parser.add_argument('--env-file',default='deployment/pilot.env')
    parser.add_argument('--output',required=True);parser.add_argument('--restore-check',action='store_true');args=parser.parse_args()
    os.umask(0o077);out=Path(args.output);out.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    prefix=['docker','compose','--env-file',args.env_file,'-f',args.compose,'exec','-T','db']
    with out.open('xb') as archive:checked(prefix+['pg_dump','-U','fieldmrv','-d','fieldmrv','-Fc'],stdout=archive)
    print('Private database archive created:',out)
    if not args.restore_check:return
    name='restore_check_'+uuid.uuid4().hex;created=False
    try:
        checked(prefix+['createdb','-U','fieldmrv',name],stdout=subprocess.PIPE);created=True
        with out.open('rb') as archive:checked(prefix+['pg_restore','-U','fieldmrv','-d',name,'--exit-on-error'],stdin=archive,stdout=subprocess.PIPE)
        sql="SELECT json_build_object('activities',(SELECT count(*) FROM activities),'photos',(SELECT count(*) FROM photos),'drafts',(SELECT count(*) FROM drafts),'migration',(SELECT version_num FROM alembic_version),'bad_photo_hashes',(SELECT count(*) FROM photos WHERE sha256 IS NOT NULL AND encode(digest(decode(split_part(storage_key,'|',2),'base64'),'sha256'),'hex')<>sha256));"
        result=checked(prefix+['psql','-U','fieldmrv','-d',name,'-Atqc',sql],stdout=subprocess.PIPE)
        report=json.loads(result.stdout)
        if report['bad_photo_hashes']:raise RuntimeError('Restored evidence checksum verification failed.')
        print('Restore rehearsal passed:',json.dumps(report))
    finally:
        if created:checked(prefix+['dropdb','-U','fieldmrv','--force',name],stdout=subprocess.PIPE)


if __name__=='__main__':main()
