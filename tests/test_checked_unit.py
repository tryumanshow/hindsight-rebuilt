"""Arguments are held against their annotations."""

from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import datetime
from typing import Any, Protocol

import numpy as np
import pytest
from pydantic import BaseModel

from hindsight_memory.core.checks import checked
from hindsight_memory.core.config import Effort
from hindsight_memory.core.errors import InvalidArgumentError
from hindsight_memory.core.records import Embedding
from hindsight_memory.official.prompting.schemas import Verdict


class Speaker(Protocol):
    """Something that speaks."""

    def speak(self) -> str:
        """Speak."""


class Dog:
    """A speaker that does not say so."""

    def speak(self) -> str:
        return "woof"


@checked
class Counter:
    """Counts."""

    def __init__(self, start: int) -> None:
        self.count = start

    def add(self, *, step: int = 1) -> int:
        return self.count + step

    @classmethod
    def parse(cls, text: str) -> "Counter":
        return cls(int(text))


FITTING: list[tuple[Any, Any]] = [
    (int, np.int64(3)),
    (float, 3),
    (float, np.float32(0.5)),
    (str | None, None),
    (Sequence[str], ("a", "b")),
    (Sequence[Sequence[int]], [[1], []]),
    (tuple[int, str], (1, "a")),
    (tuple[int, ...], ()),
    (Mapping[str, float], {"a": 1}),
    (Iterable[int], iter(["read by nobody"])),
    (Callable[[int], int], abs),
    (type[BaseModel], Verdict),
    (Speaker, Dog()),
    (Embedding, np.zeros(3, np.float32)),
    (Any, object()),
]
WRONG: list[tuple[Any, Any]] = [
    (int, True),
    (int, 1.0),
    (float, float("nan")),
    (float, "1"),
    (str | None, 1),
    (Sequence[str], "ab"),
    (Sequence[str], ["a", 1]),
    (Sequence[Sequence[int]], [[1], ["a"]]),
    (tuple[int, str], (1, "a", "b")),
    (tuple[int, ...], [1]),
    (Mapping[str, float], {"a": "b"}),
    (Mapping[str, float], {1: 1.0}),
    (Iterable[int], ["a"]),
    (Callable[[int], int], 3),
    (type[BaseModel], int),
    (type[BaseModel], Verdict(is_correct=True, explanation="")),
    (Speaker, object()),
    (Embedding, [0.0]),
    (Effort, "low"),
    (datetime, 0),
]


def take(hint: Any) -> Callable[..., Any]:
    def function(argument: Any) -> Any:
        return argument

    function.__annotations__["argument"] = hint
    return checked(function)


@pytest.mark.parametrize(("hint", "argument"), FITTING)
def test_a_fitting_argument_arrives_unchanged(hint: Any, argument: Any) -> None:
    assert take(hint)(argument) is argument


@pytest.mark.parametrize(("hint", "argument"), WRONG)
def test_a_wrong_argument_is_named(hint: Any, argument: Any) -> None:
    for call in (lambda: take(hint)(argument), lambda: take(hint)(argument=argument)):
        with pytest.raises(InvalidArgumentError, match=r"^argument must fit"):
            call()


def test_the_message_does_not_show_the_argument() -> None:
    with pytest.raises(InvalidArgumentError) as caught:
        take(Sequence[int])(["a secret"])
    assert "secret" not in str(caught.value)


def test_a_class_is_checked_with_its_public_methods() -> None:
    assert Counter.parse("1").add() == 2
    calls: list[tuple[str, Callable[[], object]]] = [
        ("start", lambda: Counter("1")),  # type: ignore[arg-type]
        ("step", lambda: Counter(1).add(step="1")),  # type: ignore[arg-type]
        ("text", lambda: Counter.parse(1)),  # type: ignore[arg-type]
    ]
    for name, call in calls:
        with pytest.raises(InvalidArgumentError, match=f"^{name} must fit"):
            call()


def test_extra_keywords_are_checked() -> None:
    @checked
    def fill(**parts: str) -> int:
        return len(parts)

    assert fill(a="1", b="2") == 2
    with pytest.raises(InvalidArgumentError, match=r"^b must fit"):
        fill(a="1", b=2)  # type: ignore[arg-type]


def test_only_the_outermost_call_is_checked() -> None:
    inner = take(int)

    @checked
    def outer(argument: str) -> Any:
        return inner(argument)

    assert outer("a") == "a"
    with pytest.raises(InvalidArgumentError):
        inner("a")


def test_an_error_inside_does_not_switch_the_check_off() -> None:
    @checked
    def fail(argument: int) -> None:
        raise ZeroDivisionError(argument)

    with pytest.raises(ZeroDivisionError):
        fail(1)
    with pytest.raises(InvalidArgumentError):
        fail("a")  # type: ignore[arg-type]
