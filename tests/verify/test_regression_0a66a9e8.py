def test_official_prompt_keeps_the_official_blank_lines():
    from datetime import UTC, datetime
    from hindsight_memory.core.config import Fidelity
    from hindsight_memory.official.prompting.prompts import fact_extraction_prompt

    prompt = fact_extraction_prompt("x", datetime(2024, 6, 9, 15, tzinfo=UTC), "")
    assert prompt.user.startswith("Extract facts from the following text chunk.\n\n\nChunk: 1/1\n")
    assert "those are extracted separately.\n\n\n\n\u2550" in prompt.system
