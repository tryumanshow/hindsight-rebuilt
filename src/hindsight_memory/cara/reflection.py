"""Answers from recalled facts and a behavioral profile (§5.4, §6.1, Eq. 34)."""

from collections.abc import Sequence
from typing import Final

from hindsight_memory.cara.verbalization import reflection_system_message
from hindsight_memory.core.checks import checked
from hindsight_memory.core.contracts import LanguageModel, Prompt
from hindsight_memory.core.errors import ModelResponseError
from hindsight_memory.core.profile import BankProfile
from hindsight_memory.core.records import Network, RankedFact
from hindsight_memory.prompting.prompts import format_facts

__all__ = ["answer_query", "reflection_prompt"]


# [official] hindsight-api/hindsight_api/engine/search/think_utils.py@fcea8af
_ANSWER_STYLE: Final = (
    "You are a person with your own thoughts, experiences, opinions, and disposition. When asked a question, respond "
    "naturally like a human would - share what you genuinely think based on what you know and have experienced. "
    "Respond in plain text without markdown formatting."
)
# [ours] The paper does not say who "I" is, and models then answer as if the asker's life were their own.
_WHO_IS_WHO: Final = (
    'In your memories "I" is you, and "the user" is somebody you talked with. In the question "I" is the person who '
    'asks, not you. Unless the question says otherwise, that person is the user: call them "you", and never tell what '
    "they did, own or felt as your own."
)
_SECTIONS: Final = (
    ("MY IDENTITY & EXPERIENCES", Network.EXPERIENCE),
    ("WHAT I KNOW ABOUT THE WORLD", Network.WORLD),
    ("WHAT I HAVE OBSERVED ABOUT PEOPLE AND THINGS", Network.OBSERVATION),
    ("MY EXISTING OPINIONS & BELIEFS", Network.OPINION),
)

# [ours] The authors' scoring script hands over the conversations inside one JSON value, without a title.
_TRANSCRIPTS_TITLE: Final = "THE CONVERSATIONS THIS COMES FROM, WORD FOR WORD"


@checked
def reflection_prompt(
    profile: BankProfile, query: str, facts: Sequence[RankedFact], transcripts: Sequence[str] = ()
) -> Prompt:
    """Lay out what the agent knows, separately for facts, experiences, opinions and observations.

    Args:
        profile: Who is answering.
        query: The question.
        facts: The recalled facts.
        transcripts: Conversations the facts were taken from, to read beside them.

    Returns:
        The prompt.

    """
    known = [ranked.fact for ranked in facts]
    sections = [
        f"{title}:\n{format_facts([fact for fact in known if fact.network is network])}" for title, network in _SECTIONS
    ]
    if transcripts:
        sections.append("\n\n".join([f"{_TRANSCRIPTS_TITLE}:", *transcripts]))
    system = f"{_ANSWER_STYLE}\n\n{_WHO_IS_WHO}\n\n{reflection_system_message(profile)}"
    memories = "\n\n".join(sections)
    return Prompt(system, f"Here's what I know and have experienced:\n\n{memories}\n\nQUESTION: {query}")


@checked
def answer_query(
    model: LanguageModel,
    profile: BankProfile,
    query: str,
    facts: Sequence[RankedFact],
    transcripts: Sequence[str] = (),
) -> str:
    """Answer a question in the character of the profile.

    Args:
        model: Writes the answer.
        profile: Who is answering.
        query: The question.
        facts: The recalled facts.
        transcripts: Conversations the facts were taken from, to read beside them.

    Returns:
        The answer.

    """
    answer = model.write_text(reflection_prompt(profile, query, facts, transcripts)).strip()
    if not answer:
        raise ModelResponseError("the model returned an empty answer")
    return answer
