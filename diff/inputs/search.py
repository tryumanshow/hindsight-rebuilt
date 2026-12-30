"""Cases of the channels, time expressions, fusion and recall."""

import math

from inputs.writer import NOW, NUMBERS, TIES, axis, both, case, near, rng, stored

SIMILAR = "ranking.channels.rank_by_similarity"
KEYWORD = "store.in_process.InProcessMemoryStore.search_by_keywords"
SCORE = "ranking.channels.temporal_score"


def dates(a, b):
    return [f"2024-{a}T00:00:00+00:00", f"2024-{b}T00:00:00+00:00"]


JUNE = dates("06-01", "06-29")
PERIOD = "ranking.channels.rank_by_period"
SPANS = [
    {"id": "inside", "occurred": dates("06-10", "06-12"), "mentioned_at": "2024-07-20T00:00:00+00:00"},
    {"id": "touches-start", "occurred": dates("05-01", "06-01"), "mentioned_at": "2024-07-20T00:00:00+00:00"},
    {"id": "touches-end", "occurred": dates("06-29", "07-05"), "mentioned_at": "2024-07-20T00:00:00+00:00"},
    {"id": "covers", "occurred": dates("05-01", "07-15"), "mentioned_at": "2024-07-20T00:00:00+00:00"},
    {"id": "before", "occurred": dates("05-01", "05-30"), "mentioned_at": "2024-07-20T00:00:00+00:00"},
    {"id": "after", "occurred": dates("06-30", "07-02"), "mentioned_at": "2024-07-20T00:00:00+00:00"},
]


RANGE = "timeline.date_ranges.DateRangeParser.find_range"
DECOY = ["2001-01-01T00:00:00+00:00", "2001-01-02T00:00:00+00:00"]


def period(name, query, **more):
    case(name, RANGE, {"query": query, "now": NOW, "fidelity": "paper", **more})


FUSE = "ranking.fusion.fuse_rankings"
BUDGET = "ranking.fusion.fit_token_budget"
RECALL = "tempr.retrieval.Recaller.recall"
LIBRARY = [
    stored("best", "taga violin concert downtown", near(0.95, 1)),
    stored("second", "tagb violin repair shop", near(0.8, 2), "experience"),
    stored("third", "tagc violin strings are expensive", near(0.6, 3), "opinion"),
]


def write_channels():
    """Write the cases of channels (Eq. 9-14)."""
    case(
        "cosine-order",
        SIMILAR,
        {
            "query": axis(0),
            "limit": 10,
            "facts": {"a": near(0.4, 1), "b": near(0.95, 2), "c": near(0.6, 3), "d": axis(0)},
        },
        TIES,
    )
    for n in range(3):
        unit = []
        for _ in range(6):
            v = [abs(rng.gauss(0, 1)) + 0.4 for _ in range(6)]
            length = math.sqrt(sum(x * x for x in v))
            unit.append([x / length for x in v])
        case(
            f"cosine-random-{n}",
            SIMILAR,
            {"query": unit[0], "limit": 10, "facts": {f"f{i}": v for i, v in enumerate(unit[1:])}},
            TIES,
        )
    case(
        "semantic-top-k",
        SIMILAR,
        {"query": axis(0), "limit": 2, "facts": {"a": near(0.4, 1), "b": near(0.95, 2), "c": near(0.6, 3)}},
        TIES,
    )
    case(
        "semantic-top-k-with-weak-facts",
        SIMILAR,
        {"query": axis(0), "limit": 3, "facts": {"a": near(0.1, 1), "b": near(0.95, 2), "c": near(0.25, 3)}},
        TIES,
    )
    case(
        "keywords-only-matching",
        KEYWORD,
        {
            "query": "marathon training",
            "limit": 10,
            "facts": {"both": "marathon training plan", "one": "marathon tickets sold", "none": "soup recipe book"},
        },
    )
    case(
        "keywords-rare-word",
        KEYWORD,
        {
            "query": "garden saxophone",
            "limit": 3,
            "facts": {
                "g1": "garden garden garden walk",
                "g2": "garden party",
                "g3": "garden tools",
                "s": "saxophone lesson with a very patient neighbour",
            },
        },
    )
    case(
        "keywords-limit",
        KEYWORD,
        {"query": "piano", "limit": 1, "facts": {"p": "piano piano", "q": "piano lesson today at the old school"}},
    )
    for name, span in {
        "middle": dates("06-15", "06-15"),
        "quarter": dates("06-08", "06-08"),
        "edge": dates("06-01", "06-01"),
        "range": dates("06-10", "06-14"),
        "wider-than-query": dates("05-15", "07-10"),
    }.items():
        case(f"temporal-score-{name}", SCORE, {"fact": span, "period": JUNE, "fidelity": "paper"}, NUMBERS)
    for n in range(3):
        a, b = sorted(rng.sample(range(1, 29), 2))
        case(
            f"temporal-score-random-{n}",
            SCORE,
            {"fact": dates(f"06-{a:02d}", f"06-{b:02d}"), "period": JUNE, "fidelity": "paper"},
            NUMBERS,
        )
    case(
        "temporal-score-no-length",
        SCORE,
        {"fact": dates("06-01", "06-20"), "period": dates("06-15", "06-15"), "fidelity": "paper"},
        NUMBERS,
    )
    both("temporal-score-middle-outside", SCORE, {"fact": dates("06-20", "09-20"), "period": JUNE}, NUMBERS)
    case("period-overlap", PERIOD, {"facts": SPANS, "period": JUNE, "limit": 100, "fidelity": "paper"})
    both(
        "period-mentioned-inside",
        PERIOD,
        {
            "facts": [*SPANS[:1], {"id": "only-mentioned", "mentioned_at": "2024-06-12T00:00:00+00:00"}],
            "period": JUNE,
            "limit": 100,
        },
    )


def write_time_expressions():
    """Write the cases of time expressions."""
    for name, query in {
        "month": "What did Alice do in June 2024?",
        "yesterday": "What happened yesterday?",
        "last-week": "Who did I meet last week?",
        "none": "What is Alice's favourite colour?",
        "none-event": "Where did Alice live before the big flood?",
    }.items():
        period(f"time-detected-{name}", query, show="detected")
    for name, query in {
        "month": "What did Alice do in March 2023?",
        "yesterday": "What happened yesterday?",
        "last-week": "Who did I meet last week?",
        "last-month": "How much did I spend last month?",
        "last-year": "Where did we travel last year?",
        "last-weekend": "What did we cook last weekend?",
        "spanish": "¿Qué hice ayer?",
        "misread": "Which of my friends knows how to repair bicycles?",
    }.items():
        period(f"time-range-{name}", query)
        case(f"time-range-{name}-official", RANGE, {"query": query, "now": NOW, "fidelity": "official"})
    period("time-rules-before-model", "What happened yesterday?", fallback=DECOY)
    both(
        "time-model-fallback",
        RANGE,
        {
            "query": "What did Alice do during her first semester?",
            "now": NOW,
            "fallback": ["2023-03-01T00:00:00+00:00", "2023-05-31T00:00:00+00:00"],
        },
    )
    case("time-fallback-model", "core.config.TEMPORAL_FALLBACK_MODEL", {})
    case("reranker-model", "core.config.RERANKER_MODEL", {})


def write_fusion():
    """Write the cases of fusion and the token budget (Eq. 15, 17)."""
    case(
        "rrf-four-lists",
        FUSE,
        {"rankings": [["a", "b", "c"], ["b", "a", "d"], ["c", "b"], ["e"]]},
        TIES,
    )
    case("rrf-one-list-empty", FUSE, {"rankings": [["a", "b"], [], ["b"], []]}, TIES)
    case("rrf-other-constant", FUSE, {"rankings": [["a", "b"], ["c", "a"], ["b"], ["a"]], "rrf_k": 1}, TIES)
    for n in range(4):
        pool = [f"m{i}" for i in range(12)]
        case(
            f"rrf-random-{n}",
            FUSE,
            {"rankings": [rng.sample(pool, rng.randint(1, 10)) for _ in range(4)]},
            TIES,
        )
    for name, words, budget in [
        ("exact", [5, 5, 5], 10),
        ("one-short", [5, 5, 5], 9),
        ("no-skipping", [4, 20, 1], 10),
        ("first-too-big", [20, 1], 10),
        ("everything", [1, 2, 3], 100),
        *[(f"random-{n}", [rng.randint(1, 30) for _ in range(12)], rng.randint(20, 150)) for n in range(3)],
    ]:
        case(f"token-budget-{name}", BUDGET, {"words": words, "budget": budget})


def write_recall():
    """Write the cases of recall."""
    base = {
        "facts": LIBRARY,
        "query": "violin",
        "query_vector": axis(0),
        "rerank": [["taga", 6.0], ["tagb", 0.0], ["tagc", -6.0]],
        "token_budget": 1000,
        "asked_at": NOW,
        "networks": ["world", "experience", "opinion"],
        "show": ["ids"],
    }
    case("recall-pipeline", RECALL, base)
    case("recall-token-budget", RECALL, {**base, "token_budget": 9})
    case("recall-low-effort", RECALL, {**base, "effort": "low"})
    case(
        "recall-keyword-only-match",
        RECALL,
        {
            **base,
            "facts": [*LIBRARY, stored("word", "tagd violin", axis(4))],
            "rerank": [["taga", 6.0], ["tagb", 0.0], ["tagc", -6.0], ["tagd", -6.5]],
            "networks": ["world"],
        },
    )
    case(
        "recall-by-period",
        RECALL,
        {
            **base,
            "query": "what happened in March 2020",
            "networks": ["world"],
            "facts": [
                stored("semantic", "taga alpha", near(0.9, 1), occurred=["2019-01-01T00:00:00+00:00"] * 2),
                stored("dated", "tagb beta", near(0.25, 2), occurred=["2020-03-16T00:00:00+00:00"] * 2),
            ],
            "rerank": [["taga", -6.0], ["tagb", 6.0]],
        },
    )
    case(
        "rerank-documents",
        RECALL,
        {
            **base,
            "show": ["documents"],
            "facts": [
                stored(
                    "a",
                    "taga violin concert",
                    near(0.9, 1),
                    occurred=["2022-06-05T00:00:00+00:00"] * 2,
                    context="music chat",
                ),
                stored("b", "tagb violin shop", near(0.8, 2), occurred=None),
            ],
        },
    )
    case("rerank-order-clear", RECALL, base)
    case(
        "rerank-order-against-fusion",
        RECALL,
        {
            **base,
            "networks": ["world"],
            "facts": [
                stored("fused-first", "taga violin violin", near(0.95, 1)),
                stored("fused-last", "tagb viola", near(0.35, 2)),
                stored("other", "tagc violin", near(0.7, 3)),
            ],
            "rerank": [["taga", 1.0], ["tagb", 1.2], ["tagc", 0.9]],
        },
    )
