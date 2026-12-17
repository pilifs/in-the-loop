"""Derive a less restrictive plan and bind its explanation to the reviewer's original intent."""
from . import capacity, digest, encode


def check_context(context, report):
    """Do not mix an observation from one import with another import's gate."""
    if (report.get("schema") != "factory-capacity-review/v1"
            or report["historySha256"] != context["historySha256"] or report["revision"] != context["revision"]
            or report["summary"]["requireSource"] is not context["requireSource"]
            or report["summary"].get("sourceGaps") != context.get("sourceGaps")):
        raise ValueError("capacity report belongs to a different review")


FIELDS = (("workers", "workers", 1), ("cpus", "cpus", 1), ("memoryBytes", "memoryGiB", capacity.GiB))


def pressures(rows, ties, scope):
    """Scalar reference, with the first occurrence winning ties in each dimension."""
    protected = {r["id"]: r for r in rows if r["basis"] and r["purpose"] not in scope}
    if not protected:
        return []
    # A protected member might have arrived last in its second. Include
    # all known simultaneous starts in that case, regardless of purpose.
    observations = [(k, r["required"], []) for k, r in protected.items()]
    for group in ties:
        member = next((k for k in group["members"] if k in protected), None)
        if member:
            observations.append((member, group["required"], group["members"]))
    maxima = []
    for resource in capacity.GATES:
        key, demand, together = max(observations, key=lambda row: row[1][resource])
        maxima.append(dict(resource=resource, id=key, required=demand, together=together))
    return maxima


def relax(policy, peaks):
    """Express the observed thresholds in the original policy units and number types."""
    import math

    proposal, reasons = policy.copy(), []
    for (resource, field, scale), witness in zip(FIELDS, peaks, strict=True):
        value = witness["required"][resource]
        if policy[field] is None or policy[field] * scale >= value:
            continue
        proposal[field] = value if resource == "workers" else value / scale
        # At large byte counts the nearest binary64 GiB can round down.
        if proposal[field] * scale < value:
            proposal[field] = math.nextafter(proposal[field], math.inf)
        reasons.append(witness)
    return proposal, reasons


def offer(context, parent, *, replay=None, derive=None):
    check_context(context, parent)
    if context.get("sourceGaps") or "subsetSha256" in parent:
        return None
    policy = parent["policy"]
    scope = set(policy["allow"])
    if not scope or "all" in scope or parent["summary"]["violations"]:
        return None
    # The compiled adapter can apply the whole-rate correction that
    # predates this check. Reproduce the parent with its own reader.
    original = capacity.compare(context, policy) if replay is None else replay(policy)
    if encode(original) != encode(parent):
        raise ValueError("capacity parent differs from replay")
    if derive is None:
        peaks = pressures(parent["rows"], context["ties"], scope)
        if not peaks:
            return None
        proposal, reasons = relax(policy, peaks)
    else:
        proposal, reasons = derive(policy)
    if not reasons:
        return None
    result = capacity.compare(context, proposal) if replay is None else replay(proposal)
    s = result["summary"]
    if s["unexpected"] or s["extraUnexpected"] or s["violations"]:
        raise ValueError("relaxed ceilings still conflict outside the intended purposes")
    # No job names need to travel back. The reader derives the exact same
    # witnesses from its own input and compares them under the explanation pin.
    receipt = dict(schema="factory-capacity-fork/v1", historySha256=parent["historySha256"],
                   parentReportSha256=digest(encode(parent)), reportSha256=digest(encode(result)),
                   explanationSha256=digest(encode(reasons)), policy=proposal, requireSource=s["requireSource"],
                   preview={k: s[k] for k in ("minimum", "minimumPasses", "changed", "unexpected",
                                             "extraUnexpected", "preserved", "unknown")})
    return dict(report=result, receipt=receipt, reasons=reasons)


def check(offer, raw):
    if not offer or raw != encode(offer["receipt"]) + b"\n":
        raise ValueError("fork differs from the original review, derived ceilings, evidence or preview")


def coverage(report):
    """Separate the absence of an identified surprise from support for every protected admission."""
    scope = set(report["policy"]["allow"])
    outside = [r for r in report["rows"] if "all" not in scope and r["purpose"] not in scope]
    gaps = [r["id"] for r in outside if r["outcome"] == "unknown"]
    preserved = sum(r["outcome"] == "preserved" for r in outside)
    result = dict(total=len(outside), preserved=preserved, unknown=len(gaps), firstUnknown=gaps[0] if gaps else None,
                  ok=preserved == len(outside) and not report["summary"]["violations"])
    if report["summary"].get("sourceGaps") or "subsetSha256" in report:
        result.update(ok=False, sourceGaps=report["summary"].get("sourceGaps"))
    return result
