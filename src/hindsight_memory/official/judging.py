"""Judges an answer with the benchmark prompts of the authors' code."""

from typing import Final

from hindsight_memory.core.checks import checked
from hindsight_memory.core.contracts import LanguageModel, Prompt
from hindsight_memory.evaluation.datasets import BenchmarkQuestion
from hindsight_memory.evaluation.judge_prompts import LOCOMO_GUIDELINES
from hindsight_memory.official.prompting.schemas import Verdict
from hindsight_memory.prompting.templates import fill_template

__all__ = ["judge_answer", "judge_prompt"]


# [official] hindsight-dev/benchmarks/common/benchmark_runner.py@fcea8af (MIT License)
_SESSION: Final = """\
Evaluate if the model response contains the correct answer to the question.

I will give you a question, a correct answer, and a response from a model.
Please set correct=true if the response contains the correct answer. Otherwise, set correct=no.
If the response is equivalent to the correct answer or contains all the intermediate steps to get the correct \
answer, you should also set correct=true.
If the response only contains a subset of the information required by the answer, set correct=false

Question: {question}

Correct Answer: {answer}

Model Response: {response}

Evaluation criteria:
- Set correct=true if the response contains the correct answer
- Set correct=true if the response is equivalent to the correct answer or contains intermediate steps
- Set correct=false if the response is incorrect or missing key information

Provide your evaluation as JSON with:
- reasoning: One sentence explanation
- correct: true or false"""
_TEMPORAL: Final = """\
I will give you a question, a correct answer, and a response from a model.
Please set correct=true if the response contains the correct answer. Otherwise, set correct=false.
If the response is equivalent to the correct answer or contains all the intermediate steps to get the correct \
answer, you should also set correct=true.
If the response only contains a subset of the information required by the answer, answer correct=false.
In addition, do not penalize off-by-one errors for the number of days. If the question asks for the number of \
days/weeks/months, etc., and the model makes off-by-one errors (e.g., predicting 19 days when the answer is 18), \
the model's response is still correct."""
_KNOWLEDGE_UPDATE: Final = """\
I will give you a question, a correct answer, and a response from a model.
Please set correct=true if the response contains the correct answer. Otherwise, set correct=false.
If the response contains some previous information along with an updated answer, the response should be \
considered as correct as long as the updated answer is the required answer."""
_PREFERENCE: Final = """\
I will give you a question, a answer for desired personalized response, and a response from a model.
Please set correct=true if the response satisfies the desired response. Otherwise, set correct=false.
The model does not need to reflect all the points in the desired response. The response is correct as long as it \
recalls and utilizes the user's personal information correctly."""
_QUESTION: Final = """\
Question: {question}
Gold answer: {answer}
Generated answer: {response}
First, provide a short (one sentence) explanation of your reasoning. Short reasoning is preferred.
If it's correct, set correct=true."""
_BY_CATEGORY: Final = {
    "single-session-user": _SESSION,
    "single-session-assistant": _SESSION,
    "multi-session": _SESSION,
    "temporal-reasoning": _TEMPORAL,
    "knowledge-update": _KNOWLEDGE_UPDATE,
    "single-session-preference": _PREFERENCE,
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
    template = f"{_BY_CATEGORY.get(question.category, LOCOMO_GUIDELINES)}\n\n{_QUESTION}"
    request = fill_template(template, question=question.question, answer=question.answer, response=response)
    return Prompt("", request, temperature=0.0)


@checked
def judge_answer(judge: LanguageModel, question: BenchmarkQuestion, response: str) -> bool:
    """Ask a judge whether an answer is correct.

    Args:
        judge: The judging model.
        question: The question with its reference answer.
        response: The answer to judge.

    Returns:
        What the judge decided.

    """
    return judge.write_structured(judge_prompt(question, response), Verdict).is_correct
