"""Site map settings and immutable per-photo location verification snapshots."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('sites', sa.Column('address', sa.Text()))
    op.add_column('sites', sa.Column('verification_radius_m', sa.Integer(), nullable=False, server_default='100'))
    op.add_column('photos', sa.Column('location_verification', sa.JSON().with_variant(postgresql.JSONB(), 'postgresql')))


def downgrade():
    op.drop_column('photos', 'location_verification')
    op.drop_column('sites', 'verification_radius_m')
    op.drop_column('sites', 'address')
