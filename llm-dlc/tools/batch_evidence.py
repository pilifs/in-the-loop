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


def events(folder, phase, plan):
    return [batch.document(path) for path in sorted(worker_row(folder, phase, plan).glob("[0-9]*.json"))]


def verified_setup(root, plan, reference, view):
    directory = project_pr.folder(batch.pair_for(plan))
    if not isinstance(reference, dict) or reference.get("path") != str(directory / "handoff.json"):
        raise Problem("setup must reference this case's original handoff")
    handoff = batch.evidence(root, reference)
    pair = batch.document(root / directory / "comparison.json")
    if (str(directory / "handoff.json") != reference["path"] or
            any(pair.get(k) != v for k, v in batch.pair_for(plan).items()) or
            pair.get("routingSha256") != plan.get("routingSha256") or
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
        if attempts and (datetime.fromisoformat(now) - datetime.fromisoformat(attempts[0]["at"])).total_seconds() >= limits["seconds"]:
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
    if waited and state in ("ready", "reviewed", "withheld"):
        indexed = {r["id"]: r for r in view()["jobs"]}
        if any(indexed.get(i, {}).get("state") in (None, "waiting", "deferred", "queued", "running", "finished")
               for i in waited):
            raise Problem("a required job still awaits its result or disposition")
    row = {"revision": folder.name, "position": plan["position"], "planSha256": plan["planSha256"],
           "previous": after, "by": by, "at": now, "event": event}
    row["seal"] = batch.sha(batch.encoded(row))
    batch.put(worker_row(folder, phase, plan) / f"{len(past) + 1:08}.json", batch.encoded(row))
    return row


def current(folder, phase, plan):
    previous = None
    last = None
    for last in events(folder, phase, plan):
        if (last["previous"] != previous or last["position"] != plan["position"] or last["revision"] != folder.name
                or last["planSha256"] != plan["planSha256"] or last["seal"] != batch.sha(batch.encoded(
                    {k: v for k, v in last.items() if k != "seal"}))):
            raise Problem(f"position {plan['position']} has a broken {phase} history")
        previous = last["seal"]
    if last is None and phase == "setup" and (prior := batch.predecessor(folder)):
        handoff = batch.receipt(prior, "setup")
        previous = current(prior, phase, plan) if handoff else None
        if previous and previous["event"]["state"] in ("ready", "withheld") and any(
                row.get("rowSeal") == previous["seal"] for row in handoff["positions"]):
            return previous
    return last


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
