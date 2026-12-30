def test_reads_all_facts_of_a_large_entity():
    from datetime import UTC, datetime, timedelta

    from hindsight_memory.core.profile import BankProfile, Disposition
    from hindsight_memory.core.records import Entity, EntityType, Fact, Network
    from hindsight_memory.prompting.schemas import ObservationExtractionResponse, ObservationStatement
    from hindsight_memory.store.in_process import InProcessMemoryStore
    from hindsight_memory.tempr.observations import ObservationWriter
    from hindsight_memory.testing.fakes import ScriptedLanguageModel, WordEmbedder

    now = datetime(2025, 3, 1, tzinfo=UTC)
    embedder = WordEmbedder()
    alice = Entity("a", "Alice", EntityType.PERSON, now)
    texts = [f"Alice did task <{i:03}>" for i in range(101)]
    facts = [
        Fact(
            fact_id=f"f{i:03}",
            text=text,
            embedding=vector,
            network=Network.WORLD,
            mentioned_at=now + timedelta(minutes=i),
            entity_ids=("a",),
        )
        for i, (text, vector) in enumerate(zip(texts, embedder.embed_texts(texts)))
    ]
    store = InProcessMemoryStore()
    store.save_profile(
        "b",
        BankProfile(
            name="M", background="x", disposition=Disposition(skepticism=3, literalism=3, empathy=3, bias_strength=0.2)
        ),
    )
    store.add_facts("b", facts, [alice], [])
    answer = ObservationExtractionResponse(observations=[ObservationStatement(observation="Alice is busy")])
    model = ScriptedLanguageModel(text_answer="", structured_answers={ObservationExtractionResponse: answer})
    ObservationWriter(store, model, embedder, lambda: now).refresh_entity("b", alice)
    (prompt,) = model.prompts
    assert [text for text in texts if text not in prompt.user] == []
