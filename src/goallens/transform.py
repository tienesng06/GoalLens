"""Transform: run dbt build and record every node's result in meta.dq_results (SPEC §8.2).

dbt runs as a subprocess, never imported, so it can live in its own virtual environment (§9.1).
The connection reaches dbt only through environment variables taken from Settings.
"""

import json
import logging
import os
import subprocess
from pathlib import Path

from sqlalchemy import Connection, Engine, text

from goallens.config import Settings
from goallens.load import pipeline_lock

logger = logging.getLogger(__name__)

# shortcut: assumes a source checkout (repo root above src/); M5 sets it for the Airflow image.
DBT_PROJECT = Path(__file__).parents[2] / "dbt" / "goallens"
RUN_RESULTS = DBT_PROJECT / "target" / "run_results.json"
MANIFEST = DBT_PROJECT / "target" / "manifest.json"

LATEST_LOAD = text("SELECT run_id FROM meta.pipeline_runs ORDER BY started_at DESC LIMIT 1")

TESTS = ("test", "unit_test")

INSERT_RESULT = text("""
    INSERT INTO meta.dq_results (run_id, invocation_id, unique_id, resource_type, node_name,
                                 model, status, failures, message, executed_at)
    VALUES (:run_id, :invocation_id, :unique_id, :resource_type, :node_name,
            :model, :status, :failures, :message, coalesce(:executed_at, now()))
""")


class TransformError(RuntimeError):
    pass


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


def _record(conn: Connection, run_id, exit_code: int | None) -> None:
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
        conn.execute(INSERT_RESULT, [row | {"run_id": run_id} for row in rows])


def run_transform(settings: Settings, engine: Engine) -> int:
    """Build and test the dbt models; return dbt's exit code (0 when every error test passes).

    Raises LoadLocked if a load or another transform is running, TransformError if nothing has
    been loaded yet or dbt cannot be started.
    """
    with pipeline_lock(engine) as lock_conn:
        run_id = lock_conn.scalar(LATEST_LOAD)
        if run_id is None:
            raise TransformError("no load run found; run goallens load first")
        lock_conn.commit()  # hold only the session lock during the build, not a transaction
        RUN_RESULTS.unlink(missing_ok=True)  # a stale file would be recorded as this build
        exit_code = None
        try:
            exit_code = subprocess.run(
                ["dbt", "build", "--profiles-dir", "."],
                cwd=DBT_PROJECT,
                env=_dbt_env(settings),
                check=False,
            ).returncode
        except FileNotFoundError:
            raise TransformError("dbt is not installed; run uv sync") from None
        finally:
            with engine.begin() as conn:
                _record(conn, run_id, exit_code)
        logger.info("dbt build exited with code %s; results are in meta.dq_results", exit_code)
        return exit_code
