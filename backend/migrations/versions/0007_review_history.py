"""Stable human flags, append-only review timeline, linked corrections."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('activities', sa.Column('correction_of', sa.Uuid()))
    op.create_foreign_key('fk_activity_correction', 'activities', 'activities', ['correction_of'], ['id'])
    op.create_unique_constraint('uq_activity_correction', 'activities', ['correction_of'])
    op.add_column('review_flags', sa.Column('source', sa.Text(), nullable=False, server_default='legacy'))
    op.add_column('review_flags', sa.Column('created_by', sa.Uuid()))
    op.create_foreign_key('fk_flag_creator', 'review_flags', 'users', ['created_by'], ['id'])
    op.execute("UPDATE review_flags SET source = 'system' WHERE rule_code LIKE 'PHOTO_GPS_%'")
    op.create_table('review_events',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('activity_id', sa.Uuid(), sa.ForeignKey('activities.id', ondelete='CASCADE'), nullable=False),
        sa.Column('revision', sa.Integer(), nullable=False),
        sa.Column('actor_id', sa.Uuid(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('actor_name', sa.Text(), nullable=False), sa.Column('action', sa.Text(), nullable=False),
        sa.Column('details', sa.JSON().with_variant(postgresql.JSONB(), 'postgresql'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint('activity_id', 'revision', name='uq_review_event_revision'))
    op.create_index('ix_review_events_activity_id', 'review_events', ['activity_id'])


def downgrade():
    op.drop_table('review_events')
    op.drop_constraint('fk_flag_creator', 'review_flags', type_='foreignkey')
    op.drop_column('review_flags', 'created_by')
    op.drop_column('review_flags', 'source')
    op.drop_constraint('uq_activity_correction', 'activities', type_='unique')
    op.drop_constraint('fk_activity_correction', 'activities', type_='foreignkey')
    op.drop_column('activities', 'correction_of')
