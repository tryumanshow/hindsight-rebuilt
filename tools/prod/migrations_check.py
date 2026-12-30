"""Make the schema, remove it and make it again, and look at the tables after each step."""

import json
from collections.abc import Callable

from databases import open_schema, temporary_schema
from psycopg_pool import ConnectionPool

from hindsight_memory.store.migrations import drop_schema, migrate

DIMENSION = 8


def list_columns(pool: ConnectionPool) -> list[tuple[object, ...]]:
    """Return every column and index the schema holds."""
    with pool.connection() as connection:
        columns = connection.execute(
            "SELECT table_name, column_name, data_type FROM information_schema.columns"
            " WHERE table_schema = current_schema() ORDER BY 1, 2"
        ).fetchall()
        indexes = connection.execute(
            "SELECT tablename, indexname, 'index' FROM pg_indexes WHERE schemaname = current_schema() ORDER BY 1, 2"
        ).fetchall()
    return [*columns, *indexes]


def main() -> None:
    """Print one EVIDENCE line."""
    with temporary_schema() as schema, open_schema(schema) as pool:
        steps: list[Callable[[], object]] = [
            lambda: migrate(pool, DIMENSION),
            lambda: migrate(pool, DIMENSION),
            lambda: drop_schema(pool),
            lambda: migrate(pool, DIMENSION),
        ]
        seen = []
        for step in steps:
            step()
            seen.append(list_columns(pool))
    first, repeated, removed, again = seen
    failed = sum([not first, repeated != first, bool(removed), again != first])
    print("EVIDENCE " + json.dumps({"steps": len(steps), "failed_steps": failed}))


if __name__ == "__main__":
    main()
