"""Builds a ready memory from a few choices."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from types import MappingProxyType
from typing import Final

from psycopg_pool import ConnectionPool

from hindsight_memory.adapters.local_models import (
    CrossEncoderReranker,
    SentenceEmbedder,
    TiktokenCounter,
    TranslatingDateRangeModel,
)
from hindsight_memory.core.checks import checked
from hindsight_memory.core.config import Fidelity, Settings
from hindsight_memory.core.contracts import DateRangeReader, LanguageModel
from hindsight_memory.engine.memory import HindsightMemory
from hindsight_memory.evaluation import judging
from hindsight_memory.evaluation.benchmark import JudgeAsker
from hindsight_memory.official import date_ranges as official_date_ranges
from hindsight_memory.official import judging as official_judging
from hindsight_memory.official import memory as official_memory
from hindsight_memory.official import stores as official_stores
from hindsight_memory.store.in_process import InProcessMemoryStore
from hindsight_memory.store.migrations import migrate
from hindsight_memory.store.postgres import PostgresMemoryStore
from hindsight_memory.tempr.retrieval import RecallTools
from hindsight_memory.timeline.date_ranges import DateRangeParser

__all__ = ["choose_judge", "open_memory", "open_store"]


@dataclass(frozen=True, slots=True)
class _Variant:
    """What a memory of one fidelity is made of."""

    memory: type[HindsightMemory]
    in_process_store: type[InProcessMemoryStore]
    postgres_store: type[PostgresMemoryStore]
    open_date_ranges: Callable[[], DateRangeReader]
    ask_judge: JudgeAsker


_VARIANTS: Final[Mapping[Fidelity, _Variant]] = MappingProxyType(
    {
        Fidelity.PAPER: _Variant(
            HindsightMemory,
            InProcessMemoryStore,
            PostgresMemoryStore,
            lambda: DateRangeParser(TranslatingDateRangeModel()),
            judging.judge_answer,
        ),
        Fidelity.OFFICIAL: _Variant(
            official_memory.OfficialHindsightMemory,
            official_stores.OfficialInProcessMemoryStore,
            official_stores.OfficialPostgresMemoryStore,
            official_date_ranges.OfficialDateRangeParser,
            official_judging.judge_answer,
        ),
    }
)


@checked
def open_memory(
    model: LanguageModel,
    pool: ConnectionPool | None = None,
    settings: Settings | None = None,
    tools: RecallTools | None = None,
) -> HindsightMemory:
    """Open a memory with the paper's local models.

    Args:
        model: Extracts, judges, summarizes and answers.
        pool: PostgreSQL with pgvector, with the time limits you want on a connection and a statement. Banks live in
            this process only when left out.
        settings: Limits, graph settings and fidelity. This is where the fidelity is chosen: a memory of the authors'
            code is another class, from `hindsight_memory.official`.
        tools: Your own embedder, reranker, token counter, date parser and clock in place of the paper's. Give the
            date parser the fidelity of the settings, and name the embedding model: a database keeps to one.

    Returns:
        The memory. Close it when done.

    """
    settings = settings or Settings()
    variant = _VARIANTS[settings.fidelity]
    tools = tools or _load_tools(variant)
    if pool is None:
        return variant.memory(variant.in_process_store(settings.graph), model, tools, settings)
    migrate(pool, tools.embedder.dimension, tools.embedding_model)
    return variant.memory(variant.postgres_store(pool, settings.graph), model, tools, settings)


@checked
def open_store(pool: ConnectionPool, fidelity: Fidelity) -> PostgresMemoryStore:
    """Open the banks of a database without a model.

    Args:
        pool: The connections to a migrated database.
        fidelity: Whose memory wrote the banks.

    Returns:
        The store.

    """
    return _VARIANTS[fidelity].postgres_store(pool)


@checked
def choose_judge(fidelity: Fidelity) -> JudgeAsker:
    """Choose who asks the judge of a benchmark.

    Args:
        fidelity: Whose prompts to use.

    Returns:
        What `run_benchmark` takes as `ask_judge`.

    """
    return _VARIANTS[fidelity].ask_judge


def _load_tools(variant: _Variant) -> RecallTools:
    """Load the models that the paper names."""
    embedder = SentenceEmbedder()
    return RecallTools(
        embedder=embedder,
        reranker=CrossEncoderReranker(),
        token_counter=TiktokenCounter(),
        date_ranges=variant.open_date_ranges(),
        clock=lambda: datetime.now(UTC),
        embedding_model=embedder.model_name,
    )
