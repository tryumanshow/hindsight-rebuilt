def test_official_old_fact_has_no_semantic_link_to_later_facts():
    from datetime import UTC, datetime, timedelta

    from hindsight_memory.core.profile import BankProfile
    from hindsight_memory.core.records import LinkKind, Network
    from hindsight_memory.official.stores import OfficialInProcessMemoryStore as InProcessMemoryStore
    from hindsight_memory.official.tempr.retention import OfficialFactRecorder as FactRecorder
    from hindsight_memory.store.contract import SearchScope
    from hindsight_memory.tempr.extraction import NarrativeFact
    from hindsight_memory.testing.fakes import WordEmbedder

    store = InProcessMemoryStore()
    store.save_profile("b", BankProfile("Marvin"))
    recorder = FactRecorder(store, WordEmbedder())
    start = datetime(2024, 6, 1, tzinfo=UTC)
    (first,) = recorder.record_facts("b", [NarrativeFact("Ann sails the blue boat", Network.WORLD, start)])
    for days in (3, 6, 9):
        recorder.record_facts(
            "b", [NarrativeFact("Ann sails the blue boat", Network.WORLD, start + timedelta(days=days))]
        )
    links = store.list_links(SearchScope("b", Network.WORLD), [first.fact_id], 100)
    semantic = [link for link in links if link.kind is LinkKind.SEMANTIC and link.source_id == first.fact_id]
    # official link_utils.py:472-540 only links a NEW unit to units that already existed when it was retained
    assert semantic == []
