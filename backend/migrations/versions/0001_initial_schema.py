"""initial schema (runs backend/schema.sql)

Revision ID: 0001
Revises:
"""
from pathlib import Path
from alembic import op
from sqlalchemy.schema import DDL

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

SCHEMA = Path(__file__).resolve().parents[2] / "schema.sql"


def upgrade():
    # DDL preserves literal colons in SQL comments instead of treating them
    # as bind parameters (e.g. the JSON example's "min_photos":2).
    op.execute(DDL(SCHEMA.read_text()))


def downgrade():
    op.execute("""
        DROP TABLE IF EXISTS review_flags, photos, activities, sites,
                             project_members, projects, users CASCADE;
        DROP TYPE IF EXISTS flag_severity, flag_status, activity_status, user_role;
    """)
