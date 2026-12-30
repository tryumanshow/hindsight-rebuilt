"""Summaries of entities, and the judge."""

import asyncio
import os

from authors.common import op
from authors.fakes import FakeModel

OPS = {}


@op(OPS, "tempr.observations.ObservationWriter.refresh_entity")
async def refresh_entity(a):
    from hindsight_api.engine.response_models import MemoryFact
    from hindsight_api.engine.search.observation_utils import extract_observations_from_facts

    model = FakeModel({"memory_extract_observation": {"observations": [{"observation": s} for s in a["statements"]]}})
    facts = [MemoryFact(id=f["id"], text=f["text"], fact_type=f.get("network", "world")) for f in a["facts"]]
    found = await extract_observations_from_facts(model, a["entity"], facts)
    prompt = model.prompt("memory_extract_observation")
    return {
        "observations": sorted(found),
        "facts_in_prompt": [f["text"] in prompt for f in a["facts"]],
        "entity_in_prompt": a["entity"] in prompt,
    }


@op(OPS, "evaluation.judging.judge_answer")
async def judge_answer(a):
    os.environ.setdefault("HINDSIGHT_API_LLM_API_KEY", "none")
    os.environ.setdefault("HINDSIGHT_API_JUDGE_LLM_API_KEY", "none")
    from benchmarks.common.benchmark_runner import LLMAnswerEvaluator

    judge = LLMAnswerEvaluator.__new__(LLMAnswerEvaluator)
    judge.llm_config = model = FakeModel({"judge": {"correct": a["verdict"], "reasoning": "scripted"}})
    correct, _ = await judge.judge_answer(
        a["question"], a["answer"], a["response"], asyncio.Semaphore(1), category=a["category"]
    )
    return {"correct": correct, "temperature": model.calls[0]["temperature"]}
