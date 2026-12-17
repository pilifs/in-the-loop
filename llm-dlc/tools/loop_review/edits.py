"""Round-trip an offline reviewer's selected exceptions through the same policy engine."""
import json

from . import digest, encode, engine

SCHEMA = "factory-time-exceptions/v1"
INDEXED = "factory-time-exceptions/v2"
GENERALIZE = "factory-time-purpose-exceptions/v1"
COUNTS = ("preserved", "intended", "unexpected", "unknown", "open", "crossings", "crossingPasses", "violations")


def identity(report):
    return dict(schema=SCHEMA, historySha256=report["historySha256"], parentReportSha256=digest(encode(report)))


def decode(raw, pin):
    if pin is not None and digest(raw) != pin:
        raise ValueError("exception proposal differs from supplied pin")
    doc = json.loads(raw)
    if type(doc) is not dict:
        raise ValueError("expected an exception proposal")
    if doc.get("schema") == INDEXED:
        if (set(doc) != {"schema", "index", "keepJobs", "preview"} or raw != encode(doc) + b"\n"
                or type(doc["preview"]) is not dict or "root" not in doc["preview"]
                or type(doc["keepJobs"]) is not list or not all(type(key) is str for key in doc["keepJobs"])
                or doc["keepJobs"] != sorted(set(doc["keepJobs"]))):
            raise ValueError("expected a canonical indexed exception proposal")
    return doc


def additions(doc, policy):
    """Only changes to a strict superset of the parent's named exceptions can compose."""
    old, new = set(policy["keepJobs"]), set(doc["keepJobs"])
    if not old < new:
        raise ValueError("each proposal must add exceptions and retain inherited jobs")
    return new - old


def read(path, parent, *, package=None, publisher=None, pin=None):
    doc = decode(path.read_bytes(), pin)
    if doc.get("schema") == INDEXED:
        from . import selection
        if package is None or not publisher:
            raise ValueError("an indexed proposal needs the signed package and --publisher")
        selection.check_parent(package, parent, doc["index"], publisher)
        policy = dict(parent["policy"], keepJobs=doc["keepJobs"])
        engine.check_policy(policy, {row["id"] for row in parent["rows"]})
        changed = {r["id"] for r in parent["rows"] if r["outcome"] in ("intended", "unexpected")}
        if not additions(doc, parent["policy"]) <= changed:
            raise ValueError("indexed exceptions can only add changed jobs")
        return policy, doc["preview"]
    if "root" in doc["preview"]:
        raise ValueError("a decision root needs an indexed proposal")
    expected = identity(parent)
    if doc.get("schema") == GENERALIZE:
        policy = by_purpose(parent)
        if (set(doc) != {*expected, "keep", "preview"}
                or encode({k: v for k, v in doc.items() if k != "preview"}) != encode(
                    dict(expected, schema=GENERALIZE, keep=policy["keep"]))):
            raise ValueError("purpose proposal differs from the named exceptions or parent review")
        return policy, doc["preview"]
    if set(doc) != {*expected, "keep", "keepJobs", "preview"} or any(
            doc[k] != value for k, value in expected.items()):
        raise ValueError("exception proposal belongs to another review")
    policy = {**parent["policy"], "keep": doc["keep"], "keepJobs": doc["keepJobs"]}
    engine.check_policy(policy, {row["id"] for row in parent["rows"]})
    if any(not set(parent["policy"][k]) <= set(policy[k]) for k in ("keep", "keepJobs")):
        raise ValueError("a proposal cannot discard inherited exceptions")
    return policy, doc["preview"]


def counts(report):
    counts = {key: report["summary"][key] for key in COUNTS}
    if "inbox" in report:
        counts["inboxChanges"] = report["inbox"]["changed"]
    return counts


def check(report, preview):
    if "root" in preview:
        from . import selection
        full = dict(counts(report), inboxOpen=report["inbox"]["open"], root=selection.Index(report).root)
        if encode(full) != encode(preview):
            raise ValueError("proposed decisions or totals differ from full replay")
        return
    if encode(counts(report)) != encode(preview):
        raise ValueError("the proposed counts do not match replay")


def alternatives(report):
    """Compute the only other decision a row can have when adding exceptions.

    Every job is independent here. Browser previews just select among results
    of the Python rules. The reader reruns the combined proposal on import.
    """
    keep = dict(report["policy"], keep=list(engine.PURPOSES))
    changes = {}
    for row in report["rows"]:
        if row["outcome"] not in ("intended", "unexpected"):
            continue
        fact = row["evidence"]
        alt = engine.compare(fact, keep, engine.baseline(fact))
        if "delivery" in row:
            from . import delivery
            alt["delivery"] = dict(row["delivery"], **delivery.compare(alt, row["delivery"]))
        changes[row["id"]] = {k: v for k, v in alt.items() if v != row.get(k)}
    return changes


def by_purpose(parent):
    """Replace every occurrence-specific exception with its recorded purpose, preserving intent."""
    policy = parent["policy"]
    if not policy["keepJobs"]:
        raise ValueError("select a review with named job exceptions")
    jobs = {r["id"]: r for r in parent["rows"]}
    keep = set(policy["keep"])
    for key in policy["keepJobs"]:
        if jobs[key]["outcome"] == "unknown":
            raise ValueError(f"cannot generalize an unassessed exception for {key}")
        keep.add(jobs[key]["purpose"])
    return dict(policy, keep=sorted(keep), keepJobs=[])


def offer(report, alternatives, binding):
    """Show the cost of extending the named exceptions using the same choices as the browser."""
    if not report["policy"]["keepJobs"]:
        return None
    from . import implementation
    conflict = implementation.conflicts(report)
    try:
        policy = by_purpose(report)
    except ValueError as exc:
        return dict(conflict=conflict, reason=str(exc))
    counts = {k: report["summary"][k] for k in COUNTS}
    if "inbox" in report:
        counts["inboxChanges"] = report["inbox"]["changed"]
    restored = 0
    for row in report["rows"]:
        if row["purpose"] not in policy["keep"] or row["id"] not in alternatives:
            continue
        # Adding a purpose can only return changed, assessed rows to the
        # original decision. The CLI checks the preview by full replay.
        alt = dict(row, **alternatives[row["id"]])
        restored += alt["outcome"] == "preserved"
        counts[row["outcome"]] -= 1
        counts[alt["outcome"]] += 1
        for sign, choice in ((-1, row), (1, alt)):
            counts["open"] += sign * choice["open"]
            if any(s["crossed"] for s in choice["steps"]):
                counts["crossings"] += sign
                counts["crossingPasses"] += sign * (row["evidence"]["status"] == "passed")
            if choice.get("delivery", {}).get("changed"):
                counts["inboxChanges"] += sign
    return dict(conflict=conflict, restored=restored,
                proposal=dict(binding, schema=GENERALIZE, keep=policy["keep"], preview=counts))
