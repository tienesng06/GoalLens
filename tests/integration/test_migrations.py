import pytest
from alembic import command
from sqlalchemy import inspect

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
