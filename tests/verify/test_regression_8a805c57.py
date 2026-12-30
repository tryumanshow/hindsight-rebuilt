def test_memory_system_runs_on_gpt_oss_120b():
    from argparse import Namespace
    from hindsight_memory.app.command import _open_model
    model = _open_model(Namespace(claude_code=False, model='gpt-oss-120b'))
    assert 'claude' not in type(model).__name__.lower()
