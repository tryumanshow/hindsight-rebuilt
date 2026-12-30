"""Maps mentions of a thing to its one canonical entity (§4.1.3, Eq. 2)."""

import re
from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Final

from rapidfuzz.distance import Levenshtein

from hindsight_memory.core.checks import checked, require_aware, require_unit_interval
from hindsight_memory.core.config import (
    ENTITY_MATCH_THRESHOLD,
    ENTITY_NAME_FLOOR,
    ENTITY_TIME_WINDOW_DAYS,
    ENTITY_WEIGHTS,
)
from hindsight_memory.core.records import Entity, EntityType

__all__ = ["KnownEntity", "Mention", "name_similarity", "resolve_mention", "score_match"]


_NUMBERS: Final = re.compile(r"\d+")
_WORDS: Final = re.compile(r"\w+")
_SCORE_DIGITS: Final = 9  # [std] 0.4 + 0.2 is 0.6000000000000001, which must not count as more than 0.6


@checked
@dataclass(frozen=True, slots=True)
class Mention:
    """A name as it appears in a fact, with the other names beside it."""

    name: str
    entity_type: EntityType
    seen_at: datetime
    companions: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        """Check the time, which is compared with that of the known entities.

        Raises:
            InvalidArgumentError: `seen_at` has no time zone.

        """
        require_aware("seen_at", self.seen_at)


@checked
@dataclass(frozen=True, slots=True)
class KnownEntity:
    """A canonical entity with the names it has appeared beside."""

    entity: Entity
    companions: frozenset[str] = frozenset()


@checked
def name_similarity(left: str, right: str) -> float:
    """Compare two names by normalized Levenshtein distance, ignoring case.

    Args:
        left: One name.
        right: The other name.

    Returns:
        1.0 for the same name, 0.0 for nothing in common.

    """
    return Levenshtein.normalized_similarity(left.casefold(), right.casefold())


@checked
def score_match(mention: Mention, known: KnownEntity) -> float:
    """Combine name, co-occurrence and time similarity (Eq. 2).

    Args:
        mention: The mention to place.
        known: The candidate entity.

    Returns:
        The weighted sum, from 0 to 1.

    """
    return weigh_match(name_similarity(mention.name, known.entity.name), mention, known)


@checked
def weigh_match(name_score: float, mention: Mention, known: KnownEntity) -> float:
    """Add co-occurrence and time to a name similarity.

    Args:
        name_score: How alike the names are, from 0 to 1.
        mention: The mention to place.
        known: The candidate entity.

    Returns:
        The weighted sum of the three, from 0 to 1.

    Raises:
        InvalidArgumentError: The name similarity is outside [0, 1].

    """
    require_unit_interval("name_score", name_score)
    companions = {companion.casefold() for companion in mention.companions}
    shared = companions & {companion.casefold() for companion in known.companions}
    cooccurrence = len(shared) / len(companions) if companions else 0.0
    gap = abs(mention.seen_at - known.entity.last_seen) / timedelta(days=ENTITY_TIME_WINDOW_DAYS)
    weights = ENTITY_WEIGHTS
    return weights.name * name_score + weights.cooccurrence * cooccurrence + weights.time * max(0.0, 1.0 - gap)


@checked
def resolve_mention(
    mention: Mention,
    known_entities: Collection[KnownEntity],
    threshold: float = ENTITY_MATCH_THRESHOLD,
) -> Entity | None:
    """Find the entity a mention refers to.

    Args:
        mention: The mention to place.
        known_entities: Every canonical entity of the bank.
        threshold: The score a mention needs to be an entity that is already known under another name.

    Returns:
        The best entity above the threshold, or None when the mention is a new entity. The same name, ignoring case,
        always matches. Two names never do when one fact lists them side by side, or when they are neither alike nor one
        the longer form of the other.

    Raises:
        InvalidArgumentError: The threshold is outside [0, 1].

    """
    require_unit_interval("threshold", threshold)
    name = mention.name.casefold()
    for known in known_entities:
        if known.entity.name.casefold() == name:
            return known.entity
    scored = [
        (round(score_match(mention, known), _SCORE_DIGITS), known.entity)
        for known in known_entities
        if not _is_told_apart(mention, known)
    ]
    score, entity = max(scored, key=lambda pair: pair[0], default=(0.0, None))
    return entity if score > threshold else None


def _is_told_apart(mention: Mention, known: KnownEntity) -> bool:
    """Tell whether two names are surely two things: other numbers, unlike names, or one fact listed both."""
    if _NUMBERS.findall(mention.name) != _NUMBERS.findall(known.entity.name):  # "Order 41" is not "Order 42"
        return True
    if not _is_name_alike(mention.name, known.entity.name):
        return True
    beside_mention = {companion.casefold() for companion in mention.companions}
    beside_known = {companion.casefold() for companion in known.companions}
    return known.entity.name.casefold() in beside_mention or mention.name.casefold() in beside_known


def _is_name_alike(left: str, right: str) -> bool:
    """Tell whether two names could be one: at least half the same, or all words of one are in the other."""
    if name_similarity(left, right) >= ENTITY_NAME_FLOOR:
        return True
    fewer, more = sorted((set(_WORDS.findall(name.casefold())) for name in (left, right)), key=len)
    return bool(fewer) and fewer <= more
