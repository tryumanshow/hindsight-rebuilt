"""Retain and reflect."""

from collections.abc import Callable, Sequence
from typing import Any

from pydantic import BaseModel

from hindsight_memory.core.config import Settings
from hindsight_memory.core.profile import BankProfile
from hindsight_memory.core.records import Fact, Network
from hindsight_memory.engine import memory as engine
from hindsight_memory.official import memory as official_memory
from hindsight_memory.prompting.schemas import (
    AssessmentResponse,
    FactExtractionResponse,
    ObservationExtractionResponse,
    OpinionExtractionResponse,
)
from hindsight_memory.store.contract import SearchScope
from hindsight_memory.tempr.extraction import Conversation
from hindsight_memory.tempr.retrieval import RecallOptions
from ours.common import BANK, DIM, MANY, Args, days, op, pick, tag_of, when
from ours.facts import entity_names, seeded_store
from ours.fakes import FakeModel, assessment_script, fidelity, make_tools, merge_script, variant
from ours.observations import observed
from ours.opinions import formed
from ours.profiles import make_profile

OPS: dict[str, Callable[[Args], Any]] = {}


def show_fact(fact: Fact, names: dict[str, str]) -> dict[str, Any]:
    return {
        "tag": tag_of(fact.text),
        "network": fact.network.value,
        "occurred": days(fact.occurred),
        "mentioned_on": fact.mentioned_at.date().isoformat(),
        "context": fact.context,
        "access_count": fact.access_count,
        "has_embedding": len(fact.embedding) == DIM,
        "entities": sorted(names[e] for e in fact.entity_ids),
    }


def show_links(store: Any, facts: Sequence[Fact]) -> list[tuple[str | None, str | None, str]]:
    tags = {f.fact_id: tag_of(f.text) for f in facts}
    links = [link for n in Network for link in store.list_links(SearchScope(BANK, n), list(tags), MANY)]
    return sorted(
        {
            (tags[x.source_id], tags[x.target_id], x.relation.value if x.relation else x.kind.value)
            for x in links
            if x.source_id in tags and x.target_id in tags
        }
    )


@op(OPS, "engine.memory.HindsightMemory.retain")
def run_retain(a: Args) -> Any:
    store = seeded_store(a, a.get("facts", []), BankProfile("agent", background=a.get("profile_background", "")))
    events: list[str] = []
    answers: dict[type[BaseModel], Any] = {
        FactExtractionResponse: FactExtractionResponse.model_validate({"facts": a["answer"]}),
        ObservationExtractionResponse: observed(a.get("statements", [])),
    }
    if "assessment" in a:
        answers[AssessmentResponse] = assessment_script(a, a["answer"][0]["what"].split()[0])
    model = FakeModel(merge_script(a) if "merged" in a else "", answers, events)
    talk = Conversation(a["transcript"], when(a["mentioned_at"]), a.get("context", ""))
    kind = variant(a, engine.HindsightMemory, official_memory.OfficialHindsightMemory)
    with kind(store, model, make_tools(a, events)[0], Settings(fidelity=fidelity(a))) as memory:
        memory.retain(BANK, talk, a.get("background"))
        stages = events[:2]
        memory.wait_for_observations(30)
        background = memory.get_profile(BANK).background
    everything = store.list_page(BANK, "", MANY)
    facts = [f for f in everything if tag_of(f.text) and f.network is not Network.OBSERVATION]
    names = entity_names(store)
    return pick(
        a,
        {
            "facts": sorted((show_fact(f, names) for f in facts), key=lambda f: f["tag"]),
            "stages": stages,
            "links": show_links(store, facts),
            "observations": sorted(f.text for f in everything if f.network is Network.OBSERVATION),
            "opinions": {tag_of(f.text): f.confidence for f in everything if f.network is Network.OPINION},
            "background": background,
        },
    )


@op(OPS, "engine.memory.HindsightMemory.reflect")
def run_reflect(a: Args) -> Any:
    store = seeded_store(a, a["facts"], make_profile(a["profile"]))
    model = FakeModel(a["answer"], {OpinionExtractionResponse: formed(a["opinions"])})
    seeded = {tag_of(f["text"]) or "" for f in a["facts"]}
    kind = variant(a, engine.HindsightMemory, official_memory.OfficialHindsightMemory)
    with kind(store, model, make_tools(a)[0], Settings(fidelity=fidelity(a))) as memory:
        result = memory.reflect(BANK, a["query"])
        calls = list(model.calls)
        stored = [f for f in memory.list_opinions(BANK) if tag_of(f.text) not in seeded]
        later = memory.recall(BANK, a["query"], 1000, RecallOptions(networks=(Network.OPINION,)))
    prompt = next(p for schema, p in calls if schema is None)
    everything = f"{prompt.system}\n{prompt.user}"
    names = entity_names(store)
    kinds = {None: "answer", OpinionExtractionResponse: "opinions"}
    profile = a["profile"]
    return pick(
        a,
        {
            "answer": result.answer,
            "calls": [kinds[schema] for schema, _ in calls if schema in kinds],
            "returned_opinions": [tag_of(f.text) for f in result.new_opinions],
            "in_prompt": sorted(t for t in seeded if t in everything),
            "prompt_has": {k: profile[k] in everything for k in ("name", "background")},
            "system_has": {k: profile[k] in prompt.system for k in ("name", "background")},
            "opinions": sorted(
                (
                    {
                        "tag": tag_of(f.text),
                        "network": f.network.value,
                        "formed": f.mentioned_at is not None,
                        "entities": sorted(names[e] for e in f.entity_ids),
                    }
                    for f in stored
                ),
                key=lambda o: str(o["tag"]),
            ),
            "confidence": {tag_of(f.text): f.confidence for f in stored},
            "recalled_later": sorted(tag_of(r.fact.text) or "" for r in later),
        },
    )
