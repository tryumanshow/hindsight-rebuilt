def test_opinions_field_has_paper_description():
    from hindsight_memory.prompting.schemas import OpinionExtractionResponse

    prop = OpinionExtractionResponse.model_json_schema()["properties"]["opinions"]
    assert prop.get("description") == "List of opinions extracted from text"
