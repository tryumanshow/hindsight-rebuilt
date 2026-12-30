"""Dispositions and backgrounds."""

import re
from collections.abc import Callable
from typing import Any

from hindsight_memory.cara import backgrounds
from hindsight_memory.cara.verbalization import describe_disposition
from hindsight_memory.core.errors import InvalidArgumentError
from hindsight_memory.core.profile import BankProfile, Disposition
from hindsight_memory.engine import memory as engine
from hindsight_memory.official.cara import backgrounds as official_backgrounds
from hindsight_memory.store.in_process import InProcessMemoryStore
from ours.common import BANK, Args, features, op, pick
from ours.fakes import FakeModel, make_tools, merge_script, variant

OPS: dict[str, Callable[[Args], Any]] = {}


@op(OPS, "core.profile.Disposition")
def run_disposition(a: Args) -> Any:
    try:
        made = Disposition(**a)
    except InvalidArgumentError:
        return {"accepted": False}
    return {"accepted": True, "skepticism": made.skepticism, "literalism": made.literalism, "empathy": made.empathy}


def make_profile(a: Args) -> BankProfile:
    if "disposition" not in a:
        return BankProfile(a["name"])
    return BankProfile(a["name"], Disposition(**a["disposition"]), a["background"])


@op(OPS, "engine.memory.HindsightMemory.get_profile")
def run_get_profile(a: Args) -> Any:
    with engine.HindsightMemory(InProcessMemoryStore(), FakeModel(), make_tools({})[0]) as memory:
        memory.set_profile(BANK, make_profile(a))
        found = memory.get_profile(BANK)
    traits = found.disposition
    shown = {
        "name": found.name,
        "background": found.background,
        "skepticism": traits.skepticism,
        "literalism": traits.literalism,
        "empathy": traits.empathy,
    }
    return {**shown, "bias_strength": traits.bias_strength} if a.get("show_bias") else shown


@op(OPS, "cara.verbalization.describe_disposition")
def run_describe_disposition(a: Args) -> Any:
    texts = [describe_disposition(Disposition(**t)) for t in a["dispositions"]]
    return {
        "distinct": len(set(texts)),
        "about_you": [bool(re.search(r"\byou(r)?\b", t, re.IGNORECASE)) for t in texts],
    }


@op(OPS, "cara.backgrounds.merge_background")
def run_merge_background(a: Args) -> Any:
    model = FakeModel(merge_script(a))
    result = variant(a, backgrounds, official_backgrounds).merge_background(model, a["background"], a["snippet"])
    words = features(model.prompt_text(), a.get("prompt_words", {}))
    return pick(a, {"background": result, "calls": len(model.calls), "prompt": words})
