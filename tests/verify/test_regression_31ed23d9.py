def test_first_background_has_a_length_target():
    from hindsight_memory.cara.backgrounds import merge_background
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    model = ScriptedLanguageModel("I am a creative engineer.")
    merge_background(model, "", "You are a creative engineer. " * 60)
    sent = " ".join(f"{p.system} {p.user}" for p in model.prompts).lower()
    assert "characters" in sent or "concise" in sent
