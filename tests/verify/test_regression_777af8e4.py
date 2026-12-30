def test_official_setting_reaches_the_benchmark_judge():
    from datetime import UTC, datetime

    from hindsight_memory.core.config import Fidelity, Settings
    from hindsight_memory.official.memory import OfficialHindsightMemory as HindsightMemory
    from hindsight_memory.official import benchmark
    from hindsight_memory.evaluation import datasets
    from hindsight_memory.prompting.schemas import FactExtractionResponse
    from hindsight_memory.official.prompting.schemas import Verdict
    from hindsight_memory.official.stores import OfficialInProcessMemoryStore as InProcessMemoryStore
    from hindsight_memory.tempr.retrieval import RecallTools
    from hindsight_memory.testing.fakes import OverlapReranker, ScriptedLanguageModel, WordCounter, WordEmbedder
    from hindsight_memory.timeline.date_ranges import DateRangeParser

    now = datetime(2024, 1, 1, tzinfo=UTC)
    session = datasets.BenchmarkSession(session_id="s", transcript="Alice: I moved to Oslo.", held_at=now)
    question = datasets.BenchmarkQuestion(
        question_id="q",
        question="Where?",
        answer="Oslo",
        category="single-session-user",
        asked_at=now,
        is_unanswerable=False,
    )
    case = datasets.BenchmarkCase(case_id="c", sessions=(session,), questions=(question,))
    model = ScriptedLanguageModel("x", {FactExtractionResponse: FactExtractionResponse(facts=[])})
    judge = ScriptedLanguageModel("\\boxed{no}", {Verdict: Verdict(is_correct=True, explanation="")})
    tools = RecallTools(WordEmbedder(4), OverlapReranker(), WordCounter(), DateRangeParser(), lambda: now)
    store = InProcessMemoryStore()
    with HindsightMemory(store, model, tools, Settings(fidelity=Fidelity.OFFICIAL)) as memory:
        answer_case = benchmark.answer_with_memory(memory, 4096, ScriptedLanguageModel("Oslo"))
        (judged,) = benchmark.run_benchmark([case], answer_case, judge)
    assert judged.is_correct
