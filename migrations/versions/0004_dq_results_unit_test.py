"""Let meta.dq_results record dbt unit tests.

Revision ID: 0004
Revises: 0003
"""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

UPGRADE = """
ALTER TABLE meta.dq_results
    DROP CONSTRAINT dq_results_resource_type_check,
    ADD CONSTRAINT dq_results_resource_type_check
        CHECK (resource_type IN ('test', 'unit_test', 'model', 'seed', 'invocation'));
"""

# Existing unit tests become plain tests: unique_id keeps its 'unit_test.' prefix, nothing is lost.
DOWNGRADE = """
UPDATE meta.dq_results SET resource_type = 'test' WHERE resource_type = 'unit_test';
ALTER TABLE meta.dq_results
    DROP CONSTRAINT dq_results_resource_type_check,
    ADD CONSTRAINT dq_results_resource_type_check
        CHECK (resource_type IN ('test', 'model', 'seed', 'invocation'));
"""


def upgrade() -> None:
    op.execute(UPGRADE)


def downgrade() -> None:
    op.execute(DOWNGRADE)
