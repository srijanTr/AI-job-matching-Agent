"""Database engine, session factory and declarative base.

Works with PostgreSQL in production (docker-compose) and SQLite locally so
the project runs with zero setup.  All models are portable across both.
"""
from __future__ import annotations

from sqlalchemy import create_engine, delete, event, func, inspect, select, true
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import settings


class Base(DeclarativeBase):
    """Shared declarative base for all ORM models."""


def _make_engine():
    url = settings.database_url
    if url.startswith("sqlite"):
        return create_engine(url, connect_args={"check_same_thread": False}, echo=False)
    if settings.on_vercel:
        # Instances freeze between requests, so pooled connections go stale and
        # pile up. Use the provider's pooled connection string instead.
        return create_engine(url, poolclass=NullPool, echo=False)
    return create_engine(url, pool_pre_ping=True, echo=False)


engine = _make_engine()

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


@event.listens_for(engine, "connect")
def _set_sqlite_pragmas(dbapi_connection, _record):
    """Enable foreign-key enforcement on SQLite (off by default)."""
    if settings.database_url.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def get_db():
    """FastAPI dependency that yields a scoped database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all tables.  Alembic migrations are the production path."""
    from app.models import auth, user, resume, job, tracker, ai, system  # noqa: F401

    Base.metadata.create_all(bind=engine)
    for table in (job.JobMatch.__table__, system.Notification.__table__):
        _add_missing_unique_indexes(table)


def _add_missing_unique_indexes(table) -> None:
    """Upgrade databases created before these unique indexes existed.

    Keeps only the newest of the rows an index calls duplicates, because the
    index cannot be created while there are any.
    """
    with engine.begin() as conn:
        existing = {i["name"] for i in inspect(conn).get_indexes(table.name)}
        for index in table.indexes:
            if not index.unique or index.name in existing:
                continue
            where = index.dialect_options[engine.dialect.name]["where"]
            covered = true() if where is None else where
            newest = select(func.max(table.c.id)).where(covered).group_by(*index.columns)
            conn.execute(delete(table).where(covered, table.c.id.not_in(newest)))
            index.create(conn)
