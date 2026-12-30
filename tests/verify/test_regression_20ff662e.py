def test_the_list_carries_the_papers_description():
    from hindsight_memory.prompting.schemas import ObservationExtractionResponse

    field = ObservationExtractionResponse.model_json_schema()["properties"]["observations"]
    assert field.get("description") == "List of observations about entity"
