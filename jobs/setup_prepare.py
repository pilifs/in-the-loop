#!/usr/bin/env python3
"""A setup from its request to its record, by one command: `python3 jobs/setup.py prepare REQUEST --into PAGE`.

Each step of the skill was a command of its own, and an agent read one's answer to type the next. Where nothing goes
wrong there is nothing to decide between them. This takes the steps in their order, each by the command that has it:

    expand   the template's cases, from the mirror and the build profile
    pin      write the pin job, submit it, wait for it, compose the input lock
    tasks    write the operations and their jobs from the lock, submit them, wait for them
    record   write the setup record, and the page's section

It commits what each submission wrote, because a runner takes no job from an uncommitted file. It keeps no state of its
own. Every step looks at what is there and leaves what is done, so the same command goes on after a timeout, a stopped
session or a correction to the request. A case is expanded again only when its pins, options or plan changed, so a
finished setup isn't asked for again because the template has learned more (`setup.py expand` does that).

It decides nothing. What needs a person or the agent is in `exceptions`, one line each. Judgment calls stay the agent's
(`setup.py judge`), and running the command again writes them into the record.

Exits: 0 the record is written (read `exceptions`), 1 a step can't go on without a correction, 3 jobs are still under way,
4 the queue can't be read, 5 jobs are held.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import subprocess
import sys
import time
from pathlib import Path

JOBS = "verification/jobs"
PINS_AGAIN = 3      # how often an expansion may add a tool after a pin: the second pin has the revisions, so the third changes nothing


class Stopped(Exception):
    """The command ends here, with this exit and this answer."""

    def __init__(self, code: int, **said):
        super().__init__(said.get("why") or "")
        self.code, self.said = code, said


def ask(setup, command, args, **more) -> tuple[int, dict]:
    """One of the skill's commands, and the answer it prints."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = command(argparse.Namespace(**{"request": args.request, "run": False, **more}))
    return code, json.loads(out.getvalue())


def saved(setup, paths: list[str], summary: str, body: str, jobs=()) -> None:
    """Commit these paths, and the files of these jobs, if any of them changed."""
    changed = subprocess.run(["jj", "diff", "--name-only", *(f"root:{p}" for p in [*paths, *([JOBS] if jobs else [])])], cwd=setup.ROOT, capture_output=True, text=True, check=True)
    files = [f for f in changed.stdout.split("\n")[:-1] if not f.startswith(JOBS + "/") or Path(f).stem in jobs]
    if not files:
        return
    done = subprocess.run([sys.executable, str(setup.ROOT / "llm-dlc/tools/sync.py"), "commit", "--only", *files, "-m", summary, "-m", body],
                          cwd=setup.ROOT, capture_output=True, text=True)
    if done.returncode:
        raise Stopped(1, why=f"what this step wrote could not be committed: {(done.stderr or done.stdout).strip()[-600:]}", files=files,
                      next="commit them as CLAUDE.md says, then run this command again")


def submitted(setup, args, manifest: str, what: str, operations: list[str] = ()) -> None:
    """Submit a manifest's jobs and commit them. Rows whose work is already submitted are left as they are."""
    done = subprocess.run([sys.executable, str(setup.ROOT / "jobs/pipeline.py"), "submit", "--manifest", manifest, "--json"],
                          cwd=setup.ROOT, capture_output=True, text=True)
    if done.returncode:
        raise Stopped(1, why=f"the {what} could not be submitted: {(done.stderr or done.stdout).strip()[-1200:]}")
    said, request = json.loads(done.stdout), setup.load(Path(args.request))
    args.save([setup.rel(args.request), setup.folder_of(request), said["map"], f"{setup.batch.FOLDER}/history/{said['batch']}", *operations],
              f"Submit {what} of {request['batch']}"[:49] + " (verification pending)",
              f"Written by `setup.py prepare` for the setup request {setup.rel(args.request)}.\n\n" + "\n".join(sorted(set(said["jobs"]))), set(said["jobs"]))


def waited(setup, args, phase: str) -> dict:
    left = max(0.0, args.until - time.monotonic())
    code, said = setup.setup_wait(setup.load(Path(args.request)), setup.rel(args.request), phase, left)
    if code:
        under_way = [r for r in said.get("rows") or [] if r["state"] not in setup.batch.SETTLED]
        raise Stopped(code, step=phase, outcome=said["outcome"], why=said.get("why") or "; ".join(said.get("problems") or []) or None,
                      jobs=[{k: r[k] for k in ("row", "job", "state", "why") if r.get(k)} for r in (under_way or said.get("rows") or [])],
                      next={3: "run this command again: it goes on from here", 5: "tell the watcher which jobs are held, and why",
                            4: "run this command again once the queue can be read"}.get(code, "correct the request, then run this command again"))
    return said


def expanded(setup, args) -> bool:
    """Write the template's cases. False while a case waits for its pins to be in the mirror."""
    request = setup.load(Path(args.request))
    if not setup.unexpanded(request):
        return True
    code, said = ask(setup, setup.cmd_expand, args)
    if code:
        raise Stopped(1, step="expand", why="the template can't expand every case", refused=said.get("refused"),
                      next="correct those cases in the request, then run this command again")
    return not said.get("waiting")


def pinned(setup, args) -> None:
    """Bring the input lock to the request as it is."""
    for _ in range(PINS_AGAIN):
        whole = expanded(setup, args)
        request, path = setup.load(Path(args.request)), setup.rel(args.request)
        try:
            setup.read_lock(request, path, setup.queue_view())
        except (setup.Problem, OSError, ValueError):
            code, said = ask(setup, setup.cmd_pin, args)
            submitted(setup, args, said["manifest"], "pins")
            waited(setup, args, "pin")
            code, said = ask(setup, setup.cmd_lock, args)
            if code:
                raise Stopped(1, step="lock", why="; ".join(said["problems"]), next="correct the request, then run this command again")
        if whole:
            return
    raise Stopped(1, step="expand", why="a case still waits for its pins after they were pinned", next="see `setup.py expand REQUEST`")


def exceptions(setup, document: dict) -> list[dict]:
    """What of a finished record somebody still has to look at."""
    found = [{"case": r.get("case"), "task": r.get("task"), "what": "withheld", "outcome": r.get("outcome"), "why": str(r.get("why"))[:600]} for r in document["withheld"]]
    found += [{"case": r["case"], "task": r["task"], "what": "tests set aside for want of a network", "why": "; ".join(t["test"] for t in r["testsSetAside"])[:600]}
              for r in document["ready"] if r.get("testsSetAside")]
    found += [{"case": r["case"], "what": "a setting that no build profile holds", "why": "; ".join(r["lacking"])[:600]} for r in document.get("unprofiled") or []]
    plan = document.get("plan") or {}
    return found + [{"case": r["case"], "what": "the case's plan is not served", "why": r["why"]} for r in [*setup.incomplete(plan.get("tasks") or []), *(plan.get("runtime") or [])]]


def run(setup, args) -> int:
    args.until = time.monotonic() + args.timeout
    args.save = (lambda *_: None) if args.no_commit else (lambda *said: saved(setup, *said))
    try:
        pinned(setup, args)
        for _ in range(2):      # a case whose inputs are rebuilt first has tasks that can only be asked for then
            _, said = ask(setup, setup.cmd_tasks, args)
            if said.get("manifest"):
                submitted(setup, args, said["manifest"], "tasks", [t["operation"] for t in said["tasks"]])
                waited(setup, args, "tasks")
            if not said.get("waiting"):
                break
        code, _ = ask(setup, setup.cmd_record, args, into=args.into, case=None)
        request = setup.load(Path(args.request))
        folder = setup.folder_of(request)
        document = json.loads((setup.ROOT / folder / "setup-record.json").read_text())
        args.save([folder, *([setup.rel(args.into)] if args.into else [])], f"Record the setup of {request['batch']}"[:72],
                  f"{len(document['ready'])} task(s) ready and {len(document['withheld'])} withheld, from {setup.rel(args.request)}.")
        said = {"outcome": "recorded", "ready": len(document["ready"]), "withheld": len(document["withheld"]), "exceptions": exceptions(setup, document),
                "record": f"{folder}/setup-record.md", "next": "record your judgment calls (`setup.py judge`), then run this command again to put them into the record"}
        print(json.dumps(said, indent=1))
        return code
    except Stopped as stop:
        print(json.dumps({k: v for k, v in stop.said.items() if v}, indent=1))
        return stop.code
