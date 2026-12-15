"""Decide what a pinned candidate may disclose, independently of its proof verdict."""

from dataclasses import dataclass, field
import re


@dataclass
class Inputs:
    """Save dependencies even when a link is missing or a session is withheld."""

    paths: set[str] = field(default_factory=set)
    sessions: set[str] = field(default_factory=set)
    owners: dict[str, str] = field(default_factory=dict)
    suppressed: set[str] = field(default_factory=set)


def legacy_positive(row):
    """A historical classification pending evidence review. It contributes no confirmation."""
    return (row["publicStatus"] == "registered" and row["current"] is True
            and row["classification"] in {"regression", "left-in-place"}
            and "assessment" not in row)


def section(row):
    if row.get("kind") == "question":
        return "Maintainer questions"
    if row.get("shape") == "not-observed":
        return "Not observed"
    if row.get("needsReview", row.get("stale")):
        return "Stale classifications"
    if row.get("entry") is not None:
        return "Linked to VF-065"
    if row.get("state") == "classified":
        return "Classified candidates"
    if row.get("shape") in ("changed", "merge-only"):
        return "Regression candidates"
    return "Other open candidates"


def public_status(row):
    if row.get("needsReview", row.get("stale")):
        return "stale"
    if row.get("shape") == "not-observed":
        return "not-observed"
    if row.get("kind") == "question" or row.get("confirmation") is not None:
        # An older viewer must never turn either one into a confirmed defect by
        # treating a register citation as a current, accepted classification.
        return "classified" if row.get("decision") or row.get("confirmation") else "candidate"
    return {"to-classify": "candidate", "classified": "classified", "registered": "registered",
            "not-observed": "not-observed"}.get(row.get("state"), "unknown")


def authorized(row):
    record = row.get("confirmation")
    return record is None or (isinstance(record, dict) and record.get("public") is True
                              and not record.get("withdrawn"))


def receipt_links(row, notes):
    from finding_confirmation import resolve_receipt

    links = {"parent": None, "fix": None}
    for side in links:
        if ref := (row.get("evidence") or {}).get(side):
            try:
                links[side] = resolve_receipt(row["review"], ref)
            except ValueError:
                notes.append(f"{row['id']}: omitted invalid {side} evidence")
    return links


def verified_session(session):
    return (session and session.get("archiveState") == "available"
            and bool(session.get("publicUrl")))


def public_assessment(row, links, visible, inputs, session_lookup):
    """Bound public fields only. Never infer who discovered a result from a classification."""
    from finding_confirmation import assessment

    projected = assessment(row)
    if not projected:
        return None
    result = dict(projected, receipts=links)
    hidden_member = result["primary"] not in visible or not set(result["members"]) <= visible
    missing_receipt = any(row.get("evidence", {}).get(side) and not links.get(side) for side in ("parent", "fix"))
    if hidden_member or missing_receipt:
        result.update(status="unresolved", review="needs-review", action="hold",
                      summary="Evidence changed. The earlier decision needs review.")
    # Missing evidence affects one witness. Keep membership consistent for the
    # other witnesses unless an alias itself is no longer public.
    if hidden_member:
        result.update(primary=row["id"], members=[row["id"]])
    for role in ("discoverySession", "confirmationSession"):
        sid = row["confirmation"].get(role)
        if isinstance(sid, str) and re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", sid):
            inputs.sessions.add(sid)
            if session_lookup and verified_session(session_lookup(sid)):
                result[role] = sid
    return result


def regular_paths(git, paths):
    """Restrict the join to public blobs. A directory or symlink cannot provide evidence."""
    from finding_confirmation import checked_path

    paths = sorted({checked_path(p) for p in paths})
    return set(git.regular_paths(paths) if hasattr(git, "regular_paths") else git.read_many(paths))
