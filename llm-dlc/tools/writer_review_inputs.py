"""Recognize canonical project registrations and their caller files at an immutable revision."""

from __future__ import annotations

import json
from pathlib import Path

from commit_writer import path_scope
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


def classify(authority, revision, case):
    """Recognize the pair itself first, even if an assessment happens to be called 'public'."""
    case = Path(case)
    member = str(case / "comparison.json")
    parent = str(case.parent / "comparison.json")
    plan = str(case / "plan.json")
    targets = [member, plan, parent] if case.name in SUPPORT else [member]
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
    if case.name not in SUPPORT or parent not in files or plan in files:
        return {"kind": "ambiguous", "reason": "caller lacks a unique parent or has a competing plan"}
    pair = document(parent)
    if (not registration(pair, case.parent) or not pair.get("before") or not pair.get("after")
            or doc.get("source") != pair["url"]
            or doc.get("revisions") != {"parent": pair["before"], "fix": pair["after"]}):
        return {"kind": "ambiguous", "reason": "caller disagrees with its registered parent"}
    return {"kind": "support", "case": str(case.parent), "schema": doc["schema"],
            "path": member, "blob": files[member][2], "parentBlob": files[parent][2]}


def changed_cases(authority, event, paths):
    """Report uncertain inputs on the source projection. Never issue a review for a caller directory."""
    revision, before = event["after"], event.get("before")
    cases, problems = set(), []
    for name in sorted({str(Path(path).parent) for path in paths}):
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
