def test_decay_outside_the_open_unit_interval_is_refused():
    import pytest

    from hindsight_memory.core.config import GraphSettings

    for decay in (0.0, 1.0, 1.5, -0.5):
        with pytest.raises(Exception):
            GraphSettings(decay=decay)
