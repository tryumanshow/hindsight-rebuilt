"""The public names explain themselves and the README example runs."""

import importlib
import inspect
import pkgutil
import re
import subprocess
import sys
from dataclasses import is_dataclass
from pathlib import Path


def public_callables():
    """Yield the name and object of every public class, function, method and property."""
    import hindsight_memory

    modules = [hindsight_memory.__name__]
    modules += [found.name for found in pkgutil.walk_packages(hindsight_memory.__path__, "hindsight_memory.")]
    for module_name in modules:
        module = importlib.import_module(module_name)
        for name in getattr(module, "__all__", ()):
            member = getattr(module, name)
            if getattr(member, "__module__", None) != module_name:
                continue
            if inspect.isfunction(member):
                yield f"{module_name}.{name}", member
            elif inspect.isclass(member):
                yield f"{module_name}.{name}", member
                for method_name, method in vars(member).items():
                    is_written_init = method_name == "__init__" and not is_dataclass(member)
                    if method_name.startswith("_") and not is_written_init:
                        continue
                    function = method.fget if isinstance(method, property) else method
                    if inspect.isfunction(function) and function.__module__ == module_name:
                        yield f"{module_name}.{name}.{method_name}", function


def test_public_names_have_docstrings():
    """Nothing public is undocumented. form:library "Every public name has a docstring"."""
    members = dict(public_callables())
    assert "hindsight_memory.engine.memory.HindsightMemory.retain" in members
    assert [name for name, member in members.items() if not (member.__doc__ or "").strip()] == []


def test_public_names_have_annotations():
    """Every parameter and return value has a type. form:library "docstring and type annotations"."""
    untyped = []
    functions = {name: member for name, member in public_callables() if inspect.isfunction(member)}
    for name, function in functions.items():
        signature = inspect.signature(function)
        parameters = [parameter for key, parameter in signature.parameters.items() if key not in {"self", "cls"}]
        if signature.return_annotation is inspect.Signature.empty or any(
            parameter.annotation is inspect.Parameter.empty for parameter in parameters
        ):
            untyped.append(name)
    assert functions
    assert untyped == []


def test_readme_example_runs(tmp_path):
    """The first example that retains runs as it is. form:library "with a short runnable example"."""
    import hindsight_memory

    readme = Path(hindsight_memory.__file__).parents[2] / "README.md"
    examples = re.findall(r"```python\n(.*?)```", readme.read_text(encoding="utf-8"), re.DOTALL)
    example = next((code for code in examples if ".retain(" in code), "")
    assert ".recall(" in example
    assert ".reflect(" in example
    script = tmp_path / "example.py"
    script.write_text(example, encoding="utf-8")
    out = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, timeout=120, check=False)
    assert out.returncode == 0, out.stderr
