"""What the method needs from a store. Every write is atomic and safe from several processes at once."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Final, Protocol

from hindsight_memory.core.checks import checked
from hindsight_memory.core.profile import BankProfile
from hindsight_memory.core.records import DateRange, Embedding, Entity, Fact, Link, Network, RankedFact
from hindsight_memory.graph.entity_resolution import KnownEntity

__all__ = [
    "OBSERVED_NETWORKS",
    "BankCopy",
    "BankReader",
    "BankStore",
    "FactSearch",
    "MemoryStore",
    "OpinionRevision",
    "ProfileRevision",
    "SearchScope",
    "StaleEntity",
]

OBSERVED_NETWORKS: Final = (Network.WORLD, Network.EXPERIENCE)  # [paper] §3.1 what observations summarize


@checked
@dataclass(frozen=True, slots=True)
class SearchScope:
    """Which facts a search may return: one network of one bank, perhaps only those of a period."""

    bank_id: str
    network: Network
    period: DateRange | None = None

    def contains(self, fact: Fact) -> bool:
        """Tell whether a fact of this bank is in scope.

        Args:
            fact: The fact.

        Returns:
            True when the network matches and the fact happened in the period (Eq. 13).
        """
        if fact.network is not self.network:
            return False
        return self.period is None or bool(fact.occurred and fact.occurred.overlaps(self.period))


@checked
@dataclass(frozen=True, slots=True)
class OpinionRevision:
    """An opinion as it was read, and what it becomes."""

    before: Fact
    after: Fact


@checked
@dataclass(frozen=True, slots=True)
class ProfileRevision:
    """A profile as it was read, and what it becomes."""

    before: BankProfile
    after: BankProfile


@checked
@dataclass(frozen=True, slots=True)
class BankCopy:
    """Everything in one bank at one moment."""

    profile: BankProfile
    entities: tuple[Entity, ...]
    facts: tuple[Fact, ...]
    causal_links: tuple[Link, ...]
    stale_entity_ids: frozenset[str]
    transcripts: Mapping[str, str] = field(default_factory=dict)  # by the batch id of the facts


@checked
@dataclass(frozen=True, slots=True)
class StaleEntity:
    """An entity to summarize again, as it was when it was claimed.

    `mentions` counts what happened to its facts. `unread_ids` are the facts stored since its last summary, in order.
    """

    entity: Entity
    mentions: int
    unread_ids: tuple[str, ...]


class BankStore(Protocol):
    """Writes banks and reads them back by id."""

    def save_profile(self, bank_id: str, profile: BankProfile, expected: BankProfile | None = None) -> bool:
        """Create the bank or replace its profile.

        Args:
            bank_id: The bank.
            profile: The new profile.
            expected: Replace only a profile that still equals this one.

        Returns:
            False when the stored profile is not the expected one. Nothing is written then.

        """
        ...

    def create_bank(self, bank_id: str, copy: BankCopy) -> bool:
        """Create a bank with everything in it, in one step.

        Args:
            bank_id: The name of the new bank.
            copy: What it holds.

        Returns:
            False when there already is such a bank. Nothing is written then.

        """
        ...

    def get_profile(self, bank_id: str) -> BankProfile:
        """Read a profile.

        Args:
            bank_id: The bank.

        Returns:
            The profile.

        Raises:
            BankNotFoundError: There is no such bank.

        """
        ...

    def add_facts(
        self,
        bank_id: str,
        facts: Sequence[Fact],
        entities: Sequence[Entity],
        links: Sequence[Link],
        revisions: Sequence[OpinionRevision | ProfileRevision] = (),
        transcript: str = "",
    ) -> dict[str, str]:
        """Store facts with their entities, causal links and what they change in the bank, all or nothing.

        Mentioned entities become stale.

        Args:
            bank_id: The bank.
            facts: The facts.
            entities: Entities the facts mention, new or seen again.
            links: The causal links. The other kinds follow from the facts.
            revisions: Opinions that the facts change, and perhaps the profile.
            transcript: The conversation the facts were taken from, kept under their batch id. Not kept when empty.

        Returns:
            The entity id actually used for each given one: another process may have created the name first.

        Raises:
            BankNotFoundError: There is no such bank.
            RevisionConflictError: Somebody else changed an opinion or the profile first. Nothing is written then.

        """
        ...

    def replace_observations(
        self, bank_id: str, entity_id: str, observations: Sequence[Fact], claimed: int | None = None
    ) -> bool:
        """Swap an entity's observations for new ones in one step. It stays stale if it was mentioned meanwhile.

        Args:
            bank_id: The bank.
            entity_id: The entity.
            observations: The new observations.
            claimed: The `mentions` of the claim they were made for. Without it the entity stays as stale as it was.

        Returns:
            False when somebody else has observed as much since the claim. Nothing is written then.

        """
        ...

    def revise_opinion(self, bank_id: str, before: Fact, after: Fact) -> bool:
        """Replace an opinion only if nobody changed it since it was read.

        Args:
            bank_id: The bank.
            before: The opinion as it was read.
            after: The same opinion with a new confidence, and perhaps a new text.

        Returns:
            False when the stored opinion is no longer `before`. Nothing is written then.

        """
        ...

    def count_access(self, bank_id: str, fact_ids: Sequence[str]) -> None:
        """Add one to the access count of facts that a recall returned.

        Args:
            bank_id: The bank.
            fact_ids: The facts.

        """
        ...

    def delete_facts(self, bank_id: str, fact_ids: Sequence[str]) -> int:
        """Forget facts, their links, the observations made from them and the conversations they were taken from.

        Entities they mentioned become stale.

        Args:
            bank_id: The bank.
            fact_ids: The facts.

        Returns:
            How many facts existed.

        """
        ...

    def delete_bank(self, bank_id: str) -> bool:
        """Forget a bank and everything in it.

        Args:
            bank_id: The bank.

        Returns:
            Whether it existed.

        """
        ...

    def claim_stale_entities(self, bank_id: str, limit: int) -> list[StaleEntity]:
        """Lease entities whose observations are out of date, until they are mentioned again or the lease ends.

        Args:
            bank_id: The bank.
            limit: The most entities to take.

        Returns:
            The leased entities. They stay stale until their observations are replaced, so a crash loses nothing.

        """
        ...

    def release_stale_entity(self, bank_id: str, entity_id: str, claimed: int) -> None:
        """End a lease early, because the refresh failed. Without this nobody could take the entity until it ends.

        Args:
            bank_id: The bank.
            entity_id: The entity.
            claimed: The `mentions` of the claim. A newer claim keeps its lease.

        """
        ...


class FactSearch(Protocol):
    """Finds facts and entities. Every method returns a bounded number of them."""

    def search_by_similarity(self, scope: SearchScope, embedding: Embedding, limit: int) -> list[RankedFact]:
        """Find the facts most similar to a vector.

        Args:
            scope: Where to look.
            embedding: The vector.
            limit: The most facts to return.

        Returns:
            The best facts with their cosine similarity.

        """
        ...

    def search_by_keywords(self, scope: SearchScope, query: str, limit: int) -> list[RankedFact]:
        """Find the facts that share words with a query.

        Args:
            scope: Where to look.
            query: The query.
            limit: The most facts to return.

        Returns:
            The best facts with their BM25 score.

        """
        ...

    def search_by_period(self, scope: SearchScope, period: DateRange, limit: int) -> list[RankedFact]:
        """Find the facts that happened in a period.

        Args:
            scope: Where to look.
            period: The period.
            limit: The most facts to return.

        Returns:
            The overlapping facts with their temporal score.

        """
        ...

    def list_links(self, scope: SearchScope, fact_ids: Sequence[str], limit: int) -> list[Link]:
        """List the links of all four kinds that leave the given facts.

        Args:
            scope: Where the other end of a link must be.
            fact_ids: The facts to start from.
            limit: The most linked facts for each given one, those that carry the most activation first.

        Returns:
            Every link to those facts.

        """
        ...

    def list_causal_links(self, bank_id: str, fact_ids: Sequence[str]) -> list[Link]:
        """Read the stored causal links that leave the given facts.

        Args:
            bank_id: The bank.
            fact_ids: The facts to start from.

        Returns:
            Every causal link of those facts, in the order of the ids.

        """
        ...

    def list_facts(self, bank_id: str, fact_ids: Sequence[str]) -> list[Fact]:
        """Read facts by id.

        Args:
            bank_id: The bank.
            fact_ids: The ids.

        Returns:
            The facts that exist, in the order of the ids.

        """
        ...

    def list_facts_about(
        self, bank_id: str, entity_ids: Sequence[str], networks: Sequence[Network], limit: int | None = None
    ) -> list[Fact]:
        """Read the facts that mention one of the entities.

        Args:
            bank_id: The bank.
            entity_ids: The entities.
            networks: The networks to read from.
            limit: Read only this many, those stored last. All of them when left out.

        Returns:
            The facts, oldest first.

        """
        ...

    def list_entities(self, bank_id: str) -> list[KnownEntity]:
        """Read the bank's entities with the names they appear beside.

        Args:
            bank_id: The bank.

        Returns:
            Every canonical entity.

        """
        ...


class BankReader(Protocol):
    """Reads what a bank holds as it was stored, without a search."""

    def list_page(self, bank_id: str, after_id: str, limit: int) -> list[Fact]:
        """Read a bank page by page.

        Args:
            bank_id: The bank.
            after_id: The last id of the page before, empty for the first page.
            limit: The size of a page.

        Returns:
            The next facts in order of id.

        """
        ...

    def copy_bank(self, bank_id: str) -> BankCopy:
        """Read a whole bank as it is at one moment, whatever is written meanwhile.

        Args:
            bank_id: The bank.

        Returns:
            Everything in the bank, facts in the order they were stored.

        Raises:
            BankNotFoundError: There is no such bank.

        """
        ...

    def list_transcripts(self, bank_id: str, batch_ids: Sequence[str]) -> dict[str, str]:
        """Read the conversations that were kept with their facts.

        Args:
            bank_id: The bank.
            batch_ids: The batch ids of the facts.

        Returns:
            The conversations that were kept, by batch id.

        """
        ...


class MemoryStore(BankStore, FactSearch, BankReader, Protocol):
    """Everything the method needs from one store."""
