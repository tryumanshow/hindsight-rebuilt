"""Dispositions and backgrounds."""

import re
import uuid

from authors.common import op
from authors.engine import World
from authors.extraction import features
from authors.fakes import FakeModel

OPS = {}


@op(OPS, "core.profile.Disposition")
async def disposition(a):
    from hindsight_api.engine.response_models import DispositionTraits
    from pydantic import ValidationError

    try:
        made = DispositionTraits(**a)
    except ValidationError:
        return {"accepted": False}
    return {"accepted": True, **{k: getattr(made, k) for k in ("skepticism", "literalism", "empathy")}}


@op(OPS, "engine.memory.HindsightMemory.get_profile")
async def get_profile(a):
    world = await World.get()
    bank = f"{a['name']}-{uuid.uuid4()}" if a.get("disposition") else a["name"]
    async with world.pool.acquire() as conn:
        await conn.execute("DELETE FROM banks WHERE bank_id = $1", bank)
    if a.get("disposition"):
        await world.engine.update_bank_disposition(bank, a["disposition"])
        async with world.pool.acquire() as conn:
            await conn.execute(
                "UPDATE banks SET name = $2, background = $3 WHERE bank_id = $1", bank, a["name"], a["background"]
            )
    found = await world.engine.get_bank_profile(bank)
    shown = {
        "name": found["name"],
        "background": found["background"],
        **{k: getattr(found["disposition"], k) for k in ("skepticism", "literalism", "empathy")},
    }
    if a.get("show_bias"):
        shown["bias_strength"] = getattr(found["disposition"], "bias_strength", None)
    return shown


@op(OPS, "cara.verbalization.describe_disposition")
async def describe_disposition(a):
    from hindsight_api.engine.response_models import DispositionTraits
    from hindsight_api.engine.search.think_utils import build_disposition_description

    texts = [build_disposition_description(DispositionTraits(**t)) for t in a["dispositions"]]
    return {
        "distinct": len(set(texts)),
        "about_you": [bool(re.search(r"\byou(r)?\b", t, re.IGNORECASE)) for t in texts],
    }


@op(OPS, "cara.backgrounds.merge_background")
async def merge_background(a):
    from hindsight_api.engine.retain.bank_utils import _llm_merge_background

    model = FakeModel({"bank_background": a["merged"]})
    result = await _llm_merge_background(model, a["background"], a["snippet"], infer_disposition=False)
    shown = {
        "background": result["background"],
        "calls": len(model.calls),
        "prompt": features(model.prompt("bank_background"), a.get("prompt_words", {})),
    }
    return {k: shown[k] for k in a["show"]}
