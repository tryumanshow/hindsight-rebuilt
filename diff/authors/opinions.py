"""Forming opinions and moving them."""

import re

from authors.common import op
from authors.engine import World, new_bank, seed
from authors.fakes import FakeModel

OPS = {}


@op(OPS, "cara.opinions.form_opinions")
async def form_opinions(a):
    from hindsight_api.engine.search.think_utils import extract_opinions_from_text

    model = FakeModel({"memory_extract_opinion": {"opinions": a["opinions"]}})
    found = await extract_opinions_from_text(model, text=a["answer"], query=a["query"])
    return {
        "opinions": [
            {
                "text": f.opinion,
                "first_person": bool(re.search(r"\b(I|my)\b", f.opinion)),
                "confidence": f.confidence,
            }
            for f in found
        ]
    }


async def reinforce(world, bank, a, model_answers):
    """Runs the official reinforcement with the entities as dicts, the shape its handler can read."""
    model = world.script(model_answers)
    _, back = await seed(world, bank, a["opinions"])
    fact = a["fact"]
    await world.engine._reinforce_opinions_async(
        bank, ["new"], [fact["text"]], [[{"text": e} for e in fact["entities"]]]
    )
    async with world.pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT id, text, confidence_score FROM memory_units WHERE bank_id = $1 AND fact_type = 'opinion'", bank
        )
    return model, {back[str(r["id"])]: r for r in rows}


@op(OPS, "cara.opinions.OpinionKeeper.find_candidates")
async def find_candidates(a):
    world, bank = await World.get(), new_bank()
    _, rows = await reinforce(
        world,
        bank,
        a,
        {
            "memory_evaluate_opinion": {
                "action": "update",
                "reasoning": "seen",
                "new_confidence": 0.123,
                "new_opinion_text": None,
            }
        },
    )
    return {"ids": sorted(k for k, r in rows.items() if abs(r["confidence_score"] - 0.123) < 1e-6)}


@op(OPS, "cara.opinions.OpinionKeeper.reinforce")
async def reinforce_opinion(a):
    world, bank = await World.get(), new_bank()
    _, rows = await reinforce(world, bank, a, {"memory_evaluate_opinion": a["official_answer"]})
    return {"opinions": {k: {"confidence": r["confidence_score"], "text": r["text"]} for k, r in sorted(rows.items())}}
