"""Optional review evidence for a disposable Pairs journal. No live command or setup path."""
from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path
import re
import stat
import tempfile

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import encoded, full_sha, key
from factory.rules import pair_verdicts as rule
from factory.services import pair_evidence as evidence
from factory.services.pairs import MAX_NOTE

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


def _snapshot(room, target, *, writing=False):
    repository = _repository(room)
    cut = evidence.journal(room.work, repository)
    roster = rule.roster(target, cut)
    if not roster:
        return cut, None, {}
    decisions = defaultdict(list)
    for member in target.reviewers:
        after = 0
        while after is not None:
            question = {"list": dict(keys={"kind": rule.KIND, "member": member}, after=after, limit=evidence.PAGE)}
            try:
                _, _, (page,) = evidence.ask(room.work, [question], cut)
            except itl.Refused as error:
                if not writing and error.reason == "undeclared" and not decisions:
                    return cut, roster, decisions  # Intact legacy journal with manual reports only.
                raise
            rows, after = evidence.page(page, after, cut.seq)
            for row in rows:
                event = row["event"]
                _require(event["version"] == 1 and event["kind"] == rule.KIND and event["data"]["member"] == member)
                decisions[member].append(row)
    return cut, roster, decisions


def _finish(room, cut):
    evidence.ask(room.work, [{"status": {}}], cut)
    _require(cut.repository == _repository(room))


def _actor(row):
    actor = row["event"]["actor"]
    _require(actor == row["recorded"]["by"] and actor["known"] == "session")
    return pairing.session(actor)


def _private(room, ref, digest):
    _require(rule.digest(digest) and not room.notes.folder.is_symlink())
    info = (room.notes.folder / digest).lstat()
    _require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= MAX_NOTE)
    text = room.notes.read(dict(report=ref, digest=digest), "report")
    _require(text and text.strip())
    return text


def _document(text):
    try:
        value = json.loads(text)
        _require(type(value) is dict and encoded(value) == text)
        return value
    except (ValueError, RecursionError):
        raise Problem("invalid review document") from None


def _load(path):
    try:
        with Path(path).open("rb") as src:
            raw = src.read(MAX_NOTE + 1)
        _require(0 < len(raw) <= MAX_NOTE)
        return _document(raw.decode("utf-8"))
    except (ValueError, OSError, TypeError):
        raise Problem("unavailable review document") from None


def _report(room, cut, report, *, current=True):
    _, _, (row,) = evidence.ask(room.work, [{"show": report.id}], cut)
    _require(row)
    event = row["event"]
    data = event["data"]
    owner = next(b.owner for b in cut.bindings if b.member == report.member)
    _require(row["seq"] == report.seq and evidence.select(row, "PairHandoff") == report
             and _actor(row) == report.actor and (not current or report.actor == owner)
             and event["inputs"] == [report.member])
    _private(room, data["report"], data["digest"])
    return data["digest"]


def _validate(target, disposition, series, details):
    _require(key(series) == target.series and type(series.get("version")) is int
             and isinstance(series.get("run"), str)
             and re.fullmatch("[0-9a-f]{32}(?:[0-9a-f]{32})?", series["run"]) and series["run"].strip("0")
             and type(series.get("complete")) is bool and series.get("status") in ("passed", "failed")
             and series == dict(version=1, repository=target.repository, scope=target.scope, base=target.base,
                                revision=target.revision, run=series["run"], status=series["status"],
                                complete=series["complete"]))
    _require(details.keys() == {"limitations", "blockers"})
    for values in details.values():
        _require(type(values) is list and all(isinstance(v, str) and v.strip() for v in values))
    if disposition == "clear":
        _require(series["complete"] and series["status"] == "passed" and not details["blockers"])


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
    """Attach to reviewed. The previous decision follows this reviewer assignment across phases."""
    me, guards = room.current()
    _require(target.valid() and me.role == "reviewer" and me.id in target.reviewers and disposition in rule.DECISIONS)
    _require(rule.digest(request))
    cut, roster, decisions = _snapshot(room, target, writing=True)
    _require(roster)
    latest = rule.reports(cut)
    report = latest.get(me.id)
    _require(target.matches(report, "reviewed") and review == report.id)
    receipt, detail = _load(series), _load(details)
    _validate(target, disposition, receipt, detail)
    fields = key(detail)
    data = dict(repository=target.repository, assignment=target.assignment, member=me.id, roster=roster,
                scope=target.scope, base=target.base, revision=target.revision, review=review,
                reportDigest=_report(room, cut, report), handoffDigest=target.handoffDigest,
                series=itl.there("pairs", target.series), seriesDigest=target.series, disposition=disposition,
                details=itl.there("pairs", fields), digest=fields)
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
    if target.matches(handoff, "handoff"):
        _require(rule.covers(target, cut, report, cut.seq + 1, handoff, handoff.id)
                 and _report(room, cut, handoff) == target.handoffDigest)
        data["handoff"] = handoff.id
        inputs.append(handoff.id)
    else:
        _require(rule.uninterrupted(target, cut, report, None))
    if previous:
        inputs.append(previous)
    # Reading the review verified its existing notes folder. Never stage the
    # validated bytes under the process-wide temporary directory of another fixture.
    folder = room.notes.folder
    _require(folder.is_dir() and not folder.is_symlink())
    for field, document in (("series", receipt), ("details", detail)):
        with tempfile.NamedTemporaryFile(dir=folder, prefix=".verdict.") as copy:
            copy.write(encoded(document).encode())
            copy.flush()
            _require(room.notes.keep(copy.name, field)[field] == data[field])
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
    worker = next(b.owner for b in cut.bindings if b.member == target.assignment)
    if (data["repository"] != target.repository or data["roster"] != roster or _actor(row) != owner
            or handoff.actor != worker
            or data["assignment"] != target.assignment or data["scope"] != target.scope
            or data["base"] != target.base or data["revision"] != target.revision
            or data["handoffDigest"] != target.handoffDigest or data["seriesDigest"] != target.series
            or not report or report.id != data["review"]
            or not rule.covers(target, cut, report, row["seq"], handoff, data.get("handoff"))):
        return rule.response(member, "stale", "scope-or-report-changed", **ids)
    try:
        _require(_report(room, cut, report) == data["reportDigest"])
        series = _document(_private(room, data["series"], data["seriesDigest"]))
        details = _document(_private(room, data["details"], data["digest"]))
        _validate(target, data["disposition"], series, details)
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
        if _report(room, cut, handoff, current=False) != target.handoffDigest:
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
    review = room.work.show(data["review"])
    _require(review and review["event"]["kind"] == "PairHandoff")
    report = review["event"]["data"]
    _require(report["member"] == data["member"] and report["digest"] == data["reportDigest"])
    return dict(decision=data, review=_private(room, report["report"], data["reportDigest"]),
                details=_document(_private(room, data["details"], data["digest"])),
                series=_document(_private(room, data["series"], data["seriesDigest"])))
