"""Ask the host's own readers of the engine before and after its move, in two disposable copies of a revision's tools.

Part of `rehearse_move.py engine`. The move of another tool folder asks `services` too. The commit that moves the engine leaves `forward` at each old Python name. Before that
commit exists this writes them itself. Every question starts a fresh process with the code of the copy. None starts a
service, reads a store or calls an installed program.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess

from factory.base import layout
from factory.base.places import scratch
from factory.base.refs import LINE

OLD, NEW = layout.places("engine/python")
# Some callers have only the folder of the old names on their path. The ordinary forward of a tool folder fails there, and
# a tool that joins the recorder takes a failed import for a checkout without one: it would go on unrecorded.
FORWARD = '''"""Moved to {path}. This file keeps the old name working."""
from pathlib import Path
import sys

if (root := str(Path(__file__).resolve().parents[2])) not in sys.path:
    sys.path.append(root)
from {package} import {name}

sys.modules[__name__] = {name}
'''


def forward(name):
    return FORWARD.format(path=f"{NEW}/{name}.py", package=NEW.replace("/", "."), name=name)


NAMES = """
import importlib, subprocess
old, new, names = asked
say = []
for first in ("bare", "dotted"):
    test = ("import importlib, sys\\nold, new, first, *names = sys.argv[1:]\\nsys.path.append(str(old))\\n"
            "for name in names:\\n"
            "    ways = [name, 'engine.python.' + name, new.replace('/', '.') + '.' + name]\\n"
            "    if first == 'dotted':\\n"
            "        ways.reverse()\\n"
            "        sys.path.append(old[:-len('/engine/python')])\\n"
            "    try:\\n"
            "        if len({id(importlib.import_module(way)) for way in ways}) > 1: print(name, 'loads twice,', first, 'name first')\\n"
            "    except Exception as exc: print(name, type(exc).__name__, exc)\\n")
    done = subprocess.run([sys.executable, "-IB", "-c", test, str(there / old), new, first, *names], cwd="/", capture_output=True, text=True)
    say += done.stdout.splitlines() + done.stderr.splitlines()[-1:]
    if done.returncode: say.append(f"{first} names first: exit {done.returncode}")
"""
# ASKED names modules by their old names. The answer is the file that each of them came from.
SERVICE = """
import json, subprocess, tempfile
from factory.services import pairs_unit
with tempfile.TemporaryDirectory() as tmp:
    pairs_unit.landed(there, Path(tmp))
    test = ("import importlib, json, sys\\nsys.path.insert(0, sys.argv[1])\\nfrom factory.operational import follow, pairs_read, pairs_capture\\n"
            "from factory.services import pairs, pairs_provider\\nimport job_events\\n"
            "for name in json.loads(sys.argv[2]): print(importlib.import_module(name).__file__)")
    done = subprocess.run([sys.executable, "-IB", "-c", test, tmp, json.dumps(asked)], cwd="/", capture_output=True, text=True)
    say = [path.removeprefix(tmp + "/") for path in done.stdout.splitlines()]
    if done.returncode: say += [f"exit {done.returncode}", *done.stderr.splitlines()[-1:]]
"""
RESTART = """
from factory.operational import pairs_checkpoint, revision
import factory
factory.ROOT = there
tip = revision._git(there, "rev-parse", "HEAD").strip()
sources = ("local", "briefing", "pairs")
ready = lambda: revision.readiness(there, tip, sources=sources)
kept = {path.relative_to(there).as_posix() for path in revision.checkpoint(there)}
say, code = [] if ready() == "ready" else ["not ready as committed"], pairs_checkpoint.implementation()
for name in asked:
    path = there / name
    before = path.read_bytes()
    path.write_bytes(before + b"# edited")
    if ready() != "restart-required": say.append("no restart after an edit of " + name)
    if name in kept and pairs_checkpoint.implementation() == code:
        say.append("an unfinished reading survives an edit of " + name)
    path.write_bytes(before)
    if name.startswith("factory/operational/"): continue    # listed as a folder, so a module can leave it
    path.unlink()
    git = lambda *args: revision._git(there, *args).strip()
    git("add", "-A")
    gone = git("-c", "user.name=Rehearsal", "-c", "user.email=rehearsal@example.invalid", "commit-tree", git("write-tree"), "-m", "gone")
    if revision.readiness(there, gone, sources=sources) == "ready": say.append("ready without " + name)
    path.write_bytes(before)
git("add", "-A")
"""
BUNDLE = """
import json, subprocess, tempfile
from factory import dispatch_bundle
with tempfile.TemporaryDirectory() as tmp:
    made = Path(tmp) / "dispatch"
    dispatch_bundle.build(made)
    test = ("import importlib, json, sys\\nsys.path.insert(0, sys.argv[1])\\nfrom factory.services import dispatch_entry\\n"
            "for name in json.loads(sys.argv[2]): print(importlib.import_module(name).__file__)")
    done = subprocess.run([sys.executable, "-ISB", "-c", test, str(made), json.dumps(asked)], cwd="/", capture_output=True, text=True)
    say = [path.removeprefix(str(made) + "/") for path in done.stdout.splitlines()]
    if done.returncode: say += [f"exit {done.returncode}", *done.stderr.splitlines()[-1:]]
"""
# The files that the offline worker sees, in a folder of their own and with nothing else.
OFFLINE = """
import shutil, subprocess, tempfile
from factory.clients import managed_worker, offline_policy
with tempfile.TemporaryDirectory() as tmp:
    for name in managed_worker.mounted(there, offline_policy.SOURCES):
        (Path(tmp) / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(there / name, Path(tmp) / name)
    test = ("import sys\\nsys.path.insert(0, sys.argv[1])\\nfrom factory.base import problem\\nfrom factory import harness_fixture, harness_trial\\n"
            "from factory.clients import offline_transcript\\nprint(problem.__file__)")
    done = subprocess.run([sys.executable, "-ISB", "-c", test, tmp], cwd="/", capture_output=True, text=True)
    say = [path.removeprefix(tmp + "/") for path in done.stdout.splitlines()]
    if done.returncode: say += [f"exit {done.returncode}", *done.stderr.splitlines()[-1:]]
"""
WORKER = """
import managed_recording
say = managed_recording.capabilities(there)
"""


def _move(root):
    """What the moving commit has to do for the Python clients. Tests and guides leave no old name."""
    (root / NEW).parent.mkdir(parents=True)
    (root / OLD).rename(root / NEW)
    (root / OLD).mkdir()
    for path in (root / NEW).glob("*.py"):
        if not path.name.startswith("test_"):
            (root / OLD / path.name).write_text(forward(path.stem))


def services(root, when, *, loads, watched, bundled, problem):
    """The questions that every move has to answer, and the expected answers. LOADS and BUNDLED give modules by their old
    names with the files they come from. WATCHED are files whose edit must restart the follower."""
    return {
        f"the Pairs services load the code {when}": (SERVICE, list(loads), list(loads.values())),
        f"an edit restarts the follower {when}": (RESTART, watched, []),
        f"the Pairs bundle holds the code {when}": (BUNDLE, list(bundled), list(bundled.values())),
        f"an offline worker finds its code {when}": (OFFLINE, None, [problem])}


def answers(root, questions):
    """True or what was wrong, for each question. The follower's question edits the copy, so it comes last."""
    from factory.services.rehearse_move import ask

    def said(name):
        question, asked, expected = questions[name]
        try:
            answer = ask(root, root, question, asked)
        except (RuntimeError, subprocess.SubprocessError) as exc:
            answer = str(exc).splitlines()[-1:]
        return answer == expected or answer or ["no answer"]

    order = sorted(questions, key=lambda name: questions[name][0] is RESTART)
    with ThreadPoolExecutor(5) as pool:
        first = dict(zip(order[:-1], pool.map(said, order[:-1]), strict=True))
    return {**first, order[-1]: said(order[-1])}


def rehearse(repo, before, after):
    """BEFORE holds the engine at its old place. AFTER is the moving commit, or the same revision for a move made here."""
    from factory.services.rehearse_move import commit, export, git

    checks, names = {}, 0
    with scratch("rehearse-engine-host-") as tmp:
        for when, rev in (("before", before), ("after", after)):
            root = Path(tmp) / when
            export(repo, rev, root)
            moved = when == "after"
            if moved and not (root / NEW).is_dir():
                _move(root)
            git(root, "init", "-q")
            git(root, "update-ref", LINE, commit(root, when))
            place = NEW if moved else OLD
            clients = sorted(path.stem for path in (root / place).glob("*.py") if not path.name.startswith("test_"))
            problem = next(path for path in reversed(layout.places("factory/base/problem.py")) if (root / path).is_file())
            questions = services(
                root, when, loads={"engine.python.itl_work": f"{place}/itl_work.py", "itl_events": f"{place}/itl_events.py"},
                watched=[f"{at}/{name}.py" for at in sorted({OLD, place}) for name in ("itl_work", "itl_events")],
                bundled={"engine.python.itl_work": f"{place}/itl_work.py"}, problem=problem)
            questions[f"a worker can record its events {when}"] = WORKER, None, []
            if moved:
                names = len(clients)
                questions["the old Python names load the moved clients once"] = NAMES, [OLD, NEW, clients], []
            checks.update(answers(root, questions))
    return checks, names
