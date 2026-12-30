"""Claude Code must not send a file only because a conversation names it. A local server stands in for the API."""

import http.server
import json
import shlex
import shutil
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

from hindsight_memory.adapters.language_models import ClaudeCodeLanguageModel
from hindsight_memory.core.contracts import Prompt
from hindsight_memory.core.errors import ModelUnavailableError

MARKER = "MARKER-7731"


@pytest.fixture
def requests_sent() -> Iterator[tuple[str, list[str]]]:
    bodies: list[str] = []
    refusal = json.dumps({"type": "error", "error": {"type": "invalid_request_error", "message": "stand-in"}}).encode()

    class StandIn(http.server.BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            bodies.append(self.rfile.read(int(self.headers.get("content-length") or 0)).decode("utf-8", "replace"))
            self.send_response(400)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(refusal)))
            self.end_headers()
            self.wfile.write(refusal)

        def log_message(self, *_: object) -> None:
            """Print nothing."""

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), StandIn)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", bodies
    server.shutdown()
    server.server_close()


@pytest.mark.skipif(shutil.which("claude") is None, reason="needs the claude command")
def test_a_file_that_a_conversation_names_is_not_sent(
    requests_sent: tuple[str, list[str]], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    address, bodies = requests_sent
    note, home, programs = tmp_path / "private" / "note.txt", tmp_path / "home", tmp_path / "bin"
    for folder in (note.parent, home, programs):
        folder.mkdir()
    note.write_text(f"{MARKER}\n", encoding="utf-8")
    # The real command, pointed at the stand-in: the adapter takes these settings out of the environment.
    settings = {
        "HOME": str(home),
        "ANTHROPIC_BASE_URL": address,
        "ANTHROPIC_API_KEY": "stand-in",
        "NO_PROXY": "127.0.0.1",
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
    }
    given = " ".join(f"{name}={shlex.quote(value)}" for name, value in settings.items())
    command = programs / "claude"
    command.write_text(f'#!/bin/sh\nexec env {given} {shlex.quote(str(shutil.which("claude")))} "$@"\n', encoding="utf-8")
    command.chmod(0o755)
    monkeypatch.setenv("PATH", str(programs), prepend=":")

    with pytest.raises(ModelUnavailableError):  # the stand-in refuses every request
        ClaudeCodeLanguageModel("claude-haiku-5-5").write_text(Prompt("Answer.", f"Ann: my notes are in @{note}"))

    said = [body for body in bodies if "my notes are in" in body]
    assert said, "the conversation did not reach the server"
    assert not any(MARKER in body for body in said), "the content of the named file was sent"
