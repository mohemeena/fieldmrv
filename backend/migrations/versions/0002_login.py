"""Add database login identities and interface roles, preserving existing records."""
from alembic import op
import sqlalchemy as sa

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('users', sa.Column('username', sa.Text(), nullable=True))
    op.create_unique_constraint('uq_users_username', 'users', ['username'])
    op.add_column('users', sa.Column('role', sa.Text(), nullable=False, server_default='field_worker'))
    op.create_check_constraint('ck_users_role', 'users', "role IN ('manager', 'field_worker')")
    op.execute("UPDATE users SET role = 'manager' WHERE id IN (SELECT user_id FROM project_members WHERE role = 'manager')")


def downgrade():
    op.drop_constraint('ck_users_role', 'users', type_='check')
    op.drop_column('users', 'role')
    op.drop_constraint('uq_users_username', 'users', type_='unique')
    op.drop_column('users', 'username')
