def test_company_seen_earlier_in_the_same_write_counts():
    from datetime import UTC, datetime

    import numpy as np

    from hindsight_memory.core.profile import BankProfile
    from hindsight_memory.core.records import EntityType, Network
    from hindsight_memory.graph.entity_resolution import Mention
    from hindsight_memory.store.in_process import InProcessMemoryStore
    from hindsight_memory.tempr.extraction import NarrativeFact
    from hindsight_memory.tempr.retention import FactRecorder

    class Embedder:
        dimension = 4

        def embed_texts(self, texts):
            return [np.full(4, 0.5, np.float32) for _ in texts]

    now = datetime(2024, 5, 1, tzinfo=UTC)

    def fact(text, name, company=None):
        others = frozenset({company} if company else set())
        mentions = [Mention(name, EntityType.PERSON, now, others)]
        if company:
            mentions.append(Mention(company, EntityType.ORGANIZATION, now, frozenset({name})))
        return NarrativeFact(text, Network.WORLD, now, mentions=tuple(mentions))

    store = InProcessMemoryStore()
    store.save_profile("b", BankProfile("Marvin"))
    facts = FactRecorder(store, Embedder()).record_facts(
        "b",
        [
            fact("one", "Elizabeth Jones"),
            fact("two", "Elizabeth Jones", "Acme"),
            fact("three", "Liz Jones", "Acme"),
        ],
    )
    assert facts[2].entity_ids[0] == facts[0].entity_ids[0]
