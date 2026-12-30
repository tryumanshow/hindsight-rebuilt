"""Derives the links of a fact from the facts themselves, the same way for every store."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from hindsight_memory.core.checks import checked, require_positive
from hindsight_memory.core.config import GraphSettings
from hindsight_memory.core.records import Fact, Link
from hindsight_memory.graph.activation import link_multiplier
from hindsight_memory.graph.links import entity_links, semantic_links, temporal_links

__all__ = ["LinkRules"]


@checked
@dataclass(frozen=True, slots=True)
class LinkRules:
    """Which links exist and how much activation they carry."""

    graph: GraphSettings = field(default_factory=GraphSettings)

    def derive_links(self, source: Fact, others: Sequence[Fact]) -> list[Link]:
        """Find the entity, temporal and semantic links of a fact (Eq. 3-5).

        Args:
            source: The source of the links.
            others: The facts it may be linked to.

        Returns:
            The links.

        """
        return [
            *entity_links(source, others),
            *temporal_links(source, others, self.graph),
            *semantic_links(source, others, self.graph.semantic_threshold),
        ]

    def multiplier(self, link: Link) -> float:
        """Return how strongly a kind of link carries activation.

        Args:
            link: The link.

        Returns:
            The factor.

        """
        return link_multiplier(link)

    def strongest_links(
        self,
        source: Fact,
        others: Sequence[Fact],
        causal: Sequence[Link],
        limit: int,
        is_in_scope: Callable[[Fact], bool],
    ) -> list[Link]:
        """Link a fact to the facts that receive the most activation from it.

        Args:
            source: The source of the links.
            others: The facts it may be linked to.
            causal: The stored causal links of the source.
            limit: The most facts to link to. The more recent of two equal ones comes first.
            is_in_scope: Accepts the facts a link may lead to.

        Returns:
            Every link to those facts.

        Raises:
            InvalidArgumentError: The limit is below 1.

        """
        require_positive("limit", limit)
        targets = {other.fact_id: other for other in others if is_in_scope(other)}
        links = [link for link in (*causal, *self.derive_links(source, others)) if link.target_id in targets]
        carried: dict[str, float] = {}
        for link in links:
            strength = link.weight * self.multiplier(link)
            carried[link.target_id] = max(strength, carried.get(link.target_id, 0.0))
        ranked = sorted(carried, key=lambda i: (-carried[i], -targets[i].mentioned_at.timestamp(), i))
        kept = frozenset(ranked[:limit])
        return [link for link in links if link.target_id in kept]
