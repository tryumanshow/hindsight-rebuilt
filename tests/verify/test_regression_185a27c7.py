def test_official_keyword_search_reads_the_context_too():
    from datetime import UTC, datetime

    import numpy as np

    from hindsight_memory.core.records import Fact, Network
    from hindsight_memory.official.ranking import rank_by_keywords

    fact = Fact(
        fact_id="f",
        text="we left early",
        embedding=np.asarray([1.0, 0.0], dtype=np.float32),
        network=Network.WORLD,
        mentioned_at=datetime(2024, 6, 1, tzinfo=UTC),
        context="regatta",
    )
    found = rank_by_keywords("regatta", [fact], 9)
    assert [hit.fact.fact_id for hit in found] == ["f"]
