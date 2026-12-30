"""Weights of the four kinds of link (§4.1.4, Eq. 3-5)."""

import math
from collections.abc import Sequence
from datetime import timedelta

from hindsight_memory.core.checks import checked, require_unit_interval
from hindsight_memory.core.config import GraphSettings
from hindsight_memory.core.errors import InvalidArgumentError
from hindsight_memory.core.records import CausalRelation, Fact, Link, LinkKind
from hindsight_memory.core.vectors import cosine_similarities

__all__ = ["causal_link", "entity_links", "semantic_links", "temporal_links", "temporal_weight"]


@checked
def entity_links(fact: Fact, others: Sequence[Fact]) -> list[Link]:
    """Link a fact to every other fact that mentions one of its entities (Eq. 3).

    Args:
        fact: The source of the links.
        others: The facts to link to.

    Returns:
        One link of weight 1.0 per shared entity. The way back is the same call from the other side.

    """
    return [
        Link(fact.fact_id, other.fact_id, LinkKind.ENTITY, 1.0, entity_id=entity_id)
        for entity_id in dict.fromkeys(fact.entity_ids)
        for other in others
        if entity_id in other.entity_ids and other.fact_id != fact.fact_id
    ]


@checked
def temporal_weight(gap: timedelta, settings: GraphSettings) -> float:
    """Weigh a gap in time (Eq. 4).

    Args:
        gap: The time between two facts, of either sign.
        settings: The linking window and the decay.

    Returns:
        A weight in (0, 1].

    """
    hours = abs(gap).total_seconds() / 3600  # [std] seconds in an hour
    return math.exp(-hours / settings.temporal_decay_hours)


@checked
def temporal_links(fact: Fact, others: Sequence[Fact], settings: GraphSettings) -> list[Link]:
    """Link a fact to the others that are close in time.

    Args:
        fact: The source of the links.
        others: The facts to link to.
        settings: The linking window and the decay.

    Returns:
        One link per fact inside the window.

    """
    window = timedelta(hours=settings.temporal_window_hours)
    gaps = [(other, abs(other.event_time() - fact.event_time())) for other in others if other.fact_id != fact.fact_id]
    return [
        Link(fact.fact_id, other.fact_id, LinkKind.TEMPORAL, temporal_weight(gap, settings))
        for other, gap in gaps
        if gap <= window
    ]


@checked
def semantic_links(fact: Fact, others: Sequence[Fact], threshold: float) -> list[Link]:
    """Link a fact to the others with a cosine similarity of at least the threshold (Eq. 5).

    Args:
        fact: The source of the links.
        others: The facts to link to.
        threshold: The smallest similarity that makes a link.

    Returns:
        One link per similar fact, weighted by the similarity.

    Raises:
        InvalidArgumentError: The threshold is outside [0, 1].

    """
    require_unit_interval("threshold", threshold)
    similarities = cosine_similarities(fact.embedding, [other.embedding for other in others])
    return [
        Link(fact.fact_id, other.fact_id, LinkKind.SEMANTIC, min(float(similarity), 1.0))
        for other, similarity in zip(others, similarities, strict=True)
        if similarity >= threshold and other.fact_id != fact.fact_id
    ]


@checked
def causal_link(source_id: str, target_id: str, relation: CausalRelation, weight: float = 1.0) -> Link:
    """Make the link for a causal relation the model extracted.

    Args:
        source_id: The fact the relation is stated from.
        target_id: The fact it points to.
        relation: The sense of the relation.
        weight: How strong it is. Always 1.0 in the paper.

    Returns:
        The link.

    Raises:
        InvalidArgumentError: Both ends are the same fact.

    """
    if source_id == target_id:
        raise InvalidArgumentError("target_id must name another fact than source_id")
    return Link(source_id, target_id, LinkKind.CAUSAL, weight, relation=relation)
