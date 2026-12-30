def test_merge_applies_to_an_empty_background():
    from hindsight_memory.cara.backgrounds import merge_background
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    model = ScriptedLanguageModel(lambda p: "I merged." if "merge" in p.user.lower() else "I rewrote.")
    assert merge_background(model, "", "You bake.") == "I merged."
