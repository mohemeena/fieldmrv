"""Private automatically synced field drafts."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('drafts',
                    sa.Column('user_id', sa.Uuid(), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
                    sa.Column('payload', sa.JSON().with_variant(postgresql.JSONB(), 'postgresql')),
                    sa.Column('revision', sa.Integer(), nullable=False),
                    sa.Column('mutation_id', sa.Uuid()),
                    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))


def downgrade():
    op.drop_table('drafts')
