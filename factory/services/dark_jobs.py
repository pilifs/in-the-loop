"""What the job runner does next, decided by itl from what the runner looked at, and never from what it made of that."""
from __future__ import annotations

from pathlib import Path

# What a pass of the runner saved about itself and the machine (jobs/admission_look.py). All else in it is an answer already, for
# example the order of its queue, or what a job waits for.
SEEN = ("revs", "ids", "minPriority", "rehearsal", "permits", "drain", "handover", "watch", "settings", "level", "running", "began", "ended",
        "since", "broken", "stagedAway")
LASTING = ("plan", "builds")    # of a job, and still true in a later pass that doesn't look at it
OF_A_JOB = (*LASTING, "memory", "request", "probes", "budget", "disk", "storage", "storageFault", "fetches", "shared", "changed", "taken",
            "running", "landedReads")
# The runner sets a job aside in one of these states, and asks about it again when it reads the commits again.
ASIDE = ("invalid", "unschedulable", "blocked", "held")


def seen(basis: dict) -> dict:
    return {**{key: basis[key] for key in SEEN}, "jobs": {job: {key: read[key] for key in OF_A_JOB if key in read} for job, read in basis["jobs"].items()}}


def lasting(look: dict) -> dict:
    return {job: found for job, read in look["jobs"].items() if (found := {key: read[key] for key in LASTING if key in read})}


def ended(attempts, look: dict) -> dict:
    """How the jobs of these ATTEMPTS had ended when the pass began. An attempt says only the second of its end, and a pass often begins in
    the one in which a job ended. Then the runner's own list decides about its attempts. Only one runner is at work at a time, so those of an
    earlier one were over, and those of a later one weren't."""
    began, since, out = look["began"][:19], look["since"], {}
    for one in sorted(attempts, key=lambda one: (one["job"], one["number"])):
        at = (one.get("finishedAt") or "9")[:19]
        by = one.get("runnerSince") or ""
        if at < began or at == began and (one["id"] in look["ended"] if by == since else by < since):
            out[one["job"]] = one["status"]
    return out


def queue(look: dict, statuses: dict, kept: dict) -> tuple[dict, dict]:
    """What the pass had to decide about, in the form that `admission_look.answers` takes, and the jobs that the runner was told to leave.
    LOOK is what the runner saw, STATUSES how every job had ended by then, and KEPT what earlier passes read of jobs that this one didn't."""
    import pipeline
    import scheduling
    import setup_permits
    running, away, ids = {row[0] for row in look["running"]}, look["stagedAway"], set(look["ids"] or ())
    settled = {*(job for job, status in statuses.items() if status != "cancelled"), *running, *look["broken"], *away}
    found = pipeline.queued_jobs(look["revs"], lambda job: job not in settled)
    known = scheduling.Known({job.get("id") or Path(path).stem: job for job, path, _ in found}, statuses, running,
                             staged_away={job: {"status": status} for job, status in away.items()})
    priorities, rehearsal = pipeline.load_priorities(look["revs"][0]), next((job for job, _, _ in found if job.get("id") == look["rehearsal"]), None)
    taken, left = pipeline.selected(found, settled.__contains__, priorities, ids, look["minPriority"], rehearsal)
    taken = sorted((row for row in taken if ids or not known.closed_by(row[0]["id"])), key=pipeline.queue_order(priorities))
    taken, early, urgent = pipeline.setup_order(look["permits"], taken)
    jobs = {}
    for job, _, source in taken:
        read = jobs[job["id"]] = {**kept.get(job["id"], {}), **look["jobs"].get(job["id"], {}), "level": pipeline.format_needed(job)[0]}
        if read["level"] > look["level"]:
            continue
        read["problems"] = pipeline.validate(job, "job.schema.json") or pipeline.project_problems(job, source)
        if job.get("needs") and not read["problems"]:
            heard = iter(read.get("builds", ()))
            read["needs"] = scheduling.prerequisites(job, known, lambda key: build(key, known, next(heard, None)))
        if job["id"] not in urgent and setup_permits.held(look["permits"], job):
            read["unpermitted"] = True
    return {**look, "order": [row[0]["id"] for row in taken], "early": sorted(early), "urgent": sorted(urgent), "jobs": jobs}, left


def build(key: str, known, heard: list | None) -> dict:
    """What a build says to a job that needs it, from what the runner HEARD in its store of receipts. If it had put another question to
    the store than we have to, its answer doesn't help."""
    import scheduling
    of, asked, said = heard or (key, None, None)
    if (of, asked) == (key, "drive"):
        return {"state": said, "why": ""}

    def store(question):
        return {"state": "unread", "why": ""} if (of, asked) != (key, question) else said and {"state": said, "why": ""}
    return scheduling.build(key, known, lambda: store("local"), lambda: store("receipt"))


def answer(look: dict, statuses: dict, kept: dict) -> dict:
    """The jobs that start, in this order, the state of each other one, whose turn it is in which ORDER, and the jobs that the runner was
    told to leave."""
    import admission_look
    asked, left = queue(look, statuses, kept)
    said = admission_look.answers(asked)
    return {**said, "order": turns(asked["order"], said["jobs"]), "left": sorted(left)}


def older(row: dict) -> dict:
    """The runner's own answer in the same form, and the state of each job that it had set aside since it read the commits."""
    basis, said = row["basis"], row["answer"]
    states = {job: one["state"] for job, one in said["jobs"].items() if job in basis["order"]}
    order = [job for job in basis["order"] if not basis["jobs"].get(job, {}).get("closed")]
    return {"started": said["started"], "jobs": states, "order": turns(order, states), "left": sorted(basis["left"]),
            "aside": {job: state for job, state in basis["aside"].items() if state in ASIDE}}


def turns(order: list, states: dict) -> list:
    return [job for job in order if states.get(job) not in ASIDE]


def differences(ours: dict, theirs: dict) -> list[str]:
    """What the two sides don't agree on. A job that only we have counts as set aside if the runner says so, and never because it says nothing."""
    out = [f"{key}: {ours[key]} here, {theirs[key]} there" for key in ("started", "order", "left") if ours[key] != theirs[key]]
    states = theirs["aside"] | theirs["jobs"]
    return out + [f"{job}: {mine} here, {other} there" for job in sorted(ours["jobs"].keys() | states.keys())
                  if (mine := ours["jobs"].get(job)) != (other := states.get(job))]
