def test_updating_an_opinion_uses_the_profile():
    from dataclasses import replace
    from datetime import UTC, datetime

    import numpy as np

    from hindsight_memory.cara.opinions import OpinionKeeper
    from hindsight_memory.core.config import Settings
    from hindsight_memory.core.profile import BankProfile, Disposition
    from hindsight_memory.core.records import Entity, EntityType, Fact, Network
    from hindsight_memory.prompting.schemas import Assessment, AssessmentResponse, EvidenceAssessment
    from hindsight_memory.store.in_process import InProcessMemoryStore
    from hindsight_memory.testing.fakes import ScriptedLanguageModel, WordEmbedder

    now = datetime(2024, 5, 1, tzinfo=UTC)
    seen = []
    for disposition in (Disposition(1, 1, 5, 0.9), Disposition(5, 5, 1, 0.9)):
        store = InProcessMemoryStore()
        opinion = replace(
            Fact(
                "o", "I think Python is best", np.array([0, 1, 0, 0], np.float32), Network.OPINION, now, confidence=0.5
            ),
            entity_ids=("py",),
            confidence=0.5,
        )
        news = replace(
            Fact("n", "Python has many libraries", np.array([1, 0, 0, 0], np.float32), Network.WORLD, now),
            entity_ids=("py",),
        )
        store.save_profile("b", BankProfile("Ann", disposition, "I review code."))
        store.add_facts("b", [opinion, news], [Entity("py", "Python", EntityType.PERSON, now)], [])
        answer = AssessmentResponse(
            assessments=[EvidenceAssessment(fact_index=0, assessment=Assessment.REINFORCE)], revised_opinion=None
        )
        model = ScriptedLanguageModel(structured_answers={AssessmentResponse: answer})
        OpinionKeeper(store, model, WordEmbedder(4), Settings()).reinforce("b", [news])
        assert len(model.prompts) == 1
        seen.append(model.prompts[0].system + model.prompts[0].user)
    assert seen[0] != seen[1], "the opinion update ignores the bank profile"
