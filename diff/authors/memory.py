"""Retain and reflect."""

from authors.common import day, op, when
from authors.engine import World, new_bank, seed
from authors.extraction import extraction_answer, tag_of

OPS = {}


async def bank_facts(world, bank):
    async with world.pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM memory_units WHERE bank_id = $1", bank)
        names = await conn.fetch(
            """SELECT ue.unit_id, e.canonical_name FROM unit_entities ue JOIN entities e ON e.id = ue.entity_id
                                    WHERE e.bank_id = $1""",
            bank,
        )
        links = await conn.fetch(
            """SELECT l.* FROM memory_links l JOIN memory_units m ON m.id = l.from_unit_id WHERE m.bank_id = $1""", bank
        )
    return rows, names, links


def show_facts(rows, names):
    shown = []
    for r in rows:
        if r["fact_type"] == "observation":
            continue
        shown.append(
            {
                "tag": tag_of(r["text"]),
                "network": r["fact_type"],
                "occurred": [day(r["occurred_start"]), day(r["occurred_end"])],
                "mentioned_on": day(r["mentioned_at"]),
                "context": r["context"] or "",
                "access_count": r["access_count"],
                "has_embedding": r["embedding"] is not None,
                "entities": sorted(n["canonical_name"] for n in names if n["unit_id"] == r["id"]),
            }
        )
    return sorted(shown, key=lambda f: f["tag"] or "")


@op(OPS, "engine.memory.HindsightMemory.retain")
async def retain(a):
    world, bank = await World.get(), new_bank()
    await world.engine.get_bank_profile(bank)
    if a.get("facts"):
        await seed(world, bank, a["facts"])
    if a.get("profile_background"):
        async with world.pool.acquire() as conn:
            await conn.execute("UPDATE banks SET background = $2 WHERE bank_id = $1", bank, a["profile_background"])
    world.script(
        {
            "memory_extract_facts": extraction_answer(a["answer"]),
            "bank_background": a.get("merged"),
            "memory_extract_observation": {"observations": [{"observation": s} for s in a.get("statements", [])]},
            "memory_evaluate_opinion": a.get("official_answer"),
        }
    )
    world.embeddings.rules = a["embed"]
    await world.engine.retain_async(
        bank, a["transcript"], context=a.get("context", ""), event_date=when(a["mentioned_at"])
    )
    events = [{"memory_extract_facts": "extract"}.get(e, e) for e in world.embeddings.events]
    await world.tasks.run()
    rows, names, links = await bank_facts(world, bank)
    facts = [r for r in rows if tag_of(r["text"])]
    tags = {r["id"]: tag_of(r["text"]) for r in facts}
    shown = {
        "facts": lambda: show_facts(facts, names),
        "stages": lambda: events[:2],
        "links": lambda: sorted(
            {
                (tags[x["from_unit_id"]], tags[x["to_unit_id"]], x["link_type"])
                for x in links
                if x["from_unit_id"] in tags and x["to_unit_id"] in tags
            }
        ),
        "observations": lambda: sorted(r["text"] for r in rows if r["fact_type"] == "observation"),
        "opinions": lambda: {tag_of(r["text"]): r["confidence_score"] for r in rows if r["fact_type"] == "opinion"},
    }
    out = {k: shown[k]() for k in a["show"] if k != "background"}
    if "background" in a["show"]:
        out["background"] = (await world.engine.get_bank_profile(bank))["background"]
    return out


@op(OPS, "engine.memory.HindsightMemory.reflect")
async def reflect(a):
    world, bank = await World.get(), new_bank()
    profile = a["profile"]
    await world.engine.update_bank_disposition(bank, profile["disposition"])
    async with world.pool.acquire() as conn:
        await conn.execute(
            "UPDATE banks SET name = $2, background = $3 WHERE bank_id = $1",
            bank,
            profile["name"],
            profile["background"],
        )
    await seed(world, bank, a["facts"])
    # The official code sends every formed opinion through fact extraction again.
    # The model repeats the opinion as a fact.
    model = world.script(
        {
            "memory_think": a["answer"],
            "memory_extract_opinion": {"opinions": a["opinions"]},
            "memory_extract_facts": extraction_answer(
                [
                    {
                        "what": o["opinion"],
                        "when": "N/A",
                        "where": "N/A",
                        "who": "N/A",
                        "why": "N/A",
                        "fact_type": "opinion",
                        "fact_kind": "conversation",
                        "entities": [{"text": e} for e in a.get("opinion_entities", [])],
                    }
                    for o in a["opinions"]
                ]
            ),
        }
    )
    world.embeddings.rules = [[a["query"], a["query_vector"]], *a.get("embed", [])]
    world.cross_encoder.rules = a["rerank"]
    result = await world.engine.reflect_async(bank, a["query"])
    returned = [getattr(o, "opinion", o) for o in result.new_opinions]
    think = next(c for c in model.calls if c["scope"] == "memory_think")
    seeded = {tag_of(f["text"]) for f in a["facts"]}
    await world.tasks.run()
    rows, names, _ = await bank_facts(world, bank)
    stored = [r for r in rows if r["fact_type"] == "opinion" and tag_of(r["text"]) not in seeded]
    system, everything = think["messages"][0]["content"], "\n".join(m["content"] for m in think["messages"])
    kinds = {"memory_think": "answer", "memory_extract_opinion": "opinions"}
    shown = {
        "answer": result.text,
        "calls": [kinds[c["scope"]] for c in model.calls if c["scope"] in kinds],
        "returned_opinions": [tag_of(t) for t in returned],
        "in_prompt": sorted(t for t in seeded if t in everything),
        "prompt_has": {k: profile[k] in everything for k in ("name", "background")},
        "system_has": {k: profile[k] in system for k in ("name", "background")},
        "opinions": sorted(
            (
                {
                    "tag": tag_of(r["text"]),
                    "network": r["fact_type"],
                    "formed": r["mentioned_at"] is not None,
                    "entities": sorted(n["canonical_name"] for n in names if n["unit_id"] == r["id"]),
                }
                for r in stored
            ),
            key=lambda o: o["tag"],
        ),
        "confidence": {tag_of(r["text"]): r["confidence_score"] for r in stored},
    }
    if "recalled_later" in a["show"]:
        later = await world.engine.recall_async(bank, a["query"], ["opinion"], max_tokens=1000)
        shown["recalled_later"] = sorted(tag_of(r.text) for r in later.results)
    return {k: shown[k] for k in a["show"]}
