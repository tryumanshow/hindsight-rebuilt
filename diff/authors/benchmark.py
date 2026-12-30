"""What the benchmark command chooses."""

import importlib
import os
import tempfile
from pathlib import Path
from unittest import mock

from authors.common import op

OPS = {}


class StartedError(Exception):
    """Carries what an official benchmark had chosen when it was about to begin."""


async def start_benchmark(name, models):
    """Run the official command up to its first case, with only the memory engine and the case loop replaced."""
    from benchmarks.common import benchmark_runner

    module = importlib.import_module(f"benchmarks.{name}.{name}_benchmark")
    folder = Path(tempfile.mkdtemp())
    for data in ("longmemeval_s_cleaned.json", "locomo10.json"):
        (folder / "datasets").mkdir(exist_ok=True)
        (folder / "datasets" / data).write_text("[]")

    class Engine:
        def __init__(self, **options):
            self.model = options["memory_llm_model"]

        async def initialize(self):
            pass

    async def run(self, **options):
        raise StartedError(
            {
                "memory": self.memory.model,
                "answer": self.answer_generator.model,
                "judge": self.answer_evaluator.model,
                "max_tokens": options["max_tokens"],
            }
        )

    names = {
        "memory": "HINDSIGHT_API_LLM_MODEL",
        "answer": "HINDSIGHT_API_ANSWER_LLM_MODEL",
        "judge": "HINDSIGHT_API_JUDGE_LLM_MODEL",
    }
    chosen = {names[role]: model for role, model in models.items() if model is not None}
    kept = {key: value for key, value in os.environ.items() if key not in names.values()}
    with (
        mock.patch.dict(os.environ, kept | chosen | {"HINDSIGHT_API_LLM_API_KEY": "unused"}, clear=True),
        mock.patch.object(benchmark_runner, "MemoryEngine", Engine),
        mock.patch.object(benchmark_runner.BenchmarkRunner, "run", run),
        mock.patch.object(module, "__file__", str(folder / "benchmark.py")),
    ):
        try:
            await module.run_benchmark()
        except StartedError as started:
            return started.args[0]
    raise RuntimeError(f"the official {name} benchmark never began")


@op(OPS, "app.command.benchmark_models")
async def benchmark_models(a):
    chosen = await start_benchmark("longmemeval", a)
    return {role: chosen[role] for role in ("memory", "answer", "judge")}


@op(OPS, "app.command.benchmark_token_budget")
async def benchmark_token_budget(a):
    return {"max_tokens": (await start_benchmark(a["benchmark"], {}))["max_tokens"]}
