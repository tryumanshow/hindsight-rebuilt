def test_retained_opinion_has_confidence():
    from datetime import UTC, datetime

    from hindsight_memory.core.profile import BankProfile
    from hindsight_memory.core.records import Network
    from hindsight_memory.prompting.schemas import ExtractedFact, FactExtractionResponse
    from hindsight_memory.store.in_process import InProcessMemoryStore
    from hindsight_memory.tempr.extraction import Conversation, FactExtractor
    from hindsight_memory.tempr.retention import FactRecorder
    from hindsight_memory.testing.fakes import ScriptedLanguageModel, WordEmbedder

    said = ExtractedFact(what="I think Python is great", when="", where="", who="", why="", fact_type="opinion")
    model = ScriptedLanguageModel(structured_answers={FactExtractionResponse: FactExtractionResponse(facts=[said])})
    store = InProcessMemoryStore()
    store.save_profile("b", BankProfile(name="Ava"))
    talk = Conversation(transcript="hello", mentioned_at=datetime(2024, 6, 1, tzinfo=UTC), context="chat")
    facts = FactRecorder(store, WordEmbedder()).record_facts("b", FactExtractor(model).extract_facts(talk))
    assert all(fact.confidence is not None for fact in facts if fact.network is Network.OPINION)
