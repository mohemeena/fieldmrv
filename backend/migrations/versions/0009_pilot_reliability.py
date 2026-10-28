"""Resumable uploads, flag targets, notifications, and account recovery."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
revision = '0009'
down_revision = '0008'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('users', sa.Column('auth_version', sa.Integer(), nullable=False, server_default='0'))
    op.add_column('activities', sa.Column('client_draft_id', sa.Uuid()))
    op.add_column('review_flags', sa.Column('evidence_refs', sa.JSON().with_variant(postgresql.JSONB(), 'postgresql'), nullable=False, server_default='[]'))
    op.create_table('upload_sessions',
        sa.Column('id', sa.Uuid(), primary_key=True), sa.Column('user_id', sa.Uuid(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('project_id', sa.Uuid(), sa.ForeignKey('projects.id'), nullable=False),
        sa.Column('category', sa.Text(), nullable=False), sa.Column('content_type', sa.Text(), nullable=False),
        sa.Column('sha256', sa.Text(), nullable=False), sa.Column('total_bytes', sa.Integer(), nullable=False),
        sa.Column('received_bytes', sa.Integer(), nullable=False), sa.Column('status', sa.Text(), nullable=False),
        sa.Column('used_by', sa.Uuid(), sa.ForeignKey('activities.id')), sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    op.create_index('ix_upload_sessions_user_id', 'upload_sessions', ['user_id'])
    op.create_table('upload_chunks', sa.Column('upload_id', sa.Uuid(), sa.ForeignKey('upload_sessions.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('offset', sa.Integer(), primary_key=True), sa.Column('data', sa.LargeBinary(), nullable=False))
    op.create_table('notifications',
        sa.Column('id', sa.Uuid(), primary_key=True), sa.Column('user_id', sa.Uuid(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('activity_id', sa.Uuid(), sa.ForeignKey('activities.id'), nullable=False), sa.Column('message', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()), sa.Column('read_at', sa.DateTime(timezone=True)))
    op.create_index('ix_notifications_user_id', 'notifications', ['user_id'])
    op.create_table('email_outbox',
        sa.Column('id', sa.Uuid(), primary_key=True), sa.Column('notification_id', sa.Uuid(), sa.ForeignKey('notifications.id'), nullable=False, unique=True),
        sa.Column('status', sa.Text(), nullable=False), sa.Column('attempts', sa.Integer(), nullable=False),
        sa.Column('next_attempt_at', sa.DateTime(timezone=True), nullable=False), sa.Column('sent_at', sa.DateTime(timezone=True)))
    op.create_table('password_resets',
        sa.Column('id', sa.Uuid(), primary_key=True), sa.Column('user_id', sa.Uuid(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('token_hash', sa.Text(), nullable=False, unique=True), sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('used_at', sa.DateTime(timezone=True)))
    op.create_table('rate_buckets', sa.Column('key', sa.Text(), primary_key=True), sa.Column('count', sa.Integer(), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False))
    op.create_index('ix_photos_sha256', 'photos', ['sha256'])


def downgrade():
    for name in ('rate_buckets', 'password_resets', 'email_outbox', 'notifications', 'upload_chunks', 'upload_sessions'):
        op.drop_table(name)
    op.drop_index('ix_photos_sha256', table_name='photos')
    op.drop_column('review_flags', 'evidence_refs')
    op.drop_column('activities', 'client_draft_id')
    op.drop_column('users', 'auth_version')
