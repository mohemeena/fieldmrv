"""Profile access is restricted independently of role names or a supplied target ID."""
import uuid
from datetime import datetime, timedelta, timezone
from test_api import client, login, setup_project, submit
from app.extensions import db
from app.models import Activity, Project, ProjectMember, User


def test_manager_profile_week_counts_and_worker_privacy(client):
    p,s=setup_project(client);aid,_,_=submit(client,p,s)
    headers=login(client,'manager')
    result=client.get('/api/profiles/'+str(client.users['farmer'])).json
    assert result['summary']['submitted_last_week']==1
    assert result['reports'][0]['id']==aid
    assert result['projects'][0]['id']==p['id']
    assert 'email' not in result
    login(client,'other')
    assert client.get('/api/profiles/'+str(client.users['farmer'])).status_code==404
    assert client.get('/api/profiles/'+str(client.users['outsider'])).status_code==404
    assert client.get('/api/profiles/me').json['reports']==[]
    names={u['username'] for u in client.get('/api/people').json['people']}
    assert names=={'other','manager'}


def test_farmer_manager_profile_only_own_reviewed_work(client):
    p,s=setup_project(client);aid,_,_=submit(client,p,s)
    headers=login(client,'manager')
    a=db.session.get(Activity,uuid.UUID(aid))
    response=client.patch(f'/activities/{aid}/review',json={'revision':a.review_revision,'status':'rejected','reviewer_id':None,'note':'Please correct quantity.','flags':[]},headers=headers)
    assert response.status_code==200,response.json
    login(client,'farmer')
    result=client.get('/api/profiles/'+str(client.users['manager'])).json
    assert [a['id'] for a in result['reports']]==[aid]
    assert result['reports'][0]['last_action_by']=='manager'
    assert result['reports'][0]['review_note']=='Please correct quantity.'
    assert result['summary']['by_status']['rejected']==1
    login(client,'other')
    assert client.get('/api/profiles/'+str(client.users['manager'])).json['reports']==[]


def test_profiles_filters_edit_and_revoked_membership(client):
    p,s=setup_project(client);aid,_,_=submit(client,p,s)
    a=db.session.get(Activity,uuid.UUID(aid));a.received_at=datetime.now(timezone.utc)-timedelta(days=45);a.updated_at=a.received_at;db.session.commit()
    headers=login(client,'farmer')
    assert client.get('/api/profiles/me').json['reports']==[]
    assert len(client.get('/api/profiles/me?days=all').json['reports'])==1
    assert client.get('/api/profiles/me?days=oops').status_code==400
    assert client.patch('/api/profiles/me',json={'full_name':'Updated farmer'},headers=headers).status_code==200
    assert client.patch('/api/profiles/me',json={'full_name':'x','role':'admin'},headers=headers).status_code==400
    assert client.patch('/api/profiles/me',json={'full_name':'x'}).status_code==403
    assert db.session.get(User,client.users['farmer']).role=='field_worker'
    login(client,'manager');db.session.delete(db.session.get(ProjectMember,(uuid.UUID(p['id']),client.users['manager'])));db.session.commit()
    assert client.get('/api/profiles/'+str(client.users['farmer'])).status_code==404
    login(client,'admin')
    db.session.get(User,client.users['outsider']).is_active=False;db.session.commit()
    assert client.get('/api/profiles/'+str(client.users['outsider'])).status_code==200
    result=client.get('/api/profiles/'+str(client.users['farmer'])+'?days=all').json
    assert len(result['reports'])==1 and 'email' in result
    assert len(client.get('/api/people').json['people'])==5


def test_ai_criteria_validation_and_input(client):
    from app.ai_reviewer import make_input, PROMPT_VERSION
    import json
    p,s=setup_project(client);aid,_,_=submit(client,p,s);headers=login(client,'manager')
    rubric={'checks':['consistency','quantities'],'guidance':'Compare notes with quantity and use configured kg bounds.'}
    result=client.patch(f"/projects/{p['id']}/configuration",json={'ai_review':rubric},headers=headers)
    assert result.status_code==200,result.json
    content,refs=make_input(db.session.get(Activity,uuid.UUID(aid)),False)
    evidence=json.loads(content[0]['text'])
    assert evidence['review_rubric']==rubric
    assert PROMPT_VERSION.endswith('v2')
    assert all('taken_at' in photo for photo in evidence['photos'])
    for invalid in [{'checks':['invented']},{'checks':['dates','dates']},{'guidance':'x'*2001},{'checks':[{}]}]:
        assert client.patch(f"/projects/{p['id']}/configuration",json={'ai_review':invalid},headers=headers).status_code==400
    headers=login(client,'farmer')
    assert client.patch(f"/projects/{p['id']}/configuration",json={'ai_review':rubric},headers=headers).status_code==403


def test_ai_rubric_change_discards_inflight_findings(client, monkeypatch):
    from test_ai_reviewer import setup_ai, payload
    from app import ai_reviewer as ai
    from app.models import ReviewFlag
    aid,headers,calls,p=setup_ai(client,monkeypatch)
    original=ai.call_openai
    def changed(model,content,refs):
        project=db.session.get(Project,uuid.UUID(p['id']))
        project.evidence_config={**project.evidence_config,'ai_review':{'checks':['dates'],'guidance':'Changed criteria'}}
        db.session.commit()
        return original(model,content,refs)
    monkeypatch.setattr(ai,'call_openai',changed)
    response=client.post(f'/activities/{aid}/ai-review',json=payload(),headers=headers)
    assert response.status_code==409,response.json
    assert response.json['run']['error_code']=='criteria_changed'
    assert db.session.query(ReviewFlag).filter_by(activity_id=uuid.UUID(aid),source='llm').count()==0
