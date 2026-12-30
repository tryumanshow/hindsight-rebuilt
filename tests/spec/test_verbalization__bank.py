"""The four networks of a bank and the memory unit they hold."""

from datetime import timedelta

import numpy as np
import pytest
from helpers_verbalization import (
    BANK,
    NAMES,
    NOW,
    extraction_of,
    hours,
    make_conversation,
    make_fact,
    make_narrative,
    make_profile,
    make_recorder,
    networks_holding,
    open_memory_over,
    open_store,
)
from hypothesis import given, settings
from hypothesis import strategies as st

WORDS = st.lists(st.sampled_from(["tea", "rain", "code", "Oslo", "chess"]), min_size=1, max_size=5).map(" ".join)
FIGURE_1 = {
    "world": ("Alice works at Google in Mountain View on the AI team", None),
    "experience": ("I recommended Yosemite National Park to Alice for hiking", None),
    "opinion": ("Python is better for data science because of libraries like pandas", 0.85),
    "observation": ("Alice is a software engineer at Google specializing in machine learning", None),
}


def test_four_networks():
    """There are exactly four networks.

    Front matter "organized into four logical networks"
    3.1 Four-Network Memory Organization "each serving a distinct epistemic role"
    3.1 Four-Network Memory Organization "denote the four networks that partition"
    3.4 Design Principles "explicit separation between objective evidence"
    Recall "determines its target network"
    """
    from hindsight_memory.core.records import Network

    assert sorted(network.value for network in Network) == sorted(NAMES)


def test_retain_recall_reflect():
    """What one engine retained, another with a different model recalls and reasons over.

    Front matter "three core operations (retain, recall, and reflect"
    2.1 Memory Architectures and Systems "by using only external memory"
    """
    from hindsight_memory.prompting.schemas import FactExtractionResponse
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    what = "Alice joined the AI team"
    store = open_store()
    writer = ScriptedLanguageModel(structured_answers={FactExtractionResponse: extraction_of(what, people=["Alice"])})
    with open_memory_over(store, writer) as memory:
        (retained,) = memory.retain(BANK, make_conversation()).facts
    reader = ScriptedLanguageModel("She joined the AI team.")
    with open_memory_over(store, reader) as memory:
        recalled = memory.recall(BANK, "Which team did Alice join?", 1000)
        reflection = memory.reflect(BANK, "Which team did Alice join?")
    assert what in retained.text
    assert retained.fact_id in [hit.fact.fact_id for hit in recalled]
    assert retained.fact_id in [hit.fact.fact_id for hit in reflection.facts]
    assert reflection.answer == "She joined the AI team."
    assert what in reader.prompts[0].user


@pytest.mark.parametrize(("fact_type", "network"), [("world", "world"), ("experience", "experience")])
def test_fact_type_picks_the_network(fact_type, network):
    """The type the model gave decides where a fact goes.

    Front matter "store objective facts about the external world"
    3.1 Four-Network Memory Organization "independent of the agent’s perspective or preferences"
    3.1 Four-Network Memory Organization "biographical information about the agent itself"
    Recall "determines its target network"
    """
    from hindsight_memory.prompting.schemas import FactExtractionResponse
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    store = open_store()
    answer = extraction_of("I recommended Yosemite to Alice", fact_type)
    model = ScriptedLanguageModel(structured_answers={FactExtractionResponse: answer})
    with open_memory_over(store, model) as memory:
        (fact,) = memory.retain(BANK, make_conversation()).facts
    assert fact.network == network
    assert "I recommended Yosemite to Alice" in fact.text
    assert fact.confidence is None
    assert networks_holding(store, fact) == [network]


@pytest.mark.parametrize("network", NAMES)
def test_figure_1_examples_live_in_one_network(network):
    """Each example of Figure 1 is found in its network and in no other.

    Figure 1 "Examples of facts stored in each of the four memory networks"
    Recall "storing each extracted fact in exactly one network"
    Recall "determines its target network"
    """
    from hindsight_memory.core.records import Network

    text, confidence = FIGURE_1[network]
    store = open_store()
    fact = make_fact("example", text=text, network=Network(network), confidence=confidence)
    store.add_facts(BANK, [fact], [], [])
    (stored,) = store.list_facts(BANK, ["example"])
    assert (stored.text, stored.network, stored.confidence) == (text, network, confidence)
    assert networks_holding(store, fact) == [network]


@settings(deadline=None, max_examples=25)
@given(choices=st.lists(st.sampled_from(NAMES), max_size=8))
def test_networks_partition_the_memory(choices):
    """Every fact is in one network, and the networks together hold every fact.

    3.1 Four-Network Memory Organization "the four networks that partition the memory space"
    3.4 Design Principles "explicit separation between objective evidence"
    """
    from hindsight_memory.core.records import Network

    store = open_store()
    facts = [
        make_fact(f"f{index}", network=Network(name), confidence=0.5 if name == "opinion" else None)
        for index, name in enumerate(choices)
    ]
    store.add_facts(BANK, facts, [], [])
    assert [networks_holding(store, fact) for fact in facts] == [[name] for name in choices]


def test_bank_is_a_named_container():
    """Two banks share neither facts nor profiles.

    3.2 Three Core Operations "a named container that holds the four networks"
    """
    store = open_store("one", "two")
    store.save_profile("two", make_profile(background="I sail."))
    fact = make_fact("only-in-one")
    store.add_facts("one", [fact], [], [])
    assert networks_holding(store, fact, "one") == ["world"]
    assert networks_holding(store, fact, "two") == []
    assert store.list_facts("two", ["only-in-one"]) == []
    assert store.get_profile("one").background == "I build robots in Oslo."
    assert store.get_profile("two").background == "I sail."


def record_opinion(store, text="Remote work is good because it saves time", confidence=0.7, **changes):
    """Record an opinion about Alice."""
    opinion = make_narrative(text, "opinion", ["Alice"], **changes)
    return make_recorder(store).record_opinion(BANK, opinion, confidence, "asked about remote work")


@settings(deadline=None, max_examples=25)
@given(
    text=WORDS,
    confidence=st.floats(0, 1),
    age=st.integers(0, 10_000),
    people=st.sets(st.sampled_from(["Alice", "Boris", "Chandra"])),
)
def test_opinion_tuple_is_kept(text, confidence, age, people):
    """Text, confidence, time of formation, bank and entities all come back.

    3.1 Four-Network Memory Organization "stores subjective judgments formed by the agent"
    Eq. 24 "Formally, an opinion is a tuple"
    Eq. 24 "the set of entities mentioned in the opinion"
    """
    store = open_store(BANK, "other")
    formed = NOW - timedelta(minutes=age)
    opinion = make_narrative(text, "opinion", sorted(people), mentioned_at=formed)
    fact_id = make_recorder(store).record_opinion(BANK, opinion, confidence).fact_id
    (stored,) = store.list_facts(BANK, [fact_id])
    names = {known.entity.entity_id: known.entity.name for known in store.list_entities(BANK)}
    assert text in stored.text
    assert stored.confidence == pytest.approx(confidence)
    assert stored.mentioned_at == formed
    assert {names[entity_id] for entity_id in stored.entity_ids} == people
    assert store.list_facts("other", [fact_id]) == []


@pytest.mark.parametrize("confidence", [-0.01, 1.01, float("nan"), float("inf")])
def test_confidence_outside_the_unit_interval_is_refused(confidence):
    """An opinion cannot be recorded with an impossible confidence.

    3.1 Four-Network Memory Organization "a confidence score representing belief strength"
    Recall "is an optional confidence score (for opinions)"
    Eq. 24 "representing strength of conviction"
    """
    with pytest.raises(ValueError, match="confidence"):
        record_opinion(open_store(), confidence=confidence)


@pytest.mark.parametrize(("confidence", "fits"), [(0.0, True), (1.0, True), (-0.01, False), (1.01, False)])
def test_model_confidence_must_fit_the_unit_interval(confidence, fits):
    """The model's answer is checked too.

    Intended Effects on Reasoning "Each opinion formed in this way includes a confidence"
    """
    from pydantic import ValidationError

    from hindsight_memory.prompting.schemas import FormedOpinion

    fields = {"opinion": "Tea is good", "confidence": confidence, "reasoning": "It is warm"}
    if fits:
        assert FormedOpinion(**fields).confidence == confidence
    else:
        with pytest.raises(ValidationError):
            FormedOpinion(**fields)


def test_opinion_is_kept_apart_with_its_context():
    """An opinion is found only among opinions and remembers where it came from.

    Intended Effects on Reasoning "separate from world and bank facts"
    Intended Effects on Reasoning "a self-contained memory that records both the judgment"
    """
    store = open_store()
    opinion = record_opinion(store)
    (stored,) = store.list_facts(BANK, [opinion.fact_id])
    assert networks_holding(store, opinion) == ["opinion"]
    assert stored.context == "asked about remote work"
    assert "Remote work is good because it saves time" in stored.text


def test_reflect_stores_the_opinion_it_formed():
    """A formed opinion carries its confidence into the opinion network.

    Intended Effects on Reasoning "Opinions are stored in the opinion network"
    Intended Effects on Reasoning "includes a confidence score"
    """
    from hindsight_memory.prompting.schemas import FormedOpinion, OpinionExtractionResponse
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    formed = FormedOpinion(opinion="Remote work is good", confidence=0.85, reasoning="it saves time")
    model = ScriptedLanguageModel("Yes.", {OpinionExtractionResponse: OpinionExtractionResponse(opinions=[formed])})
    store = open_store()
    with open_memory_over(store, model) as memory:
        (opinion,) = memory.reflect(BANK, "Is remote work good?").new_opinions
        assert [kept.fact_id for kept in memory.list_opinions(BANK)] == [opinion.fact_id]
    assert opinion.confidence == pytest.approx(0.85)
    assert "Remote work is good" in opinion.text
    assert networks_holding(store, opinion) == ["opinion"]


def test_observation_comes_from_objective_facts_only():
    """An observation has no confidence, and no opinion is shown to its writer.

    3.1 Four-Network Memory Organization "objective profile derived from facts"
    3.4 Design Principles "subjective beliefs (O), and synthesized summaries"
    Observations vs. Opinions "Observations do not carry confidence scores"
    """
    from hindsight_memory.prompting.schemas import ObservationExtractionResponse, ObservationStatement
    from hindsight_memory.tempr.observations import ObservationWriter
    from hindsight_memory.testing.fakes import ScriptedLanguageModel, WordEmbedder

    store = open_store()
    make_recorder(store).record_facts(
        BANK,
        [
            make_narrative("Alice works at Google", "world", ["Alice"]),
            make_narrative("I recommended Yosemite to Alice", "experience", ["Alice"]),
        ],
    )
    opinion = record_opinion(store, "Alice is wonderful company")
    summary = ObservationStatement(observation="Alice is an engineer at Google")
    answer = ObservationExtractionResponse(observations=[summary])
    model = ScriptedLanguageModel(structured_answers={ObservationExtractionResponse: answer})
    (known,) = store.list_entities(BANK)
    writer = ObservationWriter(store, model, WordEmbedder(), lambda: NOW)
    (observation,) = writer.refresh_entity(BANK, known.entity)
    (prompt,) = model.prompts
    assert "Alice works at Google" in prompt.user
    assert "I recommended Yosemite to Alice" in prompt.user
    assert "Alice is wonderful company" not in prompt.system + prompt.user
    assert observation.text == "Alice is an engineer at Google"
    assert observation.confidence is None
    assert opinion.confidence == pytest.approx(0.7)
    assert networks_holding(store, observation) == ["observation"]


@pytest.mark.parametrize(
    ("assessment", "direction"), [("REINFORCE", 1), ("WEAKEN", -1), ("CONTRADICT", -1), ("NEUTRAL", 0)]
)
def test_retained_evidence_moves_the_confidence(assessment, direction):
    """Retaining evidence is enough to move a belief.

    3.4 Design Principles "supporting or contradicting evidence is retained"
    """
    from hindsight_memory.prompting.schemas import (
        Assessment,
        AssessmentResponse,
        EvidenceAssessment,
        FactExtractionResponse,
    )
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    store = open_store()
    opinion = record_opinion(store, "Alice is a reliable colleague", 0.6)
    verdict = EvidenceAssessment(fact_index=0, assessment=Assessment[assessment])
    model = ScriptedLanguageModel(
        structured_answers={
            FactExtractionResponse: extraction_of("Alice delivered the report", people=["Alice"]),
            AssessmentResponse: AssessmentResponse(assessments=[verdict], revised_opinion=None),
        }
    )
    with open_memory_over(store, model) as memory:
        memory.retain(BANK, make_conversation())
        (kept,) = memory.list_opinions(BANK)
    assert kept.fact_id == opinion.fact_id
    assert np.sign(round(kept.confidence - 0.6, 6)) == direction
    assert 0 <= kept.confidence <= 1


@pytest.mark.parametrize("lasted", [None, 0, 48])
def test_recorded_fact_is_self_contained(lasted):
    """Text, vector, both times, context and access count are on the stored node.

    3.4 Design Principles "define the occurrence interval"
    Recall "combines natural language, vector representations, and temporal metadata"
    Recall "context, access count, and full-text search vectors"
    """
    from hindsight_memory.core.records import DateRange

    occurred = None if lasted is None else DateRange(start=NOW - hours(72), end=NOW - hours(72 - lasted))
    store = open_store()
    narrative = make_narrative("Alice hiked in Yosemite", occurred=occurred)
    (recorded,) = make_recorder(store).record_facts(BANK, [narrative], "trip report")
    (stored,) = store.list_facts(BANK, [recorded.fact_id])
    assert stored.text == "Alice hiked in Yosemite"
    assert np.asarray(stored.embedding).shape == (256,)
    assert np.linalg.norm(stored.embedding) == pytest.approx(1, abs=1e-5)
    assert (stored.occurred, stored.mentioned_at) == (occurred, NOW)
    assert (stored.context, stored.access_count, stored.confidence) == ("trip report", 0, None)


def test_access_count_grows_with_each_access():
    """Only the facts that were read count up. Recall "context, access count, and full-text"."""
    store = open_store()
    store.add_facts(BANK, [make_fact("read"), make_fact("unread")], [], [])
    store.count_access(BANK, ["read"])
    store.count_access(BANK, ["read"])
    store.count_access(BANK, [])
    counts = {fact.fact_id: fact.access_count for fact in store.list_facts(BANK, ["read", "unread"])}
    assert counts == {"read": 2, "unread": 0}


def test_identifiers_are_unique():
    """Two facts with the same words are two units.

    Recall "is a unique identifier, b is the bank identifier"
    """
    from hindsight_memory.core.records import DateRange

    earlier = DateRange(start=NOW - hours(500), end=NOW - hours(499))
    twins = [make_narrative("Alice hiked"), make_narrative("Alice hiked", occurred=earlier)]
    recorded = make_recorder(open_store()).record_facts(BANK, twins)
    assert len({fact.fact_id for fact in recorded}) == 2


@settings(deadline=None, max_examples=25)
@given(
    text=WORDS,
    network=st.sampled_from(NAMES),
    confidence=st.floats(0, 1),
    start=st.integers(0, 1000),
    length=st.integers(0, 1000),
    count=st.integers(0, 99),
)
def test_every_field_of_the_unit_survives(text, network, confidence, start, length, count):
    """All ten fields come back, the bank being where the unit is found.

    Eq. 1 "a memory unit is a tuple"
    Recall "is the mention timestamp, ℓ is the fact type"
    """
    from hindsight_memory.core.records import DateRange, Entity, EntityType, Network

    period = DateRange(start=NOW - hours(start + length), end=NOW - hours(start))
    entity = Entity(entity_id="e1", name="Alice", entity_type=EntityType.PERSON, last_seen=NOW)
    fact = make_fact(
        "unit",
        (0.6, 0.8),
        text=text,
        network=Network(network),
        occurred=period,
        confidence=confidence if network == "opinion" else None,
        context="notes",
        access_count=count,
        entity_ids=("e1",),
    )
    store = open_store(BANK, "other")
    store.add_facts(BANK, [fact], [entity], [])
    (stored,) = store.list_facts(BANK, ["unit"])
    assert store.list_facts("other", ["unit"]) == []
    np.testing.assert_allclose(stored.embedding, fact.embedding, atol=1e-6)
    for name in ("fact_id", "text", "network", "mentioned_at", "occurred", "context", "access_count", "entity_ids"):
        assert getattr(stored, name) == getattr(fact, name), name
    assert stored.confidence == (pytest.approx(confidence) if network == "opinion" else None)


@pytest.mark.parametrize("network", NAMES)
def test_one_unit_serves_every_search(network):
    """Meaning, words and time all lead to the same unit in every network.

    Recall "access count, and full-text search vectors"
    Recall "supporting both semantic and lexical search"
    """
    from hindsight_memory.core.records import DateRange, Network
    from hindsight_memory.store.contract import SearchScope

    period = DateRange(start=NOW - hours(2), end=NOW)
    confidence = 0.5 if network == "opinion" else None
    fact = make_fact(
        "unit", text="Alice hiked Yosemite", network=Network(network), occurred=period, confidence=confidence
    )
    store, scope = open_store(), SearchScope(BANK, Network(network), None)
    store.add_facts(BANK, [fact], [], [])
    for hits in (
        store.search_by_similarity(scope, fact.embedding, 5),
        store.search_by_keywords(scope, "Yosemite", 5),
        store.search_by_period(scope, period, 5),
    ):
        assert [hit.fact.fact_id for hit in hits] == ["unit"]
