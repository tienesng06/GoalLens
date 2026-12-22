"""Create meta.dq_results, filled by goallens transform from dbt's run_results.json.

Revision ID: 0003
Revises: 0002
"""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

UPGRADE = """
-- One row per dbt node per build (tests, models, seeds), or one 'invocation' row when dbt left
-- no run_results.json. run_id is the latest load run, i.e. the raw data the build read.
CREATE TABLE meta.dq_results (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id        uuid NOT NULL REFERENCES meta.pipeline_runs,
    invocation_id uuid,
    unique_id     text,
    resource_type text NOT NULL CHECK (resource_type IN ('test', 'model', 'seed', 'invocation')),
    node_name     text,
    model         text,  -- for a test: the model it tests
    status        text NOT NULL CHECK (
        status IN ('pass', 'fail', 'warn', 'error', 'skipped', 'success', 'no-op')
    ),
    failures      int,
    message       text,
    executed_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON meta.dq_results (run_id);
"""

DOWNGRADE = """
DROP TABLE meta.dq_results;
"""


def upgrade() -> None:
    op.execute(UPGRADE)


def downgrade() -> None:
    op.execute(DOWNGRADE)
