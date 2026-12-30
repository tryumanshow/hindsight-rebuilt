"""Writes a whole bank to one file and reads it back.

A file holds one JSON object per line: a header with the profile, then entities, facts, causal links and
the conversations that were kept, and last a count of the facts. A file without its last line is incomplete and is
refused.
"""

import json
import os
import tempfile
from collections.abc import Iterator
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Final

import numpy as np

from hindsight_memory.core.checks import checked
from hindsight_memory.core.config import UNRATED_OPINION_CONFIDENCE
from hindsight_memory.core.errors import InvalidArgumentError
from hindsight_memory.core.profile import BankProfile, Disposition
from hindsight_memory.core.records import CausalRelation, DateRange, Entity, EntityType, Fact, Link, LinkKind, Network
from hindsight_memory.store.contract import BankCopy, MemoryStore

__all__ = ["load_bank", "save_bank"]

_FORMAT: Final = "hindsight-bank-1"


@checked
def save_bank(store: MemoryStore, bank_id: str, path: Path) -> int:
    """Write a bank to a file. The file appears only when it is complete.

    Args:
        store: Where the bank is.
        bank_id: The bank.
        path: The file, replaced if it exists.

    Returns:
        How many facts were written.

    Raises:
        BankNotFoundError: There is no such bank.

    """
    copy = store.copy_bank(bank_id)
    descriptor, unfinished = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            for row in _list_rows(copy):
                file.write(json.dumps(row, ensure_ascii=False) + "\n")
            file.flush()
            os.fsync(file.fileno())
        Path(unfinished).replace(path)
    except BaseException:
        Path(unfinished).unlink(missing_ok=True)
        raise
    return len(copy.facts)


@checked
def load_bank(store: MemoryStore, bank_id: str, path: Path) -> int:
    """Read a bank from a file into a store. Entities whose observations were out of date stay so.

    Args:
        store: Where to put it.
        bank_id: The name to give it.
        path: A file that `save_bank` wrote.

    Returns:
        How many facts were read.

    Raises:
        InvalidArgumentError: The bank already exists, or the file is not a complete bank.

    """
    try:
        copy = _read_file(path)
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise InvalidArgumentError(f"path must name a complete bank file, but {path} is not: {error}") from error
    if not store.create_bank(bank_id, copy):
        raise InvalidArgumentError(f"bank_id must be new, but there is a bank {bank_id!r}")
    return len(copy.facts)


def _list_rows(copy: BankCopy) -> Iterator[dict[str, Any]]:
    """List every row of a file."""
    yield {"format": _FORMAT, "profile": asdict(copy.profile)}
    for entity in copy.entities:
        is_stale = entity.entity_id in copy.stale_entity_ids
        yield {"entity": {**asdict(entity), "last_seen": entity.last_seen.isoformat()}, "is_stale": is_stale}
    for fact in copy.facts:
        yield {"fact": _write_fact(fact)}
    for link in copy.causal_links:
        yield {"link": [link.source_id, link.target_id, link.relation, link.weight]}
    for batch_id, transcript in copy.transcripts.items():
        yield {"transcript": [batch_id, transcript]}
    yield {"end": len(copy.facts)}


def _read_file(path: Path) -> BankCopy:
    """Read a whole file, or raise one of the errors that malformed rows cause."""
    with path.open(encoding="utf-8") as file:
        header, *rows = [json.loads(line) for line in file] or [{}]
    if header.get("format") != _FORMAT:
        raise ValueError(f"its first line does not say {_FORMAT}")
    facts = [_read_fact(row["fact"]) for row in rows if "fact" in row]
    if not rows or rows[-1].get("end") != len(facts):
        raise ValueError("its end is missing")
    profile = header["profile"]
    entities = [
        Entity(
            row["entity"]["entity_id"],
            row["entity"]["name"],
            EntityType(row["entity"]["entity_type"]),
            datetime.fromisoformat(row["entity"]["last_seen"]),
        )
        for row in rows
        if "entity" in row
    ]
    links = [
        Link(source_id, target_id, LinkKind.CAUSAL, weight, relation=CausalRelation(relation))
        for source_id, target_id, relation, weight in (row["link"] for row in rows if "link" in row)
    ]
    return BankCopy(
        profile=BankProfile(profile["name"], Disposition(**profile["disposition"]), profile["background"]),
        entities=tuple(entities),
        facts=tuple(facts),
        causal_links=tuple(links),
        stale_entity_ids=frozenset(row["entity"]["entity_id"] for row in rows if row.get("is_stale")),
        transcripts=dict(row["transcript"] for row in rows if "transcript" in row),
    )


def _write_fact(fact: Fact) -> dict[str, Any]:
    """Turn a fact into plain JSON values. A float32 survives the trip exactly."""
    return {
        "fact_id": fact.fact_id,
        "text": fact.text,
        "embedding": fact.embedding.tolist(),
        "network": fact.network,
        "mentioned_at": fact.mentioned_at.isoformat(),
        "occurred": [fact.occurred.start.isoformat(), fact.occurred.end.isoformat()] if fact.occurred else None,
        "confidence": fact.confidence,
        "context": fact.context,
        "access_count": fact.access_count,
        "entity_ids": fact.entity_ids,
        "batch_id": fact.batch_id,
    }


def _read_fact(row: dict[str, Any]) -> Fact:
    """Undo `_write_fact`."""
    occurred = [datetime.fromisoformat(moment) for moment in row["occurred"] or ()]
    network, confidence = Network(row["network"]), row["confidence"]
    if network is Network.OPINION and confidence is None:  # a file from before every opinion had one
        confidence = UNRATED_OPINION_CONFIDENCE
    return Fact(
        fact_id=row["fact_id"],
        text=row["text"],
        embedding=np.array(row["embedding"], dtype=np.float32),
        network=network,
        mentioned_at=datetime.fromisoformat(row["mentioned_at"]),
        occurred=DateRange(*occurred) if occurred else None,
        confidence=confidence,
        context=row["context"],
        access_count=row["access_count"],
        entity_ids=tuple(row["entity_ids"]),
        batch_id=row["batch_id"],
    )
