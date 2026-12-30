"""Banks, facts and scripted models shared by the opinion, background, observation and graph specs."""

import dataclasses
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

BANK = "bank"
NOW = datetime(2025, 3, 1, 12, 0, tzinfo=UTC)
DIMENSION = 16
PYTHON_IS_BEST = "Python is the best general-purpose language for data science"
PYTHON_HAS_TRADE_OFFS = "Python is strong for data science but has trade-offs"


def vector(*parts: float) -> Any:
    """Return an embedding whose first components are given and the rest are zero."""
    return np.array([*parts, *[0.0] * (DIMENSION - len(parts))], dtype=np.float32)


def at_similarity(similarity: float, axis: int = 1) -> Any:
    """Return a unit vector with this cosine to `vector(1.0)`. Its remainder lies on `axis`."""
    parts = [0.0] * DIMENSION
    parts[0] = similarity
    parts[axis] = (1.0 - similarity**2) ** 0.5
    return vector(*parts)


class FixedEmbedder:
    """Gives every text the same vector, so every pair of texts has similarity 1."""

    dimension = DIMENSION

    def embed_texts(self, texts: Sequence[str]) -> list[Any]:
        """Embed texts."""
        return [vector(1.0) for _ in texts]


def make_fact(text: str, embedding: Any, **changes: Any) -> Any:
    """Build a world fact. `changes` replaces any field."""
    from hindsight_memory.core.records import Fact, Network

    fields = {
        "fact_id": f"id of {text}",
        "text": text,
        "embedding": embedding,
        "network": Network.WORLD,
        "mentioned_at": NOW,
        "occurred": None,
        "confidence": None,
        "context": "",
        "access_count": 0,
        "entity_ids": (),
    }
    return Fact(**(fields | changes))


def make_opinion(text: str, embedding: Any, confidence: float = 0.5, **changes: Any) -> Any:
    """Build an opinion."""
    from hindsight_memory.core.records import Network

    return make_fact(text, embedding, network=Network.OPINION, confidence=confidence, **changes)


def make_entity(name: str) -> Any:
    """Build an entity whose id is made from its name."""
    from hindsight_memory.core.records import Entity, EntityType

    return Entity(entity_id=f"entity {name}", name=name, entity_type=EntityType.OTHER, last_seen=NOW)


def make_profile(**changes: Any) -> Any:
    """Build a profile. Trait names go to the disposition, the rest to the profile."""
    from hindsight_memory.core.profile import BankProfile, Disposition

    traits = {"skepticism": 3, "literalism": 3, "empathy": 3, "bias_strength": 0.2}
    fields = {"name": "Mira", "background": "I run a small lab."}
    disposition = Disposition(**{name: changes.get(name, usual) for name, usual in traits.items()})
    return BankProfile(disposition=disposition, **{name: changes.get(name, usual) for name, usual in fields.items()})


def make_store(facts: Sequence[Any] = (), entities: Sequence[Any] = (), links: Sequence[Any] = ()) -> Any:
    """Create an in-process store with one bank that holds these facts."""
    from hindsight_memory.store.in_process import InProcessMemoryStore

    store = InProcessMemoryStore()
    store.save_profile(BANK, make_profile())
    if facts:
        store.add_facts(BANK, list(facts), list(entities), list(links))
    return store


def judged(assessment: str, revised: str | None = None, count: int = 1) -> Any:
    """Build a model answer that gives the first `count` new facts the same assessment."""
    from hindsight_memory.prompting.schemas import Assessment, AssessmentResponse, EvidenceAssessment

    one_each = [EvidenceAssessment(fact_index=i, assessment=Assessment(assessment)) for i in range(count)]
    return AssessmentResponse(assessments=one_each, revised_opinion=revised)


def make_keeper(store: Any, answer: Any, **opinion_settings: float) -> tuple[Any, Any]:
    """Create an opinion keeper whose model gives `answer`. Returns the keeper and the model."""
    from hindsight_memory.cara.opinions import OpinionKeeper
    from hindsight_memory.core.config import OpinionSettings, Settings
    from hindsight_memory.prompting.schemas import AssessmentResponse
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    model = ScriptedLanguageModel(structured_answers={AssessmentResponse: answer})
    return OpinionKeeper(store, model, FixedEmbedder(), Settings(opinions=OpinionSettings(**opinion_settings))), model


def stored_opinions(store: Any, *names: str) -> dict[str, float]:
    """Return the text and confidence of every stored opinion about these entities."""
    from hindsight_memory.core.records import Network

    ids = [known.entity.entity_id for known in store.list_entities(BANK) if known.entity.name in names]
    return {fact.text: fact.confidence for fact in store.list_facts_about(BANK, ids, [Network.OPINION])}


def observations_about(store: Any, name: str) -> list[Any]:
    """Return the stored observations of one entity."""
    from hindsight_memory.core.records import Network

    ids = [known.entity.entity_id for known in store.list_entities(BANK) if known.entity.name == name]
    return store.list_facts_about(BANK, ids, [Network.OBSERVATION])


def extracted(what: str, *names: str, fact_type: str = "world") -> Any:
    """Build one fact as the extraction model would return it."""
    from hindsight_memory.core.records import EntityType
    from hindsight_memory.prompting.schemas import ExtractedEntity, ExtractedFact

    return ExtractedFact(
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
        entities=[ExtractedEntity(text=name, entity_type=EntityType.OTHER) for name in names],
        causal_relations=None,
    )


def make_model(
    facts: Mapping[str, Sequence[Any]] | None = None,
    text: str | Callable[[Any], str] = "An answer.",
    opinions: Sequence[tuple[str, float]] = (),
    assess: Any = None,
    observe: Any = None,
) -> Any:
    """Create a scripted model. `facts` maps a transcript to the facts found in it."""
    from hindsight_memory.prompting.schemas import (
        AssessmentResponse,
        FactExtractionResponse,
        FormedOpinion,
        ObservationExtractionResponse,
        OpinionExtractionResponse,
    )
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    def extract(prompt: Any) -> Any:
        found = [fact for transcript, some in (facts or {}).items() if transcript in prompt.user for fact in some]
        return FactExtractionResponse(facts=found)

    formed = [FormedOpinion(opinion=said, confidence=sure, reasoning="It was seen.") for said, sure in opinions]
    answers = {
        FactExtractionResponse: extract,
        OpinionExtractionResponse: OpinionExtractionResponse(opinions=formed),
        AssessmentResponse: assess or judged("neutral"),
        ObservationExtractionResponse: observe or observed(),
    }
    return ScriptedLanguageModel(text_answer=text, structured_answers=answers)


def observed(*statements: str) -> Any:
    """Build the observation model's answer."""
    from hindsight_memory.prompting.schemas import ObservationExtractionResponse, ObservationStatement

    return ObservationExtractionResponse(observations=[ObservationStatement(observation=one) for one in statements])


def make_tools(embedder: Any = None) -> Any:
    """Create recall tools that need no network, with a clock that stands at NOW."""
    from hindsight_memory.tempr.retrieval import RecallTools
    from hindsight_memory.testing.fakes import OverlapReranker, WordCounter, WordEmbedder
    from hindsight_memory.timeline.date_ranges import DateRangeParser

    return RecallTools(
        embedder=embedder or WordEmbedder(),
        reranker=OverlapReranker(),
        token_counter=WordCounter(),
        date_ranges=DateRangeParser(),
        clock=lambda: NOW,
    )


def make_memory(model: Any, store: Any = None, embedder: Any = None, **profile: Any) -> Any:
    """Create a memory over one bank."""
    from hindsight_memory.engine.memory import HindsightMemory

    memory = HindsightMemory(store or make_store(), model, make_tools(embedder))
    memory.set_profile(BANK, make_profile(**profile))
    return memory


def talk(transcript: str) -> Any:
    """Build a conversation held at NOW."""
    from hindsight_memory.tempr.extraction import Conversation

    return Conversation(transcript=transcript, mentioned_at=NOW, context="chat")


def believe(store: Any, text: str, confidence: float, *names: str) -> Any:
    """Store an opinion that mentions these entities, the way a bank records one."""
    from hindsight_memory.core.records import EntityType, Network
    from hindsight_memory.graph.entity_resolution import Mention
    from hindsight_memory.tempr.extraction import NarrativeFact
    from hindsight_memory.tempr.retention import FactRecorder
    from hindsight_memory.testing.fakes import WordEmbedder

    mentions = tuple(Mention(name, EntityType.OTHER, NOW, frozenset(names) - {name}) for name in names)
    opinion = NarrativeFact(
        text=text, network=Network.OPINION, mentioned_at=NOW, occurred=None, mentions=mentions, causes=()
    )
    return FactRecorder(store, WordEmbedder()).record_opinion(BANK, opinion, confidence)


def snapshot(store: Any) -> dict[str, Any]:
    """Return everything a caller can read from a bank, as plain data."""
    from hindsight_memory.engine.memory import HindsightMemory

    with HindsightMemory(store, make_model(), make_tools()) as memory:
        opinions = sorted(
            [one.text, one.confidence, one.mentioned_at.isoformat()] for one in memory.list_opinions(BANK)
        )
        recalled = {
            query: [[hit.fact.text, str(hit.fact.network), hit.score] for hit in memory.recall(BANK, query, 500)]
            for query in ("Where does Alice work?", "Which language is best for data science?")
        }
        return {
            "profile": dataclasses.asdict(memory.get_profile(BANK)),
            "opinions": opinions,
            "recalled": recalled,
        }


def loaded_snapshot(path: str) -> dict[str, Any]:
    """Load a saved bank into an empty store and read everything back."""
    from hindsight_memory.store.bank_files import load_bank
    from hindsight_memory.store.in_process import InProcessMemoryStore

    store = InProcessMemoryStore()
    load_bank(store, BANK, Path(path))
    return snapshot(store)
