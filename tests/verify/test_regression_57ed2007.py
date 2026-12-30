def test_retained_opinion_has_every_tuple_member():
    from datetime import UTC, datetime

    from hindsight_memory.core.profile import BankProfile
    from hindsight_memory.core.records import Network
    from hindsight_memory.store.in_process import InProcessMemoryStore
    from hindsight_memory.tempr.extraction import NarrativeFact
    from hindsight_memory.tempr.retention import FactRecorder
    from hindsight_memory.testing.fakes import WordEmbedder

    store = InProcessMemoryStore()
    store.save_profile("b", BankProfile(name="Ava"))
    narrative = NarrativeFact("I think tea is good", Network.OPINION, datetime(2024, 6, 1, tzinfo=UTC))
    stored = FactRecorder(store, WordEmbedder()).record_facts("b", [narrative])
    assert all(fact.confidence is not None for fact in stored if fact.network is Network.OPINION)
