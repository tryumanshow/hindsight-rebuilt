"""Chooses how a named model is reached."""

from collections.abc import Callable, Mapping
from types import MappingProxyType
from typing import Final

from hindsight_memory.adapters.language_models import ClaudeCodeLanguageModel, ClaudeLanguageModel
from hindsight_memory.adapters.openai_models import CodexLanguageModel, OpenAILanguageModel
from hindsight_memory.core.checks import checked, require_text
from hindsight_memory.core.contracts import LanguageModel
from hindsight_memory.core.errors import InvalidArgumentError

__all__ = ["CLAUDE_WAYS", "GPT_WAYS", "open_model"]


type _Ways = Mapping[str, Callable[[str], LanguageModel]]

# The first of each is the API of the model's maker. The second asks a local command, signed in as whoever runs it.
CLAUDE_WAYS: Final[_Ways] = MappingProxyType({"anthropic": ClaudeLanguageModel, "claude-code": ClaudeCodeLanguageModel})
GPT_WAYS: Final[_Ways] = MappingProxyType({"openai": OpenAILanguageModel, "codex": CodexLanguageModel})


@checked
def open_model(model_name: str, via: str | None = None) -> LanguageModel:
    """Open a Claude or GPT model.

    Args:
        model_name: The model. One whose name begins with `gpt-` is a GPT model.
        via: `anthropic` or `claude-code` for Claude, `openai` or `codex` for GPT. The API when left out. The local
            commands are for personal research only, never in a product.

    Returns:
        The model.

    Raises:
        InvalidArgumentError: The name is blank, or the model cannot be reached that way.

    """
    ways = GPT_WAYS if require_text("model_name", model_name).startswith("gpt-") else CLAUDE_WAYS
    via = via or next(iter(ways))
    if via not in ways:
        raise InvalidArgumentError(f"via must be one of {', '.join(ways)} for {model_name}, not {via}")
    return ways[via](model_name)
