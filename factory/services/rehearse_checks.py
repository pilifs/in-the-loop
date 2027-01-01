"""What a move of lib/tools leaves behind, and what only a real start can answer (rehearse_move.py lib/tools).

An old name stays both a launcher and a module. Everything runs in the disposable copies, on made-up programs and with a
stand-in for itl. No test runs here. After the real move, start one through `factory test run` and its preview."""
from __future__ import annotations

from pathlib import Path
import subprocess

OLD, NEW = "lib/tools", "build/checks"
RECORDER = f"{OLD}/test_uses/"    # started by its folder on PYTHONPATH, which the runner finds beside itself
LAUNCHER = '''"""Moved to {path}. This file keeps the old name working."""
from pathlib import Path
import sys
ROOT = str(Path(__file__).resolve().parents[2])
if sys.path[:1] != [ROOT]:
    sys.path.insert(__name__ == "__main__", ROOT)    # a script's own folder stays first
if __name__ == "__main__":
    import runpy
    runpy.run_path(ROOT + "/{path}", run_name="__main__")
else:
    from {package} import {name}
    sys.modules[__name__] = {name}
'''


def left(path, was=""):
    """The text that stays under an old name, or None where nothing does: a test, a file that isn't Python, the recorder.
    WAS is the file's text before. An interpreter line stays, for whoever starts the file itself."""
    name = Path(path).stem
    if not path.endswith(".py") or path.startswith(RECORDER) or name.startswith("test_") and name != "test_costs":
        return None
    first = was.partition("\n")[0] + "\n" if was.startswith("#!") else ""
    return first + LAUNCHER.format(path=f"{NEW}/{name}.py", package=NEW.replace("/", "."), name=name)


# Each spelling of each module first, in an interpreter of its own, since a module also loads its neighbours. For a bare name
# a package that is also called build lies on the search path.
ONCE = """
import subprocess, tempfile
test = '''
import importlib, sys
root, other, first, name, *names = sys.argv[1:]
sys.path[:0] = [root + "/lib/tools", other]
if first: sys.path.append(root)
sys.path += [root + "/llm-dlc/tools", root + "/jobs"]    # some need a neighbour from there, which their callers provide
ways = sorted(["", "lib.tools.", "build.checks."], key=lambda way: way != first)
found = [importlib.import_module(way + name) for way in ways]
found[0].rehearsed = name
if any(getattr(module, "rehearsed", None) != name for module in found): print("loads twice")
if found[0].__file__ != root + "/build/checks/" + name + ".py": print("comes from", found[0].__file__)
if root + "/build/checks" in sys.path: print("puts build/checks on the search path")
here = {id(module): module.__file__ for module in list(sys.modules.values()) if (getattr(module, "__file__", None) or "").startswith(root + "/build/checks/")}
if len(here) != len(set(here.values())): print("loads a neighbour twice")
print("done")
'''
from concurrent.futures import ThreadPoolExecutor
def first_import(job):
    first, name = job
    done = subprocess.run([sys.executable, "-IB", "-c", test, str(there), other if not first else "/nowhere", first, name], cwd="/",
                          capture_output=True, text=True)
    lines = done.stdout.splitlines()
    return [f"{first}{name} first: {line}" for line in (*lines[:-1], *([] if (done.returncode, lines[-1:]) == (0, ["done"]) else
                                                        [f"exit {done.returncode}", *done.stderr.splitlines()[-1:]]))]
with tempfile.TemporaryDirectory() as other:
    (Path(other) / "build").mkdir()
    (Path(other) / "build/__init__.py").write_text("raise ImportError('wrong build package')")
    with ThreadPoolExecutor(12) as pool:
        say = sum(pool.map(first_import, [(first, name) for first in ("", "lib.tools.", "build.checks.") for name in asked]), [])
"""
# The same answer from each launcher, started elsewhere. One that can be started by itself is.
HELP = """
import os, subprocess
say = {}
for name in asked:
    file = there / "lib/tools" / (name + ".py")
    for way in ([sys.executable, "-B"], *([[]] if os.access(file, os.X_OK) else [])):
        done = subprocess.run([*way, str(file), "--help"], cwd="/", capture_output=True, text=True)
        say[name if way else name + ", by itself"] = [done.returncode, done.stdout.replace(str(there), ""), done.stderr.replace(str(there), "")]
"""
# The recorder starts with every Python process that has its folder on PYTHONPATH, as the runner sets it. Here that is a program
# and the child it starts through an old name while it says that a case runs. The child has to belong to that case, and its
# recorder has to have seen something.
PROGRAM = """
import subprocess, sys
import sitecustomize
import run_evidence
from build.checks import run_evidence as new
assert run_evidence is new
assert sum(getattr(module, "__file__", None) == sitecustomize.__file__ for module in list(sys.modules.values())) == 1
sitecustomize.case("Made.example")
subprocess.run([sys.executable, sys.argv[1]], check=True)
"""
RECORDED = """
import os, subprocess, tempfile
import run_evidence
with tempfile.TemporaryDirectory() as tmp:
    (Path(tmp) / "uses").mkdir()
    (Path(tmp) / "program.py").write_text(asked)
    env = {**{k: v for k, v in os.environ.items() if k != "ITL_TEST_CASE"}, "ITL_TEST_USES": tmp + "/uses", "PYTHONPATH": os.pathsep.join((str(run_evidence.TEST_USES), str(there / "lib/tools")))}
    done = subprocess.run([sys.executable, tmp + "/program.py", there / "lib/tools/claim_strategy.py"], cwd="/", env=env, capture_output=True, text=True)
    notes = [[line.split("\\t") for line in path.read_text().splitlines()] for path in (Path(tmp) / "uses").iterdir()]
    say = dict(ended=[done.returncode, done.stderr[-300:]], processes=len(notes),
               started=sorted([line[1], line[2].rpartition("/")[2]] for lines in notes for line in lines if line[0] == "P"),
               unseen=[line for lines in notes for line in lines if line[0] == "X"],
               blind=sum(not any(line[0] in "FfRr" and line[1].removeprefix(str(there) + "/").startswith("build/checks/") for line in lines) for lines in notes))
"""
EXPECTED = {"ended": [0, ""], "processes": 2, "started": [["", "program.py"], ["Made.example", "claim_strategy.py"]], "unseen": [], "blind": 0}
# The runner asks itl once whether an agent is recorded, however it was started.
ASKED_ONCE = """
import os, subprocess, tempfile
with tempfile.TemporaryDirectory() as tmp:
    itl = Path(tmp) / "itl"
    itl.write_text('#!/bin/sh\\necho "$*" >> "$0.log"\\nexit 1\\n')
    itl.chmod(0o700)
    env = {k: v for k, v in os.environ.items() if not k.startswith("ITL_")} | {"PATH": tmp + os.pathsep + os.environ["PATH"]}
    subprocess.run([sys.executable, "-B", str(there / "lib/tools/test_costs.py"), "--help"], cwd="/", env=env, capture_output=True, check=True)
    say = Path(str(itl) + ".log").read_text().splitlines()
"""


def checks(ask, before, after, names):
    """True or what was wrong, for each question. NAMES are the modules that kept an old name."""
    def answer(question, expected, asked=None):
        try:
            said = ask(after, after, question, asked)
        except (RuntimeError, subprocess.SubprocessError) as exc:
            said = str(exc).splitlines()[-1:]
        return said == expected or said or ["no answer"]

    starts = [name for name in names if "argparse.ArgumentParser" in (before / OLD / f"{name}.py").read_text()]
    was, now = (ask(root, root, HELP, starts) for root in (before, after))
    return {
        "each spelling loads the one module": answer(ONCE, [], names),
        "the launchers answer as before": [f"{name}: {now.get(name)}" for name in was if was[name] != now.get(name)] or "test_costs, by itself" in was,
        "a program and its child have one recorder each": answer(RECORDED, EXPECTED, PROGRAM),
        "the runner asks for the recording agent once": answer(ASKED_ONCE, ["agents session"])}


def by_hand(repo, rev, held, kept):
    """The live files that name something without an old name: a test, a script or a data file. Guides have a check of their own."""
    gone = [path for path in held if path not in kept]
    found = subprocess.run(["git", "-C", str(repo), "grep", "-lF", *(word for path in gone for word in ("-e", path)), rev, "--",
                            "*.py", "*.toml", "*.sh", "*.rs", ":!verification", ":!llm-dlc/traces", ":!llm-dlc/regressions", ":!itl",
                            ":!lib/benchmark", ":!examples/[0-9]*", ":!replays", ":!briefs"], capture_output=True, text=True)
    return [*(f"{line.partition(':')[2]} (names a file without an old name)" for line in found.stdout.splitlines()),
            "verification/experiments/event-driven-commits/rehearse.py (copies single files, and an old name needs its code beside it)"]
