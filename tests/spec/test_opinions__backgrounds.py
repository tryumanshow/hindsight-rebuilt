"""How a bank's background absorbs new biographical details (section 5.6, Figure 6)."""

import re

import pytest
from helpers_opinions import BANK, make_memory, make_model, make_profile, talk
from hypothesis import given
from hypothesis import strategies as st

SENTENCE = st.lists(st.sampled_from(["lab", "tea", "Texas", "code", "robots"]), min_size=1, max_size=6).map(" ".join)
COLORADO = "I was born in Colorado."
TEXAS = "You were born in Texas and have 10 years of startup experience."
TEXAS_SELF = "I was born in Texas and have 10 years of startup experience."


def _merging_model(steps):
    """Answer only the exact prompts of each (background, snippet, first person, merged) step."""
    from hindsight_memory.prompting.prompts import background_merge_prompt, first_person_prompt

    answers = []
    for background, snippet, first_person, merged in steps:
        answers.append((first_person_prompt(snippet), first_person))
        answers.append((background_merge_prompt(background, first_person), merged))

    def answer(prompt):
        return next((said for known, said in answers if known == prompt), "unexpected prompt")

    return make_model(text=answer)


def _merge_instructions():
    from hindsight_memory.prompting.prompts import background_merge_prompt

    prompt = background_merge_prompt("I like tea.", "I like robots.")
    return " ".join(f"{prompt.system} {prompt.user}".split()).casefold()


@__import__("hypothesis").settings(deadline=None)
@given(background=SENTENCE, snippet=SENTENCE, first_person=SENTENCE, merged=SENTENCE)
def test_merge_is_the_models_answer(background, snippet, first_person, merged):
    """Eq. 27 "the merging function is"."""
    from hindsight_memory.cara.backgrounds import merge_background

    background, snippet, first_person, merged = f"I a {background}", f"You b {snippet}", f"I c {first_person}", merged
    model = _merging_model([(background, snippet, first_person, merged)])
    assert merge_background(model, background, snippet) == merged


def test_snippet_turns_first_person_before_the_merge():
    """The model is asked twice, and the merge sees the rewritten snippet only.

    §5.6 Background Merging "CARA uses an LLM-powered merging procedure".
    §5.6 Background Merging "we prompt the model to produce a revised background".
    §5.6 "normalized into first person before merging", a step of its own by our decision.
    """
    from hindsight_memory.cara.backgrounds import merge_background

    snippet, first_person = "You are a creative engineer", "I am a creative engineer."
    merged = "I live in Oslo and am a creative engineer."
    model = _merging_model([("I live in Oslo.", snippet, first_person, merged)])
    assert merge_background(model, "I live in Oslo.", snippet) == merged
    rewrite, merge = model.prompts
    assert snippet in rewrite.user
    assert "I live in Oslo." in merge.user
    assert first_person in merge.user
    assert snippet not in merge.user


def test_first_background_is_first_person_too():
    """§5.6 "become I am a creative engineer" even when there is nothing to merge with."""
    # §5.6 "user-provided snippets are normalized into first person before merging"
    from hindsight_memory.cara.backgrounds import merge_background

    first_person = "I am a creative engineer."
    model = _merging_model([("", "You are a creative engineer", first_person, first_person)])
    assert merge_background(model, "", "You are a creative engineer") == first_person


@pytest.mark.parametrize(
    ("background", "snippet", "first_person", "merged"),
    [
        ("I paint.", "You worked at Acme.", "I worked at Acme.", "I paint and worked at Acme."),
        (COLORADO, "You were born in Texas.", "I was born in Texas.", "I was born in Texas."),
        (
            "I work in tech.",
            "You work as a machine learning engineer at a startup.",
            "I work as a machine learning engineer at a startup.",
            "I work as a machine learning engineer at a startup.",
        ),
    ],
    ids=["complement", "conflict", "refine"],
)
def test_retained_snippet_revises_the_background(background, snippet, first_person, merged):
    """§5.6 Background Merging "evolves as users provide more biographical information".

    §5.6 Background Merging "new background snippets may complement existing information".
    """
    with make_memory(_merging_model([(background, snippet, first_person, merged)]), background=background) as memory:
        memory.retain(BANK, talk("hello"), background=snippet)
        assert memory.get_profile(BANK).background == merged


def test_background_stays_without_a_snippet():
    """§5.6 Background Merging "as users provide more biographical information", and only then."""
    model = make_model(text="should not be asked")
    with make_memory(model, background=COLORADO) as memory:
        memory.retain(BANK, talk("hello"))
        assert memory.get_profile(BANK).background == COLORADO


def test_figure_6():
    """Figure 6 "I was born in Texas and have 10 years of startup experience".

    Figure 6 "resolved in favor of the new information".
    """
    with make_memory(_merging_model([(COLORADO, TEXAS, TEXAS_SELF, TEXAS_SELF)]), background=COLORADO) as memory:
        memory.retain(BANK, talk("hello"), background=TEXAS)
        assert memory.get_profile(BANK).background == TEXAS_SELF


def test_one_background_per_bank():
    """Each merge starts from the last one. The name, the traits and other banks do not change.

    §5.6 Background Merging "a single, merged background per bank".
    """
    second = ("You keep bees.", "I keep bees.", "I was born in Texas and keep bees.")
    steps = [(COLORADO, TEXAS, TEXAS_SELF, TEXAS_SELF), (TEXAS_SELF, *second)]
    with make_memory(_merging_model(steps), background=COLORADO, skepticism=5) as memory:
        memory.set_profile("other bank", make_profile(background="I sail."))
        memory.retain(BANK, talk("hello"), background=TEXAS)
        memory.retain(BANK, talk("hello again"), background=second[0])
        assert memory.get_profile(BANK) == make_profile(background=second[2], skepticism=5)
        assert memory.get_profile("other bank").background == "I sail."


@pytest.mark.parametrize("rule", [r"conflict|contradict", r"\bnew\b", r"first[- ]person", r"concise|brief|short"])
def test_merge_prompt_states_every_rule(rule):
    """§5.6 "resolves direct conflicts in favor of the new information"."""
    assert re.search(rule, _merge_instructions())


def test_merge_prompt_prefers_new_information():
    """§5.6 Background Merging "in favor of the new information when appropriate"."""
    assert re.search(r"(conflict|contradict)[^.]*\bnew\b|\bnew\b[^.]*(conflict|contradict)", _merge_instructions())


def test_merge_prompt_keeps_details_that_do_not_conflict():
    """§5.6 Background Merging "non-conflicting details to enrich the description"."""
    assert re.search(r"\b(append|add|keep|include|combine)", _merge_instructions())
    assert re.search(r"non-?conflicting|(not|n't) conflict|no conflict", _merge_instructions())


def test_merge_prompt_asks_for_first_person():
    """§5.6 Background Merging "maintains a consistent first-person voice"."""
    assert re.search(r"first[- ]person", _merge_instructions())
    assert re.search(r"[\"'“‘]i[\"'”’]", _merge_instructions())


def test_merge_prompt_sets_a_length():
    """§5.6 Background Merging "targeting a length under a few hundred characters"."""
    assert re.search(r"(hundred|\b[1-9]00) characters", _merge_instructions())
