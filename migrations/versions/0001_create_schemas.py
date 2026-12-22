"""Create the Alembic-owned schemas.

dbt owns staging, core, features and marts and creates them itself (SPEC §5.3).

Revision ID: 0001
Revises:
"""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

SCHEMAS = ("meta", "raw", "ml")


def upgrade() -> None:
    for schema in SCHEMAS:
        op.execute(f"CREATE SCHEMA {schema}")


def downgrade() -> None:
    # No CASCADE: refuse to drop a schema that still contains objects.
    for schema in reversed(SCHEMAS):
        op.execute(f"DROP SCHEMA {schema}")
