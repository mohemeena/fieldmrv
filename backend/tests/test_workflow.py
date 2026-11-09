import uuid
from datetime import datetime, timedelta, timezone
from test_api import client, login, setup_project, submit
from app.extensions import db
from app.models import Activity, ReviewFlag, Site, ProjectMember, User


def test_queues_are_current_project_scoped_and_separate_returned_from_review(client):
    p,s=setup_project(client); aid,_,_=submit(client,p,s)
    activity=db.session.get(Activity,uuid.UUID(aid));activity.received_at=datetime.now(timezone.utc)-timedelta(days=8)
    db.session.commit();login(client,'manager')
    result=client.get(f"/projects/{p['id']}/workflow").json
    assert result['counts']['review']==1 and result['counts']['flagged']==1
    assert result['counts']['unassigned']==1 and result['counts']['overdue']==1
    activity.status='rejected';db.session.commit()
    result=client.get(f"/projects/{p['id']}/workflow").json
    assert result['counts']['returned']==1 and result['counts']['review']==0
    assert [a['id'] for a in client.get(f"/projects/{p['id']}/activities?queue=returned").json]==[aid]
    assert client.get(f"/projects/{p['id']}/activities?queue=not-real").status_code==400
    login(client,'farmer')
    assert client.get(f"/projects/{p['id']}/workflow").status_code==403
    assert client.get(f"/projects/{p['id']}/activities?queue=review").status_code==403
    login(client,'outsider');assert client.get(f"/projects/{p['id']}/workflow").status_code==403


def test_superseded_reports_do_not_inflate_attention_counts(client):
    p,s=setup_project(client);aid,_,_=submit(client,p,s)
    original=db.session.get(Activity,uuid.UUID(aid));original.status='rejected'
    correction=Activity(id=uuid.uuid4(),project_id=original.project_id,site_id=original.site_id,submitted_by=original.submitted_by,
        activity_type=original.activity_type,status='submitted',data=original.data,correction_of=original.id)
    db.session.add(correction);db.session.commit();login(client,'manager')
    result=client.get(f"/projects/{p['id']}/workflow").json
    assert result['counts']['returned']==0 and result['counts']['resubmitted']==1
    assert len(client.get(f"/projects/{p['id']}/activities?queue=resubmitted").json)==1
    # Historical evidence stays accessible in the normal project list.
    assert len(client.get(f"/projects/{p['id']}/activities").json)==2


def test_setup_checks_active_workers_locations_and_site_scope(client):
    p,s=setup_project(client);login(client,'manager')
    result=client.get(f"/projects/{p['id']}/workflow").json
    assert result['setup']['active_workers']==2
    assert result['setup']['unlocated_sites'][0]['id']==s['id']
    site=db.session.get(Site,uuid.UUID(s['id']));site.latitude=0;site.longitude=0
    for name in ('farmer','other'):db.session.get(User,client.users[name]).is_active=False
    db.session.commit()
    result=client.get(f"/projects/{p['id']}/workflow?site_id={s['id']}").json
    assert result['setup']['unlocated_sites']==[] and result['setup']['active_workers']==0
    assert not result['setup']['ready']
    assert client.get(f"/projects/{p['id']}/workflow?site_id={uuid.uuid4()}").status_code==404
