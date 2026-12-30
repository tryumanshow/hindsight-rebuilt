def test_prompt_asks_to_keep_the_flow_of_the_interaction():
    from datetime import UTC, datetime

    from hindsight_memory.prompting.prompts import fact_extraction_prompt

    prompt = fact_extraction_prompt("Bob: Beach Beats? Alice: Yes.", datetime(2024, 6, 12, tzinfo=UTC), "a chat")
    text = (prompt.system + prompt.user).lower()
    assert "flow" in text
    assert "narrative" in text
