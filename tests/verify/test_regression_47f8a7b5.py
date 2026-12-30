def test_official_update_keeps_the_old_embedding():
    from dataclasses import replace
    from datetime import UTC, datetime
    import numpy as np
    from hindsight_memory.official.cara.opinions import OfficialOpinionKeeper as OpinionKeeper
    from hindsight_memory.core.config import Fidelity, Settings
    from hindsight_memory.core.profile import BankProfile
    from hindsight_memory.core.records import Entity, EntityType, Fact, Network
    from hindsight_memory.official.prompting.schemas import OfficialRevision
    from hindsight_memory.official.stores import OfficialInProcessMemoryStore as InProcessMemoryStore
    from hindsight_memory.testing.fakes import ScriptedLanguageModel, WordEmbedder

    now = datetime(2024, 5, 1, tzinfo=UTC)
    store = InProcessMemoryStore()
    store.save_profile("b", BankProfile("Ann"))
    original = np.array([1, 0, 0, 0], np.float32)
    opinion = replace(
        Fact("o", "I like Alice", original, Network.WORLD, now),
        entity_ids=("a",),
        network=Network.OPINION,
        confidence=0.5,
    )
    news = replace(
        Fact("n", "Alice lied to everyone again", np.array([0, 1, 0, 0], np.float32), Network.WORLD, now),
        entity_ids=("a",),
    )
    store.add_facts("b", [opinion, news], [Entity("a", "Alice", EntityType.PERSON, now)], [])
    revision = OfficialRevision.model_validate(
        {
            "reasoning": "because",
            "action": "update",
            "new_confidence": 0.2,
            "new_opinion_text": "Previously I liked Alice but now I deeply distrust her completely",
        }
    )
    model = ScriptedLanguageModel(structured_answers={OfficialRevision: revision})
    keeper = OpinionKeeper(store, model, WordEmbedder(4), Settings(fidelity=Fidelity.OFFICIAL))
    keeper.reinforce("b", [news])
    (held,) = store.list_facts("b", ["o"])
    assert held.text.startswith("Previously")
    # official-old memory_engine.py:2542-2553 updates text and confidence only; the embedding stays
    assert np.array_equal(np.asarray(held.embedding, np.float32), original)
