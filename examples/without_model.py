"""Tell a memory something, find it again and ask about it."""

from datetime import UTC, datetime

from hindsight_memory import BankProfile, Conversation, HindsightMemory
from hindsight_memory.prompting.schemas import FactExtractionResponse
from hindsight_memory.store.in_process import InProcessMemoryStore
from hindsight_memory.tempr.retrieval import RecallTools
from hindsight_memory.testing.fakes import OverlapReranker, ScriptedLanguageModel, WordCounter, WordEmbedder
from hindsight_memory.timeline.date_ranges import DateRangeParser

# Stand-ins take the place of the models, so that this runs without a key or a network.
facts = FactExtractionResponse.model_validate(
    {
        "facts": [
            {
                "what": "Alice joined Google as a software engineer",
                "when": "March 2024",
                "where": "N/A",
                "who": "Alice",
                "why": "N/A",
                "fact_type": "world",
                "fact_kind": "conversation",
            }
        ]
    }
)
model = ScriptedLanguageModel("Alice works at Google.", {FactExtractionResponse: facts})
tools = RecallTools(WordEmbedder(), OverlapReranker(), WordCounter(), DateRangeParser(), lambda: datetime.now(UTC))

with HindsightMemory(InProcessMemoryStore(), model, tools) as memory:
    memory.set_profile("work", BankProfile("Marvin"))
    memory.retain("work", Conversation("Alice: I joined Google!", datetime(2024, 3, 1, tzinfo=UTC)))
    for found in memory.recall("work", "Where does Alice work?", token_budget=1000):
        print("Remembered:", found.fact.text)
    print("Answered:  ", memory.reflect("work", "Where does Alice work?").answer)
