"""Constants of the authors' code where it departs from the paper."""

from typing import Final

__all__ = [
    "BATCH",
    "BATCH_LINKS",
    "CHUNK_CHARS",
    "DUPLICATE_HOURS",
    "DUPLICATE_SIMILARITY",
    "ENTITY_LINKS",
    "MIN_SIMILARITY",
    "OBSERVED_ENTITIES",
    "OBSERVED_FACTS",
    "OBSERVED_MINIMUM",
    "RECENCY_DAYS",
    "SECONDS_PER_FACT",
    "SEMANTIC_LINKS",
    "TEMPORAL_FLOOR",
    "TEMPORAL_LINKS",
    "WORD_SCORE",
]

CHUNK_CHARS: Final = 3000  # [official] hindsight-api/hindsight_api/engine/retain/fact_extraction.py@fcea8af
ENTITY_LINKS: Final = 50  # [official] hindsight-api/hindsight_api/engine/retain/link_utils.py@fcea8af
TEMPORAL_LINKS: Final = 10  # [official] hindsight-api/hindsight_api/engine/retain/link_utils.py@fcea8af
SEMANTIC_LINKS: Final = 5  # [official] hindsight-api/hindsight_api/engine/retain/link_utils.py@fcea8af
TEMPORAL_FLOOR: Final = 0.3  # [official] hindsight-api/hindsight_api/engine/retain/link_utils.py@fcea8af
MIN_SIMILARITY: Final = 0.3  # [official] hindsight-api/hindsight_api/engine/search/retrieval.py@fcea8af
WORD_SCORE: Final = 0.1  # [std] what ts_rank_cd of PostgreSQL, which the official code calls, gives a word by default
SECONDS_PER_FACT: Final = 10  # [official] hindsight-api/hindsight_api/engine/retain/fact_extraction.py@fcea8af
DUPLICATE_SIMILARITY: Final = 0.95  # [official] hindsight-api/hindsight_api/engine/memory_engine.py@fcea8af
DUPLICATE_HOURS: Final = 24  # [official] hindsight-api/hindsight_api/engine/retain/deduplication.py@fcea8af
OBSERVED_ENTITIES: Final = 5  # [official] hindsight-api/hindsight_api/engine/retain/observation_regeneration.py@fcea8af
OBSERVED_MINIMUM: Final = 5  # [official] hindsight-api/hindsight_api/engine/retain/observation_regeneration.py@fcea8af
RECENCY_DAYS: Final = 365  # [official] hindsight-api/hindsight_api/engine/memory_engine.py@fcea8af
BATCH: Final = 20  # [official] hindsight-api/hindsight_api/engine/search/graph_retrieval.py@fcea8af
BATCH_LINKS: Final = 20  # [official] hindsight-api/hindsight_api/engine/search/graph_retrieval.py@fcea8af
# [official] hindsight-api/hindsight_api/engine/retain/observation_regeneration.py@fcea8af
OBSERVED_FACTS: Final = 50
