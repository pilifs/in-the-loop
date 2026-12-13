"""Per-position work and aggregate barriers for a revision-bound proof brief."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
import tempfile

import brief_batch as batch
import project_evidence
import project_environment
import project_pr
from queue_settings import Problem


def worker_row(folder, phase, plan):
    return folder / "rows" / str(plan["position"]) / plan["inputKey"] / phase


def submission_guard(root, owner, path, raw, manifest):
    folder, roster = batch.reopen(root, owner["commission"])
    gen = batch.generation(folder)
    stage = owner["phase"]
    upstream = gen if stage == "setup" else batch.receipt(folder, "setup")
    if not upstream or upstream["seal"] != owner["input"] or stage not in ("setup", "domain"):
        raise Problem("the submitted job no longer belongs to the admitted phase input")
    digest = batch.sha(raw)
    plan = next((r for r in gen["positions"] if r["kind"] == "work" and path.resolve() ==
                 (worker_row(folder, stage, r) / "manifests" / (digest + ".json")).resolve()), None)
    if not plan:
        raise Problem(f"use brief_queue.py batch submit {owner['entry']} {stage} POSITION {path} to bind the job to its case")
    if stage == "domain" and upstream["positions"][plan["position"] - 1]["state"] != "ready":
        raise Problem("the submitted job's position was withheld")
    history = events(folder, stage, plan)
    if history and history[-1]["event"]["state"] in ("ready", "reviewed", "withheld"):
        raise Problem("a position with a recorded first disposition cannot submit another job")
    if stage == "setup" and not any(r["event"].get("requestSha256") == digest for r in history):
        raise Problem("the submitted setup manifest lacks its bounded request")
    case = str(project_pr.folder(batch.pair_for(plan)))
    for job in [manifest["template"], *(r["override"] for r in manifest["rows"] if "labels" in r.get("override", {}))]:
        labels = job.get("labels", {})
        for name, wanted in (("proof-line", case), ("proof-producer", owner["run"]),
                             ("proof-generation", plan["inputKey"]), ("proof-family", roster["family"])):
            if labels.get(name) != [wanted]:
                raise Problem(f"the submitted manifest's {name} differs from the phase owner")


def events(folder, phase, plan):
    records, previous = [], None
    paths = sorted(worker_row(folder, phase, plan).glob("[0-9]*.json"))
    for sequence, path in enumerate(paths, 1):
        row = batch.document(path)
        if (path.name != f"{sequence:08}.json" or row["previous"] != previous or row["position"] != plan["position"]
                or row["revision"] != folder.name or row["planSha256"] != plan["planSha256"] or
                row["seal"] != batch.sha(batch.encoded({k: v for k, v in row.items() if k != "seal"}))):
            raise Problem(f"position {plan['position']} has a broken {phase} history")
        records.append(row)
        previous = row["seal"]
    return records


def time_used(history, now):
    first = next((r for r in history if r["event"]["state"] == "attempt"), None)
    return (datetime.fromisoformat(now) - datetime.fromisoformat(first["at"])).total_seconds() if first else 0


def verified_setup(root, plan, reference, view):
    directory = project_pr.folder(batch.pair_for(plan))
    if not isinstance(reference, dict) or reference.get("path") != str(directory / "handoff.json"):
        raise Problem("setup must reference this case's original handoff")
    handoff = batch.evidence(root, reference)
    pair = batch.document(root / directory / "comparison.json")
    if (str(directory / "handoff.json") != reference["path"] or
            any(pair.get(k) != v for k, v in batch.pair_for(plan).items()) or
            pair.get("routingSha256") and pair["routingSha256"] != plan.get("routingSha256") or
            handoff.get("revisions") != plan["revisions"] or handoff.get("url") != plan["url"]):
        raise Problem("setup belongs to another comparison or assessment")
    current = project_evidence.handoff(root, pair, view())
    if handoff != current:
        raise Problem("the setup handoff differs from its current roles, input lock or original job receipts")
    if reason := project_evidence.refusal(current):
        raise Problem(reason)
    if current.get("tasks") and pair.get("routingSha256"):
        admission = project_environment.admission(root, pair, project_evidence.registered_plan(root / directory, pair), current)
        if not admission["eligible"]:
            raise Problem(f"setup withheld every registered role: {admission['blocked']}")
    return current


def verified_review(root, plan, reference, view):
    import review_preparation
    published = batch.review_at(root, plan, reference)
    directory = project_pr.folder(batch.pair_for(plan))
    pair = batch.document(root / directory / "comparison.json")
    with tempfile.TemporaryDirectory(prefix="batch-review-") as temporary:
        work = Path(temporary)
        frozen = review_preparation.freeze(root, pair, view(), work / "inputs")
        collected, _ = review_preparation.prepare(frozen, work / "candidate", repository=root)
        if collected != published:
            raise Problem("the per-case collector did not reproduce the published review")


def collector():
    cached = None

    def read():
        nonlocal cached
        if cached is None:
            cached = project_evidence.job_setup.queue_view()
        return cached
    return read


def record(root, folder, plan, phase, event, *, by, now, view, after=None):
    if phase not in ("setup", "domain") or plan["kind"] != "work":
        raise Problem("only an assigned setup or domain position takes work records")
    past = events(folder, phase, plan)
    state = event.get("state")
    if past and past[-1]["event"] == event:
        return past[-1]
    if (past[-1]["seal"] if past else None) != after:
        raise Problem("the position changed: name the latest row seal with --after")
    prior = past[-1]["event"] if past else {}
    if prior.get("state") in ("ready", "reviewed", "withheld"):
        raise Problem("the position has a first disposition: link a materially changed request through an amendment")
    if state == "withheld":
        for field in ("route", "firstBlocker", "owner", "retryWhen"):
            batch.text_field(event, field)
    elif phase == "setup" and state == "attempt":
        limits = plan["limits"]
        route = batch.text_field(event, "route")
        fingerprint = batch.text_field(event, "requestSha256")
        if not batch.HEX.fullmatch(fingerprint):
            raise Problem("a setup attempt needs the digest of the prepared request")
        source = event.get("sources")
        cents = event.get("reservedCents")
        attempts = [r for r in past if r["event"]["state"] == "attempt"]
        if not isinstance(source, list) or not set(source) <= set(limits["sources"]):
            raise Problem("the setup request exceeds the position's source allowance")
        if type(cents) is not int or cents < 0 or sum(r["event"]["reservedCents"] for r in attempts) + cents > limits["cents"]:
            raise Problem("the setup request exceeds the position's spend allowance")
        if len(attempts) >= limits["attempts"] or any(r["event"]["requestSha256"] == fingerprint for r in attempts):
            raise Problem(f"the attempt allowance or unchanged setup request prevents another start for {route}")
        if time_used(past, now) >= limits["seconds"]:
            raise Problem("the setup time allowance is exhausted")
    elif state == "waiting":
        if not event.get("jobs") or not all(isinstance(i, str) and i for i in event["jobs"]):
            raise Problem("record the submitted runner job IDs")
        if phase == "setup" and not any(r["event"]["state"] == "attempt" for r in past):
            raise Problem("record the bounded setup attempt before submitting its jobs")
    elif state == "ready" and phase == "setup":
        verified_setup(root, plan, event.get("handoff"), view)
    elif state == "reviewed" and phase == "domain":
        verified_review(root, plan, event.get("review"), view)
    else:
        raise Problem(f"unsupported {phase} row state {state}")
    waited = {job for r in past for job in r["event"].get("jobs", [])}
    expired = (phase == "setup" and state == "withheld" and event.get("allowance") == "time"
               and time_used(past, now) >= plan["limits"]["seconds"] and waited <= set(event.get("retiredJobs", [])))
    if waited and state in ("ready", "reviewed", "withheld") and not expired:
        indexed = {r["id"]: r for r in view()["jobs"]}
        if any(indexed.get(i, {}).get("state") in (None, "waiting", "deferred", "queued", "running", "finished")
               for i in waited):
            raise Problem("a required job still awaits its result or disposition")
    row = {"revision": folder.name, "position": plan["position"], "planSha256": plan["planSha256"],
           "previous": after, "by": by, "at": now, "event": event}
    row["seal"] = batch.sha(batch.encoded(row))
    batch.put(worker_row(folder, phase, plan) / f"{len(past) + 1:08}.json", batch.encoded(row))
    return row


def expired_jobs(root, folder, generation, now, run, jobs):
    retired, written = set(), []
    for plan in generation["positions"]:
        if plan["kind"] != "work":
            continue
        past = events(folder, "setup", plan)
        if not past:
            continue
        last = past[-1]["event"]
        if last["state"] in ("withheld", "ready"):
            retired.update(last.get("retiredJobs", []))
        elif time_used(past, now) >= plan["limits"]["seconds"]:
            assigned = sorted({job for r in past for job in r["event"].get("jobs", [])})
            row = {"state": "withheld", "allowance": "time", "retiredJobs": assigned, "owner": run,
                   "route": next(r["event"]["route"] for r in past if r["event"]["state"] == "attempt"),
                   "firstBlocker": f"setup exceeded its {plan['limits']['seconds']}-second allowance",
                   "retryWhen": "a changed request or time allowance is authorized for this position"}
            record(root, folder, plan, "setup", row, by="watcher", now=now, view=None, after=past[-1]["seal"])
            written.append(str(worker_row(folder, "setup", plan).relative_to(root)))
            retired.update(assigned)
    if retired:
        jobs = {**jobs, "outstanding": [j for j in jobs.get("outstanding", []) if j not in retired],
                "returnedSince": [j for j in jobs.get("returnedSince", []) if j not in retired],
                "stuck": [j for j in jobs.get("stuck", []) if j.split(" ", 1)[0] not in retired]}
    return jobs, written


def current(folder, phase, plan):
    history = events(folder, phase, plan)
    if history:
        return history[-1]
    if phase == "setup" and (prior := batch.predecessor(folder)):
        handoff = batch.receipt(prior, "setup")
        previous = current(prior, phase, plan) if handoff else None
        if previous and previous["event"]["state"] in ("ready", "withheld") and any(
                row.get("rowSeal") == previous["seal"] for row in handoff["positions"]):
            return previous
    return None


def rows(root, folder, generation, phase, *, view, check=True):
    setup = batch.receipt(folder, "setup") if phase == "domain" else None
    if phase == "domain" and (not setup or setup["input"] != generation["seal"]):
        raise Problem("domain awaits the setup handoff for this generation")
    result = []
    for plan in generation["positions"]:
        pos = plan["position"]
        basis = {"position": pos, "url": plan["url"], "assessment": plan["assessment"], "planSha256": plan["planSha256"]}
        if phase == "domain" and setup["positions"][pos - 1]["state"] != "ready":
            outcome = setup["positions"][pos - 1]
        elif plan["kind"] == "prior":
            if check:
                batch.review_at(root, plan, plan["review"])
            outcome = {"state": "prior", "review": plan["review"]}
        elif plan["kind"] == "withheld":
            outcome = {"state": "withheld", "firstBlocker": plan["reason"], "owner": plan["owner"], "retryWhen": plan["retryWhen"]}
        elif last := current(folder, phase, plan):
            outcome = {**last["event"], "rowSeal": last["seal"]}
            if check and outcome["state"] == "ready":
                verified_setup(root, plan, outcome["handoff"], view)
            if check and outcome["state"] == "reviewed":
                verified_review(root, plan, outcome["review"], view)
        elif phase == "setup" and plan.get("setup"):
            try:
                if check:
                    verified_setup(root, plan, plan["setup"], view)
                outcome = {"state": "ready" if check else "reuse requested", "handoff": plan["setup"], "reused": True}
            except (Problem, OSError, ValueError, KeyError, project_evidence.job_setup.Problem) as exc:
                outcome = {"state": "pending", "firstBlocker": str(exc)}
        elif phase == "setup" and plan.get("sourceDecision") == "scope" and not plan.get("prerequisites") and not check:
            outcome = {"state": "source disposition requested"}
        elif phase == "setup" and plan.get("sourceDecision") == "scope" and not plan.get("prerequisites"):
            try:
                directory = root / project_pr.folder(batch.pair_for(plan))
                pair = batch.document(directory / "comparison.json")
                if pair.get("routingSha256") != plan["routingSha256"]:
                    raise Problem("the source-only route differs from the pinned comparison")
                handoff = project_evidence.project_routing.source_handoff(directory, pair)
                outcome = {"state": "ready", "reason": "verified source-only disposition",
                           "setupRequired": False, "sourceHandoffSha256": batch.sha(batch.encoded(handoff))}
            except (Problem, OSError, ValueError, KeyError) as exc:
                outcome = {"state": "pending", "firstBlocker": str(exc)}
        else:
            outcome = {"state": "pending"}
        result.append({**basis, **outcome})
    return result


def barrier(positions, phase, all_ready=False):
    pending = [r["position"] for r in positions if r["state"] in ("pending", "attempt", "waiting")]
    held = [r["position"] for r in positions if r["state"] == "withheld"]
    ready = [r["position"] for r in positions if r["state"] == "ready"]
    blocked = bool(held and (all_ready or any(r.get("shared") for r in positions if r["state"] == "withheld")))
    state = ("waiting on jobs" if pending and any(r["state"] == "waiting" for r in positions) else "pending" if pending
             else "blocked" if blocked and phase == "setup" else "complete with withheld cases" if held else "complete")
    return {"state": state, "pending": pending, "withheld": held, "ready": ready, "total": len(positions)}


def seal(root, folder, roster, generation, phase, *, view, now, owner):
    positions = rows(root, folder, generation, phase, view=view)
    progress = barrier(positions, phase, roster["allReady"])
    if progress["pending"]:
        raise Problem(f"{phase} awaits positions {progress['pending']}")
    upstream = generation["seal"] if phase == "setup" else batch.receipt(folder, "setup")["seal"]
    old = batch.receipt(folder, phase)
    if old and old["input"] == upstream and old["positions"] == positions:
        return old
    return batch.append(folder, phase, {"input": upstream, "rosterSha256": roster["rosterSha256"], "by": owner,
                                       "at": now, "positions": positions, **progress})
