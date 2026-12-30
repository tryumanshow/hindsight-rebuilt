"""Cases of entity resolution, links and spreading activation."""

from inputs.writer import NUMBERS, axis, both, case, near, rng

RESOLVE = "graph.entity_resolution.resolve_mention"


def known(name, last_seen="2024-06-10T00:00:00+00:00", companions=()):
    return {"name": name, "last_seen": last_seen, "companions": list(companions)}


def mention(name, seen_at="2024-06-10T00:00:00+00:00", companions=()):
    return {"name": name, "seen_at": seen_at, "companions": list(companions)}


def resolve(name, m, ks):
    case(name, RESOLVE, {"mention": m, "known": ks, "fidelity": "paper"})


SEMANTIC = "graph.links.semantic_links"
ENTITY = "graph.links.entity_links"
SPREAD = "graph.activation.spread_activation"


def spread(name, entries, links, limit=100, official=False):
    args = {"entries": entries, "links": links, "visit_limit": limit}
    if official:
        both(name, SPREAD, args, NUMBERS)
    else:
        case(name, SPREAD, {**args, "fidelity": "paper"}, NUMBERS)


def write_entity_resolution():
    """Write the cases of entity resolution (Eq. 2)."""
    resolve("resolve-same-name", mention("Alice Chen"), [known("Alice Chen"), known("Bob Park")])
    resolve("resolve-same-name-other-case", mention("ALICE chen"), [known("Alice Chen"), known("Alice")])
    resolve(
        "resolve-same-name-long-ago",
        mention("Alice Chen", "2024-06-10T00:00:00+00:00", ["Carol"]),
        [known("Alice Chen", "2020-01-01T00:00:00+00:00")],
    )
    resolve(
        "resolve-companion-and-time",
        mention("Alice", companions=["Bob Park"]),
        [known("Alice Chen", companions=["Bob Park"]), known("Dan Oh")],
    )
    resolve("resolve-time-window-edge", mention("Alice C", "2024-06-17T00:00:00+00:00"), [known("Alice Chen")])
    resolve("resolve-unrelated-is-new", mention("Zebra"), [known("Alice Chen"), known("Bob Park")])
    resolve("resolve-empty-bank", mention("Alice"), [])
    both(
        "resolve-ratio-and-distance-differ",
        RESOLVE,
        {"mention": mention("Alice Chen"), "known": [known("Alice Chen Jr")]},
    )
    both(
        "resolve-ratio-with-companion",
        RESOLVE,
        {"mention": mention("Al", companions=["Bob"]), "known": [known("Alexandria", companions=["Bob"])]},
    )
    both(
        "resolve-typo",
        RESOLVE,
        {"mention": mention("Jonathon Reyes"), "known": [known("Jonathan Reyes"), known("Dan Oh")]},
    )
    both(
        "resolve-best-of-many",
        RESOLVE,
        {
            "mention": mention("Kathryn Lee", companions=["Bob"]),
            "known": [
                known("Kathryn Leeds", "2024-01-01T00:00:00+00:00"),
                known("Katherine Lee", companions=["Bob"]),
                known("Bo"),
            ],
        },
    )
    both(
        "resolve-contained-name",
        RESOLVE,
        {
            "mention": mention("Alice Chen", companions=["Bob"]),
            "known": [known("Alice Chen Park", companions=["Bob"]), known("Bob")],
        },
    )


def write_links():
    """Write the cases of links (Eq. 3-5)."""
    for hours in [0, 6, 12, 16.8, 18, 23.9, 24, 24.1, 48, -6, *(round(rng.uniform(0.1, 23.5), 3) for _ in range(3))]:
        both(
            f"temporal-weight-{str(hours).replace('.', '_').replace('-', 'minus')}h",
            "graph.links.temporal_weight",
            {"gap_hours": hours},
            NUMBERS,
        )
    case(
        "semantic-threshold-0_7",
        SEMANTIC,
        {
            "vector": axis(0),
            "threshold": 0.7,
            "fidelity": "paper",
            "others": {"a": near(0.95, 1), "b": near(0.7001, 2), "c": near(0.6999, 3), "d": near(0.2, 4)},
        },
        NUMBERS,
    )
    case(
        "semantic-threshold-exact",
        SEMANTIC,
        {
            "vector": axis(0),
            "threshold": 0.5,
            "fidelity": "paper",
            "others": {"at": [0.5, 0.5, 0.5, 0.5], "below": near(0.49, 1)},
        },
        NUMBERS,
    )
    for n in range(3):
        both(
            f"semantic-random-{n}",
            SEMANTIC,
            {
                "vector": axis(0),
                "threshold": 0.7,
                "others": {f"o{i}": near(round(rng.uniform(0.4, 0.999), 4), 1 + i % 5) for i in range(4 + 4 * n)},
            },
            NUMBERS,
        )
    case(
        "entity-links-shared",
        ENTITY,
        {
            "entities": ["Alice", "Bob"],
            "fidelity": "paper",
            "others": {"both": ["Alice", "Bob"], "one": ["Alice"], "none": ["Carol"]},
        },
        NUMBERS,
    )
    both(
        "entity-links-60-facts",
        ENTITY,
        {"entities": ["Alice"], "same_entity": {"count": 60, "entities": ["Alice"]}},
        NUMBERS,
    )
    for relation in ("causes", "caused_by", "enables", "prevents"):
        case(f"causal-link-{relation}", "graph.links.causal_link", {"relation": relation, "strength": 1.0}, NUMBERS)
    case("causal-link-weak", "graph.links.causal_link", {"relation": "causes", "strength": 0.4}, NUMBERS)


def write_activation():
    """Write the cases of spreading activation (Eq. 12)."""
    spread(
        "spread-chain",
        {"a": 0.9},
        [["a", "b", "semantic", 0.9], ["b", "c", "semantic", 0.8], ["c", "d", "temporal", 0.7]],
    )
    spread("spread-entries-only", {"a": 0.9, "b": 0.6}, [])
    spread("spread-unlinked-stay-zero", {"a": 0.8}, [["a", "b", "semantic", 1.0], ["x", "y", "semantic", 1.0]])
    spread(
        "spread-stops-at-minimum",
        {"a": 0.5},
        [["a", "b", "temporal", 0.3], ["b", "c", "temporal", 0.8], ["a", "e", "temporal", 0.2]],
    )
    spread(
        "spread-visit-limit",
        {"a": 0.9},
        [["a", "b", "semantic", 0.9], ["a", "c", "semantic", 0.8], ["b", "d", "semantic", 0.9]],
        2,
    )
    for relation in ("causes", "caused_by", "enables", "prevents"):
        spread(f"spread-{relation}", {"a": 0.6}, [["a", "b", relation, 0.7], ["b", "c", "semantic", 0.9]])
    spread("spread-weak-and-distant", {"a": 0.9}, [["a", "b", "semantic", 0.71], ["a", "c", "temporal", 0.35]])
    spread(
        "spread-entity-multiplier",
        {"a": 0.8},
        [["a", "b", "entity", 1.0], ["b", "c", "semantic", 0.75]],
        official=True,
    )
    spread(
        "spread-two-paths",
        {"a": 0.9, "b": 0.6},
        [["a", "x", "temporal", 0.4], ["b", "x", "causes", 0.9]],
        official=True,
    )
    spread(
        "spread-longer-path-wins",
        {"a": 0.9},
        [["a", "x", "temporal", 0.35], ["a", "b", "semantic", 0.95], ["b", "x", "causes", 1.0]],
        official=True,
    )
    for n in range(3):
        names = [f"n{i}" for i in range(9)]
        tree = [
            [
                names[rng.randrange(i)],
                names[i],
                rng.choice(["semantic", "temporal", "causes", "enables"]),
                round(rng.uniform(0.3, 1), 3),
            ]
            for i in range(1, 9)
        ]
        spread(f"spread-random-tree-{n}", {"n0": round(rng.uniform(0.55, 0.95), 3)}, tree)
