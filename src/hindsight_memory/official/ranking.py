"""Scores of the search channels and of the last ranking in the authors' code."""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from hindsight_memory.core.checks import checked, require_aware, require_positive
from hindsight_memory.core.errors import InvalidArgumentError
from hindsight_memory.core.records import DateRange, Embedding, Fact, RankedFact
from hindsight_memory.official.config import MIN_SIMILARITY, RECENCY_DAYS, WORD_SCORE
from hindsight_memory.ranking import channels
from hindsight_memory.ranking.channels import rank_scored, tokenize

__all__ = [
    "Candidate",
    "blend_scores",
    "is_in_period",
    "rank_by_keywords",
    "rank_by_period",
    "rank_by_similarity",
    "searched_words",
    "temporal_score",
]


@checked
@dataclass(frozen=True, slots=True)
class Candidate:
    """A fused fact on its way to the reranker. `closeness` is set when only the temporal channel found it."""

    fact: Fact
    fused_score: float
    closeness: float | None = None


@checked
def rank_by_similarity(query_embedding: Embedding, facts: Sequence[Fact], limit: int) -> list[RankedFact]:
    """Take the facts most similar to the query, but none below a floor.

    Args:
        query_embedding: The vector of the query.
        facts: The facts to rank.
        limit: The most facts to return.

    Returns:
        The best facts with their cosine similarity.

    """
    ranked = channels.rank_by_similarity(query_embedding, facts, limit)
    return [each for each in ranked if each.score >= MIN_SIMILARITY]


@checked
def searched_words(fact: Fact) -> list[str]:
    """List the words by which the keyword channel finds a fact, those of its context too.

    Args:
        fact: The fact.

    Returns:
        The words in order, repeats included.

    """
    return tokenize(f"{fact.text} {fact.context}")


@checked
def rank_by_keywords(query: str, facts: Sequence[Fact], limit: int) -> list[RankedFact]:
    """Count matching words, however common they are and however long the fact is.

    Args:
        query: The query.
        facts: The facts to rank.
        limit: The most facts to return.

    Returns:
        The best facts that share a word with the query.

    """
    require_positive("limit", limit)
    wanted = set(tokenize(query))
    scored = ((fact, WORD_SCORE * sum(word in wanted for word in searched_words(fact))) for fact in facts)
    return rank_scored(((fact, score) for fact, score in scored if score > 0), limit)


@checked
def temporal_score(fact_period: DateRange, query_period: DateRange) -> float:
    """Score how close a fact is to the middle of a period, never below zero.

    Args:
        fact_period: When the fact happened.
        query_period: The period the query asks about.

    Returns:
        From 0 to 1.

    """
    return max(0.0, channels.temporal_score(fact_period, query_period))


@checked
def is_in_period(fact: Fact, period: DateRange) -> bool:
    """Tell whether a fact happened or was mentioned in a period.

    Args:
        fact: The fact.
        period: The period.

    Returns:
        True when either is so.

    """
    has_happened = fact.occurred is not None and fact.occurred.overlaps(period)
    return has_happened or period.start <= fact.mentioned_at <= period.end


@checked
def rank_by_period(facts: Sequence[Fact], query_period: DateRange, limit: int) -> list[RankedFact]:
    """Take the facts that happened or were mentioned in a period, closest to its middle first.

    Args:
        facts: The facts to rank.
        query_period: The period.
        limit: The most facts to return.

    Returns:
        The best facts with their temporal score.

    """
    matching = [fact for fact in facts if is_in_period(fact, query_period)]
    moments = [fact.occurred or DateRange(fact.mentioned_at, fact.mentioned_at) for fact in matching]
    scores = [temporal_score(moment, query_period) for moment in moments]
    return rank_scored(zip(matching, scores, strict=True), limit)


@checked
def blend_scores(candidates: Sequence[Candidate], relevance: Sequence[float], now: datetime) -> list[float]:
    """Mix the cross-encoder's scores with those of the channels.

    Args:
        candidates: The fused facts.
        relevance: The cross-encoder's raw score of each.
        now: The moment that recency is counted from.

    Returns:
        One score per candidate: 60% relevance, 20% fusion, 10% closeness in time and 10% recency.

    Raises:
        InvalidArgumentError: There is not one relevance per candidate, or `now` has no time zone.

    """
    require_aware("now", now)
    if len(relevance) != len(candidates):
        raise InvalidArgumentError(f"relevance must have {len(candidates)} scores, one per candidate")
    lowest = min((each.fused_score for each in candidates), default=0.0)
    spread = max((each.fused_score for each in candidates), default=0.0) - lowest
    blended = []
    for each, score in zip(candidates, relevance, strict=True):
        # [official] hindsight-api/hindsight_api/engine/memory_engine.py@fcea8af
        fused = (each.fused_score - lowest) / spread if spread else 0.5  # [official] the middle
        closeness = 0.5 if each.closeness is None else each.closeness  # [official] the middle
        # [official] the weights in the same file
        blended.append(0.6 * _sigmoid(score) + 0.2 * fused + 0.1 * closeness + 0.1 * _recency(each.fact, now))
    return blended


def _sigmoid(score: float) -> float:
    """Squeeze a raw score into (0, 1)."""
    return 1.0 / (1.0 + math.exp(-score)) if score >= 0 else math.exp(score) / (1.0 + math.exp(score))


def _recency(fact: Fact, now: datetime) -> float:
    """Fall from 1.0 today to 0.1 over a year. A fact without a time is in the middle."""
    if fact.occurred is None:
        return 0.5  # [official] the same file
    # [official] the same file
    return max(0.1, 1.0 - (now - fact.occurred.start) / timedelta(days=RECENCY_DAYS))
