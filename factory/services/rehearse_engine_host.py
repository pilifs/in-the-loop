"""Ask the host's own readers of the engine before and after its move, in two disposable copies of a revision's tools.

Part of `rehearse_move.py engine`. The commit that moves the engine leaves `forward` at each old Python name. Before that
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
# the queue, the runner and sync.py take a failed import for a checkout without a recorder: they would go on unrecorded.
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
SERVICE = """
import subprocess, tempfile
from factory.services import pairs_unit
with tempfile.TemporaryDirectory() as tmp:
    pairs_unit.landed(there, Path(tmp))
    test = ("import sys\\nsys.path.insert(0, sys.argv[1])\\nfrom factory.operational import follow, pairs_read, pairs_capture\\n"
            "from factory.services import pairs, pairs_provider\\nfrom engine.python import itl_work\\nimport job_events, itl_events\\n"
            "print(itl_work.__file__, itl_events.__file__, sep='\\\\n')")
    done = subprocess.run([sys.executable, "-IB", "-c", test, tmp], cwd="/", capture_output=True, text=True)
    say = [path.removeprefix(tmp + "/") for path in done.stdout.splitlines()]
    if done.returncode: say += [f"exit {done.returncode}", *done.stderr.splitlines()[-1:]]
"""
RESTART = """
from factory.operational import pairs_checkpoint, revision
import factory
factory.ROOT = there
tip = revision._git(there, "rev-parse", "HEAD").strip()
ready = lambda: revision.readiness(there, tip, sources=("local", "briefing", "pairs"))
say, code = [] if ready() == "ready" else ["not ready as committed"], pairs_checkpoint.implementation()
for name in asked:
    path = there / name
    before = path.read_bytes()
    path.write_bytes(before + b"# edited")
    if ready() != "restart-required": say.append("no restart after an edit of " + name)
    if name.endswith("itl_work.py") and pairs_checkpoint.implementation() == code: say.append("an unfinished reading survives an edit of " + name)
    path.write_bytes(before)
    path.unlink()
    git = lambda *args: revision._git(there, *args).strip()
    git("add", "-A")
    gone = git("-c", "user.name=Rehearsal", "-c", "user.email=rehearsal@example.invalid", "commit-tree", git("write-tree"), "-m", "gone")
    if revision.readiness(there, gone, sources=("local", "briefing", "pairs")) == "ready": say.append("ready without " + name)
    path.write_bytes(before)
"""
BUNDLE = """
import subprocess, tempfile
from factory import dispatch_bundle
with tempfile.TemporaryDirectory() as tmp:
    made = Path(tmp) / "dispatch"
    dispatch_bundle.build(made)
    test = ("import sys\\nsys.path.insert(0, sys.argv[1])\\nfrom factory.services import dispatch_entry\\n"
            "from engine.python import itl_work\\nprint(itl_work.__file__)")
    done = subprocess.run([sys.executable, "-ISB", "-c", test, str(made)], cwd="/", capture_output=True, text=True)
    say = [path.removeprefix(str(made) + "/") for path in done.stdout.splitlines()]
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


def rehearse(repo, before, after):
    """BEFORE holds the engine at its old place. AFTER is the moving commit, or the same revision for a move made here."""
    from factory.services.rehearse_move import ask, commit, export, git

    checks, names = {}, 0
    with scratch("rehearse-engine-host-") as tmp, ThreadPoolExecutor(5) as pool:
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
            watched = [f"{at}/{name}.py" for at in {OLD, place} for name in ("itl_work", "itl_events")]
            questions = {
                f"the Pairs services load the engine {when}": (SERVICE, None, [f"{place}/itl_work.py", f"{place}/itl_events.py"]),
                f"an edit of the engine restarts the follower {when}": (RESTART, watched, []),
                f"the Pairs bundle holds the engine {when}": (BUNDLE, None, [f"{place}/itl_work.py"]),
                f"a worker can record its events {when}": (WORKER, None, [])}
            if moved:
                names = len(clients)
                questions["the old Python names load the moved clients once"] = NAMES, [OLD, NEW, clients], []
            # The follower's question edits its copy, so it waits until the others have their answers.
            order = sorted(questions, key=lambda name: questions[name][0] is RESTART)
            answers = {name: pool.submit(ask, root, root, questions[name][0], questions[name][1]) for name in order[:-1]}
            for name in order:
                try:
                    said = answers[name].result() if name in answers else ask(root, root, *questions[name][:2])
                except (RuntimeError, subprocess.SubprocessError) as exc:
                    said = str(exc).splitlines()[-1:]
                checks[name] = said == questions[name][2] or said or ["no answer"]
    return checks, names
