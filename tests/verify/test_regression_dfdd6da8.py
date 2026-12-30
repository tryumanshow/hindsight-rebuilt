def test_negative_edge_weight_is_refused():
    import pytest

    from hindsight_memory.core.records import CausalRelation
    from hindsight_memory.graph.links import causal_link

    with pytest.raises(ValueError):
        causal_link("a", "b", CausalRelation.CAUSES, -0.5)
