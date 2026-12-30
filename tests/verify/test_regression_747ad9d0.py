def test_pronoun_is_not_an_entity_of_the_opinion():
    from datetime import UTC, datetime

    from hindsight_memory.core.profile import BankProfile
    from hindsight_memory.core.records import Entity, EntityType, Fact, Network
    from hindsight_memory.store.in_process import InProcessMemoryStore
    from hindsight_memory.tempr.extraction import NarrativeFact
    from hindsight_memory.tempr.retention import FactRecorder
    from hindsight_memory.testing.fakes import WordEmbedder

    now = datetime(2025, 3, 1, tzinfo=UTC)
    store = InProcessMemoryStore()
    store.save_profile("b", BankProfile("Mira"))
    (vec,) = WordEmbedder().embed_texts(["The US passed a law"])
    world = Fact(
        fact_id="w",
        text="The US passed a law",
        embedding=vec,
        network=Network.WORLD,
        mentioned_at=now,
        entity_ids=("us",),
    )
    store.add_facts("b", [world], [Entity("us", "US", EntityType.LOCATION, now)], [])
    opinion = NarrativeFact("I think this tool helps us a lot", Network.OPINION, now)
    stored = FactRecorder(store, WordEmbedder()).record_opinion("b", opinion, 0.6)
    assert stored.entity_ids == ()
