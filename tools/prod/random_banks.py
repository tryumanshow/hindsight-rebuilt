"""Banks of random but repeatable facts for the checks."""

import random
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

import numpy as np

from hindsight_memory.core.contracts import Embedding
from hindsight_memory.core.profile import BankProfile
from hindsight_memory.core.records import CausalRelation, DateRange, Entity, EntityType, Fact, Link, Network
from hindsight_memory.graph.links import causal_link
from hindsight_memory.store.contract import MemoryStore

STARTS_AT = datetime(2024, 1, 1, tzinfo=UTC)
WORDS = [f"word{number}" for number in range(400)]
NETWORKS = [Network.WORLD, Network.EXPERIENCE, Network.OPINION]
BATCH = 500


def random_vector(source: np.random.Generator, dimension: int) -> Embedding:
    """Return a direction as an embedding."""
    vector = source.normal(size=dimension).astype(np.float32)
    return vector / np.linalg.norm(vector)


def list_people(count: int) -> list[Entity]:
    """Return ``count`` entities with names that never match each other."""
    return [Entity(f"e{number:04}", f"Person {number:04}", EntityType.PERSON, STARTS_AT) for number in range(count)]


def list_random_facts(count: int, dimension: int, people: Sequence[Entity], seed: int = 0) -> list[Fact]:
    """Return facts spread over a year, the networks and the people."""
    words, vectors = random.Random(seed), np.random.default_rng(seed)
    facts = []
    for number in range(count):
        network = words.choice(NETWORKS)
        moment = STARTS_AT + timedelta(minutes=words.randrange(365 * 24 * 60))
        occurred = DateRange(moment - timedelta(days=words.randrange(9)), moment) if words.random() < 0.7 else None
        facts.append(
            Fact(
                f"f{number:06}",
                " ".join(words.sample(WORDS, 12)),
                random_vector(vectors, dimension),
                network,
                moment,
                occurred,
                confidence=0.5 if network is Network.OPINION else None,
                entity_ids=tuple(sorted(each.entity_id for each in words.sample(people, 2))),
            )
        )
    return facts


def list_random_causes(facts: Sequence[Fact], count: int, seed: int = 0) -> list[Link]:
    """Return causal links between random pairs of the facts."""
    words = random.Random(seed)
    pairs = [words.sample(facts, 2) for _ in range(count)]
    return [causal_link(source.fact_id, target.fact_id, CausalRelation.CAUSES) for source, target in pairs]


def fill_bank(store: MemoryStore, facts: Sequence[Fact], people: Sequence[Entity], links: Sequence[Link]) -> None:
    """Write everything into the bank "b"."""
    store.save_profile("b", BankProfile("Marvin"))
    for start in range(0, len(facts), BATCH):
        store.add_facts("b", facts[start : start + BATCH], people if start == 0 else [], [])
    store.add_facts("b", [], [], links)
