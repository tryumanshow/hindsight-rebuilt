"""Keeps one coherent background per bank (§5.6, Eq. 27)."""

from hindsight_memory.core.checks import checked, require_text
from hindsight_memory.core.contracts import LanguageModel
from hindsight_memory.core.errors import ModelResponseError
from hindsight_memory.prompting.prompts import background_merge_prompt, first_person_prompt

__all__ = ["merge_background"]


@checked
def merge_background(model: LanguageModel, background: str, snippet: str) -> str:
    """Rewrite a snippet in the first person and merge it into a background.

    Args:
        model: Rewrites and merges.
        background: The background as it stands, perhaps empty.
        snippet: What the caller said about the agent.

    Returns:
        The new background. New information wins over what it contradicts.

    Raises:
        InvalidArgumentError: The snippet is blank.

    """
    require_text("snippet", snippet)
    rewritten = model.write_text(first_person_prompt(snippet)).strip()
    if not rewritten:
        raise ModelResponseError("the model returned an empty background")
    merged = model.write_text(background_merge_prompt(background, rewritten))
    if not merged.strip():
        raise ModelResponseError("the model returned an empty background")
    return merged.strip()
