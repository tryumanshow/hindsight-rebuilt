"""Stores that the tests share."""

import os
import uuid
from collections.abc import Iterator

import psycopg
import pytest
from psycopg import sql
from psycopg_pool import ConnectionPool

from hindsight_memory.store.in_process import InProcessMemoryStore
from hindsight_memory.store.migrations import migrate
from hindsight_memory.store.postgres import PostgresMemoryStore

DIMENSION = 4


@pytest.fixture
def pool() -> Iterator[ConnectionPool]:
    """Open a migrated schema of its own, dropped afterwards."""
    dsn = os.environ.get("HINDSIGHT_TEST_DSN")
    if not dsn:
        pytest.skip("HINDSIGHT_TEST_DSN is not set")
    schema = sql.Identifier(f"unit_{uuid.uuid4().hex[:12]}")
    with psycopg.connect(dsn, autocommit=True) as connection:
        connection.execute("CREATE EXTENSION IF NOT EXISTS vector SCHEMA public")
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
        options = f"-c search_path={schema.as_string(connection)},public"
        with ConnectionPool(dsn, kwargs={"options": options}, open=True, max_size=8) as opened:
            migrate(opened, DIMENSION)
            yield opened
        connection.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(schema))


@pytest.fixture(params=["in_process", "postgres"])
def store(request: pytest.FixtureRequest) -> InProcessMemoryStore | PostgresMemoryStore:
    """Give every store in turn."""
    if request.param == "in_process":
        return InProcessMemoryStore()
    return PostgresMemoryStore(request.getfixturevalue("pool"))
