"""Links, spreading activation and entity matching of the authors' code."""

from collections import deque
from collections.abc import Callable, Collection, Mapping, Sequence
from datetime import datetime, timedelta
from difflib import SequenceMatcher

from hindsight_memory.core.checks import checked, require_positive, require_unit_interval
from hindsight_memory.core.config import ENTITY_MATCH_THRESHOLD, GraphSettings
from hindsight_memory.core.records import Entity, Fact, Link, LinkKind
from hindsight_memory.graph import activation, links
from hindsight_memory.graph.entity_resolution import KnownEntity, Mention, weigh_match
from hindsight_memory.official.config import (
    BATCH,
    BATCH_LINKS,
    ENTITY_LINKS,
    SEMANTIC_LINKS,
    TEMPORAL_FLOOR,
    TEMPORAL_LINKS,
)

__all__ = [
    "entity_links",
    "event_date",
    "link_multiplier",
    "resolve_mention",
    "semantic_links",
    "spread_activation",
    "temporal_links",
    "temporal_weight",
]


@checked
def event_date(fact: Fact) -> datetime:
    """Return the one date by which facts are compared in time.

    Args:
        fact: The fact.

    Returns:
        When it began, or when it was mentioned if that is not known.

    """
    return fact.occurred.start if fact.occurred else fact.mentioned_at


@checked
def entity_links(fact: Fact, others: Sequence[Fact]) -> list[Link]:
    """Link a fact to the facts nearest before and after it that share an entity.

    A fact is linked, when it is stored, with the most recent ones of each entity. Seen from any fact these are the
    nearest before it and the nearest after it.

    Args:
        fact: The source of the links.
        others: The facts to link to.

    Returns:
        One link per shared entity and fact, each with weight 1.

    """
    found = []
    for entity_id in dict.fromkeys(fact.entity_ids):
        sharing = [other for other in others if entity_id in other.entity_ids and other.fact_id != fact.fact_id]
        sharing.sort(key=_age)
        before = [other for other in sharing if _age(other) < _age(fact)]
        near = [*before[-ENTITY_LINKS:], *sharing[len(before) :][:ENTITY_LINKS]]
        found += [Link(fact.fact_id, other.fact_id, LinkKind.ENTITY, 1.0, entity_id=entity_id) for other in near]
    return found


@checked
def temporal_weight(gap: timedelta, settings: GraphSettings) -> float:
    """Weigh a link by the time between two facts: linear, with a floor.

    Args:
        gap: The time between the facts.
        settings: The linking window.

    Returns:
        A weight, 0.0 outside the window.

    """
    hours = abs(gap).total_seconds() / 3600  # [std] seconds in an hour
    if hours > settings.temporal_window_hours:
        return 0.0
    return max(TEMPORAL_FLOOR, 1.0 - hours / settings.temporal_window_hours)


@checked
def temporal_links(fact: Fact, others: Sequence[Fact], settings: GraphSettings) -> list[Link]:
    """Link a fact to the few that are closest in time.

    Args:
        fact: The source of the links.
        others: The facts to link to.
        settings: The linking window.

    Returns:
        The links, the closest first.

    """
    window = timedelta(hours=settings.temporal_window_hours)
    gaps = [(other, abs(event_date(other) - event_date(fact))) for other in others if other.fact_id != fact.fact_id]
    close = sorted(
        ((other, gap) for other, gap in gaps if gap <= window),
        key=lambda pair: (pair[1], -pair[0].mentioned_at.timestamp(), pair[0].fact_id),
    )
    return [
        Link(fact.fact_id, other.fact_id, LinkKind.TEMPORAL, temporal_weight(gap, settings))
        for other, gap in close[:TEMPORAL_LINKS]
    ]


@checked
def semantic_links(fact: Fact, others: Sequence[Fact], threshold: float) -> list[Link]:
    """Link a fact to the few most similar ones stored before it, and to as many stored together with it.

    Args:
        fact: The source of the links.
        others: The facts to link to.
        threshold: The least cosine similarity that makes a link.

    Returns:
        The links, weighted by similarity.

    """
    similar = links.semantic_links(fact, others, threshold)
    batch = {other.fact_id for other in others if other.batch_id and other.batch_id == fact.batch_id}
    earlier = {other.fact_id for other in others if other.mentioned_at <= fact.mentioned_at} - batch
    before = [link for link in similar if link.target_id in earlier]
    together = [link for link in similar if link.target_id in batch]
    return [*_strongest(before, SEMANTIC_LINKS), *_strongest(together, SEMANTIC_LINKS)]


@checked
def link_multiplier(link: Link) -> float:
    """Return how strongly a kind of link carries activation.

    Args:
        link: The link.

    Returns:
        More than 1 for causal links, 1 for all others.

    """
    return 1.0 if link.kind is LinkKind.ENTITY else activation.link_multiplier(link)


@checked
def spread_activation(
    entries: Mapping[str, float],
    list_links: Callable[[Sequence[str]], Sequence[Link]],
    visit_limit: int,
    settings: GraphSettings,
) -> dict[str, float]:
    """Walk a queue in batches, where the first path to a fact decides.

    Args:
        entries: Entry facts and their similarity to the query.
        list_links: Returns the links that leave the given facts.
        visit_limit: The most facts to visit.
        settings: The decay per step and the activation below which a path stops.

    Returns:
        The activation of every visited fact, in the order of the visits.

    Raises:
        InvalidArgumentError: The limit is below 1.

    """
    require_positive("visit_limit", visit_limit)
    activations: dict[str, float] = {}
    queue = deque(sorted(entries.items(), key=lambda pair: -pair[1]))
    while queue and len(activations) < visit_limit:
        batch: dict[str, float] = {}
        while queue and len(batch) < BATCH and len(activations) < visit_limit:
            fact_id, strength = queue.popleft()
            if fact_id not in activations:
                batch[fact_id] = activations[fact_id] = strength
        leaving = sorted(list_links(list(batch)), key=lambda link: -link.weight) if batch else []
        strong = [link for link in leaving if link.weight >= settings.min_activation]
        for link in strong[: len(batch) * BATCH_LINKS]:
            reached = batch[link.source_id] * link.weight * link_multiplier(link) * settings.decay
            if link.target_id not in activations and reached > settings.min_activation:
                queue.append((link.target_id, reached))
    return activations


@checked
def resolve_mention(
    mention: Mention, known_entities: Collection[KnownEntity], threshold: float = ENTITY_MATCH_THRESHOLD
) -> Entity | None:
    """Pick the entity a mention refers to among those whose names contain one another.

    Args:
        mention: The mention to place.
        known_entities: The entities of the bank.
        threshold: The score a match must exceed.

    Returns:
        The best entity above the threshold, or None when the mention is a new entity.

    Raises:
        InvalidArgumentError: The threshold is outside [0, 1].

    """
    require_unit_interval("threshold", threshold)
    name = mention.name.casefold()
    scored = [
        (weigh_match(SequenceMatcher(None, name, other).ratio(), mention, known), known.entity)
        for known in known_entities
        if name in (other := known.entity.name.casefold()) or other in name
    ]
    score, entity = max(scored, key=lambda pair: pair[0], default=(0.0, None))
    return entity if score > threshold else None


def _age(fact: Fact) -> tuple[datetime, str]:
    """Order facts by when they were said, which stands for the order they were stored in."""
    return fact.mentioned_at, fact.fact_id


def _strongest(links: list[Link], limit: int) -> list[Link]:
    """Keep the heaviest links."""
    return sorted(links, key=lambda link: -link.weight)[:limit]
