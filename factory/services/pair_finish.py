"""Finish one instructed editor's ordinary assignment. Never select by seat name alone."""
from __future__ import annotations

import re
import sqlite3
import subprocess

from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import full_sha, key
from factory.landing.writer_ledger import Ledger
from factory.rules import pair_updates, pairs
from factory.services import pair_evidence as evidence, pair_moves, pair_review
from factory.services.pairs import address


def require(condition, reason):
    if not condition:
        raise Problem(reason)


def reports(cut, assignment, revision, moving):
    """Keep the last work report only across a verified close by its author."""
    cut = pair_updates.prepare(cut)
    members = [e for e in cut.events if e.kind == "PairAssigned"]
    require(sorted(m.role for m in members) == sorted(pairing.EDITORS),
            "Need one worker and one reviewer in this ordinary round.")
    bindings = {b.member: b for b in cut.bindings}
    last = pairs.progress(cut.events)
    by_role = {}
    for m in members:
        b = bindings[m.id]
        require(b.moving == ((moving or "") if m.id == assignment else ""),
                "Reconcile the unfinished workspace move with pairs sync.")
        report = last.get(m.id)
        state = "handoff" if m.role == "worker" else "reviewed"
        require(report and report.state == state and report.report and report.phase and report.base
                and report.revision == revision, f"Need the current {m.role}'s {state} report for this revision.")
        if not b.active:
            close = next((e for e in cut.events if e.member == m.id and e.state == "closed"), None)
            require(m.id != assignment and close and close.id == key(["closed", m.id]) and close.actor == report.actor,
                    "Partner closure is unconfirmed. Check the original assignment.")
        by_role[m.role] = report
    worker, review = (by_role[role] for role in pairing.EDITORS)
    target = (worker.phase, worker.base, worker.revision)
    require(worker.base != revision and target == (review.phase, review.base, review.revision),
            "Need the same phase, base and revision on a nonempty handoff and review.")
    barrier = pairs.review_after((e for e in cut.events if e.state != "closed"), worker.member, target)
    require(review.seq > barrier, "Review predates resumed work. Check the latest handoff.")
    own = last[assignment]
    boundary = next((e for e in cut.events if e.member == assignment and e.kind == "PairBoundary"), None)
    require(boundary and boundary.point == "stop" and boundary.actor == own.actor and boundary.seq > own.seq,
            "This owner must complete pairs mailbox stop --id ID at the real stop after the final report and decide any advice.")
    return worker, review


def follow_up(root, commits, journal):
    """Lookup uses the admitted commit. A direct landing can have the same ID twice."""
    try:
        path = evidence.LocalAuthority(root).directory / "events.sqlite"
        with Ledger(path, readonly=True) as ledger:
            ledger.db.execute("BEGIN")
            require(ledger.cursor() == journal,
                    "Follow-up ledger cursor does not match the writer journal. Wait for indexing and check again.")
            return [delivery for commit in commits
                    for delivery in ledger.lookup(commit=commit, deliveries=True, include_metrics=False)]
    except (sqlite3.Error, OSError, ValueError):
        raise Problem("Follow-up ledger unavailable. Check factory change show for this revision.") from None


def clean_on_disk(root):
    status = subprocess.run(["git", "--no-optional-locks", "--no-lazy-fetch", "-c", "core.fsmonitor=false",
                             "status", "--porcelain=v1", "-z"], cwd=root, capture_output=True)
    return not status.returncode and not status.stdout


def preview_workspace(root, workspace, target):
    """Do not snapshot jj or refresh Git's index in the read-only path."""
    pair_moves.available(root, workspace)
    current = pair_moves.inspect(root, snapshot=False)
    require(not current.dirty and clean_on_disk(root), "Check jj status and preserve any uncommitted edits.")
    require(pair_moves.landing.is_ancestor(root, current.parent, target),
            "Workspace parent is unlanded. Preserve it for the watcher.")
    return current.parent


class Finish:
    def __init__(self, room, assignment, revision):
        require(re.fullmatch("[0-9a-f]{64}", assignment), "Give the full assignment ID from pairs NAME.")
        self.room, self.assignment, self.revision = room, assignment, full_sha(revision)
        self.result = dict(assignment=assignment, revision=revision, workspace="unchanged", closed=False)
        self.pins = None

    def already_closed(self):
        """Reconcile the exact old assignment even if its name has since been reused."""
        work = self.room.work
        close_id = key(["closed", self.assignment])
        if not work.show(close_id):
            return False
        member = evidence.select(work.show(self.assignment), "PairAssigned")
        rows = list(work.events(kind="PairHandoff", member=member.id, newest=True, limit=2))
        require(len(rows) == 2 and member.role in pairing.EDITORS
                and member.id == key(["assignment", member.seat, member.team, member.round])
                and work.value(pairing.session(self.room.actor))[0] == member.seat,
                "Check this assignment's close manually.")
        close, report = (evidence.select(row, "PairHandoff") for row in rows)
        require(close.id == close_id and close.state == "closed" and report.actor == close.actor
                and report.state == ("handoff" if member.role == "worker" else "reviewed")
                and report.report and report.revision == self.revision
                and all(r["event"]["inputs"] == [self.assignment] for r in rows)
                and work.value(pairing.active(member.seat))[0] != member.id,
                "The close record does not confirm this exact final report.")
        self.result.update(seat=member.seat, closed=True, state="already-closed",
                           message="This assignment is already closed. No further action taken.")
        return True

    def guard(self, me, target, moving):
        """Re-read before intent, before jj, and inside close. Each ITL write compares its exact head."""
        room, work = self.room, self.room.work
        require(me.id == self.assignment and me.role in pairing.EDITORS,
                "Assignment changed. Check pairs NAME before doing anything.")
        require(me.data.get("workspace") and me.data.get("folder") == key(str(room.root)),
                "Return to the private workspace of this assignment.")
        participant = evidence.select(work.show(me.id), "PairAssigned")
        cut, writer, _, issues = pair_review.scoped(room, participant)
        worker, review = reports(cut, me.id, self.revision, moving)
        self.result.update(seat=me.name, phase=worker.phase, base=worker.base)
        owner = pairing.session(room.actor)
        binding = next(b for b in cut.bindings if b.member == me.id)
        require(binding.active and binding.owner == owner, "Caller no longer owns this assignment.")
        pins = (cut.repository, worker.id, review.id,
                tuple((b.member, b.generation, b.active_generation) for b in cut.bindings))
        require(self.pins in (None, pins), "Ownership or final reports changed. Recheck the round.")
        self.pins = pins

        required = {owner: me.name, address("home", me.name): me.data["folder"],
                    address("workspace", me.data["workspace"]): me.name, address("moving", me.name): moving}
        queues = [{"list": dict(consumer=address(stage, me.id), open=True, data=False, limit=1)}
                  for stage in ("held", "inbox")]
        _, _, answers = evidence.ask(work, [*({"value": name} for name in required), *queues,
                                          {"show": worker.id}, {"show": review.id}], cut)
        require(all(row["name"] == name and row["value"] == value
                    for row, (name, value) in zip(answers, required.items())),
                "Current session, workspace or move does not match the assignment.")
        require(not any(a["events"] for a in answers[-4:-2]),
                "Check pairs mailbox and decide each readable offer. Held advice waits for a real break.")
        advice = {r["event"]["id"] for r in work.events(kind="PairAdvice", recipient=me.id)}
        if advice:
            advice.difference_update(r["event"]["data"]["advice"] for r in
                                     work.events(kind="PairDecision", recipient=me.id))
            require(not advice, "Check for advice without a completed decision.")
        for report, row in zip((worker, review), answers[-2:]):
            data = row["event"]["data"]
            require(row["event"]["inputs"] == [report.member] and data.get("digest")
                    and data["report"] == {"in": "pairs", "id": data["digest"]},
                    "Final report reference is incomplete. Check the report manually.")
        if moving:
            intent = work.show(moving)["event"]
            require(intent["kind"] == "PairMove" and intent["inputs"] == [me.id] and not intent["data"]["draft"]
                    and intent["actor"] == room.actor, "Reconcile this earlier move manually with pairs sync.")
        require(not writer.problem and not writer.paused and not writer.replaced_bases and not writer.unknown_bases
                and not issues, "Writer or range evidence is unconfirmed. Check factory change show.")
        require(len(writer.results) == 1 and writer.results[0].incoming == self.revision
                and writer.results[0].state in pairs.INCLUDED,
                "Writer has not confirmed inclusion. Check factory change show before finishing.")
        require(target is None or target == writer.line, "Line changed. Recheck before finishing.")
        landing = writer.results[0]
        commits = [self.revision]
        if landing.after and landing.after != self.revision:
            commits.append(landing.after)
        self.result.pop("pending", None)
        self.result.pop("followUpCommits", None)
        pending = [d for d in follow_up(room.root, commits, writer.journal) if d["state"] != "done"]
        self.result.update(line=writer.line, inclusion=landing.state, pending=len(pending), followUpCommits=commits)
        require(not pending, "Outstanding follow-up work. Check factory change show for " + " and ".join(commits))
        authority = evidence.LocalAuthority(room.root)
        require(evidence.position(authority) == (writer.line, writer.journal)
                and authority.mode().get("ref") == writer.control, "Writer moved. Recheck before finishing.")
        evidence.ask(work, [{"status": {}}], cut)
        return cut.head

    def run(self, apply):
        room = self.room
        stage = "check"
        try:
            require(not isinstance(room.work, pairing.ReservationJournal), "Use the campaign's own finish path.")
            if self.already_closed():
                return self.result
            me, _ = room.current(moving=True)
            moving = room.work.value(address("moving", me.name))[0]
            self.guard(me, None, moving)
            if not apply:
                parent = preview_workspace(room.root, me.data["workspace"], self.result["line"])
                self.result.update(state="ready", parent=parent, message=(
                    "Reconcile the recorded move first." if moving else
                    "Ready to close." if parent == self.result["line"] else "Ready to sync and close."))
                return self.result

            stage = "sync"
            sync = pair_moves.sync(room, finish=self)
            self.result.update(workspace=sync["result"], parent=sync["parent"], reconciled=bool(moving))
            require(sync["result"] != "unchanged", "Previous move did not run. Recheck before starting another.")
            stage = "close"
            room.close(finish=self)
            self.result.update(state="closed", closed=True, message="Closed this assignment. Workspace retained.")
        except evidence.UNREADABLE + (evidence.Moved,) as exc:
            if stage == "close":
                try:
                    if self.already_closed():
                        self.result["message"] = "Close reply interrupted. The exact closure is confirmed."
                        return self.result
                except evidence.UNREADABLE:
                    pass
            reason = str(exc) if isinstance(exc, Problem) else (
                f"The {stage} step could not verify the assignment and writer evidence together. "
                "Keep the original assignment and revision. Do not repeat a move or close until its outcome is known.")
            if stage == "sync":
                try:
                    pending = room.work.value(address("moving", me.name))[0]
                    if pending:
                        self.result.update(workspace="unconfirmed", move=pending)
                        reason += " Move recorded. Reconcile with the same pins or pairs sync before another move."
                except evidence.UNREADABLE:
                    self.result["workspace"] = "unconfirmed"
            self.result.update(state="stopped", stage=stage, message=reason)
        return self.result
