"""Entities, links and spreading activation."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from hindsight_memory.core.config import GraphSettings
from hindsight_memory.core.records import CausalRelation, Entity, EntityType
from hindsight_memory.graph import activation, entity_resolution, links
from hindsight_memory.graph.entity_resolution import KnownEntity, Mention
from hindsight_memory.graph.links import causal_link
from hindsight_memory.official import graph as official_graph
from ours.common import NOW, Args, op, when
from ours.facts import entity_id, make_fact, make_link
from ours.fakes import variant

OPS: dict[str, Callable[[Args], Any]] = {}


@op(OPS, "graph.entity_resolution.resolve_mention")
def run_resolve_mention(a: Args) -> Any:
    known = [
        KnownEntity(Entity(k["name"], k["name"], EntityType.OTHER, when(k["last_seen"])), frozenset(k["companions"]))
        for k in a["known"]
    ]
    m = a["mention"]
    mention = Mention(m["name"], EntityType.OTHER, when(m["seen_at"]), frozenset(m["companions"]))
    found = variant(a, entity_resolution, official_graph).resolve_mention(mention, known)
    return {"entity": found.name if found else None}


@op(OPS, "graph.links.temporal_weight")
def run_temporal_weight(a: Args) -> Any:
    module = variant(a, links, official_graph)
    return {"weight": module.temporal_weight(timedelta(hours=a["gap_hours"]), GraphSettings())}


@op(OPS, "graph.links.semantic_links")
def run_semantic_links(a: Args) -> Any:
    said = NOW.isoformat()
    others = [make_fact({"id": k, "vector": v, "mentioned_at": said}) for k, v in a["others"].items()]
    fact = make_fact({"id": "new", "vector": a["vector"], "mentioned_at": said})
    found = variant(a, links, official_graph).semantic_links(fact, others, a["threshold"])
    return {link.target_id: link.weight for link in found}


@op(OPS, "graph.links.entity_links")
def run_entity_links(a: Args) -> Any:
    if "others" in a:
        rows = a["others"]
    else:
        rows = {f"f{i:03d}": a["same_entity"]["entities"] for i in range(a["same_entity"]["count"])}
    first = datetime(2024, 1, 1, tzinfo=UTC)
    others = [
        make_fact({"id": k, "entities": v, "mentioned_at": (first + timedelta(days=i)).isoformat()})
        for i, (k, v) in enumerate(rows.items())
    ]
    fact = make_fact({"id": "new", "entities": a["entities"], "mentioned_at": "2025-01-01T00:00:00+00:00"})
    module = variant(a, links, official_graph)
    out = module.entity_links(fact, others)
    linked = {link.target_id for link in out}
    back = [link for other in others if other.fact_id in linked for link in module.entity_links(other, [fact])]
    names = {entity_id(n): n for n in a["entities"]}
    return {"links": sorted([x.source_id, x.target_id, names[x.entity_id or ""], x.weight] for x in [*out, *back])}


@op(OPS, "graph.links.causal_link")
def run_causal_link(a: Args) -> Any:
    link = causal_link("source", "target", CausalRelation(a["relation"]))
    return {"links": [[link.source_id, link.target_id, link.relation.value if link.relation else None, link.weight]]}


@op(OPS, "graph.activation.spread_activation")
def run_spread_activation(a: Args) -> Any:
    given = [make_link(*row) for row in a["links"]]
    return dict(
        variant(a, activation, official_graph).spread_activation(
            a["entries"],
            lambda ids: [x for x in given if x.source_id in set(ids)],
            a["visit_limit"],
            GraphSettings(),
        )
    )
