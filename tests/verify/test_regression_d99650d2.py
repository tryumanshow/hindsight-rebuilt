def test_the_list_carries_the_papers_description():
    from hindsight_memory.prompting.schemas import OpinionExtractionResponse

    field = OpinionExtractionResponse.model_json_schema()["properties"]["opinions"]
    assert field.get("description") == "List of opinions extracted from text"
