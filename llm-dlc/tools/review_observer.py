"""Reopen accepted review pins from a writer scan, outside all writer locks.

Only the immutable accepted tree supplies evidence. The observer never asks the
publisher to prepare a review, run a job or confirm a delivery.
"""
import json
from pathlib import Path
import re
import subprocess

from factory.landing.commit_writer import full_sha, key, path_scope, review_aliases
from factory_events import Java, digest, fields, identity, job_events
from claim_events import JavaGroup
from project_evidence import JobOutput, load
from records import layout
import project_plan
import review_preparation
from factory.landing import writer_outputs
import writer_review_inputs
from factory.landing.writer_ledger import fact_document
from factory.base.places import scratch


def _require(ok):
    if not ok:
        raise ValueError("inconsistent accepted review")


def _pins(view, command, receipt):
    """Require the same per-case attestation for single and batched acceptance."""
    repo, aggregate, cause = view["repository"], view["aggregate"], view["cause"]
    case = aggregate.removeprefix("review/")
    path_scope([case, *view["files"]])
    _require(case.startswith("verification/projects/") and re.fullmatch("[0-9a-f]{64}", cause))
    _require(view["id"] == fact_document(repo, "ViewPublished", aggregate, cause, {})["id"]
             and command["id"] == key([repo, "PrepareReview", cause])
             and command["aggregate"] == aggregate and command["generation"] == view["generation"]
             and type(view["generation"]) is int and view["generation"] > 0)
    selected = command["payload"]
    _require(selected["digest"] == view["input"] and selected["registration"] == view["registration"]
             and selected["handler"] == view["handler"] and selected["receipts"] == sorted(view["receipts"]))
    member = "review/" + cause
    if receipt["submission"] == member:
        manifest = receipt["evidence"]["preparedManifest"]
    else:
        manifest = review_aliases(receipt["submission"], receipt["evidence"])[member]
    return dict(case=case, revision=full_sha(view["revision"]), generation=view["generation"],
                publicationSha256=key(view),
                registration=view["registration"], reviewSha256=view["files"]["review.json"],
                planSha256=selected["plan"], manifest=manifest)


def _inputs(authority, root, view, pins):
    case, rev = pins["case"], pins["revision"]
    base = root / case
    paths = [case + "/" + name for name in (*view["files"], "comparison.json", "plan.json", "plan-revisions",
                                              "routing.json", "routing-before.json", "routing-correction.json",
                                              "handoff.json")]
    receipts = {}
    for job in view["receipts"]:
        _require(re.fullmatch("[A-Za-z0-9][A-Za-z0-9._-]*", job))
        receipts[job] = [layout.result_rel(job, shape) + "/result.json" for shape in ("flat", "shards")]
        paths.extend(receipts[job])
    writer_outputs.materialize(authority, rev, paths, root)
    for name, sha in view["files"].items():
        _require(review_preparation.sha(base / name) == sha)
    pair = load(base / "comparison.json")
    plan = load(base / "plan.json")
    force = project_plan.in_force(base)
    _require(writer_review_inputs.registration(pair, Path(case), legacy=True)
             and pair["url"] == plan["url"] and pair.get("assessment") == plan.get("assessment")
             and plan["revisions"] == {"parent": pair["before"], "fix": pair["after"]}
             and review_preparation.sha(base / "comparison.json") == pins["registration"]
             and force["planSha256"] == pins["planSha256"])
    attestation = dict(schema="prepared-project-review/v1", inputSha256=view["input"],
                       assessment=pair.get("assessment"), planRevision=force["revision"],
                       **fields(pins, "case planSha256 registration"),
                       **fields(view, "files receipts handler changes"))
    _require(key(attestation) == pins["manifest"])
    report = load(base / "review.json")
    _require(report["schema"] == "project-pr-review/v1" and report["url"] == pair["url"]
             and report.get("assessment") == pair.get("assessment") and report["revisions"] == plan["revisions"]
             and report.get("planSha256", pins["planSha256"]) == pins["planSha256"])
    review_preparation.validate_members(base, report)
    for job, pin in view["receipts"].items():
        output = JobOutput(root, job)
        _require(digest(output.raw) == pin["receipt"] and output.receipt["sourceCommit"] == pin["source"]
                 and all(review_preparation.sha(root / path) == pin["receipt"] for path in receipts[job]
                         if (root / path).exists()))
        full_sha(pin["source"])
        _require(len(output.outputs) == len(output.receipt["outputs"]))
        for name, expected in pin["outputs"].items():
            _require(output.outputs[name]["sha256"] == expected)
            if name.startswith(case + "/runs/"):
                _require(view["files"][name[len(case) + 1:]] == expected)
        # The normal collector validator also checks the normalized spec and batch work.
        list(job_events.receipt_events(job, output.raw, root=root))
    for item in report.get("attempts", []):
        for field, source in (("receiptSha256", "sourceCommit"), ("collectorSha256", "source")):
            if item.get(field):
                pin = view["receipts"][item["job"]]
                _require(item[field] == pin["receipt"] and item[source] == pin["source"])
    return plan, report


def _java(authority, root, group, pins, plan, report):
    """Only adapters whose inputs can be resolved entirely inside this pinned view."""
    route = plan.get("route") or {}
    if route.get("kind") != "public-comparison":
        return [], "unsupported-route"
    if plan.get("retainedAttempt") or report.get("firstReceiptPublication"):
        return [], "retained-assessment"
    if report.get("state") != "reported":
        return [], "not-reported"
    base = root / pins["case"]
    paired = {c["paired"]["job"] for c in report["claims"] if c.get("paired")}
    assets = {"comparison.json"}
    selector = False
    # Some historical adapters reopen another Git revision or a target
    # in the running checkout. Keep those editions at the pin boundary.
    for attempt in report["attempts"]:
        if not attempt.get("receiptSha256"):
            continue
        job = attempt["job"]
        output = JobOutput(root, job)
        member = f'{pins["case"]}/runs/{job}/execution.json'
        if member in output.outputs:
            execution = json.loads(output.output(member))
            if (any(row["kind"] == "target" for row in execution["rows"])
                    or attempt.get("operationalStops") or (execution.get("roleAdmission") or {}).get("blocked")):
                return [], "requires-historical-inputs"
            if any(row["kind"] == "qualified-formal" for row in execution["rows"]):
                selector = True
            if job in paired:
                observations = json.loads(output.output(f'{pins["case"]}/runs/{job}/observations.json'))
                assets.update(observations["inputs"])
    if selector:
        lock = load(base / "handoff.json")["lock"]
        _require(lock.startswith("verification/setups/") and route.get("asset"))
        writer_outputs.materialize(authority, pins["revision"], path_scope([lock]), root)
        assets.update(("caller", "controls"))
    if asset := route.get("asset"):
        _require(asset.startswith(pins["case"] + "/"))
        members = [asset + "/" + name for name in path_scope(list(assets))]
        writer_outputs.materialize(authority, pins["revision"], members, root)
    case = Java(root, base)
    case.register(group)
    with review_preparation.reading(root, repository=authority.root):
        return case.collect(group, pinned_review=(base / "review.json").read_bytes()), None


def observe(authority, records, history):
    """Read an already mirrored writer scan. A failed edition cannot hide its neighbors."""
    report = dict(published=0, checked=0, java=0, skipped=0, added=0, gaps=[], skips=[])
    repository = authority.baseline()["repository"]
    source = "writer-review/" + repository
    prior = {row["key"]: row for row in history.read(sources=source)}
    # The publisher can write ViewPublished before the integration service
    # mirrors CommitLanded. Only join immutable identities in this same cut.
    commands, receipts, views = {}, {}, []
    for row in records:
        p = row["payload"]
        _require(p["repository"] == repository and row["id"] == p["id"] and row["kind"] == p["kind"])
        if p["kind"] == "PrepareReview":
            commands[p["command"]] = p
        if p["kind"] in ("CommitLanded", "SubmissionSatisfied"):
            target = p["submission"], p["after"]
            receipts[target] = p if target not in receipts else None
        if p["kind"] == "ViewPublished" and p.get("aggregate", "").startswith("review/"):
            views.append((p, commands.get(p.get("cause")), (p.get("submission"), p.get("revision")) not in receipts))
    for p, command, late in views:
        report["published"] += 1
        stage = "writer-pins"
        try:
            receipt = receipts[p["submission"], p["revision"]]
            _require(receipt and command)
            pins = _pins(p, command, receipt)
            landing = identity("writer/" + repository, receipt["id"])
            writer = identity("writer/" + repository, p["id"])
            if p["id"] in prior:
                marker = prior[p["id"]]
                _require(marker["version"] == 1 and marker["kind"] == "AcceptedReviewChecked"
                         and marker["inputs"][:1] == [writer]
                         and all(marker["data"][k] == v for k, v in pins.items()))
                data = marker["data"]
                skip = data["skip"]
                if "landing" in data:
                    _require(data["landing"] == landing and marker["inputs"][-1] == landing)
                _require(data["projection"] == ("pins-only" if skip else "java")
                         and data["judgmentCount"] == len(marker["inputs"]) - 1 - int("landing" in data)
                         and skip in (None, "unsupported-route", "retained-assessment", "not-reported",
                                      "requires-historical-inputs"))
            else:
                group = JavaGroup(history)
                stage = "accepted-files-and-receipts"
                with scratch("review-observer-") as folder:
                    plan, result = _inputs(authority, Path(folder), p, pins)
                    stage = "java-qualification"
                    judgments, skip = _java(authority, Path(folder), group, pins, plan, result)
                data = dict(**pins, projection="pins-only" if skip else "java", skip=skip,
                            receiptCount=len(p["receipts"]), judgmentCount=len(judgments))
                rechecks = sum(row["kind"] == "SelectorRechecked" for row in group.rows)
                if rechecks:
                    data["openSelectors"] = rechecks
                # Preserve an earlier marker shape when the publication
                # itself already cites its matching landing.
                if late:
                    data["landing"] = landing
                group.add(source, p["id"], "AcceptedReviewChecked", data, writer, *judgments, data.get("landing"))
                stage = "append"
                report["added"] += len(group.flush())
            if data.get("openSelectors"):
                report.setdefault("openSelectors", []).append(dict(event=p["id"], sides=data["openSelectors"]))
            report["checked"] += 1
            report["skipped" if skip else "java"] += 1
            if skip:
                report["skips"].append(dict(event=p["id"], reason=skip))
        except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, StopIteration,
                RuntimeError, subprocess.SubprocessError) as exc:
            report["gaps"].append(dict(event=p["id"], stage=stage, reason=type(exc).__name__))
    return report
