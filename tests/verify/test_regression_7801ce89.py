def test_memory_system_runs_on_gpt_oss_120b(monkeypatch):
    from argparse import Namespace
    from hindsight_memory.adapters.language_models import ClaudeLanguageModel
    from hindsight_memory.app import command

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    model = command._open_model(Namespace(claude_code=False, model="gpt-oss-120b"))
    assert not isinstance(model, ClaudeLanguageModel)
