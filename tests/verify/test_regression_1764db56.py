def test_step_must_be_strictly_between_0_and_1():
    import pytest
    from hindsight_memory.cara.opinions import update_confidence
    from hindsight_memory.prompting.schemas import Assessment

    for step in (0.0, 1.0):
        with pytest.raises(Exception):
            update_confidence(0.5, Assessment.REINFORCE, step)
