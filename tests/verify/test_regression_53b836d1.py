def test_summary_reads_all_facts_beyond_one_hundred():
    from datetime import UTC, datetime, timedelta
    import numpy as np
    from hindsight_memory.core.records import Entity, EntityType, Fact, Network
    from hindsight_memory.core.profile import BankProfile, Disposition
    from hindsight_memory.store.in_process import InProcessMemoryStore
    from hindsight_memory.tempr.observations import ObservationWriter
    from hindsight_memory.testing.fakes import ScriptedLanguageModel, WordEmbedder
    from hindsight_memory.prompting.schemas import ObservationExtractionResponse, ObservationStatement

    now = datetime(2025, 3, 1, 12, 0, tzinfo=UTC)
    alice = Entity(entity_id="entity Alice", name="Alice", entity_type=EntityType.OTHER, last_seen=now)
    emb = np.array([1.0] + [0.0] * 15, dtype=np.float32)
    facts = [
        Fact(
            fact_id=f"f{i}",
            text=f"Alice did task <{i}>",
            embedding=emb,
            network=Network.WORLD,
            mentioned_at=now - timedelta(hours=i),
            occurred=None,
            confidence=None,
            context="",
            access_count=0,
            entity_ids=(alice.entity_id,),
        )
        for i in range(150)
    ]
    store = InProcessMemoryStore()
    store.save_profile(
        "bank",
        BankProfile(
            name="Mira",
            background="",
            disposition=Disposition(skepticism=3, literalism=3, empathy=3, bias_strength=0.2),
        ),
    )
    store.add_facts("bank", facts, [alice], [])
    answer = ObservationExtractionResponse(observations=[ObservationStatement(observation="Alice is busy")])
    model = ScriptedLanguageModel(structured_answers={ObservationExtractionResponse: answer})
    writer = ObservationWriter(store, model, WordEmbedder(), lambda: now)
    writer.refresh_entity("bank", alice)
    (prompt,) = model.prompts
    missing = [f.text for f in facts if f.text not in prompt.user]
    assert missing == [], f"{len(missing)} of the 150 facts about Alice never reached the summarizer"
