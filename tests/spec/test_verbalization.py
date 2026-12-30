"""The bank profile and how it is put into words for the system message."""

import re

import pytest
from helpers_verbalization import (
    BANK,
    make_disposition,
    make_narrative,
    make_profile,
    make_recorder,
    open_memory_over,
    open_store,
    without_numbers,
)
from hypothesis import given, settings
from hypothesis import strategies as st

TRAITS = ("skepticism", "literalism", "empathy")
LEVELS = st.integers(1, 5)
UNIT = st.floats(0, 1)
WARM = (1, 2, 5)
STRICT = (5, 5, 1)


@pytest.mark.parametrize("trait", TRAITS)
@pytest.mark.parametrize("level", [1, 2, 3, 4, 5])
def test_trait_levels_are_kept(trait, level):
    """Every level of every trait is accepted.

    Recall "each ranging from 1 to 5"
    §5.2.1 "three-dimensional disposition space"
    Eq. 18 "1 = trusting, 5 = skeptical"
    Eq. 19 "1 = flexible, 5 = literal"
    Eq. 20 "1 = detached, 5 = empathetic"
    """
    disposition = make_disposition(**{trait: level})
    assert {name: getattr(disposition, name) for name in TRAITS} == dict.fromkeys(TRAITS, 3) | {trait: level}


@pytest.mark.parametrize("trait", TRAITS)
@pytest.mark.parametrize("level", [0, 6, -1, 2.5, float("nan"), float("inf"), "3", None])
def test_other_trait_values_are_refused(trait, level):
    """A trait outside 1..5 is refused by name.

    Recall "each ranging from 1 to 5"
    Eq. 18 "1 = trusting, 5 = skeptical"
    Eq. 19 "1 = flexible, 5 = literal"
    Eq. 20 "1 = detached, 5 = empathetic"
    """
    from hindsight_memory.core.errors import InvalidArgumentError

    with pytest.raises(InvalidArgumentError, match=trait):
        make_disposition(**{trait: level})


@pytest.mark.parametrize("bias", [0.0, 0.001, 0.5, 0.999, 1.0])
def test_bias_strength_between_zero_and_one(bias):
    """Both ends of the range belong to it.

    3.3 Component Architecture "bias-strength parameter between 0 and 1"
    Eq. 21 "controls influence of preferences"
    """
    assert make_disposition(bias=bias).bias_strength == bias


@pytest.mark.parametrize("bias", [-0.001, 1.001, float("nan"), float("inf"), float("-inf"), "0.5", None])
def test_other_bias_values_are_refused(bias):
    """A bias strength outside [0, 1] is refused by name.

    3.3 Component Architecture "bias-strength parameter between 0 and 1"
    Eq. 21 "controls influence of preferences"
    """
    from hindsight_memory.core.errors import InvalidArgumentError

    with pytest.raises(InvalidArgumentError, match="bias_strength"):
        make_disposition(bias=bias)


@settings(deadline=None, max_examples=40)
@given(
    traits=st.tuples(LEVELS, LEVELS, LEVELS), bias=UNIT, background=st.sampled_from(["", "I teach.", "나는 의사야."])
)
def test_profile_is_stored_whole(traits, bias, background):
    """The tuple of name, four behavioral values and background survives the store (our decision).

    §5.2.1 "denote a behavioral profile where"
    Intended Effects on Reasoning "Each memory bank has an associated profile"
    Eq. 22 "a bank profile is a tuple"
    Eq. 22 "background description written in the first person"
    """
    profile = make_profile(make_disposition(*traits, bias), background)
    store = open_store()
    store.save_profile(BANK, profile)
    loaded = store.get_profile(BANK)
    kept = loaded.disposition
    assert (loaded.name, loaded.background) == ("Marvin", background)
    assert (kept.skepticism, kept.literalism, kept.empathy, kept.bias_strength) == (*traits, bias)


def test_each_bank_has_its_own_profile():
    """Changing one bank's profile leaves the other's alone.

    §5 CARA "Each memory bank is associated with a configurable disposition profile"
    Intended Effects on Reasoning "Each memory bank has an associated profile"
    """
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    warm, strict = (
        make_profile(make_disposition(*WARM), "I coach."),
        make_profile(make_disposition(*STRICT), "I audit."),
    )
    with open_memory_over(open_store("one", "two"), ScriptedLanguageModel()) as memory:
        memory.set_profile("one", warm)
        memory.set_profile("two", warm)
        memory.set_profile("two", strict)
        assert memory.get_profile("one") == warm
        assert memory.get_profile("two") == strict


def test_unknown_bank_has_no_profile():
    """A bank nobody created is an error. Intended Effects on Reasoning "Each memory bank has an associated profile"."""
    from hindsight_memory.core.errors import BankNotFoundError

    with pytest.raises(BankNotFoundError):
        open_store().get_profile("nobody")


def test_profile_is_replaced_only_when_it_is_the_expected_one():
    """A stale expectation changes nothing. Intended Effects on Reasoning "Each memory bank has an associated profile"."""
    store, first, second = open_store(), make_profile(background="I sail."), make_profile(background="I ski.")
    assert store.save_profile(BANK, first)
    assert not store.save_profile(BANK, second, expected=second)
    assert store.get_profile(BANK) == first
    assert store.save_profile(BANK, second, expected=first)
    assert store.get_profile(BANK) == second


@pytest.mark.parametrize(
    ("trait", "level", "word"),
    [
        ("skepticism", 1, "trusting"),
        ("skepticism", 5, "skeptical"),
        ("literalism", 1, "flexib"),
        ("literalism", 5, "literal"),
        ("empathy", 1, "detached"),
        ("empathy", 5, "empathetic"),
    ],
)
def test_ends_of_each_axis_are_named(trait, level, word):
    """Each end of an axis is described with the paper's word for it.

    §5.2 "parameterized and verbalized for prompting"
    Eq. 18 "1 = trusting, 5 = skeptical"
    Eq. 19 "1 = flexible, 5 = literal"
    Eq. 20 "1 = detached, 5 = empathetic"
    Rationale for using Disposition Parameters "intuitive axes that can be verbalized in prompts"
    """
    from hindsight_memory.cara.verbalization import describe_disposition

    assert word in describe_disposition(make_disposition(**{trait: level})).lower()


@pytest.mark.parametrize("trait", TRAITS)
def test_low_middle_and_high_read_differently(trait):
    """An axis has an order, so its ends and its middle do not share one description.

    §5.2.1 "interpretable set of ordered preference dimensions"
    §5.3.1 "converts numeric values to descriptive text"
    """
    from hindsight_memory.cara.verbalization import describe_disposition

    texts = {without_numbers(describe_disposition(make_disposition(**{trait: level}))) for level in (1, 3, 5)}
    assert len(texts) == 3


@settings(deadline=None, max_examples=40)
@given(traits=st.tuples(LEVELS, LEVELS, LEVELS), bias=UNIT)
def test_every_profile_becomes_text(traits, bias):
    """The function is total, repeatable, speaks to the agent and reaches the system message.

    §5.3.1 "Let ϕ : Θ → String be a verbalization function"
    Eq. 23 "are highly empathetic"
    Eq. 23 "explicit description of how the agent is intended to reason"
    """
    from hindsight_memory.cara.verbalization import describe_disposition, reflection_system_message

    disposition = make_disposition(*traits, bias)
    text = describe_disposition(disposition)
    assert isinstance(text, str)
    assert re.search(r"\byou\b", text, re.IGNORECASE)
    assert text == describe_disposition(make_disposition(*traits, bias))
    assert text in reflection_system_message(make_profile(disposition))


def test_example_of_a_trusting_profile():
    """The example sentence of Eq. 23 for the first configuration of the motivation.

    §5.1 Motivation "low skepticism (S = 1), flexible interpretation"
    Eq. 23 "generally trusting, interpret language flexibly"
    Eq. 23 "generally trusting, interpret language flexibly"
    """
    from hindsight_memory.cara.verbalization import describe_disposition

    text = describe_disposition(make_disposition(*WARM)).lower()
    assert "trusting" in text
    assert "flexibl" in text
    assert "highly empathetic" in text


def test_example_of_a_skeptical_profile():
    """The opposite configuration. §5.1 Motivation "high skepticism (S = 5), highly literal interpretation"."""
    from hindsight_memory.cara.verbalization import describe_disposition

    text = describe_disposition(make_disposition(*STRICT)).lower()
    assert "skeptical" in text
    assert "literal" in text
    assert "detached" in text


@pytest.mark.parametrize(
    ("trait", "low", "high"),
    [
        (
            "skepticism",
            r"trust\b|explor|open|benefit|accept|willing",
            r"evidence|cautio|careful|unsupported|quality|scrutin|question|proof|doubt|verif",
        ),
        (
            "literalism",
            r"between|lines|impl|infer|abstract|goal|intent",
            r"exact|explicit|precise|wording|instruction|stated|written",
        ),
        (
            "empathy",
            r"blunt|task|direct",
            r"emotion|interpersonal|support|face|feeling|people|impact",
        ),
    ],
)
def test_words_state_the_intended_effect(trait, low, high):
    """The words only one end uses tell how to reason and communicate, not just a label.

    Intended Effects on Reasoning "greater emphasis on evidence quality"
    Intended Effects on Reasoning "exact wording and explicit instructions"
    Intended Effects on Reasoning "emotional context and interpersonal impact"
    Intended Effects on Reasoning "intended to reason and communicate"
    """
    from hindsight_memory.cara.verbalization import reflection_system_message

    lowest, highest = (
        set(re.findall(r"[a-z]+", reflection_system_message(make_profile(make_disposition(**{trait: level}))).lower()))
        for level in (1, 5)
    )
    assert re.search(low, " ".join(sorted(lowest - highest)))
    assert re.search(high, " ".join(sorted(highest - lowest)))


@pytest.mark.parametrize("background", ["I build robots in Oslo.", "", 'I say "no" {often}.\nI like 100% tea.'])
def test_system_message_has_name_background_and_traits(background):
    """All three parts are in the system message, not the user message (our decision).

    Intended Effects on Reasoning "natural language verbalization in system prompts"
    Intended Effects on Reasoning "so it can be injected into system messages"
    Intended Effects on Reasoning "bank’s name n, background h, and verbalized behavioral profile"
    """
    from hindsight_memory.cara.reflection import reflection_prompt
    from hindsight_memory.cara.verbalization import describe_disposition, reflection_system_message

    profile = make_profile(make_disposition(*WARM), background)
    prompt = reflection_prompt(profile, "Is remote work good?", [])
    for message in (reflection_system_message(profile), prompt.system):
        assert "Marvin" in message
        assert background in message
        assert describe_disposition(profile.disposition) in message
    assert "Is remote work good?" in prompt.user


def message_at(bias):
    """Return the system message of a skeptical profile at a bias strength."""
    from hindsight_memory.cara.verbalization import reflection_system_message

    return reflection_system_message(make_profile(make_disposition(*STRICT, bias)))


@pytest.mark.parametrize("bias", [0.0, 0.2, 0.32])
def test_low_bias_asks_for_objectivity(bias):
    """Near zero the message stresses facts over style.

    §5.2.1 "reasoning is primarily fact-based"
    Intended Effects on Reasoning "emphasize objectivity and downplay stylistic constraints"
    """
    text = message_at(bias).lower()
    assert re.search(r"objectiv", text)
    assert "opinionated" not in text


@pytest.mark.parametrize("bias", [0.34, 0.5, 0.66])
def test_middle_bias_balances(bias):
    """In the middle the message balances facts and preferences.

    §5.2.1 "moderate influence from the behavioral profile"
    Intended Effects on Reasoning "balance factual neutrality with preference-conditioned behavior"
    """
    assert re.search(r"balanc|moderate", message_at(bias).lower())


@pytest.mark.parametrize("bias", [0.68, 0.85, 1.0])
def test_high_bias_asks_for_strong_opinions(bias):
    """Near one the message asks for stronger language.

    §5.2.1 "there is strong preference-conditioned behavior"
    Intended Effects on Reasoning "stronger, more opinionated language"
    """
    assert re.search(r"opinionated|strong", message_at(bias).lower())


@pytest.mark.parametrize("bias", [0.2, 0.5, 0.85])
def test_bias_value_is_in_the_message(bias):
    """The number itself reaches the model (our decision).

    §5.2.1 "controls how strongly the behavioral profile should shape opinion"
    """
    assert any(float(number) == pytest.approx(bias) for number in re.findall(r"\d+\.\d+", message_at(bias)))


@pytest.mark.parametrize("band", [(0.0, 0.2, 0.32), (0.34, 0.5, 0.66), (0.68, 0.85, 1.0)])
def test_wording_is_the_same_inside_a_band(band):
    """The words change only at 0.33 and 0.67 (our decision)."""
    assert len({without_numbers(message_at(bias)) for bias in band}) == 1


def test_three_bands_have_three_wordings():
    """Just across a border the wording changes (our decision).

    §5.2.1 "controls how strongly the behavioral profile should shape opinion"
    Intended Effects on Reasoning "determine how strongly this reflect step is encouraged"
    """
    wordings = [without_numbers(message_at(bias)) for bias in (0.32, 0.34, 0.66, 0.68)]
    assert wordings[0] != wordings[1]
    assert wordings[1] == wordings[2]
    assert wordings[2] != wordings[3]
    assert wordings[0] != wordings[3]


def test_same_facts_different_profiles():
    """Two agents see the same facts in the same words and get different instructions.

    Recall "uses this profile to modulate the generation process"
    3.3 Component Architecture "align with the configured behavioral style"
    §5.1 Motivation "enables creative flexibility and spontaneous innovation"
    §5.1 Motivation "the same facts might instead yield"
    §5.1 Motivation "systematically shape opinion formation"
    Intended Effects on Reasoning "different configurations encourage different emphases"
    """
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    def answer(prompt):
        return "It enables creative flexibility." if "trusting" in prompt.system.lower() else "It lacks structure."

    seen = []
    for traits in (WARM, STRICT):
        store, model = open_store(), ScriptedLanguageModel(answer)
        make_recorder(store).record_facts(BANK, [make_narrative("Remote work removes the commute")])
        with open_memory_over(store, model) as memory:
            memory.set_profile(BANK, make_profile(make_disposition(*traits, 1.0)))
            reflection = memory.reflect(BANK, "Is remote work good?")
        seen.append((reflection.answer, model.prompts[0]))
    (warm_answer, warm_prompt), (strict_answer, strict_prompt) = seen
    assert warm_answer == "It enables creative flexibility."
    assert strict_answer == "It lacks structure."
    assert "Remote work removes the commute" in warm_prompt.user
    assert warm_prompt.user == strict_prompt.user
    assert warm_prompt.system != strict_prompt.system


def test_profile_set_once_shapes_every_reflection():
    """The profile belongs to the bank, so callers do not repeat it.

    §5 "rather than as a one-off prompt decoration"
    §5 CARA "uses this profile when forming and updating opinions"
    Intended Effects on Reasoning "determine how strongly this reflect step is encouraged"
    """
    from hindsight_memory.cara.verbalization import reflection_system_message
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    model = ScriptedLanguageModel("Yes.")
    first, second = make_profile(make_disposition(*WARM, 0.1)), make_profile(make_disposition(*STRICT, 0.9))
    with open_memory_over(open_store(), model) as memory:
        for profile in (first, second):
            memory.set_profile(BANK, profile)
            for query in ("Is tea good?", "Is coffee good?"):
                before = len(model.prompts)
                memory.reflect(BANK, query)
                assert reflection_system_message(profile) in model.prompts[before].system
