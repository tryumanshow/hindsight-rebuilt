def test_rewritten_opinion_is_embedded_with_its_date():
    from datetime import UTC, datetime

    import numpy as np

    from hindsight_memory.cara.opinions import OpinionKeeper
    from hindsight_memory.core.config import Settings
    from hindsight_memory.core.profile import BankProfile, Disposition
    from hindsight_memory.core.records import Entity, EntityType, Fact, Network
    from hindsight_memory.prompting.schemas import Assessment, AssessmentResponse, EvidenceAssessment
    from hindsight_memory.store.in_process import InProcessMemoryStore
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    embedded = []

    class Recording:
        dimension = 4

        def embed_texts(self, texts):
            embedded.extend(texts)
            return [np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32) for _ in texts]

    now = datetime(2025, 3, 1, tzinfo=UTC)
    vec = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)
    opinion = Fact("o", "I think Python is best", vec, Network.OPINION, now, confidence=0.8, entity_ids=("p",))
    news = Fact("n", "Julia is faster", vec, Network.WORLD, now, entity_ids=("p",))
    store = InProcessMemoryStore()
    store.save_profile("b", BankProfile(name="Mira", disposition=Disposition(), background=""))
    store.add_facts("b", [opinion, news], [Entity("p", "Python", EntityType.OTHER, now)], [])
    answer = AssessmentResponse(
        assessments=[EvidenceAssessment(fact_index=0, assessment=Assessment.CONTRADICT)],
        revised_opinion="I think Python has trade-offs",
    )
    model = ScriptedLanguageModel(structured_answers={AssessmentResponse: answer})
    OpinionKeeper(store, model, Recording(), Settings()).reinforce("b", [news])
    assert any("I think Python has trade-offs" in text and "March 2025" in text for text in embedded)
