"""Report review assignments and secure email invitations."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('activities', sa.Column('reviewer_id', sa.Uuid(), sa.ForeignKey('users.id', name='fk_activity_reviewer')))
    op.add_column('activities', sa.Column('review_note', sa.Text()))
    op.add_column('activities', sa.Column('review_revision', sa.Integer(), nullable=False, server_default='0'))
    op.create_table('invitations',
        sa.Column('id', sa.Uuid(), primary_key=True), sa.Column('email', sa.Text(), nullable=False),
        sa.Column('role', sa.Text(), nullable=False),
        sa.Column('project_ids', sa.JSON().with_variant(postgresql.JSONB(), 'postgresql'), nullable=False),
        sa.Column('token_hash', sa.Text(), nullable=False, unique=True),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('accepted_at', sa.DateTime(timezone=True)),
        sa.Column('created_by', sa.Uuid(), sa.ForeignKey('users.id'), nullable=False))


def downgrade():
    op.drop_table('invitations')
    op.drop_constraint('fk_activity_reviewer', 'activities', type_='foreignkey')
    for column in ('review_revision', 'review_note', 'reviewer_id'):
        op.drop_column('activities', column)
