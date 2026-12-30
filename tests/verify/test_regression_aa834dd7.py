def test_prompt_asks_for_narrative_facts_that_keep_the_flow():
    from datetime import UTC, datetime
    from hindsight_memory.prompting.prompts import fact_extraction_prompt

    prompt = fact_extraction_prompt("Alice: hi\nBob: hello", datetime(2024, 6, 12, tzinfo=UTC), "")
    text = (prompt.system + "\n" + prompt.user).lower()
    assert "narrative" in text
    assert "flow" in text
