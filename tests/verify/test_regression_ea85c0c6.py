def test_opinion_retained_from_a_conversation_has_a_confidence():
    from datetime import UTC, datetime

    from hindsight_memory.core.profile import BankProfile
    from hindsight_memory.core.records import Network
    from hindsight_memory.engine.memory import HindsightMemory
    from hindsight_memory.prompting.schemas import ExtractedFact, FactExtractionResponse
    from hindsight_memory.store.in_process import InProcessMemoryStore
    from hindsight_memory.tempr.extraction import Conversation
    from hindsight_memory.tempr.retrieval import RecallTools
    from hindsight_memory.testing.fakes import OverlapReranker, ScriptedLanguageModel, WordCounter, WordEmbedder
    from hindsight_memory.timeline.date_ranges import DateRangeParser

    now = datetime(2025, 6, 10, 12, tzinfo=UTC)
    fact = ExtractedFact(
        what="I think Python is great", when="N/A", where="N/A", who="N/A", why="N/A", fact_type="opinion"
    )
    model = ScriptedLanguageModel(structured_answers={FactExtractionResponse: FactExtractionResponse(facts=[fact])})
    tools = RecallTools(
        embedder=WordEmbedder(),
        reranker=OverlapReranker(),
        token_counter=WordCounter(),
        date_ranges=DateRangeParser(),
        clock=lambda: now,
    )
    with HindsightMemory(InProcessMemoryStore(), model, tools) as memory:
        memory.set_profile("bank", BankProfile("Ada"))
        outcome = memory.retain("bank", Conversation("Assistant: I think Python is great.", now))
    assert all(f.confidence is not None for f in outcome.facts if f.network is Network.OPINION)
