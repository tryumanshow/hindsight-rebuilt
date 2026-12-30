"""Summaries of entities, and the judge."""

from collections.abc import Callable, Sequence
from typing import Any

from hindsight_memory.evaluation import judging
from hindsight_memory.evaluation.datasets import BenchmarkQuestion
from hindsight_memory.official import judging as official_judging
from hindsight_memory.official.prompting.schemas import Verdict
from hindsight_memory.prompting.schemas import ObservationExtractionResponse, ObservationStatement
from hindsight_memory.tempr.observations import ObservationWriter
from ours.common import BANK, NOW, Args, op, when
from ours.facts import seeded_store
from ours.fakes import FakeModel, RuleEmbedder, variant

OPS: dict[str, Callable[[Args], Any]] = {}


def observed(statements: Sequence[str]) -> ObservationExtractionResponse:
    return ObservationExtractionResponse(observations=[ObservationStatement(observation=s) for s in statements])


@op(OPS, "tempr.observations.ObservationWriter.refresh_entity")
def run_refresh_entity(a: Args) -> Any:
    store = seeded_store(a, [{**f, "entities": [a["entity"]]} for f in a["facts"]])
    model = FakeModel(answers={ObservationExtractionResponse: observed(a["statements"])})
    entity = store.list_entities(BANK)[0].entity
    found = ObservationWriter(store, model, RuleEmbedder([]), lambda: NOW).refresh_entity(BANK, entity)
    prompt = model.prompt_text()
    return {
        "observations": sorted(f.text for f in found),
        "facts_in_prompt": [f["text"] in prompt for f in a["facts"]],
        "entity_in_prompt": a["entity"] in prompt,
    }


@op(OPS, "evaluation.judging.judge_answer")
def run_judge_answer(a: Args) -> Any:
    verdict = Verdict(is_correct=a["verdict"], explanation="scripted")
    model = FakeModel(r"\boxed{yes}" if a["verdict"] else r"\boxed{no}", {Verdict: verdict})
    question = BenchmarkQuestion("q", a["question"], a["answer"], a["category"], when(a["asked_at"]))
    correct = variant(a, judging, official_judging).judge_answer(model, question, a["response"])
    return {"correct": correct, "temperature": model.calls[0][1].temperature}
