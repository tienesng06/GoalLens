"""Transform and marts: run dbt build and record every node's result in meta.dq_results (SPEC §8.2).

The marts need the scores, and the scores need core and features, so there are two builds with
goallens score between them.

dbt runs as a subprocess, never imported, so it can live in its own virtual environment (§9.1).
The connection reaches dbt only through environment variables taken from Settings.
"""

import json
import logging
import os
import subprocess
from pathlib import Path
from typing import NamedTuple
from uuid import UUID

from sqlalchemy import Connection, Engine, text

from goallens.config import Settings
from goallens.load import pipeline_lock

logger = logging.getLogger(__name__)

# shortcut: assumes a source checkout (repo root above src/); M5 sets it for the Airflow image.
DBT_PROJECT = Path(__file__).parents[2] / "dbt" / "goallens"
RUN_RESULTS = DBT_PROJECT / "target" / "run_results.json"
MANIFEST = DBT_PROJECT / "target" / "manifest.json"

# dbt's default (eager) indirect selection makes these two halves exact complements: a test that
# touches a mart or an ml table, even among others, runs with the marts, after the scoring.
SELECTION = {
    "core": ["--exclude", "marts", "source:ml"],
    "marts": ["--select", "marts", "source:ml"],
}

LATEST_LOAD = text("SELECT run_id FROM meta.pipeline_runs ORDER BY started_at DESC LIMIT 1")

LATEST_CORE = text("""
    SELECT d.run_id, d.invocation_id,
        count(*) FILTER (WHERE d.status IN ('fail', 'error', 'skipped')) AS problems
    FROM meta.dq_results AS d
    INNER JOIN (
        SELECT id, invocation_id FROM meta.dq_results WHERE step = 'core' ORDER BY id DESC LIMIT 1
    ) AS latest ON d.id = latest.id OR d.invocation_id = latest.invocation_id
    GROUP BY d.run_id, d.invocation_id
""")

# The active model, and whether all its predictions were made from the given core build; NULL when
# it has none. A few missing ones are left to the dbt test, which names the shots.
ACTIVE_SCORES = text("""
    SELECT r.model_version, bool_and(p.core_invocation_id = :invocation_id) AS current
    FROM ml.model_registry AS r
    LEFT JOIN ml.shot_predictions AS p USING (model_version)
    WHERE r.is_active GROUP BY r.model_version
""")

TESTS = ("test", "unit_test")

INSERT_RESULT = text("""
    INSERT INTO meta.dq_results (run_id, step, invocation_id, unique_id, resource_type,
                                 node_name, model, status, failures, message, executed_at)
    VALUES (:run_id, :step, :invocation_id, :unique_id, :resource_type, :node_name,
            :model, :status, :failures, :message, coalesce(:executed_at, now()))
""")


class TransformError(RuntimeError):
    pass


class CoreBuild(NamedTuple):
    """The latest build of core and features, and the load whose raw data it read."""

    run_id: UUID
    invocation_id: UUID


def passed_core_build(conn: Connection) -> CoreBuild:
    """The latest core build; TransformError if there is none or it failed."""
    row = conn.execute(LATEST_CORE).one_or_none()
    if row is None:
        raise TransformError("core and features have not been built yet; run make transform first")
    if row.problems:
        raise TransformError(
            f"the latest transform had {row.problems} failed or skipped nodes; "
            "fix it and run make transform again"
        )
    return CoreBuild(row.run_id, row.invocation_id)


def _dbt_env(settings: Settings) -> dict[str, str]:
    return os.environ | {
        "POSTGRES_HOST": settings.postgres_host,
        "POSTGRES_PORT": str(settings.postgres_port),
        "POSTGRES_USER": settings.postgres_user,
        "POSTGRES_PASSWORD": settings.postgres_password.get_secret_value(),
        "POSTGRES_DB": settings.postgres_db,
    }


def _name(unique_id: str) -> str:
    """'model.goallens.dim_match' -> 'dim_match'; 'source.goallens.raw.events' -> 'raw.events'."""
    return unique_id.split(".", 2)[2]


def _tested_model(node: dict) -> str | None:
    """The model a test checks: its attached node, or its only dependency."""
    parent = node.get("attached_node")
    if parent is None and len(node["depends_on"]["nodes"]) == 1:
        parent = node["depends_on"]["nodes"][0]
    return _name(parent) if parent else None


def result_rows(run_results: dict, manifest: dict) -> list[dict]:
    """One dq_results row per node in run_results.json."""
    nodes = manifest.get("nodes", {}) | manifest.get("unit_tests", {})
    rows = []
    for result in run_results["results"]:
        unique_id = result["unique_id"]
        node = nodes.get(unique_id, {})
        resource_type = node.get("resource_type", unique_id.split(".")[0])
        rows.append(
            {
                "invocation_id": run_results["metadata"]["invocation_id"],
                "unique_id": unique_id,
                "resource_type": resource_type,
                "node_name": node.get("name", _name(unique_id)),
                "model": _tested_model(node) if resource_type in TESTS else _name(unique_id),
                "status": result["status"],
                "failures": result.get("failures"),
                "message": result.get("message"),
                "executed_at": next(
                    (t["completed_at"] for t in result["timing"] if t["name"] == "execute"), None
                ),
            }
        )
    return rows


def _record(conn: Connection, run_id: UUID, step: str, exit_code: int | None) -> None:
    """Write dbt's results, or one 'invocation' error row if dbt left none."""
    if RUN_RESULTS.exists():
        manifest = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}
        rows = result_rows(json.loads(RUN_RESULTS.read_text()), manifest)
    else:
        rows = [
            {
                "invocation_id": None,
                "unique_id": None,
                "resource_type": "invocation",
                "node_name": "dbt build",
                "model": None,
                "status": "error",
                "failures": None,
                "message": f"dbt exited with code {exit_code} and wrote no run_results.json",
                "executed_at": None,
            }
        ]
    if rows:
        conn.execute(INSERT_RESULT, [row | {"run_id": run_id, "step": step} for row in rows])


def _build(settings: Settings, engine: Engine, run_id: UUID, step: str) -> int:
    """Run dbt build on one half of the project, record it and return dbt's exit code."""
    RUN_RESULTS.unlink(missing_ok=True)  # a stale file would be recorded as this build
    exit_code = None
    try:
        exit_code = subprocess.run(
            ["dbt", "build", "--profiles-dir", ".", *SELECTION[step]],
            cwd=DBT_PROJECT,
            env=_dbt_env(settings),
            check=False,
        ).returncode
    except FileNotFoundError:
        raise TransformError("dbt is not installed; run uv sync") from None
    finally:
        with engine.begin() as conn:
            _record(conn, run_id, step, exit_code)
    logger.info("dbt build (%s) exited with code %s; see meta.dq_results", step, exit_code)
    return exit_code


def run_transform(settings: Settings, engine: Engine) -> int:
    """Build and test staging, core and features; return dbt's exit code (0 when all tests pass).

    Raises LoadLocked if another pipeline command is running, TransformError if nothing has been
    loaded yet or dbt cannot be started.
    """
    with pipeline_lock(engine) as lock_conn:
        run_id = lock_conn.scalar(LATEST_LOAD)
        if run_id is None:
            raise TransformError("no load run found; run goallens load first")
        lock_conn.commit()  # hold only the session lock during the build, not a transaction
        return _build(settings, engine, run_id, "core")


def run_marts(settings: Settings, engine: Engine) -> int:
    """Build and test the marts; return dbt's exit code.

    The rows get the core build's run_id: the marts show that load's data, even if a newer load has
    not been transformed yet. Raises TransformError unless the latest core build passed and the
    active model, if any, has scored it.
    """
    with pipeline_lock(engine) as lock_conn:
        core = passed_core_build(lock_conn)
        active = lock_conn.execute(ACTIVE_SCORES, {"invocation_id": core.invocation_id})
        if (scores := active.one_or_none()) and not scores.current:
            raise TransformError(
                f"the active model {scores.model_version} has not scored the latest transform; "
                "run make score first"
            )
        lock_conn.commit()
        return _build(settings, engine, core.run_id, "marts")
