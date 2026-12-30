"""Checks the import structure and the sizes that architecture.json declares. Standard library only.

A unit is one package directory. It may import only the units in its `may_use`, modules may not import each other in a
circle, a `pure` unit imports no input, output or framework module, and modules, functions and directories have a size limit.
"""
from __future__ import annotations

import ast
import fnmatch
import io
import re
import tokenize
from dataclasses import dataclass
from pathlib import Path

MODULE_LINES_MAX = 500
FUNCTION_LINES_MAX = 80
MIN_WHY = 20
MODULES_PER_DIR_MAX = 12  # modules in one directory, not counting __init__
TRAITS = {"pure": "imports no input, output or framework module (FORBIDDEN_INNER and the forbidden list of the declaration)"}
ROOT_MODULES = ("__init__", "__main__")  # may sit at a package root, belong to no unit
FORBIDDEN_INNER = frozenset({
    "os", "socket", "subprocess", "sqlite3", "shutil", "http", "urllib", "requests", "httpx", "aiohttp",
    "sqlalchemy", "psycopg", "psycopg2", "asyncpg", "alembic", "redis", "boto3", "fastapi", "starlette",
    "flask", "django", "uvicorn", "openai", "anthropic"})
PURE_EXTRA = frozenset({"importlib"})  # a dynamic import would go around the direction check
_DOTTED = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*")


@dataclass(frozen=True)
class Edge:
    src: str
    dst: str
    path: str
    line: int
    lazy: bool = False  # inside a function: has a direction, but makes no circle at import time


def _limit(arch: dict, key: str, default: int) -> int:
    lim = arch.get("limits") if isinstance(arch.get("limits"), dict) else {}
    v = lim.get(key, default)
    return v if isinstance(v, int) and not isinstance(v, bool) and v > 0 else default


def _limits(arch: dict) -> tuple[int, int]:
    return _limit(arch, "module_lines", MODULE_LINES_MAX), _limit(arch, "function_lines", FUNCTION_LINES_MAX)


def limit_errors(arch: dict) -> list[str]:
    lim = arch.get("limits")
    if lim is None:
        return []
    if not isinstance(lim, dict):
        return [f"limits has to be an object (now {lim!r:.60})"]
    return [f"limits.{k} has to be a positive whole number (now {v!r:.40})" for k, v in lim.items()
            if not (isinstance(v, int) and not isinstance(v, bool) and v > 0)]


def is_units(arch) -> bool:
    return isinstance(arch, dict) and "units" in arch


def packages(arch) -> list[str]:
    if not isinstance(arch, dict):
        return []
    if isinstance(arch.get("packages"), list):
        return [p for p in arch["packages"] if isinstance(p, str)]
    return [arch["package"]] if isinstance(arch.get("package"), str) else []


def _full(m: str, pkgs: list[str]) -> str:
    return m if any(_under(m, p) for p in pkgs) else f"{pkgs[0]}.{m}"


def declaration_errors(arch, assigned: list[str]) -> list[str]:
    if not is_units(arch):
        return ["the declaration has to hold packages and units (name, path, role, may_use, traits)"]
    return unit_declaration_errors(arch, assigned)


def unit_declaration_errors(arch: dict, assigned: list[str]) -> list[str]:
    pkgs = arch.get("packages")
    if not isinstance(pkgs, list) or not pkgs or not all(isinstance(p, str) and _DOTTED.fullmatch(p) for p in pkgs):
        return ["packages has to be a non-empty list of dotted names of top-level packages"]
    errs = [f"package '{a}' is inside '{b}': packages are separate top-level packages" for a in pkgs for b in pkgs
            if a != b and _under(a, b)]
    units = arch.get("units")
    if not isinstance(units, list) or len(units) < 2:
        return errs + ["units has to be a list of two or more units, each one package directory"]
    names: dict[str, str] = {}
    for n, u in enumerate(units):
        if not isinstance(u, dict) or not isinstance(u.get("name"), str) or not u["name"].strip():
            errs.append(f"units[{n}] has no name")
            continue
        name, path = u["name"], u.get("path")
        if name in names:
            errs.append(f"unit name '{name}' is used twice")
        if not isinstance(path, str) or not _DOTTED.fullmatch(path) or not any(_under(path, p) and path != p for p in pkgs):
            errs.append(f"path {path!r} of unit '{name}' has to be the dotted name of a package directory below one of the packages")
            continue
        names[name] = path
        if len(str(u.get("role") or "").strip()) < MIN_WHY:
            errs.append(f"role of unit '{name}' is shorter than {MIN_WHY} characters")
        traits = u.get("traits", [])
        if not isinstance(traits, list) or set(traits) - set(TRAITS):
            errs.append(f"traits of unit '{name}' has to be a list out of {sorted(TRAITS)}")
    for a, pa in names.items():
        errs += [f"unit '{a}' ({pa}) is inside unit '{b}' ({pb}): units are separate directories" for b, pb in names.items()
                 if a != b and _under(pa, pb)]
    graph: dict[str, set[str]] = {}
    for u in units:
        if not isinstance(u, dict) or u.get("name") not in names:
            continue
        uses = u.get("may_use", [])
        if not isinstance(uses, list):
            errs.append(f"may_use of unit '{u['name']}' has to be a list of unit names")
            continue
        for d in uses:
            if d not in names or d == u["name"]:
                errs.append(f"may_use of unit '{u['name']}' names {d!r}, which is no other unit")
            else:
                graph.setdefault(u["name"], set()).add(d)
    errs += [f"may_use goes in a circle: {' → '.join([*c, c[0]])}; move the shared part into a unit of its own"
             for c in _cycles(graph)]
    errs += limit_errors(arch)
    if _limit(arch, "modules_per_dir", MODULES_PER_DIR_MAX) > MODULES_PER_DIR_MAX:
        errs.append(f"limits.modules_per_dir is looser than {MODULES_PER_DIR_MAX}")
    mod_max, fn_max = _limits(arch)
    if mod_max > MODULE_LINES_MAX or fn_max > FUNCTION_LINES_MAX:
        errs.append(f"limits is looser than module_lines {MODULE_LINES_MAX}, "
                    f"function_lines {FUNCTION_LINES_MAX}")
    errs += _exception_errors(arch.get("exceptions") or [])
    gen = arch.get("generated", [])
    if not isinstance(gen, list) or not all(isinstance(g, str) and _DOTTED.fullmatch(g.replace("*", "x"))
                                            and any(_under(g.split("*")[0].rstrip("."), p) for p in pkgs) for g in gen):
        errs.append("generated has to be a list of dotted patterns of generated modules below the packages "
                    "(such as toy._version, toy.proto.*_pb2)")
    if not errs:
        paths = list(names.values())
        for m in assigned:
            full = _full(m, pkgs)
            if _owner(full, paths) is None:
                errs.append(f"module '{m}' belongs to no unit")
    return errs


def _exception_errors(exceptions) -> list[str]:
    if not isinstance(exceptions, list):
        return ["exceptions has to be a list"]
    errs = []
    for n, e in enumerate(exceptions):
        if not isinstance(e, dict) or not all(isinstance(e.get(k), str) and e[k] for k in ("from", "to")):
            errs.append(f"exceptions[{n}] has no from or no to")
        elif len(str(e.get("why") or "").strip()) < MIN_WHY:
            errs.append(f"why of exceptions[{n}] ({e['from']} → {e['to']}) is shorter than {MIN_WHY} characters")
    return errs


def package_dir(repo: Path, package: str) -> Path | None:
    rel = Path(*package.split("."))
    for base in (repo / "src", repo):
        if (base / rel).is_dir():
            return base / rel
    return None


def modules(pkg_dir: Path, package: str) -> dict[str, Path]:
    out = {}
    for f in sorted(pkg_dir.rglob("*.py")):
        if "__pycache__" in f.parts:
            continue
        parts = list(f.relative_to(pkg_dir).with_suffix("").parts)
        if parts[-1] == "__init__":
            parts = parts[:-1]
        out[".".join([package, *parts])] = f
    return out


_TYPING = ("typing", "typing_extensions")


def _type_checking_names(tree: ast.AST) -> tuple[set[str], set[str]]:
    names, mods = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module in _TYPING and not node.level:
            names |= {a.asname or a.name for a in node.names if a.name == "TYPE_CHECKING"}
        elif isinstance(node, ast.Import):
            mods |= {a.asname or a.name for a in node.names if a.name in _TYPING}
    rebound = {t.id for node in ast.walk(tree) if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.NamedExpr))
               for t in (node.targets if isinstance(node, ast.Assign) else [node.target]) if isinstance(t, ast.Name)}
    return names - rebound, mods - rebound


def _is_type_checking(test: ast.expr, guards: tuple[set[str], set[str]] = ({"TYPE_CHECKING"}, set(_TYPING))) -> bool:
    names, mods = guards
    return (isinstance(test, ast.Name) and test.id in names) or \
           (isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING" and isinstance(test.value, ast.Name)
            and test.value.id in mods)


def _runtime_imports(tree: ast.AST):
    guards = _type_checking_names(tree)
    stack = [tree]
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            yield node
            continue
        if isinstance(node, ast.If) and _is_type_checking(node.test, guards):
            stack.extend(node.orelse)
            continue
        stack.extend(ast.iter_child_nodes(node))


def imports(mod: str, is_pkg: bool, tree: ast.AST, known: set[str]) -> list[tuple[str, int]]:
    out = []
    for node in _runtime_imports(tree):
        if isinstance(node, ast.Import):
            out += [(a.name, node.lineno) for a in node.names]
            continue
        base = node.module or ""
        if node.level:
            anchor = mod.split(".") if is_pkg else mod.split(".")[:-1]
            anchor = anchor[: len(anchor) - node.level + 1]
            base = ".".join([*anchor, *([base] if base else [])])
        for a in node.names:
            sub = f"{base}.{a.name}"
            out.append((sub if sub in known else base, node.lineno))
    return list(dict.fromkeys(out))


def _docstring_lines(tree: ast.AST) -> set[int]:
    lines = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(node, "body", [])
            if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
                    and isinstance(body[0].value.value, str):
                lines.update(range(body[0].lineno, (body[0].end_lineno or body[0].lineno) + 1))
    return lines


def code_lines(source: str, tree: ast.AST) -> set[int]:
    skip = {tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT,
            tokenize.ENCODING, tokenize.ENDMARKER}
    lines: set[int] = set()
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type not in skip:
            lines.update(range(tok.start[0], tok.end[0] + 1))
    return lines - _docstring_lines(tree)


def _functions(tree: ast.AST):
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            yield node


def _owner(mod: str, prefixes: list[str]) -> str | None:
    hits = [p for p in prefixes if mod == p or mod.startswith(p + ".")]
    return max(hits, key=len) if hits else None


def _excepted(edge: Edge, exceptions: list[dict]) -> bool:
    return any((edge.src == e["from"] or edge.src.startswith(e["from"] + "."))
               and (edge.dst == e["to"] or edge.dst.startswith(e["to"] + ".")) for e in exceptions)


def _cycles(graph: dict[str, set[str]]) -> list[list[str]]:
    index, low, on, stack, out, counter = {}, {}, set(), [], [], [0]
    for root in sorted(graph):
        if root in index:
            continue
        work = [(root, iter(sorted(graph.get(root, ()))))]
        index[root] = low[root] = counter[0]
        counter[0] += 1
        stack.append(root)
        on.add(root)
        while work:
            v, it = work[-1]
            w = next(it, None)
            if w is not None:
                if w not in index:
                    index[w] = low[w] = counter[0]
                    counter[0] += 1
                    stack.append(w)
                    on.add(w)
                    work.append((w, iter(sorted(graph.get(w, ())))))
                elif w in on:
                    low[v] = min(low[v], index[w])
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[v])
            if low[v] == index[v]:
                comp = []
                while True:
                    w = stack.pop()
                    on.discard(w)
                    comp.append(w)
                    if w == v:
                        break
                if len(comp) > 1:
                    out.append(sorted(comp))
    return out


def check(repo: Path, arch, extra_forbidden: frozenset = frozenset()) -> tuple[list[str], dict]:
    forbidden = FORBIDDEN_INNER | frozenset(extra_forbidden)
    if not is_units(arch):
        return declaration_errors(arch, []), {}
    errs, report = check_units(repo, arch, forbidden | PURE_EXTRA)
    return (errs + undeclared_packages(repo, arch) if report else errs), report


def undeclared_packages(repo: Path, arch) -> list[str]:
    declared = [d.resolve() for p in packages(arch) if (d := package_dir(repo, p)) is not None]
    return [f"{d.relative_to(repo).as_posix()}: this package is not declared; add it to packages and units, or "
            "move its code into a declared package" for d in package_dirs(repo)
            if not any(x.is_relative_to(d.resolve()) or d.resolve().is_relative_to(x) for x in declared)]


def package_dirs(repo: Path) -> list[Path]:
    base = repo / "src" if (repo / "src").is_dir() else repo
    return sorted(d for d in base.iterdir() if d.is_dir() and (d / "__init__.py").is_file()
                  and d.name not in ("tests", "test")) if base.is_dir() else []


def _lazy_lines(tree: ast.AST) -> set[int]:
    return {n.lineno for f in ast.walk(tree) if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))
            for n in ast.walk(f) if isinstance(n, (ast.Import, ast.ImportFrom))}


def _read(repo: Path, mods: dict[str, Path], mod_max: int, fn_max: int) -> tuple[list[str], list[Edge], dict]:
    errs, edges, sizes = [], [], {}
    for mod, f in mods.items():
        rel = f.relative_to(repo).as_posix()
        source = f.read_text(encoding="utf-8", errors="replace")
        try:
            tree = ast.parse(source)
        except SyntaxError as e:
            errs.append(f"{rel}:{e.lineno} cannot be read: syntax error")
            continue
        lines = code_lines(source, tree)
        sizes[rel] = len(lines)
        if len(lines) > mod_max:
            errs.append(f"{rel}: module of {len(lines)} lines > {mod_max} (lines of code); split it by responsibility")
        for fn in _functions(tree):
            n = len([x for x in lines if fn.lineno <= x <= (fn.end_lineno or fn.lineno)])
            if n > fn_max:
                errs.append(f"{rel}:{fn.lineno} function '{fn.name}' of {n} lines > {fn_max}; split it into its steps")
        lazy = _lazy_lines(tree)
        edges += [Edge(mod, dst, rel, line, line in lazy)
                  for dst, line in imports(mod, f.name == "__init__.py", tree, set(mods))]
    return errs, edges, sizes


def _crowded_dirs(repo: Path, mods: dict[str, Path], cap: int) -> list[str]:
    per: dict[Path, int] = {}
    for f in mods.values():
        if f.stem not in ROOT_MODULES:
            per[f.parent] = per.get(f.parent, 0) + 1
    return [f"{d.relative_to(repo).as_posix()}/: {n} modules > {cap}; split the directory into units or packages"
            for d, n in sorted(per.items()) if n > cap]


def _between(path: str, pkgs: list[str]) -> list[str]:
    top = next((p for p in pkgs if _under(path, p)), None)
    if top is None:
        return []
    parts = path[len(top) + 1:].split(".")[:-1]
    return [".".join([top, *parts[:i]]) for i in range(1, len(parts) + 1)]


def check_units(repo: Path, arch: dict, forbidden: frozenset) -> tuple[list[str], dict]:
    decl = unit_declaration_errors(arch, [])
    if decl:
        return decl, {}
    pkgs, units = arch["packages"], arch["units"]
    errs, mods = [], {}
    for pkg in pkgs:
        root = package_dir(repo, pkg)
        if root is None:
            errs.append(f"package '{pkg}' is neither at src/{pkg.replace('.', '/')} nor at {pkg.replace('.', '/')}")
        else:
            mods.update(modules(root, pkg))
    if errs:
        return errs, {}
    by_path = {u["path"]: u for u in units}
    for u in units:
        d = package_dir(repo, u["path"])
        if d is None or not (d / "__init__.py").is_file():
            errs.append(f"unit '{u['name']}' has no directory {u['path'].replace('.', '/')}/ with an __init__.py")
    groups = {p for u in units for p in _between(u["path"], pkgs)}
    roots = {*pkgs, *groups, *(f"{p}.{m}" for p in pkgs for m in ROOT_MODULES if m != "__init__")}
    gen = {m for m in mods if any(fnmatch.fnmatchcase(m, g) for g in arch.get("generated") or [])}
    owner = {}
    for mod, f in mods.items():
        if mod in roots or mod in gen:
            continue
        o = _owner(mod, list(by_path))
        if o is None:
            errs.append(f"{f.relative_to(repo).as_posix()}: module '{mod}' belongs to no unit "
                        "(a package root holds only __init__ and __main__, a directory that groups units only "
                        "__init__)")
        else:
            owner[mod] = by_path[o]
    mod_max, fn_max = _limits(arch)
    read_errs, edges, sizes = _read(repo, mods, mod_max, fn_max)
    gen_files = {mods[m].relative_to(repo).as_posix() for m in gen}
    read_errs = [e for e in read_errs if not (e.split(":")[0] in gen_files and " lines > " in e)]
    errs += read_errs
    errs += _crowded_dirs(repo, {m: f for m, f in mods.items() if m not in gen}, _limit(arch, "modules_per_dir", MODULES_PER_DIR_MAX))
    exceptions, graph = arch.get("exceptions") or [], {}
    for e in edges:
        if _excepted(e, exceptions):
            continue
        if e.dst in mods and e.dst != e.src and not e.lazy:
            graph.setdefault(e.src, set()).add(e.dst)
        src = owner.get(e.src)
        if src is None:
            continue
        where = f"{e.path}:{e.line} {e.src} → {e.dst}"
        if e.dst in pkgs or e.dst in groups:
            errs.append(f"{where}: import through a package root or a grouping directory hides the direction; import from the module that defines the name")
        elif (dst := owner.get(e.dst)) is not None:
            if dst is not src and dst["name"] not in src.get("may_use", []):
                errs.append(f"{where} (unit {src['name']} → {dst['name']}): may_use does not allow this direction; turn the dependency around or "
                            "change the declaration")
        elif e.dst not in mods and "pure" in src.get("traits", []) and e.dst.split(".")[0] in forbidden:
            errs.append(f"{where}: pure unit '{src['name']}' imports '{e.dst.split('.')[0]}'; "
                        "move it behind a contract and pass it in")
    errs += [f"modules import each other: {' → '.join([*c, c[0]])}; move the shared part out"
             for c in _cycles(graph)]
    tree = {u["name"]: sorted(m for m, o in owner.items() if o is u) for u in units}
    report = {"packages": pkgs, "modules": len(mods), "edges": len(edges), "units": tree,
              "largest_modules": sorted(sizes.items(), key=lambda kv: -kv[1])[:10], "violations": errs}
    return errs, report


def _under(mod: str, prefix: str) -> bool:
    return mod == prefix or mod.startswith(prefix + ".")
