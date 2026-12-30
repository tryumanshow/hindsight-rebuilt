def test_empty_background_is_still_merged():
    from hindsight_memory.cara.backgrounds import merge_background
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    model = ScriptedLanguageModel("I am a creative engineer.")
    merge_background(model, "", "You are a creative engineer")
    assert any("merge" in prompt.user.lower() for prompt in model.prompts)
