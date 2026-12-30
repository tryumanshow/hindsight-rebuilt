def test_official_branch_matches_think_utils():
    from hindsight_memory.official.cara.reflection import reflection_prompt
    from hindsight_memory.core.config import Fidelity
    from hindsight_memory.core.profile import BankProfile, Disposition

    profile = BankProfile("Marvin", Disposition(5, 5, 1, 0.5), "I sail.")
    prompt = reflection_prompt(profile, "Who?", [])
    assert "Be skeptical of claims and look for potential issues or inconsistencies." in prompt.system
    assert "Be direct, express your views confidently" in prompt.system
    assert "Your disposition traits:" in prompt.user
