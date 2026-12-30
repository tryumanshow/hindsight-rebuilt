"""The background and the words for a disposition."""

import itertools
from collections.abc import Callable

import pytest

from hindsight_memory.cara.backgrounds import merge_background
from hindsight_memory.cara.verbalization import describe_disposition, reflection_system_message
from hindsight_memory.core.contracts import Prompt
from hindsight_memory.core.errors import InvalidArgumentError, ModelResponseError
from hindsight_memory.core.profile import BankProfile, Disposition
from hindsight_memory.official.cara import backgrounds as official
from hindsight_memory.testing.fakes import ScriptedLanguageModel

Merge = Callable[[ScriptedLanguageModel, str, str], str]


@pytest.mark.parametrize(
    ("background", "merge", "calls"),
    [("", merge_background, 2), ("I bake.", merge_background, 2), ("I bake.", official.merge_background, 1)],
)
def test_requests_per_merge(background: str, merge: Merge, calls: int) -> None:
    model = ScriptedLanguageModel(" I bake and sail.\n")
    assert merge(model, background, "You sail") == "I bake and sail."
    assert len(model.prompts) == calls


def test_nothing_replaces_a_background_with_nothing() -> None:
    with pytest.raises(InvalidArgumentError, match="snippet"):
        merge_background(ScriptedLanguageModel(), "I bake.", " ")
    with pytest.raises(ModelResponseError, match="empty"):
        merge_background(ScriptedLanguageModel(" "), "I bake.", "You sail")


@pytest.mark.parametrize("answer", ["", "(empty)", "None", "n/a"])
def test_official_keeps_the_snippet_when_the_model_gives_nothing(answer: str) -> None:
    assert official.merge_background(ScriptedLanguageModel(answer), "I bake.", "You sail") == "You sail"


def test_official_joins_both_when_the_model_fails() -> None:
    def fail(_: Prompt) -> str:
        raise ModelResponseError("no")

    merged = official.merge_background(ScriptedLanguageModel(fail), "I bake.", "You sail")
    assert merged == "I bake. You sail"


@pytest.mark.parametrize(
    ("levels", "words"),
    [
        ((1, 1, 1), ["trust", "abstraction", "blunt"]),
        ((5, 5, 5), ["skeptical", "literally", "supportive", "face-saving"]),
    ],
)
def test_the_words_of_the_paper_describe_the_ends(levels: tuple[int, int, int], words: list[str]) -> None:
    description = describe_disposition(Disposition(*levels))
    assert [word for word in words if word not in description] == []


def test_every_level_reads_differently() -> None:
    texts = {describe_disposition(Disposition(*levels)) for levels in itertools.product(range(1, 6), repeat=3)}
    assert len(texts) == 125


def test_a_blank_background_leaves_no_gap() -> None:
    assert "background" not in reflection_system_message(BankProfile("Ann"))
    assert "Your background:\nI bake." in reflection_system_message(BankProfile("Ann", background="I bake."))
