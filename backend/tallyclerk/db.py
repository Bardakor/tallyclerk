"""One engine, two ways to connect: to write, and to read without being able to write."""

from collections.abc import Iterator
from contextlib import contextmanager
from functools import cache
from typing import Any

from sqlalchemy import Connection, Engine, create_engine, event, text
from sqlalchemy.pool import NullPool

from tallyclerk.config import settings


@cache
def engine(url: str | None = None) -> Engine:
    url = url or settings().database_url
    # The values of a query hold the run's id, so an error message leaves them out.
    if url.startswith("sqlite"):
        sqlite = create_engine(url, connect_args={"timeout": 10}, hide_parameters=True)
        event.listen(sqlite, "connect", _obey_foreign_keys)
        return sqlite
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    # The host pools connections, and a serverless instance can be frozen at any time.
    return create_engine(
        url,
        poolclass=NullPool,
        connect_args={"prepare_threshold": None, "connect_timeout": 10},
        hide_parameters=True,
    )


def _obey_foreign_keys(connection: Any, record: Any) -> None:
    connection.execute("PRAGMA foreign_keys = ON")


@contextmanager
def writing() -> Iterator[Connection]:
    with engine().begin() as connection:
        yield connection


@contextmanager
def reading() -> Iterator[Connection]:
    """The database itself refuses writes on this connection."""
    with engine().connect() as connection:
        if connection.dialect.name == "sqlite":
            connection.execute(text("PRAGMA query_only = ON"))
            try:
                yield connection
            finally:
                connection.rollback()
                connection.execute(text("PRAGMA query_only = OFF"))
        else:
            connection.execute(text("SET TRANSACTION READ ONLY"))
            yield connection
            connection.rollback()
