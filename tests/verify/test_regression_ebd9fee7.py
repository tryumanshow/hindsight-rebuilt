def test_profile_is_used_when_updating_opinions():
    from datetime import UTC, datetime

    from hindsight_memory.cara.opinions import OpinionKeeper
    from hindsight_memory.core.config import Settings
    from hindsight_memory.core.profile import BankProfile, Disposition
    from hindsight_memory.core.records import Fact, Network
    from hindsight_memory.prompting.schemas import Assessment, AssessmentResponse, EvidenceAssessment
    from hindsight_memory.store.in_process import InProcessMemoryStore
    from hindsight_memory.testing.fakes import ScriptedLanguageModel, WordEmbedder

    now = datetime(2025, 3, 1, tzinfo=UTC)
    seen = []
    for skepticism, empathy in ((1, 5), (5, 1)):
        store = InProcessMemoryStore()
        disposition = Disposition(skepticism=skepticism, literalism=3, empathy=empathy, bias_strength=0.9)
        store.save_profile("b", BankProfile("Mira", disposition=disposition))
        (vec,) = WordEmbedder().embed_texts(["remote work"])
        opinion = Fact(
            fact_id="o",
            text="Remote work is good",
            embedding=vec,
            network=Network.OPINION,
            mentioned_at=now,
            confidence=0.5,
        )
        news = Fact(fact_id="n", text="Remote work saves time", embedding=vec, network=Network.WORLD, mentioned_at=now)
        store.add_facts("b", [opinion, news], [], [])
        answer = AssessmentResponse(assessments=[EvidenceAssessment(fact_index=0, assessment=Assessment.REINFORCE)])
        model = ScriptedLanguageModel(structured_answers={AssessmentResponse: answer})
        revised = OpinionKeeper(store, model, WordEmbedder(), Settings()).reinforce("b", [news])
        seen.append((model.prompts[0], revised[0].confidence))
    assert seen[0] != seen[1]
