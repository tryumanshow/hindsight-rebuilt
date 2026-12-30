"""The command line, with scripted models on a real database."""

import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import store_fixtures
from psycopg.conninfo import make_conninfo
from psycopg_pool import ConnectionPool
from test_evaluation_unit import LOCOMO, LONGMEMEVAL
from test_memory_unit import FORMED, extract, observe

from hindsight_memory.app import command
from hindsight_memory.core.config import MODEL_ATTEMPTS, Settings
from hindsight_memory.core.contracts import Prompt
from hindsight_memory.core.errors import (
    BankNotFoundError,
    InvalidArgumentError,
    ModelResponseError,
    ModelUnavailableError,
    StoreError,
)
from hindsight_memory.core.profile import BankProfile
from hindsight_memory.engine.memory import HindsightMemory
from hindsight_memory.prompting.schemas import (
    FactExtractionResponse,
    ObservationExtractionResponse,
    OpinionExtractionResponse,
)
from hindsight_memory.store.bank_files import save_bank
from hindsight_memory.store.contract import MemoryStore
from hindsight_memory.store.in_process import InProcessMemoryStore
from hindsight_memory.store.migrations import drop_schema, migrate
from hindsight_memory.store.postgres import PostgresMemoryStore
from hindsight_memory.tempr.retrieval import RecallTools
from hindsight_memory.testing.fakes import OverlapReranker, ScriptedLanguageModel, WordCounter, WordEmbedder
from hindsight_memory.timeline.date_ranges import DateRangeParser

pool = store_fixtures.pool
store = store_fixtures.store

SCRIPT = {
    FactExtractionResponse: extract,
    ObservationExtractionResponse: observe,
    OpinionExtractionResponse: FORMED,
}


@pytest.fixture
def scripted(monkeypatch: pytest.MonkeyPatch) -> ScriptedLanguageModel:
    """Replace every model by a scripted one."""
    model = ScriptedLanguageModel("so \\boxed{yes}", SCRIPT)

    def open_scripted(_: Any, pool: ConnectionPool | None = None, settings: Settings | None = None) -> HindsightMemory:
        tools = RecallTools(
            WordEmbedder(4), OverlapReranker(), WordCounter(), DateRangeParser(), lambda: datetime.now(UTC)
        )
        return HindsightMemory(PostgresMemoryStore(pool) if pool else InProcessMemoryStore(), model, tools, settings)

    monkeypatch.setattr(command, "open_memory", open_scripted)
    monkeypatch.setattr(command, "_open_model", lambda *_: model)
    return model


@pytest.fixture
def database(pool: ConnectionPool, monkeypatch: pytest.MonkeyPatch) -> None:
    """Let the command use the schema of this test, which is made for the vectors of `WordEmbedder(4)`."""

    class Borrowed:
        def __init__(self, *_: object, **__: object) -> None:
            """Ignore the address."""

        def __enter__(self) -> ConnectionPool:
            return pool

        def __exit__(self, *_: object) -> None:
            """Leave the pool open."""

    monkeypatch.setenv("HINDSIGHT_DSN", "dbname=any")
    monkeypatch.setattr(command, "ConnectionPool", Borrowed)
    monkeypatch.setattr(command, "EMBEDDING_DIMENSION", store_fixtures.DIMENSION, raising=False)


@pytest.mark.usefixtures("scripted", "database")
def test_a_bank_lives_from_one_command_to_the_next(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    talk, saved = tmp_path / "talk.txt", tmp_path / "bank.jsonl"
    talk.write_text("Alice said hello.", encoding="utf-8")
    assert command.main(["retain", "b", str(talk), "--at", "2024-03-01"]) == 0
    assert "[world] Alice said hello" in capsys.readouterr().out
    assert command.main(["reflect", "b", "What about Alice?"]) == 0
    assert "[new opinion, 0.80] I like Alice" in capsys.readouterr().out
    assert command.main(["save", "b", str(saved)]) == 0
    assert command.main(["load", "copy", str(saved)]) == 0
    capsys.readouterr()
    assert command.main(["recall", "copy", "Alice", "--effort", "low"]) == 0
    assert "Alice said hello" in capsys.readouterr().out


@pytest.mark.usefixtures("database")
def test_a_bank_is_loaded_into_a_new_database_without_a_model(
    pool: ConnectionPool, tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*_: object, **__: object) -> None:
        raise AssertionError("a model was opened")

    monkeypatch.setattr(command, "open_memory", refuse)
    monkeypatch.setattr(command, "_open_model", refuse)
    kept, saved = InProcessMemoryStore(), tmp_path / "bank.jsonl"
    kept.save_profile("b", BankProfile("Marvin", background="I cook"))
    save_bank(kept, "b", saved)
    drop_schema(pool)
    assert command.main(["load", "copy", str(saved)]) == 0
    assert capsys.readouterr().out == "loaded 0 facts\n"
    assert PostgresMemoryStore(pool).get_profile("copy").background == "I cook"
    with pytest.raises(StoreError, match="holds vectors of"):  # the database keeps to the model of the command
        migrate(pool, store_fixtures.DIMENSION, "another model")


@pytest.mark.usefixtures("scripted", "database")
def test_a_blank_bank_is_refused_before_anything_is_stored(store: MemoryStore, tmp_path: Path) -> None:
    talk = tmp_path / "talk.txt"
    talk.write_text("Alice said hello.", encoding="utf-8")
    assert command.main(["retain", " ", str(talk)]) != 0
    with pytest.raises(BankNotFoundError):
        store.copy_bank(" ")


@pytest.mark.usefixtures("scripted", "database")
def test_a_missing_bank_is_a_failure(capsys: pytest.CaptureFixture[str]) -> None:
    assert command.main(["recall", "nobody", "Alice"]) == 1
    assert "nobody" in capsys.readouterr().err


@pytest.mark.parametrize(
    "arguments",
    [[], ["fly"], ["recall", "b"], ["recall", "b", "q", "--effort", "x"], ["recall", "b", "q", "--asked-at", "soon"]],
)
def test_wrong_arguments_are_a_usage_error(arguments: list[str]) -> None:
    assert command.main(arguments) == 2


def test_help_is_no_error() -> None:
    assert command.main(["--help"]) == 0


@pytest.mark.usefixtures("scripted")
def test_prod_timeout_a_locked_table_is_not_waited_for_forever(
    pool: ConnectionPool, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(command, "STATEMENT_TIMEOUT_S", 1)
    monkeypatch.setenv("HINDSIGHT_DSN", make_conninfo(os.environ["HINDSIGHT_TEST_DSN"], **pool.kwargs))
    PostgresMemoryStore(pool).save_profile("b", BankProfile("Marvin"))
    with pool.connection() as other:
        other.execute("LOCK TABLE facts")
        assert command.main(["recall", "b", "Alice"]) == 1
    assert "statement timeout" in capsys.readouterr().err


def test_a_database_is_required(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.delenv("HINDSIGHT_DSN", raising=False)
    assert command.main(["recall", "b", "Alice"]) == 2
    assert "HINDSIGHT_DSN" in capsys.readouterr().err


def write_cases(tmp_path: Path) -> list[str]:
    published = tmp_path / "cases.json"
    published.write_text(json.dumps([LONGMEMEVAL, LONGMEMEVAL | {"question_id": "q2"}]), encoding="utf-8")
    return ["benchmark", "longmemeval", str(published), str(tmp_path / "judged.jsonl")]


@pytest.mark.usefixtures("scripted")
@pytest.mark.parametrize(
    ("name", "row", "token_budget"), [("longmemeval", LONGMEMEVAL, 8192), ("locomo", LOCOMO, 4096)]
)
def test_each_benchmark_recalls_within_its_own_budget(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, row: dict[str, Any], token_budget: int
) -> None:
    budgets = []
    reflect = HindsightMemory.reflect

    def watch(memory: HindsightMemory, bank_id: str, query: str, tokens: int, *options: Any) -> Any:
        budgets.append(tokens)
        return reflect(memory, bank_id, query, tokens, *options)

    monkeypatch.setattr(HindsightMemory, "reflect", watch)
    published = tmp_path / "cases.json"
    published.write_text(json.dumps([row]), encoding="utf-8")
    assert command.main(["benchmark", name, str(published), str(tmp_path / "judged.jsonl")]) == 0
    assert set(budgets) == {token_budget}


@pytest.mark.parametrize("extra", [[], ["--authors-context"]])
def test_a_benchmark_shows_the_conversations_only_when_asked(
    tmp_path: Path, scripted: ScriptedLanguageModel, extra: list[str]
) -> None:
    assert command.main([*write_cases(tmp_path), *extra]) == 0
    answering = [prompt for prompt in scripted.prompts if "THE CONVERSATIONS THIS COMES FROM" in prompt.user]
    assert len(answering) == 2 * len(extra)


@pytest.mark.usefixtures("scripted")
def test_a_benchmark_does_not_mix_two_contexts(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    arguments = write_cases(tmp_path)
    assert command.main(arguments) == 0
    assert command.main([*arguments, "--authors-context"]) == 2
    assert "other options" in capsys.readouterr().err


@pytest.mark.usefixtures("scripted")
def test_the_authors_context_needs_a_memory_that_follows_the_paper(tmp_path: Path) -> None:
    arguments = [*write_cases(tmp_path), "--authors-context"]
    assert command.main([*arguments, "--full-context"]) == 2
    assert command.main(["--fidelity", "official", *arguments]) == 2


def judged_ids(tmp_path: Path) -> list[str]:
    _, *lines = (tmp_path / "judged.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line)["question_id"] for line in lines]


def test_a_benchmark_goes_on_where_it_stopped(
    tmp_path: Path, scripted: ScriptedLanguageModel, capsys: pytest.CaptureFixture[str]
) -> None:
    arguments = write_cases(tmp_path)
    assert command.main([*arguments, "--cases", "1"]) == 0
    asked = len(scripted.prompts)
    assert command.main([*arguments, "--cases", "1"]) == 0
    assert len(scripted.prompts) == asked
    assert command.main(arguments) == 0
    assert judged_ids(tmp_path) == ["q1_abs", "q2"]
    assert "overall: 100.0%" in capsys.readouterr().out


@pytest.mark.usefixtures("scripted")
def test_a_benchmark_does_not_mix_two_judges(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    arguments = write_cases(tmp_path)
    assert command.main(arguments) == 0
    assert command.main([*arguments, "--judge-model", "another"]) == 2
    assert "other options" in capsys.readouterr().err


def test_a_failed_case_does_not_stop_the_others(
    tmp_path: Path, scripted: ScriptedLanguageModel, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    replies = iter([*["no verdict"] * MODEL_ATTEMPTS, "\\boxed{yes}", "\\boxed{yes}"])
    arguments = [*write_cases(tmp_path), "--full-context"]
    judge = ScriptedLanguageModel(lambda _: next(replies))
    monkeypatch.setattr(command, "_open_model", lambda _, name=None: judge if name == "judge" else scripted)
    arguments += ["--judge-model", "judge"]
    assert command.main(arguments) == 1
    assert "q1_abs" in capsys.readouterr().err
    assert judged_ids(tmp_path) == ["q2"]
    assert command.main(arguments) == 0
    assert judged_ids(tmp_path) == ["q2", "q1_abs"]


@pytest.mark.usefixtures("scripted")
def test_a_benchmark_goes_on_after_a_line_that_was_cut_off(tmp_path: Path) -> None:
    arguments = write_cases(tmp_path)
    assert command.main([*arguments, "--cases", "1"]) == 0
    output = Path(arguments[-1])
    output.write_text(output.read_text() + '{"question_id": "q2", "categ')
    assert command.main(arguments) == 0
    assert judged_ids(tmp_path) == ["q1_abs", "q2"]


@pytest.mark.usefixtures("scripted")
def test_a_benchmark_does_not_mix_two_data_files(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    arguments = write_cases(tmp_path)
    assert command.main(arguments) == 0
    cases = Path(arguments[-2])
    cases.write_text(cases.read_text() + "\n")
    assert command.main(arguments) == 2
    assert "other options" in capsys.readouterr().err


def test_a_model_out_of_reach_ends_the_benchmark(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(_: Prompt) -> str:
        raise ModelUnavailableError("no quota")

    model = ScriptedLanguageModel(refuse)
    monkeypatch.setattr(command, "_open_model", lambda *_: model)
    assert command.main([*write_cases(tmp_path), "--full-context"]) == 1
    assert len(model.prompts) == 1


def test_the_baseline_opens_no_memory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(command, "_open_model", lambda *_: ScriptedLanguageModel("\\boxed{yes}"))
    monkeypatch.setattr(command, "open_memory", None)
    assert command.main([*write_cases(tmp_path), "--full-context"]) == 0


@pytest.mark.usefixtures("scripted")
def test_a_benchmark_leaves_a_foreign_file_as_it_is(tmp_path: Path) -> None:
    arguments = write_cases(tmp_path)
    output = Path(arguments[-1])
    output.write_text('[{"not": "ours"}]', encoding="utf-8")
    assert command.main(arguments) == 2
    assert output.read_text(encoding="utf-8") == '[{"not": "ours"}]'


@pytest.mark.usefixtures("scripted")
def test_a_benchmark_goes_on_after_half_a_first_line(tmp_path: Path) -> None:
    arguments = write_cases(tmp_path)
    assert command.main(arguments) == 0
    output = Path(arguments[-1])
    output.write_text(output.read_text(encoding="utf-8")[:20], encoding="utf-8")
    assert command.main(arguments) == 0
    assert judged_ids(tmp_path) == ["q1_abs", "q2"]


@pytest.mark.usefixtures("scripted")
def test_one_question_without_a_verdict_costs_no_other(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    published = tmp_path / "cases.json"
    two = [{"question": text, "answer": 2023, "category": 2} for text in ("When?", "Which year?")]
    published.write_text(json.dumps([LOCOMO | {"qa": two}]), encoding="utf-8")
    verdicts = iter([ModelResponseError("no verdict")])

    def judge(*_: Any) -> bool:
        for error in verdicts:
            raise error
        return True

    monkeypatch.setattr(command, "choose_judge", lambda _: judge)
    arguments = ["benchmark", "locomo", str(published), str(tmp_path / "judged.jsonl")]
    assert command.main(arguments) == 1
    kept = judged_ids(tmp_path)
    assert kept
    assert command.main(arguments) == 0
    assert judged_ids(tmp_path)[: len(kept)] == kept
    assert len(judged_ids(tmp_path)) == len(kept) + 1


@pytest.mark.usefixtures("scripted", "database")
def test_a_file_that_is_no_text_is_a_wrong_argument(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    spoken = tmp_path / "spoken.txt"
    spoken.write_bytes("안녕".encode("cp949"))
    assert command.main(["retain", "b", str(spoken)]) == 2
    assert "not UTF-8" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ([], "ClaudeLanguageModel"),
        (["--claude-code"], "ClaudeCodeLanguageModel"),
        (["--via", "claude-code"], "ClaudeCodeLanguageModel"),
        (["--model", "gpt-x"], "OpenAILanguageModel"),
        (["--model", "gpt-x", "--via", "codex"], "CodexLanguageModel"),
    ],
)
def test_a_model_is_reached_the_way_that_is_named(given: list[str], expected: str) -> None:
    options = command._build_parser().parse_args([*given, "recall", "b", "what?"])
    assert type(command._open_model(options)).__name__ == expected


@pytest.mark.parametrize("given", [["--via", "codex"], ["--model", "gpt-x", "--claude-code"]])
def test_a_model_of_another_maker_is_refused(given: list[str]) -> None:
    options = command._build_parser().parse_args([*given, "recall", "b", "what?"])
    with pytest.raises(InvalidArgumentError, match="via must be one of"):
        command._open_model(options)
