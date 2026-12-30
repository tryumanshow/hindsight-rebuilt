"""Whole paths from a benchmark file to a saved bank, observations, opinions and accuracy."""

from datetime import UTC, datetime

import pytest
from helpers_flows import (
    WAIT_S,
    answer_prompts,
    entity_kinds,
    make_fact,
    make_memory,
    make_model,
    observed_entity,
    retain_session,
    write_locomo,
    write_longmemeval,
)

WORKS = "Alice works at Google in Mountain View on the AI team"
RECOMMENDED = "I recommended Yosemite National Park to Alice for hiking"
PROFILE_BACKGROUND = "I was born in Texas and have 10 years of startup experience."


def snapshot(store, bank_id):
    """Describe a bank by names and texts, so that ids are free to differ."""
    names = {known.entity.entity_id: known.entity for known in store.list_entities(bank_id)}
    facts = store.list_page(bank_id, "", 1000)
    described = {
        (fact.network, fact.text): (
            fact.mentioned_at,
            fact.occurred,
            fact.confidence,
            fact.context,
            fact.access_count,
            frozenset(names[entity_id].name for entity_id in fact.entity_ids),
        )
        for fact in facts
    }
    vectors = {(fact.network, fact.text): list(fact.embedding) for fact in facts}
    entities = {(entity.name, entity.entity_type, entity.last_seen) for entity in names.values()}
    return described, vectors, entities


def causal_links(store, bank_id):
    """List the causal links between world facts as pairs of texts."""
    from hindsight_memory.core.records import LinkKind, Network
    from hindsight_memory.store.contract import SearchScope

    texts = {fact.fact_id: fact.text for fact in store.list_page(bank_id, "", 1000)}
    scope = SearchScope(bank_id=bank_id, network=Network.WORLD, period=None)
    return {
        (texts[link.source_id], texts[link.target_id], link.relation, link.weight)
        for link in store.list_links(scope, list(texts), 1000)
        if link.kind is LinkKind.CAUSAL
    }


def test_flow_datasets_bank_files_keeps_the_whole_bank(tmp_path):
    """A bank built from LongMemEval sessions survives a file: all four networks, links, profile, recall.

    Retain gives "the updated four-network memory structure". Recall keeps its own rules after loading:
    "greedily selecting the top-ranked facts until the budget is exhausted".
    """
    from hindsight_memory.core.config import Effort
    from hindsight_memory.core.profile import BankProfile, Disposition
    from hindsight_memory.core.records import CausalRelation, Network
    from hindsight_memory.evaluation.datasets import load_longmemeval
    from hindsight_memory.prompting.schemas import ExtractedCause, FormedOpinion
    from hindsight_memory.store.bank_files import load_bank, save_bank
    from hindsight_memory.store.in_process import InProcessMemoryStore
    from hindsight_memory.tempr.retrieval import RecallOptions
    from hindsight_memory.testing.fakes import WordCounter

    person, organization, _ = entity_kinds()
    question = "Where does Alice work?"
    path = write_longmemeval(
        tmp_path / "longmemeval.json",
        [
            {
                "id": "q1",
                "type": "single-session-user",
                "question": question,
                "answer": "Google",
                "sessions": [
                    ("2023/05/20 (Sat) 02:21", "I am Alice and I just joined Google."),
                    ("2023/05/28 (Sun) 10:05", "Which park should I hike in?"),
                ],
            }
        ],
    )
    (case,) = load_longmemeval(path)
    moved = make_fact(
        "Alice moved to Mountain View",
        [("Alice", person)],
        causes=[ExtractedCause(target_fact_index=0, relation_type=CausalRelation.CAUSED_BY, strength=0.4)],
        occurred="2023-05-19T00:00:00+00:00",
    )
    model = make_model(
        {
            "just joined Google": [make_fact(WORKS, [("Alice", person), ("Google", organization)]), moved],
            "Which park": [make_fact(RECOMMENDED, [("Alice", person)], fact_type="experience")],
        },
        text_answer="Alice works at Google, a fine place.",
        opinions=[FormedOpinion(opinion="I think Alice is reliable", confidence=0.7, reasoning="She delivers")],
        observe=lambda prompt: [f"{observed_entity(prompt)} is known to the bank"],
    )
    profile = BankProfile(
        name="Hindsight",
        disposition=Disposition(skepticism=1, literalism=2, empathy=5, bias_strength=0.2),
        background=PROFILE_BACKGROUND,
    )
    saved_store, loaded_store = InProcessMemoryStore(), InProcessMemoryStore()
    bank_file = tmp_path / "bank.file"
    options = RecallOptions(effort=Effort.MID, networks=tuple(Network), asked_at=case.questions[0].asked_at)

    with make_memory(saved_store, model) as memory:
        memory.set_profile("before", profile)
        for session in case.sessions:
            retain_session(memory, "before", session)
        memory.reflect("before", question, 200, options)
        assert memory.wait_for_observations(WAIT_S)

        # The "access count" is part of a memory unit, so make one differ from the rest.
        counted = saved_store.list_page("before", "", 1000)[0].fact_id
        saved_store.count_access("before", [counted])

        described, vectors, entities = snapshot(saved_store, "before")
        links = causal_links(saved_store, "before")
        saved_count = save_bank(memory.store, "before", bank_file)
        assert load_bank(loaded_store, "after", bank_file) == saved_count

        # The bank that went in was a full one: no network is empty.
        assert {network for network, _ in described} == set(Network)
        held = [session.held_at for session in case.sessions]
        assert {row[0] for (network, _), row in described.items() if network is Network.WORLD} == {held[0]}
        assert {row[0] for (network, _), row in described.items() if network is Network.EXPERIENCE} == {held[1]}
        for (network, _), row in described.items():
            assert row[2] == (pytest.approx(0.7) if network is Network.OPINION else None)
        # Decided: a causal link weighs 1.0 whatever strength the model gave.
        assert [weight for *_, weight in links] == [1.0]

        loaded_described, loaded_vectors, loaded_entities = snapshot(loaded_store, "after")
        assert loaded_described == described
        assert loaded_entities == entities
        for key, vector in vectors.items():
            assert loaded_vectors[key] == pytest.approx(vector, abs=1e-6)
        assert causal_links(loaded_store, "after") == links
        assert loaded_store.get_profile("after") == profile

        with make_memory(loaded_store, model) as restored:
            for budget in (20, 1000):
                first = memory.recall("before", question, budget, options)
                second = restored.recall("after", question, budget, options)
                scores = [ranked.score for ranked in second]
                assert scores == sorted(scores, reverse=True)
                assert sum(WordCounter().count_tokens(ranked.fact.text) for ranked in second) <= budget
                if budget == 1000:  # nothing is cut, so equal scores may come in any order
                    assert {r.fact.text: pytest.approx(r.score) for r in first} == {
                        r.fact.text: r.score for r in second
                    }
                    assert any(WORKS in ranked.fact.text for ranked in second)


def test_flow_datasets_observations_follow_every_new_session(tmp_path):
    """LoCoMo sessions about Alice give one profile that is rebuilt, not piled up.

    "When new facts mentioning entity e are retained, a background task is triggered to recompute".
    """
    from hindsight_memory.core.config import Effort
    from hindsight_memory.core.profile import BankProfile, Disposition
    from hindsight_memory.core.records import Network
    from hindsight_memory.evaluation.datasets import load_locomo
    from hindsight_memory.prompting.schemas import FormedOpinion
    from hindsight_memory.store.in_process import InProcessMemoryStore
    from hindsight_memory.tempr.retrieval import RecallOptions

    person, organization, _ = entity_kinds()
    early = "Alice is a software engineer at Google"
    late = "Alice is a software engineer at Google who hikes"
    opinion = "I think Alice is dependable"
    path = write_locomo(
        tmp_path / "locomo.json",
        [
            ("3:40 pm on 4 May, 2023", "I started at Google this week."),
            ("10:05 am on 28 May, 2023", "Where should I go hiking?"),
        ],
        [("Where does Alice work?", "Google", 1)],
    )
    (case,) = load_locomo(path)
    assert [session.held_at for session in case.sessions] == [
        datetime(2023, 5, 4, 15, 40, tzinfo=UTC),
        datetime(2023, 5, 28, 10, 5, tzinfo=UTC),
    ]

    def observe(prompt):
        if observed_entity(prompt) != "Alice":
            return []
        return [late if RECOMMENDED in prompt.user else early]

    model = make_model(
        {
            "started at Google": [make_fact(WORKS, [("Alice", person), ("Google", organization)])],
            "go hiking": [make_fact(RECOMMENDED, [("Alice", person)], fact_type="experience")],
        },
        text_answer="Alice is dependable.",
        opinions=[FormedOpinion(opinion=opinion, confidence=0.7, reasoning="She keeps her word")],
        observe=observe,
    )
    store = InProcessMemoryStore()

    def alice_observations():
        alice = [known.entity for known in store.list_entities("bank") if known.entity.name == "Alice"]
        assert len(alice) == 1  # both sessions resolve to the same canonical entity
        return store.list_facts_about("bank", [alice[0].entity_id], [Network.OBSERVATION])

    with make_memory(store, model) as memory:
        disposition = Disposition(skepticism=5, literalism=5, empathy=1, bias_strength=1.0)
        memory.set_profile("bank", BankProfile("Hindsight", disposition, PROFILE_BACKGROUND))
        retain_session(memory, "bank", case.sessions[0])
        assert memory.wait_for_observations(WAIT_S)
        assert [fact.text for fact in alice_observations()] == [early]

        memory.reflect("bank", case.questions[0].question, 200)
        retain_session(memory, "bank", case.sessions[1])
        assert memory.wait_for_observations(WAIT_S)
        (observation,) = alice_observations()
        assert observation.text == late
        assert observation.network is Network.OBSERVATION
        # "Observations do not carry confidence scores"
        assert observation.confidence is None

        requests = [prompt for prompt in model.prompts if observed_entity(prompt) == "Alice"]
        # "the set of all facts that mention entity e", old and new
        assert WORKS in requests[-1].user
        assert RECOMMENDED in requests[-1].user
        for prompt in requests:
            # "without opinions or behavioral profile influence"
            assert "without opinions or behavioral profile influence" in " ".join(prompt.system.split())
            assert opinion not in prompt.user
            assert PROFILE_BACKGROUND not in prompt.system + prompt.user

        only_profiles = RecallOptions(effort=Effort.MID, networks=(Network.OBSERVATION,), asked_at=None)
        recalled = memory.recall("bank", "Tell me about Alice", 200, only_profiles)
        assert [ranked.fact.text for ranked in recalled] == [late]


def test_flow_datasets_opinions_move_along_the_paper_trajectory(tmp_path):
    """Sessions move the opinion on Python from 0.70 to 0.85 to 0.55, as in Eq. 28 to 30.

    "opinions become trajectories rather than static labels". our decision fixes the step at 0.15.
    """
    from hindsight_memory.core.profile import BankProfile, Disposition
    from hindsight_memory.core.records import Network
    from hindsight_memory.evaluation.datasets import load_longmemeval
    from hindsight_memory.prompting.schemas import (
        Assessment,
        AssessmentResponse,
        EvidenceAssessment,
        FormedOpinion,
    )
    from hindsight_memory.store.in_process import InProcessMemoryStore

    _, _, product = entity_kinds()
    first_opinion = "Python is the best general-purpose language for data science"
    last_opinion = "Python is strong for data science but has trade-offs"
    libraries = "Python has libraries like pandas"
    ecosystem = "Python has the dominant ecosystem in AI and ML"
    rivals = "Python loses ground to Julia and Rust in certain domains"
    question = "Which language is best for data science?"
    answer = "Python, because of its libraries."
    path = write_longmemeval(
        tmp_path / "longmemeval.json",
        [
            {
                "id": "q1",
                "type": "single-session-preference",
                "question": question,
                "answer": "Python",
                "sessions": [
                    ("2023/05/01 (Mon) 09:00", "I use pandas daily."),
                    ("2023/05/10 (Wed) 09:00", "Every model ships for it first."),
                    ("2023/05/20 (Sat) 09:00", "My team is moving away from it."),
                ],
            }
        ],
    )
    (case,) = load_longmemeval(path)

    def assess(prompt):
        contradicted = rivals in prompt.system + prompt.user
        verdict = Assessment.CONTRADICT if contradicted else Assessment.REINFORCE
        return AssessmentResponse(
            assessments=[EvidenceAssessment(fact_index=0, assessment=verdict)],
            revised_opinion=last_opinion if contradicted else None,
        )

    model = make_model(
        {
            "pandas daily": [make_fact(libraries, [("Python", product)])],
            "ships for it first": [make_fact(ecosystem, [("Python", product)])],
            "moving away": [make_fact(rivals, [("Python", product)])],
        },
        text_answer=answer,
        opinions=[FormedOpinion(opinion=first_opinion, confidence=0.70, reasoning="Its libraries")],
        assess=assess,
    )
    store = InProcessMemoryStore()
    with make_memory(store, model) as memory:
        disposition = Disposition(skepticism=3, literalism=3, empathy=3, bias_strength=0.5)
        memory.set_profile("bank", BankProfile("Hindsight", disposition, PROFILE_BACKGROUND))
        assert retain_session(memory, "bank", case.sessions[0]).revised_opinions == ()
        assert list(memory.list_opinions("bank")) == []

        reflection = memory.reflect("bank", question, 200)
        assert reflection.answer == answer
        assert any(libraries in ranked.fact.text for ranked in reflection.facts)
        (formed,) = reflection.new_opinions
        assert formed.network is Network.OPINION
        assert first_opinion in formed.text
        assert formed.confidence == pytest.approx(0.70)
        # Eq. 24: "the set of entities mentioned in the opinion"
        (python,) = [known.entity for known in store.list_entities("bank") if known.entity.name == "Python"]
        assert python.entity_id in formed.entity_ids
        # Decided: the opinion request carries the question and the answer just given.
        (request,) = [prompt for prompt in model.prompts if "ANSWER PROVIDED" in prompt.user]
        assert question in request.user
        assert answer in request.user

        for session, confidence, text in [
            (case.sessions[1], 0.85, first_opinion),
            (case.sessions[2], 0.55, last_opinion),
        ]:
            (revised,) = retain_session(memory, "bank", session).revised_opinions
            (current,) = memory.list_opinions("bank")
            for opinion in (revised, current):
                assert opinion.confidence == pytest.approx(confidence)
                assert text in opinion.text
                assert opinion.network is Network.OPINION
        assert first_opinion not in current.text


def script_judge():
    """Judge by the response alone: one that says Paris is wrong, in either form of reply."""
    from hindsight_memory.official.prompting.schemas import Verdict
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    def is_right(prompt):
        return "Paris" not in prompt.user

    return ScriptedLanguageModel(
        text_answer=lambda prompt: "It was compared. \\boxed{" + ("yes" if is_right(prompt) else "no") + "}",
        structured_answers={Verdict: lambda prompt: Verdict(is_correct=is_right(prompt), explanation="compared")},
    )


LONGMEMEVAL_CASES = [
    {
        "id": "q-job",
        "type": "single-session-user",
        "question": "Where does Alice work?",
        "answer": "Google",
        "sessions": [
            ("2023/05/20 (Sat) 02:21", "I just joined Google."),
            ("2023/05/21 (Sun) 08:00", "My desk faces the garden."),
        ],
    },
    {
        "id": "q-trip",
        "type": "temporal-reasoning",
        "question": "How many days did the Oslo trip last?",
        "answer": "18 days",
        "sessions": [("2023/05/22 (Mon) 11:30", "I came back from Oslo.")],
    },
    {
        "id": "q-dog_abs",
        "type": "single-session-user",
        "question": "What is the name of my dog?",
        "answer": "The user never mentioned a dog.",
        "sessions": [("2023/05/23 (Tue) 17:45", "My cat is called Tom.")],
    },
]
LONGMEMEVAL_FACTS = {
    "just joined Google": WORKS,
    "faces the garden": "Alice has a desk that faces the garden",
    "back from Oslo": "Alice spent 18 days in Oslo",
    "called Tom": "Alice has a cat called Tom",
}
LONGMEMEVAL_ANSWERS = {
    "Where does Alice work?": "She works at Google.",
    "How many days did the Oslo trip last?": "She was in Paris.",
    "What is the name of my dog?": "You never told me about a dog.",
}


def say_answer(answers):
    """Answer a request with the response scripted for the question it holds."""
    return lambda prompt: next((said for asked, said in answers.items() if asked in prompt.user), "")


def memory_model(facts, answers):
    """Script the memory's own model with one fact about Alice per phrase."""
    person, _, _ = entity_kinds()
    script = {phrase: [make_fact(what, [("Alice", person)])] for phrase, what in facts.items()}
    return make_model(script, text_answer=say_answer(answers))


@pytest.mark.parametrize("has_own_answerer", [False, True])
def test_flow_datasets_benchmark_scores_longmemeval(tmp_path, has_own_answerer):
    """Three LongMemEval cases run from file to accuracy, each on a memory of its own.

    "present both the generated response and the ground truth answer to a separate judge LLM".
    Decided: the model that answers can differ from the one behind the memory.
    """
    from hindsight_memory.evaluation.benchmark import (
        BENCHMARK_DISPOSITION,
        answer_with_memory,
        measure_accuracy,
        run_benchmark,
    )
    from hindsight_memory.evaluation.datasets import load_longmemeval
    from hindsight_memory.store.in_process import InProcessMemoryStore
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    profiles = []

    class RecordingStore(InProcessMemoryStore):
        def save_profile(self, bank_id, profile, expected=None):
            profiles.append(profile)
            return super().save_profile(bank_id, profile, expected)

    cases = load_longmemeval(write_longmemeval(tmp_path / "longmemeval.json", LONGMEMEVAL_CASES))
    assert [case.questions[0].is_unanswerable for case in cases] == [False, False, True]
    model = memory_model(LONGMEMEVAL_FACTS, LONGMEMEVAL_ANSWERS)
    own_answerer = ScriptedLanguageModel(text_answer=say_answer(LONGMEMEVAL_ANSWERS))
    judge = script_judge()
    with make_memory(RecordingStore(), model) as memory:
        answer_case = answer_with_memory(memory, 8192, own_answerer if has_own_answerer else None)
        judged = run_benchmark(cases, answer_case, judge)

    assert [(row.question_id, row.category, row.response, row.is_correct) for row in judged] == [
        ("q-job", "single-session-user", "She works at Google.", True),
        ("q-trip", "temporal-reasoning", "She was in Paris.", False),
        ("q-dog_abs", "single-session-user", "You never told me about a dog.", True),
    ]

    # "neutral behavioral profiles" (all 3) "and low bias strength (0.2)"
    traits = BENCHMARK_DISPOSITION
    assert (traits.skepticism, traits.literalism, traits.empathy, traits.bias_strength) == (3, 3, 3, 0.2)
    assert profiles
    assert all(profile.disposition == traits for profile in profiles)

    # Every answer rests on the sessions of its own case and on no other.
    answering, silent = (own_answerer, model) if has_own_answerer else (model, own_answerer)
    for case in LONGMEMEVAL_CASES:
        said = " ".join(text for _, text in case["sessions"])
        (request,) = answer_prompts(answering, case["question"])
        assert answer_prompts(silent, case["question"]) == []
        for phrase, what in LONGMEMEVAL_FACTS.items():
            assert (what in request.user) == (phrase in said)

    # The judge sees question, truth and response once each, in the words for that kind of question.
    assert len(judge.prompts) == len(cases)
    for case, prompt in zip(LONGMEMEVAL_CASES, judge.prompts, strict=True):
        assert prompt.temperature == 0.0
        for part in (case["question"], case["answer"], LONGMEMEVAL_ANSWERS[case["question"]]):
            assert part in prompt.user
    assert ["off-by-one" in prompt.user for prompt in judge.prompts] == [False, True, False]
    assert ["unanswerable question" in prompt.user for prompt in judge.prompts] == [False, False, True]

    # Tables 3 and 4: "by question type and overall". Overall is a mean over questions, not over types.
    accuracy = measure_accuracy(judged)
    full = accuracy.pop("single-session-user")
    assert full in (1.0, 100.0)
    assert accuracy.pop("temporal-reasoning") == 0.0
    assert list(accuracy.values()) == [pytest.approx(full * 2 / 3)]


def test_flow_datasets_benchmark_retains_locomo_sessions_once(tmp_path):
    """Several LoCoMo questions share one conversation, whose sessions are extracted once each.

    "we process each conversation session through TEMPR's extraction pipeline".
    """
    from hindsight_memory.evaluation.benchmark import answer_with_memory, run_benchmark
    from hindsight_memory.evaluation.datasets import load_locomo
    from hindsight_memory.store.in_process import InProcessMemoryStore

    facts = {"just joined Google": WORKS, "back from Oslo": "Alice spent 18 days in Oslo"}
    answers = {
        "Where does Alice work?": "She works at Google.",
        "When was Alice in Oslo?": "She was in Paris.",
        "What did Alice do before the trip?": "She joined Google.",
    }
    path = write_locomo(
        tmp_path / "locomo.json",
        [
            ("3:40 pm on 4 May, 2023", "I just joined Google."),
            ("10:05 am on 28 May, 2023", "I came back from Oslo."),
        ],
        [
            ("Where does Alice work?", "Google", 1),
            ("When was Alice in Oslo?", "May 2023", 2),
            ("What did Alice do before the trip?", "Joined Google", 2),
        ],
    )
    cases = load_locomo(path)
    model = memory_model(facts, answers)
    with make_memory(InProcessMemoryStore(), model) as memory:
        judged = run_benchmark(cases, answer_with_memory(memory, 4096, None), script_judge())

    assert [row.response for row in judged] == list(answers.values())
    assert [row.is_correct for row in judged] == [True, False, True]
    assert [row.question_id for row in judged] == [asked.question_id for asked in cases[0].questions]
    assert len({row.question_id for row in judged}) == 3
    assert judged[1].category == judged[2].category != judged[0].category
    for phrase in facts:
        assert len([prompt for prompt in model.prompts if phrase in prompt.system + prompt.user]) == 1
    for question in answers:
        (request,) = answer_prompts(model, question)
        assert all(what in request.user for what in facts.values())


def test_flow_datasets_benchmark_full_context_reads_every_session(tmp_path):
    """The baseline gives its model all sessions of the case, and only those.

    "pass the entire conversation history to the model as raw context without any structured memory".
    """
    from hindsight_memory.evaluation.benchmark import answer_with_full_context, run_benchmark
    from hindsight_memory.evaluation.datasets import load_longmemeval
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    cases = load_longmemeval(write_longmemeval(tmp_path / "longmemeval.json", LONGMEMEVAL_CASES))
    answerer = ScriptedLanguageModel(text_answer=say_answer(LONGMEMEVAL_ANSWERS))
    judged = run_benchmark(cases, answer_with_full_context(answerer), script_judge())

    assert [row.response for row in judged] == list(LONGMEMEVAL_ANSWERS.values())
    assert [row.is_correct for row in judged] == [True, False, True]
    assert len(answerer.prompts) == len(cases)
    for case, prompt in zip(LONGMEMEVAL_CASES, answerer.prompts, strict=True):
        assert case["question"] in prompt.user
        for other in LONGMEMEVAL_CASES:
            for _, said in other["sessions"]:
                assert (said in prompt.system + prompt.user) == (other is case)
