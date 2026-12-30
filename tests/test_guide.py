"""Do what USING.md says: its programs are the files in `examples`, and the memory outlives the process."""

import os
import re
import runpy
import sys
import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo

import hindsight_memory
from hindsight_memory.adapters import local_models, ways
from hindsight_memory.core.contracts import Prompt
from hindsight_memory.prompting.schemas import FactExtractionResponse
from hindsight_memory.tempr.retrieval import RecallTools
from hindsight_memory.testing.fakes import OverlapReranker, ScriptedLanguageModel, WordCounter, WordEmbedder
from hindsight_memory.timeline.date_ranges import DateRangeParser

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
PROGRAM = re.compile(r"^\[`(examples/[\w.]+)`\][^\n]*\n\n```python\n(.*?)^```$", re.MULTILINE | re.DOTALL)
FACT = {
    "what": "Alice moved to Lisbon and is allergic to peanuts",
    "when": "N/A",
    "where": "N/A",
    "who": "Alice",
    "why": "N/A",
    "fact_type": "world",
    "fact_kind": "conversation",
}


@pytest.fixture
def model(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> ScriptedLanguageModel:
    """Put scripted answers and small local models in the place of the real ones, in a folder of its own."""
    facts = FactExtractionResponse.model_validate({"facts": [FACT]})
    scripted = ScriptedLanguageModel("A scripted answer.", {FactExtractionResponse: facts})
    tools = RecallTools(WordEmbedder(), OverlapReranker(), WordCounter(), DateRangeParser(), lambda: datetime.now(UTC))
    real_open = hindsight_memory.open_memory

    def open_memory(*args: Any, **options: Any) -> Any:
        return real_open(*args, **{"tools": tools, **options})

    monkeypatch.setattr(ways, "open_model", lambda name, via=None: scripted)
    monkeypatch.setattr(hindsight_memory, "open_memory", open_memory)
    monkeypatch.setattr(local_models, "SentenceEmbedder", lambda name: WordEmbedder())
    monkeypatch.setattr(local_models, "CrossEncoderReranker", lambda name: OverlapReranker())
    monkeypatch.setattr(local_models, "TiktokenCounter", WordCounter)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["example.py"])
    return scripted


@pytest.fixture
def database(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Name an empty database in `HINDSIGHT_DSN`, dropped afterwards."""
    dsn = os.environ.get("HINDSIGHT_TEST_DSN")
    if not dsn:
        pytest.skip("HINDSIGHT_TEST_DSN is not set")
    name = f"guide_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(dsn, autocommit=True) as connection:
        connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        monkeypatch.setenv("HINDSIGHT_DSN", make_conninfo(dsn, dbname=name))
        yield
        connection.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


def _run(name: str, *arguments: str) -> None:
    sys.argv[1:] = arguments
    runpy.run_path(str(EXAMPLES / name), run_name="__main__")


def _typed(*lines: str) -> Callable[[str], str]:
    left = iter([*lines, ""])
    return lambda prompt: next(left)


@pytest.mark.parametrize("page", ["USING.md", "USING.ko.md"])
def test_the_programs_of_the_guide_are_the_files(page: str) -> None:
    text = (ROOT / page).read_text(encoding="utf-8")
    programs = PROGRAM.findall(text)
    assert len(programs) == text.count("```python") == 4
    for path, code in programs:
        assert code == (ROOT / path).read_text(encoding="utf-8")


def test_the_chatbot_knows_the_user_after_a_restart(
    model: ScriptedLanguageModel, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("builtins.input", _typed("I am allergic to peanuts."))
    _run("chatbot.py")
    before = len(model.prompts)
    monkeypatch.setattr("builtins.input", _typed("Is Alice allergic to peanuts?"))
    _run("chatbot.py")
    first: Prompt = model.prompts[before]
    assert "allergic to peanuts" in first.system.partition("What you remember of the user:")[2]


@pytest.mark.usefixtures("model", "database")
def test_another_process_finds_the_talk_in_postgres(
    capsys: pytest.CaptureFixture[str],
) -> None:
    _run("in_postgres.py", "tell")
    _run("in_postgres.py", "ask")
    stored, *found = capsys.readouterr().out.splitlines()
    assert stored == "Stored facts: 1"
    assert any("Lisbon" in line for line in found)


def test_only_the_option_lets_an_answer_read_the_conversation(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["example.py"])
    _run("more_context.py")
    assert [line.rpartition(" ")[2] for line in capsys.readouterr().out.splitlines()] == ["False", "True"]


@pytest.mark.usefixtures("model")
def test_the_parts_can_be_changed(capsys: pytest.CaptureFixture[str]) -> None:
    _run("own_parts.py")
    assert capsys.readouterr().out.strip() == "A scripted answer."
