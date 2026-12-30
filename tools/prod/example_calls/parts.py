"""Small facts, banks and memories to call the public functions with."""

import tempfile
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np

import hindsight_memory as hm
from hindsight_memory.core.records import CausalRelation, DateRange, Entity, EntityType, Fact, Link, LinkKind, Network
from hindsight_memory.evaluation.datasets import BenchmarkCase, BenchmarkQuestion, BenchmarkSession
from hindsight_memory.graph.entity_resolution import Mention
from hindsight_memory.official.prompting.schemas import Verdict
from hindsight_memory.prompting.schemas import (
    AssessmentResponse,
    ExtractedFact,
    FactExtractionResponse,
    ObservationExtractionResponse,
    OpinionExtractionResponse,
)
from hindsight_memory.store.contract import BankCopy
from hindsight_memory.store.in_process import InProcessMemoryStore
from hindsight_memory.tempr.extraction import NarrativeFact
from hindsight_memory.tempr.observations import ObservationWriter
from hindsight_memory.tempr.retention import FactRecorder
from hindsight_memory.tempr.retrieval import RecallTools
from hindsight_memory.testing.fakes import OverlapReranker, ScriptedLanguageModel, WordCounter, WordEmbedder
from hindsight_memory.timeline.date_ranges import DateRangeParser

type Examples = dict[str, Example | list[Example]]


type Example = Callable[[], dict[str, Any]]


NOW = datetime(2024, 5, 1, tzinfo=UTC)
PERIOD = DateRange(NOW - timedelta(days=1), NOW + timedelta(days=1))
PROFILE = hm.BankProfile("Marvin", hm.Disposition(3, 3, 3, 0.5), "I am a robot")
QUESTION = BenchmarkQuestion("q", "Who?", "Ann", "multi-session", NOW)
CASE = BenchmarkCase("c", (BenchmarkSession("s", "Ann: hello", NOW),), (QUESTION,))
MENTION = Mention("Ann", EntityType.PERSON, NOW, frozenset({"Bob"}))
CAUSAL = Link("f", "g", LinkKind.CAUSAL, 1.0, None, CausalRelation.CAUSES)
EXTRACTED = ExtractedFact(what="Ann sails", when="N/A", where="N/A", who="N/A", why="N/A", fact_type="world")


def fact(fact_id: str = "f", network: Network = Network.WORLD, confidence: float | None = None) -> Fact:
    """Make a fact about Ann."""
    vector = np.array([1, 0, 0, 0], np.float32)
    return Fact(fact_id, "Ann sails", vector, network, NOW, PERIOD, confidence, "talk", 0, ("ann",))


def opinion(fact_id: str = "o") -> Fact:
    """Make an opinion about Ann."""
    return fact(fact_id, Network.OPINION, 0.5)


def copy() -> BankCopy:
    """Make the contents of a bank."""
    return BankCopy(PROFILE, (ann(),), (fact(),), (), frozenset({"ann"}))


def model() -> ScriptedLanguageModel:
    """Make a model that answers every request."""
    answers = {
        FactExtractionResponse: FactExtractionResponse(facts=[EXTRACTED]),
        ObservationExtractionResponse: ObservationExtractionResponse(observations=[]),
        OpinionExtractionResponse: OpinionExtractionResponse(opinions=[]),
        AssessmentResponse: AssessmentResponse(),
        Verdict: Verdict(is_correct=True, explanation="same"),
    }
    return ScriptedLanguageModel("\\boxed{yes}", answers)


def ann() -> Entity:
    """Make an entity."""
    return Entity("ann", "Ann", EntityType.PERSON, NOW)


def fill(store: Any) -> Any:
    """Put a small bank into a store."""
    store.delete_bank("b")
    store.save_profile("b", PROFILE)
    store.add_facts("b", [fact(), fact("g"), opinion()], [ann()], [CAUSAL])
    return store


def filled() -> InProcessMemoryStore:
    """Make a store with a small bank."""
    store: InProcessMemoryStore = fill(InProcessMemoryStore())
    return store


def tools() -> RecallTools:
    """Make the parts of recall."""
    return RecallTools(WordEmbedder(4), OverlapReranker(), WordCounter(), DateRangeParser(), lambda: NOW)


def memory() -> hm.HindsightMemory:
    """Make a memory with a small bank."""
    return hm.HindsightMemory(filled(), model(), tools())


def writer() -> ObservationWriter:
    """Make a writer of observations."""
    return ObservationWriter(filled(), model(), WordEmbedder(4), lambda: NOW)


def options() -> hm.RecallOptions:
    """Make search options with every field."""
    return hm.RecallOptions(hm.Effort.LOW, (Network.WORLD,), NOW)


def write(text: str) -> Path:
    """Write a new file."""
    path = Path(tempfile.mkdtemp()) / "file"
    path.write_text(text, encoding="utf-8")
    return path


def saved() -> Path:
    """Save a small bank."""
    path = write("")
    hm.save_bank(filled(), "b", path)
    return path


def recorder() -> FactRecorder:
    """Make a recorder."""
    return FactRecorder(filled(), WordEmbedder(4))


def narrative(network: Network = Network.WORLD) -> NarrativeFact:
    """Make a fact that is not stored yet."""
    return NarrativeFact("Ann sails", network, NOW, PERIOD, (MENTION,), ())


class NoDates:
    """A date model that finds nothing."""

    def predict_range(self, query: str, now: datetime) -> DateRange | None:
        """Find nothing."""
