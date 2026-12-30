def test_official_batch_links_five_old_and_five_new():
    from datetime import UTC, datetime, timedelta

    import numpy as np

    from hindsight_memory.core.profile import BankProfile
    from hindsight_memory.core.records import LinkKind, Network
    from hindsight_memory.official.stores import OfficialInProcessMemoryStore as InProcessMemoryStore
    from hindsight_memory.official.tempr.retention import OfficialFactRecorder as FactRecorder
    from hindsight_memory.store.contract import SearchScope
    from hindsight_memory.tempr.extraction import NarrativeFact

    class Same:
        dimension = 4

        def embed_texts(self, texts):
            return [np.array([1, 0, 0, 0], dtype=np.float32) for _ in texts]

    now = datetime(2024, 6, 12, tzinfo=UTC)
    store = InProcessMemoryStore()
    store.save_profile("b", BankProfile("Marvin"))
    recorder = FactRecorder(store, Same())
    recorder.record_facts("b", [NarrativeFact(f"old {n}", Network.WORLD, now - timedelta(days=10)) for n in range(6)])
    new = recorder.record_facts("b", [NarrativeFact(f"new {n}", Network.WORLD, now) for n in range(6)])
    links = store.list_links(SearchScope("b", Network.WORLD), [new[0].fact_id], 100)
    assert len([link for link in links if link.kind is LinkKind.SEMANTIC]) == 10
