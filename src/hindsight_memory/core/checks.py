"""Argument checks shared by the public functions.

`checked` holds every argument against its annotation. The `require_*` functions check what a type cannot say.
Only the call that enters the package is checked. What the package passes on to itself, mypy has checked already.
"""

import inspect
import math
import typing
from collections.abc import Callable
from contextvars import ContextVar
from datetime import datetime
from functools import cache, wraps
from numbers import Real
from typing import Any, Final

from hindsight_memory.core.annotations import matcher_of
from hindsight_memory.core.errors import InvalidArgumentError

__all__ = ["checked", "require_aware", "require_positive", "require_text", "require_unit_interval"]


_is_inside: Final = ContextVar("is_inside", default=False)


def checked[Target: Callable[..., Any]](target: Target) -> Target:
    """Make a function, or a class with its public methods, refuse arguments that do not fit their annotations.

    Args:
        target: The function or class.

    Returns:
        The same class, or the function with the check in front.

    Raises:
        InvalidArgumentError: At a call, naming the argument that does not fit.

    """
    if not callable(target):
        raise InvalidArgumentError(f"target must be a function or a class, not {type(target).__name__}")
    if not isinstance(target, type):
        return typing.cast("Target", _check_calls(target))
    for name, member in list(vars(target).items()):
        if isinstance(member, classmethod):
            setattr(target, name, classmethod(_check_calls(member.__func__)))
        elif inspect.isfunction(member) and (name == "__init__" or not name.startswith("_")):
            setattr(target, name, _check_calls(member))
    return target


def _check_calls(function: Callable[..., Any]) -> Callable[..., Any]:
    """Put the check in front of a function."""
    parameters = inspect.signature(function).parameters
    names = tuple(parameters)
    rest = next((name for name, one in parameters.items() if one.kind is inspect.Parameter.VAR_KEYWORD), "")

    @cache  # the annotations may name things that are defined further down
    def expectations() -> dict[str, tuple[Callable[[Any], bool], object]]:
        hints = typing.get_type_hints(function)
        return {name: (matcher_of(hints[name]), hints[name]) for name in names if name in hints}

    @wraps(function)
    def call(*args: Any, **kwargs: Any) -> Any:
        if _is_inside.get():
            return function(*args, **kwargs)
        expected = expectations()
        for name, argument in (*zip(names, args, strict=False), *kwargs.items()):
            known = name if name in parameters else rest
            if known not in expected:
                continue
            fits, hint = expected[known]
            if not fits(argument):
                wanted = hint.__name__ if isinstance(hint, type) else hint
                raise InvalidArgumentError(f"{name} must fit {wanted}, not {_describe(argument)}")
        entered = _is_inside.set(True)
        try:
            return function(*args, **kwargs)
        finally:
            _is_inside.reset(entered)

    return call


def _describe(argument: object) -> str:
    """Name the type of an argument, and of its elements, without showing what it holds."""
    if isinstance(argument, (list, tuple, set, frozenset)):
        return f"{type(argument).__name__} of {', '.join(sorted({type(each).__name__ for each in argument}))}"
    return "nan" if isinstance(argument, float) and math.isnan(argument) else type(argument).__name__


@checked
def require_text(name: str, text: object) -> str:
    """Accept only a string with visible characters.

    Args:
        name: The argument's name, used in the message.
        text: What the caller passed.

    Returns:
        The same string.

    Raises:
        InvalidArgumentError: It is not a string, or it is blank.

    """
    if not isinstance(text, str):
        raise InvalidArgumentError(f"{name} must be a string, not {type(text).__name__}")
    if not text.strip():
        raise InvalidArgumentError(f"{name} must not be blank")
    return text


@checked
def require_positive(name: str, count: object) -> int:
    """Accept only an integer of at least 1.

    Args:
        name: The argument's name, used in the message.
        count: What the caller passed.

    Returns:
        The same integer.

    Raises:
        InvalidArgumentError: It is not an integer, or it is below 1.

    """
    if isinstance(count, bool) or not isinstance(count, int):
        raise InvalidArgumentError(f"{name} must be an integer, not {type(count).__name__}")
    if count < 1:
        raise InvalidArgumentError(f"{name} must be at least 1, not {count}")
    return count


@checked
def require_unit_interval(name: str, number: object) -> float:
    """Accept only a real number in [0, 1].

    Args:
        name: The argument's name, used in the message.
        number: What the caller passed.

    Returns:
        The number as a float.

    Raises:
        InvalidArgumentError: It is not a real number, or it is outside [0, 1].

    """
    if isinstance(number, bool) or not isinstance(number, Real):
        raise InvalidArgumentError(f"{name} must be a number, not {type(number).__name__}")
    fraction = float(number)
    if not 0 <= fraction <= 1:
        raise InvalidArgumentError(f"{name} must be between 0 and 1, not {number}")
    return fraction


@checked
def require_open_unit_interval(name: str, number: object) -> float:
    """Accept only a real number strictly between 0 and 1.

    Args:
        name: The argument's name, used in the message.
        number: What the caller passed.

    Returns:
        The number as a float.

    Raises:
        InvalidArgumentError: It is not a real number, or it is 0, 1 or outside.

    """
    fraction = require_unit_interval(name, number)
    if fraction in (0.0, 1.0):
        raise InvalidArgumentError(f"{name} must be strictly between 0 and 1, not {number}")
    return fraction


@checked
def require_aware(name: str, moment: object) -> datetime:
    """Accept only a datetime with a time zone.

    Args:
        name: The argument's name, used in the message.
        moment: What the caller passed.

    Returns:
        The same datetime.

    Raises:
        InvalidArgumentError: It is not a datetime, or it has no time zone.

    """
    if not isinstance(moment, datetime):
        raise InvalidArgumentError(f"{name} must be a datetime, not {type(moment).__name__}")
    if moment.utcoffset() is None:
        raise InvalidArgumentError(f"{name} must have a time zone")
    return moment
