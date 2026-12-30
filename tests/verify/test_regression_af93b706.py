def test_low_literalism_encourages_abstraction():
    from hindsight_memory.cara.verbalization import describe_disposition
    from hindsight_memory.core.profile import Disposition

    text = describe_disposition(Disposition(skepticism=3, literalism=1, empathy=3, bias_strength=0.5)).lower()
    assert "abstract" in text
