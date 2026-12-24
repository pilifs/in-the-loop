"""The dark run for jobs. After each look that the job runner had at its queue, itl decides what comes next, and starts nothing.

    python3 -m factory.services.dark_queue JOURNAL REPOSITORY      in the box

The runner saves what it saw in a pass whose answer is new (jobs/admission_look.py). One pass here takes what was saved since the last one:

1. Outside the box it leaves out the runner's answers, and adds the record of all attempts.
2. In the box itl reads the job files from Git, asks the rules (dark_jobs.py), and writes its own answer into a journal.
3. Outside again, both answers are compared. `python3 factory dark show` shows the result.

Folder, journal and count are apart from those for landings (dark_run.py). So a change to the rules for jobs doesn't start the other count
again, and trouble here doesn't stop the other part.
"""
from __future__ import annotations

from collections import Counter, deque
from contextlib import contextmanager
from datetime import datetime, timezone
import functools
import hashlib
import importlib
from itertools import islice
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
import traceback

from factory.base import decided
from factory.base.problem import Problem
from factory.services import dark_box, dark_jobs
from factory.services.dark_box import identity, open_journal, told

KINDS = (Path(__file__).with_name("dark-jobs.toml"),)
FORM = 1    # raise it if passes that were already decided have to be decided again, as in dark_box.py
FEED, PART = "feed/passes", "starts"    # PART is the replay that has the reasons for differences
LOST = "A commit that the runner read is gone, so nobody can decide this look again."
LOOKS, STARTS = 200, 100    # that this part needs before it may switch, live and since its rules last changed
SLICE, SPEND = 100, 40    # passes and seconds for one pass here. The rest waits for the next minute
RULES = ("factory.services.dark_jobs", "scheduling", "setup_permits", "admission_look", "assembly_capacity", "runner_capacity", "worker_slots")


def known() -> dict | None:
    from factory.services import dark_run
    return dark_run.known("jobs", FORM, (PART,))


def trouble(status: dict, now: datetime) -> str:
    from factory.services import dark_run
    return dark_run.trouble(status, now, " for jobs")


def saved(root: Path, place: str | None):
    """The passes that the runner of the repository at ROOT saved behind a PLACE: the place behind each, its ID and its row. Rows from
    before 24 December 2026 lack what the decision rested on, so nobody can decide them again."""
    for behind, text, row in decided.after(decided.folder(root), place):
        if row["decision"] == "jobs/start" and "aside" in row["basis"]:
            yield behind, hashlib.sha256(text).hexdigest(), row


@contextmanager
def commits_of(root: Path):
    """All that a rule reads here belongs to a commit, so Git's answers can be kept from one pass to the next."""
    import pipeline
    before = pipeline.ROOT, pipeline.git
    pipeline.ROOT, pipeline.git = root, functools.cache(pipeline.git)
    try:
        yield
    finally:
        pipeline.ROOT, pipeline.git = before


def gone(root: Path, look: dict) -> str | None:
    """A commit of the pass that Git no longer has. Any other trouble with Git is an error."""
    said = subprocess.run(["git", "cat-file", "--batch-check"], cwd=root, input="\n".join(look["revs"]), capture_output=True, text=True, check=True)
    return next((line.split()[0] for line in said.stdout.splitlines() if line.endswith(" missing")), None)


def recorded(root: Path):
    """The latest passes for the replay: all that itl's answer rests on, and the runner's. What came before was compared in the dark run."""
    tries, read, latest = attempts(root), {}, deque(maxlen=SLICE)
    for _, id_, row in saved(root, None):
        look = dark_jobs.seen(row["basis"])
        latest.append((id_, look, {job: read[job] for job in row["basis"]["aside"] if job in read}, dark_jobs.older(row)))
        read |= dark_jobs.lasting(look)
    with commits_of(root):
        for id_, look, earlier, answer in latest:
            if gone(root, look):    # the replay says how many are left
                continue
            statuses = dark_jobs.results(look["revs"]) | dark_jobs.ended(tries, look)
            yield id_, {"look": look, "kept": earlier, **dark_jobs.relevant(look, statuses, dark_jobs.read(look, statuses))}, answer


def attempts(root: Path) -> list[dict]:
    rows = (json.loads(path.read_text()) for path in (root / "verification/.state/attempts").glob("*/*/attempt.json"))
    return [{key: one.get(key) for key in ("id", "job", "number", "status", "finishedAt", "runnerSince")} for one in rows]


def answers(work) -> tuple[dict, float | None]:
    """What the journal says about each pass, in the form in which both sides are compared, and when it began."""
    passes, jobs, started, began = {}, {}, [], None
    for row in work.events():
        began = began or row["recorded"]["at"] / 1000
        event, data = row["event"], row["event"]["data"]
        kind, job = event["kind"], event["item"].partition("/")[2]
        if kind == "QueueSeen":
            passes[event["id"]] = {"occurred": event["occurred"], "at": row["recorded"]["at"] / 1000, "code": row["recorded"].get("code"), "answer": None}
        elif kind == "StartJob":
            started.append([job, data["source"]])
            jobs.pop(job, None)
        elif kind == "JobStands":
            jobs[job] = data["state"]
            if data["state"] == "over":
                del jobs[job]
        elif kind == "QueueDecided":
            passes[event["inputs"][0]]["answer"] = {"started": started, "jobs": dict(jobs), "order": data["order"]}
            started = []
    return passes, began


def compare(work, rows: list, before: dict) -> dict:
    """Both sides' answers for these ROWS, which follow the pass that was compared last BEFORE. The journal says how many there are, so
    nothing is counted twice, and the replay knows which differences are explained."""
    from factory.services import dark_run
    import replay
    component, = replay.components([PART])
    reasons = {(id_, pin): why for why, group in replay.known(component).items() for id_, pin in group.items()}
    passes, began = answers(work)
    order = list(passes)
    done = order.index(before["pass"]) + 1 if before.get("pass") else 0
    differ = list(before["differ"]) if done else []
    if [id_ for _, id_, _ in rows] != order[done:done + len(rows)]:
        raise Problem("the journal has other passes than those that the runner saved. Delete it to start again")
    for _, id_, row in rows:
        old, new = dark_jobs.older(row), passes[id_]["answer"]
        if new and not replay.same(old, new):
            differ.append({"id": id_, "line": row["basis"]["revs"][0], "pin": replay.agreement(old, new), "what": replay.difference(old, new)})
    compared = [passes[id_] for id_ in order[:done + len(rows)]]
    decided_, starts = [one for one in compared if one["answer"]], lambda some: sum(len(one["answer"]["started"]) for one in some)
    explained = Counter({LOST: len(compared) - len(decided_)}) + Counter(reasons[key] for one in differ if (key := (one["id"], one["pin"])) in reasons)
    fresh = dark_run.live(decided_, [importlib.import_module(name) for name in RULES], began)
    last, place = order[len(compared) - 1] if compared else None, rows[-1][0] if rows else before.get("place")
    return {"journal": identity(began, last, place), "pass": last, "place": place, "differ": differ, "starts": starts(decided_), "live": len(fresh),
            "liveStarts": starts(fresh), "last": max((one["occurred"] for one in compared), default=None),
            "compared": {PART: {"all": len(compared), "same": len(decided_) - len(differ), "explained": dict(explained.most_common()), "waiting": 0, "ahead": [],
                                "unexplained": [one for one in differ if (one["id"], one["pin"]) not in reasons]}}}


def one_pass(here: Path, before: dict) -> dict:
    """Let itl decide the passes that the runner saved since the last time, and compare."""
    from factory.services import dark_run
    at, root = here / "journal", dark_box.REPO
    status = {**before, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    try:
        if at.exists() and before.get("form") != FORM:
            shutil.rmtree(at)
        if not goes_on(at, before):
            before = {}
        rest = saved(root, before.get("place"))
        rows = list(islice(rest, SLICE))
        if before and not rows and not before.get("problem") and not before["compared"][PART]["unexplained"]:
            return status
        status = {"at": status["at"], "form": FORM}
        at.mkdir(exist_ok=True)
        place = open_journal(at, "dark-run").value(FEED)[0] if (at / "repo").is_dir() else None
        due = [row for row in rows if place is None or later(row[0], place)]
        (at / "facts.json").write_text(json.dumps({"attempts": attempts(root), "passes": [
            {"id": id_, "place": behind, "look": dark_jobs.seen(row["basis"])} for behind, id_, row in due]}))
        done = subprocess.run(dark_run.box(at, sys.executable, "-m", "factory.services.dark_queue", str(at), str(root),
                                           hidden=(root / ".jj", root / "verification/.state")), capture_output=True, text=True, stdin=subprocess.DEVNULL)
        if done.returncode:
            raise Problem((done.stderr.strip().splitlines() or [f"the box ended with {done.returncode}"])[-1][:400])
        said = json.loads(done.stdout)
        if undone := len(due) - said["decided"]:
            rows = rows[:-undone]
        work = open_journal(at, "dark-run", said["code"])
        status |= {"code": said["code"], **compare(work, rows, before)}
        status["compared"][PART]["waiting"] = undone + sum(1 for _ in rest)
    except Problem as no:
        status = {**before, **status, "problem": str(no)}
    except Exception as no:
        traceback.print_exc()
        status = {**before, **status, "problem": told(no)}
    return status


def goes_on(at: Path, before: dict) -> bool:
    """Whether this is still the journal that was compared BEFORE, with all of that. If not, everything is compared again."""
    if before.get("form") != FORM or not (at / "repo").is_dir():
        return False
    work, last = open_journal(at, "dark-run"), before.get("pass")
    began = next((row["recorded"]["at"] / 1000 for row in work.events(limit=1, data=False)), None)
    return before.get("journal") == identity(began, last, before.get("place")) and (not last or work.show(last) is not None)


def later(one: str, other: str) -> bool:
    (name, _, at), (than, _, there) = one.partition("@"), other.partition("@")
    return (name, int(at)) > (than, int(there))


def standing(work) -> dict:
    """Where the journal left each job: what it says about its state, unless the job has started since or is over."""
    return {row["item"].partition("/")[2]: row["latest"]["event"]["data"] for row in work.items("job/")
            if row["latest"] and row["latest"]["event"]["data"]["state"] != "over" and (not row["command"] or row["command"]["seq"] < row["latest"]["seq"])}


def kept(jobs: dict) -> dict:
    """What the runner read of a job that it has set aside since, from where the job stands."""
    return {job: {"plan": {"cannotRun": ["said before"] if data["state"] == "unschedulable" else []},
                  "builds": [[one["build"], one["asked"], one.get("said")] for one in data.get("builds", ())]} for job, data in jobs.items()}


def decide(work, facts: dict) -> int:
    """Answer each pass in one request, together with the place. So a crash loses nothing, and a second one at the same time is refused."""
    from itl_work import issue, put, record, service, utc
    me = service("dark-run")
    began, count, (_, generation), jobs = time.monotonic(), 0, work.value(FEED), standing(work)
    for one in facts["passes"]:
        if count and time.monotonic() - began > SPEND:
            break
        look, cause = one["look"], one["id"]
        seen = [record(cause, "QueueSeen", 1, "queue", {"saved": {"in": "itl-decisions", "id": cause}}, actor=service("job-runner"),
                       occurred=utc(datetime.fromisoformat(look["began"])), inputs=[]), put(FEED, one["place"], generation)]
        generation, count = generation + 1, count + 1
        if commit := gone(dark_box.REPO, look):
            work.apply(*seen, record(identity("lost", cause), "QueueLost", 1, "queue", {"commit": commit}, actor=me, inputs=[cause]))
            continue
        try:
            statuses = dark_jobs.results(look["revs"]) | dark_jobs.ended(facts["attempts"], look)
            said = dark_jobs.answer(look, statuses, kept(jobs), dark_jobs.read(look, statuses))
        except Exception as error:
            raise Problem(f"no rule could answer the pass of {look['began']}. {told(error)}") from error
        heard = {job: [{"build": key, "asked": asked} | ({"said": word} if word else {}) for key, asked, word in read["builds"]]
                 for job, read in look["jobs"].items() if read.get("builds")}
        now = {job: {"state": state} | ({"builds": builds} if (builds := heard.get(job) or jobs.get(job, {}).get("builds")) else {})
               for job, state in said["jobs"].items()}
        stands = {job: data for job, data in now.items() if jobs.get(job) != data}
        stands |= dict.fromkeys(sorted(jobs.keys() - now.keys() - {job for job, _ in said["started"]}), {"state": "over"})
        changes = [*seen,
                   *(issue(identity("start", cause, job), "StartJob", 1, "job/" + job, {"source": source}, actor=me, inputs=[cause])
                     for job, source in said["started"]),
                   *(record(identity("stands", cause, job), "JobStands", 1, "job/" + job, data, actor=me, inputs=[cause]) for job, data in stands.items()),
                   record(identity("decided", cause), "QueueDecided", 1, "queue", {"order": said["order"], "open": len(now)}, actor=me, inputs=[cause])]
        dark_box.nothing_late()
        work.apply(*changes)
        jobs = now
    return count


def in_the_box(at: Path) -> dict:
    import pipeline
    for name in ("project_inputs", "result_inputs", *RULES):    # the version speaks for the code that is loaded when it's named
        importlib.import_module(name)
    pipeline.workload("release_rehearsal")
    dark_box.client()
    dark_box.prepare(at, KINDS)
    code = dark_box.version(KINDS)
    with commits_of(dark_box.REPO):
        return {"code": code, "decided": decide(open_journal(at, "dark-run", code), json.loads((at / "facts.json").read_text()))}


if __name__ == "__main__":
    dark_box.REPO = Path(sys.argv[2])
    print(json.dumps(in_the_box(Path(sys.argv[1]))))
