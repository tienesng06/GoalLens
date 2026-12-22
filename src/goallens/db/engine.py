"""Database engine creation."""

from sqlalchemy import URL, Engine, create_engine

from goallens.config import get_settings


def make_engine(url: URL | None = None) -> Engine:
    """Create an engine for the given URL, or for the configured database."""
    return create_engine(url or get_settings().database_url, pool_pre_ping=True)
