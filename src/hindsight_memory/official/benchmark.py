"""Runs a benchmark with the judge of the authors' code."""

from collections.abc import Callable, Sequence

from hindsight_memory.core.checks import checked
from hindsight_memory.core.contracts import LanguageModel
from hindsight_memory.evaluation import benchmark
from hindsight_memory.evaluation.benchmark import CaseAnswerer, JudgedAnswer, answer_with_memory
from hindsight_memory.evaluation.datasets import BenchmarkCase
from hindsight_memory.official.judging import judge_answer

__all__ = ["answer_with_memory", "run_benchmark"]


@checked
def run_benchmark(
    cases: Sequence[BenchmarkCase],
    answer_case: CaseAnswerer,
    judge: LanguageModel,
    keep: Callable[[JudgedAnswer], None] | None = None,
) -> list[JudgedAnswer]:
    """Answer and judge every question.

    Args:
        cases: The cases.
        answer_case: Answers the questions of one case.
        judge: Judges the answers.
        keep: Called with every judged answer as soon as it is there.

    Returns:
        One judged answer per question.

    """
    return benchmark.run_benchmark(cases, answer_case, judge, keep, judge_answer)
