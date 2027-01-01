"""What a job requested and what reached the runner, from immutable collector records."""
import hashlib
import json
import re

from itl_events import event, identity


def _job(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", value):
        raise ValueError("invalid input job")
    return value


def _hex(value, length=64):
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{%d}" % length, value):
        raise ValueError("invalid input digest")
    return value


def selected(spec):
    """Copy only result identities, excluding any private staged review."""
    requested = spec.get("resultInputs", [])
    if not isinstance(requested, list) or not all(isinstance(p, dict) for p in requested):
        raise ValueError("invalid result input list")
    pins = [dict(job=_job(p.get("job")), canonicalCommit=_hex(p.get("canonicalCommit"), 40),
                 receiptSha256=_hex(p.get("receiptSha256"))) for p in requested]
    if len({p["job"] for p in pins}) != len(pins):
        raise ValueError("ambiguous result input")
    return {"resultInputs": pins} if pins else {}


def _bundles(rows):
    for row in rows:
        job = (row.get("resolvedBy") or {}).get("job")
        yield dict(key=_hex(row["key"]), bundleDigest=_hex(row["bundleDigest"]),
                   job=_job(job) if job is not None else None)


def observations(receipt, pin):
    """Add facts beside the original JobCollected. Never change its identity or inputs."""
    job = receipt["id"]
    spec = receipt["job"]["spec"]
    source = "collector/" + job
    result = identity(source, pin)
    preparation = (receipt.get("runnerRoles") or {}).get("preparation") or {}
    selection = selected(spec)
    exported = preparation.get("resultInputsExported")
    if exported is not None and (exported is not True or not selection):
        raise ValueError("invalid result export acknowledgment")
    bundles = list(_bundles(receipt.get("readiness") or []))
    if "inputs" in preparation:
        prepared = list(_bundles(preparation["inputs"]))
        if "readiness" in receipt and bundles != prepared:
            raise ValueError("runner and collector readiness inputs disagree")
        bundles = prepared
    if bundles and [b["key"] for b in bundles] != [n["readiness"] for n in spec["needs"] if "readiness" in n]:
        raise ValueError("prepared bundles differ from requested operations")
    if selection or bundles:
        yield event(source, pin + "/inputs", "JobInputsRecorded",
                    dict(job=job, receiptSha256=pin, readiness=bundles, resultInputsExported=exported, **selection),
                    inputs=[result])

    if spec.get("workload") != "resolution":
        return
    rows = (receipt.get("conclusion") or {}).get("readiness") or []
    if not rows:
        return
    if [r["key"] for r in rows] != spec["labels"]["readiness"]:
        raise ValueError("resolution differs from requested operations")
    outputs = {o["path"]: o.get("sha256") for o in receipt["outputs"]}
    if len(outputs) != len(receipt["outputs"]):
        raise ValueError("ambiguous readiness outputs")
    operations = []
    for row in rows:
        verdict = row["verdict"]
        if verdict not in ("ready", "withheld", "none"):
            raise ValueError("unknown readiness verdict")
        key = _hex(row["key"])
        digest = row.get("bundleDigest")
        operation = dict(key=key, verdict=verdict, bundleDigest=_hex(digest) if digest else None)
        if verdict == "none":
            # A collector can retain the step's own receipt even when the
            # workload reader saw no receipt in the runner's store.
            if output := outputs.get(_path(key)):
                operation["outputSha256"] = _hex(output)
        operations.append(operation)
    yield event(source, pin + "/resolution", "ReadinessReported",
                dict(job=job, receiptSha256=pin, operations=operations), inputs=[result])


def _path(key):
    return f"verification/readiness/receipts/{key}.json"


def checked_outputs(report, output):
    """Check the step output against its collector during import or after collection."""
    data, source = report["data"], report["source"]
    for operation in data["operations"]:
        if "outputSha256" not in operation:
            continue
        key = operation["key"]
        raw = output.output(_path(key))
        record = json.loads(raw)
        if (hashlib.sha256(raw).hexdigest() != operation["outputSha256"]
                or record["schema"] != "itl-readiness-receipt/v1" or record["key"] != key):
            raise ValueError("readiness output differs from the collected operation")
        resolver = (record.get("resolvedBy") or {}).get("job")
        if record["state"] == "ready" and resolver in (None, data["job"]):
            yield event(source, report["key"] + "/" + key, "ReadinessReceiptChecked",
                        dict(job=data["job"], receiptSha256=data["receiptSha256"], key=key,
                             outputSha256=operation["outputSha256"], bundleDigest=_hex(record["bundle"]["digest"])),
                        inputs=[identity(source, report["key"])])


KINDS = {"JobInputsRecorded", "ReadinessReported", "ReadinessReceiptChecked"}


def connect(groups, observations):
    """Index a whole cut before following pins. A later import can fill a gap."""
    results = {(g["job"], r["receipt"]): r for g in groups for r in g["results"]}
    ready, operations = {}, {}
    for row in observations:
        data = row["data"]
        job, pin = data["job"], data["receiptSha256"]
        source = "collector/" + job
        result = results[job, pin]
        kind = row["kind"]
        parent = result["event"]
        key = pin + ("/inputs" if kind == "JobInputsRecorded" else "/resolution")
        if kind == "ReadinessReceiptChecked":
            parent = identity(source, key)
            key += "/" + data["key"]
        if (row["source"] != source or row["key"] != key or row["id"] != identity(source, key) or row["inputs"] != [parent]
                or result["event"] != identity(source, pin)):
            raise ValueError("job input evidence belongs to another result")
        if kind == "JobInputsRecorded":
            result.update(inputEvent=row["id"], readiness=[dict(b, matches=[]) for b in data["readiness"]],
                          resultInputs=[dict(p) for p in data.get("resultInputs", [])],
                          resultInputsExported=data["resultInputsExported"])
            continue
        if kind == "ReadinessReported":
            result.update(resolutionEvent=row["id"], resolutions=[dict(o) for o in data["operations"]])
            for operation in result["resolutions"]:
                operations[row["id"], operation["key"]] = operation
                if operation["verdict"] == "ready" and operation["bundleDigest"]:
                    ready.setdefault((job, operation["key"], operation["bundleDigest"]), []).append((result, row["id"]))
        else:
            operation = operations[parent, data["key"]]
            if operation["verdict"] != "none" or operation["outputSha256"] != data["outputSha256"]:
                raise ValueError("readiness output has no matching collector pin")
            operation["output"] = dict(event=row["id"], bundleDigest=data["bundleDigest"])
            ready.setdefault((job, data["key"], data["bundleDigest"]), []).append((result, row["id"]))

    for group in groups:
        for request in group["requests"]:
            for pin in request.get("requestedResultInputs", []):
                pin["result"] = results.get((pin["job"], pin["receiptSha256"]), {}).get("event")
        for result in group["results"]:
            for pin in result.get("resultInputs", []):
                upstream = results.get((pin["job"], pin["receiptSha256"]))
                pin["result"] = upstream["event"] if upstream else None
                if upstream:
                    upstream.setdefault("consumers", []).append(dict(job=group["job"], result=result["event"],
                        canonicalCommit=pin["canonicalCommit"], exported=result["resultInputsExported"]))
            for bundle in result.get("readiness", []):
                # A resolver job, operation and bundle identify the prepared
                # bytes. More than one resolver receipt may attest to them.
                for upstream, evidence in ready.get((bundle["job"], bundle["key"], bundle["bundleDigest"]), []):
                    bundle["matches"].append(dict(result=upstream["event"], evidence=evidence))
                    upstream.setdefault("consumers", []).append(dict(job=group["job"], result=result["event"],
                        key=bundle["key"], bundleDigest=bundle["bundleDigest"]))
