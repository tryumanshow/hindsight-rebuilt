def test_extracted_opinion_has_a_confidence():
    from datetime import datetime, timezone
    from hindsight_memory.core.profile import BankProfile
    from hindsight_memory.core.records import Network
    from hindsight_memory.store.in_process import InProcessMemoryStore
    from hindsight_memory.tempr.extraction import NarrativeFact
    from hindsight_memory.tempr.retention import FactRecorder
    from hindsight_memory.testing.fakes import WordEmbedder

    store = InProcessMemoryStore()
    store.save_profile("b", BankProfile("Marvin"))
    now = datetime(2025, 1, 1, tzinfo=timezone.utc)
    narrative = NarrativeFact(text="I think Python is best for data science", network=Network.OPINION, mentioned_at=now)
    (fact,) = FactRecorder(store, WordEmbedder()).record_facts("b", [narrative])
    (stored,) = store.list_facts("b", [fact.fact_id])
    assert stored.network == Network.OPINION
    assert stored.confidence is not None and 0.0 <= stored.confidence <= 1.0
