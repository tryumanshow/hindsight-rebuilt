"""Creates and upgrades the PostgreSQL schema."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, Final, LiteralString

import psycopg
from psycopg import sql
from psycopg.rows import tuple_row
from psycopg_pool import ConnectionPool

from hindsight_memory.core.checks import checked, require_positive
from hindsight_memory.core.errors import StoreError

__all__ = ["begin", "drop_schema", "migrate"]


_LOCK_KEY: Final = 0x68696E64  # [ours] any fixed number that other programs in the database do not lock

# One entry per schema version, only ever appended to once it is released. `{dimension}` is the size of an embedding.
_VERSIONS: Final[tuple[LiteralString, ...]] = (
    """
    CREATE TABLE banks (
        bank_id text PRIMARY KEY,
        name text NOT NULL,
        skepticism smallint NOT NULL,
        literalism smallint NOT NULL,
        empathy smallint NOT NULL,
        bias_strength double precision NOT NULL,
        background text NOT NULL
    );
    CREATE TABLE entities (
        bank_id text NOT NULL REFERENCES banks ON DELETE CASCADE,
        entity_id text NOT NULL,
        name text NOT NULL,
        name_key text NOT NULL,
        entity_type text NOT NULL,
        last_seen timestamptz NOT NULL,
        mentions bigint NOT NULL DEFAULT 0,
        observed bigint NOT NULL DEFAULT 0,
        claimed bigint NOT NULL DEFAULT 0,
        leased_until timestamptz,
        PRIMARY KEY (bank_id, entity_id),
        UNIQUE (bank_id, name_key)
    );
    CREATE INDEX entities_stale ON entities (bank_id, entity_id) WHERE mentions > observed;
    CREATE TABLE facts (
        bank_id text NOT NULL REFERENCES banks ON DELETE CASCADE,
        fact_id text NOT NULL,
        network text NOT NULL,
        text text NOT NULL,
        words text[] NOT NULL,
        embedding vector({dimension}) NOT NULL,
        mentioned_at timestamptz NOT NULL,
        occurred_start timestamptz,
        occurred_end timestamptz,
        event_time timestamptz NOT NULL,
        confidence double precision,
        context text NOT NULL,
        entity_ids text[] NOT NULL,
        batch_id text NOT NULL,
        position bigint GENERATED ALWAYS AS IDENTITY,
        PRIMARY KEY (bank_id, fact_id)
    );
    CREATE INDEX facts_embedding ON facts USING hnsw (embedding vector_cosine_ops);
    CREATE INDEX facts_words ON facts USING gin (words);
    CREATE INDEX facts_entities ON facts USING gin (entity_ids);
    CREATE INDEX facts_time ON facts (bank_id, network, event_time);
    -- The official mode compares facts by when they began, over the whole bank.
    CREATE INDEX facts_start ON facts (bank_id, coalesce(occurred_start, mentioned_at));
    -- Apart from the facts: a change to a fact also rewrites its entry in the vector index, and every recall counts.
    CREATE TABLE fact_reads (
        bank_id text NOT NULL,
        fact_id text NOT NULL,
        access_count bigint NOT NULL,
        PRIMARY KEY (bank_id, fact_id),
        FOREIGN KEY (bank_id, fact_id) REFERENCES facts ON DELETE CASCADE
    );
    CREATE TABLE causal_links (
        bank_id text NOT NULL,
        source_id text NOT NULL,
        target_id text NOT NULL,
        relation text NOT NULL,
        weight double precision NOT NULL,
        position bigint GENERATED ALWAYS AS IDENTITY,
        FOREIGN KEY (bank_id, source_id) REFERENCES facts ON DELETE CASCADE,
        FOREIGN KEY (bank_id, target_id) REFERENCES facts ON DELETE CASCADE
    );
    CREATE INDEX causal_links_source ON causal_links (bank_id, source_id);
    CREATE INDEX causal_links_target ON causal_links (bank_id, target_id);
    """,
    """
    CREATE TABLE transcripts (
        bank_id text NOT NULL REFERENCES banks ON DELETE CASCADE,
        batch_id text NOT NULL,
        text text NOT NULL,
        PRIMARY KEY (bank_id, batch_id)
    );
    """,
    # Opinions stored without a confidence get the UNRATED_OPINION_CONFIDENCE of this version.
    """
    UPDATE facts SET confidence = 0.5 WHERE network = 'opinion' AND confidence IS NULL;
    """,
)


@checked
@contextmanager
def begin(pool: ConnectionPool) -> Iterator[psycopg.Connection[Any]]:
    """Run one transaction, also on a pool whose connections commit every statement by themselves.

    Args:
        pool: The connections.

    Yields:
        A connection. What it wrote is undone when the block raises.

    """
    with pool.connection() as connection, connection.transaction():
        yield connection


@checked
def migrate(pool: ConnectionPool, dimension: int, embedding_model: str = "") -> int:
    """Bring the database to the newest schema. Safe to call from several processes at once.

    Args:
        pool: The connections.
        dimension: Components of an embedding. It is fixed when the schema is first made.
        embedding_model: What makes the embeddings, fixed when it is first given. Vectors of two models do not compare.

    Returns:
        The schema version.

    Raises:
        StoreError: The schema was made for vectors of another size or model, or by a newer version of this package.

    """
    require_positive("dimension", dimension)
    try:
        with begin(pool) as connection, connection.cursor(row_factory=tuple_row) as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", (_LOCK_KEY,))
            cursor.execute("CREATE EXTENSION IF NOT EXISTS vector")
            cursor.execute(
                "CREATE TABLE IF NOT EXISTS hindsight_schema (version int, dimension int, embedding_model text)"
            )
            found = cursor.execute("SELECT version, dimension, embedding_model FROM hindsight_schema").fetchone()
            version, made_for, made_by = found or (0, dimension, embedding_model)
            if version > len(_VERSIONS):
                raise StoreError(f"the schema has version {version}, this package knows {len(_VERSIONS)}")
            if made_for != dimension:
                raise StoreError(f"the schema holds vectors of {made_for} components, not {dimension}")
            if made_by and embedding_model and made_by != embedding_model:
                raise StoreError(f"the schema holds vectors of {made_by}, not of {embedding_model}")
            for statements in _VERSIONS[version:]:
                cursor.execute(sql.SQL(statements).format(dimension=sql.Literal(dimension)))
            cursor.execute("DELETE FROM hindsight_schema")
            cursor.execute(
                "INSERT INTO hindsight_schema VALUES (%s, %s, %s)",
                (len(_VERSIONS), dimension, made_by or embedding_model),
            )
    except psycopg.Error as error:
        raise StoreError(f"could not migrate the database: {error}") from error
    return len(_VERSIONS)


@checked
def drop_schema(pool: ConnectionPool) -> None:
    """Undo `migrate`: remove every table it made, and with them every bank. The `vector` extension stays.

    Args:
        pool: The connections.

    Raises:
        StoreError: The database refused.

    """
    try:
        with begin(pool) as connection:
            connection.execute("SELECT pg_advisory_xact_lock(%s)", (_LOCK_KEY,))
            connection.execute(
                "DROP TABLE IF EXISTS transcripts, causal_links, fact_reads, facts, entities, banks, hindsight_schema"
            )
    except psycopg.Error as error:
        raise StoreError(f"could not remove the schema: {error}") from error
