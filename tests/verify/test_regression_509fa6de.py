def test_official_opinion_prompt_is_the_official_text():
    from hindsight_memory.core.config import Fidelity
    from hindsight_memory.official.prompting.prompts import opinion_formation_prompt

    user = opinion_formation_prompt("Q", "A").user
    assert "CORRECT Examples (✓ FIRST-PERSON):" in user
    assert "1. **ALWAYS start with first-person phrases**:" in user
