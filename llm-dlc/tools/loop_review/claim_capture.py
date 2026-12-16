"""Resolve qualified questions to collected execution and setup receipts at one local commit."""
import json
import re

from . import ROOT, capture, claim_origins, digest, encode
from .claims import EVIDENCE, REUSE

OBSERVATIONS = re.compile(r"runs/([A-Za-z0-9][A-Za-z0-9_.+-]{0,159})/observations\.json")


class Gap(Exception):
    """The publisher's link needs a different source or a format we do not check."""


def _single(values, **fields):
    found = [r for r in values if all(r.get(k) == v for k, v in fields.items())]
    if len(found) != 1:
        raise ValueError(f"missing or ambiguous evidence for {fields}")
    return found[0]


def _inputs(case, question, *, evidence_class="finite original JVM"):
    if question["verdict"] == "open":
        raise Gap("Original question still open")
    if question.get("evidenceClass") != evidence_class:
        raise Gap(f"Outside {evidence_class} observations")
    sides = question["sides"]
    if set(sides) != {"parent", "fix"}:
        raise Gap("Missing one revision")
    path = sides["parent"].get("receipt")
    match = OBSERVATIONS.fullmatch(path or "")
    if not match or sides["fix"].get("receipt") != path:
        raise Gap("No common observation file from one job")
    return match[1], [f"{case}/{name}" for name in (
        "plan.json", "handoff.json", f"runs/{match[1]}/execution.json", path)]


def _link(case, review, q, records, collectors, *, follow=False, evidence_class="finite original JVM"):
    job, paths = _inputs(case, q, evidence_class=evidence_class)
    attempt = _single(review["attempts"], job=job)
    if not follow and attempt.get("retainedFrom"):
        raise Gap("Evidence retained from another assessment")
    if not follow and attempt.get("reusedObservations"):
        raise Gap("Measurements reused from another job")
    if job not in collectors or not all(p in records for p in paths):
        raise Gap("Missing worker output or source record")
    if (attempt["status"] != "passed" or not collectors[job]["fulfilled"]
            or attempt.get("state") not in ("collected", "recorded-elsewhere")):
        raise Gap("Missing fulfilled collector receipt")
    if attempt["sourceCommit"] != collectors[job]["source"]:
        raise ValueError(f"conflicting attempt source for {job}")
    (plan_sha, plan), (hand_sha, hand), (exec_sha, run), (obs_sha, obs) = [records[p] for p in paths]
    origin = measured = None
    if follow:
        origin = claim_origins.registration(case, review, plan, job, attempt)
        if claim_origins.paths(origin, case, job, attempt) - records.keys():
            raise Gap("Original measurement or registration unavailable")
        if origin:
            claim_origins.verify_registration(origin, records, job, plan, hand_sha, exec_sha, obs_sha)
        elif attempt.get("retainedFrom"):
            raise Gap("Original registration unavailable")
    for name in paths[2:]:
        path = origin["case"] + name[len(case):] if origin else name
        outputs = collectors[job]["outputs"]
        if path not in outputs:
            raise Gap("Collector did not inventory both outputs for this assessment")
        if records[path][0] != outputs[path]:
            raise ValueError(f"collected output digest mismatch at {path}")
    if (review["schema"], plan["schema"], hand["schema"], run["schema"], obs["schema"]) != (
            "project-pr-review/v1", "project-review-plan/v1", "project-setup-handoff/v1",
            "project-execution/v1", "public-observations/v1"):
        raise Gap("Unsupported project record format")
    if run.get("measurement", {}).get("reused") or attempt.get("reusedObservations"):
        if not follow or origin or not attempt.get("reusedObservations"):
            raise Gap("Measurements reused from another job")
        link = attempt["reusedObservations"]
        if link["from"] != link["measuredBy"]:
            raise Gap("Multiple earlier measurements in a chain")
        earlier = _single(review["attempts"][:review["attempts"].index(attempt)], job=link["from"])
        if earlier["job"] not in collectors:
            raise Gap("Original measurement job unavailable")
        measured = claim_origins.measurement(case, job, earlier, records, collectors)
        if (link["key"] != measured["key"] or link["records"] != run["measurement"]["records"]):
            raise ValueError(f"reused measurement differs from review at {case}")
    if (run["job"] != job or run["observations"] != "observations.json"
            or any(doc[k] != review[k] for k in ("url", "revisions") for doc in (plan, hand, run))
            or plan_sha != review["planSha256"] or hand_sha != run["handoffSha256"]
            or run["planSha256"] != (origin["planSha256"] if origin else plan_sha)):
        raise ValueError(f"execution differs from registered inputs at {case}")
    tasks = hand["tasks"]
    if not tasks or any(t["jobStatus"] != "passed" for t in tasks):
        raise Gap("No complete setup handoff")
    deployment, sides = _observations(case, plan, run, obs, q)
    return dict(job=job, receiptSha256=attempt["receiptSha256"], revisions=review["revisions"],
                planSha256=plan_sha, handoffSha256=hand_sha, observationsSha256=obs_sha, executionSha256=exec_sha,
                **({"registration": origin} if origin else {}), **({"measured": measured} if measured else {}),
                deployment=deployment, expected=q["expected"], sides=sides,
                tasks=[dict(job=t["job"], task=t["task"], receiptSha256=t["jobReceiptSha256"]) for t in tasks])


def _observations(case, plan, run, obs, q):
    claim = _single(plan["claims"], id=q["id"])
    if any(encode(claim.get(k)) != encode(q.get(k)) for k in ("statement", "expected", "control")):
        raise ValueError(f"question differs from plan at {case}")
    deployments = obs["deployments"]
    deployment = claim.get("deployment")
    if not deployment:
        if len(deployments) != 1:
            raise Gap("Ambiguous deployment")
        deployment = next(iter(deployments))
    sides = {}
    for side in ("parent", "fix"):
        reported = q["sides"][side]
        executed = _single(run["rows"], claim=q["id"], side=side)
        observation = _single(deployments[deployment]["observations"], id=q["id"], side=side)
        if not encode(executed["outcome"]) == encode(reported["observed"]) == encode(observation["outcome"]):
            raise ValueError(f"observation differs for {q['id']} on {side} at {case}")
        if {"matched": "matched", "refuted": "unexpected difference"}.get(observation["prediction"]) != reported["outcome"]:
            raise ValueError(f"reported outcome differs from measured prediction for {q['id']} at {case}")
        sides[side] = dict(outcome=reported["outcome"], observed=reported["observed"])
    return deployment, sides


def _read(tree, paths):
    blobs = tree.read_many(sorted(paths))
    if blobs.keys() != set(paths):
        raise ValueError("incomplete project history")
    return {p: (digest(raw), json.loads(raw)) for p, raw in blobs.items()}


def collect(tree, collectors, *, follow=False):
    paths = set(tree.list_paths("verification/projects"))
    cases = sorted(p.removesuffix("/review.json") for p in paths if p.endswith("/review.json"))
    if not cases:
        raise ValueError("no project reviews at this revision")
    inventory, rows = [], []
    for i in range(0, len(cases), 16):
        batch = cases[i:i+16]
        reviews = _read(tree, [f"{case}/review.json" for case in batch])
        wanted = set()
        for case in batch:
            sha, review = reviews[f"{case}/review.json"]
            questions = review.get("qualifiedQuestions", [])
            inventory.append(dict(case=case, sha256=sha, ids=[q["id"] for q in questions]))
            for q in questions:
                try:
                    wanted.update(_inputs(case, q)[1])
                except Gap:
                    pass
        records = _read(tree, wanted & paths)
        if follow:
            extra = set()
            for case in batch:
                plan_path = f"{case}/plan.json"
                if plan_path not in records:
                    continue
                _, review = reviews[f"{case}/review.json"]
                for attempt in review["attempts"]:
                    job = attempt["job"]
                    if f"{case}/runs/{job}/execution.json" in records:
                        origin = claim_origins.registration(case, review, records[plan_path][1], job, attempt)
                        extra.update(claim_origins.paths(origin, case, job, attempt))
            records.update(_read(tree, extra & paths))
        for case in batch:
            sha, review = reviews[f"{case}/review.json"]
            for q in review.get("qualifiedQuestions", []):
                row = dict(case=case, reviewSha256=sha, id=q["id"], verdict=q["verdict"], statement=q["statement"],
                           evidenceClass=q.get("evidenceClass"), gap=None)
                try:
                    row.update(_link(case, review, q, records, collectors, follow=follow))
                except Gap as exc:
                    row["gap"] = str(exc)
                rows.append(row)
    return dict(inventory=inventory, rows=rows)


def inputs(tree, *, follow=False, extra=None, audit=None):
    """Read the reconciled time and project inputs together, including any assembly links."""
    collectors = {}

    names = ("/execution.json", "/observations.json") + (("/runtime.json",) if follow else ())

    def observe(job, result):
        if extra:
            extra(job, result)
        if not result:
            return
        outputs = {}
        for item in result.get("outputs") or ():
            path = item["path"]
            if path.startswith("verification/projects/") and path.endswith(names):
                if path in outputs:
                    raise ValueError(f"ambiguous output at {path}")
                outputs[path] = item["sha256"]
        if outputs:
            collectors[job["id"]] = dict(outputs=outputs, source=result["sourceCommit"],
                                         fulfilled=(result.get("fulfillment") or {}).get("state") == "fulfilled")

    return capture.capture(tree, observe=observe, audit=audit), collectors


def at(revision, history_sha, *, follow=False):
    tree = capture.LocalTree(ROOT, revision)
    history, collectors = inputs(tree, follow=follow)
    if digest(encode(history)) != history_sha:
        raise ValueError("time history differs from the project evidence revision")
    return dict(schema=REUSE if follow else EVIDENCE, revision=revision, historySha256=history_sha,
                **collect(tree, collectors, follow=follow))
