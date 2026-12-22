"""Integration tests run in a throwaway database, never in the configured one."""

import shutil
import subprocess
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from goallens.config import get_settings
from goallens.db import repository
from goallens.db.engine import make_engine
from goallens.extract import landing_dir
from goallens.load import run_load
from goallens.transform import DBT_PROJECT, _dbt_env, run_marts, run_transform
from tests.conftest import FIXTURES

ROOT = Path(__file__).parents[2]


@pytest.fixture(scope="session")
def test_db_url():
    base = get_settings().database_url
    name = f"{base.database}_test"
    admin = make_engine(base).execution_options(isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    yield base.set(database=name)
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))
    admin.dispose()


@pytest.fixture(scope="session")
def alembic_config(test_db_url):
    config = Config(ROOT / "alembic.ini")
    config.attributes["url"] = test_db_url
    return config


@pytest.fixture(scope="session")
def engine(test_db_url, alembic_config):
    command.upgrade(alembic_config, "head")
    engine = make_engine(test_db_url)
    yield engine
    engine.dispose()


ALEMBIC_TABLES = (
    "ml.shot_predictions, ml.model_registry, raw.events, raw.lineups, raw.matches, "
    "raw.competitions, meta.dq_results, meta.schema_drift, meta.rejected_records, "
    "meta.source_files, meta.pipeline_runs"
)


@pytest.fixture
def clean_db(engine):
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {ALEMBIC_TABLES}"))
    return engine


def rows(engine, sql, **params):
    """Run a query and return its rows as tuples."""
    with engine.connect() as conn:
        return [tuple(r) for r in conn.execute(text(sql), params)]


@pytest.fixture(scope="module")
def settings(test_db_url, tmp_path_factory):
    assert test_db_url.database.endswith("_test")
    values = {
        "data_root": tmp_path_factory.mktemp("data"),
        "statsbomb_commit_sha": "a" * 40,
        "scope": "2:27",
        "train_scope": "2:27",
        "postgres_db": test_db_url.database,
    }
    return get_settings().model_copy(update=values)


@pytest.fixture(scope="module")
def built(engine, settings):
    """Load the fixtures, run transform and marts once and return their exit codes.

    dbt's schemas are dropped afterwards: the staging views depend on raw
    tables and would block alembic downgrade in other tests.
    """
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {ALEMBIC_TABLES}"))
    shutil.copytree(FIXTURES, landing_dir(settings), dirs_exist_ok=True)
    assert run_load(settings, engine)["status"] == "success"
    yield run_transform(settings, engine), run_marts(settings, engine)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA IF EXISTS staging, core, features, marts CASCADE"))


def dbt(settings, *args) -> int:
    """Run dbt on the throwaway database without recording it; return its exit code."""
    command = ["dbt", *args, "--profiles-dir", "."]
    return subprocess.run(command, cwd=DBT_PROJECT, env=_dbt_env(settings), check=False).returncode


@pytest.fixture(scope="module")
def full_season(built, engine, settings):
    """Rebuild with a 2-team, 2-match season expected, so the fixture season becomes full.

    The official-table tests are left out: the fixture teams are not in the real table. They have
    their own tests in test_official_table.py.
    """
    with engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE core.expected_season_matches SET teams = 2, expected_matches = 2 "
                "WHERE competition_id = 2 AND season_id = 27"
            )
        )
    official = ("assert_league_table_matches_official", "assert_official_table_is_complete")
    exit_code = dbt(
        settings, "build", "--select", "dim_competition_season+", "--exclude", *official
    )
    assert exit_code == 0


def latest_results(engine):
    """(node_name, resource_type, status) of the latest build of each step."""
    return list(
        repository.latest_build(engine)[["node_name", "resource_type", "status"]].itertuples(
            index=False, name=None
        )
    )
