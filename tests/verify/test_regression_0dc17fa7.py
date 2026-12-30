def test_new_information_wins_only_when_appropriate():
    from hindsight_memory.cara.backgrounds import merge_background
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    model = ScriptedLanguageModel("I was born in Texas.")
    merge_background(model, "I was born in Colorado.", "You were born in Texas.")
    merge = model.prompts[-1]
    assert "appropriate" in f"{merge.system} {merge.user}".lower()
