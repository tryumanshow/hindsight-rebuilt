"""How a bank becomes rows of PostgreSQL and back. Every function runs inside a transaction that its caller opened."""

from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any, Final, LiteralString

import numpy as np
import psycopg
from psycopg.rows import DictRow

from hindsight_memory.core.errors import InvalidArgumentError, RevisionConflictError
from hindsight_memory.core.profile import BankProfile, Disposition
from hindsight_memory.core.records import CausalRelation, DateRange, Entity, EntityType, Fact, Link, LinkKind, Network
from hindsight_memory.store.contract import OBSERVED_NETWORKS, OpinionRevision, ProfileRevision

__all__: list[str] = []  # internal to the PostgreSQL store


type Cursor = psycopg.Cursor[DictRow]
type WordLister = Callable[[Fact], list[str]]  # the words by which the keyword channel finds a fact

FACT_COLUMNS: Final = (
    "f.fact_id, f.network, f.text, f.embedding::real[] AS embedding, f.mentioned_at, f.occurred_start, f.occurred_end, "
    "f.confidence, f.context, f.entity_ids, f.batch_id, coalesce((SELECT r.access_count FROM fact_reads AS r "
    "WHERE r.bank_id = f.bank_id AND r.fact_id = f.fact_id), 0) AS access_count"
)
INSERT_BANK: Final[LiteralString] = """
    INSERT INTO banks VALUES (%(bank_id)s, %(name)s, %(skepticism)s, %(literalism)s, %(empathy)s, %(bias_strength)s,
                              %(background)s)
    ON CONFLICT (bank_id) DO NOTHING
"""
REPLACE_BANK: Final[LiteralString] = INSERT_BANK.replace(
    "DO NOTHING",
    """DO UPDATE SET
        name = excluded.name, skepticism = excluded.skepticism, literalism = excluded.literalism,
        empathy = excluded.empathy, bias_strength = excluded.bias_strength, background = excluded.background""",
)


def merge_entities(cursor: Cursor, bank_id: str, entities: Sequence[Entity]) -> dict[str, str]:
    """Store entities, or find the ones that have their names. Sorted, so that two writers cannot deadlock."""
    used_ids = {}
    for entity in sorted(entities, key=lambda entity: entity.name.casefold()):
        row = cursor.execute(
            """
            INSERT INTO entities AS e (bank_id, entity_id, name, name_key, entity_type, last_seen)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (bank_id, name_key) DO UPDATE SET last_seen = greatest(e.last_seen, excluded.last_seen)
            RETURNING entity_id
            """,
            (bank_id, entity.entity_id, entity.name, entity.name.casefold(), entity.entity_type, entity.last_seen),
        ).fetchone()
        used_ids[entity.entity_id] = row["entity_id"] if row else entity.entity_id
    return used_ids


def check_entities(cursor: Cursor, bank_id: str, facts: Sequence[Fact]) -> None:
    """Refuse facts that mention an entity nobody stored."""
    mentioned = sorted({entity_id for fact in facts for entity_id in fact.entity_ids})
    found = cursor.execute(
        "SELECT count(*) AS count FROM entities WHERE bank_id = %s AND entity_id = ANY(%s)", (bank_id, mentioned)
    ).fetchone()
    if found is None or found["count"] < len(mentioned):
        raise InvalidArgumentError("facts must only mention entities that are given or already stored")


def mark_mentioned(cursor: Cursor, bank_id: str, facts: Sequence[Fact]) -> None:
    """Make the entities of world and experience facts stale. Observations summarize only those.

    It comes before the facts are written: whoever holds the entities also stores the next facts about them, so that
    the positions of the facts about one entity follow the order in which they appear to others.
    """
    mentioned = Counter(
        entity_id for fact in facts if fact.network in OBSERVED_NETWORKS for entity_id in fact.entity_ids
    )
    cursor.execute(
        """
        UPDATE entities AS e SET mentions = mentions + m.count FROM (
            SELECT entity_id, count
            FROM entities
                JOIN unnest(%(mentioned)s::text[], %(counts)s::int[]) AS n (entity_id, count) USING (entity_id)
            WHERE bank_id = %(bank_id)s
            ORDER BY name_key COLLATE "C" FOR UPDATE OF entities
        ) AS m
        WHERE e.bank_id = %(bank_id)s AND e.entity_id = m.entity_id
        """,
        {"bank_id": bank_id, "mentioned": list(mentioned), "counts": list(mentioned.values())},
    )


def list_unread(cursor: Cursor, bank_id: str, entity_id: str, count: int) -> tuple[str, ...]:
    """List the facts about an entity that were stored last, in the order they were stored."""
    rows = cursor.execute(
        """
        SELECT fact_id FROM facts WHERE bank_id = %s AND entity_ids @> ARRAY[%s] AND network = ANY(%s)
        ORDER BY position DESC LIMIT %s
        """,
        (bank_id, entity_id, list(OBSERVED_NETWORKS), count),
    ).fetchall()
    return tuple(row["fact_id"] for row in reversed(rows))


def has_profile(cursor: Cursor, bank_id: str, expected: BankProfile) -> bool:
    """Lock a profile and tell whether it is still what somebody read."""
    stored = cursor.execute("SELECT * FROM banks WHERE bank_id = %s FOR NO KEY UPDATE", (bank_id,)).fetchone()
    return stored is not None and read_profile(stored) == expected


def apply_revisions(
    cursor: Cursor, bank_id: str, revisions: Sequence[OpinionRevision | ProfileRevision], list_words: WordLister
) -> None:
    """Change the profile and opinions, or refuse all of it when one of them is no longer what was read."""
    is_current = True
    for profile in (revision for revision in revisions if isinstance(revision, ProfileRevision)):
        is_current = is_current and has_profile(cursor, bank_id, profile.before)
        cursor.execute(REPLACE_BANK, profile_values(bank_id, profile.after))
    opinions = [revision for revision in revisions if isinstance(revision, OpinionRevision)]
    # In order of id, so that two writers cannot wait for each other.
    for opinion in sorted(opinions, key=lambda revision: revision.before.fact_id):
        is_current = is_current and replace_opinion(cursor, bank_id, opinion, list_words)
    if not is_current:
        raise RevisionConflictError("the bank was changed while a revision was worked out")


def replace_opinion(cursor: Cursor, bank_id: str, revision: OpinionRevision, list_words: WordLister) -> bool:
    """Replace an opinion if it is still what somebody read."""
    changed = cursor.execute(
        """
        UPDATE facts SET text = %(text)s, words = %(words)s, embedding = %(embedding)s::real[]::vector,
            confidence = %(confidence)s, mentioned_at = %(mentioned_at)s, occurred_start = %(occurred_start)s,
            occurred_end = %(occurred_end)s, event_time = %(event_time)s, context = %(context)s,
            entity_ids = %(entity_ids)s
        WHERE bank_id = %(bank_id)s AND fact_id = %(fact_id)s AND text = %(old_text)s
            AND confidence IS NOT DISTINCT FROM %(old_confidence)s::double precision
        """,
        fact_values(bank_id, revision.after, list_words)
        | {"old_text": revision.before.text, "old_confidence": revision.before.confidence},
    )
    return changed.rowcount == 1


def insert_causal_links(cursor: Cursor, bank_id: str, links: Sequence[Link]) -> None:
    """Write new causal links."""
    cursor.executemany(
        "INSERT INTO causal_links (bank_id, source_id, target_id, relation, weight) VALUES (%s, %s, %s, %s, %s)",
        [(bank_id, link.source_id, link.target_id, link.relation, link.weight) for link in links],
    )


def insert_transcripts(cursor: Cursor, bank_id: str, transcripts: Mapping[str, str]) -> None:
    """Write the conversations that facts were taken from."""
    cursor.executemany(
        "INSERT INTO transcripts (bank_id, batch_id, text) VALUES (%s, %s, %s)",
        [(bank_id, batch_id, transcript) for batch_id, transcript in transcripts.items()],
    )


def read_transcripts(cursor: Cursor, bank_id: str, batch_ids: Sequence[str]) -> dict[str, str]:
    """Read the conversations that were kept."""
    rows = cursor.execute(
        "SELECT batch_id, text FROM transcripts WHERE bank_id = %s AND batch_id = ANY(%s) ORDER BY batch_id",
        (bank_id, list(batch_ids)),
    )
    return {row["batch_id"]: row["text"] for row in rows}


def profile_values(bank_id: str, profile: BankProfile) -> dict[str, Any]:
    """Turn a profile into the values of its row."""
    disposition = profile.disposition
    return {
        "bank_id": bank_id,
        "name": profile.name,
        "skepticism": disposition.skepticism,
        "literalism": disposition.literalism,
        "empathy": disposition.empathy,
        "bias_strength": disposition.bias_strength,
        "background": profile.background,
    }


def insert_facts(cursor: Cursor, bank_id: str, facts: Sequence[Fact], list_words: WordLister) -> None:
    """Write new facts in order."""
    cursor.executemany(
        """
        INSERT INTO facts (bank_id, fact_id, network, text, words, embedding, mentioned_at, occurred_start,
                           occurred_end, event_time, confidence, context, entity_ids, batch_id)
        VALUES (%(bank_id)s, %(fact_id)s, %(network)s, %(text)s, %(words)s, %(embedding)s::real[]::vector,
                %(mentioned_at)s, %(occurred_start)s, %(occurred_end)s, %(event_time)s, %(confidence)s,
                %(context)s, %(entity_ids)s, %(batch_id)s)
        """,
        [fact_values(bank_id, fact, list_words) for fact in facts],
    )
    cursor.executemany(
        "INSERT INTO fact_reads VALUES (%s, %s, %s)",
        [(bank_id, fact.fact_id, fact.access_count) for fact in facts if fact.access_count],
    )


def fact_values(bank_id: str, fact: Fact, list_words: WordLister) -> dict[str, Any]:
    """Turn a fact into the values of its row."""
    return {
        "bank_id": bank_id,
        "fact_id": fact.fact_id,
        "network": fact.network,
        "text": fact.text,
        "words": list_words(fact),
        "embedding": fact.embedding.tolist(),
        "mentioned_at": fact.mentioned_at,
        "occurred_start": fact.occurred.start if fact.occurred else None,
        "occurred_end": fact.occurred.end if fact.occurred else None,
        "event_time": fact.event_time(),
        "confidence": fact.confidence,
        "context": fact.context,
        "entity_ids": list(fact.entity_ids),
        "batch_id": fact.batch_id,
    }


def read_facts(cursor: Cursor, bank_id: str, fact_ids: Iterable[str]) -> dict[str, Fact]:
    """Read facts by id."""
    rows = cursor.execute(
        f"SELECT {FACT_COLUMNS} FROM facts f WHERE f.bank_id = %s AND f.fact_id = ANY(%s)", (bank_id, list(fact_ids))
    )
    return {row["fact_id"]: read_fact(row) for row in rows}


def read_causal_links(cursor: Cursor, bank_id: str, fact_ids: Sequence[str]) -> list[Link]:
    """Read the causal links of facts in the order of the ids."""
    rows = cursor.execute(
        """
        SELECT * FROM causal_links WHERE bank_id = %(bank_id)s AND source_id = ANY(%(sources)s)
        ORDER BY array_position(%(sources)s::text[], source_id), position
        """,
        {"bank_id": bank_id, "sources": list(fact_ids)},
    )
    return [
        Link(
            row["source_id"],
            row["target_id"],
            LinkKind.CAUSAL,
            row["weight"],
            relation=CausalRelation(row["relation"]),
        )
        for row in rows
    ]


def read_fact(row: DictRow) -> Fact:
    """Turn a row into a fact."""
    start, end = row["occurred_start"], row["occurred_end"]
    return Fact(
        fact_id=row["fact_id"],
        text=row["text"],
        embedding=np.array(row["embedding"], dtype=np.float32),
        network=Network(row["network"]),
        mentioned_at=row["mentioned_at"],
        occurred=DateRange(start, end) if start and end else None,
        confidence=row["confidence"],
        context=row["context"],
        access_count=row["access_count"],
        entity_ids=tuple(row["entity_ids"]),
        batch_id=row["batch_id"],
    )


def read_entity(row: DictRow) -> Entity:
    """Turn a row into an entity."""
    return Entity(row["entity_id"], row["name"], EntityType(row["entity_type"]), row["last_seen"])


def read_profile(row: DictRow) -> BankProfile:
    """Turn a row into a profile."""
    disposition = Disposition(row["skepticism"], row["literalism"], row["empathy"], row["bias_strength"])
    return BankProfile(row["name"], disposition, row["background"])
