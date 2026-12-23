"""Reconstruct reviewed Java sides in memory from an admitted tree. No event appends."""
from collections import defaultdict
import json
from pathlib import Path
import re
import tempfile

import factory_events as factory


def _case(value):
    return (isinstance(value, str) and value.startswith("verification/projects/")
            and len(value.split("/")) >= 6 and all(
                re.fullmatch(r"[A-Za-z0-9_.-]+", part) and part not in (".", "..")
                for part in value.split("/")))


def project(spec):
    """Legacy workers published their case's runs directory without projectWork."""
    if "projectWork" in spec:
        return factory.fields(spec["projectWork"], "directory inputs") if isinstance(spec["projectWork"], dict) else None
    dirs = [p[:-5] for p in spec.get("outputs") or []
            if isinstance(p, str) and p.endswith("/runs") and _case(p[:-5])]
    if len(dirs) == 1:
        return dict(directory=dirs[0], legacy=True)


def _project(base, directory, pins):
    """Use exactly the same execution and side validation as import-java."""
    import evidence_projection
    case = factory.Java(base, base / directory)
    review = (base / directory / "review.json").read_bytes()
    case.read_review(review)
    for attempt in case.report["attempts"]:
        if attempt.get("receiptSha256"):
            expected = pins.get(attempt["job"])
            if not expected or (attempt["receiptSha256"], attempt.get("sourceCommit")) != (
                    expected["receipt"], expected["sourceCommit"]):
                raise ValueError("review requires different or unselected receipts")
    group = factory.Group(None)
    case.register(group)
    case.collect(group, pinned_review=review)
    rows = [dict(r, id=factory.identity(r["source"], r["key"])) for r in group.rows]
    gaps = []
    _, groups = factory.job_activity(rows, on_gap=gaps.append)
    if gaps:
        raise ValueError("incomplete Java evidence")
    results = [("readback", g["job"], r) for g in groups for r in g["results"]]
    executions = {r["id"]: r["data"] for r in rows if r["kind"] == "ExecutionRecorded"}
    registrations = defaultdict(set)
    for _, _, result in results:
        for output in result.get("outputs", []):
            registrations[output["execution"]].add(output["registration"])
    for chain in evidence_projection.reviews(results, [], {}):
        if not chain["judgments"]:
            continue
        execution = executions[chain["execution"]["event"]]
        pin = pins[chain["job"]]
        if (chain["receipt"] != pin["receipt"] or chain["sourceCommit"] != pin["sourceCommit"]
                or chain["case"] != directory or chain["planSha256"] != case.force["planSha256"]
                or execution["handoffSha256"] != case.handoff_pin
                or any(j["reviewSha256"] != case.review_pin for j in chain["judgments"])):
            raise ValueError("unbound Java readback")
        yield dict(job=chain["job"], case=directory, receipt=chain["receipt"], sourceCommit=chain["sourceCommit"],
                   planSha256=chain["planSha256"], handoffSha256=case.handoff_pin,
                   executionSha256=execution["executionSha256"], reviewSha256=case.review_pin,
                   registrations=len(registrations[chain["execution"]["event"]]),
                   judgments=[factory.fields(j, "claim side role status") for j in chain["judgments"]])


def _read(authority, line, base, directory, pins):
    from records import layout
    from factory.landing import writer_outputs
    paths = [directory + "/" + name for name in (
        "comparison.json", "plan.json", "handoff.json", "review.json", "plan-revisions",
        "routing.json", "routing-before.json", "routing-correction.json", "public/comparison.json")]
    for job in pins:
        prefix = directory + "/runs/" + job
        paths.append(prefix)
        for shape in ("flat", "shards"):
            result = layout.result_rel(job, shape)
            paths.extend(result + "/" + f for f in ("result.json", "outputs/" + prefix))
            paths.append(layout.job_rel(job, shape))
    writer_outputs.materialize(authority, line, paths, base)
    # A job with the same case name can be from a different registration.
    # Compare only inputs cited by this edition, never transfer its judgment to a sibling.
    review = json.loads((base / directory / "review.json").read_bytes())
    cited = {a["job"] for a in review["attempts"] if a.get("receiptSha256")}
    paths = [directory + "/" + name for name in ("comparison.json", "plan.json", "handoff.json")]
    legacy_inputs = {}
    for job in sorted(cited):
        pin = pins[job]
        if pin["legacy"]:
            commit = pin["sourceCommit"]
            if not isinstance(commit, str) or not re.fullmatch("[0-9a-f]{40}", commit):
                raise ValueError("invalid source commit")
            inputs = legacy_inputs.get(commit)
            if inputs is None:
                source = base / commit
                writer_outputs.materialize(authority, commit, paths, source)
                inputs = {p: factory.digest((source / p).read_bytes()) for p in paths}
                legacy_inputs[commit] = inputs
        else:
            inputs = pin["inputs"]
        for path in paths:
            if factory.digest((base / path).read_bytes()) != inputs[path]:
                raise ValueError("registration changed since execution")
    return list(_project(base, directory, pins))


def export(authority, line, work, native, streams, scratch):
    """Only read cases named by the selected jobs with matching collector observations."""
    native["javaReadback"] = []
    if not work:
        return
    import evidence_match
    chosen = evidence_match.reconcile(streams, native, lambda *_: None)
    matched = {r["job"]: r for r in chosen["results"] if r["state"] == "matched"}
    specs = {r["job"]: r["spec"] for r in native["jobs"]}
    groups = defaultdict(dict)
    for job, project in work.items():
        pin = matched.get(job)
        if pin and specs.get(job) == pin["spec"] and _case(project.get("directory")):
            groups[project["directory"]][job] = dict(pin, inputs=project.get("inputs", {}),
                                                     legacy=project.get("legacy") is True)
    for directory, pins in groups.items():
        try:
            with tempfile.TemporaryDirectory(prefix="brief-java-", dir=scratch) as folder:
                rows = _read(authority, line, Path(folder), directory, pins)
        except (OSError, KeyError, ValueError, TypeError, AttributeError, IndexError):
            # Missing, superseded and unsupported editions stay visibly incomplete.
            rows = []
        by_job = {row["job"]: row for row in rows}
        for job, pin in pins.items():
            item = by_job.get(job) or dict(job=job, case=directory, receipt=pin["receipt"],
                                           sourceCommit=pin["sourceCommit"], judgments=[])
            native["javaReadback"].append(dict(ref=factory.key(line, item), revision=line, **item))


def _judgment(item):
    if not isinstance(item, dict) or not all(isinstance(v, str) and v for v in item.values()):
        return False
    common = {"claim", "role", "status"}
    if item.get("role") == "pair":
        # The judgment cites both sides in order and has no single side.
        return item.keys() == common
    return (item.keys() == common | {"side"} and item["side"] in ("parent", "fix")
            and item["role"] in ("side", "caller", "admission"))


def _pin(row):
    fields = ("job", "receipt", "sourceCommit")
    if not isinstance(row, dict) or not all(isinstance(row.get(k), str) and row[k] for k in fields):
        raise ValueError("invalid Java readback")
    return tuple(row[k] for k in fields)


def validate(native):
    base_keys = {"ref", "revision", "job", "case", "receipt", "sourceCommit", "judgments"}
    hashes = {"planSha256", "handoffSha256", "executionSha256", "reviewSha256"}
    checked_keys = base_keys | hashes | {"registrations"}
    pins = {_pin(r) for r in native.get("results", ())}
    lines = {s["ref"] for s in native.get("sources", ()) if isinstance(s, dict)
             and isinstance(s.get("ref"), str) and s.get("status") == "admitted tree"}
    seen = set()
    for row in native["javaReadback"]:
        job, receipt, source = _pin(row)
        judgments = row.get("judgments")
        rev = row.get("revision")
        if (row.keys() != (checked_keys if judgments else base_keys) or not _case(row["case"])
                or not isinstance(rev, str) or rev not in lines or not re.fullmatch("[0-9a-f]{40}", rev)
                or not re.fullmatch("[0-9a-f]{64}", receipt) or not re.fullmatch("[0-9a-f]{40}", source)
                or (job, receipt, source) not in pins or job in seen or not isinstance(judgments, list)):
            raise ValueError("invalid Java readback")
        if judgments and (type(row["registrations"]) is not int or row["registrations"] <= 0
                          or not all(isinstance(row[k], str) and re.fullmatch("[0-9a-f]{64}", row[k]) for k in hashes)
                          or not all(_judgment(j) for j in judgments)):
            raise ValueError("invalid Java readback")
        item = {k: v for k, v in row.items() if k not in ("ref", "revision")}
        if row["ref"] != factory.key(rev, item):
            raise ValueError("invalid Java readback")
        seen.add(job)
