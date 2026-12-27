"""Optional review evidence for a disposable Pairs journal. No live command or setup path."""
from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path
import re
import stat

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import encoded, full_sha, key
from factory.rules import pair_verdicts as rule
from . import pair_evidence as evidence
from .pairs import MAX_NOTE

DECLARATION = Path(__file__).with_name("pair-verdicts.toml")


def _require(condition):
    if not condition:
        raise Problem("incomplete or inconsistent review evidence")


def _repository(room):
    path = room.common / "itl/repository"
    _require(not path.is_symlink())
    repo = path.read_text().strip()
    _require(re.fullmatch("[0-9a-f]{32}", repo))
    return repo


def _snapshot(room, target):
    repository = _repository(room)
    cut = evidence.journal(room.work, repository)
    roster = rule.roster(target, cut)
    if not roster:
        return cut, None, {}
    after = 0
    decisions = defaultdict(list)
    while True:
        question = {"list": dict(keys={"kind": rule.KIND}, after=after, limit=evidence.PAGE)}
        _, _, (page,) = evidence.ask(room.work, [question], cut)
        rows, after = evidence.page(page, after, cut.seq)
        for row in rows:
            event = row["event"]
            _require(event["version"] == 1 and event["kind"] == rule.KIND)
            decisions[event["data"]["member"]].append(row)
        if after is None:
            break
    return cut, roster, decisions


def _finish(room, cut):
    evidence.ask(room.work, [{"status": {}}], cut)
    _require(cut.repository == _repository(room))


def _actor(row):
    actor = row["event"]["actor"]
    _require(actor == row["recorded"]["by"] and actor["known"] == "session")
    return pairing.session(actor)


def _private(room, ref, digest):
    _require(rule.digest(digest))
    info = (room.notes.folder / digest).lstat()
    _require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= MAX_NOTE)
    text = room.notes.read(dict(report=ref, digest=digest), "report")
    _require(text and text.strip())
    return text


def _document(room, ref, digest):
    text = _private(room, ref, digest)
    value = json.loads(text)
    _require(type(value) is dict and encoded(value) == text)
    return value


def _report(room, cut, report):
    _, _, (row,) = evidence.ask(room.work, [{"show": report.id}], cut)
    event = row["event"]
    data = event["data"]
    owner = next(b.owner for b in cut.bindings if b.member == report.member)
    _require(row["seq"] == report.seq and evidence.select(row, "PairHandoff") == report
             and _actor(row) == owner and event["inputs"] == [report.member])
    _private(room, data["report"], data["digest"])
    return data["digest"]


def _attachments(room, target, data):
    series = _document(room, data["series"], data["seriesDigest"])
    _require(data["seriesDigest"] == target.series and type(series["version"]) is int
             and re.fullmatch("[0-9a-f]{32}(?:[0-9a-f]{32})?", series["run"]) and series["run"].strip("0")
             and type(series["complete"]) is bool and series["status"] in ("passed", "failed")
             and series == dict(version=1, repository=target.repository, scope=target.scope, base=target.base,
                                revision=target.revision, run=series["run"], status=series["status"],
                                complete=series["complete"]))
    details = _document(room, data["details"], data["digest"])
    _require(details.keys() == {"limitations", "blockers"})
    for values in details.values():
        _require(type(values) is list and all(isinstance(v, str) and v.strip() for v in values))
    if data["disposition"] == "clear":
        _require(series["complete"] and series["status"] == "passed" and not details["blockers"])
    return details


def _chain(rows):
    previous = None
    for row in rows:
        e = row["event"]
        d = e["data"]
        links = {d["assignment"], d["member"], d["review"]}
        if previous:
            links.add(previous)
        if "handoff" in d:
            links.add(d["handoff"])
        if (d.get("previous") != previous or sorted(links) != sorted(e["inputs"])
                or d["disposition"] not in rule.DECISIONS or not rule.digest(e["id"])):
            return False
        previous = e["id"]
    return True


def record(room, target, review, *, disposition, series, details, request, previous=None):
    """After Pairs.status('reviewed'), attach one decision. A retry names the same request."""
    me, guards = room.current()
    _require(me.role == "reviewer" and me.id in target.reviewers and disposition in rule.DECISIONS)
    _require(rule.digest(request))
    cut, roster, decisions = _snapshot(room, target)
    _require(roster)
    latest = rule.reports(cut)
    report = latest.get(me.id)
    _require(target.matches(report, "reviewed") and review == report.id)
    saved = room.notes.keep(series, "series")
    data = dict(repository=target.repository, assignment=target.assignment, member=me.id, roster=roster,
                scope=target.scope, base=target.base, revision=target.revision, review=review,
                reportDigest=_report(room, cut, report), handoffDigest=target.handoffDigest,
                series=saved["series"], seriesDigest=saved["digest"], disposition=disposition,
                **room.notes.keep(details, "details"))
    _attachments(room, target, data)
    if previous is not None:
        data["previous"] = previous
    rows = decisions[me.id]
    _require(_chain(rows))
    identity = key([rule.KIND, me.id, request])
    # A lost reply can be retried after the worker has reported or a successor
    # has withdrawn this decision. Never append the old decision a second time.
    for row in rows:
        if row["event"]["id"] == identity:
            old = row["event"]["data"]
            _require(row["event"]["actor"] == room.actor and data == {k: v for k, v in old.items() if k != "handoff"})
            _finish(room, cut)
            return identity
    _require(previous == (rows[-1]["event"]["id"] if rows else None))
    handoff = latest.get(target.assignment)
    inputs = [target.assignment, me.id, review]
    if handoff and handoff.state == "handoff":
        _require(target.matches(handoff, "handoff") and _report(room, cut, handoff) == target.handoffDigest)
        data["handoff"] = handoff.id
        inputs.append(handoff.id)
    if previous:
        inputs.append(previous)
    _finish(room, cut)
    room.work.apply(*guards, room.record(rule.KIND, identity, data, inputs), id=identity, expect=cut.head)
    return identity


def _response(room, target, cut, roster, latest, handoff, rows, member):
    report = latest.get(member)
    ids = dict(review=report.id if report else None)
    if not rows:
        return rule.response(member, "undecided", "no-verdict", **ids)
    row = rows[-1]
    decision = row["event"]
    data = decision["data"]
    ids = dict(decision=decision["id"], review=data["review"], report_digest=data["reportDigest"])
    if not _chain(rows):
        return rule.response(member, "conflict", "inconsistent-supersession", **ids)
    owner = next(b.owner for b in cut.bindings if b.member == member)
    if (data["repository"] != target.repository or data["roster"] != roster or _actor(row) != owner
            or data["assignment"] != target.assignment or data["scope"] != target.scope
            or data["base"] != target.base or data["revision"] != target.revision
            or data["handoffDigest"] != target.handoffDigest or data["seriesDigest"] != target.series
            or not report or report.id != data["review"]
            or not rule.covers(target, cut, report, row["seq"], handoff, data.get("handoff"))):
        return rule.response(member, "stale", "scope-or-report-changed", **ids)
    try:
        _require(_report(room, cut, report) == data["reportDigest"])
        details = _attachments(room, target, data)
    except evidence.UNREADABLE:
        return rule.response(member, "missing", "unverified-evidence", **ids)
    disposition = data["disposition"]
    return rule.response(member, disposition, None if disposition == "clear" else "review-" + disposition,
                         limitations=len(details["limitations"]), blockers=len(details["blockers"]), **ids)


def read(room, target, expected_line):
    """One trusted, fresh read. Always withhold on unavailable, inconsistent or moving evidence."""
    try:
        _require(len(full_sha(expected_line)) == len(target.revision) and expected_line.strip("0"))
        cut, roster, decisions = _snapshot(room, target)
        if not roster:
            return rule.projection(target, expected_line, cut, problem="scope-or-roster-unknown")
        latest = rule.reports(cut)
        handoff = latest.get(target.assignment)
        if not target.matches(handoff, "handoff"):
            return rule.projection(target, expected_line, cut, problem="current-handoff-required")
        if _report(room, cut, handoff) != target.handoffDigest:
            return rule.projection(target, expected_line, cut, handoff.id, problem="different-worker-report")
        responses = [_response(room, target, cut, roster, latest, handoff, decisions[member], member)
                     for member in target.reviewers]
        _finish(room, cut)
        return rule.projection(target, expected_line, cut, handoff.id, responses)
    except (*evidence.UNREADABLE, evidence.Moved, StopIteration):
        return rule.projection(target, expected_line, problem="evidence-unavailable")


def inspect(room, identity):
    """For the existing trusted report reader only, including a superseded verdict."""
    _require(rule.digest(identity))
    row = room.work.show(identity)
    _require(row and row["event"]["kind"] == rule.KIND and row["event"]["version"] == 1)
    data = row["event"]["data"]
    _require(data["repository"] == _repository(room))
    report = room.work.show(data["review"])["event"]["data"]
    _require(report["member"] == data["member"] and report["digest"] == data["reportDigest"])
    return dict(decision=data, review=_private(room, report["report"], data["reportDigest"]),
                details=_document(room, data["details"], data["digest"]),
                series=_document(room, data["series"], data["seriesDigest"]))
