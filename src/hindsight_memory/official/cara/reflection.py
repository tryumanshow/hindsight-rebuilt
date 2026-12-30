"""Answers from recalled facts the way the authors' code does."""

from collections.abc import Sequence
from typing import Final

from hindsight_memory.core.checks import checked
from hindsight_memory.core.contracts import LanguageModel, Prompt
from hindsight_memory.core.errors import ModelResponseError
from hindsight_memory.core.profile import BankProfile, Disposition
from hindsight_memory.core.records import Network, RankedFact
from hindsight_memory.official.prompting.prompts import format_facts
from hindsight_memory.official.prompting.texts import REFLECTION
from hindsight_memory.prompting.templates import fill_template

__all__ = ["answer_query", "reflection_prompt"]

# [official] hindsight-api/hindsight_api/engine/search/think_utils.py@fcea8af
_LEVELS: Final = (
    "very low",
    "low",
    "moderate",
    "high",
    "very high",
)
_SKEPTICISM: Final = (
    "You are very trusting and tend to take information at face value.",
    "You tend to trust information but may question obvious inconsistencies.",
    "You have a balanced approach to information, neither too trusting nor too skeptical.",
    "You are somewhat skeptical and often question the reliability of information.",
    "You are highly skeptical and critically examine all information for accuracy and hidden motives.",
)
_LITERALISM: Final = (
    "You interpret information very flexibly, reading between the lines and inferring intent.",
    "You tend to consider context and implied meaning alongside literal statements.",
    "You balance literal interpretation with contextual understanding.",
    "You prefer to interpret information more literally and precisely.",
    "You interpret information very literally and focus on exact wording and commitments.",
)
_EMPATHY: Final = (
    "You focus primarily on facts and data, setting aside emotional context.",
    "You consider facts first but acknowledge emotional factors exist.",
    "You balance factual analysis with emotional understanding.",
    "You give significant weight to emotional context and human factors.",
    "You strongly consider the emotional state and circumstances of others when forming memories.",
)
_HIGH_FROM: Final = 4  # [official] the same file
_LOW_TO: Final = 2


@checked
def reflection_prompt(profile: BankProfile, query: str, facts: Sequence[RankedFact]) -> Prompt:
    """Lay out facts, experiences and opinions, then the name, disposition and background.

    Args:
        profile: Who is answering.
        query: The question.
        facts: The recalled facts.

    Returns:
        The prompt.

    """
    known = [ranked.fact for ranked in facts]
    sections = {
        name: format_facts([fact for fact in known if fact.network is network])
        for name, network in (
            ("experiences", Network.EXPERIENCE),
            ("world", Network.WORLD),
            ("opinions", Network.OPINION),
        )
    }
    background = f"\n\nYour background:\n{profile.background}\n" if profile.background else ""
    description = f"\n\nYour name: {profile.name}\n{_describe_traits(profile.disposition)}{background}"
    return Prompt(
        _system_message(profile.disposition),
        fill_template(REFLECTION, profile=description, query=query, **sections),
    )


@checked
def answer_query(model: LanguageModel, profile: BankProfile, query: str, facts: Sequence[RankedFact]) -> str:
    """Answer a question in the character of the profile.

    Args:
        model: Writes the answer.
        profile: Who is answering.
        query: The question.
        facts: The recalled facts.

    Returns:
        The answer.

    """
    answer = model.write_text(reflection_prompt(profile, query, facts)).strip()
    if not answer:
        raise ModelResponseError("the model returned an empty answer")
    return answer


def _describe_traits(disposition: Disposition) -> str:
    """Describe the three traits. The official code has no bias strength."""
    traits = (
        ("Skepticism", disposition.skepticism, _SKEPTICISM),
        ("Literalism", disposition.literalism, _LITERALISM),
        ("Empathy", disposition.empathy, _EMPATHY),
    )
    lines = [f"- {name} ({_LEVELS[level - 1]}): {texts[level - 1]}" for name, level, texts in traits]
    return "\n".join(["Your disposition traits:", *lines])


def _system_message(disposition: Disposition) -> str:
    """Tell how to answer. Only traits off the middle add an instruction."""
    wordings = (
        (
            disposition.skepticism,
            "Be skeptical of claims and look for potential issues or inconsistencies.",
            "Trust the information provided and take statements at face value.",
        ),
        (
            disposition.literalism,
            "Interpret information literally and focus on exact commitments and wording.",
            "Read between the lines and consider implied meaning and context.",
        ),
        (
            disposition.empathy,
            "Consider the emotional state and circumstances behind the information.",
            "Focus on facts and outcomes rather than emotional context.",
        ),
    )
    instructions = [
        high if level >= _HIGH_FROM else low for level, high, low in wordings if not _LOW_TO < level < _HIGH_FROM
    ]
    traits = " ".join(instructions) or "Balance your disposition traits when interpreting information."
    return (
        "You are a person with your own thoughts, experiences, opinions, and disposition. When asked a question, "
        "respond naturally like a human would - share what you genuinely think based on what you know and have "
        f"experienced. {traits} Be direct, express your views confidently, and use 'I think', 'I believe', "
        "'in my view', etc. Respond in plain text without markdown formatting."
    )
