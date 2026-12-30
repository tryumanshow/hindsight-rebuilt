def test_official_none_reply_falls_back_to_snippet():
    from hindsight_memory.official.cara.backgrounds import merge_background
    from hindsight_memory.core.config import Fidelity
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    # official-old bank_utils.py:360-361: a reply of 'none' is replaced by the new info
    model = ScriptedLanguageModel("none")
    assert merge_background(model, "I bake.", "You sail") == "You sail"
