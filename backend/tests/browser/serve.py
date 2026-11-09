import json, tempfile, uuid, os, hashlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from app import create_app
from app.extensions import db
from app.models import User, Project, Site, PasswordReset, Invitation
from test_api import geotagged_photo
folder=Path(tempfile.mkdtemp(prefix='fieldmrv-mobile-'))
artifacts=Path(os.getenv('FIELD_MRV_TEST_DIR','/tmp/fieldmrv-browser')); artifacts.mkdir(parents=True,exist_ok=True)
app=create_app({'SQLALCHEMY_DATABASE_URI':'sqlite:///'+str(folder/'ui.sqlite'),'SECRET_KEY':'isolated-test-session','TEMPLATES_AUTO_RELOAD':True,'AUTH_RATE_LIMIT_ENABLED':False,'PUBLIC_BASE_URL':'http://127.0.0.1:5063', 'INVITATION_MAIL_SENDER':lambda *_:None, 'MAIL_SENDER':lambda *_:None})
# Only this isolated synthetic fixture can replace the provider; never production.
if os.getenv('FIELD_MRV_MOCK_AI', 'false').lower() == 'true':
    from app import ai_reviewer
    app.config.update(AI_REVIEW_ENABLED=True, OPENAI_API_KEY='mock-provider-not-a-real-key')
    def mock_ai(model, content, refs):
        return {'summary': 'Mock AI review: one quantity check suggested.', 'findings': [
            {'message': 'Confirm the production quantity.', 'explanation': 'A human should check the supporting batch record.',
             'severity': 'warning', 'evidence_refs': ['field:quantity_kg']}]}, 'resp_browser_mock'
    ai_reviewer.call_openai = mock_ai
with app.app_context():
    db.create_all(); app.test_cli_runner().invoke(args=['seed'])
    manager=db.session.query(User).filter_by(username='projectmanager1').one(); worker=db.session.query(User).filter_by(username='farmer1').one()
    project=db.session.query(Project).filter_by(name='Demo Biochar Project').one(); site=db.session.query(Site).filter_by(project_id=project.id).first()
    site.latitude=40; site.longitude=-70; db.session.commit()
    c=app.test_client()
    with c.session_transaction() as session: session['user_id']=str(worker.id); session['csrf_token']='test'
    body={'project_id':str(project.id),'site_id':str(site.id),'data':{'production_date':'2026-10-01','feedstock':'Test crop','method':'Test kiln','quantity_kg':12},'captured_at':'2026-10-01T12:00:00Z','photos':[geotagged_photo('production'),geotagged_photo('finished_biochar',color='blue')]}
    aid=str(uuid.uuid4()); r=c.put('/activities/'+aid,json=body,headers={'X-CSRF-Token':'test'}); assert r.status_code==201,r.json
    with c.session_transaction() as session: session['user_id']=str(manager.id); session['csrf_token']='test'
    r=c.patch('/activities/'+aid+'/review',json={'revision':0,'status':'rejected','note':'Please update the production quantity and replace the first photo.'},headers={'X-CSRF-Token':'test'}); assert r.status_code==200,r.json
    # Synthetic-only links let browser checks inspect both account forms without mail.
    reset_token='synthetic-ui-reset';invite_token='synthetic-ui-invitation'
    admin=db.session.query(User).filter_by(username='admin1').one()
    db.session.add(PasswordReset(user_id=worker.id,token_hash=hashlib.sha256(reset_token.encode()).hexdigest(),expires_at=datetime.now(timezone.utc)+timedelta(hours=1)))
    db.session.add(Invitation(email='synthetic-ui@example.test',role='field_worker',project_ids=[str(project.id)],created_by=admin.id,token_hash=hashlib.sha256(invite_token.encode()).hexdigest(),expires_at=datetime.now(timezone.utc)+timedelta(days=1)))
    db.session.commit()
    (artifacts/'fixture.json').write_text(json.dumps({'activity':aid,'project':str(project.id),'site':str(site.id),'reset_path':'/reset-password/'+reset_token,'signup_path':'/signup/'+invite_token}))
    import base64
    for name,color in [('red.jpg','red'),('green.JPG','green'),('blue.jpeg','blue')]:
        (artifacts/name).write_bytes(base64.b64decode(geotagged_photo('production',color=color)['base64']))
(artifacts/'large.jpg').write_bytes((artifacts/'red.jpg').read_bytes()+b'padding'*90000)
app.run(host='127.0.0.1',port=5063,use_reloader=False)
