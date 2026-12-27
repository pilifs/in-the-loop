"""Preparation for the existing watcher. No command, service, submission or workspace retirement."""
from __future__ import annotations

import re

from factory.base.refs import LINE, WriterError, full_sha, key, path_scope
from factory.landing import landing_record, merge_resolution, writer_workspace as workspace
from factory.landing.watcher_exceptions import FINAL, member, require
from factory.older.sync_commands.writer import check_owners
import run_common


def _selected(book, issue, token):
    row = book.get(issue)
    require(row and row["token"] == token and row["disposition"] not in FINAL, "stale exception")
    return row


def _save(book, row, state, *, line=None, repair=None, proof=None):
    pin = row["member"]
    if line:
        pin = dict(pin, expectedLine=full_sha(line))
    return book._append(pin, row["kind"], row["subject"], state, row["token"],
                        reason=row["reason"], repair=repair or row.get("repair"), proof=proof)


def _receipt(authority, pin, revision):
    """Accept only a receipt for this repository and candidate on the current writer line."""
    submission = "land-candidate/" + revision
    receipt = authority.receipt(submission)
    if receipt is None:
        return None
    if (receipt.get("submission") != submission or receipt.get("repository") != pin["repository"]
            or receipt.get("state") not in ("accepted", "satisfied")):
        raise WriterError("unmatched receipt")
    live = workspace.current_receipt(authority, receipt)
    if not authority.ancestor(authority.current_revision(revision), live["after"]):
        raise WriterError("receipt does not cover the requested revision")
    return dict(state=live["state"], descriptor=full_sha(live["descriptor"]), after=full_sha(live["after"]))


def _unanswered(authority, revision):
    name = "land-candidate/" + revision
    # The best-effort all_unanswered() can forget unreadable history. Require a complete read.
    head = authority.ref(landing_record.CHAIN)
    if not head:
        return True
    view = authority.record.read(after=head)
    return view["head"] != head or any(r["data"]["submission"] == name or r["data"].get("candidate") == revision
                                      for r in view["open"])


def _location(authority, incoming):
    name = workspace.RESOLUTION_PREFIX + incoming
    known = run_common.workspaces(authority.root)
    if name not in known:
        return None
    folder = known[name]
    if (not workspace._resolution_workspace(authority, name, folder)
            or (folder / workspace.RESOLUTION_MARKER).is_symlink()):
        raise WriterError("unverified resolution workspace")
    return folder


def _paths(paths):
    """Only the protected record gets repository paths. A notice contains none of these."""
    return [p for p in path_scope(paths)
            if p.isprintable() and len(p) <= 240 and merge_resolution.kind(p) != "trace"][:24]


def _side(description, parent):
    # The remainder of a jj summary is arbitrary author text. Never copy it.
    fields = description.split(maxsplit=2)
    if len(fields) >= 2 and re.fullmatch("[0-9a-f]{12}", fields[1]):
        return fields[1]
    return parent[:12]


def _summary(result, previous):
    parents = [full_sha(result[k]) for k in ("before", "incoming")]
    conflicts = result.get("conflicts", {})
    paths = _paths(conflicts)
    details = dict(workspace=workspace.RESOLUTION_PREFIX + parents[1], parents=parents,
                   conflicts=[dict(path=p, sides=[_side(text, side) for text, side in
                                                   zip(conflicts[p], parents)]) for p in paths],
                   conflictCount=len(conflicts))
    for name in ("settledByRule", "pendingGenerated"):
        if name in result:
            details[name] = _paths(result[name])
            details[name + "Count"] = len(result[name])
        elif name == "pendingGenerated" and "candidate" in result:
            # The previous working copy is history. A committed conflict is checked separately.
            details[name], details[name + "Count"] = [], 0
        else:
            details[name] = previous.get(name, [])
            details[name + "Count"] = previous.get(name + "Count", 0)
    return details


def _committed(authority, folder, incoming):
    if not folder:
        return None
    parents = run_common.working_parents(folder)
    if len(parents) == 2:
        return None
    name = workspace.RESOLUTION_PREFIX + incoming
    if len(parents) != 1 or not workspace._resolution_parents(authority, name, folder, parents[0]):
        raise WriterError("committed resolution moved")
    return full_sha(parents[0])


def _prior(book, row, authority, folder, candidate):
    """A lost reply never authorizes a replacement. Do not clear an unresolved attempt on absence."""
    pin = row["member"]
    if row["kind"] == "unknown-effect" and row["subject"] != key("land-candidate/" + pin["revision"]):
        return _save(book, row, "reconcile")
    for revision in dict.fromkeys((candidate or pin["revision"], pin["revision"])):
        receipt = _receipt(authority, pin, revision)
        if receipt:
            state = receipt["state"]
            if folder and (not candidate or workspace.jj(folder, "diff", "--name-only", snapshot=True)):
                state = "retained"
            details = dict(row.get("repair", {}), receipt=receipt)
            return _save(book, row, state, repair=details, proof=key(receipt))
        if _unanswered(authority, revision):
            return _save(book, row, "reconcile")
    if row["kind"] == "unknown-effect" or row["disposition"] in ("reconcile", "retained"):
        return _save(book, row, "reconcile")
    return None


def _problem(book, row, pin):
    """A separate stop on these bytes takes precedence even if a producer hands them off again."""
    for other in book.outstanding():
        scope = other["member"]
        if (other["id"] != row["id"] and scope["repository"] == pin["repository"]
                and scope["revision"] in (pin["revision"], row.get("repair", {}).get("candidate"))):
            return True
    return False


def _fence(book, row, authority, refresh, line, mode):
    pin = dict(row["member"], expectedLine=line)
    # The caller supplies a trusted, fresh collector/gate assessment, never candidate text.
    observed = refresh(dict(pin, reviewers=list(pin["reviewers"])))
    if (member(observed) != pin or observed.get("control") != key(mode)
            or (observed.get("disposition"), observed.get("reason")) not in
            (("blocked", "authored"), ("eligible", "clean"))
            or observed.get("effect") != "none" or not pin["assignment"] or not pin["handoff"]
            or not pin["reviewers"] or _problem(book, row, pin)):
        raise WriterError("fresh independent checks required")
    _selected(book, row["id"], row["token"])
    incoming = pin["revision"]
    if (mode["mode"] != "active" or workspace.check_selection(authority, dict(incoming=incoming, mode=mode))
            or not authority.ancestor(pin["base"], incoming)):
        raise WriterError("scope or generation changed")
    authority.guard_candidate(incoming, preparing=True, base=line)
    check_owners(authority, line, incoming)
    if _receipt(authority, pin, incoming) or _unanswered(authority, incoming):
        raise WriterError("reconcile before preparation")
    if authority.ref(LINE) != line or authority.mode() != mode:
        raise WriterError("line or control moved")
    return observed["reason"]


def inspect(book, issue):
    """Shadow mode is a pure local read, including for a clean revision."""
    return book.get(issue)


def prepare(book, issue, token, authority, refresh):
    """Explicit watcher operation on a pinned exception. Recheck the line after independent work.

    No call to land_candidate, even for a clean merge. The runner must perform its own
    fresh assessment on any returned revision. This never settles writer attempts.
    """
    row = _selected(book, issue, token)
    require(row["kind"] in ("authored", "unknown-effect"), "not source work or reconciliation")
    pin = row["member"]
    incoming = pin["revision"]
    require(authority.baseline()["repository"] == pin["repository"], "wrong repository")
    try:
        folder = _location(authority, incoming)
        candidate = _committed(authority, folder, incoming)
        prior = _prior(book, row, authority, folder, candidate)
    except (WriterError, run_common.Problem, OSError, KeyError):
        return _save(book, row, "reconcile")
    if prior:
        return prior

    line, mode = authority.ref(LINE), authority.mode()
    if not line:
        return _save(book, row, "blocked")
    try:
        movement = workspace._movement(authority, line, incoming)
        if movement == "already":
            return _save(book, row, "reconcile", line=line)
        reason = _fence(book, row, authority, refresh, line, mode)
        updates = None
        if not folder:
            if row.get("repair"):
                return _save(book, row, "blocked", line=line)
            probe = None
            try:
                if movement == "merge":
                    try:
                        probe = workspace.merge_candidate(authority.root, line, incoming, ["Check pinned watcher inputs"])
                    except workspace.SourceConflict as conflict:
                        updates = conflict.updates
                checked = _fence(book, row, authority, refresh, line, mode)
            finally:
                if probe and probe not in (incoming, line):
                    workspace.abandon_candidate(authority.root, probe)
            if updates is None:
                return _save(book, row, "recheck", line=line, proof=key([line, incoming, "clean"]))
            if reason != "authored" or checked != reason:
                return _save(book, row, "blocked", line=line)
        result = workspace._resolution(authority, line, incoming, updates=updates)
        details = _summary(result, row.get("repair", {}))
        current = authority.ref(LINE)
        if not current or authority.mode() != mode:
            return _save(book, row, "blocked", line=line, repair=details)
        if authority.ancestor(incoming, current):
            return _save(book, row, "reconcile", line=current, repair=details)
        if "candidate" in result:
            folder = _location(authority, incoming)
            candidate = _committed(authority, folder, incoming)
            require(candidate == result["candidate"], "resolution changed")
            details["candidate"] = candidate
            if workspace.jj(folder, "log", "--no-graph", "-r", candidate + " & conflicts()", "-T", "commit_id"):
                state = "blocked"
            else:
                state = "dirty" if workspace.jj(folder, "diff", "--name-only", snapshot=True) else "committed"
        elif details["conflictCount"]:
            state = "prepared"
        elif details["pendingGeneratedCount"]:
            state = "generated-pending"
        else:
            state = "edited"
        details["lineMoved"] = details["parents"][0] != current
        return _save(book, row, state, line=current, repair=details)
    except (ValueError, run_common.Problem, OSError, KeyError, TypeError):
        current = authority.ref(LINE)
        return _save(book, row, "moved" if current != line else "blocked", line=current or line)


def for_runner(book, issue, token, authority):
    """No clearance. Transfer the exact new candidate and verification obligations only."""
    row = _selected(book, issue, token)
    require(row["disposition"] == "committed" and not _problem(book, row, row["member"]),
            "resolution unavailable")
    detail, pin = row["repair"], row["member"]
    incoming, candidate = pin["revision"], detail["candidate"]
    require(authority.baseline()["repository"] == pin["repository"], "wrong repository")
    folder = _location(authority, incoming)
    require(_committed(authority, folder, incoming) == candidate
            and not workspace.jj(folder, "diff", "--name-only", snapshot=True), "workspace changed")
    for revision in (incoming, candidate):
        require(not _receipt(authority, pin, revision) and not _unanswered(authority, revision),
                "reconciliation required")
    require(authority.ref(LINE) == pin["expectedLine"] and not authority.ancestor(incoming, pin["expectedLine"]),
            "line moved or already includes this revision")
    _selected(book, issue, token)
    return dict(issue=issue, previous=row["member"], parents=detail["parents"], revision=detail["candidate"],
                expectedLine=row["member"]["expectedLine"], required=["delta", "review", "fresh-gates"],
                authorized=False)
