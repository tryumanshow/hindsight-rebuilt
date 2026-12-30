"""Similarity, keywords, periods and entity matching, from the equations of section 4."""

import inspect
from datetime import timedelta

import numpy as np
import pytest
from helpers_memory import JUNE_8, NOW, make_fact, period, store_with, world_scope
from hypothesis import assume, given, settings
from hypothesis import strategies as st

VECTORS = st.lists(st.integers(-5, 5), min_size=3, max_size=3).filter(any)
HOURS = st.integers(-500, 500)
SPANS = st.tuples(HOURS, st.integers(0, 300)).map(lambda span: (span[0], span[0] + span[1]))
WORDS = st.sampled_from(["zebra", "apple", "lemon", "stone"])


def known_entity(name, companions=(), days_ago=0.0):
    from hindsight_memory.core.records import Entity, EntityType
    from hindsight_memory.graph.entity_resolution import KnownEntity

    entity = Entity(
        entity_id=f"id-{name}", name=name, entity_type=EntityType.PERSON, last_seen=NOW - timedelta(days=days_ago)
    )
    return KnownEntity(entity=entity, companions=frozenset(companions))


def mention_of(name, companions=()):
    from hindsight_memory.core.records import EntityType
    from hindsight_memory.graph.entity_resolution import Mention

    return Mention(name=name, entity_type=EntityType.PERSON, seen_at=NOW, companions=frozenset(companions))


@given(left=VECTORS, right=VECTORS, scale=st.integers(1, 9))
def test_cosine_matches_the_formula(left, right, scale):
    """Eq. 9 "The semantic score for each memory"."""
    from hindsight_memory.ranking.channels import cosine_similarity

    a, b = np.asarray(left, dtype=np.float32), np.asarray(right, dtype=np.float32)
    dot = sum(x * y for x, y in zip(left, right, strict=True))
    expected = dot / (sum(x * x for x in left) * sum(y * y for y in right)) ** 0.5
    assert cosine_similarity(a, b) == pytest.approx(expected, abs=1e-5)
    assert cosine_similarity(b, a * scale) == pytest.approx(expected, abs=1e-5)


@pytest.mark.parametrize(
    ("left", "right", "expected"),
    [((3, 4), (3, 4), 1.0), ((1, 0), (0, 2), 0.0), ((1, 0), (-2, 0), -1.0), ((3, 4), (1, 0), 0.6)],
)
def test_cosine_by_hand(left, right, expected):
    """Eq. 9 "The semantic score for each memory"."""
    from hindsight_memory.ranking.channels import cosine_similarity

    score = cosine_similarity(np.asarray(left, dtype=np.float32), np.asarray(right, dtype=np.float32))
    assert score == pytest.approx(expected, abs=1e-6)


@settings(deadline=None, max_examples=40)
@given(vectors=st.lists(VECTORS, max_size=7), limit=st.integers(1, 9))
def test_the_top_k_by_cosine(vectors, limit):
    """Decided: k facts by similarity, with no floor.

    §4.2.2 "vector similarity search using cosine".
    """
    from hindsight_memory.ranking.channels import cosine_similarity, rank_by_similarity

    query = np.asarray([1.0, 2.0, 0.0], dtype=np.float32)
    facts = [make_fact(f"f{i}", f"memory {i}", vector) for i, vector in enumerate(vectors)]
    best = sorted((cosine_similarity(query, fact.embedding) for fact in facts), reverse=True)[:limit]
    store = store_with(facts)
    for ranking in (
        rank_by_similarity(query, facts, limit),
        store.search_by_similarity(world_scope(), query, limit),
    ):
        assert [hit.score for hit in ranking] == pytest.approx(best, abs=1e-5)
        assert len({hit.fact.fact_id for hit in ranking}) == min(limit, len(facts))
        for hit in ranking:
            assert hit.score == pytest.approx(cosine_similarity(query, hit.fact.embedding), abs=1e-5)


def test_similarity_search_stays_in_the_bank():
    """§4.2.2 "between the query embedding" and the memories of the target network only."""
    from hindsight_memory.core.records import Network

    facts = [make_fact("w", "world"), make_fact("e", "experience", network=Network.EXPERIENCE)]
    store = store_with(facts)
    hits = store.search_by_similarity(world_scope(), np.asarray([1.0, 0.0], dtype=np.float32), 10)
    assert [hit.fact.fact_id for hit in hits] == ["w"]


@settings(deadline=None, max_examples=40)
@given(
    texts=st.lists(st.lists(WORDS, min_size=1, max_size=6), max_size=6),
    query=st.lists(WORDS, min_size=1, max_size=3, unique=True),
    limit=st.integers(1, 8),
)
def test_the_top_k_by_bm25(texts, query, limit):
    """Decided: the keyword score is BM25."""
    from hindsight_memory.ranking.channels import KeywordCorpus, tokenize

    facts = [make_fact(f"f{i}", " ".join(words)) for i, words in enumerate(texts)]
    store = store_with(facts)
    asked = " ".join(query)
    ranking = store.search_by_keywords(world_scope(), asked, 100)
    scores = [hit.score for hit in ranking]
    assert scores == sorted(scores, reverse=True)
    sharing = {fact.fact_id for fact, words in zip(facts, texts, strict=True) if set(words) & set(query)}
    assert sharing <= {hit.fact.fact_id for hit in ranking}
    corpus = KeywordCorpus.from_texts([tokenize(fact.text) for fact in facts])
    for hit in ranking:
        assert hit.score == pytest.approx(corpus.score(tokenize(asked), tokenize(hit.fact.text)), abs=1e-6)
    top = store.search_by_keywords(world_scope(), asked, limit)
    assert [hit.score for hit in top] == pytest.approx(scores[:limit], abs=1e-6)


def test_term_frequency_and_length_follow_bm25():
    """Eq. 11 "The top-k keyword matches":

    with one query word the idf cancels, tf and length remain.
    """
    from hindsight_memory.core.config import BM25_B, BM25_K1
    from hindsight_memory.ranking.channels import KeywordCorpus

    short, long = ["zebra", "zebra", "apple"], ["zebra", "lemon", "stone", "river", "cloud"]
    corpus = KeywordCorpus.from_texts([short, long, ["apple", "lemon", "stone", "river"]])
    assert (corpus.fact_count, corpus.mean_length, corpus.fact_frequency["zebra"]) == (3, 4.0, 2)

    def saturation(count, length):
        return count / (count + BM25_K1 * (1 - BM25_B + BM25_B * length / 4))

    ratio = corpus.score(["zebra"], short) / corpus.score(["zebra"], long)
    assert ratio == pytest.approx(saturation(2, 3) / saturation(1, 5))
    assert corpus.score(["tiger"], short) == 0


@given(fact_span=SPANS, query_span=SPANS)
def test_temporal_score(fact_span, query_span):
    """Decided: the equation as written, below zero too. Decided: length zero scores 1.

    Eq. 14 "occurrence interval and the query range"
    """
    from hindsight_memory.ranking.channels import temporal_score

    length = query_span[1] - query_span[0]
    gap = abs(sum(fact_span) / 2 - sum(query_span) / 2)
    expected = 1 - gap / (length / 2) if length else 1.0
    assert temporal_score(period(*fact_span), period(*query_span)) == pytest.approx(expected, abs=1e-6)


@pytest.mark.parametrize(
    ("fact_span", "expected"), [((48, 52), 1.0), ((20, 30), 0.5), ((70, 80), 0.5), ((0, 0), 0.0), ((-60, 10), -0.5)]
)
def test_temporal_score_by_hand(fact_span, expected):
    """Eq. 14 "scored by temporal proximity". Eq. 14 "the query range duration"."""
    from hindsight_memory.ranking.channels import temporal_score

    assert temporal_score(period(*fact_span), period(0, 100)) == pytest.approx(expected)


@given(span=SPANS)
def test_midpoint_is_halfway(span):
    """Eq. 14 "occurrence interval and the query range"."""
    whole = period(*span)
    assert whole.midpoint() - whole.start == whole.end - whole.midpoint()
    assert whole.midpoint() == JUNE_8 + timedelta(hours=sum(span) / 2)


@settings(deadline=None, max_examples=60)
@given(spans=st.lists(SPANS, max_size=6), query_span=SPANS, limit=st.integers(1, 8))
def test_only_overlapping_facts(spans, query_span, limit):
    """Decided: every memory whose occurrence overlaps the range, and no other."""
    from hindsight_memory.ranking.channels import rank_by_period, temporal_score

    asked = period(*query_span)
    facts = [make_fact(f"f{i}", occurred=period(*span)) for i, span in enumerate(spans)]
    inside = {f"f{i}" for i, (start, end) in enumerate(spans) if start <= query_span[1] and query_span[0] <= end}
    ranking = rank_by_period(facts, asked, 100)
    assert {hit.fact.fact_id for hit in ranking} == inside
    scores = [hit.score for hit in ranking]
    assert scores == pytest.approx(sorted((temporal_score(h.fact.occurred, asked) for h in ranking), reverse=True))
    assert [hit.score for hit in rank_by_period(facts, asked, limit)] == pytest.approx(scores[:limit])


@pytest.mark.parametrize(
    ("span", "is_found"),
    [
        ((-10, -1), False),
        ((-10, 0), True),
        ((3, 4), True),
        ((-10, 90), True),
        ((48, 60), True),
        ((49, 60), False),
        (None, False),
    ],
)
def test_the_edges_of_a_time_constraint(span, is_found):
    """3.4 Design Principles "occurrence interval overlaps".

    Decided: a mention inside the range is not enough.
    """
    asked = period(0, 48)
    fact = make_fact("f", occurred=period(*span) if span else None, mentioned_at=JUNE_8 + timedelta(hours=1))
    if span:
        assert period(*span).overlaps(asked) is is_found
        assert asked.overlaps(period(*span)) is is_found
    found = store_with([fact]).search_by_period(world_scope(), asked, 10)
    assert [hit.fact.fact_id for hit in found] == ["f"] * is_found


def test_the_fallback_model_gives_the_range():
    """Temporal Graph Retrieval "into a concrete date range": only for what the rules cannot resolve."""
    from hindsight_memory.timeline.date_ranges import DateRangeParser

    class Fallback:
        def __init__(self):
            self.asked = []

        def predict_range(self, query, now):
            self.asked.append((query, now))
            return period(0, 24)

    fallback = Fallback()
    parser = DateRangeParser(fallback=fallback)
    june = parser.find_range("What did Alice do in June 2024?", NOW)
    assert june is not None
    assert june.start.isoformat()[:16] == "2024-06-01T00:00"
    assert "2024-06-30" <= june.end.isoformat() <= "2024-07-01T00:00:00+00:00"
    assert fallback.asked == []
    query = "What happened during the solar eclipse?"
    assert parser.find_range(query, NOW) == period(0, 24)
    assert fallback.asked == [(query, NOW)]


def test_the_fallback_model_is_flan_t5_small():
    """Temporal Graph Retrieval "(here, we use google/flan-t5-small)"."""
    from hindsight_memory.adapters.local_models import TranslatingDateRangeModel
    from hindsight_memory.core.config import TEMPORAL_FALLBACK_MODEL

    assert TEMPORAL_FALLBACK_MODEL == "google/flan-t5-small"
    default = inspect.signature(TranslatingDateRangeModel).parameters["model_name"].default
    assert default == "google/flan-t5-small"


def test_the_reranker_is_the_minilm_cross_encoder():
    """§4.2.4 "We use cross-encoder/ms-marco-MiniLM-L-6-v2, which jointly encodes"."""
    from hindsight_memory.adapters.local_models import CrossEncoderReranker
    from hindsight_memory.core.config import RERANKER_MODEL

    assert RERANKER_MODEL == "cross-encoder/ms-marco-MiniLM-L-6-v2"
    default = inspect.signature(CrossEncoderReranker).parameters["model_name"].default
    assert default == "cross-encoder/ms-marco-MiniLM-L-6-v2"


def test_matching_constants():
    """Decided: 0.5 name, 0.3 co-occurrence, 0.2 time, 0.6 to match, seven days."""
    from hindsight_memory.core import config

    weights = config.ENTITY_WEIGHTS
    assert (weights.name, weights.cooccurrence, weights.time) == (0.5, 0.3, 0.2)
    assert (config.ENTITY_MATCH_THRESHOLD, config.ENTITY_TIME_WINDOW_DAYS) == (0.6, 7)


@given(
    name=st.sampled_from(["Alice Johnson", "Alicia Jonson", "Bob Stone"]),
    days_ago=st.integers(-20, 20),
    is_together=st.booleans(),
)
def test_score_is_the_weighted_sum(name, days_ago, is_together):
    """Decided: the weights, and a time score that falls in a line over seven days."""
    from hindsight_memory.graph.entity_resolution import name_similarity, score_match

    similarity = name_similarity("Alice Johnson", name)
    assert 0 <= similarity <= 1
    expected = 0.5 * similarity + 0.3 * is_together + 0.2 * max(0.0, 1 - abs(days_ago) / 7)
    known = known_entity(name, ["Bob"] if is_together else ["Carol"], days_ago)
    assert score_match(mention_of("Alice Johnson", ["Bob"]), known) == pytest.approx(expected)


@given(
    entries=st.lists(
        st.tuples(
            st.sampled_from(["Alice Jonson", "Alicia Johnston", "Bob Stone", "ALICE JOHNSON", "Al Johnson"]),
            st.booleans(),
            st.floats(0, 14),
        ),
        max_size=5,
        unique_by=lambda entry: entry[0],
    )
)
def test_the_best_entity_wins(entries):
    """Decided: all entities compete.

    Decided: above 0.6, or the same name in any case.
    """
    from hindsight_memory.graph.entity_resolution import resolve_mention, score_match

    mention = mention_of("Alice Johnson", ["Bob"])
    known = [known_entity(name, ["Bob"] if together else ["Carol"], days) for name, together, days in entries]
    found = resolve_mention(mention, known)
    same_name = [each.entity for each in known if each.entity.name == "ALICE JOHNSON"]
    if same_name:
        assert found == same_name[0]
        return
    best = max((score_match(mention, each) for each in known), default=0.0)
    assume(abs(best - 0.6) > 1e-9)
    if best < 0.6:
        assert found is None
    else:
        assert best == pytest.approx(next(score_match(mention, each) for each in known if each.entity == found))


@pytest.mark.parametrize(
    ("name", "companions", "days_ago", "is_match"),
    [
        ("Jon Smith", ["Bob"], 0, True),
        ("Jon Smith", ["Carol"], 30, False),
        ("JOHN SMYTH", ["Carol"], 900, True),
        ("Zebra", ["Bob"], 0, False),
    ],
)
def test_name_company_and_time_decide_together(name, companions, days_ago, is_match):
    """Recognition and Disambiguation "string and name similarity", "co-occurrence patterns with other entities"."""
    from hindsight_memory.graph.entity_resolution import resolve_mention

    known = known_entity("John Smyth", companions, days_ago)
    found = resolve_mention(mention_of(name, ["Bob"]), [known])
    assert found == (known.entity if is_match else None)


def test_similar_names_score_higher():
    """Recognition and Disambiguation "combination of string and name similarity"."""
    from hindsight_memory.graph.entity_resolution import name_similarity

    assert name_similarity("Alice", "alice") == 1
    assert name_similarity("Alice", "Alicia") > name_similarity("Alice", "Robert")
