"""Benchmark files, the judge and the runner."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from hindsight_memory.core.contracts import Prompt
from hindsight_memory.core.errors import InvalidArgumentError, ModelResponseError
from hindsight_memory.evaluation.benchmark import (
    JudgedAnswer,
    answer_with_full_context,
    measure_accuracy,
    run_benchmark,
)
from hindsight_memory.evaluation.datasets import BenchmarkQuestion, load_locomo, load_longmemeval
from hindsight_memory.evaluation.judging import judge_answer, judge_prompt
from hindsight_memory.testing.fakes import ScriptedLanguageModel

LONGMEMEVAL = {
    "question_id": "q1_abs",
    "question_type": "multi-session",
    "question": "How many {answer}?",
    "answer": 3,
    "question_date": "2023/05/20 (Sat) 02:21",
    "haystack_session_ids": ["s2", "s1"],
    "haystack_dates": ["2023/05/19 (Fri) 10:00", "2023/05/18 (Thu) 10:00"],
    "haystack_sessions": [
        [{"role": "user", "content": "later", "has_answer": True}],
        [{"role": "user", "content": "x"}],
    ],
}
LOCOMO = {
    "sample_id": "c",
    "conversation": {
        "speaker_a": "A",
        "session_1_date_time": "3:40 pm on 4 May, 2023",
        "session_1": [{"speaker": "A", "dia_id": "D1:1", "text": "Look", "blip_caption": "a boat"}],
        "session_10_date_time": "12:05 am on 9 June, 2023",
        "session_10": [{"speaker": "A", "dia_id": "D2:1", "text": "Bye"}],
        "session_11_date_time": "1:00 pm on 10 June, 2023",
    },
    "qa": [
        {"question": "Trap?", "category": 5, "adversarial_answer": "x"},
        {"question": "When?", "answer": 2023, "category": 2},
    ],
}


def write(path: Path, rows: object) -> Path:
    path.write_text(json.dumps(rows), encoding="utf-8")
    return path


def question(**changes: Any) -> BenchmarkQuestion:
    fields = {"question_id": "q", "question": "Who?", "answer": "Ann", "category": "multi-session"}
    return BenchmarkQuestion(**{**fields, "asked_at": datetime(2024, 1, 1, tzinfo=UTC), **changes})


def test_longmemeval_is_read_without_its_hints(tmp_path: Path) -> None:
    (case,) = load_longmemeval(write(tmp_path / "file", [LONGMEMEVAL]))
    (asked,) = case.questions
    assert (asked.answer, asked.is_unanswerable) == ("3", True)
    assert asked.asked_at == datetime(2023, 5, 20, 2, 21, tzinfo=UTC)
    assert [session.transcript for session in case.sessions] == ["user: later", "user: x"]
    assert "has_answer" not in str(case)


def test_locomo_leaves_out_adversarial_questions(tmp_path: Path) -> None:
    (case,) = load_locomo(write(tmp_path / "file", [LOCOMO]))
    assert [session.transcript for session in case.sessions] == ["A: Look [sent a picture: a boat]", "A: Bye"]
    (asked,) = case.questions
    assert (asked.question, asked.answer, asked.category) == ("When?", "2023", "temporal")
    assert asked.asked_at == datetime(2023, 6, 9, 0, 5, tzinfo=UTC)


@pytest.mark.parametrize("load", [load_locomo, load_longmemeval])
@pytest.mark.parametrize("rows", [{}, [1], [{"question_id": "q"}]])
def test_another_file_is_refused(tmp_path: Path, load: Any, rows: object) -> None:
    with pytest.raises(InvalidArgumentError):
        load(write(tmp_path / "file", rows))


@pytest.mark.parametrize(
    ("reply", "is_correct"),
    [("\\boxed{yes}", True), ("\\boxed{yes} no: \\boxed{ No }", False), ("so \\boxed{YES}.", True)],
)
def test_the_last_box_is_the_verdict(reply: str, is_correct: bool) -> None:
    assert judge_answer(ScriptedLanguageModel(reply), question(), "Ann") is is_correct


def test_a_judge_without_a_verdict_is_an_error() -> None:
    with pytest.raises(ModelResponseError):
        judge_answer(ScriptedLanguageModel("yes"), question(), "Ann")


@pytest.mark.parametrize("category", ["single-hop", "multi-hop", "temporal", "open-domain"])
def test_locomo_is_graded_by_the_rules_of_its_published_scores(category: str) -> None:
    prompt = judge_prompt(question(category=category), "Ann {question}").user
    assert "you should be generous with your grading" in prompt
    assert "Generated answer: Ann {question}\n" in prompt
    assert prompt.endswith("\\boxed{yes} or \\boxed{no}")


def test_a_judge_is_asked_again_until_it_gives_a_verdict() -> None:
    replies = iter(["I cannot tell.", "\\boxed{no}", "\\boxed{yes}"])
    judge = ScriptedLanguageModel(lambda _: next(replies))
    assert judge_answer(judge, question(), "Ann") is False
    assert len(judge.prompts) == 2


def test_an_answer_cannot_change_the_judge_prompt() -> None:
    prompt = judge_prompt(question(question="What is {answer}?"), "{question}")
    assert "What is {answer}?" in prompt.user
    assert "{question}" in prompt.user


def test_the_baseline_reads_the_sessions_in_order(tmp_path: Path) -> None:
    cases = load_longmemeval(write(tmp_path / "file", [LONGMEMEVAL]))
    answerer = ScriptedLanguageModel("three")
    (judged,) = run_benchmark(cases, answer_with_full_context(answerer), ScriptedLanguageModel("\\boxed{yes}"))
    assert judged == JudgedAnswer("q1_abs", "multi-session", "three", is_correct=True)
    (prompt,) = answerer.prompts
    assert isinstance(prompt, Prompt)
    assert prompt.user.index("user: x") < prompt.user.index("user: later")


def test_accuracy_is_a_percentage_of_the_questions() -> None:
    judged = [JudgedAnswer(str(n), "a" if n else "b", "", is_correct=n != 1) for n in range(4)]
    assert measure_accuracy(judged) == {"a": pytest.approx(200 / 3), "b": 100.0, "overall": 75.0}
