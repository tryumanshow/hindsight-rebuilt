"""Forming opinions and moving them."""

import re
from collections.abc import Callable, Sequence
from typing import Any

from pydantic import BaseModel

from hindsight_memory.cara import opinions
from hindsight_memory.cara.opinions import OpinionKeeper
from hindsight_memory.core.config import Settings
from hindsight_memory.core.records import Fact
from hindsight_memory.official.cara import opinions as official_opinions
from hindsight_memory.prompting.schemas import AssessmentResponse, FormedOpinion, OpinionExtractionResponse
from hindsight_memory.store.in_process import InProcessMemoryStore
from ours.common import BANK, Args, op, tag_of
from ours.facts import seeded_store
from ours.fakes import FakeModel, RuleEmbedder, assessment_script, fidelity, variant

OPS: dict[str, Callable[[Args], Any]] = {}


def formed(rows: Sequence[Args]) -> OpinionExtractionResponse:
    return OpinionExtractionResponse(opinions=[FormedOpinion(**o) for o in rows])


@op(OPS, "cara.opinions.form_opinions")
def run_form_opinions(a: Args) -> Any:
    model = FakeModel(answers={OpinionExtractionResponse: formed(a["opinions"])})
    found = variant(a, opinions, official_opinions).form_opinions(model, a["query"], a["answer"])
    return {
        "opinions": [
            {"text": o.opinion, "first_person": bool(re.search(r"\b(I|my)\b", o.opinion)), "confidence": o.confidence}
            for o in found
        ]
    }


def opinion_keeper(a: Args) -> tuple[OpinionKeeper, InProcessMemoryStore, Fact]:
    store = seeded_store(a, [*a["opinions"], a["fact"]])
    answers: dict[type[BaseModel], Any] = {AssessmentResponse: assessment_script(a, tag_of(a["fact"]["text"]) or "")}
    rules = [[tag_of(o["text"]), o["vector"]] for o in a["opinions"]]
    module = variant(a, opinions, official_opinions)
    keeper: OpinionKeeper = module.OpinionKeeper(
        store, FakeModel(answers=answers), RuleEmbedder(rules), Settings(fidelity=fidelity(a))
    )
    return keeper, store, store.list_facts(BANK, [a["fact"]["id"]])[0]


@op(OPS, "cara.opinions.OpinionKeeper.find_candidates")
def run_find_candidates(a: Args) -> Any:
    keeper, _, fact = opinion_keeper(a)
    return {"ids": sorted(f.fact_id for f in keeper.find_candidates(BANK, fact))}


@op(OPS, "cara.opinions.OpinionKeeper.reinforce")
def run_reinforce(a: Args) -> Any:
    keeper, store, fact = opinion_keeper(a)
    keeper.reinforce(BANK, [fact])
    now = store.list_facts(BANK, sorted(o["id"] for o in a["opinions"]))
    return {"opinions": {f.fact_id: {"confidence": f.confidence, "text": f.text} for f in now}}
