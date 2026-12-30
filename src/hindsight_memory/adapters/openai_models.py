"""GPT behind the `LanguageModel` contract."""

import json
import os
import shutil
import subprocess
import tempfile
from functools import cached_property
from pathlib import Path
from typing import Final

import openai
from openai.types.chat import ChatCompletion, ChatCompletionMessageParam
from openai.types.shared_params import ResponseFormatJSONSchema
from pydantic import BaseModel

from hindsight_memory.adapters.replies import ask_until_valid, strict_schema, warn_about_temperature
from hindsight_memory.core.checks import checked, require_text
from hindsight_memory.core.config import MODEL_MAX_TOKENS, MODEL_RETRIES, MODEL_TIMEOUT_S
from hindsight_memory.core.contracts import Prompt
from hindsight_memory.core.errors import ModelResponseError, ModelUnavailableError

__all__ = ["CodexLanguageModel", "OpenAILanguageModel"]


# With one of these set, Codex could bill the API instead of using the plan it is signed in to.
_API_CREDENTIALS: Final = ("OPENAI_API_KEY", "CODEX_API_KEY", "OPENAI_BASE_URL")
# What the next request would run into as well. The SDK has already retried.
_UNREACHABLE: Final = (
    openai.APIConnectionError,
    openai.AuthenticationError,
    openai.InternalServerError,
    openai.PermissionDeniedError,
    openai.RateLimitError,
)
_TOO_LONG: Final = "context window"  # how Codex reports a request that no retry can save
_SHOWN_CHARACTERS: Final = 200  # [ours] of a failed answer, in the error
# Codex is an agent. Here it only answers: it runs no commands, searches nothing and reads no settings of the user.
_ANSWER_ONLY: Final = (
    *("--sandbox", "read-only", "--ephemeral", "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check"),
    # Without these tools the model cannot open files of the computer that a conversation names.
    *("--disable", "shell_tool", "--disable", "view_image", "--disable", "plugins"),
    *("--config", 'web_search="disabled"', "--color", "never"),
)


@checked
class OpenAILanguageModel:
    """Calls the OpenAI API. Needs credentials."""

    def __init__(self, model_name: str, client: openai.OpenAI | None = None) -> None:
        """Create a model.

        Args:
            model_name: The model to ask.
            client: A ready client. It brings its own timeout and retries.

        """
        self._model_name = require_text("model_name", model_name)
        self._given_client = client
        self._takes_temperature = True

    def write_text(self, prompt: Prompt) -> str:
        """Answer in free text.

        Args:
            prompt: The request.

        Returns:
            The answer.

        Raises:
            ModelUnavailableError: The API cannot be reached, even after retries.
            ModelResponseError: The request was not accepted or took too long, or the answer was refused, cut off or
                empty.

        """
        return self._ask(prompt)

    def write_structured[Schema: BaseModel](self, prompt: Prompt, schema: type[Schema]) -> Schema:
        """Answer in a schema.

        Args:
            prompt: The request.
            schema: The pydantic model the answer must fit.

        Returns:
            The parsed and validated answer.

        Raises:
            ModelResponseError: No answer fit the schema.

        """
        return ask_until_valid(lambda: self._ask(prompt, schema), schema)

    @cached_property
    def _client(self) -> openai.OpenAI:
        """The client. Without credentials the SDK refuses to make one."""
        return self._given_client or openai.OpenAI(timeout=MODEL_TIMEOUT_S, max_retries=MODEL_RETRIES)

    def _ask(self, prompt: Prompt, schema: type[BaseModel] | None = None) -> str:
        """Send one request and return the text of a complete answer."""
        try:
            reply = self._send(prompt, schema)
        except openai.APITimeoutError as error:  # a slow answer says nothing about the next request
            raise ModelResponseError(f"{self._model_name} did not answer in time") from error
        except _UNREACHABLE as error:
            raise ModelUnavailableError(f"{self._model_name} cannot be reached: {error}") from error
        except openai.APIError as error:
            raise ModelResponseError(f"the request to {self._model_name} failed: {error}") from error
        except openai.OpenAIError as error:  # there are no credentials
            raise ModelUnavailableError(f"{self._model_name} cannot be asked: {error}") from error
        choice = reply.choices[0]
        text = choice.message.content or ""
        if choice.message.refusal or choice.finish_reason != "stop" or not text.strip():
            reason = "refusal" if choice.message.refusal else choice.finish_reason
            raise ModelResponseError(f"{self._model_name} gave no complete answer, stop reason {reason}")
        return text

    def _send(self, prompt: Prompt, schema: type[BaseModel] | None) -> ChatCompletion:
        """Send a request, without its temperature if the model turns out to take none."""
        messages: list[ChatCompletionMessageParam] = [{"role": "user", "content": prompt.user}]
        if prompt.system:
            messages.insert(0, {"role": "system", "content": prompt.system})
        shape: ResponseFormatJSONSchema | openai.Omit = openai.omit
        if schema:
            wanted = strict_schema(schema)
            shape = {"type": "json_schema", "json_schema": {"name": schema.__name__, "schema": wanted, "strict": True}}
        temperature = prompt.temperature if self._takes_temperature else None
        try:
            return self._client.chat.completions.create(
                model=self._model_name,
                messages=messages,
                max_completion_tokens=MODEL_MAX_TOKENS,
                temperature=openai.omit if temperature is None else temperature,
                response_format=shape,
            )
        except openai.BadRequestError as error:
            if temperature is None or error.param != "temperature":
                raise
        self._takes_temperature = False
        warn_about_temperature(prompt, self._model_name, has_warned=False)
        return self._send(prompt, schema)


@checked
class CodexLanguageModel:
    """Asks the local `codex` command with the sign-in of whoever runs it. For personal research only.

    A product, a service or a request for somebody else needs the API.
    """

    def __init__(self, model_name: str) -> None:
        """Create a model.

        Args:
            model_name: The model to ask.

        """
        self._model_name = require_text("model_name", model_name)
        self._has_warned = False

    def write_text(self, prompt: Prompt) -> str:
        """Answer in free text.

        Args:
            prompt: The request.

        Returns:
            The answer.

        Raises:
            ModelUnavailableError: The command is missing, not signed in or out of quota.
            ModelResponseError: The command timed out or answered nothing, or the prompt is too long.

        """
        return self._ask(prompt)

    def write_structured[Schema: BaseModel](self, prompt: Prompt, schema: type[Schema]) -> Schema:
        """Answer in a schema.

        Args:
            prompt: The request.
            schema: The pydantic model the answer must fit.

        Returns:
            The parsed and validated answer.

        Raises:
            ModelResponseError: No answer fit the schema.

        """
        return ask_until_valid(lambda: self._ask(prompt, schema), schema)

    def _ask(self, prompt: Prompt, schema: type[BaseModel] | None = None) -> str:
        """Run the command once and return its last message."""
        command = shutil.which("codex")
        if command is None:
            raise ModelUnavailableError("the `codex` command is not installed")
        self._has_warned = warn_about_temperature(prompt, self._model_name, self._has_warned)
        environment = {name: value for name, value in os.environ.items() if name not in _API_CREDENTIALS}
        with tempfile.TemporaryDirectory() as folder:  # so that no project instructions are read
            answer = Path(folder, "answer.txt")
            options = [*_ANSWER_ONLY, "--model", self._model_name, "--output-last-message", str(answer)]
            if schema:
                shape = Path(folder, "schema.json")
                shape.write_text(json.dumps(strict_schema(schema)), encoding="utf-8")
                options += ["--output-schema", str(shape)]
            try:
                done = subprocess.run(
                    [command, "exec", *options, "-"],
                    input="\n\n".join(filter(None, [prompt.system, prompt.user])),
                    capture_output=True,
                    text=True,
                    timeout=MODEL_TIMEOUT_S,
                    cwd=folder,
                    env=environment,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired) as error:
                raise ModelResponseError(f"Codex did not answer: {type(error).__name__}") from error
            text = answer.read_text(encoding="utf-8") if answer.exists() else ""
        if done.returncode:
            shown = done.stderr.strip()[-_SHOWN_CHARACTERS:]
            if _TOO_LONG in done.stderr.casefold():
                raise ModelResponseError(f"Codex refused the request: {shown}")
            raise ModelUnavailableError(f"Codex cannot answer: {shown}")  # not signed in, or a used up plan
        if not text.strip():
            raise ModelResponseError("Codex gave no answer")
        return text
