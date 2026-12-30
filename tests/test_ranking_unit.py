"""Channel scores, rank fusion and the token budget."""

import math
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from hindsight_memory.core.errors import InvalidArgumentError
from hindsight_memory.core.records import DateRange, Fact, Network, RankedFact
from hindsight_memory.official import ranking as official
from hindsight_memory.ranking.channels import (
    KeywordCorpus,
    cosine_similarity,
    rank_by_period,
    rank_by_similarity,
    temporal_score,
    tokenize,
)
from hindsight_memory.ranking.fusion import fit_token_budget, fuse_rankings

NOW = datetime(2024, 5, 1, tzinfo=UTC)
DAY = timedelta(days=1)


def period(start: float, end: float) -> DateRange:
    return DateRange(NOW + start * DAY, NOW + end * DAY)


def fact(fact_id: str, vector: tuple[float, ...] = (1, 0), occurred: DateRange | None = None, text: str = "t") -> Fact:
    return Fact(fact_id, text, np.array(vector, np.float32), Network.WORLD, NOW, occurred)


def ids(ranking: list[RankedFact]) -> list[str]:
    return [ranked.fact.fact_id for ranked in ranking]


def test_cosine_ignores_length() -> None:
    left, right = np.array([3, 4], np.float32), np.array([10, 0], np.float32)
    assert cosine_similarity(left, right) == pytest.approx(0.6)
    assert cosine_similarity(left, -left) == -1.0
    assert cosine_similarity(left, np.zeros(2, np.float32)) == 0.0
    with pytest.raises(InvalidArgumentError, match="shape"):
        cosine_similarity(left, np.ones(3, np.float32))


def test_the_k_most_similar_facts_and_ties_in_order() -> None:
    facts = [fact("far", (0, 1)), fact("tie1", (1, 1)), fact("near"), fact("tie2", (2, 2))]
    query = np.array([1, 0], np.float32)
    assert ids(rank_by_similarity(query, facts, 3)) == ["near", "tie1", "tie2"]
    assert len(rank_by_similarity(query, facts, 9)) == 4
    assert rank_by_similarity(query, [], 3) == []


def test_words_are_lower_case_and_keep_repeats() -> None:
    assert tokenize("Kim's cat, CAT 42 — 서울에서!") == ["kim", "s", "cat", "cat", "42", "서울에서"]


def test_bm25_by_hand() -> None:
    corpus = KeywordCorpus.from_texts([["a", "b"], ["a", "a", "c", "d"], ["e"], []])
    assert (corpus.fact_count, corpus.mean_length) == (4, 7 / 4)
    rarity = math.log(1 + (4 - 2 + 0.5) / (2 + 0.5))
    norm = 1.2 * (0.25 + 0.75 * 4 / (7 / 4))
    assert corpus.score(["a", "a", "zzz"], ["a", "a", "c", "d"]) == pytest.approx(rarity * 2 * 2.2 / (2 + norm))
    assert corpus.score(["zzz"], ["a"]) == 0.0
    assert KeywordCorpus.from_texts([]).score(["a"], ["b"]) == 0.0


def test_score_falls_from_the_middle_to_the_edges() -> None:
    asked = period(0, 10)
    assert temporal_score(period(4, 6), asked) == 1.0
    assert temporal_score(period(0, 5), asked) == 0.5
    assert temporal_score(period(10, 10), asked) == 0.0
    assert temporal_score(period(10, 20), asked) == -1.0
    assert official.temporal_score(period(10, 20), asked) == 0.0
    assert temporal_score(period(-3, 3), period(1, 1)) == 1.0


def test_only_overlapping_occurrences_count() -> None:
    facts = [fact("none"), fact("late", occurred=period(9, 12)), fact("out", occurred=period(11, 12))]
    facts.append(fact("mid", occurred=period(5, 5)))
    assert ids(rank_by_period(facts, period(0, 10), 9)) == ["mid", "late"]
    assert ids(rank_by_period(facts, period(0, 10), 1)) == ["mid"]


def test_official_also_matches_the_mention() -> None:
    facts = [fact("none"), fact("out", occurred=period(11, 12)), fact("mid", occurred=period(5, 5))]
    assert ids(official.rank_by_period(facts, period(0, 10), 9)) == ["mid", "none", "out"]


def test_fused_score_by_hand() -> None:
    fused = fuse_rankings([["a", "b"], ["b"], [], ["c", "a"]], 60)
    assert dict(fused) == pytest.approx({"b": 1 / 62 + 1 / 61, "a": 1 / 61 + 1 / 62, "c": 1 / 61})
    assert [key for key, _ in fused] == ["a", "b", "c"]
    assert fuse_rankings([["a", "a", "b"]], 60)[1] == ("b", 1 / 62)


@given(st.lists(st.lists(st.integers(0, 9), unique=True), max_size=4))
def test_a_missing_key_gains_nothing(rankings: list[list[int]]) -> None:
    fused = dict(fuse_rankings(rankings, 60))
    assert set(fused) == {key for ranking in rankings for key in ranking}
    for key, score in fused.items():
        assert score == pytest.approx(sum(1 / (61 + ranking.index(key)) for ranking in rankings if key in ranking))


class LengthCounter:
    """Counts characters."""

    def count_tokens(self, text: str) -> int:
        return len(text)


@pytest.mark.parametrize(("budget", "kept"), [(1, []), (2, ["a"]), (6, ["a"]), (7, ["a", "b"]), (8, ["a", "b", "c"])])
def test_stops_at_the_first_fact_that_does_not_fit(budget: int, kept: list[str]) -> None:
    ranking = [RankedFact(fact(name, text="x" * size), 0.0) for name, size in (("a", 2), ("b", 5), ("c", 1))]
    assert ids(fit_token_budget(ranking, budget, LengthCounter())) == kept
