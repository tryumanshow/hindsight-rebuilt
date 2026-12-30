def test_fact_type_has_the_three_values_of_the_schema():
    from hindsight_memory.prompting.schemas import ExtractedFact

    enum = ExtractedFact.model_json_schema()["properties"]["fact_type"]["enum"]
    assert sorted(enum) == ["experience", "opinion", "world"]
