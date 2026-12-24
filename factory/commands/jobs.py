"""Verification jobs."""
import re
from argparse import Namespace
from collections import Counter

from ..areas import load, tool, whole
from ..run import LATER, NO, START, WRONG, Answer, Refused, command
from ..words import cut, when


def view(*ids, for_now=False) -> dict:
    data = load("pipeline").view_of(Namespace(ids=list(ids), rev=None, json=True, config=None),
                                    with_steps=len(ids) == 1, for_now=for_now)
    if missing := [f"{part}: {why}" for part, why in data["snapshot"]["views"].items() if str(why).startswith("unavailable")]:
        raise Refused("the queue could not be read. " + "; ".join(missing))
    return data


DONE = ("collected", "superseded")


def open_jobs(view: dict) -> list[dict]:
    return [r for r in view["jobs"] if r["state"] not in DONE]


def kind(why) -> str:
    """A reason without what is particular to one job, so that the same trouble is counted once."""
    return cut(re.sub(r"\b(?=[0-9a-f]*\d)[0-9a-f]{12,}\b ?", "", str(why or "no reason given")).split(": ")[0], 110)


def said(view: dict, state: str | None = None, groups: int | None = None) -> list[str]:
    rows, runner = [r for r in open_jobs(view) if state in (None, r["state"])], view["runner"]
    at_work = "at work" if runner["atWork"] else f"at work in {runner['elsewhere']['root']}" if runner.get("elsewhere") else "not running"
    counts = ", ".join(f"{n} {s}" for s, n in Counter(r["state"] for r in rows).most_common())
    lines = [f"{len(rows)} open{f' ({counts})' if counts else ''}, the runner is {at_work}"]
    if drain := view.get("drain"):
        lines.append(f"no new job starts since {when(drain.get('at'))}: {cut(drain.get('reason'))}")
    for ask in (view.get("sources") or {}).get("asked") or []:
        lines.append(f"needs a person: {ask['url']} is not an allowed source, wanted by {len(ask['wantedBy'])} job(s)")
    alike = {}
    for r in rows:
        alike.setdefault((r["state"], kind(r.get("why"))), []).append(r["id"])
    shown = sorted(alike.items(), key=lambda g: -len(g[1]))[:groups]
    return [*lines, *(f"  {len(ids)} {s}: {why}" + ("" if groups else f"  (like {ids[-1]})") for (s, why), ids in shown)]


def broken(steps: list[dict], folder: str) -> list[str]:
    """The steps that did not pass, with the last words of the first two."""
    steps = [s for s in steps if s.get("status") not in ("passed", "skipped")]
    lines = []
    for s in steps[:2]:
        lines.append(f"  step {s['name']}: {s.get('status')}" + (f", exit {s['exitCode']}" if s.get("exitCode") is not None else ""))
        lines += [f"    {cut(text, 200)}" for text in [t for t in s.get("tail") or [] if isinstance(t, str) and t.strip(" ~^")][-3:]]
        log = s.get("log")
        if folder and isinstance(log, dict) and log.get("path"):
            lines.append(f"    log: {folder}/{log['path']}")
    return [*lines, *([f"  and {len(steps) - 2} more steps that did not pass"] if len(steps) > 2 else [])]


def one(row: dict, steps: list[dict] = ()) -> list[str]:
    result = row.get("result") or {}
    lines = [f"{row['id']}  {row['state']}" + (f", {result['status']}" if result.get("status") else ""), f"  {row.get('title') or 'no title'}"]
    if result.get("problem"):
        lines.append(f"  receipt: {cut(result['problem'])}")
    lines += [f"  {word}: {cut(text, 400)}" for word, text in (
        ("why", row.get("why")), ("result", result.get("summary")), ("needs attention", "; ".join(map(str, result.get("attention") or [])))) if text]
    lines += broken(steps, result.get("path"))
    if result.get("finishedAt"):
        lines.append(f"  finished {when(result['finishedAt'])}" + (f" on {result['host']}" if result.get("host") else ""))
    if result.get("path"):
        lines.append(f"  files: {result['path']}")
    if row.get("supersededBy"):
        lines.append(f"  asked again as: {', '.join(row['supersededBy'])}")
    return lines


@command("job show", replaces=["pipeline.py status ID", "pipeline.py view ID", "pipeline.py report ID"])
def show(job, *more: "JOB"):
    """State, reason and result of a job, and where it failed.

    With several, a line for each."""
    wanted = [job, *more]
    data = view(*wanted)
    rows = {r["id"]: r for r in data["jobs"]}
    found, missing = [rows[i] for i in wanted if i in rows], [i for i in wanted if i not in rows]
    if not found:
        near = [i for i in rows if job in i]
        raise Refused(f"no job {', '.join(missing)}" + (f". Close: {', '.join(near[-4:])}" if near else ""), next="job list")
    if len(wanted) == 1:
        steps = found[0].get("steps") or []
        return Answer(one(found[0], steps), {**found[0], "steps": steps})
    line = lambda r: f"{r['id']}  {r['state']}  {cut((r.get('result') or {}).get('status') or r.get('why'), 120)}"
    return Answer([*map(line, found), *(f"{i}  no such job" for i in missing)], found, code=NO if missing else 0)


@command("job list", replaces=["pipeline.py status", "pipeline.py view"])
def listing(state=None):
    """The jobs that are not finished, grouped by state and reason."""
    if state is not None and state not in (states := [s for s in load("pipeline").lifecycle.STATES if s not in DONE]):
        raise Refused(f"{state} is no state of an open job. Choose {', '.join(states)}", WRONG)
    data = view()
    rows = [r for r in open_jobs(data) if state in (None, r["state"])]
    return Answer(said(data, state), rows, next="job show ID" if rows else "")


@command("job submit", START, replaces=["pipeline.py submit --manifest"])
def submit(manifest, *, dry_run=False):
    """Write the jobs of a manifest. They start once you have committed them.

    --dry-run checks the manifest and writes nothing."""
    return whole(tool("jobs/pipeline.py", "submit", "--manifest", manifest, *(["--dry-run"] if dry_run else [])))


@command("job wait", replaces=["pipeline.py wait --collected", "pipeline.py wait --batch"])
def wait(*jobs: "JOB", batch: "NAME" = None, timeout: "SECONDS" = 540):
    """Wait for admitted receipts by job ID or for the rows of one --batch to settle.

    A batch can settle with blocked or invalid rows and results awaiting collection.
    Check each status before using outputs. Exit code 3 means a timeout or a hold."""
    if bool(jobs) == bool(batch):
        raise Refused("name the jobs, or one --batch", WRONG)
    done = tool("jobs/pipeline.py", "wait", *(["--batch", batch] if batch else ["--collected", *jobs]), "--timeout", str(timeout))
    return whole(done, {3: LATER, 5: LATER})
