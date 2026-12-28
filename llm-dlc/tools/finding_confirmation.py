"""Interpret qualified proof evidence independently of its prediction and of register membership.

The factory's confirmation trigger is independent of the viewer's label. Only an explicit decision can
support public impact. This module reads the supplied tree and never mutates a review.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import posixpath
import re

import held_results
import review_findings


# Public issue routes in the December 9 viewer at 4e07bdb48ec3. This is evidence
# of a past URL only. Never use it to resurrect a missing or withdrawn record.
PUBLIC_HISTORY = frozenset({
    "RC-06f827b619", "RC-f422f19834", "RC-7b7aa07c58", "RC-90e7f11e8c",
    "RC-ec0cc6d6f6", "RC-f640fc9808", "RC-9dafe4c4e9", "RC-7c2907a2fd",
})
DECISIONS = "verification/review-candidates.json"
RC = re.compile(r"RC-[a-f0-9]{10}")
SIDES = ("parent", "fix")
ROOTS = ("verification/", "examples/", "jobs/", "llm-dlc/loops/")


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False,
                                     separators=(",", ":")).encode()).hexdigest()


def polarity(claim):
    """Select the confirmation required by the recorded fix answer, independently of its display label."""
    return _polarity(claim, read_outcome=True)


def _polarity(claim, *, read_outcome):
    sides = claim.get("sides")
    row = sides.get("fix") if isinstance(sides, dict) else None
    if not isinstance(row, dict):
        return "other"
    answer = review_findings.recorded_conclusion(row) if read_outcome else row.get("conclusion")
    conclusion = str(answer or "").strip()
    if conclusion in {"unexpected difference", "refuted", "refuted by original JVM", "violation"} or (
            str(row.get("kind") or "").strip() == "qualified counterexample"):
        return "contradicted"
    if str(claim.get("role") or "").lower() == "remaining defect" and conclusion in (
            "matched", "matched on every replayed input", "observed only"):
        return "matched-defect"
    return "other"


UNSAFE = re.compile(r"[\x00-\x1f\x7f\\?#%:]")  # `factory now` asks this of 11,000 paths, so not character by character


def resolve_receipt(owner_review_path: str, reference: str) -> str:
    if not isinstance(reference, str) or not reference or UNSAFE.search(reference):
        raise ValueError("invalid evidence reference")
    base = posixpath.dirname(owner_review_path)
    resolved = posixpath.normpath(reference if reference.startswith(ROOTS) else posixpath.join(base, reference))
    if not resolved.startswith(ROOTS) or resolved in (DECISIONS, "verification/review-candidates.md") or "/." in "/" + resolved:
        raise ValueError("evidence outside public scope")
    return resolved


def resolved_receipts(row):
    paths = {}
    for side in SIDES:
        ref = (row.get("evidence") or {}).get(side)
        paths[side] = resolve_receipt(row["review"], ref) if ref else None
    return paths


def checked_path(path):
    if not isinstance(path, str) or not path.startswith(ROOTS) or resolve_receipt("", path) != path:
        raise ValueError("expected a public repository-relative evidence file")
    return path


def references(root: Path) -> set[str]:
    """Files whose content is bound by active decisions, for both pinned readers."""
    path = root / DECISIONS
    if not path.is_file():
        return set()
    return {checked_path(p) for d in json.loads(path.read_bytes())["decisions"].values()
            if isinstance(d, dict) for a in (d.get("assessments") or [])[-1:]
            for p in a["binding"]["files"]}


def file_digest(root, name, *, cache=None):
    checked = checked_path(name)
    if cache is not None:
        digests = cache.setdefault("digests", {})
        if checked in digests:
            return digests[checked]
    p = root / checked
    if not p.is_file() or p.resolve() != root.resolve() / checked:
        value = None
    else:
        with p.open("rb") as stream:
            value = hashlib.file_digest(stream, "sha256").hexdigest()
    if cache is not None:
        cache["digests"][checked] = value
    return value


def identity(d):
    if "source" not in d:
        if not RC.fullmatch(str(d.get("id"))):
            raise ValueError("expected an RC id or a typed proof source")
        return d["id"]
    src = d["source"]
    if ("id" in d or not isinstance(src, dict) or set(src) != {"path", "revision", "claim"}
            or not re.fullmatch("[a-f0-9]{40}", str(src["revision"])) or not isinstance(src["claim"], str)
            or not src["claim"].strip()):
        raise ValueError("a proof source requires a path, full revision and claim")
    checked_path(src["path"])
    return "proof-" + digest(src)


def _review(root, path, cache):
    reviews = cache.setdefault("reviews", {}) if cache is not None else {}
    if path not in reviews:
        reviews[path] = json.loads((root / checked_path(path)).read_bytes())
    return reviews[path]


def evidence(root, row, proposal, *, cache=None):
    """Bind actual inputs, independent of how long the collector ran or when it copied them."""
    files = {checked_path(p) for p in proposal.get("inputs", [])}
    for check in proposal.get("checks", []):
        ref = check["evidence"]
        if not ref.startswith("https://"):
            files.add(checked_path(ref.split("#", 1)[0]))
    if "source" in proposal:
        files.add(proposal["source"]["path"])
        subject = {"source": proposal["source"]}
    else:
        if not row:
            raise ValueError("unknown candidate " + proposal["id"])
        files.update(filter(None, resolved_receipts(row).values()))
        path = checked_path(row["review"])
        plan = posixpath.join(posixpath.dirname(path), "plan.json")
        if (root / plan).is_file():
            files.add(plan)
        review = _review(root, path, cache)
        claim = next((c for c in review.get("claims", []) if isinstance(c, dict) and c.get("id") == row.get("claim")), {})
        subject = {k: row.get(k) for k in ("id", "revisions", "url", "pullRequest", "assessment", "review",
                                           "claim", "kind", "statement", "question", "domain", "role", "expected",
                                           "polarity", "triggerReason", "triggerReview", "standing", "observedSha256",
                                           "conclusions", "supersededBy")}
        subject["claimSha256"] = digest(claim)
        if claim.get("control"):
            control = next((c for c in review.get("claims", []) if isinstance(c, dict) and c.get("id") == claim["control"]), None)
            side = ((control or {}).get("sides") or {}).get("fix")
            side = side if isinstance(side, dict) else {}
            subject["controlHeld"] = bool(control and review_findings.standing(side) == "held"
                                          and polarity(control) != "contradicted")
            if side.get("receipt"):
                files.add(resolve_receipt(path, side["receipt"]))
        subject["controls"] = digest([c for c in review.get("claims", []) if isinstance(c, dict) and (
                                       review_findings.role(c) == "control" or c.get("id") == claim.get("control"))])
        subject["deployment"] = digest({k: review.get(k) for k in (
            "setup", "originalDeployment", "freshBuilds", "environmentAdmission", "planSha256", "routing")})
        subject["receipts"] = resolved_receipts(row)
        subject["original"] = (row.get("earlierReviews") or [path])[0]
    subject["files"] = {name: file_digest(root, name, cache=cache) for name in sorted(files)}
    return subject


def matches_recorded(root, row, binding, revision, *, cache=None):
    """Check a saved assessment against today's inputs. Never used to admit a new proposal."""
    expected = revision["evidenceSha256"]
    saved = revision["binding"]
    if binding == saved:
        return digest(binding) == expected
    reason = binding.get("polarity")
    if (not row or revision["proposal"].get("review") != "reviewed" or saved.get("polarity") != "other"
            or reason not in ("matched-defect", "contradicted") or binding["triggerReason"] != reason
            or binding["triggerReview"] != binding["review"] or saved.get("claimSha256") != binding["claimSha256"]):
        return False

    def claim_at(path):
        claims = _review(root, path, cache)["claims"]
        claim, = [c for c in claims if c.get("id") == binding["claim"]]
        return claim

    # Reconstruct the old reader's three derived fields. An earlier review
    # could supply the trigger when this review had no recognized answer.
    try:
        claim = claim_at(binding["review"])
        if (digest(claim) != binding["claimSha256"] or "conclusion" in claim["sides"]["fix"]
                or _polarity(claim, read_outcome=False) != "other" or _polarity(claim, read_outcome=True) != reason):
            return False
        prior = dict(binding, polarity="other", triggerReview=None, triggerReason=None)
        for path in reversed(row["earlierReviews"]):
            previous = _polarity(claim_at(path), read_outcome=False)
            if previous != "other":
                prior.update(triggerReview=path, triggerReason=previous)
                break
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return False
    return prior == saved and digest(prior) == expected


def attach(root, row, *, cache=None):
    """A VF citation, a historical classification and a current review are independent facts."""
    old = row.get("decision") or {}
    history = old.get("assessments", [])
    if not history:
        return
    latest = history[-1]
    d = latest["proposal"]
    if identity(d) != row["id"]:
        raise ValueError("assessment is attached to a different candidate")
    row["confirmation"] = d
    row["choice"] = (old.get("choices") or [{}])[-1].get("choice", "pending")
    binding = evidence(root, row, d, cache=cache)
    row["needsReview"] = (not matches_recorded(root, row, binding, latest, cache=cache) or
                          any(v is None for v in binding["files"].values()))
    if row["needsReview"]:
        row["stale"] = True


def legacy_positive(row):
    return (row.get("current") is True and row.get("state") == "registered"
            and not row.get("stale") and not row.get("confirmation")
            and (row.get("decision") or {}).get("classification") in ("regression", "left-in-place"))


def status(d, *, stale=False):
    if d.get("withdrawn"):
        return "withdrawn"
    if stale or d["review"] != "reviewed":
        return "unresolved"
    # A harmless difference is explained. Archiving a breach must not waive its evidence checks in inputs_for.
    harmless = d["interpretation"] == "ambiguous" and d["impact"] == "not-demonstrated" and d["action"] == "archive"
    if d["interpretation"] in ("intended", "claim-error", "artefact", "out-of-domain") or harmless:
        return "explained"
    if d["origin"] == "proposal-only":
        return "proposal"
    if d["interpretation"] == "ambiguous" and d["impact"] == "demonstrated":
        return "question"
    if d["interpretation"] != "breach":
        return "unresolved"
    if d["upstream"] == "verified-fixed" and not d.get("affectedTargets"):
        return "fixed"
    if d["surface"] == "internal":
        return "internal"
    return "external" if d["impact"] == "demonstrated" else "unresolved"


def as_text(value):
    return value if isinstance(value, str) or value is None else json.dumps(value, ensure_ascii=False, sort_keys=True)


def share_report_links(rows):
    """Carry exact upstream matches across visible witnesses, never a member's verdict or consent."""
    by_id = {r["id"]: r for r in rows}
    for row in rows:
        row.pop("reportLinks", None)
        d = row.get("confirmation")
        if not d or not d["public"] or not d.get("members"):
            continue
        issues, fixes = [], []
        for ident in d["members"]:
            other = by_id.get(ident, {})
            member = other.get("confirmation") or {}
            if (not member.get("public") or member.get("withdrawn") or member.get("primary") != d["primary"]
                    or set(member.get("members", [])) != set(d["members"])):
                break
            issues.extend(member["issues"])
            issues.extend(c["issue"] for c in other["decision"].get("choices", []) if c.get("issue"))
            fixes.extend(member["fixes"])
        else:
            row["reportLinks"] = {"issues": list(dict.fromkeys(issues)), "fixes": list(dict.fromkeys(fixes))}


def assessment(row):
    """Only public, explicitly selected fields. Working notes and draft text have no path here."""
    d = row.get("confirmation")
    if not d or not d["public"] or d.get("withdrawn"):
        return None
    stale = row.get("needsReview", False)
    history = []
    for old in row["decision"]["assessments"]:
        prop = old["proposal"]
        if prop.get("withdrawn"):
            history.clear()
        elif prop.get("public"):
            history.append({"at": prop["date"], "summary": prop["summary"]})
    public = {k: d[k] for k in ("title", "summary", "scope", "lastTested", "review", "interpretation",
                                "surface", "impact", "origin", "upstream", "action", "obligation", "control",
                                "issues", "fixes")}
    filed = [c["issue"] for c in row["decision"].get("choices", []) if c.get("issue")]
    if filed:
        public["issues"] = list(dict.fromkeys(public["issues"] + filed))
        if d["upstream"] in ("no-match", "unchecked", "unavailable"):
            public["upstream"] = "tracked"
    shared = row.get("reportLinks")
    if shared and (shared["issues"] or shared["fixes"]):
        public.update(shared, action="link-only")
        if public["upstream"] in ("no-match", "unchecked", "unavailable"):
            public["upstream"] = "tracked" if shared["issues"] else "unchecked"
    if row["choice"] != "pending" or filed:
        public["action"] = "link-only" if filed else "hold"
    if stale:
        public.update(review="needs-review", action="hold", summary="Evidence changed. The earlier decision needs review.")
    # The reviewed material is in the binding. A replacement claim must not
    # put new expectations, receipt links or role text into a historical page.
    approved = row["decision"]["assessments"][-1]["binding"] if stale else row
    expected = {} if stale else row.get("expected") or {}
    return dict(public, version=1, status=status(d, stale=stale), at=d["date"], history=history,
                choice=row["choice"], primary=d.get("primary", row["id"]), members=d.get("members", [row["id"]]),
                checks=[{k: check[k] for k in ("target", "result", "detail")} for check in d["checks"]],
                receipts=dict.fromkeys(SIDES) if stale else resolved_receipts(row),
                role=approved.get("role") or approved["kind"],
                expected={k: as_text(expected.get(k)) for k in SIDES},
                polarity=approved.get("triggerReason") or approved["polarity"])


def coverage(rows):
    """Unique candidate coverage and actionable groups have different denominators."""
    from collections import Counter
    eligible = [r for r in rows if r["triggered"]]
    progress, outcomes = Counter(), Counter()
    groups = set()
    for row in eligible:
        d = row.get("confirmation")
        if not d:
            progress["pending"] += 1
            continue
        state = "needs-review" if row["needsReview"] else d["review"]
        progress[state] += 1
        outcome = status(d, stale=row["needsReview"])
        outcomes[outcome] += 1
        if outcome == "external":
            groups.add(d.get("primary", row["id"]))
    return {"eligible": len(eligible), "excluded": len(rows) - len(eligible), "progress": dict(progress),
            "outcomes": dict(outcomes), "externalGroups": len(groups), "externalWitnesses": outcomes["external"],
            "legacyPending": sum(legacy_positive(r) for r in rows)}


def inputs_for(root, row, proposal, *, cache=None):
    bound = evidence(root, row, proposal, cache=cache)
    missing = [p for p, value in bound["files"].items() if value is None]
    # A missing receipt must never keep a withdrawn record public. Its absence
    # is part of the binding and will be compared again by the writer.
    if missing and not proposal.get("withdrawn"):
        raise ValueError("missing evidence: " + ", ".join(missing))
    if row:
        if row["pullRequest"] != "landed" and proposal["origin"] != "proposal-only":
            raise ValueError("unmerged evidence must be labelled proposal-only")
        if status(proposal) in {"external", "internal", "fixed", "question"}:
            recorded = {c["evidence"].split("#", 1)[0] for c in proposal["checks"] if c["result"] == "reproduced"}
            if (not bound.get("controlHeld", True) or "fix" not in row.get("observed", {}) or bound["receipts"]["fix"] not in recorded
                    or (row.get("role") or "").lower() == "control"):
                raise ValueError("a positive assessment requires this claim's observed fix-side receipt and a valid control")
            if row.get("supersededBy") and row["supersededBy"]["review"] not in proposal.get("inputs", []):
                raise ValueError("account for the superseding assessment")
    return bound


def handoff(review, case="CASE"):
    """An advisory handoff, never a precondition of proof publication."""
    if review.get("state") != "reported":
        return {}
    triggers = []
    for claim in review.get("claims") or []:
        if not isinstance(claim, dict) or not isinstance(claim.get("sides"), dict):
            continue
        if (not claim.get("id") or not isinstance(claim["sides"].get("fix"), dict)
                or not review.get("url") or not isinstance(review.get("revisions"), dict)):
            continue
        reason = polarity(claim)
        if reason == "other":
            continue
        kind = review_findings.REMAINING if review_findings.role(claim) == "remaining defect" else review_findings.UNPREDICTED
        triggers.append({"id": review_findings.candidate_id(review, kind, claim["id"]), "trigger": reason})
    return {"investigations": triggers, "first": held_results.ASK,
            "next": f"python3 factory result judge {case}"} if triggers else {}
