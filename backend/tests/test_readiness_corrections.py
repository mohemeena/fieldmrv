import uuid
import pytest
from flask import current_app
from sqlalchemy.exc import OperationalError
from test_api import client,login,setup_project,submit
from app.extensions import db
from app.models import Activity,ProjectMember


def test_corrections_are_private_current_and_cross_project(client):
    p,s=setup_project(client);aid,_,_=submit(client,p,s);headers=login(client,'manager')
    a=db.session.get(Activity,uuid.UUID(aid))
    assert client.patch('/activities/'+aid+'/review',json={'revision':a.review_revision,'status':'rejected','note':'Please confirm the scale reading.'},headers=headers).status_code==200
    login(client,'farmer');result=client.get('/my/corrections')
    assert result.status_code==200 and result.json['count']==1
    assert result.json['reports'][0]['note']=='Please confirm the scale reading.'
    assert result.json['reports'][0]['returned_by']=='manager'
    login(client,'other');assert client.get('/my/corrections').json['count']==0
    login(client,'manager');assert client.get('/my/corrections').status_code==403
    login(client,'farmer')
    db.session.delete(db.session.get(ProjectMember,(uuid.UUID(p['id']),client.users['farmer'])));db.session.commit()
    assert client.get('/my/corrections').json['count']==0
    db.session.add(ProjectMember(project_id=uuid.UUID(p['id']),user_id=client.users['farmer'],role='field_worker'))
    db.session.add(Activity(id=uuid.uuid4(),project_id=uuid.UUID(p['id']),site_id=uuid.UUID(s['id']),submitted_by=client.users['farmer'],correction_of=uuid.UUID(aid),data={}))
    db.session.commit();assert client.get('/my/corrections').json['count']==0


def test_operational_readiness_failure_and_private_error_reference(client,monkeypatch,caplog):
    app=current_app._get_current_object();app.config['PROPAGATE_EXCEPTIONS']=False
    def boom():raise ValueError('private-report-and-reset-token-never-log')
    app.add_url_rule('/test-only-error',view_func=boom)
    assert client.get('/ready').json=={'status':'ready'}
    assert client.get('/health').status_code==200
    result=client.get('/test-only-error')
    assert result.status_code==500
    assert result.json['request_id']==result.headers['X-Request-ID']
    assert 'request_failed' in caplog.text and 'private-report-and-reset-token' not in caplog.text
    assert 'no-store' in result.headers['Cache-Control']
    with monkeypatch.context() as m:
        def failed(*args,**kwargs):raise OperationalError('sensitive-query',{},Exception('secret'))
        m.setattr(db.session,'query',failed)
        r=client.get('/ready');assert r.status_code==503 and r.json=={'status':'unavailable'}
