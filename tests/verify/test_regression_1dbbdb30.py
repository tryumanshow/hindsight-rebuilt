def test_first_snippet_is_asked_to_be_concise():
    from hindsight_memory.cara.backgrounds import merge_background
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    model = ScriptedLanguageModel("I am a creative engineer.")
    merge_background(model, "", "You are a creative engineer. " * 60)
    sent = " ".join(f"{p.system} {p.user}" for p in model.prompts).lower()
    assert "concise" in sent or "characters" in sent
