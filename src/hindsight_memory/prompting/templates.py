"""Fills the blanks of a prompt."""

import re

from hindsight_memory.core.checks import checked

__all__ = ["fill_template"]


@checked
def fill_template(template: str, **parts: str) -> str:
    """Put texts into the `{name}` blanks of a template.

    Unlike `str.format`, braces that are no blank stay as they are, and braces inside the texts are never read.

    Args:
        template: The template.
        **parts: The text for each blank.

    Returns:
        The filled template.

    """
    return re.sub(r"\{(\w+)\}", lambda blank: parts.get(blank[1], blank[0]), template)
