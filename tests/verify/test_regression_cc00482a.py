def test_high_empathy_asks_for_face_saving_language():
    import re

    from hindsight_memory.cara.verbalization import describe_disposition
    from hindsight_memory.core.profile import Disposition

    text = describe_disposition(Disposition(skepticism=3, literalism=3, empathy=5, bias_strength=0.5)).lower()
    assert re.search(r"face[- ]saving|sav\w+ (\w+ )?face", text)
