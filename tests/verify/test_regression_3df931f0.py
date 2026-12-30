def test_extraction_asks_for_first_person_experience_facts():
    from datetime import UTC, datetime

    from hindsight_memory.tempr.extraction import Conversation, FactExtractor
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    model = ScriptedLanguageModel()
    when = datetime(2025, 6, 10, 12, tzinfo=UTC)
    FactExtractor(model).extract_facts(Conversation("User: Where should I hike?\nAssistant: Try Yosemite.", when))
    (prompt,) = model.prompts
    text = " ".join((prompt.system + " " + prompt.user).lower().replace("-", " ").split())
    assert "first person" in text
