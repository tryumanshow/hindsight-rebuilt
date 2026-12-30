def test_official_empty_answer_keeps_the_old_observations():
    from datetime import UTC, datetime

    import numpy as np

    from hindsight_memory.core.profile import BankProfile
    from hindsight_memory.core.records import Entity, EntityType, Fact, Network
    from hindsight_memory.official.stores import OfficialInProcessMemoryStore as InProcessMemoryStore
    from hindsight_memory.official.tempr.observations import OfficialObservationWriter as ObservationWriter
    from hindsight_memory.prompting.schemas import ObservationExtractionResponse
    from hindsight_memory.testing.fakes import ScriptedLanguageModel, WordEmbedder

    now = datetime(2024, 6, 1, tzinfo=UTC)
    vector = np.ones(4, dtype=np.float32)
    store = InProcessMemoryStore()
    store.save_profile("b", BankProfile("Ava"))
    facts = [Fact(str(i), f"Alice did {i}", vector, Network.WORLD, now, entity_ids=("e1",)) for i in range(5)]
    store.add_facts("b", facts, [Entity("e1", "Alice", EntityType.PERSON, now)], [])
    old = Fact("o", "Alice is an engineer", vector, Network.OBSERVATION, now, entity_ids=("e1",))
    store.replace_observations("b", "e1", [old])
    model = ScriptedLanguageModel(
        structured_answers={ObservationExtractionResponse: ObservationExtractionResponse(observations=[])}
    )
    ObservationWriter(store, model, WordEmbedder(4), lambda: now).refresh_like_official("b", facts)
    kept = store.list_facts_about("b", ["e1"], [Network.OBSERVATION])
    assert [each.text for each in kept] == ["Alice is an engineer"]
