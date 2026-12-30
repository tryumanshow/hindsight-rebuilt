"""Exact scores of the semantic, keyword and temporal channels (§4.2.2, Eq. 9-14)."""

import math
import re
from collections import Counter
from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass
from typing import Self

from hindsight_memory.core.checks import checked, require_positive
from hindsight_memory.core.config import BM25_B, BM25_K1
from hindsight_memory.core.errors import InvalidArgumentError
from hindsight_memory.core.records import DateRange, Embedding, Fact, RankedFact
from hindsight_memory.core.vectors import cosine_similarities

__all__ = [
    "KeywordCorpus",
    "cosine_similarity",
    "rank_by_keywords",
    "rank_by_period",
    "rank_by_similarity",
    "rank_scored",
    "temporal_score",
    "tokenize",
]


_WORD = re.compile(r"\w+")


@checked
def cosine_similarity(left: Embedding, right: Embedding) -> float:
    """Compare two vectors by angle (Eq. 9).

    Args:
        left: One vector.
        right: The other vector.

    Returns:
        The cosine, or 0.0 when either vector is zero.

    Raises:
        InvalidArgumentError: The vectors differ in size.

    """
    if right.shape != left.shape:
        raise InvalidArgumentError(f"right must have the shape {left.shape} of left, not {right.shape}")
    return float(cosine_similarities(left, [right])[0])


@checked
def rank_by_similarity(query_embedding: Embedding, facts: Sequence[Fact], limit: int) -> list[RankedFact]:
    """Take the facts most similar to the query (Eq. 10).

    Args:
        query_embedding: The query's vector.
        facts: The facts to rank.
        limit: The most facts to return.

    Returns:
        The best facts, most similar first. Equal scores keep the order of `facts`.

    """
    similarities = cosine_similarities(query_embedding, [fact.embedding for fact in facts])
    return rank_scored(zip(facts, map(float, similarities), strict=True), limit)


@checked
def tokenize(text: str) -> list[str]:
    """Split a text into the lower-case words the keyword channel matches.

    Args:
        text: The text.

    Returns:
        The words in order, repeats included.

    """
    return _WORD.findall(text.casefold())


@checked
@dataclass(frozen=True, slots=True)
class KeywordCorpus:
    """Word statistics of one network, enough to score any fact in it with BM25 (Eq. 11)."""

    fact_count: int
    mean_length: float
    fact_frequency: dict[str, int]

    @classmethod
    def from_texts(cls, fact_words: Collection[Sequence[str]]) -> Self:
        """Count the words of a network.

        Args:
            fact_words: The words of every fact.

        Returns:
            The statistics.

        """
        frequency = Counter(word for words in fact_words for word in set(words))
        length = sum(len(words) for words in fact_words)
        return cls(len(fact_words), length / len(fact_words) if fact_words else 0.0, dict(frequency))

    def score(self, query_words: Sequence[str], fact_words: Sequence[str]) -> float:
        """Score one fact.

        Args:
            query_words: Words of the query.
            fact_words: Words of the fact.

        Returns:
            The BM25 score, 0.0 when no word matches.

        """
        counts = Counter(fact_words)
        norm = BM25_K1 * (1 - BM25_B + BM25_B * len(fact_words) / self.mean_length) if self.mean_length else BM25_K1
        total = 0.0
        for word in dict.fromkeys(query_words):
            if count := counts[word]:
                holders = self.fact_frequency.get(word, 0)
                # [std] the inverse document frequency of BM25
                rarity = math.log(1 + (self.fact_count - holders + 0.5) / (holders + 0.5))
                total += rarity * count * (BM25_K1 + 1) / (count + norm)
        return total


@checked
def rank_by_keywords(query: str, facts: Sequence[Fact], limit: int) -> list[RankedFact]:
    """Take the facts that share the most telling words with the query (Eq. 11).

    Args:
        query: The query.
        facts: Every fact of the network.
        limit: The most facts to return.

    Returns:
        The best facts, highest score first. Facts without a common word are left out.

    """
    wanted = tokenize(query)
    words = [tokenize(fact.text) for fact in facts]
    corpus = KeywordCorpus.from_texts(words)
    scores = [corpus.score(wanted, each) for each in words]
    return rank_scored(((fact, score) for fact, score in zip(facts, scores, strict=True) if score > 0), limit)


@checked
def temporal_score(fact_period: DateRange, query_period: DateRange) -> float:
    """Score how close a fact is to the middle of the period (Eq. 14).

    Args:
        fact_period: When the fact happened.
        query_period: The period the query asks about.

    Returns:
        1.0 at the middle, 0.0 at the edges, below zero outside. Always 1.0 when the period has no length.

    """
    length = query_period.end - query_period.start
    if not length:
        return 1.0
    distance = abs(fact_period.midpoint() - query_period.midpoint())
    return 1.0 - distance / (length / 2)


@checked
def rank_by_period(facts: Sequence[Fact], query_period: DateRange, limit: int) -> list[RankedFact]:
    """Take the facts whose occurrence overlaps the period (Eq. 13), closest to its middle first.

    Args:
        facts: The facts to rank.
        query_period: The period the query asks about.
        limit: The most facts to return.

    Returns:
        The overlapping facts in order of temporal score. Facts without an occurrence never match.

    """
    scored = [
        (fact, temporal_score(fact.occurred, query_period))
        for fact in facts
        if fact.occurred and fact.occurred.overlaps(query_period)
    ]
    return rank_scored(scored, limit)


@checked
def rank_scored(scored: Iterable[tuple[Fact, float]], limit: int) -> list[RankedFact]:
    """Order facts by score and keep the best.

    Args:
        scored: The facts with their scores.
        limit: The most facts to return.

    Returns:
        The best facts, highest score first. Equal scores keep their order.

    """
    require_positive("limit", limit)
    best = sorted(scored, key=lambda pair: -pair[1])[:limit]
    return [RankedFact(fact, score) for fact, score in best]
