def test_official_reflect_with_options_leaves_observations_out():
    from datetime import UTC, datetime

    from hindsight_memory.core.config import Fidelity, Settings
    from hindsight_memory.core.profile import BankProfile
    from hindsight_memory.core.records import Network
    from hindsight_memory.official.memory import OfficialHindsightMemory as HindsightMemory
    from hindsight_memory.official.stores import OfficialInProcessMemoryStore as InProcessMemoryStore
    from hindsight_memory.tempr.extraction import NarrativeFact
    from hindsight_memory.tempr.retention import FactRecorder
    from hindsight_memory.tempr.retrieval import RecallOptions, RecallTools
    from hindsight_memory.testing.fakes import OverlapReranker, WordCounter, WordEmbedder
    from hindsight_memory.timeline.date_ranges import DateRangeParser

    class Model:
        def write_text(self, prompt):
            return "An answer."

        def write_structured(self, prompt, schema):
            return schema.model_validate({"opinions": []})

    now = datetime(2024, 6, 10, tzinfo=UTC)
    embedder = WordEmbedder(4)
    tools = RecallTools(embedder, OverlapReranker(), WordCounter(), DateRangeParser(), lambda: now)
    store = InProcessMemoryStore()
    with HindsightMemory(store, Model(), tools, Settings(fidelity=Fidelity.OFFICIAL)) as memory:
        memory.set_profile("b", BankProfile("Marvin"))
        FactRecorder(store, embedder).record_facts("b", [NarrativeFact("Alice sails", Network.OBSERVATION, now)])
        found = memory.reflect("b", "What about Alice?", options=RecallOptions(asked_at=now)).facts
        assert [each.fact.network for each in found if each.fact.network is Network.OBSERVATION] == []
