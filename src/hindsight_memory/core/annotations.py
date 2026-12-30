"""Turns a type annotation into a predicate on values. `checks.checked` is its only user."""

import math
import types
import typing
from collections.abc import Callable, Collection, Mapping
from numbers import Integral, Real
from typing import Any, Final

from hindsight_memory.core.errors import InvalidArgumentError

__all__ = ["matcher_of"]


type Matcher = Callable[[Any], bool]


def matcher_of(hint: Any) -> Matcher:
    """Make a predicate that tells whether a value fits a type.

    Args:
        hint: The annotation, with its names resolved.

    Returns:
        The predicate. It reads every element of a collection, but not of an iterator, which can be read only once.

    Raises:
        InvalidArgumentError: It is no annotation of a value.

    """
    hint = _resolve(hint)
    if hint in _SIMPLE:
        return _SIMPLE[hint]
    origin, arguments = typing.get_origin(hint), typing.get_args(hint)
    if origin in _GENERIC:
        return _GENERIC[origin](arguments)
    if isinstance(origin, type) and issubclass(origin, Mapping):
        return _match_mapping(origin, arguments)
    if isinstance(origin, type) and origin.__module__ in {"collections.abc", "builtins"}:
        return _match_elements(origin, arguments[0])
    if getattr(hint, "_is_protocol", False):
        return _match_protocol(hint)
    expected = origin or hint
    if not isinstance(expected, type):
        raise InvalidArgumentError(f"hint must be a type, not {hint!r}")
    return lambda value: isinstance(value, expected)


def _resolve(hint: Any) -> Any:
    """Follow aliases and type variables to what they stand for."""
    if isinstance(hint, typing.TypeVar):
        return _resolve(hint.__bound__ or Any)
    if isinstance(hint, typing.TypeAliasType):
        return _resolve(hint.__value__)
    origin = typing.get_origin(hint)
    return _resolve(origin) if isinstance(origin, typing.TypeAliasType) else hint


def _match_union(options: tuple[Any, ...]) -> Matcher:
    """Accept what fits any of the options."""
    matchers = [matcher_of(option) for option in options]
    return lambda value: any(fits(value) for fits in matchers)


def _match_class(bases: tuple[Any, ...]) -> Matcher:
    """Accept a class below the given one."""
    base = _resolve(bases[0])
    return lambda value: isinstance(value, type) and issubclass(value, base)


def _match_tuple(elements: tuple[Any, ...]) -> Matcher:
    """Accept a tuple of this very shape, or of any length for `tuple[X, ...]`."""
    if elements[-1] is Ellipsis:
        return _match_elements(tuple, elements[0])
    matchers = [matcher_of(element) for element in elements]
    return lambda value: (
        isinstance(value, tuple)
        and len(value) == len(matchers)
        and all(fits(element) for fits, element in zip(matchers, value, strict=True))
    )


def _match_mapping(origin: type[Mapping[Any, Any]], arguments: tuple[Any, ...]) -> Matcher:
    """Accept a mapping whose keys and values fit."""
    fits_key, fits_value = map(matcher_of, arguments)
    return lambda value: (
        isinstance(value, origin) and all(fits_key(key) and fits_value(held) for key, held in value.items())
    )


def _match_elements(origin: type, element: Any) -> Matcher:
    """Accept a collection whose elements fit. A string is no collection of strings."""
    fits = matcher_of(element)
    return lambda value: (
        isinstance(value, origin)
        and not isinstance(value, str)
        and (not isinstance(value, Collection) or all(map(fits, value)))
    )


def _match_protocol(protocol: type) -> Matcher:
    """Accept an object that has every member of the protocol."""
    bases = [base for base in protocol.__mro__ if vars(base).get("_is_protocol")]
    members = {name for base in bases for name in vars(base) if not name.startswith("_")}
    return lambda value: all(hasattr(value, member) for member in members)


def _accept(_: object) -> bool:
    """Accept anything."""
    return True


def _is_whole(value: object) -> bool:
    """Tell a whole number from a truth value."""
    return isinstance(value, Integral) and not isinstance(value, bool)


def _is_number(value: object) -> bool:
    """Accept a number that can be compared."""
    return isinstance(value, Real) and not isinstance(value, bool) and not math.isnan(value)


_SIMPLE: Final[dict[Any, Matcher]] = {Any: _accept, object: _accept, int: _is_whole, float: _is_number}
_GENERIC: Final[dict[Any, Callable[[tuple[Any, ...]], Matcher]]] = {
    typing.Union: _match_union,
    types.UnionType: _match_union,
    type: _match_class,
    tuple: _match_tuple,
    Callable: lambda _: callable,
}
