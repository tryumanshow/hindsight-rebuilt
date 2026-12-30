def test_edge_weight_outside_unit_interval_is_refused():
    import pytest

    from hindsight_memory.core.records import Link, LinkKind

    with pytest.raises(ValueError):
        Link("a", "b", LinkKind.CAUSAL, 1.5)
