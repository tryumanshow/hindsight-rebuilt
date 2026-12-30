"""The two variants stay apart: the paper's method can be read without meeting the authors' code."""

import ast
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Final

import pytest

import hindsight_memory
from hindsight_memory import load_bank, open_memory, save_bank
from hindsight_memory.core.config import Fidelity, Settings
from hindsight_memory.core.errors import InvalidArgumentError
from hindsight_memory.core.profile import BankProfile
from hindsight_memory.core.records import DateRange, Embedding, Fact, Network
from hindsight_memory.engine import memory as paper
from hindsight_memory.official import memory as official
from hindsight_memory.store.in_process import InProcessMemoryStore
from hindsight_memory.tempr.retrieval import RecallTools
from hindsight_memory.testing.fakes import OverlapReranker, ScriptedLanguageModel, WordCounter, WordEmbedder
from hindsight_memory.timeline.date_ranges import DateRangeParser

ROOT: Final = Path(hindsight_memory.__file__).parent
OUTSIDE: Final = {"official", "app"}
METHOD: Final = [
    path for path in sorted(ROOT.rglob("*.py")) if path.relative_to(ROOT).parts[0] not in OUTSIDE | {"__init__.py"}
]
MEMORIES: Final = [(paper.HindsightMemory, Fidelity.OFFICIAL), (official.OfficialHindsightMemory, Fidelity.PAPER)]


@pytest.mark.parametrize("path", METHOD, ids=lambda path: path.stem)
def test_the_method_never_imports_the_other_variant(path: Path) -> None:
    imported = [node for node in ast.walk(ast.parse(path.read_text())) if isinstance(node, ast.Import | ast.ImportFrom)]
    names = [f"{getattr(node, 'module', '')}.{alias.name}" for node in imported for alias in node.names]
    assert [name for name in names if "hindsight_memory.official" in name] == []


@pytest.mark.parametrize(("kind", "asked"), MEMORIES)
def test_a_memory_refuses_settings_of_the_other_variant(kind: type[paper.HindsightMemory], asked: Fidelity) -> None:
    tools = RecallTools(WordEmbedder(4), OverlapReranker(), WordCounter(), DateRangeParser(), lambda: datetime.now(UTC))
    with pytest.raises(InvalidArgumentError, match="follows"):
        kind(InProcessMemoryStore(), ScriptedLanguageModel(), tools, Settings(fidelity=asked))


class Indifferent:
    """A cross-encoder to which every text answers equally well."""

    def score_texts(self, _: str, texts: Sequence[str]) -> list[float]:
        return [0.5] * len(texts)


def scores_of(kind: type[paper.HindsightMemory], query: str) -> dict[str, float]:
    """Recall two facts with the same words, one of a passed day and one of a day still to come."""
    now = datetime(2024, 5, 1, tzinfo=UTC)
    tools = RecallTools(WordEmbedder(4), Indifferent(), WordCounter(), DateRangeParser(), lambda: now)
    store = InProcessMemoryStore()
    with kind(store, ScriptedLanguageModel(), tools, Settings(fidelity=kind.fidelity)) as memory:
        memory.set_profile("b", BankProfile("Marvin"))
        (vector,) = tools.embedder.embed_texts(["Alice sang"])
        days = {"passed": now - timedelta(days=20), "to come": now + timedelta(days=1500)}
        facts = [
            Fact(name, "Alice sang", vector, Network.WORLD, now, occurred=DateRange(day, day))
            for name, day in days.items()
        ]
        store.add_facts("b", facts, [], [])
        return {ranked.fact.fact_id: ranked.score for ranked in memory.recall("b", query, 100)}


@pytest.mark.parametrize("query", ["Alice sang", "Alice sang in April 2024"])
def test_only_the_cross_encoder_orders_what_the_method_recalls(query: str) -> None:
    assert scores_of(paper.HindsightMemory, query) == {"passed": 0.5, "to come": 0.5}
    # There a day still to come earns a bonus, and the closeness in time of a fact that words also find is dropped.
    mixed = scores_of(official.OfficialHindsightMemory, query)
    assert mixed["to come"] > mixed["passed"]


def test_the_method_takes_any_reader_of_dates() -> None:
    asked = []

    class NoDates:
        def find_range(self, query: str, now: datetime) -> DateRange | None:
            asked.append((query, now))
            return None

    now = datetime(2024, 5, 1, tzinfo=UTC)
    tools = RecallTools(WordEmbedder(4), OverlapReranker(), WordCounter(), NoDates(), lambda: now)
    with paper.HindsightMemory(InProcessMemoryStore(), ScriptedLanguageModel(), tools) as memory:
        memory.set_profile("b", BankProfile("Marvin"))
        assert memory.recall("b", "last spring", 100) == []
    assert asked == [("last spring", now)]


def test_every_part_can_be_replaced_also_for_a_bank_from_a_file(tmp_path: Path) -> None:
    used: set[str] = set()

    class Embedder(WordEmbedder):
        def embed_texts(self, texts: Sequence[str]) -> list[Embedding]:
            used.add("embedder")
            return super().embed_texts(texts)

    class Reranker(OverlapReranker):
        def score_texts(self, query: str, texts: Sequence[str]) -> list[float]:
            used.add("reranker")
            return super().score_texts(query, texts)

    class Counter(WordCounter):
        def count_tokens(self, text: str) -> int:
            used.add("token counter")
            return super().count_tokens(text)

    class Reader(DateRangeParser):
        def find_range(self, query: str, now: datetime) -> DateRange | None:
            used.add("date parser")
            return super().find_range(query, now)

    def read_clock() -> datetime:
        used.add("clock")
        return datetime(2024, 5, 1, tzinfo=UTC)

    written = InProcessMemoryStore()
    written.save_profile("b", BankProfile("Marvin"))
    (vector,) = WordEmbedder(4).embed_texts(["Alice sang"])
    written.add_facts("b", [Fact("1", "Alice sang", vector, Network.WORLD, datetime(2024, 4, 1, tzinfo=UTC))], [], [])
    save_bank(written, "b", tmp_path / "bank")
    tools = RecallTools(Embedder(4), Reranker(), Counter(), Reader(), read_clock)
    with open_memory(ScriptedLanguageModel("Alice sang."), tools=tools) as memory:
        load_bank(memory.store, "b", tmp_path / "bank")
        used.clear()
        assert [ranked.fact.text for ranked in memory.recall("b", "Who sang?", 100)] == ["Alice sang"]
    assert used == {"embedder", "reranker", "token counter", "date parser", "clock"}
