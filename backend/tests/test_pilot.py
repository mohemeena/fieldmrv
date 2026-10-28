"""Pilot reliability tests; all mail is mocked and image fixtures are real files."""
import base64,hashlib,re,uuid
from datetime import datetime,timedelta,timezone
from urllib.parse import urlsplit
import pytest
from flask import current_app
from test_api import client,login,setup_project,submit,photos,geotagged_photo
from app.extensions import db
from app.models import Activity,Photo,ReviewFlag,UploadSession,UploadChunk,User,Notification,PasswordReset,RateBucket,EmailOutbox


def stage(client,pid,photo,headers):
    raw=base64.b64decode(photo['base64']);uid=str(uuid.uuid4())
    meta={'id':uid,'project_id':pid,'category':photo['category'],'content_type':photo['content_type'],'sha256':hashlib.sha256(raw).hexdigest(),'total_bytes':len(raw)}
    result=client.post('/uploads',json=meta,headers=headers);assert result.status_code==201,result.json
    for offset in range(0,len(raw),262144):
        result=client.put(f'/uploads/{uid}/chunks?offset={offset}',data=raw[offset:offset+262144],headers={**headers,'Content-Type':'application/octet-stream'})
        assert result.status_code==200,result.json
    assert client.post(f'/uploads/{uid}/complete',headers=headers).status_code==200
    return uid,raw,meta


def test_resumable_upload_retry_scope_and_finalization(client):
    p,s=setup_project(client);_,body,headers=submit(client,p,s)
    # A real multi-chunk JPG: the source bytes remain unchanged after staging.
    photo=geotagged_photo('production');raw=base64.b64decode(photo['base64'])+b'padding'*90000
    photo['base64']=base64.b64encode(raw).decode();uid=str(uuid.uuid4())
    meta={'id':uid,'project_id':p['id'],'category':'production','content_type':'image/jpeg','sha256':hashlib.sha256(raw).hexdigest(),'total_bytes':len(raw)}
    assert client.post('/uploads',json=meta,headers=headers).status_code==201
    chunk=raw[:262144]
    first=client.put(f'/uploads/{uid}/chunks?offset=0',data=chunk,headers=headers)
    assert first.status_code==200 and first.json['received_bytes']==262144
    assert client.put(f'/uploads/{uid}/chunks?offset=0',data=chunk,headers=headers).status_code==200
    assert client.put(f'/uploads/{uid}/chunks?offset=0',data=b'different',headers=headers).status_code==409
    assert client.post(f'/uploads/{uid}/complete',headers=headers).status_code==409
    assert client.post('/uploads',json=meta,headers=headers).json['received_bytes']==262144
    for offset in range(262144,len(raw),262144):
        assert client.put(f'/uploads/{uid}/chunks?offset={offset}',data=raw[offset:offset+262144],headers=headers).status_code==200
    assert client.post(f'/uploads/{uid}/complete',headers=headers).status_code==200
    second,_,_=stage(client,p['id'],geotagged_photo('finished_biochar',color='blue'),headers)
    body['photos']=[{'upload_id':uid,'category':'production'},{'upload_id':second,'category':'finished_biochar'}]
    aid=str(uuid.uuid4());response=client.put(f'/activities/{aid}',json=body,headers=headers)
    assert response.status_code==201,response.json
    assert client.get(response.json['photos'][0]['url']).data==raw
    assert db.session.query(UploadChunk).count()==0
    assert client.put(f'/activities/{aid}',json=body,headers=headers).status_code==200
    assert client.put(f'/activities/{uuid.uuid4()}',json=body,headers=headers).status_code==400
    login(client,'other');assert client.get(f'/uploads/{uid}').status_code==403


def test_upload_checksum_offsets_size_expiry_and_csrf(client):
    p,s=setup_project(client);headers=login(client,'farmer');photo=photos()[0];raw=base64.b64decode(photo['base64']);uid=str(uuid.uuid4())
    meta={'id':uid,'project_id':p['id'],'category':'production','content_type':'image/png','sha256':'0'*64,'total_bytes':len(raw)}
    assert client.post('/uploads',json=meta).status_code==403
    assert client.post('/uploads',json=meta,headers=headers).status_code==201
    assert client.put(f'/uploads/{uid}/chunks?offset=1',data=raw,headers=headers).status_code==409
    assert client.put(f'/uploads/{uid}/chunks?offset=0',data=b'a'*262145,headers=headers).status_code==413
    assert client.put(f'/uploads/{uid}/chunks?offset=0',data=raw,headers=headers).status_code==200
    assert client.post(f'/uploads/{uid}/complete',headers=headers).status_code==400
    row=db.session.get(UploadSession,uuid.UUID(uid));row.expires_at=datetime.now(timezone.utc)-timedelta(seconds=1);db.session.commit()
    assert client.get(f'/uploads/{uid}').status_code==410
    result=current_app.test_cli_runner().invoke(args=['uploads','cleanup']);assert result.exit_code==0,result.output
    assert db.session.get(UploadSession,uuid.UUID(uid)) is None and db.session.query(UploadChunk).count()==0


def test_cross_report_duplicates_allow_correction_lineage(client):
    p,s=setup_project(client);aid,body,headers=submit(client,p,s)
    repeated=client.put(f'/activities/{uuid.uuid4()}',json=body,headers=headers)
    assert repeated.status_code==201
    assert any(f['rule_code']=='QUALITY_REUSED_PHOTO' for f in repeated.json['flags'])
    # A clean project with one original: unchanged evidence is legitimate in its correction.
    p2,s2=setup_project(client);old,other,headers=submit(client,p2,s2)
    revision=client.get(f'/activities/{old}').json['review_revision'];other.update(correction_of=old,correction_revision=revision)
    corrected=client.put(f'/activities/{uuid.uuid4()}',json=other,headers=headers)
    assert corrected.status_code==201
    assert not any(f['rule_code']=='QUALITY_REUSED_PHOTO' for f in corrected.json['flags'])


def test_field_limits_units_and_actual_image_decoding(client):
    p,s=setup_project(client);headers=login(client)
    config={'field_rules':{'quantity_kg':{'min':5,'max':100,'unit':'kg','help':'Weigh the finished batch'},'feedstock':{'max_length':20}}}
    response=client.patch(f"/projects/{p['id']}/configuration",json=config,headers=headers)
    assert response.status_code==200
    assert next(f for f in response.json['requirements']['fields'] if f['key']=='quantity_kg')['max']==100
    _,body,headers=submit(client,p,s);body['data']['quantity_kg']=101
    assert client.put(f'/activities/{uuid.uuid4()}',json=body,headers=headers).status_code==400
    body['data']['quantity_kg']=50;body['photos'][0]['base64']=base64.b64encode(b'\x89PNG\r\n\x1a\n'+b'broken').decode()
    assert client.put(f'/activities/{uuid.uuid4()}',json=body,headers=headers).status_code==400
    headers=login(client)
    assert client.patch(f"/projects/{p['id']}/configuration",json={'field_rules':{'quantity_kg':{'min':100,'max':5}}},headers=headers).status_code==400


def test_exif_timestamp_mismatch_is_a_review_flag(client):
    from PIL import Image,TiffImagePlugin
    from io import BytesIO
    p,s=setup_project(client);_,body,headers=submit(client,p,s)
    exif=Image.Exif();exif[0x8769]={0x9003:'2024:01:01 10:00:00',0x9011:'+00:00'}
    out=BytesIO();Image.new('RGB',(2,2),'green').save(out,format='JPEG',exif=exif)
    body['photos'][0]={'category':'production','content_type':'image/jpeg','base64':base64.b64encode(out.getvalue()).decode()}
    result=client.put(f'/activities/{uuid.uuid4()}',json=body,headers=headers)
    assert result.status_code==201
    codes={f['rule_code'] for f in result.json['flags']}
    assert {'QUALITY_STALE_PHOTO','QUALITY_PHOTO_DATE_MISMATCH'}<=codes
    assert result.json['photos'][0]['location_verification']


def test_targeted_flags_and_private_review_inbox(client):
    p,s=setup_project(client);aid,body,_=submit(client,p,s);headers=login(client)
    report=client.get(f'/activities/{aid}').json
    flag={'rule_code':'MANUAL','message':'Check this quantity','severity':'warning','status':'open','evidence_refs':['field:quantity_kg']}
    response=client.patch(f'/activities/{aid}/review',json={'revision':0,'status':'rejected','note':'Please correct the weight','flags':[flag]},headers=headers)
    assert response.status_code==200,response.json
    assert any(f['evidence_refs']==['field:quantity_kg'] for f in response.json['flags'])
    assert client.patch(f'/activities/{aid}/review',json={'revision':1,'flags':[{**flag,'evidence_refs':['photo:'+str(uuid.uuid4())]}]},headers=headers).status_code==400
    login(client,'farmer');notes=client.get('/notifications').json;assert len(notes)==1
    assert client.patch('/notifications/'+notes[0]['id'],json={'read':True},headers=login(client,'farmer')).status_code==200
    login(client,'other');assert client.get('/notifications').json==[]
    assert client.patch('/notifications/'+notes[0]['id'],json={'read':True},headers=login(client,'other')).status_code==404
    assert db.session.query(EmailOutbox).count()==0


def test_password_reset_single_use_invalidates_sessions(client):
    sent=[];current_app.config['MAIL_SENDER']=lambda to,subject,text:sent.append((to,subject,text))
    login(client,'farmer')
    stranger=current_app.test_client()
    page=stranger.get('/forgot-password');csrf=re.search(rb'name="csrf_token" value="([^"]+)"',page.data).group(1).decode()
    unknown=stranger.post('/forgot-password',data={'email':'nobody@example.test','csrf_token':csrf})
    found=stranger.post('/forgot-password',data={'email':db.session.get(User,client.users['farmer']).email,'csrf_token':csrf})
    assert unknown.status_code==found.status_code==200 and b'If an active account matches' in found.data
    assert len(sent)==1
    link=next(line for line in sent[0][2].splitlines() if line.startswith('http'));path=urlsplit(link).path
    page=stranger.get(path);csrf=re.search(rb'name="csrf_token" value="([^"]+)"',page.data).group(1).decode()
    result=stranger.post(path,data={'password':'new-password-secure','confirmation':'new-password-secure','csrf_token':csrf})
    assert result.status_code==302 and client.get('/auth/me').status_code==401
    assert stranger.get(path).status_code==410
    assert db.session.query(PasswordReset).one().used_at


def test_login_rate_limits_expire_and_ignore_untrusted_forwarding(client):
    current_app.config['AUTH_RATE_LIMIT_ENABLED']=True
    client.get('/login')
    with client.session_transaction() as session:csrf=session['csrf_token']
    for n in range(10):
        response=client.post('/login',data={'username':'manager','password':'wrong','csrf_token':csrf},headers={'X-Forwarded-For':f'10.0.0.{n}'})
        assert response.status_code==401
    assert client.post('/login',data={'username':'manager','password':'wrong','csrf_token':csrf}).status_code==429
    for row in db.session.query(RateBucket):row.expires_at=datetime.now(timezone.utc)-timedelta(seconds=1)
    db.session.commit()
    assert client.post('/login',data={'username':'manager','password':'wrong','csrf_token':csrf}).status_code==401


def test_mail_outbox_uses_explicit_dispatch_and_mocked_sender(client):
    current_app.config['EMAIL_NOTIFICATIONS_ENABLED']=True;sent=[]
    current_app.config['MAIL_SENDER']=lambda to,subject,text:sent.append((to,subject,text))
    p,s=setup_project(client);aid,_,_=submit(client,p,s);headers=login(client)
    assert client.patch(f'/activities/{aid}/review',json={'revision':0,'status':'rejected','note':'Replace the wrong photo'},headers=headers).status_code==200
    assert sent==[] and db.session.query(EmailOutbox).one().status=='pending'
    result=current_app.test_cli_runner().invoke(args=['notifications','send-mail'])
    assert result.exit_code==0,result.output
    assert len(sent)==1 and db.session.query(EmailOutbox).one().status=='sent'
    assert current_app.test_cli_runner().invoke(args=['notifications','send-mail']).exit_code==0
    assert len(sent)==1


def test_secure_headers_and_admin_bootstrap(client):
    response=client.get('/login')
    assert response.headers['X-Content-Type-Options']=='nosniff'
    assert response.headers['X-Frame-Options']=='DENY'
    assert "frame-ancestors 'none'" in response.headers['Content-Security-Policy']
    result=current_app.test_cli_runner().invoke(args=['create-admin','--email','bootstrap@example.test','--username','bootstrap','--full-name','Bootstrap Admin','--password','bootstrap-password-safe'])
    assert result.exit_code==0,result.output
    assert db.session.query(User).filter_by(username='bootstrap',role='admin').one()
    result=current_app.test_cli_runner().invoke(args=['create-admin','--email','bootstrap@example.test','--username','bootstrap','--full-name','Bootstrap Admin','--password','different-password-safe'])
    assert result.exit_code!=0


def test_manager_site_input_bounds_and_human_target_idempotency(client):
    p,s=setup_project(client);headers=login(client)
    for data in [{'name':'  '},{'name':'x'*201},{'name':'Valid','notes':{}},{'name':'Valid','notes':'x'*4001}]:
        assert client.post(f"/projects/{p['id']}/sites",json=data,headers=headers).status_code==400
    aid,_,headers=submit(client,p,s)
    flag={'id':str(uuid.uuid4()),'revision':0,'message':'Check value','evidence_refs':['field:quantity_kg']}
    assert client.post(f'/activities/{aid}/flags',json=flag,headers=headers).status_code==201
    assert client.post(f'/activities/{aid}/flags',json={**flag,'evidence_refs':['report']},headers=headers).status_code==409
