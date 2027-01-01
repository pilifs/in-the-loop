"""A case's own Python helpers are loaded by path, never by a name another file of the checkout may also have.

A review job's later steps are often a case's own scripts (an adapter under `verification/projects/.../public/`),
and such a script reaches the shared tools by putting their folders on `sys.path`. A helper it then imports by
name is whichever file of that name comes first on the path. jsoup #2615's second review job, 2026-12-04, wrote
`from measure import trace` for `verification/experiments/java-pr-fast-follow/measure.py`, got
`llm-dlc/tools/measure.py`, and failed after its measurements had run. Six files of the checkout were called
`measure.py` that day.

  load(PATH)                 the module in that file, under a name made from its path: nothing is put on `sys.path`
                             and no other file can be taken for it. A helper's own helpers are loaded the same way.
  ambiguous(ROOT, DIRECTORY) what the Python files of a case's folder import by name that this rule forbids: a
                             name more than one file of the checkout carries, or a file of the case's own folder.
                             The project worker refuses to start a review job on a case that has any, before it
                             measures, and `brief_queue.py project-job` refuses to write its manifest.

A name exactly one shared file carries (`project_evidence`, `classpath`, the `targets` package) is imported as
before. The standard library is never in question.

Standard library only.
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import os
import re
import sys
from pathlib import Path

# Where a job step may find a module by name: the folders tools are run from and put on their path.
SHARED = ("llm-dlc/tools", "jobs", "lib/tools", "lib/benchmark", "examples/tools", "verification")
# Directly under `verification`, what holds no tool of the checkout: records, results, and the cases themselves (a
# case's own files are counted for that case alone). Hidden folders (its `.state`) are never read.
RECORDS = frozenset({"results", "jobs", "batches", "readiness", "projects", "project-submissions"})
BUILT = frozenset({"__pycache__", "target", "node_modules"})
# Of a case's folder, what holds records rather than its code, and its further assessments, each a case of its own.
CASE_RECORDS = frozenset({"runs", "assembly", "proposals", "first-stops", "publication-attempts", "assessments", "__pycache__"})


class Problem(ValueError):
    pass


def load(path, name: str | None = None):
    """The module in the file at PATH. It is registered under a name made from the path (with NAME's or the file's
    stem at its end, for a reader of a traceback), so two files called the same never meet, and loading the same
    file twice gives the same module."""
    path = Path(path).resolve()
    if not path.is_file():
        raise Problem(f"no helper at {path}")
    unique = "itl_by_path_" + hashlib.sha256(str(path).encode()).hexdigest()[:16] + "_" + re.sub(r"\W", "_", name or path.stem)
    known = sys.modules.get(unique)
    if known is not None and getattr(known, "__file__", None) == str(path):
        return known
    spec = importlib.util.spec_from_file_location(unique, path)
    if spec is None or spec.loader is None:
        raise Problem(f"{path} is not a Python source file")
    module = importlib.util.module_from_spec(spec)
    sys.modules[unique] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(unique, None)
        raise
    return sys.modules.get(unique, module)    # a file that moved leaves its old name, which puts the moved module there


def _modules(top: Path, pruned: frozenset) -> dict[str, list[Path]]:
    found: dict[str, list[Path]] = {}
    for folder, dirs, files in os.walk(top):
        here = Path(folder)
        # PRUNED names folders directly under TOP: a tool folder called `results` deeper down is still read.
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in BUILT and not (here == top and d in pruned))
        for file in sorted(files):
            if file.endswith(".py"):
                found.setdefault(here.name if file == "__init__.py" else file[:-3], []).append(here / file)
    return found


def shared_modules(root: Path) -> dict[str, list[Path]]:
    """Every module name of the tool folders with the files that carry it."""
    found: dict[str, list[Path]] = {}
    for top in SHARED:
        base = root / top
        if not base.is_dir():
            continue
        for name, paths in _modules(base, RECORDS if top == "verification" else frozenset()).items():
            found.setdefault(name, []).extend(paths)
    return found


def case_files(directory: Path) -> list[Path]:
    """The Python files of a case's folder that are its code."""
    return sorted(p for p in directory.rglob("*.py")
                  if not CASE_RECORDS.intersection(p.relative_to(directory).parts[:-1]))


def imported(source: str) -> list[tuple[str, int]]:
    """Every module a source imports by an absolute name, as (top-level name, line)."""
    names = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names += [(alias.name.split(".")[0], node.lineno) for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.append((node.module.split(".")[0], node.lineno))
    return sorted(set(names), key=lambda pair: (pair[1], pair[0]))


def ambiguous(root: Path, directory: Path, shared: dict | None = None) -> list[str]:
    """What the case's Python files import by name and must load by path instead, one sentence each. SHARED is
    `shared_modules(root)`, for a caller that asks of many cases."""
    root, directory = Path(root).resolve(), Path(directory).resolve()

    def shown(path: Path) -> str:
        return str(path.relative_to(root)) if path.is_relative_to(root) else str(path)
    shared = shared_modules(root) if shared is None else shared
    own: dict[str, list[Path]] = {}
    for path in case_files(directory):
        own.setdefault(path.parent.name if path.name == "__init__.py" else path.stem, []).append(path)
    problems = []
    # A case file named as a module of the standard library. A job runs a case's script as `python3 PATH`, which puts
    # the script's folder first on sys.path, ahead of the standard library: a helper there called `collections.py`,
    # `logging.py` or `json.py` (natural names in a case about Commons Collections, Logback or Jackson) is then what
    # every `import collections` of the step gets, the interpreter's own and the shared tools' included, and the
    # step fails after the measurements. It is refused wherever in the case it is, since a script may be added beside it.
    for name, paths in sorted(own.items()):
        if name in sys.stdlib_module_names:
            problems += [f"{shown(p)} has the name of the standard library's module `{name}`: a script run from its folder gets this file "
                         f"wherever it or a shared tool imports `{name}`. Give the file another name" for p in paths]
    for path in case_files(directory):
        try:
            names = imported(path.read_text())
        except (SyntaxError, UnicodeDecodeError) as exc:
            problems.append(f"{shown(path)} cannot be read as Python: {exc}")
            continue
        for name, line in names:
            if name in sys.stdlib_module_names:
                continue
            mine = [p for p in own.get(name, []) if p != path]
            candidates = shared.get(name, []) + mine
            where = f"{shown(path)}:{line}"
            listed = ", ".join(shown(p) for p in candidates[:4]) + (", ..." if len(candidates) > 4 else "")
            if len(candidates) > 1:
                problems.append(f"{where} imports `{name}` by name, and {len(candidates)} files of this checkout carry that "
                                f"name ({listed}): which one a job step gets depends on the order of sys.path. Load the "
                                f"one you mean by its path, `case_helpers.load(ROOT / \"PATH\")`")
            elif mine:
                problems.append(f"{where} imports the case's own helper `{name}` by name ({listed}): a shared module may "
                                f"carry that name on another day. Load it by its path, `case_helpers.load(PATH)`")
    return problems


def refuse_ambiguous(root: Path, directory: Path) -> None:
    problems = ambiguous(root, directory)
    if problems:
        raise Problem("a case's helpers are loaded by path (llm-dlc/tools/case_helpers.py): " + "; ".join(problems))
