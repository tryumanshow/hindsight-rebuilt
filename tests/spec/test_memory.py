"""The memory as a whole: retain, recall, reflect over four networks."""

from collections import Counter
from datetime import timedelta

import numpy as np
import pytest
from helpers_memory import (
    BANK,
    JUNE_8,
    NOW,
    RecordingReranker,
    TopicEmbedder,
    every_fact,
    extracted,
    make_memory,
    make_profile,
    make_tools,
    only,
    scripted_model,
    talk,
    world_scope,
)
from hypothesis import given, settings
from hypothesis import strategies as st

QUESTION = "What do you think about Python?"
PYTHON = "Python is the best general-purpose language for data science"
QUALIFIED = "Python is strong for data science but has trade-offs"
CONFIDENCES = st.lists(st.floats(0, 1), max_size=4)


def python_memory():
    """A bank whose opinion on Python can be formed, reinforced and contradicted."""
    from hindsight_memory.prompting.schemas import Assessment

    model = scripted_model(
        facts={
            "talk one": [extracted("Alice uses Python at Google", names=("Alice",))],
            "talk two": [extracted("Python has the dominant AI ecosystem")],
            "talk three": [extracted("Julia is faster than Python for some work")],
        },
        opinions={"I like Python": [(PYTHON, 0.70)]},
        assessments={
            "Julia is faster": (Assessment.CONTRADICT, QUALIFIED),
            "dominant AI ecosystem": (Assessment.REINFORCE, None),
        },
        observations=["Alice is a software engineer who uses Python"],
        text="I like Python.",
    )
    return make_memory(model, TopicEmbedder("python")), model


def test_the_four_networks():
    """Front matter "four logical networks". Recall "organizes memories into four networks"."""
    from hindsight_memory.core.records import Network
    from hindsight_memory.tempr.retrieval import ALL_NETWORKS

    assert {str(network) for network in Network} == {"world", "experience", "opinion", "observation"}
    assert set(ALL_NETWORKS) == set(Network)
    assert len(ALL_NETWORKS) == 4


def test_three_operations():
    """Front matter "framework supports three core operations".

    3.2 Three Core Operations "four-network memory structure through three core operations".

    §6.1 "centered on three core operations". §6.1 "retain operation stores information".
    §6.1 "reflect operation generates preference-conditioned responses".
    """
    memory, _ = python_memory()
    with memory:
        outcome = memory.retain(BANK, talk("talk one"))
        assert ["Alice uses Python at Google" in fact.text for fact in outcome.facts] == [True]
        assert outcome.revised_opinions == ()
        assert memory.wait_for_observations(10)
        before = {fact.fact_id for fact in every_fact(memory)}
        recalled = memory.recall(BANK, QUESTION, 500, only(outcome.facts[0].network))
        assert [hit.fact.fact_id for hit in recalled] == [outcome.facts[0].fact_id]
        assert {fact.fact_id for fact in every_fact(memory)} == before
        reflection = memory.reflect(BANK, QUESTION)
        assert reflection.answer == "I like Python."
        added = {fact.fact_id for fact in every_fact(memory)} - before
        assert added == {opinion.fact_id for opinion in reflection.new_opinions}
        assert len(added) == 1


def test_a_bank_accumulates_and_stays_its_own():
    """Front matter "incrementally turns conversational streams". Front matter "backed by a structured memory bank".

    3 Hindsight Overview "accumulates interactions encountered over time"
    """
    from hindsight_memory.core.errors import BankNotFoundError

    memory, _ = python_memory()
    with memory:
        memory.set_profile("other", make_profile())
        first = memory.retain(BANK, talk("talk one")).facts
        second = memory.retain(BANK, talk("talk two")).facts
        assert memory.wait_for_observations(10)
        assert {fact.fact_id for fact in (*first, *second)} <= {fact.fact_id for fact in every_fact(memory)}
        assert every_fact(memory, "other") == []
        assert memory.recall("other", QUESTION, 500) == []
        reflection = memory.reflect("other", QUESTION)
        assert reflection.facts == ()
        assert list(memory.list_opinions(BANK)) == []
        with pytest.raises(BankNotFoundError):
            memory.get_profile("nobody")


def test_the_components_do_the_operations():
    """Front matter "ties together two components". 3.3 Component Architecture "realizes the retain and recall stages".

    3.3 Component Architecture "realizes the reflect stage". §5 "implements the reflect operation"
    """
    from hindsight_memory.cara.opinions import form_opinions
    from hindsight_memory.cara.reflection import answer_query
    from hindsight_memory.core.config import Settings
    from hindsight_memory.store.in_process import InProcessMemoryStore
    from hindsight_memory.tempr.extraction import FactExtractor
    from hindsight_memory.tempr.retention import FactRecorder
    from hindsight_memory.tempr.retrieval import Recaller

    memory, model = python_memory()
    embedder = TopicEmbedder("python")
    store = InProcessMemoryStore()
    store.save_profile(BANK, make_profile())
    narrative = FactExtractor(model).extract_facts(talk("talk one"))
    recorded = FactRecorder(store, embedder).record_facts(BANK, narrative)
    recaller = Recaller(store, make_tools(embedder), Settings())
    hits = recaller.recall(BANK, QUESTION, 500)
    recaller.close()
    assert [hit.fact.fact_id for hit in hits] == [fact.fact_id for fact in recorded]
    answer = answer_query(model, make_profile(), QUESTION, hits)
    formed = form_opinions(model, QUESTION, answer)
    with memory:
        memory.retain(BANK, talk("talk one"))
        reflection = memory.reflect(BANK, QUESTION)
    assert reflection.answer == answer
    assert [(each.opinion, each.confidence) for each in formed] == [(PYTHON, 0.70)]
    assert [hit.fact.text for hit in hits] == [fact.text for fact in recorded]


@pytest.mark.parametrize(
    ("query", "budget", "name"),
    [
        ("", 10, "query"),
        ("  ", 10, "query"),
        (None, 10, "query"),
        (7, 10, "query"),
        ("Alice", 0, "token_budget"),
        ("Alice", -1, "token_budget"),
        ("Alice", 1.5, "token_budget"),
        ("Alice", float("nan"), "token_budget"),
        ("Alice", "10", "token_budget"),
        ("Alice", None, "token_budget"),
    ],
)
@pytest.mark.parametrize("operation", ["recall", "reflect"])
def test_a_wrong_query_or_budget_is_named(operation, query, budget, name):
    """3.2 Three Core Operations "let k denote a token budget"."""
    from hindsight_memory.core.errors import InvalidArgumentError

    memory, _ = python_memory()
    with memory, pytest.raises(InvalidArgumentError, match=name):
        getattr(memory, operation)(BANK, query, budget)


@pytest.mark.parametrize(
    ("transcript", "moment", "name"),
    [("", NOW, "transcript"), (None, NOW, "transcript"), ("talk one", NOW.replace(tzinfo=None), "mentioned_at")],
)
def test_wrong_input_data_is_named(transcript, moment, name):
    """3.2 Three Core Operations "conversational transcripts or documents"."""
    from hindsight_memory.core.errors import InvalidArgumentError

    memory, _ = python_memory()
    with memory, pytest.raises(InvalidArgumentError, match=name):
        memory.retain(BANK, talk(transcript, moment))


@pytest.mark.parametrize("budget", [1, 25, 60, 500])
def test_the_budget_caps_what_comes_back(budget):
    """3.2 Three Core Operations "let k denote a token budget"."""
    from hindsight_memory.core.records import Network
    from hindsight_memory.testing.fakes import WordCounter

    memory, _ = python_memory()
    with memory:
        for transcript in ("talk one", "talk two", "talk three"):
            memory.retain(BANK, talk(transcript))
        hits = memory.recall(BANK, QUESTION, budget, only(Network.WORLD))
    assert sum(WordCounter().count_tokens(hit.fact.text) for hit in hits) <= budget
    assert len(hits) == 3 or budget < 500


def linked_memory():
    """Two facts of one talk that share a person, a day, a topic and a cause."""
    from hindsight_memory.core.records import CausalRelation

    facts = [
        extracted("Alice broke her leg on a hiking trip", names=("Alice",), day=JUNE_8),
        extracted(
            "Alice stopped hiking for the summer",
            "world",
            names=("alice", "Bob"),
            day=JUNE_8 + timedelta(hours=3),
            causes=[(0, CausalRelation.CAUSED_BY)],
        ),
    ]
    model = scripted_model(facts={"the hike": facts})
    embedder = TopicEmbedder("hiking")
    return make_memory(model, embedder), model, embedder


def test_retain_builds_the_graph():
    """Front matter "extracting narrative facts with temporal ranges".

    Retain "canonical entities, and graph links".

    Figure 2 "fact extraction, embedding generation, entity resolution, link construction".
    3.3 Component Architecture "entity resolution, and link construction". 3.3 Component Architecture "constructing four types of graph links"
    """
    from hindsight_memory.core.records import CausalRelation, LinkKind, Network
    from hindsight_memory.prompting.prompts import fact_extraction_prompt
    from hindsight_memory.tempr.extraction import FactExtractor, embedding_text

    memory, model, embedder = linked_memory()
    with memory:
        facts = memory.retain(BANK, talk("the hike")).facts
        store = memory.store
        ids = [fact.fact_id for fact in facts]
        links = store.list_links(world_scope(), ids, 100)
        entities = {known.entity.entity_id: known.entity.name for known in store.list_entities(BANK)}
    assert fact_extraction_prompt("the hike", NOW, "a chat") in model.prompts
    assert [fact.network for fact in facts] == [Network.WORLD] * 2
    assert [fact.occurred.start for fact in facts] == [JUNE_8, JUNE_8 + timedelta(hours=3)]
    assert [fact.mentioned_at for fact in facts] == [NOW] * 2
    narrative = FactExtractor(model).extract_facts(talk("the hike"))
    expected = embedder.embed_texts([embedding_text(each) for each in narrative])
    assert np.allclose([fact.embedding for fact in facts], expected, atol=1e-5)
    assert len(entities) == 2
    assert facts[0].entity_ids[0] in facts[1].entity_ids
    assert entities[facts[0].entity_ids[0]].lower() == "alice"
    assert {link.kind for link in links} == set(LinkKind)
    assert all({link.source_id, link.target_id} == set(ids) for link in links)
    weights = {link.kind: link.weight for link in links}
    assert (weights[LinkKind.ENTITY], weights[LinkKind.CAUSAL]) == (1.0, 1.0)
    assert weights[LinkKind.SEMANTIC] == pytest.approx(1.0, abs=1e-5)
    assert 0 < weights[LinkKind.TEMPORAL] < 1
    causal = [link for link in links if link.kind is LinkKind.CAUSAL]
    assert {(link.source_id, link.target_id, link.relation) for link in causal} >= {
        (ids[1], ids[0], CausalRelation.CAUSED_BY)
    }


def test_time_people_words_and_meaning_all_find_a_fact():
    """Table 1 "Entity-aware graph",

    "Temporal reasoning", "External-only memory Multi-strategy retrieval".
    """
    from hindsight_memory.core.records import DateRange

    memory, model, embedder = linked_memory()
    june = DateRange(start=JUNE_8 - timedelta(days=1), end=JUNE_8 + timedelta(days=1))
    with memory, make_memory(model, embedder) as untouched:
        broke, stopped = (fact.fact_id for fact in memory.retain(BANK, talk("the hike")).facts)
        store, scope = memory.store, world_scope()
        by_meaning = store.search_by_similarity(scope, embedder.embed_texts(["hiking"])[0], 10)
        by_words = store.search_by_keywords(scope, "leg", 10)
        by_time = store.search_by_period(scope, june, 10)
        neighbors = store.list_links(scope, [broke], 10)
        assert untouched.recall(BANK, "Who was hiking?", 500) == []
    assert {hit.fact.fact_id for hit in by_meaning} == {broke, stopped}
    assert by_words[0].fact.fact_id == broke
    assert {hit.fact.fact_id for hit in by_time} == {broke, stopped}
    assert stopped in {link.source_id for link in neighbors} | {link.target_id for link in neighbors}


def test_each_kind_of_edge_needs_its_reason():
    """§6.1 "temporal, semantic, entity, and causal": unrelated facts far apart get no edge."""
    model = scripted_model(
        facts={
            "talk early-7": [extracted("Alice repaired a violin", names=("Alice",))],
            "talk late-9": [extracted("Carol sold her boat", names=("Carol",))],
        }
    )
    with make_memory(model) as memory:
        early = memory.retain(BANK, talk("talk early-7", NOW - timedelta(days=400))).facts
        late = memory.retain(BANK, talk("talk late-9")).facts
        ids = [fact.fact_id for fact in (*early, *late)]
        assert len(ids) == 2
        assert memory.store.list_links(world_scope(), ids, 100) == []


def test_the_same_person_links_distant_talks():
    """Extraction Pipeline "links memories that refer to the same underlying entity".

    §6.1 "map entity mentions".
    """
    from hindsight_memory.core.records import LinkKind

    model = scripted_model(
        facts={
            "talk early-7": [extracted("Alice repaired a violin", names=("Alice",))],
            "talk late-9": [extracted("Alice sold her boat", names=("ALICE", "Zed"))],
        }
    )
    with make_memory(model) as memory:
        early = memory.retain(BANK, talk("talk early-7", NOW - timedelta(days=400))).facts[0]
        late = memory.retain(BANK, talk("talk late-9")).facts[0]
        links = memory.store.list_links(world_scope(), [early.fact_id, late.fact_id], 100)
        known = memory.store.list_entities(BANK)
    assert sorted(each.entity.name.lower() for each in known) == ["alice", "zed"]
    assert set(early.entity_ids) < set(late.entity_ids)
    assert {link.kind for link in links} == {LinkKind.ENTITY}
    assert {link.entity_id for link in links} == set(early.entity_ids)


@settings(deadline=None, max_examples=15)
@given(batches=st.lists(st.lists(st.sampled_from(["world", "experience", "opinion"]), max_size=3), max_size=3))
def test_retain_adds_to_the_four_networks(batches):
    """§5.6 Background Merging "updated four-network memory structure"."""
    talks = {
        f"talk <{i}>": [extracted(f"Memory {i} {j} happened", kind) for j, kind in enumerate(kinds)]
        for i, kinds in enumerate(batches)
    }
    with make_memory(scripted_model(facts=talks)) as memory:
        seen = Counter()
        for transcript, facts in talks.items():
            outcome = memory.retain(BANK, talk(transcript))
            assert Counter(str(fact.network) for fact in outcome.facts) == Counter(f.fact_type for f in facts)
            seen.update(fact.fact_type for fact in facts)
            stored = every_fact(memory)
            assert Counter(str(fact.network) for fact in stored) == seen
            assert len({fact.fact_id for fact in stored}) == len(stored)


def test_what_is_known_is_kept_from_what_is_believed():
    """Recall "facts, observations, and opinions are kept structurally distinct"."""
    from hindsight_memory.core.records import Network

    memory, _ = python_memory()
    with memory:
        memory.retain(BANK, talk("talk one"))
        assert memory.wait_for_observations(10)
        memory.reflect(BANK, QUESTION)
        stored = every_fact(memory)
        found = {network: memory.recall(BANK, QUESTION, 500, only(network)) for network in Network}
    assert Counter(fact.network for fact in stored) == {
        Network.WORLD: 1,
        Network.OBSERVATION: 1,
        Network.OPINION: 1,
    }
    for network, hits in found.items():
        assert [hit.fact.fact_id for hit in hits] == [fact.fact_id for fact in stored if fact.network is network]
    assert all((fact.confidence is None) is (fact.network is not Network.OPINION) for fact in stored)


def test_opinions_evolve_and_facts_do_not():
    """Table 1 "Opinion evolution Behavioral parameters Confidence scores".

    2.1 Memory Architectures and Systems "dynamic opinion evolution with confidence scores".

    Recall "opinion formation and reinforcement"
    """
    memory, _ = python_memory()
    with memory:
        world = memory.retain(BANK, talk("talk one")).facts[0]
        formed = memory.reflect(BANK, QUESTION).new_opinions[0]
        assert formed.confidence == pytest.approx(0.70)
        stronger = memory.retain(BANK, talk("talk two")).revised_opinions
        assert [(o.fact_id, o.confidence) for o in stronger] == [(formed.fact_id, pytest.approx(0.85))]
        assert PYTHON in stronger[0].text
        weaker = memory.retain(BANK, talk("talk three")).revised_opinions
        assert [(o.fact_id, o.confidence) for o in weaker] == [(formed.fact_id, pytest.approx(0.55))]
        assert QUALIFIED in weaker[0].text
        assert [o.confidence for o in memory.list_opinions(BANK)] == [pytest.approx(0.55)]
        kept = memory.store.list_facts(BANK, [world.fact_id])[0]
    assert (kept.text, kept.confidence, kept.network) == (world.text, None, world.network)


def test_what_was_reflected_is_recalled_later():
    """§6.1 "updates the agent's beliefs"; "Together, these operations define a full loop"."""
    from hindsight_memory.core.records import Network

    memory, _ = python_memory()
    with memory:
        memory.retain(BANK, talk("talk one"))
        opinion = memory.reflect(BANK, QUESTION).new_opinions[0]
        memory.retain(BANK, talk("talk two"))
        hits = memory.recall(BANK, QUESTION, 500, only(Network.OPINION))
        assert [(hit.fact.fact_id, hit.fact.confidence) for hit in hits] == [(opinion.fact_id, pytest.approx(0.85))]
        again = memory.reflect(BANK, QUESTION)
        assert opinion.fact_id in {hit.fact.fact_id for hit in again.facts}


def test_every_model_can_be_replaced():
    """Recall "can all be treated as configurable modules"."""
    embedder, reranker = TopicEmbedder("violin", "boat"), RecordingReranker("violin")
    model = scripted_model(facts={"talk uno": [extracted("Alice sold her boat"), extracted("Bob repaired a violin")]})
    with make_memory(model, embedder, reranker) as memory:
        memory.retain(BANK, talk("talk uno"))
        hits = memory.recall(BANK, "Who has a boat?", 500)
    assert len(model.prompts) >= 1
    assert "Who has a boat?" in embedder.texts
    assert {query for query, _ in reranker.calls} == {"Who has a boat?"}
    assert ["violin" in hit.fact.text for hit in hits] == [True, False]


@settings(deadline=None, max_examples=15)
@given(first=CONFIDENCES, second=CONFIDENCES)
def test_reflect_returns_answer_and_opinions(first, second):
    """Decided: the answer and the updated opinions come back together."""
    rounds = [
        [(f"I think idea {i} {j} is good", c) for j, c in enumerate(each)] for i, each in enumerate((first, second))
    ]
    model = scripted_model(
        opinions={"question zero": rounds[0], "question one": rounds[1]}, text=lambda _: "My answer."
    )
    with make_memory(model) as memory:
        expected = []
        for query, formed in zip(("question zero", "question one"), rounds, strict=True):
            reflection = memory.reflect(BANK, query)
            assert reflection.answer == "My answer."
            assert [o.confidence for o in reflection.new_opinions] == [pytest.approx(c) for _, c in formed]
            assert all(text in o.text for o, (text, _) in zip(reflection.new_opinions, formed, strict=True))
            expected += [o.fact_id for o in reflection.new_opinions]
            assert Counter(o.fact_id for o in memory.list_opinions(BANK)) == Counter(expected)


def test_the_steps_of_reflect():
    """Front matter "combining retrieved memories with an agent profile".

    Figure 2 "along with the behavioral profile".

    Figure 4 "recalls memories via TEMPR, builds context".
    Intended Effects on Reasoning "retrieve relevant world facts and experiences".
    Intended Effects on Reasoning "store any new or updated opinions". §6.1 "store opinions for future retrieval"
    """
    from hindsight_memory.cara.reflection import reflection_prompt
    from hindsight_memory.core.records import Network
    from hindsight_memory.prompting.prompts import opinion_formation_prompt

    memory, model = python_memory()
    with memory:
        profile = make_profile(5, 1, 2, 0.9, "I was born in Texas.")
        memory.set_profile(BANK, profile)
        memory.retain(BANK, talk("talk one"))
        assert memory.wait_for_observations(10)
        asked_before = len(model.prompts)
        reflection = memory.reflect(BANK, QUESTION)
        prompts = model.prompts[asked_before:]
        stored = memory.list_opinions(BANK)
    assert any("Alice uses Python at Google" in hit.fact.text for hit in reflection.facts)
    answer_prompt = reflection_prompt(profile, QUESTION, reflection.facts)
    steps = [answer_prompt, opinion_formation_prompt(QUESTION, "I like Python.")]
    assert [prompt for prompt in prompts if prompt in steps] == steps
    assert QUESTION in answer_prompt.user
    assert all(hit.fact.text in answer_prompt.system + answer_prompt.user for hit in reflection.facts)
    assert [(o.fact_id, o.network) for o in stored] == [(reflection.new_opinions[0].fact_id, Network.OPINION)]
    assert stored[0].confidence == pytest.approx(0.70)


def test_no_judgment_leaves_no_opinion():
    """Intended Effects on Reasoning "a subjective judgment, CARA performs": an answer without one stores nothing."""
    model = scripted_model(facts={"talk uno": [extracted("Alice sold her boat")]}, text="Alice sold it.")
    with make_memory(model) as memory:
        memory.retain(BANK, talk("talk uno"))
        reflection = memory.reflect(BANK, "What did Alice sell?")
        assert (reflection.answer, reflection.new_opinions) == ("Alice sold it.", ())
        assert list(memory.list_opinions(BANK)) == []


def test_reflect_looks_in_all_four_networks():
    """Decided: all four networks. §5 "explicitly stored opinions that can change"."""
    from hindsight_memory.core.records import Network
    from hindsight_memory.tempr.extraction import FactExtractor
    from hindsight_memory.tempr.retention import FactRecorder

    memory, model = python_memory()
    with memory:
        memory.retain(BANK, talk("talk one"))
        assert memory.wait_for_observations(10)
        memory.reflect(BANK, QUESTION)
        experience = scripted_model(facts={"talk mine": [extracted("I recommended Python to Alice", "experience")]})
        narrative = FactExtractor(experience).extract_facts(talk("talk mine"))
        FactRecorder(memory.store, TopicEmbedder("python")).record_facts(BANK, narrative)
        reflection = memory.reflect(BANK, QUESTION)
    assert {hit.fact.network for hit in reflection.facts} == set(Network)
    assert model.prompts


@pytest.mark.parametrize("bias_strength", [0.0, 0.2, 0.5, 1.0])
def test_the_profile_reaches_the_system_message(bias_strength):
    """Decided: four values are kept.

    Decided: name, background and words in the system message.
    """
    from hindsight_memory.cara.reflection import reflection_prompt
    from hindsight_memory.cara.verbalization import describe_disposition, reflection_system_message

    profile = make_profile(1, 2, 5, bias_strength, "I was born in Texas.")
    memory, model = python_memory()
    with memory:
        memory.set_profile(BANK, profile)
        loaded = memory.get_profile(BANK)
        memory.reflect(BANK, QUESTION)
    assert loaded == profile
    assert loaded.disposition.bias_strength == bias_strength
    system = reflection_prompt(profile, QUESTION, []).system
    assert reflection_system_message(profile) in system
    assert system in {prompt.system for prompt in model.prompts}
    for part in ("Ava", "I was born in Texas.", describe_disposition(profile.disposition)):
        assert part in system


def test_bias_strength_changes_the_system_message():
    """§6.1 "configured preferences and bias-strength parameter"."""
    from hindsight_memory.cara.verbalization import reflection_system_message

    messages = {reflection_system_message(make_profile(bias_strength=bias)) for bias in (0.0, 0.5, 1.0)}
    assert len(messages) == 3


@pytest.mark.parametrize(
    ("traits", "words"),
    [((1, 2, 5), ["trusting", "flexib", "empathetic"]), ((5, 5, 1), ["skeptical", "literal", "detached"])],
)
def test_the_profiles_in_words(traits, words):
    """Figure 5 "Trusting, Flexible, Empathetic Profile".

    Figure 5 "Skeptical, Literal, Detached Profile".
    """
    from hindsight_memory.cara.verbalization import describe_disposition

    described = describe_disposition(make_profile(*traits).disposition).lower()
    assert [word for word in words if word in described] == words


def test_same_facts_other_opinions():
    """3.3 Component Architecture "modulate the generation process". §5.1 Motivation "access identical factual information".

    Figure 5 "Remote work is a net positive".
    Figure 5 "Remote work risks undermining consistent performance".
    Figure 5 "opposite behavioral profiles access identical facts"
    """
    from hindsight_memory.cara.verbalization import describe_disposition

    positive = "Remote work is a net positive because it removes commute time"
    negative = "Remote work risks undermining consistent performance"
    trusting, skeptical = make_profile(1, 2, 5, 1.0), make_profile(5, 5, 1, 1.0)
    trusting_words = describe_disposition(trusting.disposition)

    model = scripted_model(
        facts={"the office": [extracted("Remote work removes the commute"), extracted("Remote work needs oversight")]},
        opinions={positive: [(positive, 0.8)], negative: [(negative, 0.8)]},
        text=lambda prompt: positive if trusting_words in prompt.system else negative,
    )
    seen = {}
    with make_memory(model, TopicEmbedder("remote"), banks=()) as memory:
        for bank_id, profile in (("trusting", trusting), ("skeptical", skeptical)):
            memory.set_profile(bank_id, profile)
            memory.retain(bank_id, talk("the office"))
            seen[bank_id] = memory.reflect(bank_id, "What do you think about remote work?")
    facts = [{hit.fact.text for hit in reflection.facts} for reflection in seen.values()]
    assert facts[0] == facts[1]
    assert len(facts[0]) == 2
    assert [positive in o.text for o in seen["trusting"].new_opinions] == [True]
    assert [negative in o.text for o in seen["skeptical"].new_opinions] == [True]


def test_a_background_snippet_is_merged_during_retain():
    """Decided: merged on the spot. §5 "background merging with conflict resolution"."""
    from hindsight_memory.prompting.prompts import background_merge_prompt, first_person_prompt

    current = "I was born in Colorado."
    snippet = "You were born in Texas and have 10 years of startup experience."
    own_words = "I was born in Texas and I have 10 years of startup experience."
    merged = "I was born in Texas and have 10 years of startup experience."
    answers = {first_person_prompt(snippet): own_words, background_merge_prompt(current, own_words): merged}
    model = scripted_model(facts={"talk uno": [extracted("Bob likes tea")]}, text=lambda prompt: answers[prompt])
    with make_memory(model) as memory:
        profile = make_profile(5, 4, 1, 0.2, current)
        memory.set_profile(BANK, profile)
        memory.retain(BANK, talk("talk uno"))
        assert memory.get_profile(BANK) == profile
        assert not set(answers) & set(model.prompts)
        outcome = memory.retain(BANK, talk("talk uno"), background=snippet)
        after = memory.get_profile(BANK)
    assert len(outcome.facts) == 1
    assert after == make_profile(5, 4, 1, 0.2, merged)
    assert [prompt for prompt in model.prompts if prompt in answers] == list(answers)
