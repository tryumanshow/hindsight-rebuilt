"""Spreading activation over the memory graph (§4.2.2, Eq. 12)."""

from collections.abc import Callable, Mapping, Sequence

from hindsight_memory.core.checks import checked, require_positive
from hindsight_memory.core.config import (
    CAUSE_MULTIPLIER,
    ENTITY_MULTIPLIER,
    INFLUENCE_MULTIPLIER,
    GraphSettings,
)
from hindsight_memory.core.records import CausalRelation, Link, LinkKind

__all__ = ["link_multiplier", "spread_activation"]


@checked
def link_multiplier(link: Link) -> float:
    """Return how strongly a kind of link carries activation.

    Args:
        link: The link.

    Returns:
        More than 1 for causal and entity links, at most 1 for the others.

    """
    if link.kind is LinkKind.CAUSAL:
        is_cause = link.relation in (CausalRelation.CAUSES, CausalRelation.CAUSED_BY)
        return CAUSE_MULTIPLIER if is_cause else INFLUENCE_MULTIPLIER
    if link.kind is LinkKind.ENTITY:
        return ENTITY_MULTIPLIER
    return 1.0


@checked
def spread_activation(
    entries: Mapping[str, float],
    list_links: Callable[[Sequence[str]], Sequence[Link]],
    visit_limit: int,
    settings: GraphSettings,
) -> dict[str, float]:
    """Walk the graph breadth first and carry activation along the links.

    Args:
        entries: Entry facts and their similarity to the query.
        list_links: Returns the links that leave the given facts.
        visit_limit: The most facts to visit.
        settings: The decay per step and the activation below which a path stops.

    Returns:
        The activation of every visited fact, strongest first. Of the paths that reach a fact in the same step the
        strongest wins. Later paths do not change it.

    Raises:
        InvalidArgumentError: The limit is below 1.

    """
    require_positive("visit_limit", visit_limit)
    activations: dict[str, float] = {}
    frontier = dict(entries)
    while frontier and len(activations) < visit_limit:
        room = visit_limit - len(activations)
        visited = dict(sorted(frontier.items(), key=lambda pair: -pair[1])[:room])
        activations |= visited
        frontier = {}
        if len(activations) == visit_limit:
            break
        spreading = [fact_id for fact_id, activation in visited.items() if activation > settings.min_activation]
        for link in list_links(spreading) if spreading else []:
            reached = visited[link.source_id] * link.weight * settings.decay * link_multiplier(link)
            if link.target_id not in activations and reached > settings.min_activation:
                frontier[link.target_id] = max(reached, frontier.get(link.target_id, 0.0))
    return dict(sorted(activations.items(), key=lambda pair: -pair[1]))
