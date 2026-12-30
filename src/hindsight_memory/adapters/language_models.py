"""Claude behind the `LanguageModel` contract."""

import json
import os
import shutil
import subprocess
import tempfile
from dataclasses import replace
from typing import Final

import anthropic
from anthropic.types import OutputConfigParam
from pydantic import BaseModel

from hindsight_memory.adapters.replies import ask_until_valid, warn_about_temperature
from hindsight_memory.core.checks import checked, require_text
from hindsight_memory.core.config import MODEL_MAX_TOKENS, MODEL_RETRIES, MODEL_TIMEOUT_S
from hindsight_memory.core.contracts import Prompt
from hindsight_memory.core.errors import ModelResponseError, ModelUnavailableError

__all__ = ["ClaudeCodeLanguageModel", "ClaudeLanguageModel"]


# With one of these set, Claude Code would bill the API instead of using the subscription it is signed in to.
_API_CREDENTIALS: Final = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL")
# What the next request would run into as well. The SDK has already retried.
_UNREACHABLE: Final = (
    anthropic.APIConnectionError,
    anthropic.AuthenticationError,
    anthropic.InternalServerError,
    anthropic.PermissionDeniedError,
    anthropic.RateLimitError,
)
_TOO_LONG: Final = "prompt is too long"  # how Claude Code begins its report of a request that no retry can save
_SHOWN_CHARACTERS: Final = 200  # [ours] of a failed answer, in the error
_JSON_REQUEST: Final = "Answer with one JSON object that fits this JSON schema, and nothing else:"


@checked
class ClaudeLanguageModel:
    """Calls the Claude API. Needs credentials."""

    def __init__(self, model_name: str, client: anthropic.Anthropic | None = None) -> None:
        """Create a model.

        Args:
            model_name: The model to ask.
            client: A ready client. It brings its own timeout and retries.

        """
        self._model_name = require_text("model_name", model_name)
        self._has_warned = False
        self._client = client or anthropic.Anthropic(timeout=MODEL_TIMEOUT_S, max_retries=MODEL_RETRIES)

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

        shape: OutputConfigParam = {"format": {"type": "json_schema", "schema": anthropic.transform_schema(schema)}}
        return ask_until_valid(lambda: self._ask(prompt, shape), schema)

    def _ask(self, prompt: Prompt, output_config: OutputConfigParam | None = None) -> str:
        """Send one request and return the text of a complete answer."""
        self._has_warned = warn_about_temperature(prompt, self._model_name, self._has_warned)
        try:
            reply = self._client.messages.create(
                model=self._model_name,
                max_tokens=MODEL_MAX_TOKENS,
                system=prompt.system or anthropic.omit,
                messages=[{"role": "user", "content": prompt.user}],
                output_config=output_config or anthropic.omit,
            )
        except anthropic.APITimeoutError as error:  # a slow answer says nothing about the next request
            raise ModelResponseError(f"{self._model_name} did not answer in time") from error
        except (*_UNREACHABLE, TypeError) as error:  # without credentials the SDK raises a TypeError
            raise ModelUnavailableError(f"{self._model_name} cannot be reached: {error}") from error
        except anthropic.AnthropicError as error:
            raise ModelResponseError(f"the request to {self._model_name} failed: {error}") from error
        if reply.stop_reason == "schema_enforcement_failed":
            return ""  # what was written does not fit the schema, so it is asked for again
        text = "".join(block.text for block in reply.content if block.type == "text")
        if reply.stop_reason != "end_turn" or not text.strip():
            raise ModelResponseError(f"{self._model_name} gave no complete answer, stop reason {reply.stop_reason}")
        return text


@checked
class ClaudeCodeLanguageModel:
    """Asks the local `claude` command with the sign-in of whoever runs it. For personal research only.

    A product, a service or a request for somebody else needs the API: https://code.claude.com/docs/en/legal-and-compliance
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
        command = shutil.which("claude")
        if command is None:
            raise ModelUnavailableError("the `claude` command is not installed")
        self._has_warned = warn_about_temperature(prompt, self._model_name, self._has_warned)
        options = ["--model", self._model_name, "--system-prompt", prompt.system, "--output-format", "json"]
        options += ["--tools", "", "--setting-sources", "", "--strict-mcp-config"]
        options += ["--no-session-persistence", "--disable-slash-commands"]
        environment = {name: value for name, value in os.environ.items() if name not in _API_CREDENTIALS}
        # Otherwise Claude Code opens every file that a conversation names as @path, and sends its content.
        environment["CLAUDE_CODE_DISABLE_ATTACHMENTS"] = "1"
        try:
            with tempfile.TemporaryDirectory() as folder:  # so that no project instructions are read
                done = subprocess.run(
                    [command, "-p", *options],
                    input=prompt.user,
                    capture_output=True,
                    text=True,
                    timeout=MODEL_TIMEOUT_S,
                    cwd=folder,
                    env=environment,
                    check=False,
                )
            reply = json.loads(done.stdout)
            text = str(reply["result"])
        except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError) as error:
            raise ModelResponseError(f"Claude Code did not answer: {type(error).__name__}") from error
        stop_reason = reply.get("stop_reason")
        if done.returncode or reply.get("is_error"):
            if text.casefold().startswith(_TOO_LONG):
                raise ModelResponseError(f"Claude Code refused the request: {text[:_SHOWN_CHARACTERS]}")
            # not signed in, no connection or a used up plan
            raise ModelUnavailableError(f"Claude Code cannot answer: {text[:_SHOWN_CHARACTERS]}")
        if stop_reason != "end_turn" or not text.strip():
            raise ModelResponseError(
                f"Claude Code gave no complete answer, stop reason {stop_reason}: {text[:_SHOWN_CHARACTERS]}"
            )
        return text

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
        request = f"{prompt.user}\n\n{_JSON_REQUEST}\n{json.dumps(schema.model_json_schema())}"

        def ask() -> str:
            text = self.write_text(replace(prompt, user=request))
            return text[text.find("{") : text.rfind("}") + 1]

        return ask_until_valid(ask, schema)
