import uuid
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from .extensions import db

JSONType = sa.JSON().with_variant(JSONB, "postgresql")
now = sa.func.now()


def _enum(name, *vals):
    # Native enums are created by schema.sql / migrations, not by SQLAlchemy.
    return sa.Enum(*vals, name=name, create_type=False)


class User(db.Model):
    __tablename__ = "users"
    id = db.Column(sa.Uuid, primary_key=True, default=uuid.uuid4)
    email = db.Column(db.Text, nullable=False, unique=True)
    username = db.Column(db.Text, unique=True)
    role = db.Column(db.Text, nullable=False, default="field_worker", server_default="field_worker")
    __table_args__ = (sa.CheckConstraint("role IN ('admin', 'manager', 'field_worker')", name="ck_users_role"),)
    is_active = db.Column(sa.Boolean, nullable=False, default=True, server_default=sa.true())
    auth_version = db.Column(sa.Integer, nullable=False, default=0, server_default="0")
    password_hash = db.Column(db.Text, nullable=False)
    full_name = db.Column(db.Text, nullable=False)
    created_at = db.Column(sa.DateTime(timezone=True), server_default=now, nullable=False)


class Project(db.Model):
    __tablename__ = "projects"
    id = db.Column(sa.Uuid, primary_key=True, default=uuid.uuid4)
    name = db.Column(db.Text, nullable=False)
    project_type = db.Column(db.Text, nullable=False, default="biochar")
    description = db.Column(db.Text)
    evidence_config = db.Column(JSONType, nullable=False, default=dict)
    created_by = db.Column(sa.Uuid, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(sa.DateTime(timezone=True), server_default=now, nullable=False)


class ProjectMember(db.Model):
    __tablename__ = "project_members"
    project_id = db.Column(sa.Uuid, db.ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True)
    user_id = db.Column(sa.Uuid, db.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    role = db.Column(_enum("user_role", "manager", "field_worker"), nullable=False)


class Site(db.Model):
    __tablename__ = "sites"
    id = db.Column(sa.Uuid, primary_key=True, default=uuid.uuid4)
    project_id = db.Column(sa.Uuid, db.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    name = db.Column(db.Text, nullable=False)
    latitude = db.Column(sa.Float)
    longitude = db.Column(sa.Float)
    notes = db.Column(db.Text)
    address = db.Column(db.Text)
    verification_radius_m = db.Column(sa.Integer, nullable=False, default=100, server_default="100")
    created_at = db.Column(sa.DateTime(timezone=True), server_default=now, nullable=False)


class Activity(db.Model):
    __tablename__ = "activities"
    id = db.Column(sa.Uuid, primary_key=True)  # generated on the device
    project_id = db.Column(sa.Uuid, db.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    site_id = db.Column(sa.Uuid, db.ForeignKey("sites.id"), nullable=False)
    submitted_by = db.Column(sa.Uuid, db.ForeignKey("users.id"), nullable=False)
    activity_type = db.Column(db.Text, nullable=False, default="biochar_production")
    status = db.Column(
        _enum("activity_status", "draft", "submitted", "flagged", "approved", "rejected"),
        nullable=False, default="submitted")
    client_draft_id = db.Column(sa.Uuid)
    correction_of = db.Column(sa.Uuid, db.ForeignKey("activities.id"), unique=True)
    reviewer_id = db.Column(sa.Uuid, db.ForeignKey("users.id"))
    review_note = db.Column(db.Text)
    review_revision = db.Column(sa.Integer, nullable=False, default=0, server_default="0")
    data = db.Column(JSONType, nullable=False, default=dict)
    captured_at = db.Column(sa.DateTime(timezone=True))
    captured_lat = db.Column(sa.Float)
    captured_lng = db.Column(sa.Float)
    received_at = db.Column(sa.DateTime(timezone=True), server_default=now, nullable=False)
    updated_at = db.Column(sa.DateTime(timezone=True), server_default=now, nullable=False)


class Photo(db.Model):
    __tablename__ = "photos"
    id = db.Column(sa.Uuid, primary_key=True)
    activity_id = db.Column(sa.Uuid, db.ForeignKey("activities.id", ondelete="CASCADE"), nullable=False)
    storage_key = db.Column(db.Text, nullable=False)
    content_type = db.Column(db.Text, nullable=False)
    taken_at = db.Column(sa.DateTime(timezone=True))
    latitude = db.Column(sa.Float)
    longitude = db.Column(sa.Float)
    location_verification = db.Column(JSONType)
    sha256 = db.Column(db.Text)
    created_at = db.Column(sa.DateTime(timezone=True), server_default=now, nullable=False)


class ReviewFlag(db.Model):
    __tablename__ = "review_flags"
    id = db.Column(sa.Uuid, primary_key=True, default=uuid.uuid4)
    activity_id = db.Column(sa.Uuid, db.ForeignKey("activities.id", ondelete="CASCADE"), nullable=False)
    evidence_refs = db.Column(JSONType, nullable=False, default=list)
    source = db.Column(db.Text, nullable=False, default="system", server_default="legacy")
    created_by = db.Column(sa.Uuid, db.ForeignKey("users.id"))
    rule_code = db.Column(db.Text, nullable=False)
    severity = db.Column(_enum("flag_severity", "info", "warning", "error"), nullable=False, default="warning")
    message = db.Column(db.Text, nullable=False)
    status = db.Column(_enum("flag_status", "open", "resolved", "dismissed"), nullable=False, default="open")
    resolved_by = db.Column(sa.Uuid, db.ForeignKey("users.id"))
    resolved_at = db.Column(sa.DateTime(timezone=True))
    resolution_note = db.Column(db.Text)
    created_at = db.Column(sa.DateTime(timezone=True), server_default=now, nullable=False)


class Draft(db.Model):
    __tablename__ = 'drafts'
    user_id = db.Column(sa.Uuid, db.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True)
    payload = db.Column(JSONType)
    revision = db.Column(sa.Integer, nullable=False, default=1)
    mutation_id = db.Column(sa.Uuid)
    updated_at = db.Column(sa.DateTime(timezone=True), server_default=now, nullable=False)


class Invitation(db.Model):
    __tablename__ = 'invitations'
    id = db.Column(sa.Uuid, primary_key=True, default=uuid.uuid4)
    email = db.Column(db.Text, nullable=False)
    role = db.Column(db.Text, nullable=False)
    project_ids = db.Column(JSONType, nullable=False, default=list)
    token_hash = db.Column(db.Text, nullable=False, unique=True)
    expires_at = db.Column(sa.DateTime(timezone=True), nullable=False)
    accepted_at = db.Column(sa.DateTime(timezone=True))
    created_by = db.Column(sa.Uuid, db.ForeignKey('users.id'), nullable=False)


class ReviewEvent(db.Model):
    __tablename__ = 'review_events'
    id = db.Column(sa.Uuid, primary_key=True, default=uuid.uuid4)
    activity_id = db.Column(sa.Uuid, db.ForeignKey('activities.id', ondelete='CASCADE'), nullable=False, index=True)
    revision = db.Column(sa.Integer, nullable=False)
    actor_id = db.Column(sa.Uuid, db.ForeignKey('users.id'), nullable=False)
    actor_name = db.Column(db.Text, nullable=False)
    action = db.Column(db.Text, nullable=False)
    details = db.Column(JSONType, nullable=False)
    created_at = db.Column(sa.DateTime(timezone=True), nullable=False, server_default=now)
    __table_args__ = (sa.UniqueConstraint('activity_id', 'revision', name='uq_review_event_revision'),)


class AIReviewRun(db.Model):
    __tablename__ = 'ai_review_runs'
    id = db.Column(sa.Uuid, primary_key=True)  # client request ID makes retries idempotent
    activity_id = db.Column(sa.Uuid, db.ForeignKey('activities.id', ondelete='CASCADE'), nullable=False, index=True)
    requested_by = db.Column(sa.Uuid, db.ForeignKey('users.id'), nullable=False)
    input_revision = db.Column(sa.Integer, nullable=False)
    input_digest = db.Column(db.Text, nullable=False)
    model = db.Column(db.Text, nullable=False)
    prompt_version = db.Column(db.Text, nullable=False)
    include_photos = db.Column(sa.Boolean, nullable=False)
    status = db.Column(db.Text, nullable=False, default='running')
    summary = db.Column(db.Text)
    findings = db.Column(JSONType, nullable=False, default=list)
    response_id = db.Column(db.Text)
    error_code = db.Column(db.Text)
    created_at = db.Column(sa.DateTime(timezone=True), nullable=False, server_default=now)
    expires_at = db.Column(sa.DateTime(timezone=True), nullable=False)
    completed_at = db.Column(sa.DateTime(timezone=True))
    __table_args__ = (sa.Index('uq_ai_review_running_activity', 'activity_id', unique=True,
                              postgresql_where=sa.text("status = 'running'"), sqlite_where=sa.text("status = 'running'")),)


class UploadSession(db.Model):
    __tablename__ = 'upload_sessions'
    id = db.Column(sa.Uuid, primary_key=True)
    user_id = db.Column(sa.Uuid, db.ForeignKey('users.id'), nullable=False, index=True)
    project_id = db.Column(sa.Uuid, db.ForeignKey('projects.id'), nullable=False)
    category = db.Column(db.Text, nullable=False)
    content_type = db.Column(db.Text, nullable=False)
    sha256 = db.Column(db.Text, nullable=False)
    total_bytes = db.Column(sa.Integer, nullable=False)
    received_bytes = db.Column(sa.Integer, nullable=False, default=0)
    status = db.Column(db.Text, nullable=False, default='uploading')
    used_by = db.Column(sa.Uuid, db.ForeignKey('activities.id'))
    expires_at = db.Column(sa.DateTime(timezone=True), nullable=False)
    created_at = db.Column(sa.DateTime(timezone=True), nullable=False, server_default=now)


class UploadChunk(db.Model):
    __tablename__ = 'upload_chunks'
    upload_id = db.Column(sa.Uuid, db.ForeignKey('upload_sessions.id', ondelete='CASCADE'), primary_key=True)
    offset = db.Column(sa.Integer, primary_key=True)
    data = db.Column(sa.LargeBinary, nullable=False)


class Notification(db.Model):
    __tablename__ = 'notifications'
    id = db.Column(sa.Uuid, primary_key=True, default=uuid.uuid4)
    user_id = db.Column(sa.Uuid, db.ForeignKey('users.id'), nullable=False, index=True)
    activity_id = db.Column(sa.Uuid, db.ForeignKey('activities.id'), nullable=False)
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(sa.DateTime(timezone=True), nullable=False, server_default=now)
    read_at = db.Column(sa.DateTime(timezone=True))


class EmailOutbox(db.Model):
    __tablename__ = 'email_outbox'
    id = db.Column(sa.Uuid, primary_key=True, default=uuid.uuid4)
    notification_id = db.Column(sa.Uuid, db.ForeignKey('notifications.id'), nullable=False, unique=True)
    status = db.Column(db.Text, nullable=False, default='pending')
    attempts = db.Column(sa.Integer, nullable=False, default=0)
    next_attempt_at = db.Column(sa.DateTime(timezone=True), nullable=False)
    sent_at = db.Column(sa.DateTime(timezone=True))


class PasswordReset(db.Model):
    __tablename__ = 'password_resets'
    id = db.Column(sa.Uuid, primary_key=True, default=uuid.uuid4)
    user_id = db.Column(sa.Uuid, db.ForeignKey('users.id'), nullable=False)
    token_hash = db.Column(db.Text, nullable=False, unique=True)
    expires_at = db.Column(sa.DateTime(timezone=True), nullable=False)
    used_at = db.Column(sa.DateTime(timezone=True))


class RateBucket(db.Model):
    __tablename__ = 'rate_buckets'
    key = db.Column(db.Text, primary_key=True)
    count = db.Column(sa.Integer, nullable=False)
    expires_at = db.Column(sa.DateTime(timezone=True), nullable=False)
