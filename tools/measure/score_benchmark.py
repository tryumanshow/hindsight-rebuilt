"""Score the memory and the full-context baseline on the same questions of a published benchmark, with a real model.

Writes one JSON line per question to the folder that $MEASURE_ITEMS_DIR names, then prints one EVIDENCE line.
"""

import argparse
import json
import math
import os
import sys
import threading
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pydantic import BaseModel

from hindsight_memory import open_memory
from hindsight_memory.adapters.language_models import ClaudeCodeLanguageModel, ClaudeLanguageModel
from hindsight_memory.adapters.openai_models import CodexLanguageModel, OpenAILanguageModel
from hindsight_memory.adapters.ways import CLAUDE_WAYS, GPT_WAYS, open_model
from hindsight_memory.core.contracts import LanguageModel, Prompt
from hindsight_memory.core.errors import ModelResponseError, ModelUnavailableError
from hindsight_memory.evaluation.benchmark import (
    CaseAnswerer,
    JudgedAnswer,
    answer_with_full_context,
    answer_with_memory,
    run_benchmark,
)
from hindsight_memory.evaluation.datasets import BenchmarkCase, load_locomo, load_longmemeval

# The loader of each benchmark and the token budget that the authors' code recalls with.
BENCHMARKS = {"longmemeval": (load_longmemeval, 8192), "locomo": (load_locomo, 4096)}
REAL_MODELS = (ClaudeLanguageModel, ClaudeCodeLanguageModel, OpenAILanguageModel, CodexLanguageModel)
RETRY_WAITS_S = (10.0, 30.0)  # [prod] rides out a short outage, which would otherwise lose every answer of a case
PROGRESS_CALLS = 20  # [ours] requests between two lines of progress


class CountingModel:
    """Passes every request on, asks again after a failure, and counts the requests, repeats and final failures."""

    def __init__(self, model: LanguageModel) -> None:
        """Wrap a model."""
        self._model = model
        self.is_real = isinstance(model, REAL_MODELS)
        self._lock = threading.Lock()
        self.calls = 0
        self.repeats = 0
        self.failures = 0

    def write_text(self, prompt: Prompt) -> str:
        """Pass on a request for text."""
        return self._ask(lambda: self._model.write_text(prompt))

    def write_structured[Schema: BaseModel](self, prompt: Prompt, schema: type[Schema]) -> Schema:
        """Pass on a request for an answer in a schema."""
        return self._ask(lambda: self._model.write_structured(prompt, schema))

    def _ask[Answer](self, request: Callable[[], Answer]) -> Answer:
        for wait_s in (*RETRY_WAITS_S, None):
            self._count_call()
            try:
                return request()
            except ModelResponseError as error:
                if wait_s is None:
                    with self._lock:
                        self.failures += 1
                    raise
                print(f"asking again in {wait_s:.0f} s: {error}", file=sys.stderr, flush=True)
                with self._lock:
                    self.repeats += 1
                time.sleep(wait_s)
        raise AssertionError("unreachable")

    def _count_call(self) -> None:
        with self._lock:
            self.calls += 1
            if self.calls % PROGRESS_CALLS == 0:
                print(f"{self.calls} requests", file=sys.stderr, flush=True)


def judge_cases(
    cases: Sequence[BenchmarkCase], answer_case: CaseAnswerer, judge: LanguageModel, path: Path
) -> tuple[dict[str, JudgedAnswer], int]:
    """Return the judged answers by question and the number of cases that failed. Every answer is written at once."""
    judged: dict[str, JudgedAnswer] = {}
    failed_cases = 0
    with path.open("w", encoding="utf-8") as output:

        def keep(answer: JudgedAnswer) -> None:
            judged[answer.question_id] = answer
            row = {"id": answer.question_id, "value": float(answer.is_correct), "category": answer.category}
            print(json.dumps(row | {"response": answer.response}), file=output, flush=True)

        for case in cases:
            try:
                run_benchmark([case], answer_case, judge, keep=keep)
            except ModelUnavailableError:  # the other cases would fail too
                raise
            except ModelResponseError as error:
                print(f"{case.case_id}: {error}", file=sys.stderr)
                failed_cases += 1
    return judged, failed_cases


def main() -> None:
    """Answer every question twice, from the memory and from the whole conversation."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("benchmark", choices=sorted(BENCHMARKS))
    parser.add_argument("file", type=Path)
    parser.add_argument("--cases", nargs="+", help="the ids of the cases, all when left out")
    parser.add_argument("--model", required=True)
    parser.add_argument("--via", choices=[*CLAUDE_WAYS, *GPT_WAYS], help="the API of the model's maker when left out")
    parser.add_argument("--claude-code", action="store_const", const="claude-code", dest="via")
    options = parser.parse_args()
    folder = Path(os.environ["MEASURE_ITEMS_DIR"])
    load_cases, token_budget = BENCHMARKS[options.benchmark]
    cases = [case for case in load_cases(options.file) if not options.cases or case.case_id in options.cases]
    questions = [question.question_id for case in cases for question in case.questions]
    if not questions or (options.cases and len(cases) != len(set(options.cases))):
        parser.error("the file does not hold every one of these cases")
    model = CountingModel(open_model(options.model, options.via))

    with open_memory(model) as memory, ThreadPoolExecutor() as threads:
        from_context = answer_with_full_context(model)
        baseline_run = threads.submit(judge_cases, cases, from_context, model, folder / "full_context.jsonl")
        from_memory = answer_with_memory(memory, token_budget, None)
        method, method_failures = judge_cases(cases, from_memory, model, folder / "memory.jsonl")
        baseline, baseline_failures = baseline_run.result()
    pairs = [question_id for question_id in questions if question_id in method and question_id in baseline]
    with (folder / "effect.jsonl").open("w", encoding="utf-8") as output:
        for question_id in pairs:
            ours, theirs = method[question_id].is_correct, baseline[question_id].is_correct
            print(json.dumps({"id": question_id, "metric": 100.0 * ours, "baseline": 100.0 * theirs}), file=output)
    accuracies = [
        100 * sum(judged[each].is_correct for each in pairs) / len(pairs) if pairs else math.nan
        for judged in (method, baseline)
    ]
    evidence = {
        "real_inputs": len(pairs),
        "steps_failed": baseline_failures + method_failures + (len(questions) - len(pairs)),
        "nan_count": sum(map(math.isnan, accuracies)),
        "llm_calls_real": model.calls if model.is_real else 0,
        "llm_calls_fake": 0 if model.is_real else model.calls,
        "parse_failures": model.failures,
        "repeated_requests": model.repeats,
        "accuracy_pct": accuracies[0],
        "full_context_accuracy_pct": accuracies[1],
    }
    print("EVIDENCE " + json.dumps(evidence))


if __name__ == "__main__":
    main()
