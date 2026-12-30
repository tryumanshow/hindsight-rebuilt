def test_reworded_opinion_keeps_its_time_reference():
    from datetime import UTC, datetime

    from hindsight_memory.cara.opinions import OpinionKeeper
    from hindsight_memory.core.config import Settings
    from hindsight_memory.core.profile import BankProfile
    from hindsight_memory.core.records import EntityType, Network
    from hindsight_memory.graph.entity_resolution import Mention
    from hindsight_memory.prompting.schemas import Assessment, AssessmentResponse, EvidenceAssessment
    from hindsight_memory.store.in_process import InProcessMemoryStore
    from hindsight_memory.tempr.extraction import NarrativeFact
    from hindsight_memory.tempr.retention import FactRecorder
    from hindsight_memory.testing.fakes import ScriptedLanguageModel, WordEmbedder

    class Recording:
        def __init__(self):
            self.inner = WordEmbedder()
            self.texts = []

        @property
        def dimension(self):
            return self.inner.dimension

        def embed_texts(self, texts):
            self.texts.extend(texts)
            return self.inner.embed_texts(texts)

    embedder = Recording()
    store = InProcessMemoryStore()
    store.save_profile("b", BankProfile("Marvin"))
    recorder = FactRecorder(store, embedder)
    moment = datetime(2024, 3, 5, tzinfo=UTC)
    ann = (Mention("Ann", EntityType.PERSON, moment),)
    recorder.record_opinion("b", NarrativeFact("I think Ann is reliable", Network.OPINION, moment, mentions=ann), 0.8)
    (fact,) = recorder.record_facts(
        "b", [NarrativeFact("Ann missed the deadline", Network.WORLD, moment, mentions=ann)]
    )
    answer = AssessmentResponse(
        assessments=[EvidenceAssessment(fact_index=0, assessment=Assessment.CONTRADICT)],
        revised_opinion="I think Ann is unreliable",
    )
    model = ScriptedLanguageModel(structured_answers={AssessmentResponse: answer})
    (revised,) = OpinionKeeper(store, model, embedder, Settings()).reinforce("b", [fact])

    embedded = embedder.texts[-1]
    assert revised.text in embedded
    assert "March" in embedded and "2024" in embedded
