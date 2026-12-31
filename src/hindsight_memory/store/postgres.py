"""Keeps banks in PostgreSQL with pgvector, the store the paper names (§4.2.2)."""

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import replace
from typing import Any, Final, LiteralString

import numpy as np
import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from hindsight_memory.core.checks import checked, require_positive
from hindsight_memory.core.config import (
    BM25_B,
    BM25_K1,
    HNSW_MAX_EF_SEARCH,
    OBSERVATION_LEASE_SECONDS,
    GraphSettings,
)
from hindsight_memory.core.errors import BankNotFoundError, HindsightError, InvalidArgumentError, StoreError
from hindsight_memory.core.profile import BankProfile
from hindsight_memory.core.records import DateRange, Embedding, Entity, Fact, Link, Network, RankedFact
from hindsight_memory.graph.entity_resolution import KnownEntity
from hindsight_memory.ranking.channels import rank_by_period, tokenize
from hindsight_memory.store.contract import (
    OBSERVED_NETWORKS,
    BankCopy,
    OpinionRevision,
    ProfileRevision,
    SearchScope,
    StaleEntity,
)
from hindsight_memory.store.link_rules import LinkRules
from hindsight_memory.store.migrations import begin
from hindsight_memory.store.postgres_rows import (
    FACT_COLUMNS,
    INSERT_BANK,
    REPLACE_BANK,
    Cursor,
    apply_revisions,
    check_entities,
    has_profile,
    insert_causal_links,
    insert_facts,
    insert_transcripts,
    list_unread,
    mark_mentioned,
    merge_entities,
    profile_values,
    read_causal_links,
    read_entity,
    read_fact,
    read_facts,
    read_profile,
    read_transcripts,
    replace_opinion,
)

__all__ = ["PostgresMemoryStore"]


# The score of one matching word of a fact: BM25 (Eq. 11).
_BM25_SCORE: Final = """
    ln(1 + (size.facts - holders.facts + 0.5) / (holders.facts + 0.5))::double precision
    * hits.count * (%(k1)s::double precision + 1)
    / (hits.count + %(k1)s::double precision
       * (1 - %(b)s::double precision + %(b)s::double precision * hits.length / size.words))
"""
_IN_NETWORK: Final = "f.bank_id = %(bank_id)s AND f.network = %(network)s"


@checked
class PostgresMemoryStore:
    """A durable store that several processes can use at once."""

    def __init__(self, pool: ConnectionPool, graph: GraphSettings | None = None) -> None:
        """Use an open pool whose database is migrated.

        Args:
            pool: The connections. The caller closes it.
            graph: How temporal and semantic links are weighted.

        """
        self._pool = pool
        self._rules = self._make_rules(graph or GraphSettings())

    def save_profile(self, bank_id: str, profile: BankProfile, expected: BankProfile | None = None) -> bool:
        """Create the bank or replace its profile.

        Args:
            bank_id: The bank.
            profile: The new profile.
            expected: Replace only a profile that still equals this one.

        Returns:
            False when the stored profile is not the expected one. Nothing is written then.

        """
        with self._transaction() as cursor:
            if expected is not None and not has_profile(cursor, bank_id, expected):
                return False
            cursor.execute(REPLACE_BANK, profile_values(bank_id, profile))
        return True

    def create_bank(self, bank_id: str, copy: BankCopy) -> bool:
        """Create a bank with everything in it, in one step.

        Args:
            bank_id: The name of the new bank.
            copy: What it holds.

        Returns:
            False when there already is such a bank. Nothing is written then.

        """
        with self._transaction() as cursor:
            if not cursor.execute(INSERT_BANK, profile_values(bank_id, copy.profile)).rowcount:
                return False
            merge_entities(cursor, bank_id, copy.entities)
            check_entities(cursor, bank_id, copy.facts)
            mark_mentioned(cursor, bank_id, copy.facts)
            insert_facts(cursor, bank_id, copy.facts, self._list_words)
            insert_causal_links(cursor, bank_id, copy.causal_links)
            insert_transcripts(cursor, bank_id, copy.transcripts)
            # A stale entity may have lost its last fact but not yet its summary, so it counts at least one.
            cursor.execute(
                """
                UPDATE entities SET mentions = greatest(mentions, 1),
                    observed = CASE WHEN entity_id = ANY(%s) THEN 0 ELSE greatest(mentions, 1) END
                WHERE bank_id = %s
                """,
                (sorted(copy.stale_entity_ids), bank_id),
            )
        return True

    def get_profile(self, bank_id: str) -> BankProfile:
        """Read a profile.

        Args:
            bank_id: The bank.

        Returns:
            The profile.

        Raises:
            BankNotFoundError: There is no such bank.

        """
        with self._transaction() as cursor:
            stored = cursor.execute("SELECT * FROM banks WHERE bank_id = %s", (bank_id,)).fetchone()
        if stored is None:
            raise BankNotFoundError(f"there is no bank {bank_id!r}")
        return read_profile(stored)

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
        with self._transaction(bank_id) as cursor:
            apply_revisions(cursor, bank_id, revisions, self._list_words)
            used_ids = merge_entities(cursor, bank_id, entities)
            stored = []
            for fact in facts:
                entity_ids = tuple(dict.fromkeys(used_ids.get(entity_id, entity_id) for entity_id in fact.entity_ids))
                stored.append(replace(fact, entity_ids=entity_ids))
            check_entities(cursor, bank_id, stored)
            mark_mentioned(cursor, bank_id, stored)
            insert_facts(cursor, bank_id, stored, self._list_words)
            insert_causal_links(cursor, bank_id, links)
            if transcript:
                insert_transcripts(cursor, bank_id, {fact.batch_id: transcript for fact in facts})
        return used_ids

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

        Raises:
            InvalidArgumentError: `claimed` is below 1.

        """
        if claimed is not None:
            require_positive("claimed", claimed)
        with self._transaction(bank_id) as cursor:
            if claimed is not None:
                observed = cursor.execute(
                    "UPDATE entities SET observed = %s WHERE bank_id = %s AND entity_id = %s AND observed < %s",
                    (claimed, bank_id, entity_id, claimed),
                )
                if observed.rowcount == 0:
                    return False
            cursor.execute(
                "DELETE FROM facts WHERE bank_id = %s AND network = %s AND entity_ids @> ARRAY[%s]",
                (bank_id, Network.OBSERVATION, entity_id),
            )
            insert_facts(cursor, bank_id, observations, self._list_words)
            return True

    def revise_opinion(self, bank_id: str, before: Fact, after: Fact) -> bool:
        """Replace an opinion only if nobody changed it since it was read.

        Args:
            bank_id: The bank.
            before: The opinion as it was read.
            after: The same opinion with a new confidence, and perhaps a new text.

        Returns:
            False when the stored opinion is no longer `before`. Nothing is written then.

        """
        with self._transaction(bank_id) as cursor:
            return replace_opinion(cursor, bank_id, OpinionRevision(before, after), self._list_words)

    def count_access(self, bank_id: str, fact_ids: Sequence[str]) -> None:
        """Add one to the access count of facts that a recall returned.

        Args:
            bank_id: The bank.
            fact_ids: The facts.

        """
        with self._transaction(bank_id) as cursor:
            cursor.execute(
                """
                INSERT INTO fact_reads (bank_id, fact_id, access_count)
                SELECT bank_id, fact_id, 1 FROM facts WHERE bank_id = %(bank_id)s AND fact_id = ANY(%(fact_ids)s)
                ORDER BY fact_id FOR KEY SHARE
                ON CONFLICT (bank_id, fact_id) DO UPDATE SET access_count = fact_reads.access_count + 1
                """,
                {"bank_id": bank_id, "fact_ids": list(fact_ids)},
            )

    def delete_facts(self, bank_id: str, fact_ids: Sequence[str]) -> int:
        """Forget facts, their links, the observations made from them and the conversations they were taken from.

        Entities they mentioned become stale.

        Args:
            bank_id: The bank.
            fact_ids: The facts.

        Returns:
            How many facts existed.

        """
        with self._transaction(bank_id) as cursor:
            gone = cursor.execute(
                f"DELETE FROM facts AS f WHERE bank_id = %s AND fact_id = ANY(%s) RETURNING {FACT_COLUMNS}",
                (bank_id, list(fact_ids)),
            ).fetchall()
            forgotten = [read_fact(row) for row in gone]
            mark_mentioned(cursor, bank_id, forgotten)
            changed = {each for fact in forgotten if fact.network in OBSERVED_NETWORKS for each in fact.entity_ids}
            # Whoever is summarizing one of them now has read what is gone, so that claim must not count any more.
            cursor.execute(
                "UPDATE entities SET observed = mentions - 1 WHERE bank_id = %s AND entity_id = ANY(%s)",
                (bank_id, sorted(changed)),
            )
            cursor.execute(
                "DELETE FROM facts WHERE bank_id = %s AND network = %s AND entity_ids && %s",
                (bank_id, Network.OBSERVATION, sorted(changed)),
            )
            cursor.execute(
                "DELETE FROM transcripts WHERE bank_id = %s AND batch_id = ANY(%s)",
                (bank_id, [fact.batch_id for fact in forgotten]),
            )
        return len(gone)

    def delete_bank(self, bank_id: str) -> bool:
        """Forget a bank and everything in it.

        Args:
            bank_id: The bank.

        Returns:
            Whether it existed.

        """
        with self._transaction() as cursor:
            return cursor.execute("DELETE FROM banks WHERE bank_id = %s", (bank_id,)).rowcount == 1

    def claim_stale_entities(self, bank_id: str, limit: int) -> list[StaleEntity]:
        """Lease entities whose observations are out of date, until they are mentioned again or the lease ends.

        Args:
            bank_id: The bank.
            limit: The most entities to take.

        Returns:
            The leased entities. They stay stale until their observations are replaced, so a crash loses nothing.

        Raises:
            InvalidArgumentError: The limit is below 1.

        """
        require_positive("limit", limit)
        with self._transaction(bank_id) as cursor:
            claimed = cursor.execute(
                """
                UPDATE entities SET claimed = mentions, leased_until = now() + make_interval(secs => %(lease)s)
                WHERE bank_id = %(bank_id)s AND entity_id IN (
                    SELECT entity_id FROM entities
                    WHERE bank_id = %(bank_id)s AND mentions > observed
                        AND (mentions > claimed OR leased_until <= now())
                    ORDER BY entity_id LIMIT %(limit)s FOR UPDATE SKIP LOCKED
                )
                RETURNING entity_id, name, entity_type, last_seen, mentions, mentions - observed AS unread
                """,
                {"bank_id": bank_id, "lease": OBSERVATION_LEASE_SECONDS, "limit": limit},
            ).fetchall()
            return [
                StaleEntity(
                    read_entity(row), row["mentions"], list_unread(cursor, bank_id, row["entity_id"], row["unread"])
                )
                for row in claimed
            ]

    def release_stale_entity(self, bank_id: str, entity_id: str, claimed: int) -> None:
        """End a lease early, because the refresh failed. Without this nobody could take the entity until it ends.

        Args:
            bank_id: The bank.
            entity_id: The entity.
            claimed: The `mentions` of the claim. A newer claim keeps its lease.

        Raises:
            InvalidArgumentError: `claimed` is below 1.

        """
        require_positive("claimed", claimed)
        with self._transaction(bank_id) as cursor:
            cursor.execute(
                "UPDATE entities SET leased_until = now() WHERE bank_id = %s AND entity_id = %s AND claimed = %s",
                (bank_id, entity_id, claimed),
            )

    def search_by_similarity(self, scope: SearchScope, embedding: Embedding, limit: int) -> list[RankedFact]:
        """Find the facts most similar to a vector.

        Args:
            scope: Where to look.
            embedding: The vector.
            limit: The most facts to return.

        Returns:
            The best facts with their cosine similarity.

        """
        require_positive("limit", limit)
        values = self._scope_values(scope) | {"embedding": embedding.tolist(), "limit": limit}
        in_scope = self._similarity_filter(scope)
        with self._transaction(scope.bank_id) as cursor:
            _widen_vector_search(cursor, limit)
            rows = cursor.execute(_NEAREST.format(within=in_scope, columns=FACT_COLUMNS, exact=""), values).fetchall()
            if len(rows) < limit:
                # The vector index covers every bank and gives up after a while, so it can miss a small one.
                # The sum keeps PostgreSQL from using it: the few facts of the bank are read exactly.
                exact = _NEAREST.format(within=in_scope, columns=FACT_COLUMNS, exact="+ 0")
                rows = cursor.execute(exact, values).fetchall()
        return [RankedFact(read_fact(row), float(np.nan_to_num(row["score"]))) for row in rows]

    def search_by_keywords(self, scope: SearchScope, query: str, limit: int) -> list[RankedFact]:
        """Find the facts that share words with a query.

        Args:
            scope: Where to look.
            query: The query.
            limit: The most facts to return.

        Returns:
            The best facts with their BM25 score.

        """
        require_positive("limit", limit)
        word_score, parameters = self._word_score()
        values = self._scope_values(scope) | {"words": tokenize(query), "limit": limit} | parameters
        with self._transaction(scope.bank_id) as cursor:
            rows = cursor.execute(
                f"""
                WITH size AS (
                    SELECT count(*) AS facts, avg(cardinality(f.words))::double precision AS words
                    FROM facts f WHERE {self._scope_filter(scope)}
                ), hits AS (
                    SELECT f.fact_id, wanted.word, cardinality(f.words) AS length,
                           cardinality(array_positions(f.words, wanted.word)) AS count
                    FROM (SELECT DISTINCT unnest(%(words)s::text[]) AS word) AS wanted
                    JOIN facts f ON f.words @> ARRAY[wanted.word] AND {self._scope_filter(scope)}
                ), holders AS (
                    SELECT word, count(*) AS facts FROM hits GROUP BY word
                ), scores AS (
                    SELECT hits.fact_id, sum(
                        {word_score} ORDER BY word
                    ) AS score
                    FROM hits JOIN holders USING (word) CROSS JOIN size GROUP BY hits.fact_id
                )
                SELECT {FACT_COLUMNS}, scores.score
                FROM scores JOIN facts f ON f.bank_id = %(bank_id)s AND f.fact_id = scores.fact_id
                ORDER BY scores.score DESC, f.fact_id COLLATE "C" LIMIT %(limit)s
                """,
                values,
            ).fetchall()
        return [RankedFact(read_fact(row), row["score"]) for row in rows]

    def search_by_period(self, scope: SearchScope, period: DateRange, limit: int) -> list[RankedFact]:
        """Find the facts that happened in a period.

        Args:
            scope: Where to look.
            period: The period.
            limit: The most facts to return.

        Returns:
            The overlapping facts with their temporal score.

        """
        require_positive("limit", limit)
        within = f"{self._scope_filter(scope)} AND {self._period_filter('asked_')}"
        values = self._scope_values(scope) | {"asked_start": period.start, "asked_end": period.end}
        with self._transaction(scope.bank_id) as cursor:
            rows = cursor.execute(
                f"""
                SELECT {FACT_COLUMNS} FROM facts f WHERE {within}
                ORDER BY abs(extract(epoch FROM f.event_time - %(middle)s)), f.fact_id COLLATE "C" LIMIT %(limit)s
                """,
                values | {"middle": period.midpoint(), "limit": limit},
            ).fetchall()
        return self._rank_period([read_fact(row) for row in rows], period, limit)

    def list_links(self, scope: SearchScope, fact_ids: Sequence[str], limit: int) -> list[Link]:
        """List the links of all four kinds that leave the given facts.

        Args:
            scope: Where the other end of a link must be.
            fact_ids: The facts to start from.
            limit: The most linked facts for each given one, those that carry the most activation first.

        Returns:
            Every link to those facts.

        Raises:
            InvalidArgumentError: The limit is below 1.

        """
        require_positive("limit", limit)
        values = self._scope_values(scope) | {
            "sources": list(fact_ids),
            "window": self._rules.graph.temporal_window_hours,
            "threshold": self._rules.graph.semantic_threshold,
            **self._link_limits(limit),
        }
        with self._transaction(scope.bank_id) as cursor:
            _widen_vector_search(cursor, limit)
            pairs = cursor.execute(self._link_candidates(scope), values).fetchall()
            facts = read_facts(cursor, scope.bank_id, {*fact_ids, *(pair["target_id"] for pair in pairs)})
            causal = read_causal_links(cursor, scope.bank_id, fact_ids)
        others: dict[str, list[Fact]] = {}
        for pair in pairs:
            if pair["target_id"] in facts:  # it may have been forgotten between the two reads
                others.setdefault(pair["source_id"], []).append(facts[pair["target_id"]])
        return [
            link
            for source_id in dict.fromkeys(fact_ids)
            if source_id in others and source_id in facts
            for link in self._rules.strongest_links(
                facts[source_id],
                others[source_id],
                [link for link in causal if link.source_id == source_id],
                limit,
                lambda fact: self._is_in_scope(scope, fact),
            )
        ]

    def list_transcripts(self, bank_id: str, batch_ids: Sequence[str]) -> dict[str, str]:
        """Read the conversations that were kept with their facts.

        Args:
            bank_id: The bank.
            batch_ids: The batch ids of the facts.

        Returns:
            The conversations that were kept, by batch id.

        """
        with self._transaction(bank_id) as cursor:
            return read_transcripts(cursor, bank_id, batch_ids)

    def list_causal_links(self, bank_id: str, fact_ids: Sequence[str]) -> list[Link]:
        """Read the stored causal links that leave the given facts.

        Args:
            bank_id: The bank.
            fact_ids: The facts to start from.

        Returns:
            Every causal link of those facts.

        """
        with self._transaction(bank_id) as cursor:
            return read_causal_links(cursor, bank_id, fact_ids)

    def list_facts(self, bank_id: str, fact_ids: Sequence[str]) -> list[Fact]:
        """Read facts by id.

        Args:
            bank_id: The bank.
            fact_ids: The ids.

        Returns:
            The facts that exist, in the order of the ids.

        """
        with self._transaction(bank_id) as cursor:
            facts = read_facts(cursor, bank_id, fact_ids)
        return [facts[fact_id] for fact_id in fact_ids if fact_id in facts]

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
        if limit is not None:
            require_positive("limit", limit)
        with self._transaction(bank_id) as cursor:
            rows = cursor.execute(
                f"""
                SELECT {FACT_COLUMNS} FROM facts f
                WHERE f.bank_id = %s AND f.entity_ids && %s::text[] AND f.network = ANY(%s)
                ORDER BY f.position DESC LIMIT %s
                """,
                (bank_id, list(entity_ids), list(networks), limit),
            ).fetchall()
        return sorted(map(read_fact, rows), key=lambda fact: (fact.mentioned_at, fact.fact_id))

    def list_entities(self, bank_id: str) -> list[KnownEntity]:
        """Read the bank's entities with the names they appear beside.

        Args:
            bank_id: The bank.

        Returns:
            Every canonical entity.

        """
        with self._transaction(bank_id) as cursor:
            rows = cursor.execute(
                """
                WITH pairs AS (
                    SELECT DISTINCT one AS entity_id, other
                    FROM facts f, unnest(f.entity_ids) one, unnest(f.entity_ids) other
                    WHERE f.bank_id = %(bank_id)s AND one <> other
                ), companions AS (
                    SELECT pairs.entity_id, array_agg(e.name) AS names
                    FROM pairs JOIN entities e ON e.bank_id = %(bank_id)s AND e.entity_id = pairs.other
                    GROUP BY pairs.entity_id
                )
                SELECT e.entity_id, e.name, e.entity_type, e.last_seen, coalesce(companions.names, '{}') AS companions
                FROM entities e LEFT JOIN companions USING (entity_id)
                WHERE e.bank_id = %(bank_id)s ORDER BY e.entity_id
                """,
                {"bank_id": bank_id},
            ).fetchall()
        return [KnownEntity(read_entity(row), frozenset(row["companions"])) for row in rows]

    def list_page(self, bank_id: str, after_id: str, limit: int) -> list[Fact]:
        """Read a bank page by page.

        Args:
            bank_id: The bank.
            after_id: The last id of the page before, empty for the first page.
            limit: The size of a page.

        Returns:
            The next facts in order of id.

        Raises:
            InvalidArgumentError: The limit is below 1.

        """
        require_positive("limit", limit)
        with self._transaction(bank_id) as cursor:
            rows = cursor.execute(
                f"""
                SELECT {FACT_COLUMNS} FROM facts f WHERE f.bank_id = %s AND f.fact_id COLLATE "C" > %s
                ORDER BY f.fact_id COLLATE "C" LIMIT %s
                """,
                (bank_id, after_id, limit),
            ).fetchall()
        return [read_fact(row) for row in rows]

    def copy_bank(self, bank_id: str) -> BankCopy:
        """Read a whole bank as it is at one moment, whatever is written meanwhile.

        Args:
            bank_id: The bank.

        Returns:
            Everything in the bank, facts in the order they were stored.

        Raises:
            BankNotFoundError: There is no such bank.

        """
        with self._transaction(bank_id, is_snapshot=True) as cursor:
            profile = cursor.execute("SELECT * FROM banks WHERE bank_id = %s", (bank_id,)).fetchone()
            entities = cursor.execute(
                "SELECT * FROM entities WHERE bank_id = %s ORDER BY entity_id", (bank_id,)
            ).fetchall()
            facts = cursor.execute(
                f"SELECT {FACT_COLUMNS} FROM facts f WHERE f.bank_id = %s ORDER BY f.position", (bank_id,)
            ).fetchall()
            links = read_causal_links(cursor, bank_id, [row["fact_id"] for row in facts])
            transcripts = read_transcripts(cursor, bank_id, [row["batch_id"] for row in facts])
        if profile is None:
            raise BankNotFoundError(f"there is no bank {bank_id!r}")
        return BankCopy(
            profile=read_profile(profile),
            entities=tuple(read_entity(row) for row in entities),
            facts=tuple(read_fact(row) for row in facts),
            causal_links=tuple(links),
            stale_entity_ids=frozenset(row["entity_id"] for row in entities if row["mentions"] > row["observed"]),
            transcripts=transcripts,
        )

    @contextmanager
    def _transaction(self, bank_id: str | None = None, is_snapshot: bool = False) -> Iterator[Cursor]:
        """Run one transaction on a bank that must exist, and speak in the errors of this package.

        In a snapshot every statement sees the same moment.
        """
        try:
            with begin(self._pool) as connection, connection.cursor(row_factory=dict_row) as cursor:
                if is_snapshot:
                    cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                if bank_id is not None:
                    cursor.execute("SELECT 1 FROM banks WHERE bank_id = %s FOR KEY SHARE", (bank_id,))
                    if cursor.fetchone() is None:
                        raise BankNotFoundError(f"there is no bank {bank_id!r}")
                yield cursor
        except psycopg.Error as error:
            raise _translate_error(error) from error

    def _scope_filter(self, scope: SearchScope) -> LiteralString:
        """Write the condition that keeps a search in its scope."""
        return f"{_IN_NETWORK} AND {self._period_filter()}" if scope.period else _IN_NETWORK

    def _period_filter(self, prefix: LiteralString = "") -> LiteralString:
        """Write the condition that a fact happened in a period. The prefix names the parameters."""
        return f"f.occurred_start <= %({prefix}end)s AND f.occurred_end >= %({prefix}start)s"

    def _similarity_filter(self, scope: SearchScope) -> LiteralString:
        """Write the condition for the facts that the semantic channel may return."""
        return self._scope_filter(scope)

    def _word_score(self) -> tuple[LiteralString, dict[str, float]]:
        """Write the score of one matching word, with its parameters."""
        return _BM25_SCORE, {"k1": BM25_K1, "b": BM25_B}

    def _link_limits(self, limit: int) -> dict[str, int]:
        """Say how many candidates of each kind a fact may be linked to."""
        return {"by_entity": limit, "by_time": limit, "by_meaning": limit}

    def _link_candidates(self, scope: SearchScope) -> LiteralString:
        """Write the search for the facts that each source may be linked to."""
        within = self._scope_filter(scope)
        shared = SHARED.format(within=within, order='f.mentioned_at DESC, f.fact_id COLLATE "C"')
        similar = SIMILAR.format(within=within)
        return CANDIDATES.format(
            within=within, shared=shared, similar=similar, time="f.event_time", source_time="s.event_time"
        )

    def _make_rules(self, graph: GraphSettings) -> LinkRules:
        """Choose how links follow from facts."""
        return LinkRules(graph)

    def _list_words(self, fact: Fact) -> list[str]:
        """List the words by which the keyword channel finds a fact."""
        return tokenize(fact.text)

    def _rank_period(self, facts: Sequence[Fact], period: DateRange, limit: int) -> list[RankedFact]:
        """Rank the facts of a period (Eq. 14)."""
        return rank_by_period(facts, period, limit)

    def _is_in_scope(self, scope: SearchScope, fact: Fact) -> bool:
        """Tell whether a search may return a fact."""
        return scope.contains(fact)

    @staticmethod
    def _scope_values(scope: SearchScope) -> dict[str, Any]:
        """List the parameters of `_scope_filter`."""
        period = {"start": scope.period.start, "end": scope.period.end} if scope.period else {}
        return {"bank_id": scope.bank_id, "network": scope.network, **period}


def _translate_error(error: psycopg.Error) -> HindsightError:
    """Blame the arguments for what the database refused, and the database for the rest."""
    refused = (psycopg.IntegrityError, psycopg.DataError)
    if isinstance(error, refused):
        return InvalidArgumentError(f"facts, entities or links do not fit the bank: {error}")
    return StoreError(f"the database could not complete the operation: {error}")


# The index returns facts of the same distance in any order. All of them are read, so that the ids decide which stay.
_NEAREST: Final[LiteralString] = """
    SELECT {columns}, 1 - near.distance AS score FROM (
        SELECT f.fact_id, f.embedding <=> %(embedding)s::real[]::vector AS distance FROM facts f WHERE {within}
        ORDER BY (f.embedding <=> %(embedding)s::real[]::vector) {exact} FETCH FIRST (%(limit)s) ROWS WITH TIES
    ) AS near JOIN facts f ON f.bank_id = %(bank_id)s AND f.fact_id = near.fact_id
    ORDER BY near.distance, f.fact_id COLLATE "C" LIMIT %(limit)s
"""
# The facts each source may be linked to: the best of every kind of link, a superset of the best over all kinds.
CANDIDATES: Final[LiteralString] = """
    SELECT s.fact_id AS source_id, c.target_id FROM facts s CROSS JOIN LATERAL (
        {shared}
        UNION
        (SELECT f.fact_id FROM facts f
         WHERE {within} AND f.fact_id <> s.fact_id
            AND {time} BETWEEN {source_time} - make_interval(secs => %(window)s * 3600)
                           AND {source_time} + make_interval(secs => %(window)s * 3600)
         ORDER BY abs(extract(epoch FROM {time} - {source_time})), f.mentioned_at DESC, f.fact_id COLLATE "C"
         LIMIT %(by_time)s)
        UNION
        {similar}
        UNION
        (SELECT f.fact_id FROM causal_links l JOIN facts f ON f.bank_id = l.bank_id AND f.fact_id = l.target_id
         WHERE {within} AND l.source_id = s.fact_id)
    ) AS c
    WHERE s.bank_id = %(bank_id)s AND s.fact_id = ANY(%(sources)s)
"""
SHARED: Final[LiteralString] = """
        (SELECT shared.fact_id AS target_id FROM unnest(s.entity_ids) AS entity CROSS JOIN LATERAL (
            SELECT f.fact_id FROM facts f
            WHERE {within} AND f.entity_ids @> ARRAY[entity] AND f.fact_id <> s.fact_id
            ORDER BY {order} LIMIT %(by_entity)s
        ) AS shared)
"""
# The vector index covers every bank and can miss a small one. Then its few facts are read exactly.
SIMILAR: Final[LiteralString] = """
        (WITH indexed AS MATERIALIZED (
            SELECT f.fact_id, f.embedding <=> s.embedding AS distance FROM facts f WHERE {within}
            ORDER BY f.embedding <=> s.embedding FETCH FIRST (%(by_meaning)s + 1) ROWS WITH TIES
         ), exact AS (
            SELECT f.fact_id, f.embedding <=> s.embedding AS distance FROM facts f
            WHERE {within} AND (SELECT count(*) FROM indexed) <= %(by_meaning)s
            ORDER BY (f.embedding <=> s.embedding) + 0 FETCH FIRST (%(by_meaning)s + 1) ROWS WITH TIES
         )
         SELECT near.fact_id FROM (SELECT * FROM indexed UNION ALL SELECT * FROM exact) AS near
         WHERE near.fact_id <> s.fact_id AND near.distance <= 1 - %(threshold)s + 1e-6)
"""


def _widen_vector_search(cursor: Cursor, limit: int) -> None:
    """Let the HNSW index return `limit` facts, and go on when a filter drops some of them."""
    # [std] 40 is the default of pgvector
    ef_search = min(max(limit, 40), HNSW_MAX_EF_SEARCH)
    cursor.execute("SELECT set_config('hnsw.ef_search', %s, true)", (str(ef_search),))
    cursor.execute("SELECT set_config('hnsw.iterative_scan', 'strict_order', true)")
