"""Puts scripted answers in the place of the real model and the local models, for the examples of the README."""

from datetime import UTC, datetime
from unittest import mock

import hindsight_memory
from hindsight_memory import HindsightMemory
from hindsight_memory.adapters import ways
from hindsight_memory.core.contracts import LanguageModel, Prompt
from hindsight_memory.prompting.schemas import FactExtractionResponse
from hindsight_memory.store.in_process import InProcessMemoryStore
from hindsight_memory.tempr.retrieval import RecallTools
from hindsight_memory.testing.fakes import OverlapReranker, ScriptedLanguageModel, WordCounter, WordEmbedder
from hindsight_memory.timeline.date_ranges import DateRangeParser

# What claude-haiku-5-5 replied when the example was run once with it.
FACT = {
    "what": (
        "Alice announced that she joined Google as an engineer. She made the statement with an exclamation mark, "
        "which signals enthusiasm about the new job."
    ),
    "when": (
        "Friday, March 1, 2024 (the day Alice made the statement; the joining happened on or before this date, "
        "and no exact joining date was given)"
    ),
    "where": "Not specified. The employer is Google, but the text gives no office or location.",
    "who": "Alice (the speaker) announced her own new job at Google (ORGANIZATION) as an engineer.",
    "why": (
        "The text gives no reason beyond the announcement itself. The exclamation mark suggests Alice is excited "
        "about the new position."
    ),
    "fact_type": "world",
    "fact_kind": "event",
}
# And what it replied for the example that puts the memory around an agent.
DOG = {
    "what": (
        "The user stated that they have a border collie named Rex. The statement was a plain declaration with no "
        "question attached."
    ),
    "when": (
        "Wednesday, December 30, 2026 (the conversation date; the statement describes a lasting state, so no "
        "specific time applies)"
    ),
    "where": "Not specified in the conversation.",
    "who": "The user (not named in the conversation) owns a border collie called Rex.",
    "why": (
        "The user gave no reason for mentioning the dog. The statement is a personal fact about the user's pet, "
        "shared with the assistant."
    ),
    "fact_type": "world",
    "fact_kind": "conversation",
}
ANSWER = (
    "Alice works at Google. She announced on March 1, 2024 that she had joined the company as an engineer, and she "
    "sounded excited about it. I don't have any details beyond that, like which office she's based in, and since that "
    "announcement was almost two years ago, she may have moved on to something else since then."
)


def open_scripted_model(model_name: str, via: str | None = None) -> LanguageModel:
    """Check the name and the way as the real function does, and answer from the script."""
    choose_way(model_name, via)
    return ScriptedLanguageModel(ANSWER, {FactExtractionResponse: extract_facts})


def extract_facts(prompt: Prompt) -> FactExtractionResponse:
    """Return the facts of the example that this conversation belongs to."""
    fact = DOG if "border collie" in prompt.user else FACT
    return FactExtractionResponse.model_validate({"facts": [fact]})


def open_scripted_memory(model: LanguageModel) -> HindsightMemory:
    """Open a memory whose embedder and reranker need no download."""
    tools = RecallTools(WordEmbedder(), OverlapReranker(), WordCounter(), DateRangeParser(), lambda: datetime.now(UTC))
    return HindsightMemory(InProcessMemoryStore(), model, tools)


choose_way = ways.open_model
mock.patch.object(ways, "open_model", open_scripted_model).start()
mock.patch.object(hindsight_memory, "open_memory", open_scripted_memory).start()
