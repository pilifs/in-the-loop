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

It decides nothing but this: a case of the template that was withheld is asked for once more by itself, where the
reason names the change. That is another JDK, or the build from its own sources where a SNAPSHOT parent has gone. The
case says so (`repaired`), and a judgment call has the reason. What needs a person or the agent is in `exceptions`, one line each. Judgment calls stay the agent's
(`setup.py judge`), and running the command again writes them into the record.

Exits: 0 the record is written (read `exceptions`), 1 a step can't go on without a correction, 3 jobs are still under way,
4 the queue can't be read, 5 jobs are held.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import re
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


def inputs(setup, args, request: dict) -> list[str]:
    """Files belonging to this request. Other work can share the folder, even across an interrupted submission."""
    folder = setup.folder_of(request)
    paths = {setup.rel(args.request), f"{folder}/input-lock.json", f"{folder}/judgments.json", f"{folder}/profile-proposal.json"}
    for case in request["cases"]:
        for task in case.get("tasks") or []:
            spec = (task.get("describes") or {}).get("spec") or {}
            path = spec.get("path") if isinstance(spec, dict) else None
            # A custom task may keep its own spec. A reused task can point into another setup.
            if setup.inside(path) and path.startswith(folder + "/") and path.endswith(".json") and not (setup.ROOT / path).is_dir():
                paths.add(path)
        for mapping in case.get("serves") or []:
            if re.fullmatch("[0-9a-f]{64}", str(mapping.get("event") or "")):
                paths.add(f"{folder}/task-mappings/{mapping['event']}.json")
    return sorted(paths)


def submitted(setup, args, manifest: str, what: str, operations: list[str] = ()) -> None:
    """Submit a manifest's jobs and commit them. Rows whose work is already submitted are left as they are."""
    done = subprocess.run([sys.executable, str(setup.ROOT / "jobs/pipeline.py"), "submit", "--manifest", manifest, "--json"],
                          cwd=setup.ROOT, capture_output=True, text=True)
    if done.returncode:
        raise Stopped(1, why=f"the {what} could not be submitted: {(done.stderr or done.stdout).strip()[-1200:]}")
    said, request = json.loads(done.stdout), setup.load(Path(args.request))
    args.save([*inputs(setup, args, request), manifest, said["map"], f"{setup.batch.FOLDER}/history/{said['batch']}", *operations],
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
        # An unavailable queue says nothing about the validity of the existing lock.
        try:
            view = setup.queue_view()
            if view.get("idle") is None:
                raise setup.Problem("the job queue could not be read")
        except (setup.Problem, OSError, ValueError) as exc:
            raise Stopped(4, step="pin", outcome="unknown", why=str(exc),
                          next="run this command again once the queue can be read") from None
        try:
            setup.read_lock(request, path, view)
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


# What a build says when it ran on the wrong JDK, with the number it names.
TOOLCHAIN = re.compile(r"(?:JDK (\d+) missing|languageVersion\s*=\s*(\d+))")
AT_LEAST = re.compile(r"(?:requires (?:either )?(?:at least )?(?:JDK|Java|JVM runtime version) (?:1\.)?(\d+)|cannot build Java release (\d+))", re.I)
# Select by feature only when one interval of feature numbers describes the requirement.
JDK_RANGE = re.compile(r"Detected JDK [^\n]*?not in the allowed range (\[|\()\s*(?:1\.)?(\d+)\s*,\s*"
                       r"(?:(?:1\.)?(\d+))?\s*(\]|\))(?!\s*,\s*[\[(])", re.I)


def repair(setup, case: dict, row: dict) -> tuple[dict | None, str]:
    """The one change that a withheld template task's own reason names, as template options, and in words. `({}, words)`
    is the ladder for a SNAPSHOT parent that has gone (`setup.py fallback`). None when the reason names nothing."""
    why, options = str(row.get("why") or ""), dict(setup.template.options_of(case) or {})
    if setup.template.gone_parent(row):
        return {}, "a SNAPSHOT its build needs is gone, so it is built from its own sources"

    def named(pattern):
        found = pattern.search(why)
        return next((int(n) for n in found.groups() if n), None) if found else None
    if row.get("outcome") == "toolchain-missing" and (n := named(TOOLCHAIN)) and n not in options.get("jdkFeatures", []):
        return {**options, "jdkFeatures": sorted({*options.get("jdkFeatures", []), n})}, f"its build asks for a JDK {n} beside the one it runs on"
    if row.get("outcome") in ("unsupported-release", "maven-build", "maven-enforcer", "maven-extension", "gradle-build"):
        pinned = any(p.get("role") == "compile" and p.get("jdkId") for p in case.get("planPins") or [])
        if options.get("jdk") or options.get("buildJdkId") or pinned:
            return None, ""
        high = None
        if bounds := JDK_RANGE.search(why):
            left, low, upper, right = bounds.groups()
            n = int(low) + (left == "(")
            if upper:
                high = int(upper) - (right == ")")
            requirement = f"the allowed JDK range is {left}{low},{upper or ''}{right}"
        elif n := named(AT_LEAST):
            requirement = f"its build says that it needs JDK {n}"
        else:
            return None, ""
        if n < 8 or high is not None and high < n:
            return None, ""
        held = min((j["feature"] for j in setup.template.machine_jdks() if j["feature"] >= n
                    and (high is None or j["feature"] <= high)), default=n)
        return {**options, "jdk": held}, requirement + ("" if held == n else f", and JDK {held} is here")
    return None, ""


def repaired(setup, args, document: dict) -> bool:
    """Make that change once for each case, with a judgment call that says so. Whether anything was changed."""
    path, request, ladder, calls = Path(args.request), setup.load(Path(args.request)), set(), []
    for case in request["cases"]:
        row = next((r for r in document["withheld"] if (r.get("case"), r.get("task")) == (case["case"], setup.template.TASK)), None)
        if not row or not case.get("template") or case.get("repaired"):
            continue
        change, words = repair(setup, case, row)
        if change is None:
            continue
        if change:
            case["template"] = change
            calls.append((case["case"], words, row))
        else:
            ladder.add(case["case"])
        case["repaired"] = words
    if not calls and not ladder:
        return False
    setup.write_json(path, request)
    for name, words, row in calls:
        ask(setup, setup.cmd_judge, args, case=name, rely="may", supersedes=None, by="python3 jobs/setup.py prepare (its one repair of a case)",
            what=f"{name} is asked for again with another JDK, since {words}", why=f"{row.get('outcome')}: {str(row.get('why'))[:500]}")
    if ladder:
        ask(setup, setup.cmd_fallback, args, rebuild=None, repair_cases=ladder)
    return True


def exceptions(setup, document: dict) -> list[dict]:
    """What of a finished record somebody still has to look at."""
    found = [{"case": r.get("case"), "task": r.get("task"), "what": "withheld", "outcome": r.get("outcome"), "why": str(r.get("why"))[:600]} for r in document["withheld"]]
    found += [{"case": r["case"], "task": r["task"], "what": "tests set aside for want of a network", "why": "; ".join(t["test"] for t in r["testsSetAside"])[:600]}
              for r in document["ready"] if r.get("testsSetAside")]
    found += [{"case": r["case"], "what": "a setting that no build profile holds", "why": "; ".join(r["lacking"])[:600]} for r in document.get("unprofiled") or []]
    plan = document.get("plan") or {}
    return found + [{"case": r["case"], "what": "the case's plan is not served", "why": r["why"]} for r in [*setup.incomplete(plan.get("tasks") or []), *(plan.get("runtime") or [])]]


def run(setup, args) -> int:
    args.until, document = time.monotonic() + args.timeout, None
    args.save = (lambda *_: None) if args.no_commit else (lambda *said: saved(setup, *said))
    try:
        while document is None or repaired(setup, args, document):
            pinned(setup, args)
            for _ in range(2):      # a case whose inputs are rebuilt first has tasks that can only be asked for then
                _, said = ask(setup, setup.cmd_tasks, args)
                if said.get("manifest"):
                    submitted(setup, args, said["manifest"], "tasks", [t["operation"] for t in said["tasks"]])
                    waited(setup, args, "tasks")
                if not said.get("waiting"):
                    break
            code, written = ask(setup, setup.cmd_record, args, into=args.into, case=None)
            request = setup.load(Path(args.request))
            folder = setup.folder_of(request)
            document = json.loads((setup.ROOT / folder / "setup-record.json").read_text())
        args.save([*inputs(setup, args, request), *written["record"]], f"Record the setup of {request['batch']}"[:72],
                  f"{len(document['ready'])} task(s) ready and {len(document['withheld'])} withheld, from {setup.rel(args.request)}.")
        repositories = {setup.template.repository_of(setup.source_of(request, c["source"]).get("url") or "") for c in request["cases"] if c.get("template")}
        proposals = [{"repository": name, **row} for name in sorted(filter(None, repositories)) for row in setup.template.open_proposals(name)]
        said = {"outcome": "recorded", "ready": len(document["ready"]), "withheld": len(document["withheld"]), "exceptions": exceptions(setup, document),
                **({"openProfileProposals": proposals} if proposals else {}),
                "record": f"{folder}/setup-record.md", "next": "record your judgment calls (`setup.py judge`), then run this command again to put them into the record"}
        print(json.dumps(said, indent=1))
        return code
    except Stopped as stop:
        print(json.dumps({k: v for k, v in stop.said.items() if v}, indent=1))
        return stop.code
