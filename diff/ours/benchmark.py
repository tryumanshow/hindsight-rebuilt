"""What the benchmark command chooses."""

import contextlib
import io
import json
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any
from unittest import mock

from pydantic import BaseModel

from hindsight_memory.app import command
from hindsight_memory.core.config import Settings
from hindsight_memory.core.contracts import LanguageModel, Prompt
from hindsight_memory.core.records import RankedFact
from hindsight_memory.engine import memory as engine
from hindsight_memory.engine.memory import Reflection
from hindsight_memory.prompting.schemas import FactExtractionResponse, OpinionExtractionResponse
from hindsight_memory.store.in_process import InProcessMemoryStore
from ours.common import Args, op
from ours.fakes import FakeModel, make_tools

OPS: dict[str, Callable[[Args], Any]] = {}


TURN = {"role": "user", "content": "Alice moved."}
BENCHMARK_ROWS = {
    "longmemeval": {
        "question_id": "q",
        "question_type": "multi-session",
        "question": "Who moved?",
        "answer": "Alice",
        "question_date": "2023/05/20 (Sat) 02:21",
        "haystack_session_ids": ["s"],
        "haystack_dates": ["2023/05/19 (Fri) 10:00"],
        "haystack_sessions": [[TURN]],
    },
    "locomo": {
        "sample_id": "c",
        "conversation": {
            "speaker_a": "A",
            "session_1_date_time": "3:40 pm on 4 May, 2023",
            "session_1": [{"speaker": "A", "dia_id": "D1:1", "text": "Alice moved."}],
        },
        "qa": [{"question": "Who moved?", "answer": "Alice", "category": 2}],
    },
}


def run_benchmark_command(name: str, options: Sequence[str]) -> tuple[list[tuple[str, str]], list[int]]:
    """Run the real command on one case. Returns which model got which kind of request, and the token budgets."""
    asked: list[tuple[str, str]] = []
    budgets: list[int] = []

    class NamedModel(FakeModel):
        def __init__(self, model_name: str) -> None:
            super().__init__(
                "\\boxed{yes}",
                {
                    FactExtractionResponse: FactExtractionResponse(facts=[]),
                    OpinionExtractionResponse: OpinionExtractionResponse(opinions=[]),
                },
            )
            self.model_name = model_name

        def write_text(self, prompt: Prompt) -> str:
            asked.append((self.model_name, "text"))
            return super().write_text(prompt)

        def write_structured[Schema: BaseModel](self, prompt: Prompt, schema: type[Schema]) -> Schema:
            asked.append((self.model_name, schema.__name__))
            return super().write_structured(prompt, schema)

    def open_named(model_name: str, _via: str | None = None) -> NamedModel:
        return NamedModel(model_name)

    class WatchedMemory(engine.HindsightMemory):
        def recall(self, bank_id: str, query: str, token_budget: int, *rest: Any, **named: Any) -> list[RankedFact]:
            budgets.append(token_budget)
            return super().recall(bank_id, query, token_budget, *rest, **named)

        def reflect(self, bank_id: str, query: str, token_budget: int, *rest: Any, **named: Any) -> Reflection:
            budgets.append(token_budget)
            return super().reflect(bank_id, query, token_budget, *rest, **named)

    def open_watched(model: LanguageModel, _pool: object, settings: Settings) -> engine.HindsightMemory:
        return WatchedMemory(InProcessMemoryStore(), model, make_tools({})[0], settings)

    with (
        tempfile.TemporaryDirectory() as folder,
        contextlib.redirect_stdout(io.StringIO()),
        mock.patch.object(command, "open_model", open_named),
        mock.patch.object(command, "open_memory", open_watched),
    ):
        published = Path(folder, "cases.json")
        published.write_text(json.dumps([BENCHMARK_ROWS[name]]))
        status = command.main([*options[:2], "benchmark", name, str(published), f"{folder}/out", *options[2:]])
    if status:
        raise RuntimeError(f"the benchmark command ended with {status}")
    return asked, budgets


@op(OPS, "app.command.benchmark_models")
def run_benchmark_models(a: Args) -> Any:
    chosen = [("--model", a["memory"]), ("--answer-model", a["answer"]), ("--judge-model", a["judge"])]
    # The memory's option belongs to the program, the others to the benchmark.
    options = [part for option, name in chosen for part in (option, name) if name is not None]
    if a["memory"] is None:
        options = ["--fidelity", "paper", *options]
    asked, _ = run_benchmark_command("longmemeval", options)
    memory = {name for name, kind in asked if kind == FactExtractionResponse.__name__}
    answer, judge = (name for name, kind in asked if kind == "text")
    (extracting,) = memory
    return {"memory": extracting, "answer": answer, "judge": judge}


@op(OPS, "app.command.benchmark_token_budget")
def run_benchmark_token_budget(a: Args) -> Any:
    _, budgets = run_benchmark_command(a["benchmark"], ["--fidelity", "paper"])
    (token_budget,) = set(budgets)  # reflect hands its budget on to recall
    return {"max_tokens": token_budget}
