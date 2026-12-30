"""Let an answer also read entity summaries and the conversations themselves, as the authors' scoring script does."""

from datetime import UTC, datetime

from hindsight_memory import AUTHORS_SCORING_CONTEXT, BankProfile, Conversation, ExtraContext, HindsightMemory, Settings
from hindsight_memory.prompting.schemas import FactExtractionResponse
from hindsight_memory.store.in_process import InProcessMemoryStore
from hindsight_memory.tempr.retrieval import RecallTools
from hindsight_memory.testing.fakes import OverlapReranker, ScriptedLanguageModel, WordCounter, WordEmbedder
from hindsight_memory.timeline.date_ranges import DateRangeParser

fact = {"what": "Alice joined Google", "when": "March 2024", "where": "N/A", "who": "Alice", "why": "N/A"}
facts = FactExtractionResponse.model_validate({"facts": [{**fact, "fact_type": "world"}]})
tools = RecallTools(WordEmbedder(), OverlapReranker(), WordCounter(), DateRangeParser(), lambda: datetime.now(UTC))
talk = Conversation("Alice: I joined Google! My desk is by the window.", datetime(2024, 3, 1, tzinfo=UTC))

for name, extra in {"default": ExtraContext(), "authors' scoring": AUTHORS_SCORING_CONTEXT}.items():
    model = ScriptedLanguageModel("At Google.", {FactExtractionResponse: facts})  # stands in for a real model
    with HindsightMemory(InProcessMemoryStore(), model, tools, Settings(extra_context=extra)) as memory:
        memory.create_bank("work", BankProfile("Marvin"))
        memory.retain("work", talk)
        memory.reflect("work", "Where does Alice work?")
        asked = next(prompt.user for prompt in model.prompts if "Where does Alice work?" in prompt.user)
        print(f"{name}: the answer reads the conversation itself: {'by the window' in asked}")
