"""Create the run bookkeeping (meta) and raw source tables.

meta.dq_results is created in M2, together with the dbt build that fills it.

Revision ID: 0002
Revises: 0001
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

UPGRADE = """
CREATE TABLE meta.pipeline_runs (
    run_id      uuid PRIMARY KEY,
    trigger     text NOT NULL DEFAULT 'cli' CHECK (trigger IN ('cli', 'airflow')),
    commit_sha  char(40) NOT NULL,
    scope       jsonb NOT NULL,
    started_at  timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz,
    status      text NOT NULL CHECK (status IN ('running', 'success', 'failed')),
    stats       jsonb NOT NULL DEFAULT '{}',
    CHECK ((status = 'running') = (finished_at IS NULL))
);

-- One row per distinct file content. The same content seen again at another commit reuses the
-- row, so commit_sha and loaded_run_id record where and when the content was first seen.
CREATE TABLE meta.source_files (
    source_file_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    file_path      text NOT NULL,
    commit_sha     char(40) NOT NULL,
    sha256         char(64) NOT NULL,
    size_bytes     bigint NOT NULL,
    entity         text NOT NULL CHECK (entity IN ('competitions', 'matches', 'events', 'lineups')),
    match_id       bigint,
    retrieved_at   timestamptz NOT NULL,
    loaded_run_id  uuid NOT NULL REFERENCES meta.pipeline_runs,
    UNIQUE (file_path, sha256)
);

CREATE TABLE meta.rejected_records (
    id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id         uuid NOT NULL REFERENCES meta.pipeline_runs,
    stage          text NOT NULL CHECK (stage IN ('extract', 'load', 'transform')),
    source_file_id bigint REFERENCES meta.source_files,
    record_key     text,
    reason_code    text NOT NULL,
    details        jsonb NOT NULL DEFAULT '{}',
    created_at     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE meta.schema_drift (
    id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id         uuid NOT NULL REFERENCES meta.pipeline_runs,
    entity         text NOT NULL,
    key_path       text NOT NULL,
    change         text NOT NULL CHECK (change IN ('new', 'missing')),
    source_file_id bigint NOT NULL REFERENCES meta.source_files
);

CREATE TABLE raw.competitions (
    competition_id int NOT NULL,
    season_id      int NOT NULL,
    payload        jsonb NOT NULL,
    source_file_id bigint NOT NULL REFERENCES meta.source_files,
    loaded_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (competition_id, season_id)
);

-- events_file_id, lineups_file_id and run_id change in the same transaction as the match's
-- events and lineups, so they always name the version of the match that is loaded.
CREATE TABLE raw.matches (
    match_id        bigint PRIMARY KEY,
    competition_id  int NOT NULL,
    season_id       int NOT NULL,
    last_updated    timestamp,  -- the source gives no time zone
    payload         jsonb NOT NULL,
    source_file_id  bigint NOT NULL REFERENCES meta.source_files,
    events_file_id  bigint NOT NULL REFERENCES meta.source_files,
    lineups_file_id bigint NOT NULL REFERENCES meta.source_files,
    run_id          uuid NOT NULL REFERENCES meta.pipeline_runs,
    loaded_at       timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (competition_id, season_id) REFERENCES raw.competitions
);

CREATE TABLE raw.lineups (
    match_id       bigint NOT NULL REFERENCES raw.matches,
    team_id        int NOT NULL,
    payload        jsonb NOT NULL,
    source_file_id bigint NOT NULL REFERENCES meta.source_files,
    loaded_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (match_id, team_id)
);

-- The unique index on (match_id, event_index) also serves lookups by match_id.
CREATE TABLE raw.events (
    event_id       uuid PRIMARY KEY,
    match_id       bigint NOT NULL REFERENCES raw.matches,
    event_index    int NOT NULL,
    payload        jsonb NOT NULL,
    source_file_id bigint NOT NULL REFERENCES meta.source_files,
    loaded_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (match_id, event_index)
);
"""

DOWNGRADE = """
DROP TABLE raw.events;
DROP TABLE raw.lineups;
DROP TABLE raw.matches;
DROP TABLE raw.competitions;
DROP TABLE meta.schema_drift;
DROP TABLE meta.rejected_records;
DROP TABLE meta.source_files;
DROP TABLE meta.pipeline_runs;
"""


def upgrade() -> None:
    op.execute(UPGRADE)


def downgrade() -> None:
    op.execute(DOWNGRADE)
