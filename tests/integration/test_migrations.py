import pytest
from alembic import command
from sqlalchemy import inspect, text

from tests.integration.conftest import rows

pytestmark = pytest.mark.integration

ALEMBIC_SCHEMAS = {"meta", "raw", "ml"}
DBT_SCHEMAS = {"staging", "core", "features", "marts"}


def test_migrations_create_only_alembic_owned_schemas(engine):
    schemas = set(inspect(engine).get_schema_names())
    assert schemas >= ALEMBIC_SCHEMAS
    assert not schemas & DBT_SCHEMAS


def test_migrations_can_be_reversed_and_reapplied(engine, alembic_config):
    command.downgrade(alembic_config, "base")
    assert not ALEMBIC_SCHEMAS & set(inspect(engine).get_schema_names())
    command.upgrade(alembic_config, "head")
    assert set(inspect(engine).get_schema_names()) >= ALEMBIC_SCHEMAS


def test_downgrade_keeps_recorded_unit_tests(clean_db, alembic_config):
    unique_id = "unit_test.goallens.mart_league_table.ties"
    with clean_db.begin() as conn:
        run_id = conn.scalar(
            text("""
                INSERT INTO meta.pipeline_runs (run_id, commit_sha, scope, status, finished_at)
                VALUES (gen_random_uuid(), repeat('a', 40), '[]', 'success', now())
                RETURNING run_id
            """)
        )
        conn.execute(
            text("""
                INSERT INTO meta.dq_results (run_id, unique_id, resource_type, status)
                VALUES (:run_id, :unique_id, 'unit_test', 'pass')
            """),
            {"run_id": run_id, "unique_id": unique_id},
        )
    command.downgrade(alembic_config, "0003")
    try:
        kept = rows(clean_db, "SELECT unique_id, resource_type FROM meta.dq_results")
        assert kept == [(unique_id, "test")]
    finally:
        command.upgrade(alembic_config, "head")
