"""Count the public names of the package and those without a docstring or full type annotations."""

import importlib
import inspect
import json
import pkgutil
from typing import TypeAliasType

import hindsight_memory


def is_untyped(function: object) -> bool:
    """Tell whether a parameter or the return of ``function`` lacks an annotation."""
    signature = inspect.signature(function)  # type: ignore[arg-type]
    parameters = [parameter for name, parameter in signature.parameters.items() if name not in ("self", "cls")]
    return signature.return_annotation is signature.empty or any(
        parameter.annotation is parameter.empty for parameter in parameters
    )


def has_docstring(symbol: object) -> bool:
    """Tell whether ``symbol`` was documented by hand. Python fills in the signature of a bare dataclass."""
    text = (getattr(symbol, "__doc__", None) or "").strip()
    return bool(text) and not text.startswith(f"{getattr(symbol, '__name__', '')}(")


def public_methods(owner: type) -> list[object]:
    """Return the functions behind the public methods and properties that ``owner`` defines."""
    found = [member for name, member in vars(owner).items() if not name.startswith("_")]
    unwrapped = [getattr(member, "fget", None) or getattr(member, "__func__", member) for member in found]
    return [member for member in unwrapped if inspect.isfunction(member)]


def main() -> None:
    """Print one EVIDENCE line."""
    public = untyped = undocumented = 0
    for info in pkgutil.walk_packages(hindsight_memory.__path__, "hindsight_memory."):
        module = importlib.import_module(info.name)
        for name in getattr(module, "__all__", ()):
            symbol = getattr(module, name)
            public += 1
            if isinstance(symbol, TypeAliasType):  # a type needs no annotation
                continue
            if not inspect.isfunction(symbol) and not inspect.isclass(symbol):
                # A constant has no docstring of its own, so only its annotation counts.
                untyped += name not in inspect.get_annotations(module)
                continue
            members = [symbol] if inspect.isfunction(symbol) else [symbol, *public_methods(symbol)]
            undocumented += not all(has_docstring(member) for member in members)
            functions = [member for member in members if inspect.isfunction(member)]
            constructor = vars(symbol).get("__init__") if inspect.isclass(symbol) else None
            if inspect.isfunction(constructor) and constructor.__module__ == module.__name__:  # not Python's own
                functions.append(constructor)
            untyped += any(is_untyped(function) for function in functions)
    print("EVIDENCE " + json.dumps({"public_symbols": public, "untyped": untyped, "undocumented": undocumented}))


if __name__ == "__main__":
    main()
