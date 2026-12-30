"""Gives every argument of every public call wrong values and expects an error that names the argument.

The calls come from the `__all__` of the packages; one right call of each is in tools/prod/arg_examples.py. The wrong values
are an unrelated object, an unrelated element inside a list or mapping, NaN for a number, and an array of another length.
The calls run in a process of their own. Standard library only.

An example that needs a service that is not there raises unittest.SkipTest with the reason. Its call is a violation, unless
the caller of `check` takes such calls in the list `unserved`; the other calls are checked all the same.
"""
from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import enum
import functools
import importlib
import importlib.util
import inspect
import json
import linecache
import math
import os
import pkgutil
import re
import signal
import subprocess
import sys
import tempfile
import traceback
import typing
import unittest
from pathlib import Path

EXAMPLES_FILE = "tools/prod/arg_examples.py"
CALL_TIMEOUT_S = 20  # one call
TIMEOUT_S = 900  # all calls
MIN_REASON = 20  # characters of a reason in ACCEPTS
ACCEPTS_MIN, ACCEPTS_SHARE = 3, 0.1  # reasons allowed: 3 or a tenth of the tested arguments, whichever is more


class _Unrelated:
    __slots__ = ()

    def __repr__(self) -> str:
        return "<unrelated>"


class _Hang(BaseException):
    pass


@dataclasses.dataclass
class Target:
    label: str
    params: list
    call: typing.Callable
    owner: type | None = None
    record: bool = False
    also: tuple = ()
    names: set = dataclasses.field(default_factory=set)


def _public(name: str) -> bool:
    return not name.startswith("_")


def _in(mod: str | None, packages: list[str]) -> bool:
    return isinstance(mod, str) and mod.split(".")[0] in packages


def _callable(obj) -> bool:
    alias = not inspect.isclass(obj) and not inspect.isroutine(obj) and type(obj).__module__ in ("typing", "types")
    return callable(obj) and not alias


def _modules(packages: list[str], emit) -> list:
    out, todo = [], list(packages)
    while todo:
        name = todo.pop(0)
        try:
            mod = importlib.import_module(name)
        except BaseException as e:
            emit("module_error", module=name, error=_describe(e))
            continue
        out.append(mod)
        if hasattr(mod, "__path__"):
            todo += [f"{name}.{m.name}" for m in pkgutil.iter_modules(mod.__path__)
                     if _public(m.name) and m.name not in ("tests", "test", "conftest")]
    return out


def _exports(mod, packages: list[str], entry_points: set[str], emit) -> list[tuple[str, object]]:
    def defined_here(obj) -> bool:
        where = getattr(obj, "__module__", None)
        return (_callable(obj) and hasattr(obj, "__qualname__")
                and (where == mod.__name__ or hasattr(mod, "__path__") and _in(where, packages)))
    own = [n for n, o in vars(mod).items() if _public(n) and defined_here(o)]
    declared = getattr(mod, "__all__", None)
    if declared is None:
        cli = [n for n in own if f"{mod.__name__}:{n}" in entry_points]
        for n in cli:
            emit("skip", what=f"{mod.__name__}.{n}", why="command line entry point ([project.scripts])")
        return [(n, vars(mod)[n]) for n in own if n not in cli]
    out = []
    for n in declared:
        try:
            out.append((n, getattr(mod, n)))
        except AttributeError:
            emit("violation", target=f"{mod.__name__}.{n}", text="in __all__ but not in the module")
    for n in own:
        if n not in declared and vars(mod)[n].__module__ == mod.__name__:
            emit("skip", what=f"{mod.__name__}.{n}", why="not in __all__")
    return out


def _annotation(p: inspect.Parameter) -> str:
    if p.annotation is p.empty:
        return ""
    if isinstance(p.annotation, str):
        return p.annotation
    return getattr(p.annotation, "__name__", None) or str(p.annotation)


def _signature(fn, drop_first: bool = False) -> list | None:
    try:
        ps = list(inspect.signature(fn).parameters.values())
    except (ValueError, TypeError):
        return None
    return [(p.name, p.kind, _annotation(p)) for p in ps[1 if drop_first else 0:]]


def _generated(fn) -> bool:
    fn = getattr(fn, "__func__", fn)
    return getattr(getattr(fn, "__code__", None), "co_filename", "").startswith("<")


def _is_record(cls: type, init) -> bool:
    if "__attrs_attrs__" in vars(cls) or not _generated(init):
        return False
    return issubclass(cls, tuple) or dataclasses.is_dataclass(cls) and not hasattr(cls, "__post_init__")


def _bind(params: list, ex: dict) -> tuple[list, dict]:
    spread = any(k is inspect.Parameter.VAR_POSITIONAL and ex.get(n) for n, k, _ in params)
    args, kw = [], {}
    for name, kind, _ in params:
        if name not in ex:
            continue
        if kind is inspect.Parameter.VAR_POSITIONAL:
            args += list(ex[name])
        elif kind is inspect.Parameter.VAR_KEYWORD:
            kw.update(ex[name])
        elif kind is inspect.Parameter.POSITIONAL_ONLY or spread and kind is inspect.Parameter.POSITIONAL_OR_KEYWORD:
            args.append(ex[name])
        else:
            kw[name] = ex[name]
    return args, kw


def _caller(get, params: list | None):
    def call(ex: dict):
        args, kw = _bind(params, ex) if params is not None else ([], {k: v for k, v in ex.items() if k != "self"})
        return get(ex)(*args, **kw)
    return call


def _class_targets(path: str, cls: type, packages: list[str], emit):
    if issubclass(cls, BaseException):
        return emit("skip", what=path, why="exception class")
    if getattr(cls, "_is_protocol", False) or hasattr(cls, "__total__"):
        return emit("skip", what=path, why="Protocol or TypedDict, nothing to call")
    owner = next((c for c in cls.__mro__ if ("__init__" in vars(c) or "__new__" in vars(c))
                  and not vars(c).get("_is_protocol")), object)
    if issubclass(cls, enum.Enum) or inspect.isabstract(cls) or not _in(owner.__module__, packages):
        emit("skip", what=f"{path}()", why="no constructor of its own (enum, abstract class or inherited from outside)")
    else:
        init = vars(owner).get("__init__") or vars(owner)["__new__"]
        params = _signature(cls)
        yield id(init), Target(path, params, _caller(lambda ex: cls, params), record=_is_record(cls, init))
    seen = set()
    for c in cls.__mro__:
        for name, raw in vars(c).items():
            if name in seen or not (_public(name) or name == "__call__"):
                continue
            seen.add(name)
            if not _in(c.__module__, packages) or vars(c).get("_is_protocol") or getattr(raw, "__isabstractmethod__", False):
                continue
            label = f"{path}.{name}"
            if isinstance(raw, property):
                if raw.fset is not None:
                    params = _signature(raw.fset, drop_first=True)
                    yield id(raw.fset), Target(label, params, functools.partial(_set, name, params), cls, also=(name,))
            elif isinstance(raw, (classmethod, staticmethod)):
                fn = getattr(cls, name)
                params = _signature(fn)
                yield id(raw.__func__), Target(label, params, _caller(lambda ex, fn=fn: fn, params))
            elif not inspect.isclass(raw) and callable(raw) and hasattr(type(raw), "__get__"):
                params = _signature(raw, drop_first=True)
                yield id(raw), Target(label, params, _caller(lambda ex, n=name: getattr(ex["self"], n), params), cls)


def _set(name: str, params: list, ex: dict) -> None:
    setattr(ex["self"], name, ex[params[0][0]])


def targets(packages: list[str], entry_points: set[str], emit) -> list[Target]:
    found: dict[int, tuple[object, set[str]]] = {}
    for mod in _modules(packages, emit):
        for name, obj in _exports(mod, packages, entry_points, emit):
            if not _callable(obj):
                continue
            inner = obj.func if isinstance(obj, functools.partial) else obj
            if not _in(getattr(inner, "__module__", None), packages):
                emit("skip", what=f"{mod.__name__}.{name}", why="defined outside the package")
                continue
            found.setdefault(id(obj), (obj, set()))[1].add(f"{mod.__name__}.{name}")
    out: dict[int, Target] = {}
    for obj, paths in sorted(found.values(), key=lambda x: len(getattr(x[0], "__mro__", ()))):
        path = min(paths, key=lambda p: (p.count("."), p))
        if inspect.isclass(obj):
            made = _class_targets(path, obj, packages, emit)
        else:
            params = _signature(obj)
            made = [(id(obj), Target(path, params, _caller(lambda ex, f=obj: f, params)))]
        for key, t in made:
            if t.params == []:
                continue
            kept = out.setdefault(key, t)
            kept.names |= {p + t.label[len(path):] for p in paths}
    return sorted(out.values(), key=lambda t: t.label)


def _finish(result) -> None:
    async def first(agen):
        async for _ in agen:
            break

    async def enter(cm):
        async with cm:
            pass
    if inspect.isgenerator(result):
        next(result, None)
        result.close()
    elif inspect.iscoroutine(result):
        asyncio.run(result)
    elif inspect.isasyncgen(result):
        asyncio.run(first(result))
    elif isinstance(result, contextlib._GeneratorContextManager):
        with result:
            pass
    elif isinstance(result, contextlib._AsyncGeneratorContextManager):
        asyncio.run(enter(result))


def _run(t: Target, ex: dict) -> BaseException | None:
    def alarm(*_):
        raise _Hang(f"did not end within {CALL_TIMEOUT_S} seconds")
    old = signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, CALL_TIMEOUT_S)
    try:
        _finish(t.call(ex))
    except BaseException as e:
        return e
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old)
    return None


def _describe(e: BaseException) -> str:
    return f"{type(e).__name__}: {' '.join(str(e).split())[:160]}"


_ARTICLES = {"a", "an", "at", "by", "it", "of", "on", "to", "got"}


def _names(e: BaseException, names, roots: list[str]) -> bool:
    if isinstance(e, (_Hang, NameError)):
        return False
    text = " ".join([str(e), *getattr(e, "__notes__", ())]).replace(repr(_Unrelated()), " ")
    if isinstance(e, AttributeError):
        text = re.sub(r"has no attribute '\w+'", " ", text)
    frames = traceback.extract_tb(e.__traceback__)
    last = frames[-1] if frames else None
    broke = bool(last and any(os.path.realpath(last.filename).startswith(r) for r in roots)
                 and not re.search(r"\b(raise|assert)\b", linecache.getline(last.filename, last.lineno or 0)))
    if broke and isinstance(e, LookupError):
        return False
    for n in names:
        w = rf"(?<!\w){re.escape(n)}(?!\w)"
        quoted = rf"['\"`]{re.escape(n)}['\"`]|{w}\s*=|(?:argument|parameter|arg|field)\s+{w}"
        said = rf"{quoted}|^{w}|{w} (?:must|should|is|has|needs|cannot|expects)\b" if n in _ARTICLES else w
        if re.search(quoted if broke else said, text):
            return True
    return False


def _with_bad_element(value) -> list[tuple[str, object]]:
    bad = _Unrelated()
    if isinstance(value, (set, frozenset)):
        return [("one element is an unrelated object", value | {bad})] if value else []
    if type(value) not in (list, tuple, dict) or not value:
        return []
    last = list(value)[-1]

    def put(x):
        if isinstance(value, dict):
            return {**value, last: x}
        return type(value)([*value[:-1], x])
    inner = value[last] if isinstance(value, dict) else last
    return [("the last element is an unrelated object", put(bad))] + [(f"inside: {what}", put(x)) for what, x in _with_bad_element(inner)]


def _length(value) -> int | None:
    shape = getattr(value, "shape", None)
    return shape[0] if hasattr(value, "dtype") and isinstance(shape, tuple) and shape and shape[0] else None


def _probes(t: Target, params: list, name: str, ex: dict):
    kind, note = next((k, a) for n, k, a in params if n == name)
    value, names = ex[name], (name, *t.also)
    if kind is inspect.Parameter.VAR_KEYWORD:
        key = list(value)[-1]
        yield f"{key}=an unrelated object", {**ex, name: {**value, key: _Unrelated()}}, (*names, key)
        return
    if kind is inspect.Parameter.VAR_POSITIONAL:
        for what, bad in _with_bad_element(tuple(value)):
            yield what, {**ex, name: bad}, names
        return
    yield "an unrelated object", {**ex, name: _Unrelated()}, names
    for what, bad in _with_bad_element(value):
        yield what, {**ex, name: bad}, names
    declared_float = re.fullmatch(r"(typing\.)?(Optional\[)?float\]?( *\| *None)?", note) is not None
    if isinstance(value, float) or declared_float and type(value) is int:
        yield "NaN", {**ex, name: math.nan}, names
    if (n := _length(value)) is not None:
        same = [p for p, _, _ in params if p in ex and _length(ex[p]) == n]
        if same.index(name) > 0:
            yield (f"an array one shorter than {same[0]}, which has the same length (if the lengths are unrelated, make them differ in the example)",
                   {**ex, name: value[:-1]}, tuple(same))


def _missing(value) -> str | None:
    if value is None:
        return "the example gives None; give a right value that is not None (split the example if arguments exclude each other)"
    if isinstance(value, (list, tuple, dict, set, frozenset)) and not value:
        return "the example gives an empty value; give one with an element"
    return None


def _load_examples(path: Path) -> tuple[dict, dict]:
    spec = importlib.util.spec_from_file_location("_arg_examples", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    examples, accepts = getattr(mod, "EXAMPLES", None), getattr(mod, "ACCEPTS", {})
    if not isinstance(examples, dict) or not isinstance(accepts, dict):
        raise TypeError("EXAMPLES and ACCEPTS have to be dicts")
    return examples, accepts


def _stub(t: Target) -> str:
    keys = (["self"] if t.owner else []) + [n for n, _, _ in t.params or []]
    return f'"{t.label}": lambda: {{{", ".join(f"{chr(34)}{k}{chr(34)}: ..." for k in keys)}}},'


def _valid_examples(t: Target, given, emit) -> list | None:
    makers = given if isinstance(given, (list, tuple)) else [given]
    for make in makers:
        try:
            ex = make()
            if not isinstance(ex, dict):
                raise TypeError(f"an example returns a dict from argument name to value (now {type(ex).__name__})")
            if t.owner and not isinstance(ex.get("self"), t.owner):
                raise TypeError(f'the example of a method gives a {t.owner.__name__} as "self"')
            known = {"self"} if t.owner else set()
            if t.params is not None and (extra := sorted(set(ex) - known - {n for n, _, _ in t.params})):
                raise TypeError(f"arguments {extra} are not in the signature")
        except unittest.SkipTest as e:
            emit("unserved", target=t.label, why=str(e) or "no reason given")
            return None
        except BaseException as e:
            emit("violation", target=t.label, text=f"the example cannot be made: {_describe(e)}")
            return None
        if (err := _run(t, ex)) is not None:
            emit("violation", target=t.label, text=f"the right example fails: {_describe(err)}")
            return None
    return makers


def _probe_target(t: Target, makers: list, roots: list[str], emit) -> None:
    drawn = [make() for make in makers]
    params = t.params if t.params is not None else [
        (n, inspect.Parameter.KEYWORD_ONLY, "") for n in dict.fromkeys(k for ex in drawn for k in ex if k != "self")]
    for name, _, _ in params:
        having = [i for i, ex in enumerate(drawn) if name in ex]
        usable = [i for i in having if _missing(drawn[i][name]) is None]
        if not usable:
            why = _missing(drawn[having[0]][name]) if having else "not in the example (arguments with a default belong there too)"
            emit("violation", target=t.label, param=name, text=why)
            continue
        emit("param", target=t.label, param=name)
        make = makers[usable[0]]
        for i, (what, _, names) in enumerate(list(_probes(t, params, name, drawn[usable[0]]))):
            fresh = list(_probes(t, params, name, make()))
            if i >= len(fresh):
                break
            emit("calling", target=t.label, param=name, what=what)
            err = _run(t, fresh[i][1])
            if err is None:
                emit("accepted", target=t.label, param=name, what=what, record=t.record)
            elif not _names(err, names, roots):
                emit("violation", target=t.label, param=name, text=f"{what}: the error does not name the argument: {_describe(err)}")


def worker(packages: list[str], examples: Path, entry_points: set[str], emit) -> None:
    every = targets(packages, entry_points, emit)
    roots = [os.path.realpath(p) + os.sep for name in packages if name in sys.modules
             for p in getattr(sys.modules[name], "__path__", [])]
    given, accepts = {}, {}
    if examples.is_file():
        try:
            given, accepts = _load_examples(examples)
        except BaseException as e:
            emit("violation", target=EXAMPLES_FILE, text=f"the file of examples cannot be read: {_describe(e)}")
            return
    for key, why in accepts.items():
        emit("reason", key=str(key), why=str(why))
    for key in sorted(set(map(str, given)) - {n for t in every for n in t.names}):
        emit("violation", target=EXAMPLES_FILE, text=f"EXAMPLES[{key!r}] names no public call")
    ready = []
    for t in every:
        emit("target", target=t.label, names=sorted(t.names))
        key = next((n for n in sorted(t.names) if n in given), None)
        if key is None:
            emit("violation", target=t.label, text=f"no example; add {_stub(t)} to EXAMPLES in {EXAMPLES_FILE}")
        elif (makers := _valid_examples(t, given[key], emit)) is not None:
            ready.append((t, makers))
    for t, makers in ready:
        _probe_target(t, makers, roots, emit)


def _worker_main(argv: list[str]) -> None:
    out, examples, packages, entry_points = argv
    here = os.path.dirname(os.path.realpath(__file__))
    sys.path[:] = [p for p in sys.path if os.path.realpath(p or ".") != here]
    with open(out, "w", encoding="utf-8") as f:
        def emit(kind: str, **fields) -> None:
            f.write(json.dumps({"kind": kind, **fields}, ensure_ascii=False) + "\n")
            f.flush()
        worker(json.loads(packages), Path(examples), set(json.loads(entry_points)), emit)
        emit("end")
    os._exit(0)


def judge(events: list[dict], part: bool = False) -> tuple[list[str], str]:
    """part: calls without their service are left out. The limits on the reasons count every call, so they wait for a whole run."""
    of = {k: [e for e in events if e["kind"] == k] for k in
          ("accepted", "reason", "param", "target", "skip", "module_error", "calling", "unserved", "end")}
    names = {n: t["target"] for t in of["target"] for n in t["names"]}
    reasons = {}
    for e in of["reason"]:
        head, _, last = e["key"].rpartition(".")
        reasons[names.get(e["key"]) or (f"{names[head]}.{last}" if head in names else e["key"])] = e["why"].strip()
    bad: dict[str, list[str]] = {}
    used: dict[str, list[str]] = {}
    fields: dict[str, list[str]] = {}
    for e in events:
        if e["kind"] == "violation":
            bad.setdefault(e["target"], []).append((f"{e['param']}: " if e.get("param") else "") + e["text"])
        elif e["kind"] == "accepted":
            param = f"{e['target']}.{e['param']}"
            if param in reasons:
                used.setdefault(param, []).append(e["what"])
            elif e["record"] and e["target"] in reasons:
                used.setdefault(e["target"], []).append(f"{e['param']} {e['what']}")
            elif e["record"]:
                fields.setdefault(e["target"], []).append(e["param"])
            else:
                bad.setdefault(e["target"], []).append(f"{e['param']}: {e['what']}: accepted in silence")
    if not part:
        for e in of["unserved"]:
            bad.setdefault(e["target"], []).append(f"the example needs a service that is not there: {e['why']}")
    for t, ps in fields.items():
        bad.setdefault(t, []).append(f"a record without checks accepts any value in {', '.join(dict.fromkeys(ps))}: check it in __post_init__ "
                                     f"if users build it, or give one reason in ACCEPTS[{t!r}] if the package only returns it")
    for e in of["module_error"]:
        if e["module"] in reasons:
            used[e["module"]] = [f"not imported ({e['error']})"]
        else:
            bad.setdefault(e["module"], []).append(f"cannot be imported, so it is not tested: {e['error']}")
    whole = {e["target"] for e in of["accepted"] if not e["record"]} & set(reasons)
    for key, why in reasons.items():
        if key not in used and of["end"] and not part:
            bad.setdefault(EXAMPLES_FILE, []).append(
                f"ACCEPTS[{key!r}]: " + ("a call that has checks needs one reason per argument (<call>.<argument>)" if key in whole
                                         else "this reason covers nothing any more; delete it"))
        elif len(why) < MIN_REASON:
            bad.setdefault(EXAMPLES_FILE, []).append(f"ACCEPTS[{key!r}]: the reason is shorter than {MIN_REASON} characters")
    cap = max(ACCEPTS_MIN, int(len(of["param"]) * ACCEPTS_SHARE))
    if len(reasons) > cap and not part:
        bad.setdefault(EXAMPLES_FILE, []).append(
            f"{len(reasons)} reasons in ACCEPTS > {cap} (of {len(of['param'])} arguments tested): check the arguments, or make "
            "helpers private with an underscore or leave them out of __all__")
    if not of["end"]:
        at = of["calling"][-1] if of["calling"] else None
        bad.setdefault(at["target"] if at else "worker", []).append(
            (f"{at['param']}: in the call with {at['what']}" if at else "before the first call")
            + " the process died or ran out of time; later calls were not tested")
    errs = [f"{t}: " + "\n    - ".join(["", *lines] if len(lines) > 1 else lines) for t, lines in sorted(bad.items())]
    lines = [f"{len(of['target'])} public calls, {len(of['param'])} arguments, {len(of['calling'])} wrong values, "
             f"{sum(map(len, bad.values()))} violations in {len(bad)} calls, {len(used)}/{cap} accepted with a reason"]
    lines += [f"  accepted {k} ({', '.join(w)}): {reasons[k]}" for k, w in sorted(used.items())]
    lines += [f"  not tested {e['what']}: {e['why']}" for e in of["skip"]]
    lines += [f"  not tested {e['target']}: {e['why']}" for e in of["unserved"]]
    return errs, "\n".join(lines)


def _entry_points(repo: Path) -> list[str]:
    try:
        import tomllib
        project = tomllib.loads((repo / "pyproject.toml").read_text()).get("project") or {}
    except (ImportError, OSError, ValueError):
        return []
    return [str(v).split("[")[0].replace(" ", "") for k in ("scripts", "gui-scripts")
            for v in (project.get(k) or {}).values()]


def check(repo: Path, python: str, env: dict, packages: list[str], log: Path | None = None,
          examples: Path | None = None, timeout: int = TIMEOUT_S, unserved: list[str] | None = None) -> tuple[list[str], str]:
    if not packages:
        return ["no package found"], ""
    tail = ""
    with tempfile.TemporaryDirectory(prefix="arguments-") as tmp:
        out, cwd = Path(tmp) / "events.jsonl", Path(tmp) / "cwd"
        cwd.mkdir()
        cmd = [python, "-B", str(Path(__file__).resolve()), "--worker", str(out),
               str((examples or repo / EXAMPLES_FILE).resolve()), json.dumps(packages), json.dumps(_entry_points(repo))]
        try:
            r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, errors="replace", timeout=timeout)
            tail = (r.stdout + r.stderr)[-600:] if r.returncode else ""
        except subprocess.TimeoutExpired:
            tail = f"timeout {timeout}s"
        events = [json.loads(ln) for ln in out.read_text().splitlines() if ln.endswith("}")] if out.is_file() else []
    if log is not None:
        log.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in events))
    absent = [f"{e['target']}: {e['why']}" for e in events if e["kind"] == "unserved"]
    errs, detail = judge(events, part=bool(absent) and unserved is not None)
    if unserved is not None:
        unserved += absent
    if tail:
        errs.append(f"end of the output of the process: {tail.strip()}")
    return errs, detail


if __name__ == "__main__" and sys.argv[1:2] == ["--worker"]:
    _worker_main(sys.argv[2:])
