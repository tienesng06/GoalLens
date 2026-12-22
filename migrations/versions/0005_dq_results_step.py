"""Record which build a meta.dq_results row belongs to: core (goallens transform) or marts.

Revision ID: 0005
Revises: 0004
"""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

# Earlier builds held every layer in one invocation. Labelled 'marts', the last of them stays the
# latest marts build until marts are built again; score and marts ask for a new core build first.
UPGRADE = """
ALTER TABLE meta.dq_results ADD COLUMN step text NOT NULL DEFAULT 'marts'
    CHECK (step IN ('core', 'marts'));
ALTER TABLE meta.dq_results ALTER COLUMN step DROP DEFAULT;
"""

DOWNGRADE = """
ALTER TABLE meta.dq_results DROP COLUMN step;
"""


def upgrade() -> None:
    op.execute(UPGRADE)


def downgrade() -> None:
    op.execute(DOWNGRADE)
