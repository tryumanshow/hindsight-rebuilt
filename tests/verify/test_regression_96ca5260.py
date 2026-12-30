def test_step_outside_open_interval_is_refused():
    import pytest
    from hindsight_memory.cara.opinions import update_confidence
    from hindsight_memory.prompting.schemas import Assessment

    for step in (0.0, 1.0):
        with pytest.raises(Exception):
            update_confidence(0.5, Assessment.REINFORCE, step)
