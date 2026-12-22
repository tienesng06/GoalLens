"""Integration tests run in a throwaway database, never in the configured one."""

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from goallens.config import get_settings
from goallens.db.engine import make_engine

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


RAW_AND_META_TABLES = (
    "raw.events, raw.lineups, raw.matches, raw.competitions, meta.dq_results, meta.schema_drift, "
    "meta.rejected_records, meta.source_files, meta.pipeline_runs"
)


@pytest.fixture
def clean_db(engine):
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {RAW_AND_META_TABLES}"))
    return engine


def rows(engine, sql, **params):
    """Run a query and return its rows as tuples."""
    with engine.connect() as conn:
        return [tuple(r) for r in conn.execute(text(sql), params)]
