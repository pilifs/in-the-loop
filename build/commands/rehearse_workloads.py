"""Compare the commit that moves the Java side of jobs/ to its project with the revision before it.

A setup's task is known by a key that covers its commands and the code behind them. So the old commands stay, the code of the steps keeps
its bytes, and every committed setup must give the same keys on both sides. Nothing here fetches, submits or starts a job or a test."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile

from factory import copies
from factory.base import layout
from factory.base.git_pinned import GitPinned
from factory.base.places import scratch

PLACE = f"{layout.JAVA}/workloads"
MODULES = ("case_task", "catalog_inputs", "classpath", "jdk", "rebuild", "setup", "setup_prepare", "template")
# The steps of a setup's tasks start these by their old names, and a digest of their code is part of the task's key.
STEPS = ("case_task", "jdk", "rebuild")
# Their bytes at this path are in the work keys of registered proofs. They stay until a move of their own.
KEYED = ("jobs/lean.py", "jobs/project_inputs.py")
COPIED = ("jobs", "projects", "factory", "build", "planning/briefs", "planning/intake", *copies.RUNTIME_FILES, "core/engine/python", "engine/python", "llm-dlc/tools", "lib/tools", "lib/python", "verification/layout.py",
          "verification/capture.py", "verification/pipeline.toml", "verification/schema", "verification/setups", "verification/readiness", ".itl")
CASES = (":(glob)verification/projects/**/*.json", ":(glob)llm-dlc/loops/*.routing.json")    # the comparisons, plans and routes that the setups name

LOADED = """
import importlib, json, pathlib, sys
here, names = str(pathlib.Path.cwd()), json.loads(sys.argv[1])
sys.path[:0] = ["jobs", "llm-dlc/tools", "."]
for name in names:
    importlib.import_module(name)
import pipeline
pipeline.load_workloads()
loaded = {id(m): m for m in list(sys.modules.values())}.values()    # a forward gives one module two names
files = [str(getattr(m, "__file__", None)) for m in loaded]
print(json.dumps([sorted({f for f in files if f.startswith(here) and files.count(f) > 1}),
                  {name: adapter is not None for name, adapter in sorted(pipeline._WORKLOADS.items())}]))
"""
KEYS = """
import json, pathlib, sys
sys.path[:0] = ["jobs", "llm-dlc/tools", "."]
import setup, template
keys = {}
for path in sorted(pathlib.Path("verification/setups").glob("*/request.json")):
    lock = path.parent / "input-lock.json"
    if lock.is_file():
        keys[path.parent.name] = [item["key"] for item in setup.planned(setup.load(path), json.loads(lock.read_text()))]
print(json.dumps([keys, {mode: template.behavior_digest(mode) for mode in ("maven", "gradle", template.SOURCES, template.REBUILD)}]))
"""


def _tree(pin, root, more=()):
    root.mkdir()
    there = [path for path in COPIED if pin.list_paths(path)]
    packed = subprocess.run(["git", "-C", str(pin.repo_root), "archive", pin.sha, *there, *CASES, *more], check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(packed)) as tar:
        tar.extractall(root, filter="data")


def _ask(root, *args):
    done = subprocess.run([sys.executable, "-B", *args], cwd=root, capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL,
                          env={**{k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "VERIFY_REPO", "VERIFY_CONFIG")},
                               "VERIFY_MACHINE_CONFIG": "", "ITL_ORIGINALS_OFF": "1"})
    return [done.returncode, *(text.replace(str(root), "") for text in (done.stdout, done.stderr))]


def _said(answer):
    return json.loads(answer[1]) if not answer[0] else answer[2][-600:]


def rehearse(repo, rev, before_rev=None):
    selected = GitPinned(repo, rev)
    base = GitPinned(repo, before_rev or selected.sha + "^")
    if not selected.list_paths(f"{PLACE}/setup.py") or base.list_paths(f"{PLACE}/setup.py"):
        raise ValueError("select the moving commit itself, or give its unmoved base with --before")
    with scratch("rehearse-workloads-") as tmp:
        before, after = Path(tmp).resolve() / "before", Path(tmp).resolve() / "after"
        _tree(base, before)
        _tree(selected, after)

        def same(old, new):
            return (before / old).read_bytes() == (after / new).read_bytes()

        was, now = (_said(_ask(root, "-c", KEYS)) for root in (before, after))
        loads = [_said(_ask(root, "-c", LOADED, json.dumps(names))) for root, names in (
            (before, MODULES), (after, MODULES), (after, MODULES[::-1]))]
        checks = {
            "the code of the steps keeps its bytes": [name for name in STEPS if not same(f"jobs/{name}.py", f"{PLACE}/{name}.py")] or True,
            "what registered proofs are keyed on stays": [path for path in KEYED if not same(path, path)] or True,
            "the same keys for every task of the committed setups": was == now and not isinstance(was, str) and bool(was[0]) or (
                [x if isinstance(x, str) else "other keys" for x in (was, now)] if isinstance(was, str) or isinstance(now, str)
                else [name for name in was[0] if was[0][name] != now[0].get(name)] or "other digests of the steps"),
            "one module for each file, and every adapter": loads[0] == loads[1] == loads[2] and not loads[0][0] and all(loads[0][1].values()) or loads,
            "each command says the same under its old name": [name for name in ("setup", "classpath", *STEPS[::2]) if _ask(before, f"jobs/{name}.py", "--help") !=
                                                              _ask(after, f"jobs/{name}.py", "--help")] or True,
            "the setup tool and the class paths also start at the new place": [
                name for name in ("setup", "classpath") if _ask(before, f"jobs/{name}.py", "--help") != _ask(after, f"{PLACE}/{name}.py", "--help")] or True,
        }
    tasks = 0 if isinstance(was, str) else sum(map(len, was[0].values()))
    return dict(folder="the Java side of jobs", place=PLACE, rev=selected.sha, base=base.sha, files=len(MODULES) + 1, names=len(MODULES), setups=0 if isinstance(was, str) else len(was[0]),
                tasks=tasks, checks=checks, ok=all(answer is True for answer in checks.values()),
                byHand=["ruff.toml", "replays/setups/component.py", "verification/test_pipeline.py", "jobs/README.md", "verification/README.md"])
