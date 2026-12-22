"""Create ml.model_registry and ml.shot_predictions, written by goallens train and goallens score.

Revision ID: 0006
Revises: 0005
"""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

# numeric, not double precision: the marts' xG totals are compared exactly, and a sum of doubles
# depends on the order of the rows. The CHECKs also refuse NaN, which PostgreSQL sorts above 1.
UPGRADE = """
CREATE TABLE ml.model_registry (
    model_version    text PRIMARY KEY,
    model_type       text NOT NULL,
    artifact_path    text NOT NULL,  -- relative to MODEL_DIR
    artifact_sha256  text NOT NULL CHECK (artifact_sha256 ~ '^[0-9a-f]{64}$'),
    feature_list     jsonb NOT NULL,
    training_scope   jsonb NOT NULL,
    split            jsonb NOT NULL,
    metrics          jsonb NOT NULL,
    package_versions jsonb NOT NULL,
    penalty_xg       numeric(7, 6) NOT NULL CHECK (penalty_xg BETWEEN 0 AND 1),
    baseline_xg      numeric(7, 6) NOT NULL CHECK (baseline_xg BETWEEN 0 AND 1),
    trained_at       timestamptz NOT NULL DEFAULT now(),
    is_active        boolean NOT NULL DEFAULT false
);
CREATE UNIQUE INDEX model_registry_one_active ON ml.model_registry (is_active) WHERE is_active;

-- One row per shot of core.fact_shots and version. No foreign key to core: dbt rebuilds its tables
-- (SPEC §5.3), so a dbt test checks that relationship.
CREATE TABLE ml.shot_predictions (
    shot_id            uuid NOT NULL,
    model_version      text NOT NULL REFERENCES ml.model_registry,
    predicted_xg       numeric(7, 6) NOT NULL CHECK (predicted_xg BETWEEN 0 AND 1),
    method             text NOT NULL CHECK (method IN ('model', 'penalty_rate', 'baseline_rate')),
    run_id             uuid NOT NULL REFERENCES meta.pipeline_runs,  -- the load core was built from
    core_invocation_id uuid NOT NULL,  -- the dbt build of core and features that was scored
    scored_at          timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (shot_id, model_version)
);
CREATE INDEX ON ml.shot_predictions (model_version);
"""

DOWNGRADE = """
DROP TABLE ml.shot_predictions;
DROP TABLE ml.model_registry;
"""


def upgrade() -> None:
    op.execute(UPGRADE)


def downgrade() -> None:
    op.execute(DOWNGRADE)
