def test_changed_facts_regenerate_after_a_failed_summary():
    from datetime import UTC, datetime

    import numpy as np

    from hindsight_memory.core.errors import ModelResponseError
    from hindsight_memory.core.profile import BankProfile
    from hindsight_memory.core.records import Entity, EntityType, Fact, Network
    from hindsight_memory.engine.background import ObservationRefresher
    from hindsight_memory.prompting.schemas import ObservationExtractionResponse, ObservationStatement
    from hindsight_memory.store.in_process import InProcessMemoryStore
    from hindsight_memory.tempr.observations import ObservationWriter
    from hindsight_memory.testing.fakes import ScriptedLanguageModel, WordEmbedder

    now = datetime(2024, 6, 1, tzinfo=UTC)
    calls = []

    def observe(prompt):
        calls.append(prompt)
        if len(calls) == 1:
            raise ModelResponseError("once")
        return ObservationExtractionResponse(observations=[ObservationStatement(observation="Alice is busy")])

    store = InProcessMemoryStore()
    store.save_profile("b", BankProfile(name="Ava"))
    alice = Entity("e1", "Alice", EntityType.PERSON, now)
    model = ScriptedLanguageModel(structured_answers={ObservationExtractionResponse: observe})
    refresher = ObservationRefresher(ObservationWriter(store, model, WordEmbedder(), lambda: now))
    try:
        for number in ("1", "2"):
            fact = Fact(
                number, "Alice did " + number, np.ones(256, dtype=np.float32), Network.WORLD, now, entity_ids=("e1",)
            )
            store.add_facts("b", [fact], [alice], [])
            refresher.request_refresh("b")
            refresher.wait_until_idle(10)
        assert store.list_facts_about("b", ["e1"], [Network.OBSERVATION])
    finally:
        refresher.close()
