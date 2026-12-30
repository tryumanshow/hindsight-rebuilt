"""Makes facts and banks out of the inputs of a case."""

from collections.abc import Sequence
from typing import Any

from hindsight_memory.core.profile import BankProfile
from hindsight_memory.core.records import CausalRelation, Entity, EntityType, Fact, Link, LinkKind, Network
from hindsight_memory.official import stores as official_stores
from hindsight_memory.store import in_process
from hindsight_memory.store.in_process import InProcessMemoryStore
from ours.common import BANK, Args, pad, span, when
from ours.fakes import variant


def entity_id(name: str) -> str:
    return f"entity-{name.lower()}"


def make_fact(row: Args) -> Fact:
    occurred = span(row.get("occurred"))
    network = Network(row.get("network", "world"))
    return Fact(
        fact_id=row["id"],
        text=row["text"] if "text" in row else row["id"],
        embedding=pad(row.get("vector", [0, 1])),
        network=network,
        mentioned_at=when(row["mentioned_at"]),
        occurred=occurred,
        confidence=row.get("confidence", 0.5) if network is Network.OPINION else None,
        context=row.get("context", ""),
        entity_ids=tuple(entity_id(n) for n in row.get("entities", [])),
    )


def seeded_store(args: Args, facts: Sequence[Args], profile: BankProfile | None = None) -> InProcessMemoryStore:
    """A store with one bank that holds these facts as they are."""
    store: InProcessMemoryStore = variant(
        args, in_process.InProcessMemoryStore, official_stores.OfficialInProcessMemoryStore
    )()
    store.save_profile(BANK, profile or BankProfile("agent"))
    made = [make_fact(f) for f in facts]
    seen = {n: when(f["mentioned_at"]) for f in facts for n in f.get("entities", [])}
    if made:
        store.add_facts(BANK, made, [Entity(entity_id(n), n, EntityType.OTHER, at) for n, at in seen.items()], [])
    return store


def entity_names(store: Any) -> dict[str, str]:
    return {k.entity.entity_id: k.entity.name for k in store.list_entities(BANK)}


def make_link(source: str, target: str, kind: str, weight: float) -> Link:
    if kind in set(CausalRelation):
        return Link(source, target, LinkKind.CAUSAL, weight, relation=CausalRelation(kind))
    return Link(source, target, LinkKind(kind), weight, entity_id=f"{source}-{target}" if kind == "entity" else None)
