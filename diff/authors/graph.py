"""Entities, links and spreading activation."""

import uuid
from datetime import UTC, datetime, timedelta

from authors.common import op, pad, when
from authors.engine import World, new_bank, seed

OPS = {}


@op(OPS, "graph.entity_resolution.resolve_mention")
async def resolve_mention(a):
    world = await World.get()
    bank, ids = new_bank(), {}
    async with world.pool.acquire() as conn:

        async def add(name, seen):
            return await conn.fetchval(
                """INSERT INTO entities (bank_id, canonical_name, first_seen, last_seen, mention_count)
                   VALUES ($1, $2, $3, $3, 1) ON CONFLICT (bank_id, LOWER(canonical_name))
                   DO UPDATE SET mention_count = entities.mention_count RETURNING id""",
                bank,
                name,
                seen,
            )

        for known in a["known"]:
            ids[str(await add(known["name"], when(known["last_seen"])))] = known["name"]
        for known in a["known"]:
            me = await add(known["name"], when(known["last_seen"]))
            for name in known.get("companions", []):
                pair = sorted([me, await add(name, datetime(2000, 1, 1, tzinfo=UTC))])
                await conn.execute(
                    """INSERT INTO entity_cooccurrences (entity_id_1, entity_id_2, cooccurrence_count)
                                      VALUES ($1, $2, 1) ON CONFLICT DO NOTHING""",
                    *pair,
                )
        nearby = [{"text": n, "type": "CONCEPT"} for n in [a["mention"]["name"], *a["mention"].get("companions", [])]]
        seen = when(a["mention"]["seen_at"])
        found = await world.engine.entity_resolver.resolve_entities_batch(
            bank,
            [{"text": a["mention"]["name"], "type": "CONCEPT", "nearby_entities": nearby, "event_date": seen}],
            "",
            seen,
            conn,
        )
    return {"entity": ids.get(str(found[0]))}


@op(OPS, "graph.links.temporal_weight")
async def temporal_weight(a):
    from hindsight_api.engine.retain.link_utils import compute_temporal_links

    noon = datetime(2024, 6, 15, 12, tzinfo=UTC)
    links = compute_temporal_links({"new": noon}, [{"id": "old", "event_date": noon - timedelta(hours=a["gap_hours"])}])
    return {"weight": links[0][3] if links else 0.0}


@op(OPS, "graph.links.semantic_links")
async def semantic_links(a):
    from hindsight_api.engine.retain.link_utils import create_semantic_links_batch

    world, bank = await World.get(), new_bank()
    said = "2024-06-01T00:00:00+00:00"
    _, back = await seed(world, bank, [{"id": k, "vector": v, "mentioned_at": said} for k, v in a["others"].items()])
    new, _ = await seed(world, bank, [{"id": "new", "vector": a["vector"], "mentioned_at": said}])
    async with world.pool.acquire() as conn:
        await create_semantic_links_batch(conn, bank, [new["new"]], [pad(a["vector"])], threshold=a["threshold"])
        rows = await conn.fetch(
            "SELECT to_unit_id, weight FROM memory_links WHERE from_unit_id = $1 AND link_type = 'semantic'",
            uuid.UUID(new["new"]),
        )
    return {back[str(r["to_unit_id"])]: r["weight"] for r in rows}


@op(OPS, "graph.links.entity_links")
async def entity_links(a):
    from hindsight_api.engine.retain.link_utils import extract_entities_batch_optimized

    world, bank = await World.get(), new_bank()
    said = datetime(2024, 1, 1, tzinfo=UTC)
    others = a.get("others") or {f"f{i:03d}": a["same_entity"]["entities"] for i in range(a["same_entity"]["count"])}
    _, back = await seed(
        world,
        bank,
        [
            {"id": k, "entities": v, "mentioned_at": (said + timedelta(days=i)).isoformat()}
            for i, (k, v) in enumerate(others.items())
        ],
    )
    new, _ = await seed(world, bank, [{"id": "new", "mentioned_at": "2025-01-01T00:00:00+00:00"}])
    async with world.pool.acquire() as conn:
        links = await extract_entities_batch_optimized(
            world.engine.entity_resolver,
            conn,
            bank,
            [new["new"]],
            ["new"],
            "",
            [datetime(2025, 1, 1, tzinfo=UTC)],
            [[{"text": e, "type": "CONCEPT"} for e in a["entities"]]],
        )
        names = {
            str(r["id"]): r["canonical_name"]
            for r in await conn.fetch("SELECT id, canonical_name FROM entities WHERE bank_id = $1", bank)
        }
    back[new["new"]] = "new"
    rows = sorted(
        [back[str(x.from_unit_id)], back[str(x.to_unit_id)], names[str(x.entity_id)], x.weight] for x in links
    )
    return {"links": rows}


@op(OPS, "graph.links.causal_link")
async def causal_link(a):
    from hindsight_api.engine.retain.link_utils import create_causal_links_batch

    world, bank = await World.get(), new_bank()
    ids, back = await seed(
        world, bank, [{"id": i, "mentioned_at": "2024-06-01T00:00:00+00:00"} for i in ("source", "target")]
    )
    async with world.pool.acquire() as conn:
        relation = {"target_fact_index": 1, "relation_type": a["relation"], "strength": a["strength"]}
        await create_causal_links_batch(conn, [ids["source"], ids["target"]], [[relation], []])
        rows = await conn.fetch("SELECT * FROM memory_links WHERE from_unit_id = ANY($1::uuid[])", list(ids.values()))
    return {
        "links": [[back[str(r["from_unit_id"])], back[str(r["to_unit_id"])], r["link_type"], r["weight"]] for r in rows]
    }
