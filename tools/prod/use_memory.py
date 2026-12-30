"""Retain, recall, reflect, save and load through the public API, without a network.

The model is a stand-in with fixed answers. Prints what was told, remembered and answered, then the failures as JSON.
"""

import json
import tempfile
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from hindsight_memory import BankProfile, Conversation, HindsightMemory, load_bank, save_bank
from hindsight_memory.prompting.schemas import FactExtractionResponse
from hindsight_memory.store.in_process import InProcessMemoryStore
from hindsight_memory.tempr.retrieval import RecallTools
from hindsight_memory.testing.fakes import OverlapReranker, ScriptedLanguageModel, WordCounter, WordEmbedder
from hindsight_memory.timeline.date_ranges import DateRangeParser

MADE_AT = datetime(2024, 3, 1, tzinfo=UTC)
TALK = "Alice: I joined Google!"
QUESTION = "Where does Alice work?"
ANSWER = "At Google."
FACT = {"what": "Alice joined Google", "when": "2024", "where": "N/A", "who": "Alice", "why": "N/A"}
EXTRACTED = FactExtractionResponse.model_validate({"facts": [{**FACT, "fact_type": "world"}]})


def open_scripted(store: InProcessMemoryStore) -> HindsightMemory:
    """Open a memory whose model gives fixed answers."""
    tools = RecallTools(WordEmbedder(), OverlapReranker(), WordCounter(), DateRangeParser(), lambda: MADE_AT)
    return HindsightMemory(store, ScriptedLanguageModel(ANSWER, {FactExtractionResponse: EXTRACTED}), tools)


class CountedCalls:
    """Calls functions of the public API and counts them."""

    def __init__(self) -> None:
        """Start at zero."""
        self.count = 0

    def __call__[**Given, Answer](
        self, function: Callable[Given, Answer], *args: Given.args, **kwargs: Given.kwargs
    ) -> Answer:
        """Call one function."""
        self.count += 1
        return function(*args, **kwargs)


def recall_texts(call: CountedCalls, memory: HindsightMemory) -> list[str]:
    """Return what the memory recalls about Alice."""
    return [found.fact.text for found in call(memory.recall, "work", QUESTION, token_budget=1000)]


def main() -> None:
    """Print the calls made and the failures found."""
    failures = 0
    call = CountedCalls()
    before, after = InProcessMemoryStore(), InProcessMemoryStore()
    with tempfile.TemporaryDirectory() as folder, open_scripted(before) as memory, open_scripted(after) as reloaded:
        call(memory.set_profile, "work", BankProfile("Marvin"))
        call(memory.retain, "work", Conversation(TALK, MADE_AT))
        texts = recall_texts(call, memory)
        failures += not any("Alice joined Google" in text for text in texts)
        answer = call(memory.reflect, "work", QUESTION).answer
        failures += answer != ANSWER
        path = Path(folder) / "bank.json"
        call(save_bank, before, "work", path)
        call(load_bank, after, "work", path)
        failures += recall_texts(call, reloaded) != texts
    print(f"Told:       {TALK}")
    print(f"Remembered: {texts[0] if texts else 'nothing'}")
    print(f"Asked:      {QUESTION}")
    print(f"Answered:   {answer}")
    print(
        "The bank gives the same after it is saved to a file and loaded." if not failures else "Something went wrong."
    )
    print(json.dumps({"api_calls": call.count, "failures": int(failures)}))


if __name__ == "__main__":
    main()
