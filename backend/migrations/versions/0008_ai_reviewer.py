"""Optional advisory AI reviews with idempotent requests and a bounded running lease."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
revision = '0008'
down_revision = '0007'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('ai_review_runs',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('activity_id', sa.Uuid(), sa.ForeignKey('activities.id', ondelete='CASCADE'), nullable=False),
        sa.Column('requested_by', sa.Uuid(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('input_revision', sa.Integer(), nullable=False),
        sa.Column('input_digest', sa.Text(), nullable=False),
        sa.Column('model', sa.Text(), nullable=False), sa.Column('prompt_version', sa.Text(), nullable=False),
        sa.Column('include_photos', sa.Boolean(), nullable=False), sa.Column('status', sa.Text(), nullable=False),
        sa.Column('summary', sa.Text()), sa.Column('findings', sa.JSON().with_variant(postgresql.JSONB(), 'postgresql'), nullable=False),
        sa.Column('response_id', sa.Text()), sa.Column('error_code', sa.Text()),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True)))
    op.create_index('ix_ai_review_runs_activity_id', 'ai_review_runs', ['activity_id'])
    op.create_index('uq_ai_review_running_activity', 'ai_review_runs', ['activity_id'], unique=True,
                    postgresql_where=sa.text("status = 'running'"), sqlite_where=sa.text("status = 'running'"))


def downgrade():
    op.drop_table('ai_review_runs')
