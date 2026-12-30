"""Merges a background in one request, as the authors' code does."""

import logging
from typing import Final

from hindsight_memory.core.checks import checked, require_text
from hindsight_memory.core.contracts import LanguageModel
from hindsight_memory.core.errors import ModelResponseError, ModelUnavailableError
from hindsight_memory.official.prompting.prompts import background_merge_prompt

__all__ = ["merge_background"]

logger = logging.getLogger(__name__)

# [official] hindsight-api/hindsight_api/engine/retain/bank_utils.py@fcea8af
_NOTHING: Final = frozenset(["", "(empty)", "none", "n/a"])


@checked
def merge_background(model: LanguageModel, background: str, snippet: str) -> str:
    """Merge a snippet into a background. What the model cannot do is replaced by the plain text of both.

    Args:
        model: Merges.
        background: The background as it stands, perhaps empty.
        snippet: What the caller said about the agent.

    Returns:
        The new background.

    Raises:
        InvalidArgumentError: The snippet is blank.

    """
    require_text("snippet", snippet)
    try:
        merged = model.write_text(background_merge_prompt(background, snippet)).strip()
    except ModelUnavailableError:
        raise
    except ModelResponseError:
        logger.exception("the model could not merge a background")
        return f"{background} {snippet}".strip()
    return snippet if merged.lower() in _NOTHING else merged
