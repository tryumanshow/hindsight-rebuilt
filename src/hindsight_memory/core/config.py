"""Every constant with its source, and the settings a caller can change."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType
from typing import Final

from hindsight_memory.core.checks import checked, require_open_unit_interval, require_positive, require_unit_interval
from hindsight_memory.core.errors import InvalidArgumentError

__all__ = [
    "AUTHORS_SCORING_CONTEXT",
    "BM25_B",
    "BM25_K1",
    "CAUSE_MULTIPLIER",
    "CONNECT_TIMEOUT_S",
    "CONTRADICTION_STEPS",
    "DEFAULT_MODEL",
    "EMBEDDING_DIMENSION",
    "EMBEDDING_MODEL",
    "ENTITY_MATCH_THRESHOLD",
    "ENTITY_MULTIPLIER",
    "ENTITY_NAME_FLOOR",
    "ENTITY_TIME_WINDOW_DAYS",
    "ENTITY_WEIGHTS",
    "HIGH_BIAS_FROM",
    "HNSW_MAX_EF_SEARCH",
    "INFLUENCE_MULTIPLIER",
    "LOW_BIAS_BELOW",
    "MODEL_ATTEMPTS",
    "MODEL_MAX_TOKENS",
    "MODEL_RETRIES",
    "MODEL_REVISIONS",
    "MODEL_TIMEOUT_S",
    "OBSERVATION_LEASE_SECONDS",
    "REFLECT_TOKEN_BUDGET",
    "RERANKER_MODEL",
    "RRF_K",
    "STATEMENT_TIMEOUT_S",
    "SUMMARY_TOKENS",
    "SUMMARY_UPDATE_FACTS",
    "TEMPORAL_FALLBACK_MODEL",
    "UNRATED_OPINION_CONFIDENCE",
    "WRITE_ATTEMPTS",
    "Effort",
    "EntityWeights",
    "ExtraContext",
    "Fidelity",
    "GraphSettings",
    "OpinionSettings",
    "Settings",
    "SummaryScope",
    "SummarySettings",
    "name_revision",
]


class Fidelity(StrEnum):
    """Whose behavior to follow where the paper and its official code disagree."""

    PAPER = "paper"
    OFFICIAL = "official"


class Effort(StrEnum):
    """How many facts graph retrieval may visit."""

    LOW = "low"
    MID = "mid"
    HIGH = "high"


@checked
@dataclass(frozen=True, slots=True)
class EntityWeights:
    """Weights of name, co-occurrence and time when matching an entity."""

    name: float
    cooccurrence: float
    time: float


RERANKER_MODEL: Final = "cross-encoder/ms-marco-MiniLM-L-6-v2"  # [paper] §4.2.4
TEMPORAL_FALLBACK_MODEL: Final = "google/flan-t5-small"  # [paper] §4.2.2
EMBEDDING_MODEL: Final = "BAAI/bge-small-en-v1.5"  # [official] hindsight-api/hindsight_api/config.py@fcea8af
EMBEDDING_DIMENSION: Final = 384  # [std] components of a vector of EMBEDDING_MODEL, from its model card
# [prod] a model that changes on the hub must not change the results
MODEL_REVISIONS: Final[Mapping[str, str]] = MappingProxyType(
    {
        RERANKER_MODEL: "233902d25c440f23af6f7d6e94d2946bac0bee0a",
        TEMPORAL_FALLBACK_MODEL: "0fc9ddf78a1e988dac52e2dac162b0ede4fd74ab",
        EMBEDDING_MODEL: "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a",
    }
)


@checked
def name_revision(model_name: str) -> str:
    """Name a model with its revision if it is pinned.

    Args:
        model_name: The model.

    Returns:
        The name that a database keeps, so that vectors of two models never meet.

    """
    return "@".join(filter(None, (model_name, MODEL_REVISIONS.get(model_name))))


CAUSE_MULTIPLIER: Final = 2.0  # [official] hindsight-api/hindsight_api/engine/search/graph_retrieval.py@fcea8af
INFLUENCE_MULTIPLIER: Final = 1.5  # [official] hindsight-api/hindsight_api/engine/search/graph_retrieval.py@fcea8af
ENTITY_MULTIPLIER: Final = (
    1.5  # [ours] above 1 as §4.2.2 Four-Way Parallel Retrieval asks, no stronger than the weaker causal links
)
HIGH_BIAS_FROM: Final = 0.67  # [ours] the paper names three bands without borders (our decision): equal thirds
HNSW_MAX_EF_SEARCH: Final = 1000  # [std] the most pgvector accepts for hnsw.ef_search
LOW_BIAS_BELOW: Final = 0.33  # [ours] the paper names three bands without borders (our decision): equal thirds
CONNECT_TIMEOUT_S: Final = 10  # [prod] not measured: a server that is up should accept within this
MODEL_ATTEMPTS: Final = 3  # [prod] not measured: requests in all for one answer that fits the schema
MODEL_MAX_TOKENS: Final = 16000  # [prod] not measured: room to think and to list the facts of a long session
MODEL_RETRIES: Final = 4  # [prod] not measured: rides out a short overload with the SDK's own backoff
MODEL_TIMEOUT_S: Final = 300.0  # [prod] not measured: meant to be longer than an answer of this size takes
STATEMENT_TIMEOUT_S: Final = 60  # [prod] not measured: meant to stop only a statement that hangs
OBSERVATION_LEASE_SECONDS: Final = 600  # [prod] not measured: a crashed worker blocks no longer than this
SUMMARY_UPDATE_FACTS: Final = 100  # [ours] up to this many facts, an update costs no less than reading them all
SUMMARY_TOKENS: Final = 100_000  # [ours] leaves room for the answer in the 128,000 of the smallest model offered
WRITE_ATTEMPTS: Final = 100  # [prod] not measured: each lost attempt means that another writer got through
RRF_K: Final = 60  # [paper] §4.2.3 Eq. 15
CONTRADICTION_STEPS: Final = 2  # [paper] §5.5 Eq. 26
DEFAULT_MODEL: Final = "claude-opus-5-6"  # [ours] the paper's models are not Claude models
# [ours] the extraction prompt of the paper asks for no confidence: neither held nor rejected until evidence comes
UNRATED_OPINION_CONFIDENCE: Final = 0.5
REFLECT_TOKEN_BUDGET: Final = 4096  # [official] hindsight-api/hindsight_api/engine/memory_engine.py@fcea8af
BM25_K1: Final = 1.2  # [ours] the usual BM25 default, the paper gives none
BM25_B: Final = 0.75  # [ours] the usual BM25 default, the paper gives none
# [official] hindsight-api/hindsight_api/engine/entity_resolver.py@fcea8af
ENTITY_WEIGHTS: Final = EntityWeights(name=0.5, cooccurrence=0.3, time=0.2)
ENTITY_MATCH_THRESHOLD: Final = 0.6  # [official] hindsight-api/hindsight_api/engine/entity_resolver.py@fcea8af
ENTITY_NAME_FLOOR: Final = 0.5  # [ours] company and time add up to 0.5 of the 0.6, and would join any two names
ENTITY_TIME_WINDOW_DAYS: Final = 7  # [official] hindsight-api/hindsight_api/engine/entity_resolver.py@fcea8af


@checked
@dataclass(frozen=True, slots=True)
class GraphSettings:
    """How links are weighted and how far activation spreads."""

    temporal_window_hours: float = 24.0  # [official] hindsight-api/hindsight_api/engine/retain/link_utils.py@fcea8af
    temporal_decay_hours: float = 24.0  # [ours] the linking window is the only time scale there is
    semantic_threshold: float = 0.7  # [official] hindsight-api/hindsight_api/engine/retain/link_utils.py@fcea8af
    decay: float = 0.8  # [official] hindsight-api/hindsight_api/engine/search/graph_retrieval.py@fcea8af
    entry_count: int = 5  # [official] hindsight-api/hindsight_api/engine/search/graph_retrieval.py@fcea8af
    entry_similarity: float = 0.5  # [official] hindsight-api/hindsight_api/engine/search/graph_retrieval.py@fcea8af
    min_activation: float = 0.1  # [official] hindsight-api/hindsight_api/engine/search/graph_retrieval.py@fcea8af

    def __post_init__(self) -> None:
        """Check the ranges that Eq. 4, 5 and 12 rely on.

        Raises:
            InvalidArgumentError: A setting is out of range.

        """
        # [std] a window of nothing is allowed, a division by 0 is not
        if not (self.temporal_window_hours >= 0 and self.temporal_decay_hours > 0):
            raise InvalidArgumentError("temporal_window_hours must not be negative and temporal_decay_hours above 0")
        require_unit_interval("semantic_threshold", self.semantic_threshold)
        require_open_unit_interval("decay", self.decay)
        require_positive("entry_count", self.entry_count)
        require_unit_interval("entry_similarity", self.entry_similarity)
        require_unit_interval("min_activation", self.min_activation)


@checked
@dataclass(frozen=True, slots=True)
class OpinionSettings:
    """How evidence moves an opinion."""

    step: float = 0.15  # [ours] the only step that gives both examples of Eq. 28-30
    similarity_threshold: float = 0.7  # [ours] same meaning of "related" as a semantic link

    def __post_init__(self) -> None:
        """Check both settings.

        Raises:
            InvalidArgumentError: The step is not between 0 and 1: every opinion would freeze, or jump to an end. Or the
                threshold is outside [0, 1].

        """
        require_open_unit_interval("step", self.step)
        require_unit_interval("similarity_threshold", self.similarity_threshold)


class SummaryScope(StrEnum):
    """What the summary of an entity is written from when new facts mention it."""

    EVERY_FACT = "every_fact"
    NEW_FACTS = "new_facts"


@checked
@dataclass(frozen=True, slots=True)
class SummarySettings:
    """How the observations of an entity are kept up to date.

    By default every fact about the entity is read again (Eq. 6). With `NEW_FACTS` a well-known entity costs fewer
    tokens: the last summary stands for the facts it covers, and only the new ones are read.
    """

    scope: SummaryScope = SummaryScope.EVERY_FACT
    # The paper does not say what to do with facts that do not fit into one request. Here they are read in parts, each
    # together with the summary of the parts before it.  [ours]
    # A summary that leaves no room for the next fact is kept as it is, and a new one begins. Only a fact that is too
    # long by itself makes a longer request, because no fact is cut.  [ours]
    request_tokens: int = SUMMARY_TOKENS

    def __post_init__(self) -> None:
        """Check the size of a request.

        Raises:
            InvalidArgumentError: It is not positive.

        """
        require_positive("request_tokens", self.request_tokens)


@checked
@dataclass(frozen=True, slots=True)
class ExtraContext:
    """What an answer reads besides the recalled facts, and at most how many tokens of it. 0 leaves a part out.

    By default an answer reads what recall returns within one token budget, as the paper says (§6.1 Eq. 34).

    `summary_tokens`: the summaries of the entities that the recalled facts mention. The paper has these summaries and
    says that answers may refer to them (§4.1.5), but it gives them no budget of their own. With this setting they no
    longer compete with the facts for the token budget.

    `transcript_tokens`: the conversations that the recalled facts were taken from, word for word. This is not in the
    paper. It comes from the authors' published code. A bank keeps its conversations only while this is above 0.
    """

    summary_tokens: int = 0  # Our choice: the paper describes no such budget, so the default adds nothing
    transcript_tokens: int = 0  # Our choice: the paper does not mention it, so the default adds nothing

    def __post_init__(self) -> None:
        """Check both limits.

        Raises:
            InvalidArgumentError: One is negative.

        """
        # Our choice: 0 is allowed, because it leaves the part out.
        if self.summary_tokens < 0 or self.transcript_tokens < 0:
            raise InvalidArgumentError("summary_tokens and transcript_tokens must not be negative")


# What the authors' own LoCoMo script shows the model besides the facts. The paper does not mention it.
# [official] hindsight-dev/benchmarks/common/benchmark_runner.py@fcea8af asks for both parts and gives the 2048.
# [official] hindsight-api/hindsight_api/engine/memory_engine.py@fcea8af has the 8192, as the default of recall.
AUTHORS_SCORING_CONTEXT: Final = ExtraContext(summary_tokens=2048, transcript_tokens=8192)


@checked
@dataclass(frozen=True, slots=True)
class Settings:
    """Everything a caller can tune. The defaults follow the paper."""

    fidelity: Fidelity = Fidelity.PAPER
    graph: GraphSettings = GraphSettings()
    opinions: OpinionSettings = OpinionSettings()
    summaries: SummarySettings = SummarySettings()
    extra_context: ExtraContext = ExtraContext()
    # Names one letter apart that were both seen this week score about 0.65 and are taken for the same entity.  [ours]
    # At 0.7 only a shared companion can make up for a different name.  [ours]
    entity_match_threshold: float = ENTITY_MATCH_THRESHOLD
    # [official] hindsight-api/hindsight_api/engine/memory_engine.py@fcea8af
    visits: Mapping[Effort, int] = field(default_factory=lambda: {Effort.LOW: 100, Effort.MID: 300, Effort.HIGH: 1000})

    def __post_init__(self) -> None:
        """Check the threshold, the efforts, and that extra context is not asked of the authors' `reflect`.

        Raises:
            InvalidArgumentError: One is out of range or missing, or the official fidelity is to read extra context.

        """
        require_unit_interval("entity_match_threshold", self.entity_match_threshold)
        if self.fidelity is Fidelity.OFFICIAL and self.extra_context != ExtraContext():
            raise InvalidArgumentError(
                "extra_context needs the paper's fidelity: the authors' reflect reads only facts"
            )
        if missing := set(Effort) - self.visits.keys():
            raise InvalidArgumentError(f"visits must have a number for {', '.join(sorted(missing))}")
        for effort, count in self.visits.items():
            require_positive(f"visits[{effort}]", count)
