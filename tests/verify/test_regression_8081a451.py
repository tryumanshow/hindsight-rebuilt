def test_neutral_evidence_leaves_a_retained_opinion_unchanged():
    from datetime import UTC, datetime

    from hindsight_memory.core.profile import BankProfile, Disposition
    from hindsight_memory.core.records import EntityType
    from hindsight_memory.engine.memory import HindsightMemory
    from hindsight_memory.prompting.schemas import (
        Assessment,
        AssessmentResponse,
        EvidenceAssessment,
        ExtractedEntity,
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

    def fact(what, kind):
        return ExtractedFact(
            what=what,
            when="N/A",
            where="N/A",
            who="N/A",
            why="N/A",
            fact_type=kind,
            fact_kind="conversation",
            occurred_start=None,
            occurred_end=None,
            mentioned_at=None,
            entities=[ExtractedEntity(text="Python", entity_type=EntityType.OTHER)],
            causal_relations=None,
        )

    def extract(prompt):
        if "first talk" in prompt.user:
            return FactExtractionResponse(facts=[fact("I think Python is great", "opinion")])
        return FactExtractionResponse(facts=[fact("Python was released long ago", "world")])

    neutral = AssessmentResponse(assessments=[EvidenceAssessment(fact_index=0, assessment=Assessment.NEUTRAL)])
    model = ScriptedLanguageModel(
        text_answer="ok",
        structured_answers={
            FactExtractionResponse: extract,
            AssessmentResponse: neutral,
            ObservationExtractionResponse: ObservationExtractionResponse(observations=[]),
        },
    )
    tools = RecallTools(
        embedder=WordEmbedder(),
        reranker=OverlapReranker(),
        token_counter=WordCounter(),
        date_ranges=DateRangeParser(),
        clock=lambda: now,
    )
    with HindsightMemory(InProcessMemoryStore(), model, tools) as memory:
        memory.set_profile("b", BankProfile(name="Mira", disposition=Disposition(), background=""))
        memory.retain("b", Conversation(transcript="first talk", mentioned_at=now, context="chat"))
        (before,) = memory.list_opinions("b")
        outcome = memory.retain("b", Conversation(transcript="second talk", mentioned_at=now, context="chat"))
        (after,) = memory.list_opinions("b")
    assert after.confidence == before.confidence
    assert outcome.revised_opinions == ()
