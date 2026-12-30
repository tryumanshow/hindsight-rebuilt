"""Stand-ins and builders shared by the retrieval spec tests."""

import re
import threading
import uuid
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np

DIMENSION = 8
BANK = "travel-notes"
NOW = datetime(2024, 6, 12, 15, 0, tzinfo=UTC)  # a Wednesday
SEARCHES = ("search_by_similarity", "search_by_keywords", "search_by_period")


def day(year: int, month: int, number: int, hour: int = 12) -> datetime:
    """Return an aware moment."""
    return datetime(year, month, number, hour, tzinfo=UTC)


def axis(index: int) -> Any:
    """Return the unit vector along one axis."""
    vector = np.zeros(DIMENSION, dtype=np.float32)
    vector[index] = 1.0
    return vector


def leaning(cosine: float) -> Any:
    """Return a unit vector with the given cosine to axis 0."""
    vector = axis(0) * cosine
    vector[1] = np.sqrt(1.0 - cosine**2)
    return vector.astype(np.float32)


def stable_id(name: str) -> str:
    """Return the same UUID for the same name."""
    return str(uuid.uuid5(uuid.NAMESPACE_OID, name))


def make_fact(
    text: str,
    embedding: Any = None,
    *,
    network: str = "WORLD",
    at: datetime = NOW,
    occurred: tuple[datetime, datetime] | None = None,
    entities: Iterable[str] = (),
) -> Any:
    """Build a fact whose id follows from its text."""
    from hindsight_memory.core.records import DateRange, Fact, Network

    return Fact(
        fact_id=stable_id(text),
        text=text,
        embedding=axis(0) if embedding is None else embedding,
        network=Network[network],
        mentioned_at=at,
        occurred=None if occurred is None else DateRange(start=occurred[0], end=occurred[1]),
        confidence=0.8 if network == "OPINION" else None,
        context="",
        access_count=0,
        entity_ids=tuple(stable_id(name) for name in entities),
    )


def make_entity(name: str) -> Any:
    """Build an entity whose id follows from its name."""
    from hindsight_memory.core.records import Entity, EntityType

    return Entity(entity_id=stable_id(name), name=name, entity_type=EntityType.CONCEPT, last_seen=NOW)


def make_profile(background: str = "") -> Any:
    """Build a neutral profile."""
    from hindsight_memory.core.profile import BankProfile, Disposition

    disposition = Disposition(skepticism=3, literalism=3, empathy=3, bias_strength=0.2)
    return BankProfile(name="Iris", disposition=disposition, background=background)


def fill_store(
    facts: Sequence[Any],
    *,
    entities: Sequence[str] = (),
    links: Sequence[Any] = (),
    store: Any = None,
    bank_id: str = BANK,
) -> Any:
    """Put facts in a bank of a store, a new in-process one when left out."""
    from hindsight_memory.store.in_process import InProcessMemoryStore

    store = InProcessMemoryStore() if store is None else store
    store.save_profile(bank_id, make_profile())
    if facts:
        store.add_facts(bank_id, facts, [make_entity(name) for name in entities], links)
    return store


class StoreProbe:
    """Records the calls to a store and can keep facts out of chosen searches.

    A fact kept out of a search stands for one that ranked below that search's cut-off.
    """

    def __init__(self, store: Any, hidden: Mapping[str, Iterable[str]] | None = None) -> None:
        self.store = store
        self.hidden = {name: set(texts) for name, texts in (hidden or {}).items()}
        self.calls: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []

    def __getattr__(self, name: str) -> Any:
        method = getattr(self.store, name)

        def call(*args: Any, **kwargs: Any) -> Any:
            self.calls.append((name, args, kwargs))
            found = method(*args, **kwargs)
            if name in self.hidden:
                return [ranked for ranked in found if ranked.fact.text not in self.hidden[name]]
            return found

        return call

    def arguments(self, method: str, position: int, name: str) -> list[Any]:
        """Return one argument of every call to a method."""
        return [
            args[position] if len(args) > position else kwargs[name]
            for called, args, kwargs in list(self.calls)
            if called == method
        ]


def hide_everywhere(texts: Iterable[str]) -> dict[str, set[str]]:
    """Keep the same facts out of every search, so that only links lead to them."""
    return {search: set(texts) for search in SEARCHES}


class MeetingStore(StoreProbe):
    """Holds each kind of search until every other kind has started too."""

    def __init__(self, store: Any, patience_s: float = 5.0) -> None:
        super().__init__(store)
        self.patience_s = patience_s
        self.started = {name: threading.Event() for name in SEARCHES}
        self.met: dict[str, bool] = {}

    def __getattr__(self, name: str) -> Any:
        call = super().__getattr__(name)
        if name not in SEARCHES:
            return call

        def wait_for_others(*args: Any, **kwargs: Any) -> Any:
            self.started[name].set()
            met = all(event.wait(self.patience_s) for event in self.started.values())
            self.met.setdefault(name, met)
            return call(*args, **kwargs)

        return wait_for_others


class FixedEmbedder:
    """Gives every text the vector along axis 0 and remembers the texts."""

    dimension = DIMENSION

    def __init__(self) -> None:
        self.texts: list[str] = []

    def embed_texts(self, texts: Sequence[str]) -> list[Any]:
        """Embed texts."""
        self.texts.extend(texts)
        return [axis(0) for _ in texts]


class TableReranker:
    """Scores a text by the fact text found in it and remembers its inputs."""

    def __init__(self, scores: Mapping[str, float] | None = None) -> None:
        self.scores = dict(scores or {})
        self.queries: list[str] = []
        self.texts: list[str] = []

    def score_texts(self, query: str, texts: Sequence[str]) -> list[float]:
        """Score texts."""
        self.queries.append(query)
        self.texts.extend(texts)
        return [next((score for key, score in self.scores.items() if key in text), 0.0) for text in texts]


class FixedDateModel:
    """Answers every question about dates with one range."""

    def __init__(self, answer: Any) -> None:
        self.answer = answer
        self.queries: list[str] = []

    def predict_range(self, query: str, now: datetime) -> Any:
        """Return the range."""
        self.queries.append(query)
        return self.answer


def make_tools(*, embedder: Any = None, reranker: Any = None, date_model: Any = None) -> Any:
    """Build recall tools around the stand-ins."""
    from hindsight_memory.tempr.retrieval import RecallTools
    from hindsight_memory.testing.fakes import WordCounter
    from hindsight_memory.timeline.date_ranges import DateRangeParser

    return RecallTools(
        embedder=embedder or FixedEmbedder(),
        reranker=reranker or TableReranker(),
        token_counter=WordCounter(),
        date_ranges=DateRangeParser(fallback=date_model),
        clock=lambda: NOW,
    )


def make_options(effort: str = "MID", networks: Sequence[str] = ("WORLD",), asked_at: datetime | None = None) -> Any:
    """Build recall options."""
    from hindsight_memory.core.config import Effort
    from hindsight_memory.core.records import Network
    from hindsight_memory.tempr.retrieval import RecallOptions

    return RecallOptions(effort=Effort[effort], networks=tuple(Network[name] for name in networks), asked_at=asked_at)


def recall(
    store: Any,
    query: str,
    budget: int = 10_000,
    *,
    options: Any = None,
    tools: Any = None,
    settings: Any = None,
) -> list[Any]:
    """Recall once from the bank."""
    from hindsight_memory.core.config import Settings
    from hindsight_memory.tempr.retrieval import Recaller

    recaller = Recaller(store, tools or make_tools(), settings or Settings())
    try:
        return recaller.recall(BANK, query, budget, options)
    finally:
        recaller.close()


def texts_of(ranking: Iterable[Any]) -> list[str]:
    """Return the texts of ranked facts in order."""
    return [ranked.fact.text for ranked in ranking]


def extracted(what: str = "Alice moved to Oslo", **changes: Any) -> Any:
    """Build one fact as the extraction model would answer it."""
    from hindsight_memory.prompting.schemas import ExtractedFact

    fields: dict[str, Any] = {
        "what": what,
        "when": "Wednesday, June 12, 2024",
        "where": "Oslo",
        "who": "Alice",
        "why": "she found work there",
        "fact_type": "world",
        "fact_kind": "conversation",
        "occurred_start": None,
        "occurred_end": None,
        "mentioned_at": None,
        "entities": None,
        "causal_relations": None,
    }
    return ExtractedFact(**(fields | changes))


def extraction_model(*facts: Any, text: str | Callable[[Any], str] = "", **answers: Any) -> Any:
    """Build a scripted model that extracts the given facts."""
    from hindsight_memory.prompting import schemas
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    structured = {getattr(schemas, name): answer for name, answer in answers.items()}
    structured[schemas.FactExtractionResponse] = schemas.FactExtractionResponse(facts=list(facts))
    return ScriptedLanguageModel(text_answer=text, structured_answers=structured)


def talk(transcript: str = "Alice: I moved to Oslo.", context: str = "") -> Any:
    """Build a conversation held at NOW."""
    from hindsight_memory.tempr.extraction import Conversation

    return Conversation(transcript=transcript, mentioned_at=NOW, context=context)


def make_memory(model: Any, store: Any = None) -> Any:
    """Build a whole memory on the package's own stand-ins."""
    from hindsight_memory.engine.memory import HindsightMemory
    from hindsight_memory.store.in_process import InProcessMemoryStore
    from hindsight_memory.testing.fakes import OverlapReranker, WordEmbedder

    tools = make_tools(embedder=WordEmbedder(), reranker=OverlapReranker())
    return HindsightMemory(InProcessMemoryStore() if store is None else store, model, tools)


def prompt_text(prompt: Any) -> str:
    """Return both messages of a prompt as one text."""
    return f"{prompt.system}\n{prompt.user}"


def plain(text: str) -> str:
    """Undo line wrapping and typographic quotes, which are the PDF's and not the prompt's."""
    for fancy, simple in {"“": '"', "”": '"', "’": "'", "‘": "'", "…": "..."}.items():
        text = text.replace(fancy, simple)
    return re.sub(r"\s+", " ", text).strip()


def assert_verbatim(message: str, original: str) -> None:
    """Assert that a message holds the original, in order. Only the bullet sign is free."""
    message, position = plain(message), 0
    for piece in plain(original).split("•"):
        found = message.find(piece.strip(), position)
        assert found >= 0, f"missing or out of order: {piece.strip()!r}"
        position = found + len(piece.strip())


def hours(count: float) -> timedelta:
    """Return a number of hours."""
    return timedelta(hours=count)
