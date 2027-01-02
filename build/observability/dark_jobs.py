"""What the job runner does next, decided by itl from what the runner looked at, and never from what it made of that."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime
import hashlib
import json
from pathlib import Path

from factory.base.problem import Problem

# What a pass of the runner saved about itself and the machine (jobs/admission_look.py). All else in it is an answer already, for
# example the order of its queue, or what a job waits for.
SEEN = ("revs", "ids", "minPriority", "rehearsal", "permits", "drain", "handover", "watch", "settings", "level", "running", "began", "ended",
        "since", "broken", "stagedAway", "heard")
LASTING = ("plan", "builds")    # of a job, and still true in a later pass that doesn't look at it
OF_A_JOB = (*LASTING, "memory", "request", "probes", "budget", "disk", "storage", "storageFault", "fetches", "shared", "changed", "taken",
            "running", "landedReads")
# The runner sets a job aside in one of these states, and asks about it again when it reads the commits again.
ASIDE = ("invalid", "unschedulable", "blocked", "held")


def seen(basis: dict) -> dict:
    # Earlier passes didn't record which claims the runner saw at its last scan.
    return {**{key: basis[key] for key in SEEN}, **{k: basis[k] for k in ("scanClaims", "stagingHolds") if k in basis},
            "jobs": {job: {key: read[key] for key in OF_A_JOB if key in read} for job, read in basis["jobs"].items()}}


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


def came_of(starts: dict, attempts: list, look: dict) -> dict:
    """How those of these STARTS ended that were over when the pass began: how, in which attempt, and when. Each start is
    {job: [when, on which commit, under which runner, ...]}, and one that is missing in the answer was still at work. The runner's own list
    says which attempts are over, since an attempt's record says it earlier, before its files are safe. If another runner is at work,
    nothing of an earlier one is."""
    mine, out = {}, {}
    for one in sorted(attempts, key=lambda one: one["number"]):
        if one["job"] not in starts:
            continue
        at, source, since, *_ = starts[one["job"]]
        # An attempt says only the second of its own start. The next runner can start the job again within the same one.
        if (one.get("runnerSince") or "")[:23] == since[:23] and one["startedAt"][:19] >= at[:19] and source in (None, one["source"]):
            mine.setdefault(one["job"], one)
    for job, (_, _, since, *_) in starts.items():
        one = mine.get(job, {})
        if since[:23] != look["since"][:23] or job in look["broken"] or one.get("id") in look["ended"]:
            out[job] = one.get("status") or ("error" if job in look["broken"] else "interrupted"), one.get("number"), one.get("finishedAt")
    return out


def settled(look: dict, statuses: dict) -> set:
    """The jobs that nobody has to start any more, or for now."""
    # A cancelled job is eligible again only at a scan that no longer sees its claim.
    # A claim alone says nothing about a job still running or satisfying a prerequisite.
    return {*(job for job, status in statuses.items() if status != "cancelled"), *(row[0] for row in look["running"]),
            *look.get("scanClaims", ()), *look.get("stagingHolds", ()), *look["broken"], *look["stagedAway"]}


def results(revs: list) -> dict:
    """How jobs ended, by the indexes of the results in these commits, the first of which counts. Attempts say it only for this machine,
    and only since November 2026."""
    import pipeline

    def blobs(tree, paths):
        """What Git has there, or an error: a failed read must not look like a missing result."""
        rows = (row.split("\t") for row in pipeline.git("ls-tree", tree, "--", *paths).stdout.splitlines()) if paths else ()
        return {path: entry.split()[2] for entry, path in rows}

    def documents(tree, paths):
        there = blobs(tree, paths)
        found = pipeline.show_many(tree, list(there), there)
        if None in found.values():
            raise Problem(f"cannot read the results in {tree[:12]}")
        return {path: json.loads(text) for path, text in found.items()}
    found, trees = {}, set()
    for rev in revs:
        tree = blobs(rev, [pipeline.RESULTS]).get(pipeline.RESULTS)
        if not tree or tree in trees:
            continue
        trees.add(tree)
        for index in documents(tree, ["index.json"]).values():
            days = documents(tree, declared := [f"{day}/index.json" for day in index.get("shards", ())])
            if missing := set(declared) - set(days):
                raise Problem(f"the results in {rev[:12]} lack {sorted(missing)[0]}")
            for one in (index, *days.values()):
                found = {row["id"]: row["status"] for row in one.get("results", ())} | found
    return found


def read(look: dict, statuses: dict) -> dict:
    """What the commits say about the jobs of a pass. The rest is decided from this, without Git."""
    import pipeline
    over = settled(look, statuses)
    noticed = _noticed_ids(look)
    jobs = [(job.get("id") or Path(path).stem, job, source) for job, path, source in pipeline.queued_jobs(look["revs"], lambda job: job not in over)]
    levels = {id_: pipeline.format_needed(job)[0] for id_, job, _ in jobs if id_ not in over}
    # A job that waits for briefs has no commit yet, so there is nothing to check it against.
    problems = {id_: wrong for id_, job, source in jobs if source and (levels.get(id_, look["level"] + 1) <= look["level"] or id_ in noticed)
                and (wrong := pipeline.validate(job, "job.schema.json") or pipeline.project_problems(job, source))}
    return {"jobs": jobs, "priorities": pipeline.load_priorities(look["revs"][0]), "levels": levels, "problems": problems}


def relevant(look: dict, statuses: dict, files: dict) -> dict:
    """The jobs that an answer can rest on: those that nobody has settled, and through them what they need, what replaces a job and what
    makes a build. All others are done, and nothing asks about them."""
    over, specs = settled(look, statuses), {id_: job for id_, job, _ in files["jobs"]}
    replaces, makes, keep = defaultdict(list), defaultdict(list), set()
    for id_, job in specs.items():
        replaces[str(job.get("supersedes"))].append(id_)
        for key in listed(job.get("labels"), "readiness"):
            makes[str(key)].append(id_)
    due = [id_ for id_ in specs if id_ not in over]
    while due:
        if (id_ := due.pop()) not in keep:
            keep.add(id_)
            due += replaces[id_]
            for need in listed(specs.get(id_), "needs"):
                if isinstance(need, dict):
                    due += [str(need["job"])] if "job" in need else makes[str(need.get("readiness"))]
    # The keeper collects a resolution right away, even when nothing open needs it.
    keep.update(look.get("finished", ()))
    return {"statuses": {id_: status for id_, status in statuses.items() if id_ in keep}, "files": files | {"jobs": [row for row in files["jobs"] if row[0] in keep]}}


def listed(holder, name: str) -> list:
    """The list under that name. A job file can be malformed, or written for a newer runner."""
    found = holder.get(name) if isinstance(holder, dict) else None
    return found if isinstance(found, list) else []


def queue(look: dict, statuses: dict, kept: dict, files: dict, *, keeper=False) -> tuple[dict, dict]:
    """What the pass had to decide about, in the form that `admission_look.answers` takes, and the jobs that the runner was told to leave.
    LOOK is what the runner saw, STATUSES how every job had ended by then, KEPT what earlier passes read of jobs that this one didn't, and
    FILES what the commits say."""
    import pipeline
    import scheduling
    import setup_permits
    over, away, ids = settled(look, statuses), look["stagedAway"], set(look["ids"] or ())
    specs = {id_: job for id_, job, _ in files["jobs"]}
    running, heard = {row[0] for row in look["running"]}, look["heard"]
    heard = heard or {"running": running, "results": {}}
    replaced = scheduling.Known(specs, statuses, running, staged_away={job: {"status": status} for job, status in away.items()})
    known = scheduling.Known(specs, statuses | heard["results"], heard["running"])
    taken, left = scheduling.selected([(job, id_ + ".json", source) for id_, job, source in files["jobs"]], over.__contains__, files["priorities"],
                                      pipeline.rehearsal_hold, ids, look["minPriority"], specs.get(look["rehearsal"]))
    taken = sorted((row for row in taken if ids or not replaced.closed_by(row[0]["id"])), key=scheduling.queue_order(files["priorities"]))
    taken, early, urgent = setup_permits.order(look["permits"], taken, pipeline.storage_service_step)
    ask = keeper_build if keeper else build
    noticed = _noticed_ids(look) if keeper else set()
    jobs = {}
    for job, _, _ in taken:
        read = jobs[job["id"]] = {**kept.get(job["id"], {}), **look["jobs"].get(job["id"], {}), "level": files["levels"][job["id"]]}
        if read["level"] > look["level"] and job["id"] not in noticed:
            continue    # the runner holds a newer format before interpreting its prerequisites
        read["problems"] = files["problems"].get(job["id"], [])
        if job.get("needs") and not read["problems"]:
            builds = iter(read.get("builds", ()))
            read["needs"] = scheduling.prerequisites(job, known, lambda key: ask(key, known, next(builds, None)))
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


def keeper_build(key: str, known, heard: list | None) -> dict:
    """A finished result can hide the claim that made the keeper ask the local question."""
    unread = {"state": "unread", "why": ""}
    if not isinstance(heard, (list, tuple)) or len(heard) != 3 or heard[0] != key:
        return unread
    _, question, said = heard
    if not (question == "local" and said in (None, "satisfied", "waiting")
            or question == "receipt" and said in ("satisfied", "waiting", "failed")
            or question == "drive" and said == "waiting"):
        return unread
    answer = build(key, known, heard)
    if question == "local" and answer["state"] == "unread" and answer.get("resolvers"):
        # The result now suggests a receipt check. Only the local probe was made.
        # Its null return waits for the resolver. A storage error returned waiting
        # directly, without naming a resolver, so the keeper asks to resolve the key.
        return {**answer, "state": "waiting"} if said is None else {"state": said, "why": ""}
    return answer


def answer(look: dict, statuses: dict, kept: dict, files: dict) -> dict:
    """What itl says about a pass, in the form in which both sides are compared."""
    import admission_look
    asked, left = queue(look, statuses, kept, files)
    said = admission_look.answers(asked)
    return comparable(said["started"], said["jobs"] | dict.fromkeys(left, "left"), asked["order"], {id_: source for id_, _, source in files["jobs"]})


def older(row: dict) -> dict:
    """What the runner said. A job that it doesn't mention any more counts only if the row says that it was set aside, and in which state."""
    basis, said = row["basis"], row["answer"]
    states = {job: state for job, state in basis["aside"].items() if state in ASIDE} | dict.fromkeys(basis["left"], "left")
    states |= {job: one["state"] for job, one in said["jobs"].items() if job in basis["order"]}
    return comparable(said["started"], states, [job for job in basis["order"] if not basis["jobs"].get(job, {}).get("closed")],
                      {job: read.get("source") for job, read in basis["jobs"].items()})


def comparable(started: list, jobs: dict, order: list, sources: dict) -> dict:
    """Which jobs start on which commit, one after the other, where every other job stands, and a digest of the jobs whose turn comes."""
    turns = json.dumps([job for job in order if jobs.get(job) not in ASIDE])
    return {"started": [[job, sources.get(job)] for job in started], "jobs": jobs, "order": hashlib.sha256(turns.encode()).hexdigest()}


def nearby(look: dict) -> dict:
    """How jobs ended whose results the keeper saw on this machine, and that no commit has yet. It leaves the `resting` ones alone."""
    return {job: status for job, status in {**{job: row[0] for job, row in look["finished"].items()}, **look.get("resting", {}), **look["uncommitted"],
                                            **look["toRelease"]}.items() if status}


def _published_notices(look: dict) -> tuple[dict, dict, str | None, int, int, bool, bool]:
    """Extract raw published runner notices from LOOK without trusting pre-filtered view states.

    Returns (local_jobs, away_jobs, runner_code, reads_level, landed_level, hands_over, missing).
    Historical looks recorded before `notices` existed leave `missing` False so older agreeing
    history keeps matching while genuinely unavailable or malformed captures surface in `unread`.
    """
    notices = look.get("notices")
    level = look["level"]
    if notices is None:
        return {}, {}, None, level, level, False, False
    if not isinstance(notices, dict):
        return {}, {}, None, level, level, False, True
    missing = False
    extracted = []
    for side in ("local", "away"):
        obs = notices.get(side)
        if not isinstance(obs, dict):
            missing = True
            extracted.append({})
            continue
        status = obs.get("status")
        if status in ("no-runner", "absent", "error"):
            extracted.append({})
        elif status == "read":
            expected = obs.get("expectedPid")
            if expected is None:
                missing = True
                extracted.append({})
            elif obs.get("pid") != expected:
                extracted.append({})
            elif isinstance(obs.get("jobs"), dict):
                extracted.append(obs["jobs"])
            else:
                missing = True
                extracted.append({})
        else:
            missing = True
            extracted.append({})
    reads_level = notices.get("level") if isinstance(notices.get("level"), int) else level
    landed_level = notices.get("landedLevel") if isinstance(notices.get("landedLevel"), int) else level
    hands_over = bool(notices.get("handsOver"))
    code = notices.get("code") if isinstance(notices.get("code"), str) else None
    return extracted[0], extracted[1], code, reads_level, landed_level, hands_over, missing


def _noticed_ids(look: dict) -> set[str]:
    local_jobs, away_jobs, *_ = _published_notices(look)
    return set(local_jobs) | set(away_jobs)


def _applicable_notice(published: dict, job_id: str, spec: dict, source: str | None, runner_code: str | None) -> dict | None:
    """Whether a runner's published notice for JOB_ID still matches this job spec, source and code."""
    import admission_history
    notice = published.get(job_id)
    if not isinstance(notice, dict):
        return None
    if "spec" in notice and (not admission_history.matches(notice, spec, source) or notice.get("runner") != runner_code):
        return None
    return notice


def due(look: dict, statuses: dict, files: dict) -> dict:
    """What the keeper of jobs has to do: which results to collect, for which jobs a runner is needed, and which builds somebody has to
    make. LOOK is what the keeper saw, and the rest is as for the runner's queue."""
    import batch
    import pipeline
    import scheduling
    import setup_permits
    # The keeper looks at each job anew. No runner may have seen it yet, or that one had other limits.
    asked, left = queue(look, statuses, {job: {"plan": {"cannotRun": why}} for job, why in look["cannotRun"].items()}, files, keeper=True)
    local_jobs, away_jobs, runner_code, reads_level, landed_level, hands_over, missing_notices = _published_notices(look)
    specs = {job.get("id") or id_: job for id_, job, _ in files["jobs"]}
    sources = {job.get("id") or id_: source for id_, job, source in files["jobs"]}
    replaced = {str(job.get("supersedes")) for job in specs.values()}
    rows, wanted, unanswered = [], defaultdict(list), {}
    for job in [*asked["order"], *left]:
        read = asked["jobs"].get(job, {})
        # A job that waits for briefs needs nothing until it has a commit to run on. The queue view says the same.
        needs = read.get("needs") or [need for need in listed(specs[job], "needs") if isinstance(need, dict) and sources[job]]
        # Somebody has to allow it first, or a newer runner has to come. Nobody has looked at its prerequisites then.
        if "problems" not in read:
            state = "held"
        else:
            verdict = scheduling.decide({}, read["problems"], read.get("plan", {}).get("cannotRun", []), needs)[0]
            local_notice = _applicable_notice(local_jobs, job, specs[job], sources[job], runner_code)
            away_notice = _applicable_notice(away_jobs, job, specs[job], sources[job], runner_code)
            read_it = verdict == "queued" and any(n and n.get("state") not in ("invalid", "held")
                                                  for n in (local_notice, away_notice))
            if verdict in ("queued", "waiting") and read["level"] > reads_level and not read_it:
                verdict = "deferred" if hands_over and read["level"] <= landed_level else "held"
            elif local_notice is not None and (verdict == "queued" or (verdict == "waiting" and local_notice.get("state") in ("held", "invalid"))):
                verdict = local_notice.get("state", verdict)
            elif away_notice is not None and (verdict == "queued" or (verdict == "waiting" and away_notice.get("state") in ("held", "invalid"))):
                verdict = away_notice.get("state", verdict)
            elif job in look["refused"]:
                verdict = "held"
            state = verdict
        # The keeper checks the permit even if a runner would expedite a foreground resolution.
        permitted = not setup_permits.held(look["permits"], specs[job])
        rows.append({"id": job, "state": state, "needs": needs, "supersededBy": job in replaced, "permitted": permitted})
        # The queue view opens one request per key with the first answer. A later read only adds another consumer.
        for need in read.get("needs", ()):
            if "readiness" in need and unanswered.setdefault(need["readiness"], need["state"] == "waiting" and not need.get("resolvers")):
                wanted[need["readiness"]].append(rows[-1])
    unread = {row["id"] for row in rows if any(need.get("state") == "unread" for need in row["needs"])}
    if missing_notices:
        unread.add("runner-notices")
    asking = {row["id"] for some in wanted.values() for row in some} | set(look["meanwhile"]) | unread
    ready = [row["id"] for row in rows if row["state"] in ("queued", "deferred") and row["permitted"] and not row["supersededBy"] and row["id"] not in asking]
    for job, (status, at, asks) in look["finished"].items():
        rows.append({"id": job, "state": "finished", "result": {"status": status, "finishedAt": at, "attention": asks},
                     "purpose": specs.get(job, {}).get("purpose"), "workload": pipeline.workload_name(specs.get(job, {}))})
    settles = batch.collection_window_end({"jobs": rows, "drain": look["drain"], "collectionRequestedAt": look["asked"]}, now=datetime.fromisoformat(look["began"]))
    collect = look["uncommitted"] or look["toRelease"] or look["finished"] and (not look["automatic"] or not settles or look["stopped"])
    builds = [key for key, some in wanted.items() if any(row["permitted"] and not row["supersededBy"] for row in some)]
    found = {"collect": {*look["finished"], *look["uncommitted"], *look["toRelease"]} if collect else (), "runner": () if look["drain"] or look["storage"] else ready,
             "resolve": () if look["drain"] else builds, "unread": unread}
    return {action: sorted(names) for action, names in found.items() if names}


def keeper_saw(basis: dict) -> dict:
    """What a pass of the keeper saw, in the form of a pass of the runner that asks for nothing special."""
    look = basis["look"]
    return {**look, "began": look["at"], "running": [[job] for job in look["running"]],
            "jobs": {job: {"builds": heard} for job, heard in (look.get("builds") or {}).items() if heard},
            "ids": None, "minPriority": None, "rehearsal": None, "stagedAway": look["away"], "broken": [], "heard": None}


def keeper_wanted(row: dict) -> dict:
    """What the keeper wanted to do."""
    plan = row["basis"]["proposal"]
    return {**row["answer"]["others"], plan["action"]: plan.get("keys") or plan["jobs"]}
