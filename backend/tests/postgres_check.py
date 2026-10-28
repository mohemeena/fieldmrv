"""Disposable PostgreSQL migration and critical-workflow verification."""
import uuid
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from werkzeug.security import generate_password_hash
from flask_migrate import upgrade
from app import create_app
from app.extensions import db
from app.models import User
from test_review_exports import (test_correction_keeps_original_evidence_and_retry_is_safe,
    test_flag_history_stable_resolution_and_reopen,test_human_flag_idempotency_ownership_and_permissions,
    test_exports_scope_evidence_history_and_csv_injection)
base_app=create_app(); url=make_url(base_app.config['SQLALCHEMY_DATABASE_URI'])
if url.host not in ('localhost','127.0.0.1'):
    raise SystemExit('Disposable PostgreSQL test skipped: configured database is not local.')
engine=create_engine(url,isolation_level='AUTOCOMMIT')
name='fieldmrv_test_'+uuid.uuid4().hex
with engine.connect() as conn: conn.execute(text(f'CREATE DATABASE "{name}"'))
app=None
try:
 app=create_app({'SQLALCHEMY_DATABASE_URI':url.set(database=name).render_as_string(hide_password=False),'TESTING':True,'SECRET_KEY':'postgres-test','AUTH_RATE_LIMIT_ENABLED':False,'INVITATION_MAIL_SENDER':lambda *_:None})
 with app.app_context():
    upgrade(directory='backend/migrations')
    print('PostgreSQL: migrations 0001 through 0009 applied to an empty disposable database.')
    users=[]
    for username,role in [('manager','manager'),('farmer','field_worker'),('other','field_worker'),('outsider','manager'),('admin','admin')]:
        user=User(email=username+'@example.test',username=username,full_name=username,role=role,password_hash=generate_password_hash('test-password',method='pbkdf2:sha256'));db.session.add(user);users.append(user)
    db.session.commit();client=app.test_client();client.users={u.username:u.id for u in users}
    for test in [test_correction_keeps_original_evidence_and_retry_is_safe,test_flag_history_stable_resolution_and_reopen,test_human_flag_idempotency_ownership_and_permissions,test_exports_scope_evidence_history_and_csv_injection]:
        test(client); print('PostgreSQL workflow passed:',test.__name__)
    import pytest
    from test_ai_reviewer import (test_advisory_flags_provenance_and_idempotent_retry,
        test_human_change_while_provider_runs_discards_findings, test_duplicate_inflight_and_expired_request_lease)
    for test in [test_advisory_flags_provenance_and_idempotent_retry, test_human_change_while_provider_runs_discards_findings,
                 test_duplicate_inflight_and_expired_request_lease]:
        with pytest.MonkeyPatch.context() as monkeypatch:
            test(client, monkeypatch)
        print('PostgreSQL mocked AI workflow passed:', test.__name__)
    from test_pilot import (test_resumable_upload_retry_scope_and_finalization,
        test_cross_report_duplicates_allow_correction_lineage, test_field_limits_units_and_actual_image_decoding,
        test_exif_timestamp_mismatch_is_a_review_flag, test_password_reset_single_use_invalidates_sessions)
    for test in [test_resumable_upload_retry_scope_and_finalization, test_cross_report_duplicates_allow_correction_lineage,
                 test_field_limits_units_and_actual_image_decoding, test_exif_timestamp_mismatch_is_a_review_flag,
                 test_password_reset_single_use_invalidates_sessions]:
        test(client);print('PostgreSQL pilot workflow passed:',test.__name__)
    db.session.remove();db.engine.dispose()
finally:
 with engine.connect() as conn: conn.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))
 engine.dispose();print('Disposable test database removed.')
