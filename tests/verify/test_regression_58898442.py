def test_official_dedup_compares_the_stored_event_date():
    from datetime import UTC, datetime, timedelta

    import numpy as np

    from hindsight_memory.core.config import Fidelity
    from hindsight_memory.core.profile import BankProfile
    from hindsight_memory.core.records import DateRange, Network
    from hindsight_memory.official.stores import OfficialInProcessMemoryStore as InProcessMemoryStore
    from hindsight_memory.tempr.extraction import NarrativeFact
    from hindsight_memory.official.tempr.retention import OfficialFactRecorder as FactRecorder

    class SameVector:
        dimension = 4

        def embed_texts(self, texts):
            return [np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32) for _ in texts]

    now = datetime(2024, 6, 12, 12, tzinfo=UTC)
    long_ago = now - timedelta(days=365)
    store = InProcessMemoryStore()
    store.save_profile("b", BankProfile("Marvin"))
    recorder = FactRecorder(store, SameVector())
    recorder.record_facts("b", [NarrativeFact("Ann sails", Network.WORLD, now, DateRange(long_ago, long_ago))])

    stored = recorder.record_facts("b", [NarrativeFact("Ann sails", Network.WORLD, now)])

    # the stored copy's event_date is a year ago, outside the official 24-hour window
    assert len(stored) == 1
