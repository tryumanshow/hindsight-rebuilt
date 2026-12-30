"""The two functions for an agent keep what they were told, and the Claude Code hook never stops Claude."""

import json
import os
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

import hindsight_memory
from hindsight_memory.adapters import ways
from hindsight_memory.prompting.schemas import FactExtractionResponse
from hindsight_memory.tempr.retrieval import RecallTools
from hindsight_memory.testing.fakes import OverlapReranker, ScriptedLanguageModel, WordCounter, WordEmbedder
from hindsight_memory.timeline.date_ranges import DateRangeParser

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
FACT = {
    "what": "The user keeps two tortoises",
    "when": "N/A",
    "where": "N/A",
    "who": "N/A",
    "why": "N/A",
    "fact_type": "world",
    "fact_kind": "conversation",
}
# Takes the place of `agent_memory.py`: keeps the turns as lines, and breaks when the file says so.
PLAIN_MEMORY = """
from pathlib import Path

def open_agent_memory(file: Path) -> str:
    known = file.read_text() if file.exists() else ""
    if known == "broken":
        raise ValueError("this memory is broken")
    return known

def recall(memory: str, question: str) -> str:
    return memory

def store(memory: str, question: str, answer: str, file: Path) -> None:
    file.write_text(f"{memory}{question} {answer}\\n")
"""


def test_a_stored_turn_is_found_after_a_restart(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    facts = FactExtractionResponse.model_validate({"facts": [FACT]})
    model = ScriptedLanguageModel("", {FactExtractionResponse: facts})
    tools = RecallTools(WordEmbedder(), OverlapReranker(), WordCounter(), DateRangeParser(), lambda: datetime.now(UTC))
    real_open = hindsight_memory.open_memory
    monkeypatch.setattr(ways, "open_model", lambda name, via=None: model)
    monkeypatch.setattr(hindsight_memory, "open_memory", lambda chosen: real_open(chosen, tools=tools))
    monkeypatch.syspath_prepend(str(EXAMPLES))
    monkeypatch.delitem(sys.modules, "agent_memory", raising=False)
    import agent_memory

    file = tmp_path / "memory.bank"
    first = agent_memory.open_agent_memory(file)
    assert agent_memory.recall(first, "How many tortoises do I keep?") == ""
    agent_memory.store(first, "I keep two tortoises.", "Noted.", file)
    second = agent_memory.open_agent_memory(file)
    assert "- The user keeps two tortoises" in agent_memory.recall(second, "How many tortoises do I keep?")
    monkeypatch.delitem(sys.modules, "agent_memory")


@pytest.fixture
def hook(tmp_path: Path) -> Callable[..., str]:
    """Start the hook as Claude Code does, in a project whose memory needs no model. Returns what it prints."""
    shutil.copy(EXAMPLES / "claude_code_hook.py", tmp_path)
    (tmp_path / "agent_memory.py").write_text(PLAIN_MEMORY, encoding="utf-8")
    environment = {**os.environ, "CLAUDE_PROJECT_DIR": str(tmp_path)}

    def call(mode: str, **event: Any) -> str:
        done = subprocess.run(
            [sys.executable, "claude_code_hook.py", mode],
            input=json.dumps({"session_id": "one", **event}),
            cwd=tmp_path,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )
        assert done.returncode == 0
        assert done.stderr == ""
        return done.stdout

    return call


def _wait_for(file: Path) -> str:
    for _ in range(300):
        if file.exists() and file.read_text(encoding="utf-8"):
            break
        time.sleep(0.1)
    return file.read_text(encoding="utf-8")


def test_the_next_prompt_gets_the_turn_that_was_stored(hook: Callable[..., str], tmp_path: Path) -> None:
    assert hook("before", prompt="I keep two tortoises.") == ""
    hook("after", last_assistant_message="Noted.")
    assert _wait_for(tmp_path / ".claude/memory/memory.bank") == "I keep two tortoises. Noted.\n"
    output = json.loads(hook("before", prompt="How many tortoises do I keep?"))["hookSpecificOutput"]
    assert output["hookEventName"] == "UserPromptSubmit"
    assert "I keep two tortoises. Noted." in output["additionalContext"]


def test_a_turn_is_not_stored_twice(hook: Callable[..., str], tmp_path: Path) -> None:
    hook("before", prompt="I keep two tortoises.")
    hook("after", last_assistant_message="Noted.")
    _wait_for(tmp_path / ".claude/memory/memory.bank")
    hook("after", last_assistant_message="Noted.")
    time.sleep(0.5)
    assert (tmp_path / ".claude/memory/memory.bank").read_text(encoding="utf-8").count("tortoises") == 1


def test_claude_goes_on_when_the_memory_is_broken(hook: Callable[..., str], tmp_path: Path) -> None:
    folder = tmp_path / ".claude/memory"
    folder.mkdir(parents=True)
    (folder / "memory.bank").write_text("broken", encoding="utf-8")
    assert hook("before", prompt="How many tortoises do I keep?") == ""
    assert "this memory is broken" in (folder / "errors.log").read_text(encoding="utf-8")


@pytest.mark.parametrize("page", ["USING.md", "USING.ko.md"])
def test_the_settings_of_the_guide_start_the_hook(page: str) -> None:
    text = (EXAMPLES.parent / page).read_text(encoding="utf-8")
    hooks = json.loads(text.partition("```json\n")[2].partition("```")[0])["hooks"]
    calls = {event: hooks[event][0]["hooks"][0]["args"] for event in hooks}
    script = "${CLAUDE_PROJECT_DIR}/claude_code_hook.py"
    assert calls == {"UserPromptSubmit": [script, "before"], "Stop": [script, "after"]}
