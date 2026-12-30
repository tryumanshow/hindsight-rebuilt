"""Calls of the records, the graph, the ranking and the time expressions."""

from datetime import timedelta

from example_calls.parts import CAUSAL, MENTION, NOW, PERIOD, Examples, NoDates, ann, fact
from hindsight_memory.core import config
from hindsight_memory.core.config import GraphSettings
from hindsight_memory.core.records import CausalRelation, EntityType, LinkKind, Network, RankedFact
from hindsight_memory.graph.entity_resolution import KnownEntity
from hindsight_memory.ranking.channels import KeywordCorpus
from hindsight_memory.testing.fakes import WordCounter
from hindsight_memory.timeline.date_ranges import DateRangeParser

EXAMPLES: Examples = {
    "hindsight_memory.core.records.dated_text": lambda: {"text": "a", "occurred": PERIOD, "mentioned_at": NOW},
    "hindsight_memory.core.annotations.matcher_of": lambda: {"hint": int},
    "hindsight_memory.core.checks.checked": lambda: {"target": lambda: None},
    "hindsight_memory.core.checks.require_aware": lambda: {"name": "moment", "moment": NOW},
    "hindsight_memory.core.checks.require_positive": lambda: {"name": "count", "count": 1},
    "hindsight_memory.core.checks.require_text": lambda: {"name": "text", "text": "a"},
    "hindsight_memory.core.checks.require_unit_interval": lambda: {"name": "number", "number": 0.5},
    "hindsight_memory.core.config.name_revision": lambda: {"model_name": "a-model"},
    "hindsight_memory.core.config.EntityWeights": lambda: {"name": 0.5, "cooccurrence": 0.3, "time": 0.2},
    "hindsight_memory.core.config.GraphSettings": lambda: {
        "temporal_window_hours": 24.0,
        "temporal_decay_hours": 24.0,
        "semantic_threshold": 0.7,
        "decay": 0.8,
        "entry_count": 5,
        "entry_similarity": 0.5,
        "min_activation": 0.1,
    },
    "hindsight_memory.core.config.ExtraContext": lambda: {"summary_tokens": 100, "transcript_tokens": 100},
    "hindsight_memory.core.config.SummarySettings": lambda: {
        "scope": config.SummaryScope.NEW_FACTS,
        "request_tokens": 1000,
    },
    "hindsight_memory.core.config.OpinionSettings": lambda: {"step": 0.1, "similarity_threshold": 0.7},
    "hindsight_memory.core.contracts.Prompt": lambda: {"system": "a", "user": "b", "temperature": 0.5},
    "hindsight_memory.core.records.DateRange": lambda: {"start": NOW, "end": NOW},
    "hindsight_memory.core.records.DateRange.overlaps": lambda: {"self": PERIOD, "other": PERIOD},
    "hindsight_memory.core.records.Entity": lambda: {
        "entity_id": "ann",
        "name": "Ann",
        "entity_type": EntityType.PERSON,
        "last_seen": NOW,
    },
    "hindsight_memory.core.records.Fact": lambda: {
        "fact_id": "f",
        "text": "Ann sails",
        "embedding": fact().embedding,
        "network": Network.OPINION,
        "mentioned_at": NOW,
        "occurred": PERIOD,
        "confidence": 0.5,
        "context": "talk",
        "access_count": 1,
        "entity_ids": ("ann",),
        "batch_id": "one",
    },
    "hindsight_memory.core.records.Link": lambda: {
        "source_id": "f",
        "target_id": "g",
        "kind": LinkKind.CAUSAL,
        "weight": 1.0,
        "entity_id": "ann",
        "relation": CausalRelation.CAUSES,
    },
    "hindsight_memory.core.records.RankedFact": lambda: {"fact": fact(), "score": 1.0},
    "hindsight_memory.core.vectors.cosine_similarities": lambda: {
        "vector": fact().embedding,
        "others": [fact().embedding, fact().embedding],
    },
    "hindsight_memory.graph.activation.link_multiplier": lambda: {"link": CAUSAL},
    "hindsight_memory.graph.activation.spread_activation": lambda: {
        "entries": {"f": 1.0},
        "list_links": lambda ids: [CAUSAL] if "f" in ids else [],
        "visit_limit": 5,
        "settings": GraphSettings(),
    },
    "hindsight_memory.graph.entity_resolution.KnownEntity": lambda: {
        "entity": ann(),
        "companions": frozenset({"Bob"}),
    },
    "hindsight_memory.graph.entity_resolution.Mention": lambda: {
        "name": "Ann",
        "entity_type": EntityType.PERSON,
        "seen_at": NOW,
        "companions": frozenset({"Bob"}),
    },
    "hindsight_memory.graph.entity_resolution.name_similarity": lambda: {"left": "Ann", "right": "Anna"},
    "hindsight_memory.graph.entity_resolution.resolve_mention": lambda: {
        "mention": MENTION,
        "known_entities": [KnownEntity(ann(), frozenset())],
        "threshold": 0.7,
    },
    "hindsight_memory.graph.entity_resolution.score_match": lambda: {
        "mention": MENTION,
        "known": KnownEntity(ann(), frozenset()),
    },
    "hindsight_memory.graph.links.causal_link": lambda: {
        "weight": 1.0,
        "source_id": "f",
        "target_id": "g",
        "relation": CausalRelation.CAUSES,
    },
    "hindsight_memory.graph.links.entity_links": lambda: {"fact": fact(), "others": [fact("g")]},
    "hindsight_memory.graph.links.semantic_links": lambda: {
        "fact": fact(),
        "others": [fact("g")],
        "threshold": 0.5,
    },
    "hindsight_memory.graph.links.temporal_links": lambda: {
        "fact": fact(),
        "others": [fact("g")],
        "settings": GraphSettings(),
    },
    "hindsight_memory.graph.links.temporal_weight": lambda: {
        "gap": timedelta(hours=1),
        "settings": GraphSettings(),
    },
    "hindsight_memory.ranking.channels.KeywordCorpus": lambda: {
        "fact_count": 1,
        "mean_length": 2.0,
        "fact_frequency": {"ann": 1},
    },
    "hindsight_memory.ranking.channels.KeywordCorpus.from_texts": lambda: {"fact_words": [["ann", "sails"]]},
    "hindsight_memory.ranking.channels.KeywordCorpus.score": lambda: {
        "self": KeywordCorpus.from_texts([["ann", "sails"]]),
        "query_words": ["ann"],
        "fact_words": ["ann", "sails"],
    },
    "hindsight_memory.ranking.channels.cosine_similarity": lambda: {
        "left": fact().embedding,
        "right": fact().embedding,
    },
    "hindsight_memory.ranking.channels.rank_by_period": lambda: {
        "facts": [fact()],
        "query_period": PERIOD,
        "limit": 5,
    },
    "hindsight_memory.ranking.channels.rank_by_keywords": lambda: {
        "query": "sails",
        "facts": [fact()],
        "limit": 5,
    },
    "hindsight_memory.ranking.channels.rank_by_similarity": lambda: {
        "query_embedding": fact().embedding,
        "facts": [fact()],
        "limit": 5,
    },
    "hindsight_memory.ranking.channels.temporal_score": lambda: {
        "fact_period": PERIOD,
        "query_period": PERIOD,
    },
    "hindsight_memory.ranking.channels.tokenize": lambda: {"text": "Ann sails"},
    "hindsight_memory.ranking.fusion.cut_to_tokens": lambda: {
        "text": "Ann sails",
        "token_budget": 1,
        "counter": WordCounter(),
    },
    "hindsight_memory.ranking.fusion.fit_token_budget": lambda: {
        "ranking": [RankedFact(fact(), 1.0)],
        "token_budget": 50,
        "counter": WordCounter(),
    },
    "hindsight_memory.ranking.fusion.fuse_rankings": lambda: {"rankings": [["f", "g"]], "rrf_k": 60},
    "hindsight_memory.timeline.date_ranges.DateRangeParser": lambda: {"fallback": NoDates()},
    "hindsight_memory.timeline.date_ranges.DateRangeParser.find_range": lambda: {
        "self": DateRangeParser(),
        "query": "What happened yesterday?",
        "now": NOW,
    },
    "hindsight_memory.timeline.periods.find_ends": lambda: {"query": "from March to May"},
    "hindsight_memory.timeline.periods.find_period": lambda: {
        "query": "What happened yesterday?",
        "now": NOW,
    },
    "hindsight_memory.ranking.channels.rank_scored": lambda: {"scored": [(fact(), 0.5)], "limit": 5},
    "hindsight_memory.timeline.date_ranges.date_settings": lambda: {"now": NOW},
    "hindsight_memory.timeline.periods.find_named_period": lambda: {"query": "yesterday", "now": NOW},
    "hindsight_memory.timeline.periods.month_period": lambda: {"year": 2024, "month": 5},
}
