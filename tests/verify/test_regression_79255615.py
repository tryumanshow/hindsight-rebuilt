def test_official_reflect_with_options_still_leaves_observations_out():
    from datetime import UTC, datetime, timedelta
    from hindsight_memory.core.config import Effort, Fidelity, Settings
    from hindsight_memory.core.profile import BankProfile
    from hindsight_memory.core.records import Network
    from hindsight_memory.official.memory import OfficialHindsightMemory as HindsightMemory
    from hindsight_memory.prompting.schemas import (
        ExtractedEntity,
        ExtractedFact,
        FactExtractionResponse,
        FormedOpinion,
        ObservationExtractionResponse,
        ObservationStatement,
        OpinionExtractionResponse,
    )
    from hindsight_memory.official.stores import OfficialInProcessMemoryStore as InProcessMemoryStore
    from hindsight_memory.tempr.extraction import Conversation
    from hindsight_memory.tempr.retrieval import RecallOptions, RecallTools
    from hindsight_memory.testing.fakes import OverlapReranker, ScriptedLanguageModel, WordCounter, WordEmbedder
    from hindsight_memory.timeline.date_ranges import DateRangeParser

    now = datetime(2024, 5, 1, tzinfo=UTC)

    def extract(prompt):
        said = prompt.user.split("Alice said ")[-1].split(".")[0]
        fact = ExtractedFact(
            what=f"Alice said {said}",
            when="N/A",
            where="N/A",
            who="N/A",
            why="N/A",
            fact_type="world",
            entities=[ExtractedEntity(text="Alice", type="PERSON")],
        )
        return FactExtractionResponse(facts=[fact])

    def observe(_):
        return ObservationExtractionResponse(observations=[ObservationStatement(observation="Alice talks")])

    formed = OpinionExtractionResponse(
        opinions=[FormedOpinion(opinion="I like Alice", confidence=0.8, reasoning="kind")]
    )
    model = ScriptedLanguageModel(
        "An answer.",
        {FactExtractionResponse: extract, ObservationExtractionResponse: observe, OpinionExtractionResponse: formed},
    )
    store = InProcessMemoryStore()
    tools = RecallTools(WordEmbedder(4), OverlapReranker(), WordCounter(), DateRangeParser(), lambda: now)
    with HindsightMemory(store, model, tools, Settings(fidelity=Fidelity.OFFICIAL)) as memory:
        memory.set_profile("b", BankProfile("Marvin"))
        for number in range(5):
            memory.retain("b", Conversation("Alice said hello.", now + timedelta(days=2 * number)))
        stored = [f for f in memory.store.list_page("b", "", 99) if f.network is Network.OBSERVATION]
        assert stored, "setup: official mode should have written an observation"
        found = memory.reflect("b", "What did Alice say?", options=RecallOptions(effort=Effort.MID)).facts
    assert Network.OBSERVATION not in {ranked.fact.network for ranked in found}
