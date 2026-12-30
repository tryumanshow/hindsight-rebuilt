"""What a memory bank holds: facts in four networks, the entities they mention and the links between them."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

import numpy as np
from numpy.typing import NDArray

from hindsight_memory.core.checks import checked, require_aware, require_unit_interval
from hindsight_memory.core.errors import InvalidArgumentError

__all__ = [
    "CausalRelation",
    "DateRange",
    "Embedding",
    "Entity",
    "EntityType",
    "Fact",
    "Link",
    "LinkKind",
    "Network",
    "RankedFact",
    "dated_text",
]

type Embedding = NDArray[np.float32]


class Network(StrEnum):
    """The four networks that partition a bank."""

    WORLD = "world"
    EXPERIENCE = "experience"
    OPINION = "opinion"
    OBSERVATION = "observation"


class EntityType(StrEnum):
    """What kind of thing an entity is."""

    PERSON = "PERSON"
    ORGANIZATION = "ORGANIZATION"
    LOCATION = "LOCATION"
    PRODUCT = "PRODUCT"
    CONCEPT = "CONCEPT"
    OTHER = "OTHER"


class LinkKind(StrEnum):
    """Why two facts are connected."""

    ENTITY = "entity"
    TEMPORAL = "temporal"
    SEMANTIC = "semantic"
    CAUSAL = "causal"


class CausalRelation(StrEnum):
    """The direction and sense of a causal link."""

    CAUSES = "causes"
    CAUSED_BY = "caused_by"
    ENABLES = "enables"
    PREVENTS = "prevents"


@checked
@dataclass(frozen=True, slots=True)
class DateRange:
    """A closed interval of time. Both ends carry a time zone and `start` is not after `end`."""

    start: datetime
    end: datetime

    def __post_init__(self) -> None:
        """Check the ends.

        Raises:
            InvalidArgumentError: An end has no time zone, or the interval runs backwards.

        """
        require_aware("start", self.start)
        require_aware("end", self.end)
        if self.start > self.end:
            raise InvalidArgumentError(f"start {self.start} is after end {self.end}")

    def overlaps(self, other: "DateRange") -> bool:
        """Tell whether the two closed intervals share a moment.

        Args:
            other: The interval to compare with.

        Returns:
            True when they share at least one moment.

        """
        return self.start <= other.end and other.start <= self.end

    def midpoint(self) -> datetime:
        """Return the moment halfway between the two ends.

        Returns:
            The middle of the interval.

        """
        return self.start + (self.end - self.start) / 2


@checked
@dataclass(frozen=True, slots=True)
class Entity:
    """A canonical entity of one bank."""

    entity_id: str
    name: str
    entity_type: EntityType
    last_seen: datetime

    def __post_init__(self) -> None:
        """Check the time, which is compared with that of every mention.

        Raises:
            InvalidArgumentError: `last_seen` has no time zone.

        """
        require_aware("last_seen", self.last_seen)


@checked
@dataclass(frozen=True, slots=True, eq=False)
class Fact:
    """One memory unit, the single thing that is stored, linked and retrieved."""

    fact_id: str
    text: str
    embedding: Embedding
    network: Network
    mentioned_at: datetime
    occurred: DateRange | None = None
    confidence: float | None = None
    context: str = ""
    access_count: int = 0
    entity_ids: tuple[str, ...] = ()
    batch_id: str = ""  # the same for the facts that were stored together

    def __post_init__(self) -> None:
        """Check what every channel relies on.

        Raises:
            InvalidArgumentError: `mentioned_at` has no time zone, `access_count` is below 0, the confidence is outside
                [0, 1] or not on an opinion, or an opinion has none.

        """
        require_aware("mentioned_at", self.mentioned_at)
        if self.access_count < 0:
            raise InvalidArgumentError(f"access_count must not be below 0, got {self.access_count}")
        if self.confidence is None:
            if self.network is Network.OPINION:
                raise InvalidArgumentError("confidence is missing: an opinion needs one")
        else:
            require_unit_interval("confidence", self.confidence)
            if self.network is not Network.OPINION:
                raise InvalidArgumentError(
                    f"confidence belongs to opinions, not to a fact of the {self.network} network"
                )

    def event_time(self) -> datetime:
        """Return when the fact happened: the middle of its occurrence, or when it was mentioned.

        Returns:
            The moment used to compare facts in time.

        """
        return self.occurred.midpoint() if self.occurred else self.mentioned_at


@checked
def dated_text(text: str, occurred: DateRange | None, mentioned_at: datetime) -> str:
    """Put a readable date behind a text before it is embedded (§4.1.2).

    Args:
        text: The text.
        occurred: When it happened, if known.
        mentioned_at: When it was said.

    Returns:
        The text to embed. The stored text stays as it was.

    """
    moment = occurred.start if occurred else mentioned_at
    return f"{text} (happened in {moment:%B %Y})"


@checked
@dataclass(frozen=True, slots=True)
class Link:
    """A directed, weighted edge of the memory graph."""

    source_id: str
    target_id: str
    kind: LinkKind
    weight: float
    entity_id: str | None = None
    relation: CausalRelation | None = None

    def __post_init__(self) -> None:
        """Check the weight.

        Raises:
            InvalidArgumentError: The weight is outside [0, 1].

        """
        require_unit_interval("weight", self.weight)


@checked
@dataclass(frozen=True, slots=True, eq=False)
class RankedFact:
    """A fact with the score that ordered it."""

    fact: Fact
    score: float
