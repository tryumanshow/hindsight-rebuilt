def test_loaded_bank_recalls_the_same_facts(tmp_path):
    from datetime import UTC, datetime

    import numpy as np

    from hindsight_memory.core.config import Effort, Settings
    from hindsight_memory.core.profile import BankProfile
    from hindsight_memory.core.records import Entity, EntityType, Fact, Network
    from hindsight_memory.store.bank_files import load_bank, save_bank
    from hindsight_memory.store.in_process import InProcessMemoryStore
    from hindsight_memory.tempr.retrieval import Recaller, RecallTools
    from hindsight_memory.testing.fakes import OverlapReranker, WordCounter
    from hindsight_memory.timeline.date_ranges import DateRangeParser

    now = datetime(2025, 3, 1, 12, tzinfo=UTC)

    def axis(i):
        v = np.zeros(8, dtype=np.float32)
        v[i] = 1.0
        return v

    class Embedder:
        dimension = 8

        def embed_texts(self, texts):
            return [axis(0) for _ in texts]

    def fact(fact_id, i):
        return Fact(
            fact_id=fact_id, text=fact_id, embedding=axis(i), network=Network.WORLD, mentioned_at=now, entity_ids=("x",)
        )

    original = InProcessMemoryStore()
    original.save_profile("b", BankProfile("n"))
    facts = [fact("seed", 0), fact("e", 5), fact("d", 4), fact("c", 3), fact("b", 2), fact("a", 1)]
    original.add_facts("b", facts, [Entity("x", "X", EntityType.OTHER, now)], [])
    path = tmp_path / "bank"
    save_bank(original, "b", path)
    loaded = InProcessMemoryStore()
    load_bank(loaded, "b", path)

    def recall(store):
        tools = RecallTools(Embedder(), OverlapReranker(), WordCounter(), DateRangeParser(), lambda: now)
        recaller = Recaller(store, tools, Settings(visits={Effort.LOW: 3, Effort.MID: 3, Effort.HIGH: 3}))
        try:
            return sorted(hit.fact.fact_id for hit in recaller.recall("b", "seed", 1000))
        finally:
            recaller.close()

    assert recall(loaded) == recall(original)
