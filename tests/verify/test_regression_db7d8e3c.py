def test_official_entity_links_go_both_ways():
    from datetime import UTC, datetime, timedelta

    import numpy as np

    from hindsight_memory.core.records import Fact, Network
    from hindsight_memory.official.graph import entity_links

    now = datetime(2024, 5, 1, tzinfo=UTC)
    facts = [
        Fact(str(n), "t", np.array([1, 0], np.float32), Network.WORLD, now + timedelta(hours=n), entity_ids=("x",))
        for n in range(60)
    ]
    pairs = {(link.source_id, link.target_id) for fact in facts for link in entity_links(fact, facts)}
    assert all((target, source) in pairs for source, target in pairs)
