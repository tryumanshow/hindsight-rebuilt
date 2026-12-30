"""How opinions form, and how new evidence moves them (sections 4.1.5, 5.4, 5.5, 5.7, 6.1)."""

import pytest
from helpers_opinions import (
    BANK,
    NOW,
    PYTHON_HAS_TRADE_OFFS,
    PYTHON_IS_BEST,
    FixedEmbedder,
    at_similarity,
    believe,
    extracted,
    judged,
    make_entity,
    make_fact,
    make_keeper,
    make_memory,
    make_model,
    make_opinion,
    make_profile,
    make_store,
    stored_opinions,
    talk,
    vector,
)
from hypothesis import assume, given, settings
from hypothesis import strategies as st

UNIT = st.floats(0.0, 1.0)
VERDICTS = ("reinforce", "weaken", "contradict", "neutral")
ECOSYSTEM = "Python has the dominant ecosystem in AI and ML"
RIVALS = "Julia and Rust outperform Python in certain domains"


def _python_bank(confidence):
    """Store one opinion about Python and return the store with a new fact about Python."""
    python = make_entity("Python")
    opinion = make_opinion(PYTHON_IS_BEST, vector(0.0, 1.0), confidence, entity_ids=(python.entity_id,))
    news = make_fact(ECOSYSTEM, vector(1.0), entity_ids=(python.entity_id,))
    return make_store([opinion, news], [python]), news


def _expected(confidence, verdict, step):
    moves = {"reinforce": step, "weaken": -step, "contradict": -2 * step, "neutral": 0.0}
    return min(max(confidence + moves[verdict], 0.0), 1.0)


# ── the update rule ──────────────────────────────────────────────────────────


@given(confidence=UNIT, step=st.floats(0.01, 0.99), verdict=st.sampled_from(VERDICTS))
def test_update_rule(confidence, step, verdict):
    """Eq. 26 "The update rule is", with the assessments of our decision."""
    from hindsight_memory.cara.opinions import update_confidence
    from hindsight_memory.prompting.schemas import Assessment

    updated = update_confidence(confidence, Assessment(verdict), step)
    assert updated == pytest.approx(_expected(confidence, verdict, step))
    assert 0.0 <= updated <= 1.0


@pytest.mark.parametrize(
    ("confidence", "verdict", "updated"),
    [
        (0.70, "reinforce", 0.85),
        (0.85, "reinforce", 1.0),
        (0.90, "reinforce", 1.0),
        (1.0, "reinforce", 1.0),
        (0.70, "weaken", 0.55),
        (0.15, "weaken", 0.0),
        (0.10, "weaken", 0.0),
        (0.85, "contradict", 0.55),
        (0.30, "contradict", 0.0),
        (0.20, "contradict", 0.0),
        (0.0, "contradict", 0.0),
        (0.0, "neutral", 0.0),
        (0.42, "neutral", 0.42),
        (1.0, "neutral", 1.0),
    ],
)
def test_values_and_bounds(confidence, verdict, updated):
    """Eq. 26 "The update rule is"."""
    from hindsight_memory.cara.opinions import update_confidence
    from hindsight_memory.prompting.schemas import Assessment

    assert update_confidence(confidence, Assessment(verdict), 0.15) == pytest.approx(updated)


@pytest.mark.parametrize(("chosen", "step"), [({}, 0.15), ({"step": 0.05}, 0.05), ({"step": 0.4}, 0.4)])
def test_step_size(chosen, step):
    """Eq. 26 "is a step size parameter", its value from our decision."""
    store, news = _python_bank(0.5)
    keeper, _ = make_keeper(store, judged("weaken"), **chosen)
    keeper.reinforce(BANK, [news])
    assert stored_opinions(store, "Python") == {PYTHON_IS_BEST: pytest.approx(0.5 - step)}


def test_update_starts_from_the_stored_confidence():
    """Two rounds chain: the second starts where the first ended.

    Eq. 26 "Let c be the current confidence". Eq. 26 "be the updated confidence."
    """
    store, news = _python_bank(0.5)
    keeper, _ = make_keeper(store, judged("reinforce"))
    first = keeper.reinforce(BANK, [news])
    assert [(one.text, one.confidence) for one in first] == [(PYTHON_IS_BEST, pytest.approx(0.65))]
    assert stored_opinions(store, "Python") == {PYTHON_IS_BEST: pytest.approx(0.65)}
    second = keeper.reinforce(BANK, [news])
    assert [one.confidence for one in second] == [pytest.approx(0.80)]
    assert stored_opinions(store, "Python") == {PYTHON_IS_BEST: pytest.approx(0.80)}


def test_small_evidence_moves_little_and_repeated_evidence_moves_far():
    """§5.5 "Small amounts of evidence lead to small changes"."""
    from hindsight_memory.cara.opinions import update_confidence
    from hindsight_memory.prompting.schemas import Assessment

    def follow(start, *verdicts):
        for verdict in verdicts:
            start = update_confidence(start, Assessment(verdict), 0.15)
        return start

    assert follow(0.5, "reinforce") == pytest.approx(0.65)
    assert follow(0.5, "reinforce", "weaken", "reinforce", "weaken") == pytest.approx(0.5)
    assert follow(0.4, *["reinforce"] * 4) == pytest.approx(1.0)
    assert follow(0.9, "contradict") == pytest.approx(follow(0.9, "weaken", "weaken"))
    assert follow(0.9, "contradict", "contradict", "contradict") == pytest.approx(0.0)


# ── step 1: candidates ───────────────────────────────────────────────────────


@settings(max_examples=60)
@given(similarity=st.floats(-1.0, 1.0), shares_entity=st.booleans())
def test_candidate_iff_entity_overlap_or_similar(similarity, shares_entity):
    """Eq. 25 "we identify candidate opinions", with the threshold of our decision."""
    assume(abs(similarity - 0.7) > 1e-3)
    ours, other = make_entity("Python"), make_entity("Gardening")
    mentioned = ours if shares_entity else other
    opinion = make_opinion("An opinion", at_similarity(similarity), entity_ids=(mentioned.entity_id,))
    news = make_fact("News", vector(1.0), entity_ids=(ours.entity_id,))
    store = make_store([opinion, news], [ours, other])
    keeper, _ = make_keeper(store, judged("neutral"))
    found = [one.text for one in keeper.find_candidates(BANK, news)]
    assert found == (["An opinion"] if shares_entity or similarity > 0.7 else [])


@pytest.mark.parametrize(
    ("chosen", "similarity", "is_candidate"),
    [({}, 0.72, True), ({}, 0.68, False), ({"similarity_threshold": 0.9}, 0.85, False)],
)
def test_threshold(chosen, similarity, is_candidate):
    """Eq. 25 "is a similarity threshold", its value from our decision."""
    news = make_fact("News", vector(1.0))
    store = make_store([make_opinion("An opinion", at_similarity(similarity)), news])
    keeper, _ = make_keeper(store, judged("neutral"), **chosen)
    assert bool(keeper.find_candidates(BANK, news)) is is_candidate


def test_similarity_equal_to_the_threshold_is_not_enough():
    """The cosine of these two vectors is exactly 0.5 in any precision.

    Eq. 25 "we identify candidate opinions" where the similarity is above the threshold.
    """
    news = make_fact("News", vector(1.0))
    opinion = make_opinion("An opinion", vector(0.5, 0.5, 0.5, 0.5))
    store = make_store([opinion, news])
    at_threshold, _ = make_keeper(store, judged("neutral"), similarity_threshold=0.5)
    below, _ = make_keeper(store, judged("neutral"), similarity_threshold=0.49)
    assert at_threshold.find_candidates(BANK, news) == []
    assert [one.text for one in below.find_candidates(BANK, news)] == ["An opinion"]


@pytest.mark.parametrize("scale", [0.1, 1.0, 7.0])
@pytest.mark.parametrize(("similarity", "is_candidate"), [(0.8, True), (0.6, False)])
def test_similarity_ignores_vector_length(scale, similarity, is_candidate):
    """Intended Effects on Reasoning "is the cosine similarity between the opinion and fact embeddings"."""
    news = make_fact("News", vector(scale))
    store = make_store([make_opinion("An opinion", at_similarity(similarity) * scale), news])
    keeper, _ = make_keeper(store, judged("neutral"))
    assert bool(keeper.find_candidates(BANK, news)) is is_candidate


def test_candidates_are_all_related_opinions_of_the_bank():
    """Neither facts nor another bank's opinions are candidates, and none is left out or repeated.

    Intended Effects on Reasoning "Use entity overlap and semantic similarity to find opinions".
    """
    python = make_entity("Python")
    ids = (python.entity_id,)
    far, near = vector(0.0, 1.0), vector(1.0)
    by_entity = [make_opinion(f"Shares the entity {i}", far, entity_ids=ids) for i in range(60)]
    by_meaning = [make_opinion(f"Means the same {i}", near) for i in range(60)]
    both = make_opinion("Shares and means the same", near, entity_ids=ids)
    unrelated = make_opinion("Unrelated", far)
    world = make_fact("A world fact", near, entity_ids=ids)
    news = make_fact("News", near, entity_ids=ids)
    store = make_store([*by_entity, *by_meaning, both, unrelated, world, news], [python])
    store.save_profile("other bank", make_profile())
    store.add_facts("other bank", [make_opinion("Elsewhere", near, fact_id="elsewhere")], [], [])
    keeper, _ = make_keeper(store, judged("neutral"))
    found = sorted(one.text for one in keeper.find_candidates(BANK, news))
    assert found == sorted(one.text for one in [*by_entity, *by_meaning, both])


# ── step 2: assessment ───────────────────────────────────────────────────────


def test_each_candidate_is_assessed_on_its_own():
    """Intended Effects on Reasoning "classify the relationship between the new facts and the current opinion"."""
    python = make_entity("Python")
    ids = (python.entity_id,)
    far = vector(0.0, 1.0)
    news = make_fact(ECOSYSTEM, vector(1.0), entity_ids=ids)
    opinions = [
        make_opinion("Snakes make a good logo", far, 0.5, entity_ids=ids),
        make_opinion("Slow loops are a problem", far, 0.5, entity_ids=ids),
        make_opinion("Tulips need water", far, 0.5),
    ]
    store = make_store([*opinions, news], [python])
    asked = []

    def assess(prompt):
        asked.append(prompt.user)
        return judged("reinforce" if "Snakes" in prompt.user else "weaken")

    keeper, _ = make_keeper(store, assess)
    revised = keeper.reinforce(BANK, [news])
    assert {one.text: one.confidence for one in revised} == {
        "Snakes make a good logo": pytest.approx(0.65),
        "Slow loops are a problem": pytest.approx(0.35),
    }
    assert len(asked) == 2
    assert all(ECOSYSTEM in user for user in asked)
    assert not any("Tulips" in user for user in asked)


@pytest.mark.parametrize("has_news", [True, False])
def test_nothing_to_assess_asks_no_model(has_news):
    """Intended Effects on Reasoning "For each candidate opinion": with no candidate or no new fact there is nothing to classify."""
    news = make_fact("News", vector(1.0))
    store = make_store([make_opinion("Tulips need water", vector(0.0, 1.0)), news])
    keeper, model = make_keeper(store, judged("contradict"))
    assert keeper.reinforce(BANK, [news] if has_news else []) == []
    assert model.prompts == ()


@pytest.mark.parametrize("verdict", VERDICTS)
def test_model_picks_one_of_four_relationships(verdict):
    """Intended Effects on Reasoning "{reinforce, weaken, contradict, neutral} based on LLM analysis"."""
    from hindsight_memory.prompting.schemas import Assessment

    assert sorted(Assessment) == sorted(VERDICTS)
    store, news = _python_bank(0.5)
    keeper, model = make_keeper(store, judged(verdict))
    keeper.reinforce(BANK, [news])
    assert stored_opinions(store, "Python") == {PYTHON_IS_BEST: pytest.approx(_expected(0.5, verdict, 0.15))}
    (prompt,) = model.prompts
    assert PYTHON_IS_BEST in prompt.user
    assert ECOSYSTEM in prompt.user
    asked = f"{prompt.system} {prompt.user}".casefold()
    assert all(name in asked for name in VERDICTS)


@pytest.mark.parametrize(
    ("verdicts", "updated"),
    [
        (("reinforce", "reinforce"), 0.80),
        (("reinforce", "neutral", "contradict"), 0.35),
        (("weaken", "neutral"), 0.35),
        (("neutral", "neutral"), 0.50),
    ],
)
def test_every_new_fact_counts(verdicts, updated):
    """Intended Effects on Reasoning "Adjust the opinion's confidence score" for each new fact of one retain (our decision)."""
    from hindsight_memory.prompting.schemas import Assessment, AssessmentResponse, EvidenceAssessment

    python = make_entity("Python")
    ids = (python.entity_id,)
    news = [make_fact(f"News {i}", vector(1.0), entity_ids=ids) for i in range(len(verdicts))]
    store = make_store([make_opinion(PYTHON_IS_BEST, vector(0.0, 1.0), 0.5, entity_ids=ids), *news], [python])
    each = [EvidenceAssessment(fact_index=i, assessment=Assessment(one)) for i, one in enumerate(verdicts)]
    keeper, _ = make_keeper(store, AssessmentResponse(assessments=each, revised_opinion=None))
    keeper.reinforce(BANK, news)
    assert stored_opinions(store, "Python") == {PYTHON_IS_BEST: pytest.approx(updated)}


# ── step 3: the text ─────────────────────────────────────────────────────────


@pytest.mark.parametrize(("revised", "text"), [(PYTHON_HAS_TRADE_OFFS, PYTHON_HAS_TRADE_OFFS), (None, PYTHON_IS_BEST)])
def test_contradiction_may_rewrite_the_text(revised, text):
    """The opinion is replaced in place, never stored twice.

    Intended Effects on Reasoning "Adjust the opinion's confidence score". §5.6 Background Merging "we may also update the opinion text".
    """
    # Intended Effects on Reasoning "for strong contradictions or refinements, optionally its text"
    store, news = _python_bank(0.85)
    keeper, _ = make_keeper(store, judged("contradict", revised))
    (returned,) = keeper.reinforce(BANK, [news])
    assert (returned.text, returned.confidence) == (text, pytest.approx(0.55))
    assert stored_opinions(store, "Python") == {text: pytest.approx(0.55)}


def test_rewritten_opinion_is_found_by_its_new_meaning():
    """The new text gets its own embedding, so later facts are compared with what the opinion now says.

    §5.6 Background Merging "update the opinion text t to reflect the new nuance".
    """
    from hindsight_memory.core.records import Network

    store, news = _python_bank(0.85)
    keeper, _ = make_keeper(store, judged("contradict", PYTHON_HAS_TRADE_OFFS))
    keeper.reinforce(BANK, [news])
    (held,) = store.list_facts_about(BANK, news.entity_ids, [Network.OPINION])
    assert held.embedding.tolist() == pytest.approx(vector(1.0).tolist())


@settings(max_examples=30)
@given(confidence=UNIT)
def test_support_raises_confidence_and_keeps_the_text(confidence):
    """§5.7.1 "might lead to a modest increase in confidence", by the step of Eq. 28 and 29."""
    store, news = _python_bank(confidence)
    keeper, _ = make_keeper(store, judged("reinforce"))
    keeper.reinforce(BANK, [news])
    assert stored_opinions(store, "Python") == {PYTHON_IS_BEST: pytest.approx(min(confidence + 0.15, 1.0))}


@settings(max_examples=30)
@given(confidence=UNIT)
def test_opposition_lowers_confidence_and_qualifies_the_text(confidence):
    """§5.6 Background Merging "might decrease confidence and encourage a more qualified opinion"."""
    store, news = _python_bank(confidence)
    keeper, _ = make_keeper(store, judged("contradict", PYTHON_HAS_TRADE_OFFS))
    keeper.reinforce(BANK, [news])
    assert stored_opinions(store, "Python") == {PYTHON_HAS_TRADE_OFFS: pytest.approx(max(confidence - 0.30, 0.0))}


@settings(max_examples=30)
@given(confidence=UNIT, words=st.lists(st.sampled_from(["python", "best", "language", "science"]), min_size=1))
def test_opinion_is_kept_as_given(confidence, words):
    """§5.7.1 "Suppose a bank starts with the opinion": text, confidence and time come back unchanged."""
    from hindsight_memory.core.records import Network

    store = make_store()
    text = " ".join(words)
    kept = believe(store, text, confidence, "Python")
    assert (kept.text, kept.confidence, kept.mentioned_at) == (text, pytest.approx(confidence), NOW)
    assert kept.network == Network.OPINION
    assert stored_opinions(store, "Python") == {text: pytest.approx(confidence)}


# ── through retain and reflect ───────────────────────────────────────────────


def test_example_of_opinion_evolution():
    """The example of section 5.7.1, by retaining two conversations.

    §5.7.1 "supports opinion change over time". §5.7.1 "Suppose a bank starts with the opinion".
    §5.7.1 "Python's dominant ecosystem in AI/ML". §5.6 Background Merging "encourage a more qualified opinion".
    §5.7.1 "opinions become trajectories rather than static labels".
    """
    # §5.7.1 "might lead to a modest increase in confidence"
    store = make_store()

    def assess(prompt):
        return judged("contradict", PYTHON_HAS_TRADE_OFFS) if RIVALS in prompt.user else judged("reinforce")

    talks = {"talk one": [extracted(ECOSYSTEM, "Python")], "talk two": [extracted(RIVALS, "Python")]}
    with make_memory(make_model(talks, assess=assess), store) as memory:
        believe(store, PYTHON_IS_BEST, 0.70, "Python")
        path = []
        for transcript in talks:
            outcome = memory.retain(BANK, talk(transcript))
            path.append([(one.text, one.confidence) for one in memory.list_opinions(BANK)])
            assert [(one.text, one.confidence) for one in outcome.revised_opinions] == path[-1]
    assert path == [[(PYTHON_IS_BEST, pytest.approx(0.85))], [(PYTHON_HAS_TRADE_OFFS, pytest.approx(0.55))]]


@pytest.mark.parametrize(("verdict", "updated"), [("reinforce", 0.65), ("weaken", 0.35), ("neutral", 0.5)])
def test_retained_evidence_moves_the_belief(verdict, updated):
    """Retain alone changes the confidence.

    Front matter "confidence scores that can be updated as new evidence arrives".
    Intended Effects on Reasoning "evolve as new information is retained".
    §5.7.1 "related evidence can strengthen or weaken this belief".
    """
    store = make_store()
    with make_memory(make_model({"hello": [extracted(ECOSYSTEM, "Python")]}, assess=judged(verdict)), store) as memory:
        believe(store, PYTHON_IS_BEST, 0.5, "Python")
        memory.retain(BANK, talk("hello"))
        assert [(one.text, one.confidence) for one in memory.list_opinions(BANK)] == [
            (PYTHON_IS_BEST, pytest.approx(updated))
        ]


def test_retain_grows_the_graph_and_updates_related_beliefs_only():
    """Only the related new fact is evidence, and only the related opinion moves.

    3.2 Three Core Operations "existing beliefs in O are also updated". §6.1 "we identify related new facts", our decision.
    """
    from hindsight_memory.core.records import LinkKind, Network
    from hindsight_memory.store.contract import SearchScope

    asked = []

    def assess(prompt):
        asked.append(prompt.user)
        return judged("reinforce")

    garden = "Bob waters tulips every Sunday morning"
    talks = {
        "talk one": [extracted("Python was released by Guido", "Python")],
        "talk two": [extracted(ECOSYSTEM, "Python"), extracted(garden, "Bob")],
    }
    store = make_store()
    with make_memory(make_model(talks, assess=assess), store) as memory:
        (old,) = memory.retain(BANK, talk("talk one")).facts
        believe(store, PYTHON_IS_BEST, 0.5, "Python")
        believe(store, "Chess teaches patience", 0.5, "Chess")
        new = memory.retain(BANK, talk("talk two")).facts
        opinions = {one.text: one.confidence for one in memory.list_opinions(BANK)}
    assert opinions == {PYTHON_IS_BEST: pytest.approx(0.65), "Chess teaches patience": pytest.approx(0.5)}
    assert len(asked) == 1
    assert ECOSYSTEM in asked[0]
    assert garden not in asked[0]
    about_python = next(one for one in new if ECOSYSTEM in one.text)
    links = store.list_links(SearchScope(BANK, Network.WORLD, None), [about_python.fact_id], 100)
    ends = [{link.source_id, link.target_id} for link in links if link.kind == LinkKind.ENTITY]
    assert {about_python.fact_id, old.fact_id} in ends


def test_opinion_is_formed_in_reflect_then_adjusted_in_retain():
    """Observations vs. Opinions "formed during reflection and updated via reinforcement".

    §5.7.1 "subsequently adjusted as new evidence accumulates".
    """
    model = make_model(
        {"hello": [extracted(ECOSYSTEM, "Python")]}, opinions=[("I think Python wins", 0.6)], assess=judged("weaken")
    )
    with make_memory(model, embedder=FixedEmbedder()) as memory:
        assert memory.retain(BANK, talk("hello")).revised_opinions == ()
        assert list(memory.list_opinions(BANK)) == []
        (formed,) = memory.reflect(BANK, "Which language wins?").new_opinions
        assert formed.confidence == pytest.approx(0.6)
        for updated in (0.45, 0.30):
            memory.retain(BANK, talk("hello"))
            (held,) = memory.list_opinions(BANK)
            assert (held.text, held.confidence) == (formed.text, pytest.approx(updated))


def test_answer_comes_first_and_opinions_are_drawn_from_it():
    """Intended Effects on Reasoning "produces both a natural language answer", in the two calls of our decision."""
    from hindsight_memory.cara.verbalization import describe_disposition
    from hindsight_memory.prompting.prompts import opinion_formation_prompt

    query, answer = "Is Alice reliable at work?", "Alice delivers on time, so I trust Alice."
    model = make_model(
        {"hello": [extracted("Alice delivers work on time", "Alice")]},
        text=answer,
        opinions=[("I think Alice is reliable", 0.8)],
    )
    with make_memory(model, name="Mira", background="I review people.", skepticism=5, empathy=1) as memory:
        memory.retain(BANK, talk("hello"))
        assert memory.wait_for_observations(30.0)
        before = len(model.prompts)
        reflection = memory.reflect(BANK, query)
        asked = model.prompts[before:]
        disposition = memory.get_profile(BANK).disposition
    assert reflection.answer == answer
    assert [one.confidence for one in reflection.new_opinions] == [pytest.approx(0.8)]
    assert "I think Alice is reliable" in reflection.new_opinions[0].text
    assert len(asked) == 2
    for part in ("Mira", "I review people.", describe_disposition(disposition)):
        assert part in asked[0].system
    assert query in asked[0].user
    assert "Alice delivers work on time" in asked[0].user
    assert asked[1] == opinion_formation_prompt(query, answer)


def test_profile_shapes_opinions_over_world_and_experience_facts():
    """§5 "uses this profile when forming and updating opinions"."""
    talks = {
        "hello": [
            extracted("Remote work removes commute time", "Remote work"),
            extracted("I guided a remote work trial", "Remote work", fact_type="assistant"),
        ]
    }
    seen = []
    for traits in ({"skepticism": 1, "literalism": 2, "empathy": 5}, {"skepticism": 5, "literalism": 5, "empathy": 1}):
        model = make_model(talks)
        with make_memory(model, bias_strength=0.9, **traits) as memory:
            memory.retain(BANK, talk("hello"))
            assert memory.wait_for_observations(30.0)
            before = len(model.prompts)
            memory.reflect(BANK, "Is remote work good?")
            seen.append(model.prompts[before])
    trusting, skeptical = seen
    assert trusting.system != skeptical.system
    for prompt in seen:
        assert "Remote work removes commute time" in prompt.user
        assert "I guided a remote work trial" in prompt.user


@pytest.mark.parametrize("confidence", [0.0, 0.1, 0.5, 0.95, 1.0])
def test_confidence_of_a_new_opinion_is_stored(confidence):
    """Weak, tentative and firm beliefs keep their own score.

    Intended Effects on Reasoning "Values near 1.0 indicate very strong conviction". §6.1 "form new opinions with confidence scores".
    """
    with make_memory(make_model(opinions=[("I think tea is best", confidence)])) as memory:
        memory.reflect(BANK, "Which drink is best?")
        assert [one.confidence for one in memory.list_opinions(BANK)] == [pytest.approx(confidence)]


def test_new_opinions_join_the_opinion_network():
    """Statement, confidence, time, bank and entities are all kept, and later reflections see the opinion.

    §6.1 "to the opinion network O".
    """
    from hindsight_memory.core.records import Network

    said = [("I think Alice is reliable", 0.8), ("I believe tea helps focus", 0.4)]
    model = make_model({"hello": [extracted("Alice delivers work on time", "Alice")]}, opinions=said)
    store = make_store()
    with make_memory(model, store) as memory:
        memory.set_profile("other bank", make_profile())
        memory.retain(BANK, talk("hello"))
        assert memory.wait_for_observations(30.0)
        formed = memory.reflect(BANK, "Is Alice reliable?").new_opinions
        held = memory.list_opinions(BANK)
        assert sorted(one.fact_id for one in held) == sorted(one.fact_id for one in formed)
        assert list(memory.list_opinions("other bank")) == []
        before = len(model.prompts)
        memory.reflect(BANK, "Is Alice reliable?")
        assert "I think Alice is reliable" in model.prompts[before].user
    assert len(formed) == len(said)
    for opinion, (text, confidence) in zip(formed, said, strict=True):
        assert text in opinion.text
        assert opinion.confidence == pytest.approx(confidence)
        assert opinion.network == Network.OPINION
        assert opinion.mentioned_at == NOW
    (alice,) = [known.entity.entity_id for known in store.list_entities(BANK) if known.entity.name == "Alice"]
    assert alice in formed[0].entity_ids
    assert alice not in formed[1].entity_ids


def test_no_opinion_when_none_is_appropriate():
    """§6.1 "confidence scores when appropriate"."""
    with make_memory(make_model()) as memory:
        assert memory.reflect(BANK, "What time is it?").new_opinions == ()
        assert list(memory.list_opinions(BANK)) == []
