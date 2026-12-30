def test_gpt_oss_120b_is_not_sent_to_the_claude_api(monkeypatch):
    from argparse import Namespace
    from hindsight_memory.adapters.language_models import ClaudeLanguageModel
    from hindsight_memory.app import command

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    model = command._open_model(Namespace(claude_code=False, model="gpt-oss-120b"))
    assert not isinstance(model, ClaudeLanguageModel)
