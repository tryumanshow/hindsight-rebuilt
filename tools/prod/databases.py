"""A database schema of its own for a check, removed afterwards."""

import os
import uuid
from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from psycopg import sql
from psycopg_pool import ConnectionPool

DSN_VARIABLE = "HINDSIGHT_TEST_DSN"


def open_schema(schema: str, size: int = 8) -> ConnectionPool:
    """Return connections that only see ``schema`` and the shared extensions."""
    options = f'-c search_path="{schema}",public'
    return ConnectionPool(os.environ[DSN_VARIABLE], kwargs={"options": options}, open=True, min_size=1, max_size=size)


@contextmanager
def temporary_schema() -> Iterator[str]:
    """Give the name of an empty schema."""
    schema = f"check_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(os.environ[DSN_VARIABLE], autocommit=True) as connection:
        connection.execute("CREATE EXTENSION IF NOT EXISTS vector SCHEMA public")
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            yield schema
        finally:
            connection.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
