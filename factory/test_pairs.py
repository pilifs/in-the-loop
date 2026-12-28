"""Interactive pairs use the real shared journal in a stand-in repository."""
from __future__ import annotations

import contextlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.python import itl_work as itl
from factory import ROOT
from factory.base import pairing as seats
from factory.base.problem import Problem
from factory.services import pair_moves as moves, pairs
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Policy(unittest.TestCase):
    def test_only_the_editors_of_a_round_can_request_a_checkpoint(self):
        def role(r, team="team", round_="one"):
            return seats.Member("id", dict(role=r, team=team, round=round_), {})
        author, reviewer = role("worker"), role("reviewer")
        self.assertEqual(pairs.earliest(author, reviewer), "checkpoint")
        self.assertEqual(pairs.earliest(reviewer, author, "stop"), "stop")
        self.assertEqual(pairs.earliest(reviewer, role("reviewer")), "checkpoint")
        self.assertEqual(pairs.earliest(role("worker", "other"), author, "handoff"), "handoff")
        for other in (role("worker", "other"), role("reviewer", round_="two"), role("watcher"), role("advisor")):
            self.assertEqual(pairs.earliest(other, author), "stop")
            with self.assertRaises(Problem):
                pairs.earliest(other, author, "checkpoint")
        with self.assertRaises(Problem):
            pairs.earliest(role("actions"), author, "handoff")

    def test_an_empty_change_on_a_private_parent_and_a_dirty_current_parent_both_block_reuse(self):
        with (patch.object(moves, "available"), patch.object(moves, "line", return_value="tip"),
              patch.object(moves.landing, "is_ancestor", side_effect=lambda _, a, b: a == b),
              patch.object(moves, "inspect") as inspect):
            for parent, dirty in [("private", False), ("tip", True)]:
                inspect.return_value = moves.Snapshot("id", "change", parent, dirty)
                with self.assertRaises(Problem):
                    moves.ready(ROOT, "worker")
            inspect.return_value = moves.Snapshot("id", "change", "tip", False)
            self.assertEqual(moves.ready(ROOT, "worker"), inspect.return_value)

    def test_unrelated_commits_do_not_need_a_work_journal(self):
        with patch.object(itl.Work, "ask", side_effect=AssertionError("unrelated")):
            with seats.commit_guard(SimpleNamespace(root=ROOT, directory=ROOT / "absent" / "directory")):
                pass

    def test_recovery_does_not_repeat_a_move_or_accept_an_unrelated_change(self):
        room = SimpleNamespace(root=ROOT, work=unittest.mock.Mock(), record=unittest.mock.Mock())
        seat = seats.Member("agent", {"seat": "LAB"}, {})
        action = dict(member="agent", before="before", parent="base", target="tip", draft=True, change="mine")
        with patch.object(seats, "event", return_value={"data": action}), patch.object(moves, "inspect") as inspect:
            inspect.return_value = moves.Snapshot("new", "another", "tip", True)
            with self.assertRaises(Problem):
                moves.reconcile(room, seat, [], "move", 1)
            room.work.apply.assert_not_called()
            inspect.return_value = moves.Snapshot("new", "mine", "tip", True)
            self.assertEqual(moves.reconcile(room, seat, [], "move", 1)["result"], "moved")
            room.work.apply.assert_called_once()

    def test_a_refused_move_names_the_way_on(self):
        for state in ("testing", "waiting", "blocked"):
            with self.assertRaisesRegex(Problem, f"{state}.*pairs status working step-1 "):
                moves.settled(dict(state=state, phase="step-1"))
        for progress in ({}, dict(state="working", phase="step-1"), dict(state="reviewed", phase="step-1")):
            moves.settled(progress)

    def test_only_a_clean_reviewer_can_leave_a_replaced_partner_commit(self):
        work = unittest.mock.Mock()
        seat = seats.Member("reviewer", {"role": "reviewer"}, {})
        receipt = {"data": {"result": "moved"}, "inputs": ["move"]}
        move = {"data": {"member": seat.id, "target": "old", "draft": False}, "inputs": ["report", seat.id]}
        handoff = {"data": {"revision": "old"}}
        work.events.side_effect = lambda **args: iter([{"event": receipt}])
        with patch.object(seats, "event", side_effect=lambda _, identity, kind: {"move": move, "report": handoff}[identity]):
            for parent, dirty, allowed in [("old", False, True), ("own", False, False), ("old", True, False)]:
                before = moves.Snapshot("snap", "id", parent, dirty)
                self.assertEqual(moves.borrowed_parent(work, seat, before), allowed)
            at = moves.Snapshot("snap", "id", "old", False)
            still = {"data": {"result": "unchanged"}, "inputs": ["interrupted"]}
            work.events.side_effect = lambda **args: iter([{"event": still}, {"event": receipt}])
            self.assertTrue(moves.borrowed_parent(work, seat, at))
            work.events.side_effect = lambda **args: iter([{"event": still}])
            self.assertFalse(moves.borrowed_parent(work, seat, at))
            work.events.side_effect = lambda **args: iter([{"event": receipt}])
            move["inputs"] = [seat.id]
            self.assertFalse(moves.borrowed_parent(work, seat, at))

    def test_advice_is_shown_whole(self):
        from factory.commands.pairs import digest
        text = "\n".join(f"line {n}" for n in range(40))
        answer = digest([dict(ids=["a"], senders=["LAB"], topic="long", revision=None, text=text)])
        self.assertTrue(answer.whole)
        self.assertIn("line 39", answer.lines[-1])

    def test_a_stop_shows_until_its_owner_works_again(self):
        def rows(kind, member, after=0, newest=False, limit=None):
            found = [dict(seq=n, recorded=dict(at=n * 1000), event=dict(data={"point" if kind == "PairBoundary" else "state": word}))
                     for n, (of, word) in enumerate(history, 1) if of == kind and n > after]
            return iter(found[::-1] if newest else found)
        room = pairs.Pairs.__new__(pairs.Pairs)
        room.work = SimpleNamespace(events=rows)
        stop, start = (("PairBoundary", point) for point in ("stop", "start"))
        working, reviewed = (("PairHandoff", state) for state in ("working", "reviewed"))
        for history, at in (([], None), ([working, stop], 2000), ([stop, reviewed], 1000), ([stop, start], None), ([stop, working], None),
                            ([stop, working, reviewed], None), ([stop, working, stop], 3000)):
            with self.subTest(history):
                self.assertEqual(room.stopped("me"), at)

    def test_only_the_first_sync_of_a_round_reports_its_owner_as_working(self):
        room = pairs.Pairs.__new__(pairs.Pairs)
        room.actor = itl.agent("codex", "me")
        self.enterContext(patch.object(room, "current", return_value=(seats.Member("me", dict(round="one"), {}), [])))
        for last, answer, writes in (({}, None, 1), (dict(state="handoff"), None, 0), ({}, itl.Refused("newerEvent", "a report"), 1),
                                     ({}, itl.Refused("generationMoved", "a new owner"), 1)):
            room.work = Mock(**{"apply.side_effect": answer})
            lost = answer and answer.reason != "newerEvent"
            with (self.subTest(last=last, answer=answer), patch.object(room, "progress", return_value=last),
                  self.assertRaises(itl.Refused) if lost else contextlib.nullcontext()):
                room.begin()
            self.assertEqual(room.work.apply.call_count, writes)

    def test_a_repeat_keeps_the_boundary_of_a_deferral(self):
        """`journal` holds a note for a checkpoint that its recipient deferred to "stop". A repeat confirms that or fails."""
        from factory.commands.pairs import decide
        def event(kind, **data):
            return {"event": {"kind": kind, "data": data}}

        you, me = (seats.Member(id_, dict(role=role, team="t", round="r"), {}) for id_, role in (("you", "reviewer"), ("me", "worker")))
        note = dict(sender="you", recipient="me", topic="scope", earliest="checkpoint", note="text", digest="d")
        first = pairs.key(["advice", note])
        after = pairs.key(["defer", first])
        journal = {first: event("PairAdvice", **note), "offer-" + first: event("PairOffer", member="me"),
                   "decision-" + first: event("PairDecision", sender="you", recipient="me", topic="scope", advice=first,
                                              decision="defer", reason="why", digest="d"),
                   after: event("PairAdvice", **dict(note, earliest="stop"))}
        room = pairs.Pairs.__new__(pairs.Pairs)
        room.work = Mock(show=journal.get, **{"apply.side_effect": AssertionError("a repeat writes nothing")})
        room.notes = SimpleNamespace(keep=lambda text, field: {field: text, "digest": "d"})
        with patch.object(room, "current", return_value=(you, [])), patch.object(seats, "member", return_value=me):
            self.assertEqual(room.leave("ME", "scope", "text"), (after, "stop", True))
        self.enterContext(patch.object(room, "current", return_value=(me, [])))
        right = dict(decision="defer", reason="why", until="stop")
        receipt = decide.__wrapped__(room, first, **right)
        self.assertEqual(receipt.data, dict(advice=first, decision="defer", successor=after, earliest="stop"))
        self.assertIn(after, receipt.lines[1])
        self.assertIn("stop", receipt.lines[1])
        self.assertNotIn("why", str(receipt))
        for wrong in (dict(until="handoff"), dict(until=None), dict(until="checkpoint"), dict(until="soon"), dict(reason=None),
                      dict(reason="other"), dict(revision="a" * 40), dict(decision="adopt"), dict(decision="adopt", until=None)):
            with self.subTest(wrong), self.assertRaises(Problem):
                room.decide(first, **right | wrong)
        del journal[after]
        with self.assertRaises(Problem):
            decide.__wrapped__(room, first, **right)

    def test_a_deferral_receipt_names_the_successor_in_the_same_write(self):
        from factory.commands.pairs import decide
        data = dict(sender="sender", recipient="me", topic="labels", earliest="checkpoint")
        first = pairs.key(["advice", data])
        journal = {first: dict(event=dict(kind="PairAdvice", data=data)),
                   "offer-" + first: dict(event=dict(kind="PairOffer", data=dict(member="me")))}
        room = pairs.Pairs.__new__(pairs.Pairs)
        room.actor = itl.agent("agy", "me")
        room.current = Mock(return_value=(seats.Member("me", {}, {}), []))
        room.work = Mock(show=journal.get, **{"value.return_value": (first, 1)})
        room.notes = Mock(**{"keep.return_value": {"reason": "private", "digest": "d"}})
        for point in ("handoff", "stop"):
            receipt = decide.__wrapped__(room, first, "defer", reason="why", until=point)
            decision, successor = [c["record"] for c in room.work.apply.call_args.args if "record" in c]
            self.assertEqual(successor["inputs"], [decision["id"]])
            self.assertEqual(successor["data"], dict(data, earliest=point))
            self.assertEqual(receipt.data, dict(advice=first, decision="defer", successor=successor["id"], earliest=point))
            self.assertNotIn("private", str(receipt))
        settled = decide.__wrapped__(room, first, "decline")
        self.assertEqual(settled.data, dict(advice=first, decision="decline"))
        self.assertEqual(settled.lines, [first + "  decline"])
        room.work.apply.side_effect = itl.Unrecorded("lost reply")
        with self.assertRaises(itl.Unrecorded):
            decide.__wrapped__(room, first, "defer", reason="why", until="stop")

    def test_a_draft_moves_only_past_a_line_that_leaves_its_exact_paths_alone(self):
        changed = {"line": [" a", " shared", "\nx", "top", "old"], "free": ["shared", "\rx", "topmost"], "same-name": [" shared"],
                   "below-a-file": ["top/x"], "moved-away": ["old", "new"], "empty": []}

        def jj(root, *args, snapshot):
            names = changed[args[args.index("--to") + 1]] if args[0] == "diff" else []
            return SimpleNamespace(returncode=0, stderr="", stdout="".join(json.dumps(n) + "\n" for n in names))
        with patch.object(moves.run_common, "jj", side_effect=jj):
            for draft in changed:
                way = contextlib.nullcontext() if draft in ("free", "empty") else self.assertRaisesRegex(Problem, "overlaps")
                with self.subTest(draft), way:
                    moves.draft_allowed(ROOT, moves.Snapshot(draft, "", "base", True), "line")

    def test_edits_after_an_interruption_do_not_strand_the_workspace(self):
        room = SimpleNamespace(root=ROOT, work=unittest.mock.Mock(), record=unittest.mock.Mock())
        seat = seats.Member("agent", {"seat": "LAB"}, {})
        state = moves.Snapshot
        for draft, now, result in (
                (False, state("edited", "mine", "base", True), "unchanged"),
                (True, state("edited", "mine", "base", True), "unchanged"),
                (False, state("edited", "fresh", "tip", True), "moved"),
                (True, state("edited", "mine", "tip", True), "moved"),
                (True, state("empty", "mine", "tip", False), None),  # The draft is gone, so somebody has to look
                (False, state("edited", "mine", "elsewhere", True), None)):
            action = dict(member="agent", before="before", parent="base", target="tip", draft=draft, change="mine")
            with (self.subTest(draft=draft, now=now), patch.object(seats, "event", return_value={"data": action}),
                  patch.object(moves, "inspect", return_value=now)):
                if result:
                    self.assertEqual(moves.reconcile(room, seat, [], "move", 1)["result"], result)
                else:
                    with self.assertRaises(Problem):
                        moves.reconcile(room, seat, [], "move", 1)


@cost("tool")
@unittest.skipUnless(shutil.which("itl"), "requires the installed ITL client")
class Sandbox(unittest.TestCase):
    def setUp(self):
        self.top = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, XDG_STATE_HOME=str(self.top / "state"), ITL_HOOKS="off"))
        for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR"):
            os.environ.pop(name, None)
        self.root = self.top / "root"
        self.root.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        kinds = self.root / ".itl/events"
        kinds.mkdir(parents=True)
        shutil.copy(ROOT / ".itl/events/pairs.toml", kinds)
        for args in (["init"], ["kinds", "update", "--by", "service:pairs-test"]):
            subprocess.run(["itl", "work", *args], cwd=self.root, check=True, stdout=subprocess.DEVNULL)
        self.file = self.top / "note"
        self.file.write_text("one private observation")
        self.enterContext(patch.object(seats, "location", side_effect=lambda path: path.name))
        self.enterContext(patch.object(moves, "ready"))

    def room(self, name, folder=None):
        return pairs.Pairs(folder or self.root, actor=itl.agent("codex", name))


@cost("tool")
class Journal(Sandbox):
    def observer(self, name):
        a = self.room(name)
        a.join(name, "advisor", "desk", "first")
        return a

    @cost("tool")
    def test_only_recipients_own_stop_releases_with_a_stable_cutoff(self):
        desk, target = self.observer("desk"), self.observer("target")
        a, _, _ = desk.leave("target", "first", self.file)
        self.assertTrue(desk.leave("target", "first", self.file)[2])
        self.assertEqual(target.board("target")[0]["held"], 1)
        self.assertNotIn(self.file.read_text(), str(desk.work.show(a)))
        self.assertEqual(target.check("handoff"), [])
        self.assertEqual(desk.check("stop"), [])
        self.assertEqual(target.inbox(), [])
        with self.assertRaises(Problem):
            target.decide(a, "adopt")
        self.assertEqual(target.check("stop", "end")[0]["ids"], [a])
        b = desk.leave("target", "late", self.file)[0]
        self.assertEqual([x["ids"] for x in target.check("stop", "end")], [[a]])
        with self.assertRaises(Problem):
            desk.decide(a, "stale")
        target.decide(a, "already-handled")
        target.decide(a, "already-handled")
        self.assertEqual(target.inbox(), [])
        self.assertEqual(target.check("start")[0]["ids"], [b])
        self.assertEqual(len(list(desk.work.events(kind="PairDecision"))), 1)

    @cost("tool")
    def test_replacement_withdrawal_deferral_and_feedback(self):
        desk, target = self.observer("desk"), self.observer("target")
        first = desk.leave("target", "scope", self.file)[0]
        self.file.write_text("use the current report")
        next_ = desk.leave("target", "scope", self.file)[0]
        self.assertEqual(target.check("stop")[0]["ids"], [next_])
        with self.assertRaises(Problem):
            target.decide(first, "adopt")
        target.decide(next_, "defer", reason=self.file, until="stop")
        self.assertEqual(target.check("checkpoint"), [])
        again = target.check("stop")[0]["ids"][0]
        self.assertNotEqual(again, next_)
        desk.withdraw(again)
        self.assertEqual(target.inbox(), [])
        self.assertEqual([r["decision"] for r in desk.board("desk")[0]["decisions"]],
                         ["withdrawn", "defer", "superseded"])
        self.assertEqual(target.close(), "target")

    @cost("tool")
    def test_a_sender_can_send_again_and_take_back_what_was_deferred(self):
        desk, target = self.observer("desk"), self.observer("target")
        desk.withdraw(desk.leave("target", "scope", self.file)[0])
        again, _, repeated = desk.leave("target", "scope", self.file)
        self.assertFalse(repeated)
        self.assertEqual(desk.leave("target", "scope", self.file), (again, "stop", True))
        self.assertEqual(target.check("stop")[0]["ids"], [again])
        target.decide(again, "defer", reason=self.file, until="stop")
        self.assertTrue(desk.leave("target", "scope", self.file)[2])
        desk.withdraw(again)
        self.assertEqual(target.check("stop"), [])
        last = desk.leave("target", "scope", self.file)[0]
        target.check("stop")
        target.decide(last, "decline")
        with self.assertRaisesRegex(Problem, "decline"):
            desk.leave("target", "scope", self.file)

    @cost("tool")
    def test_a_half_written_note_is_written_again(self):
        notes = pairs.Notes(self.root)
        notes.folder.mkdir(parents=True)
        (notes.folder / pairs.digest(self.file.read_bytes())).write_text("one priv")
        self.assertEqual(notes.read(notes.keep(self.file, "note"), "note"), self.file.read_text())
        self.assertEqual(len(list(notes.folder.iterdir())), 1)

    @cost("tool")
    def test_private_text_cannot_be_substituted_or_follow_an_assignment(self):
        desk, target = self.observer("desk"), self.observer("target")
        note = desk.leave("target", "issue", self.file)[0]
        with self.assertRaises(Problem):
            target.close()
        (target.notes.folder / pairs.digest(self.file.read_bytes())).write_text("different text")
        self.assertIsNone(target.check("stop")[0]["text"])
        target.decide(note, "decline")
        target.close()
        target.join("target", "log", "desk", "second")
        self.assertEqual(target.check("start"), [])
        self.assertEqual(target.board("target")[0]["round"], "second")

    @cost("tool")
    def test_a_wait_ends_when_a_note_is_held_for_the_one_who_waits(self):
        from factory.commands import pairs as commands
        sub = self.root / "second"
        sub.mkdir()
        worker, reviewer, desk = self.room("one"), self.room("two", sub), self.observer("desk")
        worker.join("SHA", "worker", "sha", "one")
        reviewer.join("sh-r", "reviewer", "sha", "one")

        def wait(room):
            clock = Mock(**{"monotonic.side_effect": [0, 1, 301]})
            with patch.object(pairs, "Pairs", return_value=room), patch.object(commands, "time", clock):
                return commands.board("SHA", wait=300).lines[0], clock.sleep.called

        desk.leave("sh-r", "later", self.file)
        self.assertTrue(wait(reviewer)[1], "a note for a later stop is no reason to end a wait")
        note = worker.leave("sh-r", "scope", self.file)[0]
        self.assertEqual(wait(reviewer), (commands.held(1)[0], False))
        self.assertTrue(wait(worker)[1])
        self.assertEqual(self.room("nobody").waiting(), 0)
        self.assertEqual(reviewer.check("checkpoint")[0]["ids"], [note])
        self.assertEqual(reviewer.waiting(), 0)

    @cost("tool")
    def test_one_workspace_per_agent_and_an_explicit_session_handoff(self):
        worker = self.room("first")
        assignment = worker.join("JET", "worker", "JET", "one")
        other = self.room("second")
        with self.assertRaises(Problem):
            other.join("OTHER", "reviewer", "JET", "one")
        with self.assertRaises(Problem):
            other.join("JET", "worker", "JET", "one")
        self.assertEqual(other.join("JET", "worker", "JET", "one", replace=assignment), assignment)
        with self.assertRaises(Problem):
            worker.check("stop")
        authority = SimpleNamespace(root=self.root, directory=worker.common / "itl-writer-v1")
        with patch.object(seats.person, "actor", return_value=worker.actor):
            with self.assertRaises(Problem), seats.commit_guard(authority):
                self.fail("old session committed")
        with patch.object(seats.person, "actor", return_value=other.actor):
            with seats.commit_guard(authority):
                pass
        other.close()
        sub = self.root / "another"
        sub.mkdir()
        with self.assertRaises(Problem):
            self.room("second", sub).join("JET", "worker", "JET", "two")
        other.join("JET", "worker", "JET", "two")
        self.assertEqual(other.board("JET")[0]["workspace"], "root")


if __name__ == "__main__":
    unittest.main()
