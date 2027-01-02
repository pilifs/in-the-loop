"""Rehearse the move of the job runner from jobs/ to build/jobs/, in disposable copies.

It compares the moving commit with its parent and lets a stand-in runner live through the landing. The stand-in works in a
repository of its own with made-up jobs. No real queue, runner, service, store or receipt is touched, except one committed
receipt of the first job format, which is copied and read.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

from factory.base.git_pinned import GitPinned
from factory.base.places import scratch
from factory.services import rehearse_workloads

OLD, NEW = "jobs", "build/jobs"
# Their bytes or their syntax at this path are in the keys of prepared tasks and registered proofs.
KEYED = ("jobs/archives.py", *rehearse_workloads.KEYED)
OLD_JOB = "20261125-221211-repeat-three-historical-witnesses-on-six"    # of the first job format, collected in November 2026
IDENTITY = """
import importlib, json, sys
sys.path[:0] = ["jobs", "llm-dlc/tools", "."]
import job_events    # it puts the engine's client on the path, which one module takes for granted
wrong = []
for name in json.loads(sys.argv[1]):
    first, second = ("build.jobs." + name, name)[::int(sys.argv[2])]
    if importlib.import_module(first) is not importlib.import_module(second):
        wrong.append(name)
print(json.dumps(wrong))
"""
LISTED = """
import json, sys
sys.path[:0] = ["jobs", "llm-dlc/tools", "."]
import pathlib, pipeline
print(json.dumps(pipeline.code_digest(pathlib.Path(sys.argv[1]))))
"""
ABOUT = "A made-up job for the rehearsal of the runner's move. It writes one line into a file, which the collector applies."
NOBODY = "http://127.0.0.1:9/"    # a repository that is named and never asked


def landing(before, after, tmp):
    """A runner on the code before, a job that runs while the move lands, one after it, and the way back."""
    root = before
    (tmp / "base").mkdir()
    settings = tmp / "settings.toml"
    settings.write_text('[runner]\nisolation = "none"\nlink = []\nmemory_floor = "0"\ndisk_mode = "off"\npoll_seconds = 1\nafter_collect = []\n'
                        f'fetch_allow = ["{NOBODY}"]\n'
                        f'readiness_dir = "{root}/verification/.state/readiness"\n[defaults]\nmemory = "64M"\n')
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp), "TMPDIR": str(tmp), "VERIFY_CONFIG": str(settings), "VERIFY_MACHINE_CONFIG": "", "ITL_ORIGINALS_OFF": "1",
           "ITL_HOOKS": "off", "PYTHONDONTWRITEBYTECODE": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}

    def git(*args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], cwd=root, env=env, check=True, capture_output=True, text=True).stdout.strip()

    def commit(message):
        git("add", "-A")
        git("commit", "-qm", message)

    def say(*args):
        done = subprocess.run([sys.executable, "jobs/pipeline.py", *args], cwd=root, env=env, capture_output=True, text=True, timeout=60)
        if done.returncode:
            raise ValueError(f"{args[0]} exits {done.returncode}: {(done.stderr or done.stdout)[-400:]}")
        return done.stdout

    def submit(title, run, *more):
        found = re.search(r"\d{8}-\d{6}-[a-z0-9-]+", say("submit", "--title", title, "--description", ABOUT, "--capability", "packing", "--purpose", "build", *more, "--run", run))
        commit(title)
        return found[0]

    def prepared(name):
        """Setup that a resolution job proves behind a repository door. A job that needs it runs its steps behind the same door, closed."""
        (root / f"{name}.json").write_text(json.dumps({
            "schema": "itl-readiness-operation/v1", "title": f"Made-up setup, {name}", "consumer": "T01", "level": "builds",
            "describes": {"project": "made-up", "revision": "0123abcd", "module": "app", "task": name, "toolchain": {"tool": "1"}},
            "base": {"path": str(tmp / "base")}, "view": {"env": "MADE_UP_VIEW"}, "layout": {"maven": "m2"}, "repositories": [NOBODY], "door": {"tools": ["maven"]},
            "task": {"steps": [{"name": "build", "run": 'echo made > "$ITL_READINESS_OUT/built.txt"'}]}, "outputs": [{"path": "built.txt"}],
            "resources": {"cpus": 1, "memory": "64M", "duration": "1m"}}))
        return ("--needs-readiness", f"{name}.json", "--network", "none")

    def resolve():
        say("resolve")
        commit("The setup is admitted")

    def behind(job):
        """The steps of this job that ran behind a door which was shown to be closed."""
        return [step["status"] for step in job["steps"] if step["network"].get("door", {}).get("enforced")]

    def lay(source):
        for path in git("ls-files").splitlines():
            if not path.startswith(("verification/", "setup-")) and path != ".gitignore":
                (root / path).unlink()
        subprocess.run(["cp", "-a", *(str(path) for path in source.iterdir() if path.name != "verification"), str(root)], check=True)

    state = root / "verification/.state"

    def read(name):
        path = state / name
        return path.read_text().splitlines() if path.is_file() else []

    def wait(what, test, seconds=90):
        end = time.monotonic() + seconds
        while not (found := test()):
            if runner.poll() is not None or time.monotonic() > end:
                raise ValueError(f"waited for {what}: {(tmp / 'log').read_text()[-400:]}")
            time.sleep(0.1)
        return found

    def result(job):
        return json.loads("\n".join(read(f"results/{job}/result.json")) or "null")

    def record():
        return json.loads("\n".join(read("runner.json")) or "null")

    (root / ".gitignore").write_text("verification/.state/\n__pycache__/\n")
    kept = tmp / "kept"
    kept.mkdir()
    subprocess.run(["cp", "-a", *(str(path) for path in root.iterdir() if path.name != "verification"), str(kept)], check=True)
    git("init", "-q")
    commit("The code before the move")
    with open(tmp / "log", "w") as log:
        runner = subprocess.Popen([sys.executable, str(root / "jobs/pipeline.py"), "run", "--rev", "HEAD", "--watch"], cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        first = wait("the runner's record", record)
        across = prepared("setup-before")
        during = submit("During", "echo made > during.txt", "--run", "touch started; until test -e landed; do sleep 0.1; done", *across, "--output", "during.txt")
        resolve()
        begun = wait("the job to start", lambda: next(state.rglob("started"), None))
        lay(after)
        commit("The move lands")
        begun.with_name("landed").touch()    # its next step starts on the changed files
        ended = wait("the job that ran during the landing", lambda: result(during))
        second = wait("the handover", lambda: (now := record()) and now["code"]["digest"] != first["code"]["digest"] and now)
        later = submit("Later", "echo made > later.txt", *prepared("setup-after"), "--output", "later.txt")
        resolve()
        fresh = wait("the job after it", lambda: result(later))
        started = Path(f"/proc/{runner.pid}/cmdline").read_bytes().decode().split("\0")
        handed = [json.loads(line) for line in read("runner-handovers.jsonl")]
        say("collect")
        commit("Collected")
        found = {job: json.loads(say("report", "--format", "json", job))["results"][0]["status"] for job in (during, later, OLD_JOB)}
        shown = [job for job in (during, later) if job not in say("status", job)]
        lay(kept)
        commit("The move is taken back")
        wait("the way back", lambda: record()["code"]["digest"] == first["code"]["digest"])
        last = submit("Back", "true", *across)
        back = wait("the job after the way back", lambda: result(last))
    finally:
        runner.terminate()
        runner.wait(60)
    return {
        "a running runner hands over by itself, once, as the same process": (first["pid"], second["pid"], [("to" in row) for row in handed]) == (runner.pid, runner.pid, [True]) or handed,
        "it is still known by its old name": started[1].endswith("/jobs/pipeline.py") and not started[1].endswith("/build/jobs/pipeline.py") or started[1:3],
        "a job that runs during the landing ends on the old code": (ended["status"], ended["runner"]["code"]["digest"]) == ("passed", first["code"]["digest"]) or ended["status"],
        "so does a step of it that starts after the landing, behind its door": behind(ended) == ["passed"] * 2 or ended["attention"],
        "the next job runs on the new code": (fresh["status"], fresh["runner"]["code"]["digest"]) == ("passed", second["code"]["digest"]) or fresh["status"],
        "its setup is prepared there, and its step runs behind the closed door": behind(fresh) == ["passed"] or fresh["attention"],
        "jobs of both formats are found by ID": set(found.values()) == {"passed"} and not shown or found,
        "it hands over again when the move is taken back": (back["status"], behind(back)) == ("passed", ["passed"]) or back["attention"],
    }


DOOR = """import json, pathlib, shutil, subprocess, sys, tempfile
root, later = pathlib.Path.cwd(), pathlib.Path(sys.argv[1])
sys.path.insert(0, str(root / "jobs"))
import readiness, sandbox, storage
def opens():
    storage.grace_period()    # it reads the storage policy each time
    with tempfile.TemporaryDirectory() as folder:
        folder = pathlib.Path(folder)
        (folder / "closed.json").write_text(json.dumps({"staged": [], "held": [], "log": None}))
        (folder / "out").mkdir()
        enter = readiness.door_enter(18181, "--closed", str(folder / "closed.json"))
        box, _ = sandbox.alone(folder / "box", [folder / "out"], [folder / "closed.json", pathlib.Path(enter[1]).parent])
        done = subprocess.run([*box, *enter, "/usr/bin/echo", "inside"], capture_output=True, text=True, timeout=60)
        return done.stdout.strip() == "inside" or done.stderr[-300:]
answers = [opens()]
for path in root.iterdir():
    shutil.rmtree(path) if path.is_dir() else path.unlink()
shutil.copytree(later, root, dirs_exist_ok=True, symlinks=True)
print(json.dumps([*answers, opens()]))
"""


def door(before, after, tmp):
    """What a runner opens late, while the files change, in both directions. The sandbox of a job shows the folder of the door alone."""
    found = []
    for root, later in ((before, after), (after, before)):
        here = tmp / "door"
        shutil.copytree(root, here, symlinks=True)
        found.append(rehearse_workloads._said(rehearse_workloads._ask(here, "-c", DOOR, str(later))))
        shutil.rmtree(here)
    return found == [[True, True]] * 2 or found


def rehearse(repo, rev, before_rev=None):
    selected = GitPinned(repo, rev)
    base = GitPinned(repo, before_rev or selected.sha + "^")
    if not selected.list_paths(f"{NEW}/pipeline.py") or base.list_paths(f"{NEW}/pipeline.py"):
        raise ValueError("select the moving commit itself, or give its unmoved base with --before")
    ask, said = rehearse_workloads._ask, rehearse_workloads._said
    with scratch("rehearse-runner-") as tmp:
        tmp = Path(tmp).resolve()
        before, after = tmp / "before", tmp / "after"
        for pin, root in ((base, before), (selected, after)):
            rehearse_workloads._tree(pin, root, (f":(glob)verification/jobs/2026/11/25/{OLD_JOB}.json", f":(glob)verification/results/2026/11/25/{OLD_JOB}/**", "verification/pipeline.py"))
        moved = sorted(path.relative_to(after / NEW).as_posix() for path in (after / NEW).rglob("*") if path.is_file() and path.name != "__init__.py")
        names = [name.removesuffix(".py") for name in moved if name.endswith(".py") and "/" not in name]
        # A script without a parser does its work whatever it is given. Those are only loaded, and nothing started here sees the real home.
        commands = [name for name in names if all(word in (after / NEW / f"{name}.py").read_text() for word in ("__main__", "ArgumentParser("))]
        (tmp / "home").mkdir()

        def helps(root, name, *how):
            done = subprocess.run([sys.executable, "-B", *how, f"{OLD}/{name}.py", "--help"], cwd=root, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL,
                                  env={"PATH": "/usr/bin:/bin", "HOME": str(tmp / "home"), "TMPDIR": str(tmp), "VERIFY_MACHINE_CONFIG": "", "ITL_ORIGINALS_OFF": "1", "ITL_HOOKS": "off"})
            return [done.returncode, *(text.replace(str(root), "") for text in (done.stdout, done.stderr))]

        def differ(*how):
            """The commands that answered before the move and say something else after it."""
            return [name for name in commands if not (was := helps(before, name, *how))[0] and was != helps(after, name, *how)] or True

        keys = [said(ask(root, "-c", rehearse_workloads.KEYS)) for root in (before, after)]
        lists = [said(ask(root, "-c", LISTED, str(other))) for root, other in ((before, after), (after, after))]
        checks = {
            "moved files keep their bytes": [name for name in moved if (before / OLD / name).read_bytes() != (after / NEW / name).read_bytes()] or True,
            "what keys are made of stays": [path for path in KEYED if (before / path).read_bytes() != (after / path).read_bytes()] or True,
            "the same keys for every task of the committed setups": keys[0] == keys[1] and not isinstance(keys[0], str) or "other keys",
            "one module under both names, whichever comes first": [said(ask(after, "-c", IDENTITY, json.dumps(names), order)) for order in ("1", "-1")] == [[], []] or [
                said(ask(after, "-c", IDENTITY, json.dumps(names), order)) for order in ("1", "-1")],
            "the code before and after lists the same files": lists[0] == lists[1] or lists,
            "each command says the same under its old name": differ(),
            "and as a service, without its folder on the path": differ("-I"),
        }
        if before_rev:    # the bytes are the moving commit's own question. Others may have changed a module since
            del checks["moved files keep their bytes"]
        checks["a repository door opens in the sandbox and the storage policy is read, also while the move lands or is taken back"] = door(before, after, tmp)
        checks |= landing(before, after, tmp)
    return dict(folder="the job runner", place=NEW, rev=selected.sha, base=base.sha, files=len(moved), names=len(names), commands=len(commands), checks=checks,
                ok=all(answer is True for answer in checks.values()), byHand=[])
