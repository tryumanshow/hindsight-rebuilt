"""Lets a model decide whether an answer is correct (§7.2, Appendix A.4)."""

import re
from typing import Final

from hindsight_memory.core.checks import checked
from hindsight_memory.core.config import MODEL_ATTEMPTS
from hindsight_memory.core.contracts import LanguageModel, Prompt
from hindsight_memory.core.errors import ModelResponseError
from hindsight_memory.evaluation.datasets import BenchmarkQuestion
from hindsight_memory.evaluation.judge_prompts import (
    ABSTENTION,
    KNOWLEDGE_UPDATE,
    LOCOMO,
    PREFERENCE,
    SESSION,
    TEMPORAL,
)
from hindsight_memory.prompting.templates import fill_template

__all__ = ["judge_answer", "judge_prompt"]


_BOX: Final = re.compile(r"\\boxed\{\s*(yes|no)\s*\}", re.IGNORECASE)
# A category that is not listed is one of LoCoMo.
_BY_CATEGORY: Final = {
    "single-session-user": SESSION,
    "single-session-assistant": SESSION,
    "multi-session": SESSION,
    "temporal-reasoning": TEMPORAL,
    "knowledge-update": KNOWLEDGE_UPDATE,
    "single-session-preference": PREFERENCE,
}


@checked
def judge_prompt(question: BenchmarkQuestion, response: str) -> Prompt:
    """Pick the judge prompt for the kind of question and fill it in.

    Args:
        question: The question with its reference answer.
        response: The answer to judge.

    Returns:
        The prompt, at temperature 0.

    """
    template = ABSTENTION if question.is_unanswerable else _BY_CATEGORY.get(question.category, LOCOMO)
    request = fill_template(template, question=question.question, answer=question.answer, response=response)
    return Prompt("", request, temperature=0.0)


@checked
def judge_answer(judge: LanguageModel, question: BenchmarkQuestion, response: str) -> bool:
    """Ask a judge whether an answer is correct, and ask again while it gives no verdict.

    Args:
        judge: The judging model.
        question: The question with its reference answer.
        response: The answer to judge.

    Returns:
        Whether the judge said yes.

    Raises:
        ModelResponseError: The judge never said yes or no.

    """
    prompt = judge_prompt(question, response)
    for _ in range(MODEL_ATTEMPTS):
        verdicts: list[str] = _BOX.findall(judge.write_text(prompt))
        if verdicts:
            return verdicts[-1].lower() == "yes"
    raise ModelResponseError(f"the judge gave no verdict on question {question.question_id}")
