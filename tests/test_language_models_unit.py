"""The Claude adapters against a local server and a stand-in for the `claude` command."""

import json
import socket
from collections.abc import Callable, Iterator
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from typing import Any

import anthropic
import pytest

from hindsight_memory.adapters.language_models import ClaudeCodeLanguageModel, ClaudeLanguageModel
from hindsight_memory.core.contracts import Prompt
from hindsight_memory.core.errors import ModelResponseError, ModelUnavailableError
from hindsight_memory.official.prompting.schemas import Verdict
from hindsight_memory.prompting.schemas import ObservationExtractionResponse

PROMPT = Prompt("Be brief.", "Is it right?")
VERDICT = '{"is_correct": true, "explanation": "it is"}'


class Api:
    """Answers message requests from a list of (text, stop reason) and keeps the requests."""

    def __init__(self) -> None:
        self.replies: list[tuple[str, str]] = []
        self.requests: list[dict[str, Any]] = []
        self.failures: list[int] = []

    def reply(self, body: bytes) -> bytes:
        self.requests.append(json.loads(body))
        text, stop_reason = self.replies.pop(0)
        message = {"id": "m", "type": "message", "role": "assistant", "model": "claude", "stop_reason": stop_reason}
        usage = {"input_tokens": 1, "output_tokens": 1}
        return json.dumps(message | {"usage": usage, "content": [{"type": "text", "text": text}]}).encode()


@pytest.fixture
def api() -> Iterator[Api]:
    """Serve an `Api` and point a client at it."""
    served = Api()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            body = self.rfile.read(int(self.headers["content-length"]))
            if served.failures:
                self.send_response(served.failures.pop(0))
                self.send_header("retry-after-ms", "1")
                self.send_header("content-length", "0")
                self.end_headers()
                return
            answer = served.reply(body)
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(answer)))
            self.end_headers()
            self.wfile.write(answer)

        def log_message(self, *_: object) -> None:
            """Stay quiet."""

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    served.url = f"http://127.0.0.1:{server.server_port}"  # type: ignore[attr-defined]
    Thread(target=server.serve_forever, daemon=True).start()
    served.model = ClaudeLanguageModel(  # type: ignore[attr-defined]
        "claude",
        anthropic.Anthropic(api_key="none", base_url=served.url, max_retries=0),  # type: ignore[attr-defined]
    )
    yield served
    server.shutdown()
    server.server_close()


@pytest.fixture
def default_model(api: Any, monkeypatch: pytest.MonkeyPatch) -> ClaudeLanguageModel:
    """Make a model with the client that a user gets."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "none")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", api.url)
    return ClaudeLanguageModel("claude")


@pytest.mark.parametrize("status", [429, 500, 529])
def test_prod_retry_a_passing_failure_is_ridden_out(api: Any, default_model: ClaudeLanguageModel, status: int) -> None:
    api.failures, api.replies = [status] * 2, [("Yes.", "end_turn")]
    assert default_model.write_text(PROMPT) == "Yes."


def test_prod_retry_a_lasting_failure_is_not_repeated(api: Any, default_model: ClaudeLanguageModel) -> None:
    api.failures, api.replies = [400], [("Yes.", "end_turn")]
    with pytest.raises(ModelResponseError):
        default_model.write_text(PROMPT)
    assert not api.requests


def test_text_is_asked_for_without_a_temperature(api: Any) -> None:
    api.replies = [("Yes.", "end_turn")]
    assert api.model.write_text(PROMPT) == "Yes."
    (request,) = api.requests
    assert (request["system"], request["messages"][0]["content"]) == ("Be brief.", "Is it right?")
    assert "temperature" not in request


def test_a_temperature_that_is_not_sent_is_reported_once(api: Any, caplog: pytest.LogCaptureFixture) -> None:
    api.replies = [("Yes.", "end_turn")] * 2
    for _ in api.replies[:]:
        api.model.write_text(replace(PROMPT, temperature=0.0))
    assert [record.message for record in caplog.records] == ["claude takes no temperature: 0.0 is not sent"]


@pytest.mark.parametrize("reply", [("Ye", "max_tokens"), ("", "end_turn"), ("No.", "refusal")])
def test_an_incomplete_text_is_an_error(api: Any, reply: tuple[str, str]) -> None:
    api.replies = [reply]
    with pytest.raises(ModelResponseError):
        api.model.write_text(PROMPT)


def test_prod_validation_an_answer_outside_the_schema_is_asked_for_again(api: Any) -> None:
    api.replies = [('{"is_correct"', "schema_enforcement_failed"), ("{}", "end_turn"), (VERDICT, "end_turn")]
    assert api.model.write_structured(PROMPT, Verdict).is_correct
    assert len(api.requests) == 3
    assert api.requests[0]["output_config"]["format"]["type"] == "json_schema"


def test_the_error_after_the_last_attempt_does_not_quote_the_answer(api: Any) -> None:
    api.replies = [('{"is_correct": "a secret"}', "end_turn")] * 3
    with pytest.raises(ModelResponseError) as caught:
        api.model.write_structured(PROMPT, Verdict)
    assert "secret" not in str(caught.value)


def test_a_refusal_is_not_asked_again(api: Any) -> None:
    api.replies = [("", "refusal")]
    with pytest.raises(ModelResponseError, match="refusal"):
        api.model.write_structured(PROMPT, Verdict)


def test_an_unreachable_api_is_a_model_error() -> None:
    client = anthropic.Anthropic(api_key="none", base_url="http://127.0.0.1:1", max_retries=0)
    with pytest.raises(ModelResponseError):
        ClaudeLanguageModel("claude", client).write_text(PROMPT)


@pytest.fixture
def install(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[[str, int], None]:
    """Put a `claude` on the path that prints a text and keeps what it was given."""

    def write(printed: str, status: int = 0) -> None:
        (tmp_path / "printed").write_text(printed, encoding="utf-8")
        lines = ["#!/bin/sh", f"cat > {tmp_path}/stdin", f'echo "$ANTHROPIC_API_KEY|$*" > {tmp_path}/given']
        lines += [f'echo "$CLAUDE_CODE_DISABLE_ATTACHMENTS" > {tmp_path}/attachments']
        script = "\n".join([*lines, f"cat {tmp_path}/printed", f"exit {status}", ""])
        (tmp_path / "claude").write_text(script, encoding="utf-8")
        (tmp_path / "claude").chmod(0o755)
        monkeypatch.setenv("PATH", str(tmp_path), prepend=":")
        monkeypatch.setenv("ANTHROPIC_API_KEY", "a-key")

    return write


def test_claude_code_gets_the_prompt_but_no_key(install: Callable[..., None], tmp_path: Path) -> None:
    install(json.dumps({"result": "Yes.", "is_error": False, "stop_reason": "end_turn"}))
    assert ClaudeCodeLanguageModel("claude").write_text(PROMPT) == "Yes."
    assert (tmp_path / "stdin").read_text(encoding="utf-8") == PROMPT.user
    given = (tmp_path / "given").read_text(encoding="utf-8")
    assert given.startswith("|-p ")
    assert "--system-prompt Be brief." in given


def test_claude_code_opens_no_file_that_a_conversation_names(
    install: Callable[..., None], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    install(json.dumps({"result": "Yes.", "stop_reason": "end_turn"}))
    monkeypatch.setenv("CLAUDE_CODE_DISABLE_ATTACHMENTS", "0")
    said = "Ann: my notes are in @/etc/hosts"
    ClaudeCodeLanguageModel("claude").write_text(Prompt("Be brief.", said))
    assert (tmp_path / "stdin").read_text(encoding="utf-8") == said  # as it is, without what the file holds
    assert (tmp_path / "attachments").read_text(encoding="utf-8").strip() == "1"


def test_claude_code_answers_with_a_schema(install: Callable[..., None]) -> None:
    install(json.dumps({"result": f"```json\n{VERDICT}\n```", "stop_reason": "end_turn"}))
    assert ClaudeCodeLanguageModel("claude").write_structured(PROMPT, Verdict).is_correct


@pytest.mark.parametrize(
    ("printed", "status"),
    [
        ("", 1),
        ("not json", 0),
        ('{"result": "limit", "is_error": true}', 0),
        ('{"result": "Ye", "stop_reason": "max_tokens"}', 0),
    ],
)
def test_a_failing_claude_code_is_a_model_error(install: Callable[..., None], printed: str, status: int) -> None:
    install(printed, status)
    with pytest.raises(ModelResponseError):
        ClaudeCodeLanguageModel("claude").write_text(PROMPT)


def test_a_missing_claude_code_is_a_model_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", "")
    with pytest.raises(ModelResponseError, match="not installed"):
        ClaudeCodeLanguageModel("claude").write_text(PROMPT)


def test_what_only_this_request_met_leaves_the_model_available(install: Callable[..., None]) -> None:
    install('{"result": "Prompt is too long", "is_error": true}', 1)
    with pytest.raises(ModelResponseError) as refused:
        ClaudeCodeLanguageModel("claude").write_text(PROMPT)
    assert not isinstance(refused.value, ModelUnavailableError)


def test_an_answer_may_begin_like_a_refusal(install: Callable[..., None]) -> None:
    said = "Prompt is too long, they told Alice."
    install(json.dumps({"result": said, "is_error": False, "stop_reason": "end_turn"}), 0)
    assert ClaudeCodeLanguageModel("claude").write_text(PROMPT) == said


def test_prod_timeout_a_slow_answer_leaves_the_model_available() -> None:
    with socket.create_server(("127.0.0.1", 0)) as silent:
        url = f"http://127.0.0.1:{silent.getsockname()[1]}"
        client = anthropic.Anthropic(api_key="a-key", base_url=url, timeout=0.2, max_retries=0)
        with pytest.raises(ModelResponseError) as refused:
            ClaudeLanguageModel("claude", client).write_text(PROMPT)
    assert not isinstance(refused.value, ModelUnavailableError)


@pytest.mark.parametrize("wrapped", [json.dumps({"observation": "photography"}), '{"observation": "photography"} '])
def test_prod_wrapped_reply_is_opened(api: Any, install: Callable[..., None], wrapped: str) -> None:
    once_more = json.dumps({"observations": [{"observation": wrapped}, {"observation": "{braces} are text"}]})
    api.replies = [(once_more, "end_turn")]
    install(json.dumps({"result": once_more, "stop_reason": "end_turn"}))
    for model in (api.model, ClaudeCodeLanguageModel("claude")):
        answer = model.write_structured(PROMPT, ObservationExtractionResponse)
        assert [each.observation for each in answer.observations] == ["photography", "{braces} are text"]
