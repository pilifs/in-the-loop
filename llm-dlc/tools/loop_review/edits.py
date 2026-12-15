"""Round-trip an offline reviewer's selected exceptions through the same policy engine."""
import json

from . import digest, encode, engine

SCHEMA = "factory-time-exceptions/v1"
COUNTS = ("preserved", "intended", "unexpected", "unknown", "open", "crossings", "crossingPasses", "violations")


def identity(report):
    return dict(schema=SCHEMA, historySha256=report["historySha256"], parentReportSha256=digest(encode(report)))


def read(path, parent):
    doc = json.loads(path.read_bytes())
    expected = identity(parent)
    if set(doc) != {*expected, "keep", "keepJobs", "preview"} or any(
            doc[k] != value for k, value in expected.items()):
        raise ValueError("exception proposal belongs to another review")
    policy = {**parent["policy"], "keep": doc["keep"], "keepJobs": doc["keepJobs"]}
    engine.check_policy(policy, {row["id"] for row in parent["rows"]})
    if any(not set(parent["policy"][k]) <= set(policy[k]) for k in ("keep", "keepJobs")):
        raise ValueError("a proposal cannot discard inherited exceptions")
    return policy, doc["preview"]


def check(report, preview):
    counts = {key: report["summary"][key] for key in COUNTS}
    if "inbox" in report:
        counts["inboxChanges"] = report["inbox"]["changed"]
    if encode(counts) != encode(preview):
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
