"""Calls of the stores."""

from collections.abc import Callable
from typing import Any

from example_calls.outside import pool, pool_to_empty
from example_calls.parts import CAUSAL, PERIOD, PROFILE, Example, Examples, ann, copy, fact, fill, filled, opinion
from hindsight_memory.core.config import GraphSettings
from hindsight_memory.core.records import Network
from hindsight_memory.store.contract import OpinionRevision, SearchScope
from hindsight_memory.store.link_rules import LinkRules
from hindsight_memory.store.postgres import PostgresMemoryStore


def store_examples(name: str, make: Callable[[], Any]) -> dict[str, Example]:
    """Give a call of every method that all stores share."""
    scope = SearchScope("b", Network.WORLD)
    calls: dict[str, dict[str, Any]] = {
        "add_facts": {
            "bank_id": "b",
            "facts": [fact("n")],
            "entities": [ann()],
            "links": [CAUSAL],
            "revisions": [OpinionRevision(opinion(), opinion())],
            "transcript": "Ann: I sail",
        },
        "copy_bank": {"bank_id": "b"},
        "create_bank": {"bank_id": "new", "copy": copy()},
        "claim_stale_entities": {"bank_id": "b", "limit": 1},
        "count_access": {"bank_id": "b", "fact_ids": ["f"]},
        "delete_bank": {"bank_id": "b"},
        "delete_facts": {"bank_id": "b", "fact_ids": ["f"]},
        "get_profile": {"bank_id": "b"},
        "list_causal_links": {"bank_id": "b", "fact_ids": ["f"]},
        "list_entities": {"bank_id": "b"},
        "list_facts": {"bank_id": "b", "fact_ids": ["f"]},
        "list_facts_about": {"bank_id": "b", "entity_ids": ["ann"], "networks": [Network.WORLD], "limit": 5},
        "list_links": {"scope": scope, "fact_ids": ["f"], "limit": 5},
        "list_transcripts": {"bank_id": "b", "batch_ids": ["day"]},
        "list_page": {"bank_id": "b", "after_id": "a", "limit": 5},
        "release_stale_entity": {"bank_id": "b", "entity_id": "ann", "claimed": 1},
        "replace_observations": {
            "bank_id": "b",
            "entity_id": "ann",
            "observations": [fact("n", Network.OBSERVATION)],
            "claimed": 1,
        },
        "revise_opinion": {"bank_id": "b", "before": opinion(), "after": opinion()},
        "save_profile": {"bank_id": "b", "profile": PROFILE, "expected": PROFILE},
        "search_by_keywords": {"scope": scope, "query": "Ann", "limit": 5},
        "search_by_period": {"scope": scope, "period": PERIOD, "limit": 5},
        "search_by_similarity": {"scope": scope, "embedding": fact().embedding, "limit": 5},
    }
    return {f"{name}.{call}": lambda given=given: {"self": make(), **given} for call, given in calls.items()}


EXAMPLES: Examples = {
    "hindsight_memory.store.contract.BankCopy": lambda: {
        "profile": PROFILE,
        "entities": (ann(),),
        "facts": (fact(),),
        "causal_links": (CAUSAL,),
        "stale_entity_ids": frozenset({"ann"}),
        "transcripts": {"day": "Ann: I sail"},
    },
    "hindsight_memory.store.contract.OpinionRevision": lambda: {"before": opinion(), "after": opinion()},
    "hindsight_memory.store.contract.ProfileRevision": lambda: {"before": PROFILE, "after": PROFILE},
    "hindsight_memory.store.contract.StaleEntity": lambda: {"entity": ann(), "mentions": 1, "unread_ids": ("f",)},
    "hindsight_memory.store.contract.SearchScope": lambda: {
        "bank_id": "b",
        "network": Network.WORLD,
        "period": PERIOD,
    },
    "hindsight_memory.store.contract.SearchScope.contains": lambda: {
        "self": SearchScope("b", Network.WORLD, PERIOD),
        "fact": fact(),
    },
    "hindsight_memory.store.in_process.InProcessMemoryStore": lambda: {"graph": GraphSettings()},
    **store_examples("hindsight_memory.store.in_process.InProcessMemoryStore", filled),
    "hindsight_memory.store.link_rules.LinkRules": lambda: {"graph": GraphSettings()},
    "hindsight_memory.store.link_rules.LinkRules.strongest_links": lambda: {
        "self": LinkRules(GraphSettings()),
        "source": fact(),
        "others": [fact("g")],
        "causal": [CAUSAL],
        "limit": 5,
        "is_in_scope": lambda _: True,
    },
    "hindsight_memory.store.migrations.drop_schema": lambda: {"pool": pool_to_empty()},
    "hindsight_memory.store.migrations.begin": lambda: {"pool": pool()},
    "hindsight_memory.store.migrations.migrate": lambda: {"pool": pool(), "dimension": 4, "embedding_model": ""},
    "hindsight_memory.store.postgres.PostgresMemoryStore": lambda: {
        "pool": pool(),
        "graph": GraphSettings(),
    },
    **store_examples("hindsight_memory.store.postgres.PostgresMemoryStore", lambda: fill(PostgresMemoryStore(pool()))),
    "hindsight_memory.store.link_rules.LinkRules.derive_links": lambda: {
        "self": LinkRules(GraphSettings()),
        "source": fact(),
        "others": [fact("g")],
    },
    "hindsight_memory.store.link_rules.LinkRules.multiplier": lambda: {
        "self": LinkRules(GraphSettings()),
        "link": CAUSAL,
    },
}
