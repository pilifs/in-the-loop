"""Q189 recipient comparisons in the ordinary disposable Pairs journal."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "lib/tools"))
from cost_tier import cost  # noqa: E402
from engine.python import itl_work as itl
from factory import run, test_pairs
from factory.base.problem import Problem
from factory.base.refs import key
from factory.commands import pairs as commands
from factory.rules import pairs, pair_mailbox
from factory.services import pair_evidence, pair_moves, pair_receive, pairs as rooms


BASE, FIRST, NEXT = ("a" * 40, "b" * 40, "b" * 12 + "c" * 28)
CASES = json.loads((ROOT / "factory/contracts/pairs_mailbox_v1/examples.json").read_text())


def ids(result):
    return [i for group in result["advice"] for i in group["ids"]]


class Clock:
    def __init__(self, step=lambda: None):
        self.now, self.step = 0, step

    def sleep(self, delay):
        self.now += delay
        self.step()

    def __call__(self):
        return self.now


@cost("tool")
class Receive(test_pairs.Sandbox):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, XDG_CACHE_HOME=str(self.top / "cache")))
        common = subprocess.check_output(["git", "rev-parse", "--absolute-git-dir"], text=True, cwd=self.root)
        self.assertEqual(Path(common.strip()), self.root.resolve() / ".git")
        self.enterContext(patch.object(pair_moves, "verify_scope"))
        self.enterContext(patch.object(pair_evidence, "writer", side_effect=self.writer))
        self.enterContext(patch.object(pair_evidence.LocalAuthority, "ancestor", return_value=True))
        self.replaced = ()
        self.worker = self.editor("Maple-W")
        self.reviewer = self.editor("Maple-R")

    def editor(self, seat):
        place = self.root / seat
        place.mkdir()
        room = self.room(seat, place)
        room.join(seat, *CASES["people"][seat])
        return room

    def writer(self, authority, revisions, bases=()):
        return pairs.Writer("d"*40, "e"*40, tuple(pairs.Inclusion(sha, "outside") for sha in revisions),
                            replaced_bases=self.replaced)

    def get(self, *args, room=None, **kwargs):
        return pair_receive.receive(room or self.reviewer, *args, **kwargs)

    def wait(self, seconds=3, step=lambda: None, **options):
        clock = Clock(step)
        result = self.get(wait=seconds, clock=clock, sleep=clock.sleep, **options)
        self.assertLessEqual(clock.now, seconds)
        return result, clock.now

    def seq(self):
        return self.worker.work.ask({"status": {}})["seq"]

    def note(self, topic, *, at=None, sender=None):
        return (sender or self.worker).leave("Maple-R", topic, self.file, at=at)[0]

    @cost("tool")
    def test_active_watch_sees_only_the_checkpoint_and_never_reads_or_releases(self):
        desk = self.room("Sketch")
        desk.join("Sketch", "actions", "Sketch", "album")
        outside = self.note("outside", sender=desk)
        before = self.seq()
        self.assertEqual(self.wait()[0]["result"], "timeout")
        self.assertEqual(self.seq(), before)
        posted = []

        def step():
            if not posted:
                posted.append(self.note("first"))

        with patch.object(self.reviewer.notes, "read", side_effect=AssertionError("body read in a wait")):
            hint, elapsed = self.wait(step=step)
            self.assertLess(elapsed, 3)
            self.assertEqual(hint["checkpoint"], 1)
            self.assertFalse(hint["advice"])
            self.assertNotIn(outside, json.dumps(hint))
            self.assertNotIn(self.file.read_text(), json.dumps(hint))
            self.assertEqual(self.wait()[0]["result"], "timeout")
        self.assertEqual(self.seq(), before + 1)
        self.assertEqual(ids(self.get()), [])
        self.assertEqual(ids(self.get("checkpoint", request="one")), posted)
        self.assertEqual(ids(self.get("stop", request="two")), [*posted, outside])
        # The completed watch has no listener.
        self.note("later")
        self.assertEqual(self.reviewer.waiting(), 1)

    @cost("tool")
    def test_exact_scope_late_reviewer_new_candidate_and_observed_match(self):
        self.worker.status("handoff", "pass", FIRST, BASE, self.file)
        hand, elapsed = self.wait()
        self.assertEqual(elapsed, 0)
        self.assertEqual(hand["round"]["handoff"]["revision"], FIRST)
        self.assertEqual(hand["round"]["handoff"]["base"], BASE)
        self.worker.status("handoff", "pass", FIRST, BASE, self.file)
        self.assertEqual(self.wait()[0]["result"], "timeout")
        with patch.object(rooms, "Pairs", return_value=self.reviewer):
            out = []
            self.assertEqual(run.run(["pairs", "receive", "--json"], out=out.append), 0)
            self.assertEqual(json.loads(out[0])["round"]["handoff"]["revision"], FIRST)
            self.assertNotIn(self.file.read_text(), out[0])
            self.assertIn(BASE, run.render(commands.receive(), full=True))
        self.reviewer.status("reviewed", "pass", FIRST, BASE, self.file)
        self.assertEqual(self.get(room=self.worker)["round"]["review"]["state"], "observed-match")
        later = self.editor("Maple-R2")
        later.status("incomplete", "pass")
        observed = self.get(room=self.worker)["round"]
        self.assertEqual(observed["review"]["state"], "partial")
        self.assertIn("Maple-R2", observed["summary"])
        self.assertIn("incomplete", observed["summary"])
        self.worker.status("handoff", "pass", NEXT, BASE, self.file)
        fresh, elapsed = self.wait()
        self.assertEqual(elapsed, 0)
        self.assertEqual(fresh["round"]["handoff"]["revision"], NEXT)
        self.assertIn("earlier handoff", fresh["round"]["summary"])
        self.replaced = (BASE,)
        self.assertTrue(self.get()["round"]["baseReplaced"])

    @cost("tool")
    def test_retry_an_interrupted_boundary_without_moving_the_cutoff(self):
        first, second = self.note("first"), self.note("second")
        work = self.reviewer.work
        real, calls = work.apply, []

        def interrupt(*args, **kwargs):
            if any(a.get("record", {}).get("kind") == "PairOffer" for a in args):
                if calls:
                    raise itl.Unrecorded("invented interruption")
                calls.append(1)
            return real(*args, **kwargs)

        with patch.object(work, "apply", side_effect=interrupt):
            result = self.get("checkpoint", request="stable")
        self.assertTrue(result["gaps"])
        self.assertEqual(self.reviewer.waiting(), 1)
        late = self.note("late")
        again = self.get("checkpoint", request="stable")
        self.assertEqual(ids(again), [first, second])
        self.assertEqual(again["checkpoint"], 1)
        self.assertEqual([n for group in self.reviewer.check("checkpoint", "stable") for n in group["ids"]], [first, second])
        self.assertEqual(len(list(work.events(kind="PairBoundary"))), 1)
        self.assertEqual(len(list(work.events(kind="PairOffer"))), 2)
        self.assertEqual(ids(self.get("checkpoint", request="next")), [first, second, late])
        self.reviewer.check("handoff", "native")
        self.note("beyond")
        self.assertEqual(self.get("handoff", request="native")["checkpoint"], 1)

    @cost("tool")
    def test_outside_dependency_declared_return_and_explicit_per_id_decisions(self):
        first = self.note("same")
        second = self.note("same", sender=self.editor("Maple-R2"))
        dependency = self.note("dep", sender=self.editor("Fir-W"), at="handoff")
        outside = self.note("stop", at="stop")
        self.assertEqual(ids(self.get("checkpoint", request="cut")), [first, second])
        self.assertEqual(ids(self.get("handoff", request="give")), [first, second, dependency])
        self.reviewer.decide(first, "decline")
        self.reviewer.decide(second, "defer", reason=self.file, until="stop")
        self.assertEqual(ids(self.get()), [dependency])
        self.assertEqual(ids(self.get("stop", request="close")), [dependency, outside, key(["defer", second])])
        late = self.note("later", at="stop")
        self.assertNotIn(late, ids(self.get("stop", request="close")))
        self.assertIn(late, ids(self.get("start", request="back")))
        self.assertIn(late, ids(self.get("start", request="back")))
        before = self.seq()
        with self.assertRaises(Problem):
            self.get("start", request="invented")
        self.assertEqual(self.seq(), before)

    @cost("tool")
    def test_replaced_and_missing_advice_is_not_a_decision_or_a_disclosure(self):
        old = self.note("topic")
        self.get("checkpoint", request="first")
        self.file.write_text("changed")
        fresh = self.note("topic")
        self.assertFalse(ids(self.get()))
        self.assertEqual(ids(self.get("checkpoint", request="again")), [fresh])
        self.assertNotEqual(old, fresh)
        data = self.worker.work.show(fresh)["event"]["data"]
        (self.worker.notes.folder / data["digest"]).write_text("tampered")
        missing = self.get()
        self.assertIn(fresh, ids(missing))
        self.assertIsNone(missing["advice"][0]["text"])
        self.assertTrue(missing["gaps"])
        self.assertIsNone(self.worker.work.show("decision-" + fresh))
        self.file.write_text("intact")
        neighbour = self.note("other")
        page = self.get("checkpoint", request="third")
        self.assertEqual(ids(page), [fresh, neighbour])
        self.assertEqual([g["text"] for g in page["advice"]], [None, "intact"])
        self.worker.withdraw(fresh)
        self.assertEqual(ids(self.get()), [neighbour])

    @cost("tool")
    def test_recheck_topic_and_assignment_while_collecting(self):
        first = self.note("race")
        self.reviewer.check("checkpoint", "first")
        original = self.reviewer.notes.read

        def changed(data, field):
            body = original(data, field)
            self.worker.withdraw(first)
            return body

        with patch.object(self.reviewer.notes, "read", side_effect=changed):
            result = self.get()
        self.assertNotIn(self.file.read_text(), json.dumps(result))
        self.assertTrue(result["gaps"])
        self.note("owner")
        self.reviewer.check("checkpoint", "next")
        previous = self.reviewer.current()[0]
        other = self.room("replacement", self.reviewer.root)

        def moved(data, field):
            body = original(data, field)
            other.join("Maple-R", "reviewer", "Maple", "atlas", replace=previous.id)
            return body

        with patch.object(self.reviewer.notes, "read", side_effect=moved):
            changed = self.get()
        self.assertFalse(ids(changed))
        self.assertTrue(changed["gaps"])
        self.assertNotIn(self.file.read_text(), json.dumps(changed))
        self.assertEqual(len(ids(self.get(room=other))), 1)

    @cost("tool")
    def test_wait_budget_dispatch_stand_in_unrelated_traffic_move_and_close(self):
        other = self.editor("Fir-W")
        now = Clock(lambda: other.status("working", "elsewhere"))
        observed = []

        def available(recipient, deadline):
            observed.append(deadline)
            items = () if not now.now else (pair_mailbox.Item("delivery", "stand-in", "unread"),)
            return pair_mailbox.Source(recipient, "invented", items)

        result = self.get(wait=5, clock=now, sleep=now.sleep, availability=available)
        self.assertEqual(set(observed), {5})
        self.assertTrue(0 < now.now < 5)
        self.assertEqual(result["dispatch"]["available"], 1)
        self.assertNotIn("stand-in", json.dumps(result))
        self.assertEqual(self.wait(step=now.step)[0]["result"], "timeout")
        def slow(recipient, deadline):
            now.now = deadline + 1
            return pair_mailbox.Source(recipient, "late", ())

        late = self.get(wait=2, clock=now, sleep=now.sleep, availability=slow)
        self.assertIn("watch-deadline", late["gaps"])
        self.assertFalse(late["advice"])
        self.worker.work.apply(itl.put("pairs/moving/Maple-W", "intent", 0))
        self.assertTrue(self.get()["gaps"])
        self.worker.work.apply(itl.put("pairs/moving/Maple-W", None, 1))
        self.worker.close()
        self.assertEqual(self.get()["round"]["partners"][0]["state"], "closed")

    @cost("tool")
    def test_next_page_rechecks_the_inbox_without_a_new_boundary(self):
        with patch.object(pair_receive, "PAGE", 2):
            sent = [self.note(f"offer-{i}") for i in range(5)]
            batch = self.get("checkpoint", request="all")
            before = self.seq()
            got = ids(batch)
            self.assertEqual(got, sent[:2])
            while batch["after"]:
                batch = self.get(after=batch["after"])
                got.extend(ids(batch))
            self.assertEqual(got, sent)
            self.assertEqual(self.seq(), before)
            self.assertEqual(got, [item for group in self.reviewer.inbox() for item in group["ids"]])


    def replace_owner(self, room, seat):
        member = room.current()[0]
        new = self.room("new-" + seat, room.root)
        new.join(seat, *CASES["people"][seat], replace=member.id)
        return new

    # guards: esc-e7706b1b50334e4caa31f2d54f491f0d
    @cost("tool")
    def test_replacement_keeps_the_round_but_drops_predecessor_reports(self):
        self.worker.status("handoff", "pass", FIRST, BASE, self.file)
        self.reviewer.status("reviewed", "pass", FIRST, BASE, self.file)
        other = self.replace_owner(self.reviewer, "Maple-R")
        fresh = self.get(room=other)
        self.assertIsNotNone(fresh["round"])
        self.assertEqual(fresh["round"]["handoff"]["revision"], FIRST)
        self.assertIn("current-owner-report", fresh["gaps"])
        self.assertFalse(fresh["round"]["review"]["matches"])
        self.assertIsNone(self.get()["round"])
        seen = self.get(room=self.worker)
        self.assertEqual(seen["gaps"], ["current-owner-report"])
        peer, = seen["round"]["partners"]
        self.assertEqual((peer["active"], peer["current"], peer["state"], peer["report"]), (True, False, "unknown", None))
        other.status("working", "pass")
        worker = self.replace_owner(self.worker, "Maple-W")
        self.assertIsNone(self.get(room=other)["round"]["handoff"])
        self.assertEqual(self.get(room=worker)["round"]["partners"][0]["state"], "working")

    # guards: esc-3d9f26c4d6f34bd1a255d8585b7522ed
    @cost("tool")
    def test_partner_move_preserves_the_report_and_prevents_a_next_actor(self):
        self.worker.status("handoff", "pass", FIRST, BASE, self.file)
        prior = self.get()["round"]["handoff"]
        self.worker.work.apply(itl.put("pairs/moving/Maple-W", "intent", 0))
        moved = self.get()
        self.assertIn("move", moved["gaps"])
        self.assertEqual(moved["round"]["handoff"], prior)
        self.assertTrue(moved["round"]["partners"][0]["moving"])
        self.assertFalse(moved["round"]["next"])
        self.assertEqual(self.get(room=self.worker)["gaps"], ["assignment-unavailable"])

    # guards: esc-1be6fa9ed0e044a6bda82c3d83e32a6a
    @cost("tool")
    def test_one_second_watch_checks_arrivals_in_the_last_interval(self):
        result, elapsed = self.wait(1, step=lambda: self.note("during-sleep"))
        self.assertEqual(result["checkpoint"], 1)
        self.assertEqual(result["result"], "changed")
        self.assertFalse(result["advice"])
        self.assertEqual(self.reviewer.waiting(), 1)
        self.assertEqual(self.wait(1)[0]["result"], "timeout")

    # guards: esc-f030797be99f4ddaa81263d2b6b35681
    @cost("tool")
    def test_initial_assignment_failure_differs_from_a_change_mid_watch(self):
        nobody = self.room("not-joined")
        self.assertEqual(self.wait(room=nobody)[0]["gaps"], ["assignment-unavailable"])
        def moved():
            self.replace_owner(self.reviewer, "Maple-R")
        result, elapsed = self.wait(step=moved)
        self.assertLess(elapsed, 3)
        self.assertEqual(result["gaps"], ["assignment-changed"])
        self.assertIsNone(result["round"])

    # guards: esc-0fd05ab2b46042c3825830b1c67cb574
    @cost("tool")
    def test_quiet_timeout_keeps_the_baseline_between_watches(self):
        self.worker.status("working", "pass")
        self.assertEqual(self.wait(2)[0]["result"], "timeout")
        self.worker.status("testing", "pass")
        result, elapsed = self.wait(2)
        self.assertEqual((result["result"], elapsed), ("changed", 0))
        self.assertEqual(self.wait(2)[0]["result"], "timeout")
        self.worker.status("handoff", "pass", FIRST, BASE, self.file)
        self.reviewer.status("reviewed", "pass", FIRST, BASE, self.file)
        with patch.dict(os.environ, XDG_CACHE_HOME=str(self.top / "again")):
            self.assertEqual(self.wait(2)[0]["result"], "timeout")
            landed = pairs.Writer("d"*40, "e"*40, (pairs.Inclusion(FIRST, "accepted", "d"*40, BASE, "d"*40, "e"*40),))
            with patch.object(pair_evidence, "writer", return_value=landed):
                result, elapsed = self.wait(2)
                self.assertEqual((result["result"], elapsed), ("changed", 0))
                self.assertEqual(result["round"]["integration"]["state"], "accepted")


class Interface(unittest.TestCase):
    def test_receive_never_takes_a_target_and_rejects_mixed_circumstances(self):
        self.assertIn("pairs receive", run.TABLE)
        for args in (dict(point="Maple-W"), dict(point="checkpoint"), dict(point="stop", wait=1, request="x"),
                     dict(request="x"), dict(wait=301), dict(wait=-1), dict(after="bad")):
            with self.assertRaises(Problem):
                pair_receive.receive(None, **args)
