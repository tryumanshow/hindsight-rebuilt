"""Runs a benchmark through a memory and scores it (§7.3-7.5)."""

import logging
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Final

from hindsight_memory.core.checks import checked, require_positive
from hindsight_memory.core.config import Fidelity
from hindsight_memory.core.contracts import LanguageModel, Prompt
from hindsight_memory.core.errors import InvalidArgumentError, ModelResponseError, ModelUnavailableError
from hindsight_memory.core.profile import BankProfile, Disposition
from hindsight_memory.engine.memory import HindsightMemory
from hindsight_memory.evaluation.datasets import BenchmarkCase, BenchmarkQuestion
from hindsight_memory.evaluation.judging import judge_answer
from hindsight_memory.prompting.prompts import format_facts
from hindsight_memory.prompting.templates import fill_template
from hindsight_memory.tempr.extraction import Conversation
from hindsight_memory.tempr.retrieval import RecallOptions

__all__ = [
    "BENCHMARK_DISPOSITION",
    "CaseAnswerer",
    "JudgeAsker",
    "JudgedAnswer",
    "answer_with_full_context",
    "answer_with_memory",
    "measure_accuracy",
    "run_benchmark",
]


logger = logging.getLogger(__name__)
_OBSERVATION_WAIT_S: Final = 1800.0  # [prod] not measured: a whole conversation is retained before the first question
# Without the id of the session: a benchmark may mark the sessions that hold the answer in it.
_SESSION_CONTEXT: Final = "an earlier conversation, you are the assistant if there is one"
_ANSWER_SYSTEM: Final = "You answer questions about earlier conversations from the material you are given."
_REMEMBERED: Final = 'What the assistant remembers. "I" is the assistant here, and not the person who asks:'
_ANSWER_REQUEST: Final = """The question is asked on {asked_at}.

{material}

Look at every part of the material, and at its dates. Turn relative times into dates. When two parts disagree, the \
later one holds. Say so when the material does not contain the answer.

Question: {question}"""


BENCHMARK_DISPOSITION: Final = Disposition(
    skepticism=3,  # [paper] §7.3
    literalism=3,  # [paper] §7.3
    empathy=3,  # [paper] §7.3
    bias_strength=0.2,  # [paper] §7.3
)

type CaseAnswerer = Callable[[BenchmarkCase], list[str]]
type JudgeAsker = Callable[[LanguageModel, BenchmarkQuestion, str], bool]


@checked
@dataclass(frozen=True, slots=True)
class JudgedAnswer:
    """One answer and what the judge said."""

    question_id: str
    category: str
    response: str
    is_correct: bool


@checked
def answer_with_memory(memory: HindsightMemory, token_budget: int, answerer: LanguageModel | None) -> CaseAnswerer:
    """Answer from what the memory recalls after it has retained every session.

    Args:
        memory: The memory. Each case gets its own bank.
        token_budget: The most tokens to recall per question.
        answerer: Writes the answers. The memory's own reflect does when left out.

    Returns:
        A function that answers the questions of a case in order.

    """
    return _MemoryAnswerer(memory, require_positive("token_budget", token_budget), answerer)


@dataclass(frozen=True, slots=True)
class _MemoryAnswerer:
    """A function that answers cases from a memory, and tells whose rules that memory follows."""

    memory: HindsightMemory
    token_budget: int
    answerer: LanguageModel | None

    def __call__(self, case: BenchmarkCase) -> list[str]:
        """Retain every session of a case, then answer its questions in order."""
        bank_id = f"benchmark/{case.case_id}"
        self.memory.store.delete_bank(bank_id)
        self.memory.set_profile(bank_id, BankProfile("Assistant", BENCHMARK_DISPOSITION))
        try:
            for session in sorted(case.sessions, key=lambda each: each.held_at):
                self.memory.retain(bank_id, Conversation(session.transcript, session.held_at, _SESSION_CONTEXT))
            if not self.memory.wait_for_observations(_OBSERVATION_WAIT_S, bank_id):
                logger.warning("case %s is answered without all of its observations", case.case_id)
            return [self._answer_question(bank_id, question) for question in case.questions]
        finally:
            self.memory.store.delete_bank(bank_id)

    def _answer_question(self, bank_id: str, question: BenchmarkQuestion) -> str:
        """Answer one question from what the memory recalls."""
        options = RecallOptions(asked_at=question.asked_at)
        if self.answerer is None:
            return self.memory.reflect(bank_id, question.question, self.token_budget, options).answer
        found = self.memory.recollect(bank_id, question.question, self.token_budget, options)
        remembered = f"{_REMEMBERED}\n{format_facts([ranked.fact for ranked in found.facts])}"
        material = "\n\n".join([remembered, *found.transcripts])
        return self.answerer.write_text(_answer_prompt(question, material))


@checked
def answer_with_full_context(answerer: LanguageModel) -> CaseAnswerer:
    """Answer from the whole conversation, the baseline without a memory.

    Args:
        answerer: Writes the answers.

    Returns:
        A function that answers the questions of a case in order.

    """

    def answer_case(case: BenchmarkCase) -> list[str]:
        sessions = sorted(case.sessions, key=lambda each: each.held_at)
        material = "\n\n".join(f"Session of {each.held_at:%Y-%m-%d %H:%M}:\n{each.transcript}" for each in sessions)
        return [answerer.write_text(_answer_prompt(question, material)) for question in case.questions]

    return answer_case


@checked
def run_benchmark(
    cases: Sequence[BenchmarkCase],
    answer_case: CaseAnswerer,
    judge: LanguageModel,
    keep: Callable[[JudgedAnswer], None] | None = None,
    ask_judge: JudgeAsker = judge_answer,
) -> list[JudgedAnswer]:
    """Answer and judge every question. One without a verdict does not stop the others.

    Args:
        cases: The cases.
        answer_case: Answers the questions of one case.
        judge: Judges the answers.
        keep: Called with every judged answer as soon as it is there, so that a later failure does not lose it.
        ask_judge: Asks the judge about one answer, with the paper's prompts when left out.

    Returns:
        One judged answer per question.

    Raises:
        InvalidArgumentError: The memory follows the official code, which has a judge of its own.
        ModelUnavailableError: A model cannot be reached.
        ModelResponseError: Some questions have no verdict. All others are judged by then.

    """
    follows = answer_case.memory.fidelity if isinstance(answer_case, _MemoryAnswerer) else Fidelity.PAPER
    if follows is not Fidelity.PAPER and ask_judge is judge_answer:
        raise InvalidArgumentError("answers of this memory are judged by hindsight_memory.official.benchmark")
    judged = []
    failed = []
    for case in cases:
        for question, response in zip(case.questions, answer_case(case), strict=True):
            try:
                is_correct = ask_judge(judge, question, response)
            except ModelUnavailableError:  # the other questions would fail too
                raise
            except ModelResponseError as error:
                failed.append(f"{question.question_id} ({error})")
                continue
            judged.append(JudgedAnswer(question.question_id, question.category, response, is_correct))
            if keep is not None:
                keep(judged[-1])
    if failed:
        raise ModelResponseError(f"{len(failed)} questions have no verdict: {', '.join(failed)}")
    return judged


@checked
def measure_accuracy(judged: Sequence[JudgedAnswer]) -> dict[str, float]:
    """Compute the share of correct answers in percent.

    Args:
        judged: The judged answers.

    Returns:
        The accuracy of every category, and of all questions together under "overall".

    Raises:
        InvalidArgumentError: There are no answers.

    """
    if not judged:
        raise InvalidArgumentError("judged must hold at least one answer")
    by_category: defaultdict[str, list[bool]] = defaultdict(list)
    for answer in judged:
        by_category[answer.category].append(answer.is_correct)
    # [std] per cent
    accuracy = {category: 100 * sum(marks) / len(marks) for category, marks in sorted(by_category.items())}
    return accuracy | {"overall": 100 * sum(answer.is_correct for answer in judged) / len(judged)}  # [std] per cent


def _answer_prompt(question: BenchmarkQuestion, material: str) -> Prompt:
    """Ask a question about some material."""
    asked_at = f"{question.asked_at:%Y-%m-%d %H:%M}"
    request = fill_template(_ANSWER_REQUEST, asked_at=asked_at, material=material, question=question.question)
    return Prompt(_ANSWER_SYSTEM, request)
