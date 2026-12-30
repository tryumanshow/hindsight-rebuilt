def test_official_user_message_numbers_the_chunk():
    from datetime import UTC, datetime

    from hindsight_memory.core.config import Fidelity
    from hindsight_memory.prompting.schemas import FactExtractionResponse
    from hindsight_memory.tempr.extraction import Conversation
    from hindsight_memory.official.tempr.extraction import OfficialFactExtractor as FactExtractor
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    model = ScriptedLanguageModel(structured_answers={FactExtractionResponse: FactExtractionResponse(facts=[])})
    FactExtractor(model).extract_facts(Conversation("Alice: hi.", datetime(2024, 6, 12, tzinfo=UTC)))
    assert "Chunk: 1/1" in model.prompts[0].user
