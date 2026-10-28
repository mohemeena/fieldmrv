import base64
import re
import uuid
import pytest
from werkzeug.security import generate_password_hash, check_password_hash
from app import create_app
from app.extensions import db
from app.models import User, ProjectMember

@pytest.fixture()
def client():
    app = create_app({'SQLALCHEMY_DATABASE_URI': 'sqlite://', 'TESTING': True, 'SECRET_KEY': 'test-secret', 'AUTH_RATE_LIMIT_ENABLED': False})
    with app.app_context():
        db.create_all()
        users = [User(email=f'{name}@x.com', username=name, role=role, full_name=name,
                      password_hash=generate_password_hash('test-password', method='pbkdf2:sha256'))
                 for name, role in [('manager', 'manager'), ('farmer', 'field_worker'), ('other', 'field_worker'), ('outsider', 'manager'), ('admin', 'admin')]]
        db.session.add_all(users); db.session.commit()
        c = app.test_client(); c.users = {u.username: u.id for u in users}
        yield c
        db.session.remove(); db.drop_all()

def login(c, name='manager'):
    page = c.get('/login')
    token = re.search(rb'name="csrf_token" value="([^"]+)"', page.data).group(1).decode()
    response = c.post('/login', data={'username': name, 'password': 'test-password', 'csrf_token': token})
    assert response.status_code == 302
    return {'X-CSRF-Token': c.get('/auth/me').json['csrf_token']}

def setup_project(c):
    headers = login(c)
    p = c.post('/projects', json={'name': 'P'}, headers=headers).json
    s = c.post(f"/projects/{p['id']}/sites", json={'name': 'S'}, headers=headers).json
    for name in ('farmer', 'other'):
        db.session.add(ProjectMember(project_id=uuid.UUID(p['id']), user_id=c.users[name], role='field_worker'))
    db.session.commit()
    return p, s

def submit(c, p, s):
    headers = login(c, 'farmer'); aid = str(uuid.uuid4())
    body = {'project_id': p['id'], 'site_id': s['id'], 'data': {'quantity_kg': 50, 'feedstock': 'corn stover', 'production_date': '2026-10-01', 'method': 'Retort kiln'}, 'captured_at': '2026-10-01T12:00:00Z', 'captured_lat': 40.3, 'captured_lng': -74.6, 'photos': photos()}
    assert c.put(f'/activities/{aid}', json=body, headers=headers).status_code == 201
    return aid, body, headers

def test_project_and_site_roundtrip(client):
    p, s = setup_project(client)
    assert client.get('/projects').json[0]['id'] == p['id']
    assert client.get(f"/projects/{p['id']}/sites").json[0]['name'] == 'S'

def test_activity_upsert_is_idempotent(client):
    p, s = setup_project(client); aid, body, headers = submit(client, p, s)
    body['data']['quantity_kg'] = 999
    r = client.put(f'/activities/{aid}', json=body, headers=headers)
    assert r.status_code == 200 and r.json['data']['quantity_kg'] == 50
    assert len(client.get(f"/projects/{p['id']}/activities").json) == 1

def test_non_member_is_blocked(client):
    p, s = setup_project(client); login(client, 'outsider')
    assert client.get(f"/projects/{p['id']}/sites").status_code == 403
    assert client.get(f"/projects/{p['id']}/activities").status_code == 403

def test_validation_errors(client):
    p, s = setup_project(client); headers = login(client, 'farmer')
    assert client.put('/activities/not-a-uuid', json={}, headers=headers).status_code == 400
    headers = login(client)
    assert client.post('/projects', json={}, headers=headers).status_code == 400

def test_login_logout_and_interface_permissions(client):
    assert client.get('/').location.endswith('/login')
    assert client.get('/projects', headers={'X-User-Id': str(client.users['manager'])}).status_code == 401
    headers = login(client, 'farmer')
    assert client.get('/').location.endswith('/field')
    assert client.get('/field').status_code == 200
    assert client.get('/manager').status_code == 403
    assert client.post('/projects', json={'name': 'forbidden'}, headers=headers).status_code == 403
    assert client.post('/logout', headers=headers).status_code == 302
    assert client.get('/auth/me').status_code == 401
    login(client)
    assert client.get('/').location.endswith('/manager')
    assert client.get('/manager').status_code == 200
    assert client.get('/field').status_code == 403

def test_incorrect_password_and_csrf(client):
    client.get('/login')
    with client.session_transaction() as session: token = session['csrf_token']
    r = client.post('/login', data={'username': 'manager', 'password': 'wrong', 'csrf_token': token})
    assert r.status_code == 401 and b'Incorrect username or password' in r.data
    assert client.get('/auth/me').status_code == 401
    assert client.post('/login', data={'username': 'manager', 'password': 'test-password'}).status_code == 403
    login(client)
    assert client.post('/projects', json={'name': 'no csrf'}).status_code == 403

def test_manager_sees_all_workers_and_workers_only_their_own(client):
    p, s = setup_project(client); aid, body, headers = submit(client, p, s)
    other_headers = login(client, 'other')
    assert client.get(f"/projects/{p['id']}/activities").json == []
    assert client.get(f'/activities/{aid}').status_code == 403
    assert client.put(f'/activities/{aid}', json=body, headers=other_headers).status_code == 403
    assert client.post(f"/projects/{p['id']}/sites", json={'name': 'forbidden'}, headers=other_headers).status_code == 403
    manager_headers = login(client)
    assert client.get(f'/activities/{aid}').status_code == 200
    rows = client.get(f"/projects/{p['id']}/activities").json
    assert len(rows) == 1 and rows[0]['submitted_by_name'] == 'farmer'
    assert client.get(f"/projects/{p['id']}/activities?site_id={s['id']}&status=flagged").json == rows
    assert client.get(f"/projects/{p['id']}/activities?status=approved").json == []
    assert client.put(f'/activities/{uuid.uuid4()}', json=body, headers=manager_headers).status_code == 403
    login(client, 'outsider')
    assert client.get(f'/activities/{aid}').status_code == 403

def test_seed_is_repeatable(client):
    runner = client.application.test_cli_runner()
    assert runner.invoke(args=['seed']).exit_code == 0
    farmer = db.session.query(User).filter_by(username='farmer1').one()
    manager = db.session.query(User).filter_by(username='projectmanager1').one()
    assert check_password_hash(farmer.password_hash, 'Farmer123!')
    assert check_password_hash(manager.password_hash, 'Manager123!')
    original_id, original_hash = farmer.id, farmer.password_hash
    assert runner.invoke(args=['seed']).exit_code == 0
    assert db.session.query(User).filter_by(username='farmer1').one().id == original_id
    assert farmer.password_hash == original_hash


def test_admin_interface_and_api_are_restricted(client):
    for name in ('manager', 'farmer'):
        headers = login(client, name)
        assert client.get('/admin').status_code == 403
        assert client.get('/admin/users').status_code == 403
        assert client.get('/admin/projects').status_code == 403
        assert client.post('/admin/users', json={}, headers=headers).status_code == 403
        assert client.patch(f"/admin/users/{client.users['farmer']}", json={'is_active': False}, headers=headers).status_code == 403
    login(client, 'admin')
    assert client.get('/').location.endswith('/admin')
    assert client.get('/admin').status_code == 200
    assert client.get('/field').status_code == 403
    assert client.get('/manager').status_code == 403


def test_admin_creates_hashed_accounts_and_validates_input(client):
    headers = login(client, 'admin')
    body = {'username': 'newfarmer', 'email': 'new@example.com', 'full_name': 'New Farmer', 'role': 'field_worker', 'password': 'NewPassword123!'}
    assert client.post('/admin/users', json=body).status_code == 403
    response = client.post('/admin/users', json=body, headers=headers)
    assert response.status_code == 201
    assert 'password' not in response.json and 'password_hash' not in response.json
    user = db.session.get(User, uuid.UUID(response.json['id']))
    assert user.password_hash != body['password']
    assert check_password_hash(user.password_hash, body['password'])
    assert client.post('/admin/users', json=body, headers=headers).status_code == 409
    assert client.post('/admin/users', json={**body, 'username': 'NEWFARMER', 'email': 'different@example.com'}, headers=headers).status_code == 409
    for changes in ({'password': 'short'}, {'role': 'superuser'}, {'email': 'invalid'}, {'username': 'bad name'}):
        assert client.post('/admin/users', json={**body, **changes}, headers=headers).status_code == 400
    page = client.get('/login')
    token = re.search(rb'name="csrf_token" value="([^"]+)"', page.data).group(1).decode()
    assert client.post('/login', data={'username': body['username'], 'password': body['password'], 'csrf_token': token}).status_code == 302
    assert client.get('/').location.endswith('/field')


def test_deactivation_blocks_login_and_existing_sessions(client):
    login(client, 'farmer')
    worker = client.application.test_client()
    with client.session_transaction() as source, worker.session_transaction() as target:
        target.update(source)
    headers = login(client, 'admin')
    uid = client.users['farmer']
    assert client.patch(f'/admin/users/{uid}', json={'is_active': False}, headers=headers).status_code == 200
    assert worker.get('/auth/me').status_code == 401
    page = worker.get('/login')
    token = re.search(rb'name="csrf_token" value="([^"]+)"', page.data).group(1).decode()
    assert worker.post('/login', data={'username': 'farmer', 'password': 'test-password', 'csrf_token': token}).status_code == 401
    assert client.patch(f'/admin/users/{uid}', json={'is_active': True}, headers=headers).status_code == 200
    login(worker, 'farmer')
    assert worker.get('/field').status_code == 200
    assert client.patch(f"/admin/users/{client.users['admin']}", json={'is_active': False}, headers=headers).status_code == 400
    assert client.patch(f'/admin/users/{uid}', json={'is_active': 'false'}, headers=headers).status_code == 400
    assert client.patch(f'/admin/users/{uid}', json={'is_active': True, 'role': 'admin'}, headers=headers).status_code == 400


def test_admin_project_assignment_grants_and_removes_access(client):
    headers = login(client, 'admin')
    response = client.post('/admin/projects', json={'name': 'Admin project', 'site_name': 'First site'}, headers=headers)
    assert response.status_code == 201
    pid = response.json['id']; uid = client.users['farmer']
    assigned = client.put(f'/admin/projects/{pid}/members/{uid}', json={'role': 'manager'}, headers=headers)
    assert assigned.status_code == 200 and assigned.json['project_role'] == 'field_worker'
    assert client.put(f'/admin/projects/{pid}/members/{uid}', headers=headers).status_code == 200
    assert len(client.get(f'/admin/projects/{pid}/members').json) == 1
    assert client.put(f"/admin/projects/{pid}/members/{client.users['admin']}", headers=headers).status_code == 400
    login(client, 'farmer')
    assert client.get('/projects').json[0]['id'] == pid
    assert client.get(f'/projects/{pid}/sites').json[0]['name'] == 'First site'
    headers = login(client, 'admin')
    assert client.delete(f'/admin/projects/{pid}/members/{uid}', headers=headers).status_code == 204
    login(client, 'farmer')
    assert client.get('/projects').json == []
    assert client.get(f'/projects/{pid}/sites').status_code == 403


def test_admin_cannot_edit_evidence_and_removal_preserves_it(client):
    p, s = setup_project(client); aid, body, _ = submit(client, p, s)
    headers = login(client, 'admin')
    assert client.put(f'/activities/{aid}', json=body, headers=headers).status_code == 403
    assert client.patch(f'/activities/{aid}', json={'data': {}}, headers=headers).status_code == 405
    assert client.delete(f"/admin/projects/{p['id']}/members/{client.users['farmer']}", headers=headers).status_code == 204
    login(client, 'manager')
    record = client.get(f'/activities/{aid}')
    assert record.status_code == 200 and record.json['data']['quantity_kg'] == 50


def test_admin_assigns_manager_and_rejects_inactive_members(client):
    headers = login(client, 'admin')
    pid = client.post('/admin/projects', json={'name': 'Managed'}, headers=headers).json['id']
    uid = client.users['manager']
    assert client.put(f'/admin/projects/{pid}/members/{uid}', headers=headers).json['project_role'] == 'manager'
    login(client, 'manager')
    assert client.get('/projects').json[0]['id'] == pid
    assert client.get(f'/projects/{pid}/activities').status_code == 200
    headers = login(client, 'admin'); farmer = client.users['farmer']
    client.patch(f'/admin/users/{farmer}', json={'is_active': False}, headers=headers)
    assert client.put(f'/admin/projects/{pid}/members/{farmer}', headers=headers).status_code == 400


def photos(categories=('production', 'finished_biochar')):
    from PIL import Image
    from io import BytesIO
    result=[]
    for i,category in enumerate(categories):
        out=BytesIO(); Image.new('RGB',(3,3),(i*70,20,140)).save(out,format='PNG')
        result.append({'category':category,'content_type':'image/png','base64':base64.b64encode(out.getvalue()).decode()})
    return result


@pytest.mark.parametrize('project_type,data,categories', [
    ('forestry', {'planting_date': '2026-10-01', 'species': 'Oak', 'tree_count': 20, 'area_ha': 0.5}, ('site', 'planted_trees')),
    ('soil_carbon', {'activity_date': '2026-10-01', 'practice': 'Cover cropping', 'area_ha': 2, 'sample_reference': 'S1', 'sample_depth_cm': 15}, ('treated_plot', 'soil_sample')),
    ('cookstoves', {'installation_date': '2026-10-01', 'stove_model': 'M1', 'stove_count': 2, 'household_reference': 'H1', 'serial_reference': 'SN1'}, ('installed_stove', 'serial_label')),
])
def test_other_project_types(client, project_type, data, categories):
    p, s = setup_project(client)
    from app.models import Project
    project = db.session.get(Project, uuid.UUID(p['id'])); project.project_type = project_type; db.session.commit()
    headers = login(client, 'farmer')
    body = {'project_id': p['id'], 'site_id': s['id'], 'data': data, 'captured_at': '2026-10-01T12:00:00Z', 'captured_lat': 0, 'captured_lng': 0, 'photos': photos(categories)}
    response = client.put(f'/activities/{uuid.uuid4()}', json=body, headers=headers)
    assert response.status_code == 201, response.json
    assert len(response.json['photos']) == 2
    assert client.get('/projects').json[0]['requirements']['photos'] == list(categories)
    key = 'tree_count' if project_type == 'forestry' else 'stove_count' if project_type == 'cookstoves' else 'area_ha'
    body['data'][key] = 0.5 if key != 'area_ha' else -1
    assert client.put(f'/activities/{uuid.uuid4()}', json=body, headers=headers).status_code == 400


@pytest.mark.parametrize('changes', [
    {'captured_lat': None}, {'captured_lng': 181}, {'captured_lat': True},
    {'captured_at': None}, {'captured_at': '2099-01-01T00:00:00Z'}, {'captured_at': '2026-01-01'},
    {'photos': []}, {'photos': [{'category': 'production', 'base64': '!'}]},
    {'data': {}}, {'data': {'quantity_kg': -1, 'production_date': '2026-10-01', 'feedstock': 'Corn', 'method': 'Kiln'}},
])
def test_submission_failure_creates_no_record_or_photos(client, changes):
    from app.models import Activity, Photo
    p, s = setup_project(client); _, body, headers = submit(client, p, s)
    body.update(changes)
    assert client.put(f'/activities/{uuid.uuid4()}', json=body, headers=headers).status_code == 400
    assert db.session.query(Activity).count() == 1
    assert db.session.query(Photo).count() == 2


@pytest.mark.parametrize('key,value', [('feedstock', '  '), ('quantity_kg', '5'), ('quantity_kg', True), ('quantity_kg', float('inf')), ('production_date', '2026-02-30'), ('production_date', '2099-01-01'), ('method', 'x' * 201)])
def test_field_validation(client, key, value):
    p, s = setup_project(client); _, body, headers = submit(client, p, s)
    body['data'][key] = value
    assert client.put(f'/activities/{uuid.uuid4()}', json=body, headers=headers).status_code == 400


def test_lost_acknowledgement_retry_preserves_photos(client):
    from app.models import Photo
    p, s = setup_project(client); aid, body, headers = submit(client, p, s)
    # The first response was lost on the device; replay the exact saved request.
    response = client.put(f'/activities/{aid}', json=body, headers=headers)
    assert response.status_code == 200
    assert db.session.query(Photo).count() == 2
    url = response.json['photos'][0]['url']
    assert client.get(url).status_code == 200
    login(client, 'other'); assert client.get(url).status_code == 403
    login(client, 'manager'); assert client.get(url).status_code == 200
    login(client, 'outsider'); assert client.get(url).status_code == 403


def test_photo_limits_and_duplicate_evidence(client):
    p, s = setup_project(client); _, body, headers = submit(client, p, s)
    body['photos'][1]['base64'] = body['photos'][0]['base64']
    assert client.put(f'/activities/{uuid.uuid4()}', json=body, headers=headers).status_code == 400
    body['photos'] = photos(); body['photos'][0]['base64'] = base64.b64encode(b'not an image').decode()
    assert client.put(f'/activities/{uuid.uuid4()}', json=body, headers=headers).status_code == 400
    body['photos'] = photos(); body['photos'][0]['base64'] = base64.b64encode(b'\x89PNG\r\n\x1a\n' + b'x' * (10 * 1024 * 1024)).decode()
    assert client.put(f'/activities/{uuid.uuid4()}', json=body, headers=headers).status_code == 400


def test_project_type_and_evidence_config_validation(client):
    headers = login(client, 'manager')
    for config in [{'project_type': 'invalid'}, {'evidence_config': {'min_photos': -1}}, {'evidence_config': {'min_photos': True}}, {'evidence_config': {'required_fields': ['unknown']}}]:
        assert client.post('/projects', json={'name': 'P', **config}, headers=headers).status_code == 400
    headers = login(client, 'admin')
    assert client.post('/admin/projects', json={'name': 'Trees', 'project_type': 'forestry'}, headers=headers).json['project_type'] == 'forestry'


def test_offline_shell_has_no_cached_identity_or_token(client):
    response = client.get('/sw.js')
    assert response.status_code == 200 and response.headers['Service-Worker-Allowed'] == '/'
    shell = client.get('/static/offline.html').data
    assert b'{{' not in shell and b'content=""' in shell
    assert b'action="/logout"' not in shell


def draft_payload(p, s):
    return {'fields': {'project': p['id'], 'site': s['id'], 'feedstock': 'Corn', 'quantity_kg': ''},
            'locationData': {}, 'photos': {'production': photos()[:1]}, 'pending': None}


def save_account_draft(client, headers, payload, revision=0, mutation=None):
    return client.put('/draft', json={'revision': revision, 'mutation_id': mutation or str(uuid.uuid4()), 'draft': payload}, headers=headers)


def test_account_draft_roundtrip_partial_evidence_and_isolation(client):
    p, s = setup_project(client); headers = login(client, 'farmer')
    payload = draft_payload(p, s)
    assert client.get('/draft').json == {'revision': 0, 'draft': None}
    response = save_account_draft(client, headers, payload)
    assert response.status_code == 200 and response.json['revision'] == 1
    assert client.get('/draft').json['draft'] == payload
    assert client.get('/draft').headers['Cache-Control'] == 'no-store'
    login(client, 'other'); assert client.get('/draft').json['draft'] is None
    headers = login(client, 'manager')
    assert client.get('/draft').status_code == 403
    assert save_account_draft(client, headers, payload).status_code == 403


def test_account_draft_requires_csrf_and_membership(client):
    p, s = setup_project(client); headers = login(client, 'farmer'); payload = draft_payload(p, s)
    assert save_account_draft(client, {}, payload).status_code == 403
    payload['fields']['project'] = str(uuid.uuid4())
    assert save_account_draft(client, headers, payload).status_code == 403
    assert client.get('/draft').json['draft'] is None


def test_draft_retries_and_concurrent_device_conflict(client):
    p, s = setup_project(client); headers = login(client, 'farmer'); payload = draft_payload(p, s)
    mutation = str(uuid.uuid4())
    first = save_account_draft(client, headers, payload, mutation=mutation)
    assert first.status_code == 200
    assert save_account_draft(client, headers, payload, mutation=mutation).json['revision'] == 1
    payload['fields']['feedstock'] = 'Rice'
    conflict = save_account_draft(client, headers, payload)
    assert conflict.status_code == 409
    assert conflict.json['draft']['fields']['feedstock'] == 'Corn'
    assert save_account_draft(client, headers, payload, revision=1).json['revision'] == 2
    assert client.get('/draft').json['draft']['fields']['feedstock'] == 'Rice'


@pytest.mark.parametrize('change', [
    {'fields': []}, {'photos': {'production': [{'base64': '!'}]}},
    {'locationData': {'captured_lat': 91}}, {'pending': {'id': 'bad', 'body': {}}},
])
def test_invalid_cloud_draft_is_not_saved(client, change):
    p, s = setup_project(client); headers = login(client, 'farmer'); payload = draft_payload(p, s); payload.update(change)
    assert save_account_draft(client, headers, payload).status_code == 400
    assert client.get('/draft').json['revision'] == 0


def test_submitted_cloud_pending_is_cleared_and_stale_draft_cannot_overwrite(client):
    p, s = setup_project(client); aid, body, headers = submit(client, p, s)
    # Retry of an already committed activity after restoring a pending cloud request.
    payload = draft_payload(p, s); payload['photos'] = {photo['category']: [photo] for photo in body['photos']}
    payload['pending'] = {'id': aid, 'body': {key: value for key, value in body.items() if key != 'photos'}}
    assert save_account_draft(client, headers, payload).status_code == 200
    assert client.put(f'/activities/{aid}', json=body, headers=headers).status_code == 200
    cloud = client.get('/draft').json
    assert cloud == {'revision': 2, 'draft': None}
    assert save_account_draft(client, headers, payload, revision=1).status_code == 409
    assert client.get('/draft').json['draft'] is None


def test_first_submission_clears_matching_cloud_draft_atomically(client):
    p, s = setup_project(client); _, body, headers = submit(client, p, s)
    aid = str(uuid.uuid4()); payload = draft_payload(p, s)
    payload['photos'] = {photo['category']: [photo] for photo in body['photos']}
    payload['pending'] = {'id': aid, 'body': {key: value for key, value in body.items() if key != 'photos'}}
    assert save_account_draft(client, headers, payload).status_code == 200
    assert client.put(f'/activities/{aid}', json=body, headers=headers).status_code == 201
    assert client.get('/draft').json == {'revision': 2, 'draft': None}


def test_custom_fields(client):
    p, s = setup_project(client); headers = login(client)
    fields = [{'key': 'harvest', 'label': 'Harvest', 'kind': 'text', 'required': True}, {'key': 'weight', 'label': 'Weight', 'kind': 'number', 'required': False}]
    path = f"/projects/{p['id']}/configuration"
    assert client.patch(path, json={'fields': fields}, headers=headers).status_code == 200
    headers = login(client, 'farmer')
    assert client.patch(path, json={'fields': []}, headers=headers).status_code == 403
    body = {'project_id': p['id'], 'site_id': s['id'], 'data': {'harvest': 'A'}, 'captured_at': '2026-10-01T12:00:00Z', 'captured_lat': 40, 'captured_lng': -70, 'photos': photos()}
    assert client.put(f'/activities/{uuid.uuid4()}', json=body, headers=headers).status_code == 201
    body['data']['weight'] = -2
    assert client.put(f'/activities/{uuid.uuid4()}', json=body, headers=headers).status_code == 400
    body['data'] = {}
    assert client.put(f'/activities/{uuid.uuid4()}', json=body, headers=headers).status_code == 400


def test_review_flags_delegation_and_conflict(client):
    p, s = setup_project(client); aid, _, worker_headers = submit(client, p, s)
    path = f'/activities/{aid}/review'
    data = {'revision': 0, 'status': 'rejected', 'reviewer_id': str(client.users['manager']), 'note': 'Check evidence', 'flags': [{'rule_code': 'photo_quality', 'message': 'Blurry photo', 'severity': 'warning', 'status': 'open'}]}
    assert client.patch(path, json=data, headers=worker_headers).status_code == 403
    headers = login(client, 'outsider')
    assert client.patch(path, json=data, headers=headers).status_code == 403
    headers = login(client)
    data['reviewer_id'] = str(client.users['outsider'])
    assert client.patch(path, json=data, headers=headers).status_code == 400
    data['reviewer_id'] = str(client.users['manager'])
    assert client.patch(path, json=data, headers=headers).status_code == 200
    assert client.patch(path, json=data, headers=headers).status_code == 409
    data['revision'] = 1; data['status'] = 'approved'
    assert client.patch(path, json=data, headers=headers).status_code == 400
    data['flags'] = client.get(f'/activities/{aid}').json['flags']
    for flag in data['flags']:
        flag['status'] = 'resolved'; flag['resolution_note'] = 'Evidence checked with worker'
    assert client.patch(path, json=data, headers=headers).status_code == 200
    login(client, 'farmer')
    report = client.get(f'/activities/{aid}').json
    assert report['status'] == 'approved' and report['flags'][0]['status'] == 'resolved'
    assert client.get('/field/reports').status_code == 200
    login(client, 'other')
    assert client.get(f'/activities/{aid}').status_code == 403


def test_invitations_single_use_and_assignments(client):
    from flask import current_app
    from urllib.parse import urlsplit
    from app.models import User
    p, _ = setup_project(client); sent = []
    current_app.config['INVITATION_MAIL_SENDER'] = lambda email, link: sent.append((email, link))
    headers = login(client, 'farmer')
    assert client.post('/admin/invitations', json={'emails': ['new@example.com']}, headers=headers).status_code == 403
    headers = login(client, 'admin')
    result = client.post('/admin/invitations', json={'emails': ['new@example.com', 'NEW@example.com', 'farmer@x.com'], 'project_ids': [p['id']]}, headers=headers)
    assert [r['status'] for r in result.json['results']] == ['sent', 'already_registered']
    assert len(sent) == 1
    path = urlsplit(sent[0][1]).path
    page = client.get(path)
    token = re.search(rb'name="csrf_token" value="([^"]+)"', page.data).group(1).decode()
    response = client.post(path, data={'full_name': 'New Farmer', 'username': 'newfarmer', 'password': 'secure-password', 'csrf_token': token})
    assert response.status_code == 302 and client.get(path).status_code == 410
    user = db.session.query(User).filter_by(email='new@example.com').one()
    assert user.role == 'field_worker' and check_password_hash(user.password_hash, 'secure-password')
    assert db.session.get(ProjectMember, (uuid.UUID(p['id']), user.id))


def test_invitation_failures_and_expiry(client):
    from flask import current_app
    from app.models import Invitation
    from datetime import datetime, timezone, timedelta
    import hashlib
    def fail(email, link):
        raise OSError('mail unavailable')
    current_app.config['INVITATION_MAIL_SENDER'] = fail
    headers = login(client, 'admin')
    result = client.post('/admin/invitations', json={'emails': ['fail@example.com']}, headers=headers)
    assert result.json['results'][0]['status'] == 'delivery_failed'
    assert db.session.query(Invitation).count() == 0
    db.session.add(Invitation(email='expired@example.com', role='field_worker', project_ids=[], token_hash=hashlib.sha256(b'expired').hexdigest(), expires_at=datetime.now(timezone.utc)-timedelta(seconds=1), created_by=client.users['admin']))
    db.session.commit()
    assert client.get('/signup/expired').status_code == 410


def geotagged_photo(category, lat=40, lng=-70, color='red', fmt='JPEG'):
    from PIL import Image, TiffImagePlugin
    from io import BytesIO
    def dms(value):
        value = abs(value); degrees = int(value); minutes = int((value-degrees)*60)
        seconds = round(((value-degrees)*60-minutes)*60, 6)
        return tuple(TiffImagePlugin.IFDRational(v) for v in (degrees, minutes, seconds))
    exif = Image.Exif()
    if lat is not None:
        exif[0x8825] = {1: 'N' if lat >= 0 else 'S', 2: dms(lat), 3: 'E' if lng >= 0 else 'W', 4: dms(lng)}
    out = BytesIO(); Image.new('RGB', (2,2), color).save(out, format=fmt, exif=exif)
    return {'category': category, 'content_type': {'JPEG':'image/jpeg','PNG':'image/png','WEBP':'image/webp'}[fmt], 'base64': base64.b64encode(out.getvalue()).decode()}


def test_site_location_permissions_and_validation(client):
    p, s = setup_project(client); headers = login(client)
    path = f"/projects/{p['id']}/sites/{s['id']}"
    data = {'latitude': 0, 'longitude': 0, 'verification_radius_m': 250, 'address': 'Farm A'}
    assert client.patch(path, json=data, headers=headers).json['latitude'] == 0
    for changes in ({'latitude': 91}, {'longitude': True}, {'verification_radius_m': 0}, {'verification_radius_m': 1.5}, {'latitude': None}, {'address': 'x'*501}):
        assert client.patch(path, json={**data, **changes}, headers=headers).status_code == 400
    headers = login(client, 'farmer')
    assert client.patch(path, json=data, headers=headers).status_code == 403
    headers = login(client, 'outsider')
    assert client.patch(path, json=data, headers=headers).status_code == 403


@pytest.mark.parametrize('fmt', ['JPEG','PNG','WEBP'])
def test_photo_metadata_matches_site_without_browser_gps(client, fmt):
    p, s = setup_project(client); headers = login(client)
    assert client.patch(f"/projects/{p['id']}/sites/{s['id']}", json={'latitude': 40, 'longitude': -70}, headers=headers).status_code == 200
    _, body, headers = submit(client, p, s)
    body.pop('captured_lat'); body.pop('captured_lng')
    body['photos'] = [geotagged_photo('production', fmt=fmt), geotagged_photo('finished_biochar', color='blue', fmt=fmt)]
    aid = uuid.uuid4(); result = client.put(f'/activities/{aid}', json=body, headers=headers)
    assert result.status_code == 201, result.json
    assert result.json['status'] == 'submitted' and result.json['flags'] == []
    assert result.json['captured_lat'] is None
    for photo in result.json['photos']:
        assert photo['latitude'] == 40 and photo['longitude'] == -70
        assert photo['location_verification']['status'] == 'matched'
        assert photo['location_verification']['distance_m'] == 0
    # Moving the site never silently changes this report's comparison snapshot.
    headers = login(client)
    client.patch(f"/projects/{p['id']}/sites/{s['id']}", json={'latitude': 0, 'longitude': 0}, headers=headers)
    assert client.get(f'/activities/{aid}').json['photos'][0]['location_verification']['site_latitude'] == 40


def test_photo_location_flags_cannot_be_bypassed(client):
    p, s = setup_project(client); headers = login(client)
    client.patch(f"/projects/{p['id']}/sites/{s['id']}", json={'latitude': 40, 'longitude': -70}, headers=headers)
    _, body, headers = submit(client, p, s)
    body['captured_lat'] = 40; body['captured_lng'] = -70
    missing = geotagged_photo('finished_biochar', lat=None, color='blue')
    missing.update(latitude=40, longitude=-70)  # forged client metadata ignored
    body['photos'] = [geotagged_photo('production', lat=41), missing]
    result = client.put(f'/activities/{uuid.uuid4()}', json=body, headers=headers)
    assert result.status_code == 201 and result.json['status'] == 'flagged'
    report = result.json
    assert {p['location_verification']['status'] for p in report['photos']} == {'outside_site','missing_gps'}
    assert report['photos'][1]['latitude'] is None
    headers = login(client)
    path = f"/activities/{report['id']}/review"
    assert client.patch(path, json={'revision': 0, 'status': 'approved', 'flags': []}, headers=headers).status_code == 400
    flags = report['flags']
    for f in flags: f['status'] = 'dismissed'
    assert client.patch(path, json={'revision': 0, 'status': 'approved', 'flags': flags}, headers=headers).status_code == 400
    for f in flags: f['resolution_note'] = 'Manager verified alternative location evidence'
    assert client.patch(path, json={'revision': 0, 'status': 'approved', 'flags': flags}, headers=headers).status_code == 200
    retry = client.put(f"/activities/{report['id']}", json=body, headers=login(client,'farmer'))
    assert retry.status_code == 200 and retry.json['photos'] == report['photos']


def test_geotagged_photos_need_configured_site(client):
    p, s = setup_project(client); _, body, headers = submit(client,p,s)
    body.pop('captured_lat'); body.pop('captured_lng')
    body['photos'] = [geotagged_photo('production'), geotagged_photo('finished_biochar', color='blue')]
    result = client.put(f'/activities/{uuid.uuid4()}', json=body, headers=headers)
    assert result.status_code == 201 and result.json['status'] == 'flagged'
    assert all(p['location_verification']['status'] == 'site_unconfigured' for p in result.json['photos'])


def test_gps_distance_and_bad_metadata():
    from app.photo_gps import extract_gps, distance_m, coordinate
    assert distance_m(0,0,0,0) == 0
    assert 111000 < distance_m(0,0,1,0) < 112000
    assert distance_m(0,179.999,0,-179.999) < 250
    assert coordinate((12,30,0),'S','N','S',90) == -12.5
    for parts, ref in [((91,0,0),'N'), ((40,60,0),'N'), ((float('nan'),0,0),'N'), ((0,0,0),'X')]:
        with pytest.raises(ValueError): coordinate(parts,ref,'N','S',90)
    assert extract_gps(b'\xff\xd8\xff')[1] == 'invalid_metadata'
    assert extract_gps(b'\x89PNG\r\n\x1a\n')[1] == 'invalid_metadata'
