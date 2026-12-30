"""Builds the prompts of the authors' code."""

import json
from collections.abc import Sequence
from datetime import datetime
from typing import Final

from hindsight_memory.core.checks import checked
from hindsight_memory.core.contracts import Prompt
from hindsight_memory.core.records import Fact
from hindsight_memory.official.prompting.texts import EXTRACTION, OBSERVATION_SYSTEM, OPINION_FORMATION
from hindsight_memory.prompting import prompts
from hindsight_memory.prompting.templates import fill_template

__all__ = [
    "background_merge_prompt",
    "fact_extraction_prompt",
    "format_facts",
    "observation_prompt",
    "official_revision_prompt",
    "opinion_formation_prompt",
]


# [official] hindsight-api/hindsight_api/engine/memory_engine.py@fcea8af
_ASSESSMENT_SYSTEM: Final = "You evaluate and update opinions based on new information."
_ASSESSMENT: Final = """You are evaluating whether an existing opinion should be updated based on new \
information.

ENTITY: {entity_name}

EXISTING OPINION:
{opinion}
Current confidence: {confidence}

NEW EVENT:
{facts}

Evaluate whether this new event:
1. REINFORCES the opinion (increase confidence, keep text)
2. WEAKENS the opinion (decrease confidence, keep text)
3. CHANGES the opinion (update both text and confidence, noting "Previously I thought X, but now Y...")
4. IRRELEVANT (keep everything as is)

Guidelines:
- Only suggest 'update' action if the new event genuinely contradicts or significantly modifies the opinion
- If updating the text, acknowledge the previous opinion and explain the change
- Confidence should reflect accumulated evidence (0.0 = no confidence, 1.0 = very confident)
- Small changes in confidence are normal; large jumps should be rare"""
_CONFLICT_RULE: Final = "If there are conflicts (e.g., different birthplaces), the NEW information overwrites the old"


@checked
def fact_extraction_prompt(
    transcript: str, mentioned_at: datetime, context: str, piece: tuple[int, int] = (1, 1)
) -> Prompt:
    """Ask for the facts of one piece of a text.

    Args:
        transcript: The piece.
        mentioned_at: When it took place, the reference for relative dates.
        context: What the caller says about where the text comes from.
        piece: Which piece of how many this is.

    Returns:
        The prompt.

    """
    event_date = f"{mentioned_at:%A, %B %d, %Y} ({mentioned_at.isoformat()})"
    source = f"Chunk: {piece[0]}/{piece[1]}\nEvent Date: {event_date}\nContext: {context or 'none'}"
    return Prompt(EXTRACTION, f"Extract facts from the following text chunk.\n\n\n{source}\n\nText:\n{transcript}")


@checked
def opinion_formation_prompt(query: str, answer: str) -> Prompt:
    """Ask for the opinions an answer expresses.

    Args:
        query: The question that was answered.
        answer: The answer.

    Returns:
        The prompt.

    """
    return Prompt(prompts.OPINION_SYSTEM, fill_template(OPINION_FORMATION, query=query, text=answer))


@checked
def observation_prompt(entity_name: str, facts: Sequence[Fact]) -> Prompt:
    """Ask for a neutral summary of an entity.

    Args:
        entity_name: The entity.
        facts: The facts that mention it.

    Returns:
        The prompt. It does not say what the entity is.

    """
    return Prompt(OBSERVATION_SYSTEM, prompts.observation_request(entity_name, format_facts(facts)))


@checked
def format_facts(facts: Sequence[Fact]) -> str:
    """Write facts as JSON, each with its context and when it happened.

    Args:
        facts: The facts.

    Returns:
        A JSON list, in the order given.

    """
    entries = []
    for fact in facts:
        entry = {"text": fact.text}
        if fact.context:
            entry["context"] = fact.context
        if fact.occurred:
            entry["occurred_start"] = fact.occurred.start.isoformat()
        entries.append(entry)
    return json.dumps(entries, indent=2, ensure_ascii=False)


@checked
def official_revision_prompt(opinion: Fact, evidence: Sequence[Fact], entity_name: str) -> Prompt:
    """Ask for the new confidence and wording of an opinion, as the official code does.

    Args:
        opinion: The opinion as it stands.
        evidence: The new facts.
        entity_name: The entity they have in common.

    Returns:
        The prompt.

    """
    request = fill_template(
        _ASSESSMENT,
        entity_name=entity_name,
        opinion=opinion.text,
        confidence=f"{opinion.confidence or 0.0:.2f}",
        facts="\n".join(fact.text for fact in evidence),
    )
    return Prompt(_ASSESSMENT_SYSTEM, request)


@checked
def background_merge_prompt(background: str, snippet: str) -> Prompt:
    """Ask to merge new biographical information into a background, all of it in one message.

    Args:
        background: The background as it stands.
        snippet: The new information.

    Returns:
        The prompt.

    """
    prompt = prompts.background_merge_prompt(background, snippet, _CONFLICT_RULE)
    return Prompt("", f"{prompt.system}\n\n{prompt.user}")
