def test_reflect_updates_stale_observations():
    from datetime import UTC, datetime

    from hindsight_memory.core.profile import BankProfile
    from hindsight_memory.core.records import EntityType, Network
    from hindsight_memory.engine.memory import HindsightMemory
    from hindsight_memory.graph.entity_resolution import Mention
    from hindsight_memory.store.in_process import InProcessMemoryStore
    from hindsight_memory.tempr.extraction import NarrativeFact
    from hindsight_memory.tempr.retention import FactRecorder
    from hindsight_memory.tempr.retrieval import RecallTools
    from hindsight_memory.testing.fakes import OverlapReranker, WordCounter, WordEmbedder
    from hindsight_memory.timeline.date_ranges import DateRangeParser

    class Model:
        def write_text(self, prompt):
            return "An answer."

        def write_structured(self, prompt, schema):
            if "observations" in schema.model_fields:
                return schema.model_validate({"observations": [{"observation": "Alice sails"}]})
            return schema.model_validate({"opinions": []})

    now = datetime(2024, 6, 10, tzinfo=UTC)
    embedder = WordEmbedder(4)
    tools = RecallTools(embedder, OverlapReranker(), WordCounter(), DateRangeParser(), lambda: now)
    store = InProcessMemoryStore()
    with HindsightMemory(store, Model(), tools) as memory:
        memory.set_profile("b", BankProfile("Marvin"))
        fact = NarrativeFact("Alice sails", Network.WORLD, now, mentions=(Mention("Alice", EntityType.PERSON, now),))
        FactRecorder(store, embedder).record_facts("b", [fact])
        memory.reflect("b", "What about Alice?")
        assert memory.wait_for_observations(10)
        assert any(each.network is Network.OBSERVATION for each in store.list_page("b", "", 99))
