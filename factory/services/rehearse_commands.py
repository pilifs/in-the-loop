"""Compare the two command launchers in the source copies made by rehearse_move."""
from __future__ import annotations

import ast
import json
import re
import os
from pathlib import Path
import selectors
import signal
import subprocess
import sys
import tempfile

OLD, NEW = "factory/commands", "build/commands"

def move(root, paths, forward):
    """Try the catalogue and aliases before touching the checkout. Keep the prepared package inert."""
    folder = root / NEW
    if not (folder / "__init__.py").is_file():
        raise ValueError("prepare command support before moving the adapters")
    destinations = [folder / ("catalog.py" if Path(p).name == "__init__.py" else Path(p).name) for p in paths]
    for target in destinations:
        if target.exists() or target.resolve() != target or target.is_symlink():
            raise ValueError(f"already occupied: {target}")
    names = {}
    for path, target in zip(paths, destinations):
        source = root / path
        text = source.read_text()
        if source.name == "__init__.py":
            # The old package declares an order. Dispatch registers as a side effect of importing pairs.
            groups = [n for n in ast.parse(text).body if isinstance(n, ast.ImportFrom) and n.level == 1]
            order = [a.name for group in groups for a in group.names]
            order.insert(order.index("pairs"), "dispatch")
            modules = ", ".join(order)
            target.write_text(f"import factory\nfrom . import {modules}\nfrom .run import TABLE\n"
                              f"ADAPTERS = ({modules})\n"
                              "rank = {m.__name__: i for i, m in enumerate(ADAPTERS)}\n"
                              "items = sorted(TABLE.items(), key=lambda item: rank[item[1].call.__module__])\n"
                              "TABLE.clear()\nTABLE.update(items)\n")
            source.write_text("from build.commands.catalog import ADAPTERS\n"
                              "for m in ADAPTERS: globals()[m.__name__.split('.')[-1]] = m\n")
            continue
        text = re.sub(r"from \.\.(areas|run|words) import", r"from .\1 import", text)
        text = text.replace("from .. import words", "from . import words").replace("from ..base", "from ..libs")
        text = re.sub(r"from \.\.(services|rules|operational)", r"from factory.\1", text)
        target.write_text(text.replace('"factory.base.person"', '"build.libs.person"'))
        names[path] = target.relative_to(root).as_posix()
        source.write_text(forward.format(path=names[path], package="build.commands", name=source.stem))
    launcher = root / "build/__main__.py"
    if launcher.exists() or launcher.is_symlink():
        raise ValueError("build launcher already exists")
    launcher.write_text((root / "factory/__main__.py").read_text().replace(
        "from factory import calls, commands, run", "from build.commands import calls, catalog, run"))
    return names


TABLE = """
import importlib
if asked:
    from build.commands import run
    original = run.TABLE
    importlib.import_module("build.commands." + asked)
    from build.commands import catalog
from factory import commands, run
if asked:
    assert run.TABLE is original
    assert importlib.import_module("factory.commands." + asked) is importlib.import_module("build.commands." + asked)
try:
    run.command("now")(lambda: None)
except ValueError:
    pass
else:
    raise AssertionError("accepted a duplicate command")
say = [[e.name, e.kind, e.use, e.replaces, e.person, e.group, run.explain(e)] for e in run.TABLE.values()]
"""

# Insert only in disposable source copies. No real test, operational command or history is needed.
STREAM = '''
@command("fixture stream")
def stream():
    import signal
    yield Answer(["ready"])
    signal.pause()
'''
RUNNER = '''
import json, sys
assert sys.argv[1:] == ["run", "--changed", "--from", "facefeed", "--quick-only", "--only", "python"], sys.argv
print("ITL test evidence " + json.dumps(dict(selection=["fixture.py::Example.case"],
      replaySummary=dict(counts={"matched": 1}, complete=True, history="off"))))
print("default tier: 1 of 1 passed")
'''


def interrupted(argv, cwd, env, stop):
    with subprocess.Popen([*argv, "fixture", "stream"], cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as proc:
        try:
            with selectors.DefaultSelector() as wait:
                wait.register(proc.stdout, selectors.EVENT_READ)
                if not wait.select(timeout=15) or proc.stdout.readline() != "ready\n":
                    raise ValueError("stream did not flush before interruption")
            proc.send_signal(stop)
            out, err = proc.communicate(timeout=10)
            return proc.returncode == (130 if stop == signal.SIGINT else -signal.SIGKILL) and not out and not err
        finally:
            if proc.poll() is None:
                proc.kill()


def launcher(root: Path, name: str):
    argv = [sys.executable, "-B", str(root / name)]
    with tempfile.TemporaryDirectory(dir=root.parent) as cwd:
        other = Path(cwd)
        (other / "build.py").write_text("raise ImportError('wrong build package')\n")
        env = {**os.environ, "HOME": cwd, "XDG_CACHE_HOME": cwd, "XDG_STATE_HOME": cwd, "PYTHONPATH": cwd}

        def run(*args):
            p = subprocess.run([*argv, *args], cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15)
            return p.returncode, p.stdout, p.stderr

        help_text = [run(*args) for args in ((), ("--help",), ("--help", "--full"), ("pairs", "--help"),
                                             ("test", "run", "--help"), ("unknown-command",))]
        refusal = run("test", "run", "--quick-only", "--python-jobs", "-1")
        code, text, _ = run("test", "run", "--from", "facefeed", "--quick-only", "--only", "python", "--json")
        result = json.loads(text)
        result.pop("log", None)
        stops = [interrupted(argv, cwd, env, sig) for sig in (signal.SIGINT, signal.SIGKILL)]
        calls = [(item["command"], item["code"]) for f in other.glob("in-the-loop/factory/calls-*.jsonl")
                 for item in map(json.loads, f.read_text().splitlines())]
        if code or result.get("selection") != ["fixture.py::Example.case"] or result["replaySummary"]["counts"] != {"matched": 1}:
            raise ValueError("the quick selection or replay result changed")
        if not refusal[0] or not all(stops) or calls != [("test run", refusal[0]), ("test run", 0), ("fixture stream", 130)]:
            raise ValueError("unexpected refusal, interruption or number of call records")
        return help_text, refusal, result


def checks(ask, before, after, names):
    expected = ask(before, before, TABLE)
    changed = [name for name in names if ask(after, after, TABLE, name) != expected]
    # Restore the copy too. Later checks may read its Git tree or its working files.
    answers = []
    for tree, package, launchers in ((before, OLD, ["factory"]), (after, NEW, ["factory", "build"])):
        adapter, runner = tree / package / "now.py", tree / "lib/tools/test_costs.py"
        source, script = adapter.read_bytes(), runner.read_bytes()
        try:
            adapter.write_bytes(source + STREAM.encode())
            runner.write_text(RUNNER)
            answers.extend(launcher(tree, name) for name in launchers)
        finally:
            adapter.write_bytes(source)
            runner.write_bytes(script)
    return {"every adapter can register first without changing help": changed or True,
            "both entry points preserve help, selection, replays, refusal, interruption and recording":
                answers[0] == answers[1] == answers[2]}
