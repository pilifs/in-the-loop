"""Rehearsal only. The result answers a review question, never a landing or authorization question."""
from __future__ import annotations

from dataclasses import dataclass
import re

from factory.base.refs import OID, key
from . import pairs

KIND = "PairReviewVerdict"
DECISIONS = ("clear", "changes", "conditional", "withdrawn")
PRIORITY = ("conflict", "withdrawn", "changes", "conditional", "stale", "missing", "undecided", "clear")


def digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None and value != "0" * 64


@dataclass(frozen=True)
class Target:
    """Independent pins from the principal. Unknown roster or edition requires manual review."""
    repository: str
    team: str
    round: str
    phase: str
    assignment: str
    reviewers: tuple[str, ...] | None
    base: str
    revision: str
    edition: str | None
    handoffDigest: str
    series: str

    @property
    def scope(self):
        return key(dict(team=self.team, round=self.round, phase=self.phase, base=self.base, edition=self.edition))

    def valid(self):
        return bool(all(isinstance(x, str) and re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}", x)
                    for x in (self.team, self.round, self.phase))
                and isinstance(self.repository, str) and re.fullmatch("[0-9a-f]{32}", self.repository)
                and all(isinstance(x, str) and re.fullmatch(OID, x) and x.strip("0") for x in (self.base, self.revision))
                and self.base != self.revision and len(self.base) == len(self.revision)
                and digest(self.edition)
                and digest(self.assignment) and isinstance(self.reviewers, tuple) and self.reviewers
                and all(map(digest, self.reviewers)) and self.assignment not in self.reviewers
                and self.reviewers == tuple(sorted(set(self.reviewers)))
                and digest(self.series) and digest(self.handoffDigest))

    def matches(self, report, state):
        return (report and report.state == state and report.report and
                (report.phase, report.base, report.revision) == (self.phase, self.base, self.revision))


def roster(target, cut):
    """Require independently known membership as well as agreement with the entire observed roster."""
    if not target.valid() or cut.problem or cut.paused or cut.repository != target.repository:
        return None
    actual = {e.id: e for e in cut.events if e.kind == "PairAssigned" and e.role in ("worker", "reviewer")
              and (e.team, e.round) == (target.team, target.round)}
    required = {target.assignment: "worker", **dict.fromkeys(target.reviewers, "reviewer")}
    if {m: e.role for m, e in actual.items()} != required:
        return None
    live = {b.member: b for b in cut.bindings if b.member in actual}
    if (live.keys() != required.keys() or len({b.owner for b in live.values()}) != len(required)
            or len({e.workspace for e in actual.values() if e.workspace}) != len(required)):
        return None
    for member, b in live.items():
        if (not b.active or b.moving or not b.owner or not b.generation or not b.active_generation
                or member != key(["assignment", actual[member].seat, target.team, target.round])):
            return None
    return key({m: [b.generation, b.active_generation, b.move_generation, b.owner] for m, b in live.items()})


def reports(cut):
    """A fresh start retires the earlier report even if no working status has arrived yet."""
    latest = {}
    for e in cut.events:
        if e.kind == "PairHandoff":
            latest[e.member] = e
        elif e.kind in ("PairMove", "PairMoveChecked") or (e.kind == "PairBoundary" and e.point == "start"):
            latest.pop(e.member, None)
    return latest


def uninterrupted(target, cut, review, handoff):
    """A review can await one first handoff. It cannot be retargeted to a replacement."""
    if not target.matches(review, "reviewed"):
        return False
    prior = None
    for event in cut.events:
        if event.member != target.assignment:
            continue
        if not (event.kind in ("PairHandoff", "PairMove", "PairMoveChecked")
                or event.kind == "PairBoundary" and event.point == "start"):
            continue
        if event.seq < review.seq:
            prior = event
        elif event != handoff:
            return False
    if handoff and handoff.seq < review.seq:
        return prior == handoff
    return not target.matches(prior, "handoff")


def covers(target, cut, review, decision_seq, handoff, named):
    if not target.matches(handoff, "handoff") or not uninterrupted(target, cut, review, handoff):
        return False
    if named:
        return named == handoff.id and max(review.seq, handoff.seq) < decision_seq
    return review.seq < decision_seq < handoff.seq


def response(member, disposition, reason=None, *, review=None, decision=None, report_digest=None,
             limitations=None, blockers=None):
    return dict(reviewerAssignment=member, review=review, decision=decision, reportDigest=report_digest,
                disposition=disposition, limitations=limitations, blockers=blockers, reasons=[reason] if reason else [])


def projection(target, expected_line, cut=None, handoff=None, responses=(), *, problem=None):
    """The caller still checks the line, holds, permission and all other gates independently."""
    states = {item["disposition"] for item in responses}
    if problem or not states or tuple(r["reviewerAssignment"] for r in responses) != target.reviewers:
        disposition = "missing"
    else:
        disposition = next(kind for kind in PRIORITY if kind in states)
    reasons = sorted({r for item in responses for r in item["reasons"]} | ({problem} if problem else set()))
    clear = bool(disposition == "clear" and not reasons and handoff and cut and all(
        row["decision"] and row["review"] and row["blockers"] == 0 for row in responses))
    return dict(version=1, repository=target.repository, team=target.team, round=target.round, phase=target.phase,
                assignment=target.assignment, reviewers=list(target.reviewers or ()), base=target.base,
                revision=target.revision, edition=target.edition, scope=target.scope, expectedLine=expected_line,
                handoff=handoff, handoffDigest=target.handoffDigest, series=target.series,
                head=cut.head if cut else None, seq=cut.seq if cut else None, responses=list(responses),
                disposition=disposition, reasons=reasons, nextCheck=clear, authorized=False)
