"""Ask both stores the same questions about the same bank and count the answers that differ."""

import json
from collections.abc import Callable
from datetime import timedelta

import numpy as np
from databases import open_schema, temporary_schema
from random_banks import (
    NETWORKS,
    STARTS_AT,
    WORDS,
    fill_bank,
    list_people,
    list_random_causes,
    list_random_facts,
    random_vector,
)

from hindsight_memory.core.records import DateRange, Fact, Link, Network, RankedFact
from hindsight_memory.store.contract import MemoryStore, SearchScope
from hindsight_memory.store.in_process import InProcessMemoryStore
from hindsight_memory.store.migrations import migrate
from hindsight_memory.store.postgres import PostgresMemoryStore

DIMENSION = 16
FACTS = 400
ROUNDS = 10
DIGITS = 4


def ranked(found: list[RankedFact]) -> list[object]:
    """Return ids and rounded scores."""
    return [(each.fact.fact_id, round(each.score, DIGITS)) for each in found]


def linked(links: list[Link]) -> list[object]:
    """Return the links in one order, with rounded weights."""
    return sorted((each.source_id, each.target_id, str(each.kind), round(each.weight, DIGITS)) for each in links)


def ids(facts: list[Fact]) -> list[object]:
    """Return the ids and access counts of facts."""
    return [(each.fact_id, each.access_count, each.confidence) for each in facts]


def list_questions(facts: list[Fact]) -> list[Callable[[MemoryStore], list[object]]]:
    """Return what to ask of each store. Writes come last, followed by what they changed."""
    vectors = np.random.default_rng(7)
    questions: list[Callable[[MemoryStore], list[object]]] = []
    for number in range(ROUNDS):
        vector = random_vector(vectors, DIMENSION)
        query = " ".join(WORDS[number * 5 : number * 5 + 4])
        begins = STARTS_AT + timedelta(days=30 * number)
        period = DateRange(begins, begins + timedelta(days=45))
        seeds = [each.fact_id for each in facts[number * 7 : number * 7 + 7]]
        for network in NETWORKS:
            for scope in (SearchScope("b", network), SearchScope("b", network, period)):
                questions += [
                    lambda store, scope=scope, vector=vector: ranked(store.search_by_similarity(scope, vector, 9)),
                    lambda store, scope=scope, query=query: ranked(store.search_by_keywords(scope, query, 9)),
                    lambda store, scope=scope, period=period: ranked(store.search_by_period(scope, period, 9)),
                    lambda store, scope=scope, seeds=seeds: linked(store.list_links(scope, seeds, 9)),
                ]
    person = facts[0].entity_ids[0]
    gone, counted = [each.fact_id for each in facts[:5]], [each.fact_id for each in facts[5:9]]
    questions += [
        lambda store: linked(store.list_causal_links("b", [each.fact_id for each in facts])),
        lambda store: ids(store.list_facts_about("b", [person], [Network.WORLD, Network.EXPERIENCE])),
        lambda store: [store.count_access("b", counted), *ids(store.list_facts("b", counted))],
        lambda store: [store.delete_facts("b", gone), *ids(store.list_page("b", "", FACTS))],
        lambda store: linked(store.list_causal_links("b", [each.fact_id for each in facts])),
        lambda store: sorted((each.entity.entity_id, each.mentions) for each in store.claim_stale_entities("b", 99)),
        lambda store: [store.delete_bank("b"), store.delete_bank("b")],
    ]
    return questions


def main() -> None:
    """Print one EVIDENCE line."""
    people = list_people(30)
    facts = list_random_facts(FACTS, DIMENSION, people)
    links = list_random_causes(facts, 60)
    questions = list_questions(facts)
    with temporary_schema() as schema, open_schema(schema) as pool:
        migrate(pool, DIMENSION)
        stores: tuple[MemoryStore, MemoryStore] = (InProcessMemoryStore(), PostgresMemoryStore(pool))
        for store in stores:
            fill_bank(store, facts, people, links)
        answers = [[question(store) for store in stores] for question in questions]
    evidence = {
        "scenarios": len(questions),
        "without_answers": sum(not left for left, _ in answers),
        "mismatches": sum(left != right for left, right in answers),
    }
    print("EVIDENCE " + json.dumps(evidence))


if __name__ == "__main__":
    main()
