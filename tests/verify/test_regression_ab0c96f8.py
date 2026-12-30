def test_retained_opinion_has_a_confidence():
    from datetime import UTC, datetime

    from hindsight_memory.core.profile import BankProfile
    from hindsight_memory.engine.memory import HindsightMemory
    from hindsight_memory.prompting.schemas import (
        ExtractedFact,
        FactExtractionResponse,
        ObservationExtractionResponse,
    )
    from hindsight_memory.store.in_process import InProcessMemoryStore
    from hindsight_memory.tempr.extraction import Conversation
    from hindsight_memory.tempr.retrieval import RecallTools
    from hindsight_memory.testing.fakes import OverlapReranker, ScriptedLanguageModel, WordCounter, WordEmbedder
    from hindsight_memory.timeline.date_ranges import DateRangeParser

    now = datetime(2025, 3, 1, tzinfo=UTC)
    said = ExtractedFact(
        what="I think Python is the best language",
        when="N/A",
        where="N/A",
        who="N/A",
        why="N/A",
        fact_type="opinion",
        fact_kind="conversation",
        occurred_start=None,
        occurred_end=None,
        mentioned_at=None,
        entities=[],
        causal_relations=None,
    )
    model = ScriptedLanguageModel(
        structured_answers={
            FactExtractionResponse: FactExtractionResponse(facts=[said]),
            ObservationExtractionResponse: ObservationExtractionResponse(observations=[]),
        }
    )
    tools = RecallTools(
        embedder=WordEmbedder(),
        reranker=OverlapReranker(),
        token_counter=WordCounter(),
        date_ranges=DateRangeParser(),
        clock=lambda: now,
    )
    with HindsightMemory(InProcessMemoryStore(), model, tools) as memory:
        memory.set_profile("b", BankProfile("Mira"))
        memory.retain("b", Conversation(transcript="hello", mentioned_at=now, context="chat"))
        opinions = memory.list_opinions("b")
        assert opinions
        assert all(one.confidence is not None for one in opinions)
