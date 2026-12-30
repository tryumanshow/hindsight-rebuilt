"""The GPT adapters against a local server and a stand-in for the `codex` command."""

import json
import socket
from collections.abc import Callable, Iterator
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from typing import Any

import openai
import pytest

from hindsight_memory.adapters.openai_models import CodexLanguageModel, OpenAILanguageModel
from hindsight_memory.adapters.replies import strict_schema
from hindsight_memory.core.contracts import Prompt
from hindsight_memory.core.errors import ModelResponseError, ModelUnavailableError
from hindsight_memory.official.prompting.schemas import Verdict
from hindsight_memory.prompting.schemas import FactExtractionResponse, ObservationExtractionResponse

PROMPT = Prompt("Be brief.", "Is it right?")
VERDICT = json.dumps({"is_correct": True, "explanation": "it is"})
WRAPPED = json.dumps({"observations": [{"observation": json.dumps({"observation": "photography"})}]})


def completion(text: str | None, finish_reason: str = "stop", refusal: str | None = None) -> tuple[int, dict[str, Any]]:
    message = {"role": "assistant", "content": text, "refusal": refusal}
    choice = {"index": 0, "finish_reason": finish_reason, "message": message}
    return 200, {"id": "c", "object": "chat.completion", "created": 0, "model": "gpt", "choices": [choice]}


def failure(status: int, param: str | None = None) -> tuple[int, dict[str, Any]]:
    return status, {"error": {"message": "no", "type": "invalid_request_error", "param": param, "code": None}}


class Api:
    """Answers chat requests from a list of (status, body) and keeps the requests."""

    def __init__(self) -> None:
        self.replies: list[tuple[int, dict[str, Any]]] = []
        self.requests: list[dict[str, Any]] = []
        self.url = ""

    def model(self) -> OpenAILanguageModel:
        return OpenAILanguageModel("gpt-x", openai.OpenAI(api_key="none", base_url=self.url, max_retries=0))


@pytest.fixture
def api() -> Iterator[Api]:
    """Serve an `Api`."""
    served = Api()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            served.requests.append(json.loads(self.rfile.read(int(self.headers["content-length"]))))
            status, body = served.replies.pop(0)
            answer = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("content-type", "application/json")
            self.send_header("retry-after-ms", "1")
            self.send_header("content-length", str(len(answer)))
            self.end_headers()
            self.wfile.write(answer)

        def log_message(self, *_: object) -> None:
            """Stay quiet."""

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    served.url = f"http://127.0.0.1:{server.server_port}"
    Thread(target=server.serve_forever, daemon=True).start()
    yield served
    server.shutdown()
    server.server_close()


def test_text_is_asked_for_with_the_temperature(api: Api) -> None:
    api.replies = [completion("Yes.")]
    assert api.model().write_text(replace(PROMPT, temperature=0.0)) == "Yes."
    (request,) = api.requests
    assert [message["content"] for message in request["messages"]] == ["Be brief.", "Is it right?"]
    assert request["temperature"] == 0.0


def test_a_model_without_temperature_is_asked_again_without_it(api: Api, caplog: pytest.LogCaptureFixture) -> None:
    api.replies = [failure(400, "temperature"), completion("Yes."), completion("No.")]
    model = api.model()
    assert [model.write_text(replace(PROMPT, temperature=0.0)) for _ in range(2)] == ["Yes.", "No."]
    assert ["temperature" in request for request in api.requests] == [True, False, False]
    assert [record.message for record in caplog.records] == ["gpt-x takes no temperature: 0.0 is not sent"]


def test_prod_validation_an_answer_outside_the_schema_is_asked_for_again(api: Api) -> None:
    api.replies = [completion("{}"), completion("not json"), completion(VERDICT)]
    assert api.model().write_structured(PROMPT, Verdict).is_correct
    assert api.requests[0]["response_format"]["json_schema"]["strict"]


def test_prod_wrapped_reply_is_opened(api: Api, install: Callable[..., None]) -> None:
    api.replies = [completion(WRAPPED)]
    install(WRAPPED)
    for model in (api.model(), CodexLanguageModel("gpt-x")):
        answer = model.write_structured(PROMPT, ObservationExtractionResponse)
        assert [each.observation for each in answer.observations] == ["photography"]


@pytest.mark.parametrize("reply", [completion("Ye", "length"), completion(""), completion(None, refusal="I will not")])
def test_an_incomplete_text_is_an_error(api: Api, reply: tuple[int, dict[str, Any]]) -> None:
    api.replies = [reply]
    with pytest.raises(ModelResponseError) as caught:
        api.model().write_text(PROMPT)
    assert not isinstance(caught.value, ModelUnavailableError)


@pytest.mark.parametrize(("status", "is_unavailable"), [(400, False), (401, True), (429, True), (500, True)])
def test_a_failure_tells_whether_the_next_request_would_fail(api: Api, status: int, is_unavailable: bool) -> None:
    api.replies = [failure(status)]
    with pytest.raises(ModelResponseError) as caught:
        api.model().write_text(PROMPT)
    assert isinstance(caught.value, ModelUnavailableError) == is_unavailable


def test_prod_retry_a_passing_failure_is_ridden_out(api: Api, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "none")
    monkeypatch.setenv("OPENAI_BASE_URL", api.url)
    api.replies = [failure(429), failure(500), completion("Yes.")]
    assert OpenAILanguageModel("gpt-x").write_text(PROMPT) == "Yes."


def test_without_credentials_the_model_is_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(ModelUnavailableError):
        OpenAILanguageModel("gpt-x").write_text(PROMPT)


def test_prod_timeout_a_slow_answer_leaves_the_model_available() -> None:
    with socket.create_server(("127.0.0.1", 0)) as silent:
        url = f"http://127.0.0.1:{silent.getsockname()[1]}"
        client = openai.OpenAI(api_key="none", base_url=url, timeout=0.2, max_retries=0)
        with pytest.raises(ModelResponseError, match="in time") as caught:
            OpenAILanguageModel("gpt-x", client).write_text(PROMPT)
    assert not isinstance(caught.value, ModelUnavailableError)


def test_a_strict_schema_requires_every_field_and_allows_no_other() -> None:
    schema = strict_schema(FactExtractionResponse)
    objects = [schema, *(each for each in schema["$defs"].values() if "properties" in each)]
    assert len(objects) == 4
    for each in objects:
        assert (each["required"], each["additionalProperties"]) == (list(each["properties"]), False)
    assert "default" not in json.dumps(schema)
    assert schema["$defs"]["ExtractedEntity"]["properties"]["entity_type"] == {"$ref": "#/$defs/EntityType"}


@pytest.fixture
def install(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[..., None]:
    """Put a `codex` on the path that answers with a text and keeps what it was given."""

    def write(answered: str, status: int = 0, reported: str = "") -> None:
        (tmp_path / "answered").write_text(answered, encoding="utf-8")
        (tmp_path / "reported").write_text(reported, encoding="utf-8")
        lines = [
            "#!/bin/sh",
            f"cat > {tmp_path}/stdin",
            f'echo "$OPENAI_API_KEY$CODEX_API_KEY|$*" > {tmp_path}/given',
            'while [ $# -gt 1 ]; do [ "$1" = --output-last-message ] && answer=$2; shift; done',
            f'cat {tmp_path}/answered > "$answer"',
            f"cat {tmp_path}/reported >&2",
            f"exit {status}",
            "",
        ]
        (tmp_path / "codex").write_text("\n".join(lines), encoding="utf-8")
        (tmp_path / "codex").chmod(0o755)
        monkeypatch.setenv("PATH", str(tmp_path), prepend=":")
        monkeypatch.setenv("OPENAI_API_KEY", "a-key")
        monkeypatch.setenv("CODEX_API_KEY", "a-key")

    return write


def test_codex_gets_the_prompt_but_no_key_and_no_tools(install: Callable[..., None], tmp_path: Path) -> None:
    install("Yes.")
    assert CodexLanguageModel("gpt-x").write_text(PROMPT) == "Yes."
    assert (tmp_path / "stdin").read_text(encoding="utf-8") == "Be brief.\n\nIs it right?"
    given = (tmp_path / "given").read_text(encoding="utf-8")
    assert given.startswith("|exec --sandbox read-only ")
    assert "--disable shell_tool" in given
    assert "--disable view_image" in given  # it reads image files from the disk


def test_codex_answers_with_a_schema(install: Callable[..., None], tmp_path: Path) -> None:
    install(VERDICT)
    assert CodexLanguageModel("gpt-x").write_structured(PROMPT, Verdict).is_correct
    assert "--output-schema" in (tmp_path / "given").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("answered", "status", "reported", "is_unavailable"),
    [
        ("", 0, "", False),
        ("", 1, "ran out of room in the model's context window", False),
        ("", 1, "you have hit your usage limit", True),
    ],
)
def test_a_failing_codex_is_a_model_error(
    install: Callable[..., None], answered: str, status: int, reported: str, is_unavailable: bool
) -> None:
    install(answered, status, reported)
    with pytest.raises(ModelResponseError) as caught:
        CodexLanguageModel("gpt-x").write_text(PROMPT)
    assert isinstance(caught.value, ModelUnavailableError) == is_unavailable


def test_a_missing_codex_is_a_model_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", "")
    with pytest.raises(ModelUnavailableError, match="not installed"):
        CodexLanguageModel("gpt-x").write_text(PROMPT)
