"""Let several processes write to one bank at once, then look for lost, doubled or half-written records."""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from datetime import timedelta

import numpy as np
from databases import open_schema, temporary_schema
from random_banks import STARTS_AT

from hindsight_memory.core.profile import BankProfile
from hindsight_memory.core.records import Entity, EntityType, Fact, Network
from hindsight_memory.store.migrations import migrate
from hindsight_memory.store.postgres import PostgresMemoryStore

REPLICAS = 4
WRITES = 50
NAMES = ("Alice", "Bob", "Carol")
SHARED = "shared"
STEP = 0.001


def make_fact(fact_id: str, network: Network, entity_ids: tuple[str, ...] = ()) -> Fact:
    """Return a small fact."""
    confidence = 0.0 if network is Network.OPINION else None
    return Fact(
        fact_id, "text", np.ones(4, np.float32), network, STARTS_AT, confidence=confidence, entity_ids=entity_ids
    )


def write_much(work: tuple[str, int]) -> int:
    """Add facts, count reads and strengthen the shared opinion. Returns how often the opinion was revised."""
    schema, replica = work
    revised = 0
    with open_schema(schema, size=2) as pool:
        store = PostgresMemoryStore(pool)
        for number in range(WRITES):
            moment = STARTS_AT + timedelta(seconds=number)
            order = NAMES if replica % 2 else NAMES[::-1]
            people = [Entity(f"{replica}-{number}-{name}", name, EntityType.PERSON, moment) for name in order]
            entity_ids = tuple(each.entity_id for each in people)
            store.add_facts("b", [make_fact(f"{replica}-{number}", Network.WORLD, entity_ids)], people, [])
            store.count_access("b", [SHARED])
            while True:
                before = store.list_facts("b", [SHARED])[0]
                after = replace(before, confidence=round((before.confidence or 0.0) + STEP, 6))
                if store.revise_opinion("b", before, after):
                    revised += 1
                    break
    return revised


def main() -> None:
    """Print one EVIDENCE line."""
    with temporary_schema() as schema, open_schema(schema) as pool:
        migrate(pool, 4)
        store = PostgresMemoryStore(pool)
        store.save_profile("b", BankProfile("Marvin"))
        store.add_facts("b", [make_fact(SHARED, Network.OPINION)], [], [])
        with ProcessPoolExecutor(REPLICAS) as processes:
            revised = sum(processes.map(write_much, [(schema, replica) for replica in range(REPLICAS)]))
        facts = store.list_page("b", "", REPLICAS * WRITES + 9)
        entities = {each.entity.entity_id for each in store.list_entities("b")}
        shared = store.list_facts("b", [SHARED])[0]
    writes = REPLICAS * WRITES
    wrong = {
        "facts": abs(len(facts) - writes - 1),
        "entities": abs(len(entities) - len(NAMES)),
        "strays": sum(not set(each.entity_ids) <= entities for each in facts),
        "reads": abs(shared.access_count - writes),
        "revisions": abs(revised - writes) + (round((shared.confidence or 0.0) / STEP) != writes),
    }
    print(json.dumps(wrong), file=sys.stderr)
    evidence = {"replicas": REPLICAS, "writes": writes, "inconsistencies": sum(wrong.values())}
    print("EVIDENCE " + json.dumps(evidence))


if __name__ == "__main__":
    main()
