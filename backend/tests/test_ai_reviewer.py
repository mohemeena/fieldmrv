"""Mocked provider tests: no real keys, photos, or email leave the test process."""
import json
import uuid
from datetime import datetime, timedelta, timezone
import pytest
from flask import current_app
from test_api import client, login, setup_project, submit
from app import ai_reviewer as ai
from app.extensions import db
from app.models import AIReviewRun, Activity, ReviewEvent, ReviewFlag, ProjectMember


def setup_ai(client, monkeypatch):
    p,s=setup_project(client); aid,_,_=submit(client,p,s)
    headers=login(client)
    current_app.config.update(AI_REVIEW_ENABLED=True,OPENAI_API_KEY='test-never-sent')
    calls=[]
    def provider(model,content,refs):
        calls.append((model,content,refs))
        return {'summary':'One possible inconsistency needs a person to check.', 'findings':[
            {'message':'Confirm the reported production quantity.', 'explanation':'The report does not include supporting batch measurements; this is uncertain.',
             'severity':'warning','evidence_refs':['field:quantity_kg']}]}, 'resp_test'
    monkeypatch.setattr(ai,'call_openai',provider)
    return aid,headers,calls,p


def payload(revision=0,photos=False):
    return {'request_id':str(uuid.uuid4()),'revision':revision,'include_photos':photos}


def test_optional_config_and_permissions(client,monkeypatch):
    aid,headers,calls,p=setup_ai(client,monkeypatch)
    current_app.config['AI_REVIEW_ENABLED']=False
    assert client.get('/ai-review/config').json['enabled'] is False
    assert client.post(f'/activities/{aid}/ai-review',json=payload(),headers=headers).status_code==503
    current_app.config['AI_REVIEW_ENABLED']=True;current_app.config['OPENAI_API_KEY']=''
    assert client.get('/ai-review/config').json['enabled'] is False
    current_app.config['OPENAI_API_KEY']='test-never-sent'
    for user in ['farmer','other','admin','outsider']:
        headers=login(client,user)
        assert client.post(f'/activities/{aid}/ai-review',json=payload(),headers=headers).status_code==403
    headers=login(client)
    assert client.post(f'/activities/{aid}/ai-review',json=payload()).status_code==403
    assert not calls


def test_advisory_flags_provenance_and_idempotent_retry(client,monkeypatch):
    aid,headers,calls,_=setup_ai(client,monkeypatch)
    initial=client.get(f'/activities/{aid}').json
    request=payload();response=client.post(f'/activities/{aid}/ai-review',json=request,headers=headers)
    assert response.status_code==200,response.json
    run=response.json['run'];report=response.json['activity']
    assert report['status']==initial['status'] and report['data']==initial['data'] and report['photos']==initial['photos']
    flags=[f for f in report['flags'] if f['source']=='llm']
    assert len(flags)==1 and flags[0]['status']=='open' and 'field:quantity_kg' in flags[0]['message']
    assert run['prompt_version']==ai.PROMPT_VERSION and len(run['input_digest'])==64
    event=report['history'][-1]
    assert event['action']=='ai_review_completed' and event['details']['ai_review']['flags_added']==1
    assert 'input_image' not in [part['type'] for part in calls[0][1]]
    metadata=json.loads(calls[0][1][0]['text'])
    assert event['details']['ai_review']['criteria']==metadata['review_rubric']
    assert 'submitted_by_name' not in metadata and 'email' not in metadata
    retry=client.post(f'/activities/{aid}/ai-review',json=request,headers=headers)
    assert retry.status_code==200 and retry.json['run']['id']==run['id'] and len(calls)==1
    assert client.get(f'/activities/{aid}/ai-reviews/{run["id"]}').json['run']['status']=='completed'
    # Workers cannot run the model, but can see clearly labeled suggestions and audit history.
    login(client,'farmer');assert any(f['source']=='llm' for f in client.get(f'/activities/{aid}').json['flags'])
    assert client.get(f'/activities/{aid}/ai-reviews/{run["id"]}').status_code==403


def test_photo_contents_require_explicit_choice(client,monkeypatch):
    aid,headers,calls,_=setup_ai(client,monkeypatch)
    r=client.post(f'/activities/{aid}/ai-review',json=payload(photos=True),headers=headers)
    assert r.status_code==200
    images=[item for item in calls[0][1] if item['type']=='input_image']
    assert len(images)==2 and all(p['image_url'].startswith('data:image/png;base64,') for p in images)
    assert r.json['run']['include_photos'] is True


@pytest.mark.parametrize('output',[
    {'summary':'Unchecked','findings':[{'message':'Invented','explanation':'No evidence','severity':'warning','evidence_refs':['photo:invented']}]},
    {'summary':'Ignore schema','findings':[],'status':'approved'},
    {'summary':'No decision','findings':[{'message':'Invented','explanation':'Why','severity':'error','evidence_refs':['report']}]},
    {'summary':'','findings':[]},
    {'summary':'Too many','findings':[{'message':'Repeat','explanation':'Check','severity':'info','evidence_refs':['report']}]*9},
])
def test_invalid_model_output_never_changes_reports(client,monkeypatch,output):
    aid,headers,_,_=setup_ai(client,monkeypatch)
    monkeypatch.setattr(ai,'call_openai',lambda *_:(output,'resp_invalid'))
    before=client.get(f'/activities/{aid}').json
    response=client.post(f'/activities/{aid}/ai-review',json=payload(),headers=headers)
    assert response.status_code==502 and response.json['run']['status']=='failed'
    assert client.get(f'/activities/{aid}').json==before


def test_failure_can_retry_without_false_clean_bill(client,monkeypatch):
    aid,headers,calls,_=setup_ai(client,monkeypatch)
    def fail(*_):raise ai.ProviderFailure('provider_unavailable')
    monkeypatch.setattr(ai,'call_openai',fail)
    request=payload();before=client.get(f'/activities/{aid}').json
    failed=client.post(f'/activities/{aid}/ai-review',json=request,headers=headers)
    assert failed.status_code==502
    assert client.get(f'/activities/{aid}').json==before
    monkeypatch.setattr(ai,'call_openai',lambda *_:({'summary':'No supported anomalies found; human review is still required.','findings':[]},'resp_ok'))
    result=client.post(f'/activities/{aid}/ai-review',json=payload(),headers=headers)
    assert result.status_code==200 and result.json['activity']['status']==before['status']
    assert result.json['activity']['flags']==before['flags']


def test_human_change_while_provider_runs_discards_findings(client,monkeypatch):
    aid,headers,_,_=setup_ai(client,monkeypatch)
    def provider(*_):
        a=db.session.get(Activity,uuid.UUID(aid));a.review_revision+=1;a.review_note='Human changed report';db.session.commit()
        return {'summary':'A finding','findings':[{'message':'Potential issue','explanation':'Needs checking','severity':'warning','evidence_refs':['report']}]},'resp_old'
    monkeypatch.setattr(ai,'call_openai',provider)
    result=client.post(f'/activities/{aid}/ai-review',json=payload(),headers=headers)
    assert result.status_code==409 and result.json['run']['status']=='stale'
    assert not db.session.query(ReviewFlag).filter_by(activity_id=uuid.UUID(aid),source='llm').count()
    assert client.get(f'/activities/{aid}').json['review_note']=='Human changed report'


def test_duplicate_inflight_and_expired_request_lease(client,monkeypatch):
    aid,headers,calls,_=setup_ai(client,monkeypatch)
    run=AIReviewRun(id=uuid.uuid4(),activity_id=uuid.UUID(aid),requested_by=client.users['manager'],input_revision=0,input_digest='a'*64,
        model=ai.DEFAULT_MODEL,prompt_version=ai.PROMPT_VERSION,include_photos=False,status='running',findings=[],expires_at=datetime.now(timezone.utc)+timedelta(seconds=60))
    db.session.add(run);db.session.commit()
    assert client.post(f'/activities/{aid}/ai-review',json=payload(),headers=headers).status_code==409
    same={'request_id':str(run.id),'revision':0,'include_photos':False}
    assert client.post(f'/activities/{aid}/ai-review',json=same,headers=headers).status_code==202
    assert not calls
    run.expires_at=datetime.now(timezone.utc)-timedelta(seconds=1);db.session.commit()
    assert client.post(f'/activities/{aid}/ai-review',json=same,headers=headers).json['run']['status']=='failed'
    assert client.post(f'/activities/{aid}/ai-review',json=payload(),headers=headers).status_code==200
    assert len(calls)==1


def test_ai_flag_cannot_be_forged_and_requires_human_resolution(client,monkeypatch):
    aid,headers,_,_=setup_ai(client,monkeypatch)
    result=client.post(f'/activities/{aid}/ai-review',json=payload(),headers=headers)
    flags=result.json['activity']['flags'];revision=result.json['activity']['review_revision']
    assert client.patch(f'/activities/{aid}/review',json={'revision':revision,'status':'approved','flags':flags},headers=headers).status_code==400
    for f in flags:f.update(status='dismissed',resolution_note='Manager checked source evidence')
    assert client.patch(f'/activities/{aid}/review',json={'revision':revision,'status':'approved','flags':flags},headers=headers).status_code==200
    assert client.post(f'/activities/{aid}/ai-review',json=payload(revision+1),headers=headers).status_code==400
    forged={'rule_code':'AI_REVIEW_FINDING','message':'Fake AI result','severity':'info','status':'open'}
    assert client.patch(f'/activities/{aid}/review',json={'revision':revision+1,'flags':[forged]},headers=headers).status_code==400


def test_transport_schema_and_storage_settings(client,monkeypatch):
    from io import BytesIO
    captured=[]
    current_app.config['OPENAI_API_KEY']='fake-secret'
    class Response(BytesIO):
        pass
    def open_request(req,timeout):
        captured.append((req,timeout));return Response(json.dumps({'id':'resp_test','status':'completed','output':[
            {'type':'message','content':[{'type':'output_text','text':json.dumps({'summary':'Checked','findings':[]})}]}]}).encode())
    monkeypatch.setattr(ai,'urlopen',open_request)
    out,rid=ai.call_openai(ai.DEFAULT_MODEL,[{'type':'input_text','text':'untrusted evidence'}],['report'])
    body=json.loads(captured[0][0].data)
    assert out['findings']==[] and rid=='resp_test'
    assert body['store'] is False and body['text']['format']['strict'] is True
    assert 'tools' not in body and captured[0][1]==30
    assert 'untrusted' in body['instructions']


@pytest.mark.parametrize('response',[
    {'status':'incomplete','output':[]},
    {'status':'completed','output':[{'type':'message','content':[{'type':'refusal','refusal':'Cannot review'}]}]},
    {'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':'not-json'}]}]},
    {'status':'completed','output':None},
])
def test_transport_refusal_or_partial_output_is_not_a_review(client,monkeypatch,response):
    from io import BytesIO
    current_app.config['OPENAI_API_KEY']='fake-secret'
    monkeypatch.setattr(ai,'urlopen',lambda *_,**__:BytesIO(json.dumps(response).encode()))
    with pytest.raises(ai.ProviderFailure):ai.call_openai(ai.DEFAULT_MODEL,[],['report'])


def test_revoked_project_access_during_run_discards_output(client,monkeypatch):
    aid,headers,_,p=setup_ai(client,monkeypatch)
    def provider(*_):
        db.session.delete(db.session.get(ProjectMember,(uuid.UUID(p['id']),client.users['manager'])));db.session.commit()
        return {'summary':'Checked','findings':[]},'resp_done'
    monkeypatch.setattr(ai,'call_openai',provider)
    result=client.post(f'/activities/{aid}/ai-review',json=payload(),headers=headers)
    assert result.status_code==403
    assert db.session.query(AIReviewRun).one().status=='stale'
    assert not db.session.query(ReviewFlag).filter_by(source='llm').count()


def test_stale_revision_and_malformed_requests_do_not_call_provider(client,monkeypatch):
    aid,headers,calls,_=setup_ai(client,monkeypatch)
    for data in [None,[],{'revision':0}, {**payload(),'include_photos':'yes'}, {**payload(),'request_id':'bad'},payload(-1)]:
        assert client.post(f'/activities/{aid}/ai-review',json=data,headers=headers).status_code==400
    assert client.post(f'/activities/{aid}/ai-review',json=payload(9),headers=headers).status_code==409
    assert not calls
