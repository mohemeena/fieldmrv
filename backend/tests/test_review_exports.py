"""Review/correction audit, photo compatibility, and export boundary tests."""
import base64
import csv
import io
import json
import uuid
from test_api import client, login, setup_project, submit, geotagged_photo
from app.extensions import db
from app.models import Activity, Photo, ReviewFlag, ReviewEvent, ProjectMember


def test_flag_history_stable_resolution_and_reopen(client):
    p,s=setup_project(client); aid,_,_=submit(client,p,s)
    headers=login(client)
    initial=client.get(f'/activities/{aid}').json
    assert [e['action'] for e in initial['history']]==['submitted']
    flags=initial['flags']
    for f in flags: f.update(status='resolved',resolution_note='Checked original location with worker')
    result=client.patch(f'/activities/{aid}/review',json={'revision':0,'status':'approved','flags':flags,'note':'Verified'},headers=headers)
    assert result.status_code==200,result.json
    closed=result.json['flags']; assert {f['id'] for f in closed}=={f['id'] for f in flags}
    result=client.patch(f'/activities/{aid}/review',json={'revision':1,'note':'Additional manager note'},headers=headers)
    assert result.status_code==200
    assert result.json['flags']==closed  # unrelated review preserves resolver and time
    stale=client.patch(f'/activities/{aid}/review',json={'revision':1,'note':'Stale edit'},headers=headers)
    assert stale.status_code==409
    flags=result.json['flags']; flags[0].update(status='open',resolution_note='Recheck location')
    result=client.patch(f'/activities/{aid}/review',json={'revision':2,'status':'flagged','flags':flags},headers=headers)
    assert result.status_code==200
    reopened=next(f for f in result.json['flags'] if f['id']==flags[0]['id'])
    assert reopened['resolved_at'] is None and reopened['resolved_by'] is None
    history=result.json['history']
    assert len(history)==4
    assert history[1]['details']['after']['status']=='approved'
    assert history[1]['details']['after']['flags'][0]['resolved_at']
    assert db.session.query(ReviewFlag).filter_by(activity_id=uuid.UUID(aid)).count()==len(initial['flags'])


def test_human_flag_idempotency_ownership_and_permissions(client):
    p,s=setup_project(client); aid,_,headers=submit(client,p,s)
    payload={'id':str(uuid.uuid4()),'revision':0,'message':'I selected the wrong field photo'}
    result=client.post(f'/activities/{aid}/flags',json=payload,headers=headers)
    assert result.status_code==201
    flag=next(f for f in result.json['flags'] if f['id']==payload['id'])
    assert flag['source']=='human' and flag['created_by']==str(client.users['farmer'])
    retry=client.post(f'/activities/{aid}/flags',json=payload,headers=headers)
    assert retry.status_code==200 and len(retry.json['history'])==2
    assert client.post(f'/activities/{aid}/flags',json={**payload,'id':str(uuid.uuid4())},headers=headers).status_code==409
    headers=login(client,'other')
    assert client.post(f'/activities/{aid}/flags',json=payload,headers=headers).status_code==403
    headers=login(client,'outsider')
    assert client.post(f'/activities/{aid}/flags',json=payload,headers=headers).status_code==403
    headers=login(client)
    assert client.post(f'/activities/{aid}/flags',json={**payload,'id':str(uuid.uuid4()),'revision':1,'message':'Manager issue'},headers=headers).status_code==201
    assert client.post(f'/activities/{aid}/flags',json={**payload,'id':str(uuid.uuid4()),'revision':2,'message':'   '},headers=headers).status_code==400
    assert client.post(f'/activities/{aid}/flags',json={**payload,'revision':2}).status_code==403


def test_flag_details_cannot_be_erased_or_forged(client):
    p,s=setup_project(client); aid,_,_=submit(client,p,s); headers=login(client)
    original=client.get(f'/activities/{aid}').json
    response=client.patch(f'/activities/{aid}/review',json={'revision':0,'flags':[]},headers=headers)
    assert response.status_code==200 and response.json['flags']==original['flags']
    flags=response.json['flags']; flags[0]['message']='Forged automatic finding'
    assert client.patch(f'/activities/{aid}/review',json={'revision':1,'flags':flags},headers=headers).status_code==400
    flags=original['flags']; flags[0]['status']='dismissed'
    assert client.patch(f'/activities/{aid}/review',json={'revision':1,'flags':flags},headers=headers).status_code==400
    flags[0].update(status='open',message=original['history'][0]['details']['after']['flags'][0]['message'])
    flags[0]['id']=str(uuid.uuid4())
    assert client.patch(f'/activities/{aid}/review',json={'revision':1,'flags':flags},headers=headers).status_code==400


def test_correction_keeps_original_evidence_and_retry_is_safe(client):
    p,s=setup_project(client); aid,body,headers=submit(client,p,s)
    original=client.get(f'/activities/{aid}').json
    prepared=client.get(f'/activities/{aid}/correction')
    assert prepared.status_code==200
    replacement=geotagged_photo('production',color='green')
    body.update(correction_of=aid,correction_revision=prepared.json['correction_revision'])
    body['data']['quantity_kg']=75; body['photos'][0]=replacement
    new_id=str(uuid.uuid4()); result=client.put(f'/activities/{new_id}',json=body,headers=headers)
    assert result.status_code==201,result.json
    assert result.json['correction_of']==aid
    kept=client.get(f'/activities/{aid}').json
    assert kept['data']==original['data'] and kept['photos']==original['photos']
    assert kept['corrected_by']==new_id and kept['history'][-1]['action']=='correction_submitted'
    assert client.put(f'/activities/{new_id}',json=body,headers=headers).status_code==200
    assert db.session.query(Activity).count()==2 and db.session.query(Photo).count()==4
    assert client.put(f'/activities/{uuid.uuid4()}',json=body,headers=headers).status_code==409
    assert client.get(f'/activities/{aid}/correction').status_code==409
    login(client,'other')
    assert client.get(f'/activities/{new_id}/correction').status_code==403


def test_correction_blocks_stale_review_and_approved_original(client):
    p,s=setup_project(client); aid,body,headers=submit(client,p,s)
    data=client.get(f'/activities/{aid}/correction').json
    manager_headers=login(client)
    client.patch(f'/activities/{aid}/review',json={'revision':0,'note':'Manager is reviewing'},headers=manager_headers)
    headers=login(client,'farmer'); body.update(correction_of=aid,correction_revision=data['correction_revision'])
    assert client.put(f'/activities/{uuid.uuid4()}',json=body,headers=headers).status_code==409
    headers=login(client); report=client.get(f'/activities/{aid}').json
    for f in report['flags']: f.update(status='dismissed',resolution_note='Verified')
    assert client.patch(f'/activities/{aid}/review',json={'revision':1,'status':'approved','flags':report['flags']},headers=headers).status_code==200
    login(client,'farmer'); assert client.get(f'/activities/{aid}/correction').status_code==400


def test_media_accepts_jpg_alias_empty_mime_and_phone_sizes(client):
    p,s=setup_project(client); _,body,headers=submit(client,p,s)
    body['photos']=[geotagged_photo('production'),geotagged_photo('finished_biochar',color='blue')]
    body['photos'][0]['content_type']='image/jpg'; body['photos'][1]['content_type']=''
    raw=base64.b64decode(body['photos'][0]['base64'])+b'x'*(3*1024*1024)
    body['photos'][0]['base64']=base64.b64encode(raw).decode()
    result=client.put(f'/activities/{uuid.uuid4()}',json=body,headers=headers)
    assert result.status_code==201,result.json
    assert all(p['content_type']=='image/jpeg' for p in result.json['photos'])
    body['photos'][0]['content_type']='image/png'
    assert client.put(f'/activities/{uuid.uuid4()}',json=body,headers=headers).status_code==400
    body['photos'][0]['content_type']='image/jpeg'
    body['photos'][0]['base64']=base64.b64encode(b'\xff\xd8\xff'+b'x'*(10*1024*1024)).decode()
    assert client.put(f'/activities/{uuid.uuid4()}',json=body,headers=headers).status_code==400


def test_exports_scope_evidence_history_and_csv_injection(client):
    from app.models import Site
    p,s=setup_project(client); aid,_,_=submit(client,p,s)
    site=db.session.get(Site,uuid.UUID(s['id'])); site.name=' =HYPERLINK("bad")'; db.session.commit()
    csv_result=client.get(f"/projects/{p['id']}/export.csv")
    assert csv_result.status_code==200 and csv_result.headers['Cache-Control']=='no-store'
    rows=list(csv.DictReader(io.StringIO(csv_result.data.decode('utf-8-sig'))))
    assert len(rows)==1 and rows[0]['site'].startswith("'")
    evidence=json.loads(rows[0]['evidence_json']); assert len(evidence)==2
    assert all(photo['sha256'] and photo['id'] in photo['url'] for photo in evidence)
    assert json.loads(rows[0]['review_history_json'])[0]['action']=='submitted'
    assert client.get(f'/activities/{aid}/export.pdf').data.startswith(b'%PDF-')
    login(client,'other')
    assert client.get(f'/activities/{aid}/export.csv').status_code==403
    assert list(csv.DictReader(io.StringIO(client.get(f"/projects/{p['id']}/export.csv").data.decode('utf-8-sig'))))==[]
    login(client,'outsider')
    assert client.get(f"/projects/{p['id']}/export.pdf").status_code==403
    login(client)
    assert client.get(f"/projects/{p['id']}/export.csv?status=approved").data.decode('utf-8-sig').count('\n')==1
    assert client.get(f"/projects/{p['id']}/export.csv?site_id=bad").status_code==400
    assert client.get(f'/activities/{aid}/export.exe').status_code==400


def test_long_pdf_and_empty_project_export(client):
    p,s=setup_project(client)
    assert client.get(f"/projects/{p['id']}/export.pdf").status_code==200
    aid,body,headers=submit(client,p,s)
    body['data']['notes']='Long field notes & <literal tags> '+('x'*100+' ')*35
    result=client.put(f'/activities/{uuid.uuid4()}',json=body,headers=headers)
    assert result.status_code==201
    response=client.get(f"/activities/{result.json['id']}/export.pdf")
    assert response.status_code==200 and response.data.startswith(b'%PDF-')
