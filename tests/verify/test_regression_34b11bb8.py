def test_observations_field_has_paper_description():
    from hindsight_memory.prompting.schemas import ObservationExtractionResponse

    prop = ObservationExtractionResponse.model_json_schema()["properties"]["observations"]
    assert prop.get("description") == "List of observations about entity"
