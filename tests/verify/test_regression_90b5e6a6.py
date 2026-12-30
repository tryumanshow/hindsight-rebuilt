def test_month_precision_still_gives_a_range():
    from datetime import UTC, datetime

    from hindsight_memory.prompting.schemas import ExtractedFact, FactExtractionResponse
    from hindsight_memory.tempr.extraction import Conversation, FactExtractor
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    fact = ExtractedFact(
        what="Alice moved",
        when="March 2024",
        where="N/A",
        who="Alice",
        why="N/A",
        fact_type="world",
        fact_kind="event",
        occurred_start="2024-03",
        occurred_end="2024-03",
    )
    model = ScriptedLanguageModel(structured_answers={FactExtractionResponse: FactExtractionResponse(facts=[fact])})
    conversation = Conversation("Alice: I moved in March.", datetime(2024, 6, 12, tzinfo=UTC))

    (found,) = FactExtractor(model).extract_facts(conversation)

    assert found.occurred is not None
    assert (found.occurred.start.year, found.occurred.start.month) == (2024, 3)
