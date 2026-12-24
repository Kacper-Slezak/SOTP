"""Synchronous DB sessions for Celery tasks.

The API uses async engines bound to one long-lived event loop. Celery tasks are
synchronous, and an async engine reused across `asyncio.run()` calls fails on the
second task because its pooled connections belong to a closed loop.

Engines are created on first use, so each prefork child gets its own pool instead
of inheriting sockets from the parent process.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from app.core.config import Config
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session


@lru_cache
def _engine(url: str) -> Engine:
    return create_engine(url.replace("+asyncpg", "+psycopg2"), pool_pre_ping=True)


@contextmanager
def postgres_session() -> Iterator[Session]:
    with Session(_engine(Config.POSTGRES_URL), expire_on_commit=False) as session:
        with session.begin():
            yield session


@contextmanager
def timescale_session() -> Iterator[Session]:
    with Session(_engine(Config.TIMESCALE_URL), expire_on_commit=False) as session:
        with session.begin():
            yield session
