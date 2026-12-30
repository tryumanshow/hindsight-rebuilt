"""Collects the cases, and makes the facts that several groups of them use."""

import math
import random

NOW = "2024-06-19T12:00:00+00:00"


rng = random.Random(251212818)


NUMBERS = {"abs": 1e-5}
CASES = {}


def case(name, call, args, compare=None):
    body = {"case": name, "input": {"call": call, "args": args}}
    if compare:
        body["compare"] = compare
    assert name not in CASES, name
    CASES[name] = body


def both(name, call, args, compare=None):
    """The paper's behavior, which may differ as decided, and the official behavior, which may not."""
    case(name, call, {**args, "fidelity": "paper"}, compare)
    case(f"{name}-official", call, {**args, "fidelity": "official"}, compare)


def fact(tag, what=None, kind="world", **more):
    return {
        "what": what or f"{tag} happened",
        "when": "N/A",
        "where": "N/A",
        "who": "N/A",
        "why": "N/A",
        "fact_type": kind,
        "fact_kind": "conversation",
        "entities": [],
        **more,
    }


def entities(*names, kind="PERSON"):
    return [{"text": n, "entity_type": kind} for n in names]


def axis(i, size=6):
    return [1.0 if j == i else 0.0 for j in range(size)]


def near(similarity, i, size=6):
    """A unit vector with this cosine to axis 0."""
    v = [0.0] * size
    v[0], v[i] = similarity, math.sqrt(1 - similarity**2)
    return v


TIES = {"abs": 1e-5, "ties_by": "score"}
OLD = "2020-03-01T00:00:00+00:00"


def stored(id_, text, vector, network="world", **more):
    return {
        "id": id_,
        "text": text,
        "vector": vector,
        "network": network,
        "mentioned_at": OLD,
        "occurred": [OLD, OLD],
        **more,
    }


ANA = {
    "name": "Ana",
    "disposition": {"skepticism": 5, "literalism": 1, "empathy": 4},
    "background": "I am a translator.",
}
