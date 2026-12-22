"""Alembic entry point. Uses the application's own database settings."""

from alembic import context

from goallens.db.engine import make_engine

if context.is_offline_mode():
    raise SystemExit("offline mode is not supported; run migrations against a database")

# Tests pass their own URL through config.attributes to target a separate database.
engine = make_engine(context.config.attributes.get("url"))
with engine.connect() as connection:
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
