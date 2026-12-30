"""Builders shared by the profile, memory-unit and link tests. Product imports stay inside."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

import numpy as np

if TYPE_CHECKING:
    from collections.abc import Sequence

    from hindsight_memory.core.profile import BankProfile, Disposition
    from hindsight_memory.core.records import Fact
    from hindsight_memory.tempr.extraction import NarrativeFact

NOW = datetime(2025, 6, 10, 12, tzinfo=UTC)
BANK = "team-bank"
NAMES = ("world", "experience", "opinion", "observation")


def make_disposition(skepticism: int = 3, literalism: int = 3, empathy: int = 3, bias: float = 0.5) -> Disposition:
    """Build a behavioral profile, neutral unless told otherwise."""
    from hindsight_memory.core.profile import Disposition

    return Disposition(skepticism=skepticism, literalism=literalism, empathy=empathy, bias_strength=bias)


def make_profile(disposition: Disposition | None = None, background: str = "I build robots in Oslo.") -> BankProfile:
    """Build the profile of an agent named Marvin."""
    from hindsight_memory.core.profile import BankProfile

    return BankProfile(name="Marvin", disposition=disposition or make_disposition(), background=background)


def make_fact(fact_id: str, vector: Sequence[float] = (1.0, 0.0), **changes: Any) -> Fact:
    """Build a world fact mentioned at NOW, with any field replaced."""
    from hindsight_memory.core.records import Fact, Network

    fields: dict[str, Any] = {
        "fact_id": fact_id,
        "text": f"statement {fact_id}",
        "embedding": np.array(vector, dtype=np.float32),
        "network": Network.WORLD,
        "mentioned_at": NOW,
        "occurred": None,
        "confidence": None,
        "context": "",
        "access_count": 0,
        "entity_ids": (),
    }
    return Fact(**(fields | changes))


def make_narrative(text: str, network: str = "world", people: Sequence[str] = (), **changes: Any) -> NarrativeFact:
    """Build an extracted fact that mentions the people."""
    from hindsight_memory.core.records import EntityType, Network
    from hindsight_memory.graph.entity_resolution import Mention
    from hindsight_memory.tempr.extraction import NarrativeFact

    mentions = tuple(
        Mention(name=name, entity_type=EntityType.PERSON, seen_at=NOW, companions=frozenset(set(people) - {name}))
        for name in people
    )
    fields: dict[str, Any] = {
        "text": text,
        "network": Network(network),
        "mentioned_at": NOW,
        "occurred": None,
        "mentions": mentions,
        "causes": (),
    }
    return NarrativeFact(**(fields | changes))


def open_store(*bank_ids: str) -> Any:
    """Create an in-process store whose banks have a profile."""
    from hindsight_memory.store.in_process import InProcessMemoryStore

    store = InProcessMemoryStore()
    for bank_id in bank_ids or (BANK,):
        store.save_profile(bank_id, make_profile())
    return store


def make_recorder(store: Any) -> Any:
    """Create a recorder that embeds words."""
    from hindsight_memory.tempr.retention import FactRecorder
    from hindsight_memory.testing.fakes import WordEmbedder

    return FactRecorder(store, WordEmbedder())


def open_memory_over(store: Any, model: Any) -> Any:
    """Create the engine over a store with fakes for every model."""
    from hindsight_memory.engine.memory import HindsightMemory
    from hindsight_memory.tempr.retrieval import RecallTools
    from hindsight_memory.testing.fakes import OverlapReranker, WordCounter, WordEmbedder
    from hindsight_memory.timeline.date_ranges import DateRangeParser

    tools = RecallTools(
        embedder=WordEmbedder(),
        reranker=OverlapReranker(),
        token_counter=WordCounter(),
        date_ranges=DateRangeParser(),
        clock=lambda: NOW,
    )
    return HindsightMemory(store, model, tools)


def make_conversation(transcript: str = "Alice: I moved to the AI team.") -> Any:
    """Build a conversation held at NOW."""
    from hindsight_memory.tempr.extraction import Conversation

    return Conversation(transcript=transcript, mentioned_at=NOW, context="team chat")


def extraction_of(what: str, fact_type: str = "world", people: Sequence[str] = ()) -> Any:
    """Build a model answer that holds one extracted fact."""
    from hindsight_memory.core.records import EntityType
    from hindsight_memory.prompting.schemas import ExtractedEntity, ExtractedFact, FactExtractionResponse

    fact = ExtractedFact(
        what=what,
        when="N/A",
        where="N/A",
        who="N/A",
        why="N/A",
        fact_type=fact_type,
        fact_kind="conversation",
        occurred_start=None,
        occurred_end=None,
        mentioned_at=None,
        entities=[ExtractedEntity(text=name, entity_type=EntityType.PERSON) for name in people],
        causal_relations=None,
    )
    return FactExtractionResponse(facts=[fact])


def networks_holding(store: Any, fact: Fact, bank_id: str = BANK) -> list[str]:
    """List the networks whose own search finds the fact, once per hit."""
    from hindsight_memory.core.records import Network
    from hindsight_memory.store.contract import SearchScope

    return [
        network.value
        for network in Network
        for hit in store.search_by_similarity(SearchScope(bank_id, network, None), fact.embedding, 100)
        if hit.fact.fact_id == fact.fact_id
    ]


def hours(count: float) -> timedelta:
    """Return a time difference in hours."""
    return timedelta(hours=count)


def squash(text: str) -> str:
    """Fold line breaks and typographic apostrophes, which the paper's layout adds."""
    return " ".join(text.replace("\u2019", "'").split())


def without_numbers(text: str) -> str:
    """Hide every number, so that only the wording is compared."""
    return re.sub(r"\d+(\.\d+)?", "#", text)
