def test_a_refinement_may_rewrite_the_text():
    from datetime import UTC, datetime

    import numpy as np

    from hindsight_memory.cara.opinions import OpinionKeeper
    from hindsight_memory.core.config import Settings
    from hindsight_memory.core.profile import BankProfile, Disposition
    from hindsight_memory.core.records import Entity, EntityType, Fact, Network
    from hindsight_memory.prompting.schemas import Assessment, AssessmentResponse, EvidenceAssessment
    from hindsight_memory.store.in_process import InProcessMemoryStore
    from hindsight_memory.testing.fakes import ScriptedLanguageModel, WordEmbedder

    now = datetime(2025, 3, 1, tzinfo=UTC)
    vec = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)
    opinion = Fact("o", "I think Alice works in tech", vec, Network.OPINION, now, confidence=0.5, entity_ids=("a",))
    news = Fact("n", "Alice is an ML engineer at a startup", vec, Network.WORLD, now, entity_ids=("a",))
    store = InProcessMemoryStore()
    store.save_profile("b", BankProfile(name="Mira", disposition=Disposition(), background=""))
    store.add_facts("b", [opinion, news], [Entity("a", "Alice", EntityType.OTHER, now)], [])
    refined = "I think Alice works in tech as an ML engineer"
    answer = AssessmentResponse(
        assessments=[EvidenceAssessment(fact_index=0, assessment=Assessment.REINFORCE)], revised_opinion=refined
    )
    model = ScriptedLanguageModel(structured_answers={AssessmentResponse: answer})
    (revised,) = OpinionKeeper(store, model, WordEmbedder(4), Settings()).reinforce("b", [news])
    assert revised.text == refined
