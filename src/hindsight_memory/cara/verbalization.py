"""Puts a numeric profile into words for the system message (§5.3, Eq. 23)."""

from typing import Final

from hindsight_memory.core.checks import checked
from hindsight_memory.core.config import HIGH_BIAS_FROM, LOW_BIAS_BELOW
from hindsight_memory.core.profile import BankProfile, Disposition

__all__ = ["describe_disposition", "reflection_system_message"]


_SKEPTICISM: Final = (
    "You are generally trusting: you accept what you are told and are willing to explore new ideas.",
    "You lean towards trusting what you are told, and question it only when it is plainly inconsistent.",
    "You weigh claims evenly, neither trusting nor doubting them by default.",
    "You are somewhat skeptical: you ask what supports a claim before you rely on it.",
    "You are highly skeptical: you examine the quality of the evidence and are cautious about unsupported claims.",
)
_LITERALISM: Final = (
    "You interpret language flexibly: you read between the lines, infer the goal behind the words and use abstraction.",
    "You interpret language rather flexibly: you lean towards the implied meaning and use the wording as a guide.",
    "You give the wording and the implied meaning equal weight.",
    "You lean towards a literal reading, and infer little that is not said.",
    "You interpret language very literally: you keep to the exact wording and to explicit instructions.",
)
_EMPATHY: Final = (
    "You are detached: you are blunt and direct, and put the task before how people take it.",
    "You put the task first and say things plainly, but notice how people take it.",
    "You give the task and people's feelings equal weight.",
    "You are empathetic: you take care over how people feel and word things supportively.",
    (
        "You are highly empathetic: you consider the emotional context and the impact on people, and use supportive, "
        "face-saving language."
    ),
)
_LOW_BIAS: Final = "Emphasize objectivity: reason from the facts, and let these traits show little."
_MIDDLE_BIAS: Final = "Balance neutral facts with these traits when you form an opinion."
_HIGH_BIAS: Final = "Let these traits strongly shape your opinions, and state them in strong, opinionated language."


@checked
def describe_disposition(disposition: Disposition) -> str:
    """Describe how the agent reasons and communicates.

    Args:
        disposition: The behavioral profile.

    Returns:
        Sentences for each trait and for how strongly to follow them.

    """
    traits = [
        _SKEPTICISM[disposition.skepticism - 1],
        _LITERALISM[disposition.literalism - 1],
        _EMPATHY[disposition.empathy - 1],
    ]
    strength = disposition.bias_strength
    if strength < LOW_BIAS_BELOW:
        influence = _LOW_BIAS
    elif strength < HIGH_BIAS_FROM:
        influence = _MIDDLE_BIAS
    else:
        influence = _HIGH_BIAS
    return "\n".join([*traits, f"Influence of these traits, from 0 to 1: {strength:.2f}. {influence}"])


@checked
def reflection_system_message(profile: BankProfile) -> str:
    """Write the system message of reflect: name, background and disposition.

    Args:
        profile: The bank's profile.

    Returns:
        The message.

    """
    parts = [f"Your name is {profile.name}."]
    if profile.background:
        parts.append(f"Your background:\n{profile.background}")
    parts.append(f"How you reason and communicate:\n{describe_disposition(profile.disposition)}")
    return "\n\n".join(parts)
