def test_official_scores_the_exact_name_like_any_candidate():
    from datetime import UTC, datetime, timedelta

    from hindsight_memory.core.config import Fidelity
    from hindsight_memory.core.records import Entity, EntityType
    from hindsight_memory.graph.entity_resolution import KnownEntity, Mention
    from hindsight_memory.official.graph import resolve_mention

    now = datetime(2024, 5, 1, tzinfo=UTC)
    old = KnownEntity(Entity("a", "Ann Lee", EntityType.PERSON, now - timedelta(days=900)))
    recent = KnownEntity(Entity("b", "Ann Lee P", EntityType.PERSON, now))
    found = resolve_mention(Mention("Ann Lee", EntityType.PERSON, now), [old, recent])
    assert found.entity_id == "b"
