def test_new_process_recalls_the_same_facts(tmp_path):
    import os
    import subprocess
    import sys
    import textwrap

    common = textwrap.dedent("""
        import sys
        from datetime import UTC, datetime
        from pathlib import Path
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

        def recall(store):
            tools = RecallTools(Embedder(), OverlapReranker(), WordCounter(), DateRangeParser(), lambda: now)
            recaller = Recaller(store, tools, Settings(visits={Effort.LOW: 3, Effort.MID: 3, Effort.HIGH: 3}))
            try:
                return sorted(hit.fact.fact_id for hit in recaller.recall('b', 'seed', 1000))
            finally:
                recaller.close()
    """)
    save = common + textwrap.dedent("""
        def fact(fact_id, i):
            return Fact(fact_id=fact_id, text=fact_id, embedding=axis(i), network=Network.WORLD, mentioned_at=now, entity_ids=('x',))

        store = InProcessMemoryStore()
        store.save_profile('b', BankProfile('n'))
        facts = [fact('seed', 0), fact('e', 5), fact('d', 4), fact('c', 3), fact('b', 2), fact('a', 1)]
        store.add_facts('b', facts, [Entity('x', 'X', EntityType.OTHER, now)], [])
        save_bank(store, 'b', Path(sys.argv[1]))
        print(recall(store))
    """)
    load = common + textwrap.dedent("""
        store = InProcessMemoryStore()
        load_bank(store, 'b', Path(sys.argv[1]))
        print(recall(store))
    """)
    env = os.environ | {"PYTHONPATH": os.pathsep.join(filter(None, sys.path))}
    path = str(tmp_path / "bank")

    def run(code):
        done = subprocess.run(
            [sys.executable, "-c", code, path], capture_output=True, text=True, env=env, timeout=120, check=True
        )
        return done.stdout.strip()

    before = run(save)
    assert run(load) == before
