"""When a review can be requested. Recognizes canonical project registrations and their caller files at an immutable revision."""

from __future__ import annotations

import json
from pathlib import Path

from factory.base.refs import WriterError, path_scope
import project_pr


REGISTRATIONS = {"project-pr-comparison/v1", "project-release-comparison/v1", "stream-release-comparison/v1"}
SUPPORT = {"public", "first-registration"}


def entries(authority, revision, paths, *, limit=150):
    """Only exact names. In particular a vanished file is different from a failed Git invocation."""
    names = path_scope(list(paths))
    for start in range(0, len(names), limit):
        page = names[start:start + limit]
        raw = authority.call("--literal-pathspecs", "ls-tree", "-z", revision, "--", *page)
        for line in filter(None, raw.split(b"\0")):
            meta, name = line.split(b"\t", 1)
            mode, kind, oid = meta.split()
            path = name.decode()
            if path in page:
                yield path, (mode, kind, oid.decode())


def registration(pair, case, *, legacy=False):
    if (not isinstance(pair, dict) or ("before" in pair) != ("after" in pair)
            or not isinstance(pair.get("schema", ""), str)):
        return False
    if pair.get("schema") not in REGISTRATIONS:
        # Older registrations without a schema still carry their project entry and exact folder.
        if not (legacy and "schema" not in pair and pair.get("entry")):
            return False
    try:
        return project_pr.folder(pair) == case
    except (AttributeError, KeyError, TypeError, ValueError):
        return False


def linked_assessment(directory):
    """The named caller layout read by project_observations.attach."""
    directory = Path(directory)
    if directory.parent.name != "callers" or directory.parent.parent.parent.name != "assessments":
        return None
    try:
        project_pr.assessment_key(directory.name)
        project_pr.assessment_key(directory.parent.parent.name)
    except project_pr.Problem:
        return None
    return directory.parent.parent


def classify(authority, revision, case):
    """Recognize the pair itself first, even if an assessment happens to be called 'public'."""
    case = Path(case)
    member = str(case / "comparison.json")
    linked = linked_assessment(case.parent) if case.name == "public" else None
    owner = linked or case.parent
    parent = str(owner / "comparison.json")
    plan = str(case / "plan.json")
    targets = [member, plan, parent] if case.name in SUPPORT else [member]
    competing = [str(case.parent / f) for f in ("comparison.json", "plan.json")] if linked else []
    targets.extend(competing)
    files = dict(entries(authority, revision, targets))

    def document(path):
        mode, kind, oid = files[path]
        if mode not in (b"100644", b"100755") or kind != b"blob":
            return None
        raw = authority.call("cat-file", "blob", oid)
        try:
            return json.loads(raw)
        except (json.JSONDecodeError, UnicodeError):
            return None

    if member not in files:
        return {"kind": "missing", "reason": "awaiting canonical comparison"}
    doc = document(member)
    if registration(doc, case, legacy=True):
        return {"kind": "case", "case": str(case), "pair": doc}
    if not isinstance(doc, dict) or doc.get("schema") != "public-comparison/v1":
        return {"kind": "ambiguous", "reason": "comparison schema or registered folder mismatch"}
    if case.name not in SUPPORT or parent not in files or plan in files or any(p in files for p in competing):
        return {"kind": "ambiguous", "reason": "caller lacks a unique parent or has a competing plan"}
    pair = document(parent)
    if (not registration(pair, owner) or not pair.get("before") or not pair.get("after")
            or doc.get("source") != pair["url"]
            or doc.get("revisions") != {"parent": pair["before"], "fix": pair["after"]}):
        return {"kind": "ambiguous", "reason": "caller disagrees with its registered parent"}
    return {"kind": "support", "case": str(owner), "schema": doc["schema"],
            **({"entry": pair.get("entry")} if linked else {}),
            "path": member, "blob": files[member][2], "parentBlob": files[parent][2]}


def caller_problem(authority, revision, evidence):
    """A job may arrive first. Validate its caller before registration and again before coverage."""
    if "caller" not in evidence:
        return None
    found = classify(authority, revision, Path(evidence["caller"]) / "public")
    if found["kind"] != "support":
        return found.get("reason", "awaiting a registered caller")
    if (found["case"] != evidence["case"] or not found.get("entry")
            or found["entry"] != evidence.get("callerEntry")):
        return "caller receipt disagrees with its registered assessment"
    return None


def changed_cases(authority, event, paths):
    """Report uncertain inputs on the source projection. Never issue a review for a caller directory."""
    revision, before = event["after"], event.get("before")
    cases, problems = set(), []
    for name in sorted({str(Path(path).parent) for path in paths}):
        if linked_assessment(name):
            problems.append({"directory": name, "reason": "unexpected registration inside a named caller"})
            continue
        found = classify(authority, revision, name)
        if found["kind"] == "missing" and before:
            # Deletions still concern the old owner, even when both files disappeared together.
            prior = classify(authority, before, name)
            if prior["kind"] != "missing":
                found = prior
        if found["kind"] == "ambiguous":
            problems.append({"directory": name, "reason": found["reason"]})
        else:
            # Plan-first arrivals wait for their sibling just as collector-first arrivals do.
            cases.add(found.get("case", name))
    return [{"case": name} for name in sorted(cases)], problems


def ready(authority, revision, event):
    """The registered pair and its jobs, if a review of this evidence can be requested. Otherwise what it waits for."""
    case = event["case"]
    if not case.startswith("verification/projects/") or ".." in Path(case).parts:
        raise WriterError("unexpected case path in collected evidence")
    found = classify(authority, revision, case)
    if found["kind"] in ("ambiguous", "support"):
        # Historical caller triggers require explicit reconciliation. Never repurpose a receipt.
        return {"state": "waiting", "reason": found.get("reason", "supporting caller needs disposition"),
                "member": "comparison.json", "revision": revision}
    missing = ("comparison.json" if found["kind"] == "missing" else
               "plan.json" if not authority.call("--literal-pathspecs", "ls-tree", "-z", revision,
                                                  "--", case + "/plan.json") else None)
    if missing:
        return {"state": "waiting", "reason": "awaiting canonical case " + case,
                "member": missing, "revision": revision}
    if reason := caller_problem(authority, revision, event):
        return {"state": "waiting", "reason": reason, "member": "comparison.json", "revision": revision}
    pair = found["pair"]
    jobs = (
        [
            {
                "id": event["job"],
                "case": pair["entry"],
                "state": "collected",
                "result": {"where": "collected", "receiptSha256": event["receipt"]},
            }
        ]
        if event.get("job")
        else []
    )
    return {"pair": pair, "jobs": jobs}
