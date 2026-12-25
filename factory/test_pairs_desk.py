"""Observed histories, independently specified snapshots, and read-only source contracts."""
from dataclasses import replace
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import run, test_pairs
from factory.base.refs import JOURNAL, LINE
from factory.commands import pairs as commands
from factory.rules import pairs
from factory.rules.pairs import Binding, Fact, Inclusion, Journal, Writer
from factory.services import pair_evidence as source
from factory.services.pairs import Notes
from engine.python import itl_work
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


BASE, REV, MERGE, TIP, DESCRIPTOR = (c * 40 for c in "abcde")
WORKER = Fact(1, "w", "PairAssigned", "w", seat="w-r", role="worker", team="demo", round="one")
REVIEW = Fact(2, "r", "PairAssigned", "r", seat="R", role="reviewer", team="demo", round="one")
W, R = Binding("w", True, 1, "one"), Binding("r", True, 1, "two")
LINE_OUTSIDE = Writer(BASE, DESCRIPTOR, (Inclusion(REV, "outside"),))


def status(seq, member="w", state="handoff", **edits):
    return replace(Fact(seq, f"p{seq}", "PairHandoff", member, actor="one" if member == "w" else "two",
                        phase="finish", state=state, revision=REV, base=BASE, report=True), **edits)


def snapshot(events, bindings=(W, R), writer=LINE_OUTSIDE, now=10):
    journal = Journal("repository", "head", events[-1].seq, tuple(events), tuple(bindings))
    return pairs.evaluate(journal, writer, now)


def row(*events, bindings=(W, R), writer=LINE_OUTSIDE, now=10):
    return snapshot([WORKER, REVIEW, *events], bindings, writer, now)["rounds"][0]


def reasons(view):
    return [a["reason"] for a in view["actions"]]


class Decisions(unittest.TestCase):
    def test_one_stop_four_notes_partial_return_and_no_invented_review(self):
        story = [status(3), Fact(4, "stop", "PairBoundary", "w", actor="one", point="stop")]
        notes = [Fact(i, f"n{i}", "PairAdvice", "w", point="checkpoint") for i in range(5, 9)]
        story += notes + [status(9, "r", "blocked"), Fact(10, "start", "PairBoundary", "w", actor="one", point="start")]
        story += [Fact(i, f"o{i}", "PairOffer", "w", advice=f"n{i-6}", boundary="start") for i in range(11, 15)]
        ids = tuple(n.id for n in notes)
        # Independent counts at the observation points. The last column is
        # the advice concern only. The blocker and missing review persist.
        cases = [(4, 0, 0, None), (5, 1, 0, "check-return"), (6, 2, 0, "check-return"),
                 (7, 3, 0, "check-return"), (8, 4, 0, "check-return"), (9, 4, 0, "check-return"),
                 (10, 4, 0, "check-offers"), (11, 3, 1, "check-offers"), (12, 2, 2, "check-offers"),
                 (13, 1, 3, "check-offers"), (14, 0, 4, None)]
        subjects = set()
        for cut, held, inbox, reason in cases:
            with self.subTest(cut=cut):
                seat = replace(W, held=ids[inbox:inbox+held], inbox=ids[:inbox])
                r = row(*story[:cut-2], bindings=(seat, R))
                self.assertIn("review", reasons(r))
                self.assertEqual("blocked" in reasons(r), cut >= 9)
                self.assertEqual("decide" in reasons(r), inbox > 0)
                self.assertEqual(r["seats"][0]["inbox"], inbox)
                self.assertEqual(r["seats"][0]["availability"], "unknown")
                batches = r["seats"][0]["returns"]
                self.assertEqual([b["reason"] for b in batches], [reason] if reason else [])
                if reason:
                    self.assertEqual(len(batches[0]["items"]), held)
                    subjects.add(r["actions"][0]["subject"])
        self.assertEqual(len(subjects), 1)
        full = (replace(W, held=ids), R)
        before, blocked = (row(*story[:i], bindings=full)["actions"][0] for i in (6, 7))
        self.assertEqual(before["material"], blocked["material"])
        conflict = row(*story, bindings=full)
        self.assertIn("check-holding", reasons(conflict))
        self.assertNotIn("check-return", reasons(conflict))

    def test_either_order_repeat_resume_and_changed_ranges(self):
        first, second = status(3), status(4, "r", "reviewed")
        matched = row(first, second)
        self.assertEqual(matched["review"]["state"], "observed-match")
        self.assertIsNone(matched["ready"])
        self.assertEqual(reasons(matched), ["verify"])
        other_order = row(second, status(5))
        repeated = row(second, status(5), status(6, "r", "reviewed"), now=-200)
        self.assertEqual(other_order["material"], repeated["material"])
        self.assertEqual(repeated["material"], matched["material"])
        self.assertEqual(row(first, second, writer=replace(LINE_OUTSIDE, line=TIP))["material"], matched["material"])
        for variant in (dict(base=TIP), dict(phase="new"), dict(revision=TIP), dict(report=False), dict(base="")):
            self.assertEqual(row(first, replace(second, **variant))["review"]["state"], "unmatched")
        short = row(replace(first, revision=REV[:12]), replace(second, revision=REV[:12]))
        self.assertNotIn("verify", reasons(short))
        reverted = row(first, second, status(5, base=TIP), status(6))
        self.assertEqual(reverted["review"]["state"], "unmatched")
        resumed = status(5, state="working")
        for r in (row(first, resumed, status(6, "r", "reviewed")), row(first, second, resumed, status(6)),
                  row(first, second, resumed, status(6, base=TIP)), row(first, second, status(5, "r", "testing"))):
            self.assertNotIn("verify", reasons(r))
            self.assertEqual(r["review"]["matches"], [])

    def test_enrollment_two_reviewers_and_owner_change(self):
        reviewed = status(4, "r", "reviewed")
        pair = [status(3), reviewed]
        extra = replace(REVIEW, seq=5, id="third", member="third", seat="new")
        some = row(*pair, extra, bindings=(W, R, Binding("third", True, 1, "three")))
        self.assertEqual(some["review"], dict(state="partial", matches=["r"], required="unknown"))
        self.assertEqual(some["actions"][0]["owner"], "new")
        lone = snapshot([WORKER, status(3)], (W,))["rounds"][0]
        self.assertEqual(lone["review"]["state"], "unknown")
        self.assertEqual(reasons(lone), ["roster"])
        replaced = row(*pair, bindings=(W, replace(R, generation=2, owner="successor")))
        self.assertEqual(replaced["review"]["matches"], [])
        self.assertEqual(replaced["actions"][0]["generation"], 2)
        self.assertIn("current-owner-report", replaced["missing"])
        self.assertNotEqual(row(*pair)["material"], replaced["material"])
        self.assertEqual(row(*pair, status(5, "r", "reviewed", actor="successor"),
                             bindings=(W, replace(R, generation=2, owner="successor")))["review"]["matches"], ["r"])

    def test_no_change_handoff_cannot_inherit_another_rounds_landing(self):
        handoff = status(3, base=REV)
        self.assertEqual(pairs.candidates([WORKER, REVIEW, handoff]), [])
        old = replace(WORKER, id="old", member="old", seat="old", round="old")
        self.assertEqual(pairs.candidates([old, status(2, "old"), WORKER, handoff]), [REV])
        for state in ("indirect", "accepted", "satisfied", "unknown"):
            writer = Writer(TIP, DESCRIPTOR, (Inclusion(REV, state),))
            active = row(handoff, status(4, "r", "working"), writer=writer)
            self.assertEqual(active["integration"]["state"], "no-change")
            self.assertEqual([p["cleanup"] for p in active["seats"]], ["open", "open"])
            self.assertEqual(reasons(active), ["review"])
            finished = row(handoff, status(4, "r", "reviewed", base=REV), writer=writer)
            self.assertEqual(finished["review"]["state"], "observed-match")
            self.assertEqual(reasons(finished), ["observe"])

    def test_cleanup_does_not_answer_inclusion_and_each_owner_can_close_independently(self):
        landing = Writer(TIP, DESCRIPTOR, (Inclusion(REV, "accepted", MERGE, BASE, MERGE, DESCRIPTOR),))
        events = [status(3), status(4, "r", "reviewed")]
        before = row(*events)
        self.assertEqual(before["integration"]["state"], "outside")
        for seat, closing, expected in [(W, (), ["due", "due"]), (replace(W, active=False), (status(5, state="closed"),),
                                                                  ["closed", "due"])]:
            r = row(*events, *closing, bindings=(seat, R), writer=landing)
            self.assertEqual([p["cleanup"] for p in r["seats"]], expected)
            self.assertEqual(r["integration"]["after"], MERGE)
            self.assertNotIn("verify", reasons(r))
        events += [status(5, state="closed"), status(6, "r", "closed")]
        both = (replace(W, active=False), replace(R, active=False))
        r = row(*events, bindings=both, writer=landing)
        self.assertEqual(r["actions"], [])
        self.assertTrue(r["closed"])
        self.assertEqual(row(*events, bindings=both)["integration"]["state"], "outside")
        self.assertEqual(row(*events[:-2]), before, "an earlier observation cannot learn a future receipt")

    def test_missing_writer_keeps_a_return_concern_and_missing_queue_does_not_claim_delivery(self):
        events = [WORKER, REVIEW, status(3), Fact(4, "s", "PairBoundary", "w", actor="one", point="stop"),
                  Fact(5, "n", "PairAdvice", "w", point="checkpoint")]
        unavailable = Writer("", "", problem="writer-unavailable")
        view = snapshot(events, (replace(W, held=("n",)), R), unavailable)
        self.assertIn("check-return", reasons(view["rounds"][0]))
        self.assertEqual(commands.overview(view).code, 3)
        for bindings in ((W, R), (replace(W, held=("n",), generation=2, owner="new"), R)):
            view = snapshot(events, bindings, unavailable)
            self.assertIn("check-holding", reasons(view["rounds"][0]))
            self.assertNotIn("check-return", reasons(view["rounds"][0]))

    def test_resumed_work_retracts_stop_and_post_stop_report_keeps_return_check(self):
        stop = Fact(3, "stop", "PairBoundary", "w", actor="one", point="stop")
        working = status(4, state="working")
        note = Fact(5, "n5", "PairAdvice", "w", point="checkpoint")
        # A note arriving after work resumed needs neither a return check nor an offer check.
        after_resume = row(stop, working, note, bindings=(replace(W, held=("n5",)), R))
        self.assertEqual(after_resume["seats"][0]["returns"], [])
        self.assertEqual(reasons(after_resume), ["observe"])
        # Resuming work after a post-stop note retracts the return check rather than claiming partial offers.
        resumed_later = row(stop, replace(note, seq=4), replace(working, seq=5), bindings=(replace(W, held=("n5",)), R))
        self.assertEqual(resumed_later["seats"][0]["returns"], [])
        self.assertEqual(reasons(resumed_later), ["observe"])
        # A stop followed by a review report (no active work resumed, no new boundary) keeps check-return.
        r_stop = Fact(3, "rstop", "PairBoundary", "r", actor="two", point="stop")
        r_done = status(4, "r", "reviewed")
        r_note = Fact(5, "rn5", "PairAdvice", "r", point="checkpoint")
        after_review = row(r_stop, r_done, r_note, bindings=(W, replace(R, held=("rn5",))))
        self.assertEqual([b["reason"] for b in after_review["seats"][1]["returns"]], ["check-return"])

    def test_closed_worker_does_not_mask_an_active_worker_in_the_same_round(self):
        second = replace(WORKER, seq=5, id="w2", member="w2", seat="w2")
        r = row(status(3, state="working"), status(4, state="closed"), second, status(6, "w2", actor="three"),
                bindings=(replace(W, active=False), R, Binding("w2", True, 1, "three")))
        self.assertEqual(r["review"]["state"], "unmatched")
        self.assertEqual(r["integration"]["incoming"], REV)
        self.assertEqual(r["integration"]["state"], "outside")
        self.assertEqual(reasons(r), ["review"])

    def test_one_read_move_is_quiet_then_a_stalled_move_needs_a_check(self):
        move = Fact(3, "move", "PairMove", "r", at=10_000)
        active = (W, replace(R, moving=move.id))
        initial = row()
        for age in (0, 1491, 2148, 3240, 59_999):
            recent = row(move, bindings=active, now=move.at + age)
            self.assertEqual(recent["seats"][1]["moving"], move.id)
            self.assertNotIn("check-move", reasons(recent))
            self.assertEqual(initial["material"], recent["material"])
        for age in (-1, 60_000, 600_000):
            stale = row(move, bindings=active, now=move.at + age)
            self.assertEqual(reasons(stale), ["check-move"])
            self.assertNotEqual(initial["material"], stale["material"])
        checked = Fact(4, "checked", "PairMoveChecked", "r", at=13_500, state="moved")
        self.assertEqual(row(move, checked, now=99_000)["material"], initial["material"])
        working = row(move, status(4, state="blocked"), bindings=active, now=11_000)
        self.assertEqual(reasons(working), ["blocked"])

    def test_missing_move_evidence_is_visible_without_an_invented_sequence(self):
        result = snapshot([WORKER, REVIEW], (replace(W, moving="missing"), R))
        self.assertEqual(result["coverage"]["gaps"], ["move"])
        item, = [a for a in result["comingUp"]["rows"] if a["reason"] == "check-move"]
        self.assertEqual(item["since"], 0)
        self.assertEqual(commands.overview(result).code, 3)

    def test_unchecked_move_and_separate_closed_assignment(self):
        started = Fact(3, "move", "PairMove", "w")
        self.assertIn("check-move", reasons(row(started, bindings=(replace(W, moving="move"), R))))
        checked = Fact(4, "done", "PairMoveChecked", "w", state="unchanged")
        self.assertEqual(reasons(row(started, checked)), ["observe"])
        other = replace(WORKER, seq=6, id="next", member="next", round="two")
        result = snapshot([WORKER, started, checked, status(5, state="closed"), other],
                          (replace(W, active=False), Binding("next", True, 2, "other")))
        self.assertEqual([r["closed"] for r in result["rounds"]], [False, True])
        self.assertIsNone(result["rounds"][0]["seats"][0]["progress"])


def receipt(satisfied=False):
    check = "already-reachable" if satisfied else "passed"
    return dict(submission="land-candidate/" + REV, descriptor=DESCRIPTOR, before=BASE,
                kind="SubmissionSatisfied" if satisfied else "CommitLanded",
                state="satisfied" if satisfied else "accepted", candidate=REV if satisfied else MERGE,
                after=BASE if satisfied else MERGE, evidence=dict(checkedBase=BASE, alreadyReachable=satisfied,
                candidate=MERGE, integrity=dict(status=check, errors=0)))


def authority():
    result = Mock(spec=["look", "receipt", "ancestor", "current_revision", "mode"])
    result.mode.return_value = {"ref": None}
    result.current_revision.side_effect = lambda revision: revision
    result.look.return_value = {LINE: (TIP, None), JOURNAL: (DESCRIPTOR, dict(after=TIP))}
    result.ancestor.return_value = True
    result.receipt.return_value = receipt()
    return result


class WriterEvidence(unittest.TestCase):
    def test_a_merge_satisfaction_indirect_and_unknown_are_distinct(self):
        a = authority()
        for doc, included, expected in [(receipt(), True, "accepted"), (receipt(True), True, "satisfied"),
                                        (None, True, "indirect"), (None, False, "outside"), (receipt(), False, "conflict"),
                                        (dict(receipt(), candidate=TIP), True, "conflict"), ({}, True, "unknown")]:
            a.receipt.return_value, a.ancestor.return_value = doc, included
            result = source.writer(a, [REV]).results[0]
            self.assertEqual(result.state, expected)
            a.receipt.assert_called_with("land-candidate/" + REV)
        for field, value in (("status", "pending"), ("errors", 1)):
            a.receipt.return_value = receipt()
            a.receipt.return_value["evidence"]["integrity"][field] = value
            self.assertEqual(source.writer(a, [REV]).results[0].state, "conflict")

    def test_a_closed_receipt_disagreement_is_local_but_an_open_one_still_matters(self):
        landing = Writer(TIP, DESCRIPTOR, (Inclusion(REV, "conflict"),))
        events = [WORKER, REVIEW, status(3), status(4, "r", "reviewed")]
        active = snapshot(events, writer=landing)
        self.assertEqual(active["coverage"]["gaps"], ["writer-conflict"])
        both = snapshot(events, writer=replace(landing, unknown_bases=(BASE,)))
        self.assertEqual(both["coverage"]["gaps"], ["writer-base-unknown", "writer-conflict"])
        self.assertEqual(reasons(active["rounds"][0]), ["check-writer"])
        for missing in (landing, Writer("", "", problem="writer-moved")):
            self.assertEqual(reasons(row(status(3), writer=missing)), ["check-writer", "review"])
            solo = snapshot([WORKER, status(3)], (W,), missing)
            self.assertEqual(reasons(solo["rounds"][0]), ["check-writer", "roster"])
        events += [status(5, state="closed"), status(6, "r", "closed")]
        view = snapshot(events, (replace(W, active=False), replace(R, active=False)), landing)
        past, = view["rounds"]
        self.assertIn("writer-conflict", past["missing"])
        self.assertEqual((past["actions"], view["coverage"]["gaps"]), ([], []))
        self.assertEqual(commands.overview(view).code, 0)

    def test_replaced_history_reaches_private_children_but_not_an_ordinary_stack(self):
        a = authority()
        a.mode.return_value = dict(ref=DESCRIPTOR, excluded=[MERGE])
        a.receipt.return_value = None
        a.ancestor.side_effect = lambda old, new: (old, new) == (MERGE, BASE)
        events = [WORKER, REVIEW, status(3), status(4, "r", "reviewed")]
        work = Journal("demo", "head", 4, tuple(events), (W, R))
        self.assertEqual(pairs.open_bases(work), [BASE])
        moved = source.writer(a, [REV], pairs.open_bases(work))
        self.assertEqual(moved.replaced_bases, (BASE,))
        self.assertEqual(reasons(row(*events[2:], writer=moved)), ["move"])
        self.assertEqual(reasons(row(status(3), writer=moved)), ["move"])
        a.ancestor.return_value, a.ancestor.side_effect = False, None
        normal = source.writer(a, [REV], [BASE])
        self.assertEqual(reasons(row(*events[2:], writer=normal)), ["verify"])
        a.ancestor.side_effect = [False, OSError("missing base")]
        uncertain = source.writer(a, [REV], [BASE])
        self.assertEqual(reasons(row(*events[2:], writer=uncertain)), ["check-writer"])
        a.mode.side_effect = [dict(ref=BASE), dict(ref=TIP)]
        self.assertEqual(source.writer(a, [], [BASE]).problem, "writer-moved")

    def test_moving_line_and_unrelated_descriptors_cannot_establish_inclusion(self):
        a = authority()
        a.ancestor.side_effect = lambda old, new: old != DESCRIPTOR
        self.assertEqual(source.writer(a, [REV]).results[0].state, "conflict")
        a.look.side_effect = [a.look.return_value, {LINE: (BASE, None), JOURNAL: (REV, dict(after=BASE))}]
        self.assertEqual(source.writer(a, [REV]), Writer(TIP, DESCRIPTOR, problem="writer-moved"))
        a.look.side_effect = OSError("private")
        self.assertEqual(source.writer(a, [REV]).problem, "writer-unavailable")


def answer(data, *words):
    out = []
    with patch.object(source, "read", return_value=data):
        code = run.run(["pairs", "desk", *words], out=out.append)
    return code, out[0]


class Interface(unittest.TestCase):
    def test_five_sections_survive_a_full_board_and_an_unavailable_source(self):
        events, bindings = [], []
        for i in range(11):
            member = f"a{i}"
            events.append(replace(WORKER, id=member, member=member, seq=i+1, seat=member, round=str(i)))
            bindings.append(replace(W, member=member))
        data = snapshot(events, bindings, Writer("", "", problem="writer-unavailable"))
        code, text = answer(data)
        self.assertEqual(code, 3)
        self.assertLessEqual(len(text.splitlines()), 15)
        titles = ["Needs you", "Working", "Ready to land", "Coming up", "Watcher questions"]
        self.assertEqual(sorted(titles, key=text.index), titles)
        self.assertIn("#11  a10", answer(data, "--full")[1])
        self.assertNotIn("PairAssigned", text)
        self.assertEqual(json.loads(answer(data, "--json")[1]), data)
        self.assertEqual(run.TABLE["pairs desk"].kind, run.ASK)
        busy = snapshot(
            [e for i in range(7) for e in (
                replace(WORKER, id=f"w{i}", member=f"w{i}", seq=2*i+1, seat=f"w{i}", round=str(i)),
                replace(status(2*i+2, member=f"w{i}", state="blocked"), id=f"h{i}"))],
            [replace(W, member=f"w{i}") for i in range(7)],
            Writer("", "", problem="writer-unavailable"))
        busy_code, busy_text = answer(busy)
        self.assertEqual(busy_code, 3)
        self.assertLessEqual(len(busy_text.splitlines()), 15)
        self.assertEqual(sorted(titles, key=busy_text.index), titles)
        self.assertIn("4 more checks with --full", busy_text)
        quiet = snapshot([WORKER, REVIEW, status(3, state="working"), Fact(4, "n4", "PairAdvice", "w", point="checkpoint")],
                         (replace(W, held=("n4",)), R), Writer(BASE, DESCRIPTOR))
        quiet_code, quiet_text = answer(quiet)
        self.assertEqual(quiet_code, 0)
        self.assertIn("Coming up  No immediate check.", quiet_text)
        self.assertNotIn("Recheck at the next report", quiet_text)
        room = Mock()
        room.board.return_value = []
        with patch.object(source, "read", side_effect=AssertionError), patch("factory.services.pairs.Pairs", return_value=room):
            run.run(["pairs", "--", "desk"], out=lambda line: None)
        room.board.assert_called_once_with("desk")

    def test_new_unclaimed_checks_precede_ongoing_work_and_repeat_reports_do_not_jump(self):
        events, owners = [], []
        for i, name in enumerate(("alfa", "bravo", "charlie", "zulu", "busy")):
            w, r, start = f"w{i}", f"r{i}", i * 4
            events += [replace(WORKER, id=w, member=w, seq=start+1, seat=w, round=name),
                       replace(REVIEW, id=r, member=r, seq=start+2, seat=r, round=name),
                       status(start+3, w, actor="one"),
                       status(start+4, r, "working" if name == "busy" else "reviewed")]
            owners += [replace(W, member=w), replace(R, member=r)]

        def upcoming():
            return snapshot(events, owners)["comingUp"]
        checks = upcoming()
        self.assertEqual([x["members"][0]["round"] for x in checks["rows"]],
                         ["zulu", "charlie", "bravo", "alfa", "busy"])
        self.assertEqual(checks["hidden"], 2)
        events.append(status(21, "r0", "reviewed"))
        self.assertEqual(upcoming(), checks)
        code, full = answer(snapshot(events, owners), "--full")
        self.assertEqual(code, 0)
        self.assertIn("More checks\nalfa  w0", full)
        self.assertIn("busy  r4", full)
        missing = snapshot(events, owners[:-1])["comingUp"]["rows"][0]
        self.assertEqual((missing["priority"], missing["members"][0]["owner"]), ("unassigned", None))

    def test_a_shared_wait_is_one_row_and_keeps_each_subject_in_full(self):
        events, owners = [], []
        for i in range(6):
            w, r = f"w{i}", f"r{i}"
            events.extend([replace(WORKER, id=w, member=w, seq=4*i+1, seat=w, round=w),
                           replace(REVIEW, id=r, member=r, seq=4*i+2, seat=r, round=w),
                           status(4*i+3, w, actor="one"), status(4*i+4, r, "reviewed")])
            owners.extend([replace(W, member=w), replace(R, member=r)])
        j = Journal("repo", "head", 24, tuple(events), tuple(owners))
        for writer, hold, reason in [(replace(LINE_OUTSIDE, paused=True), False, "writer-paused"),
                                     (LINE_OUTSIDE, True, "landing-hold"),
                                     (replace(LINE_OUTSIDE, replaced_bases=(BASE,)), False, "move"),
                                     (Writer(TIP, DESCRIPTOR, (Inclusion(REV, "accepted"),)), False, "cleanup"),
                                     (Writer("", "", problem="writer-unavailable"), False, "check-writer")]:
            view = pairs.evaluate(j, writer, 1, landing_hold=hold)
            item, = view["comingUp"]["rows"]
            self.assertEqual(item["reason"], reason)
            self.assertEqual(view["comingUp"]["hidden"], 0)
            self.assertEqual(len(item["members"]), 12 if reason == "cleanup" else 6)
            self.assertIn("6 rounds", answer(view)[1])
        with patch.object(source, "read", return_value=view) as read:
            run.run(["pairs", "desk", "--landing-hold"], out=lambda _: None)
            read.assert_called_once_with(commands.ROOT, landing_hold=True)
        self.assertEqual(pairs.evaluate(j, LINE_OUTSIDE, 1)["comingUp"]["hidden"], 3)

    def test_unassigned_member_sets_priority_even_when_it_sorts_last(self):
        writer = Writer("", "", problem="writer-unavailable")
        for name in ("aaa", "zzz"):
            events = [WORKER, status(2),
                      replace(WORKER, id="old", member="old", seat="old", team=name, seq=3),
                      replace(REVIEW, team=name, seq=4), status(5, "old"), status(6, "old", "closed")]
            view = snapshot(events, (W, Binding("old", False), R), writer)
            group = view["comingUp"]["rows"][0]
            self.assertEqual((group["reason"], group["priority"]), ("check-writer", "unassigned"))
            self.assertEqual({m["owner"] for m in group["members"]}, {"w-r", None})

    def test_new_writer_changes_on_old_handoffs_survive_three_newer_checks(self):
        events, owners = [], []
        for i in range(5):
            w, r = f"w{i}", f"r{i}"
            base = TIP if i == 1 else BASE
            rev = MERGE if i == 0 else REV
            events.extend([replace(WORKER, id=w, member=w, seq=4*i+1, seat=w, round=w),
                           replace(REVIEW, id=r, member=r, seq=4*i+2, seat=r, round=w),
                           status(4*i+3, w, actor="one", revision=rev, base=base),
                           status(4*i+4, r, "reviewed", revision=rev, base=base)])
            owners.extend([replace(W, member=w), replace(R, member=r)])
        writer = Writer(MERGE, DESCRIPTOR, (Inclusion(MERGE, "accepted"), Inclusion(REV, "outside")),
                        replaced_bases=(TIP,))
        view = snapshot(events, owners, writer)
        coming = view["comingUp"]
        self.assertEqual([a["reason"] for a in coming["rows"][:3]], ["move", "cleanup", "verify"])
        self.assertEqual(coming["rows"][2]["members"][0]["round"], "w4")
        self.assertEqual(coming["hidden"], 2)
        self.assertIn("2 more checks with --full", answer(view)[1])

    def test_empty_and_unreadable_are_different(self):
        valid = pairs.evaluate(Journal("repo", "here", 0), LINE_OUTSIDE, 0)
        self.assertEqual(valid["coverage"]["roster"], "empty")
        self.assertEqual(answer(valid)[0], 0)
        work = Mock(spec=["ask"])
        work.ask.side_effect = itl_work.Unavailable("private")
        result = pairs.evaluate(source.journal(work, "repo"), LINE_OUTSIDE, 0)
        self.assertEqual(result["coverage"]["roster"], "unknown")
        self.assertNotIn("private", answer(result, "--json")[1])
        self.assertEqual(answer(result)[0], 3)


class Pages(unittest.TestCase):
    def test_reject_reordered_or_inconsistent_history(self):
        with self.assertRaises(ValueError):
            source.page(dict(events=[{"seq": 4}, {"seq": 3}], after=3), 1, 4)
        with self.assertRaises(ValueError):
            source.page(dict(events=[{"seq": 4}], after=1), 1, 4)
        work = Mock(spec=["ask"])
        work.ask.return_value = dict(head="1"*64, seq=5, answers=[dict(events=4, paused=False)] + [{}]*8)
        self.assertEqual(source.journal(work, "repo").problem, "journal-unavailable")

    def test_mutable_reads_retry_once_even_when_only_the_head_moves(self):
        event = Fact(1, "a", "PairAssigned", "a", seat="s", team="t", round="r", role="log")
        cut = Journal("repository", "1"*64, 1, (event,))
        work = Mock(spec=["ask"])
        work.ask.return_value = dict(head="2"*64, seq=1, answers=[{}]*3)
        with patch.object(source, "history", return_value=(cut, {})) as read:
            result = source.journal(work, "repository")
        self.assertEqual(read.call_count, 2)
        self.assertEqual(result.problem, "journal-moved")
        self.assertEqual(result.bindings, ())
        self.assertEqual(pairs.evaluate(result, LINE_OUTSIDE, 0)["coverage"]["roster"], "unknown")

    def test_immutable_pages_end_at_the_first_sequence(self):
        def reply(seq, first, extra):
            answers = [dict(events=seq, paused=False, consumers=[])]
            for kind in source.KINDS if first else ["PairAssigned"]:
                rows = [dict(seq=i, event=dict(kind=kind, id=f"{i:064x}", version=1, actor=itl_work.agent("codex", "demo"),
                                               data=dict(seat="s", team="t", round=f"r{i}", role="log")),
                             recorded=dict(at=i)) for i in extra] if kind == "PairAssigned" else []
                answers.append(dict(events=rows, after=1 if first and rows else None))
            return dict(head=f"{seq:064x}", seq=seq, answers=answers)
        work = Mock(spec=["ask"])
        work.ask.side_effect = [reply(2, True, [1]), reply(3, False, [2, 3])]
        cut, _ = source.history(work, "repo", None)
        self.assertEqual((cut.seq, [e.seq for e in cut.events]), (2, [1, 2]))


@cost("tool")
class StandIn(test_pairs.Sandbox):
    def begin(self):
        self.note = self.file
        self.agent = self.room("private-worker")
        self.other = self.root / "other"
        self.other.mkdir()
        self.peer = self.room("private-reviewer", self.other)
        self.member = self.agent.join("editor", "worker", "alpha", "run")
        self.peer.join("checker", "reviewer", "alpha", "run")
        self.work = self.agent.work
        self.repository = (self.root / ".git/itl/repository").read_text().strip()

    @cost("tool")
    def test_rebuild_and_tail_agree_through_replacement_deferral_and_retirement(self):
        self.begin()
        self.agent.check("stop")
        previous = None

        def inspect(held, inbox, checkpoint):
            nonlocal previous
            with patch.object(source, "PAGE", 1):
                full = source.journal(self.work, self.repository)
                tail = source.journal(self.work, self.repository, previous)
            self.assertEqual(full.problem, "")
            self.assertEqual(tail, full)
            previous = full
            view = pairs.evaluate(full, LINE_OUTSIDE, 5)
            self.assertEqual(view, pairs.evaluate(tail, LINE_OUTSIDE, 5))
            seat = view["rounds"][0]["seats"][0]
            self.assertEqual((sum(seat["held"].values()), seat["inbox"], seat["held"]["checkpoint"]),
                             (held, inbox, checkpoint))
            self.assertEqual(view["coverage"]["gaps"], [])

        note = self.peer.leave("editor", "scope", self.note)[0]
        inspect(1, 0, 1)
        self.peer.withdraw(note)
        inspect(0, 0, 0)
        self.peer.leave("editor", "scope", self.note)
        self.note.write_text("changed")
        fresh = self.peer.leave("editor", "scope", self.note)[0]
        inspect(1, 0, 1)
        self.assertEqual(self.agent.check("start")[0]["ids"], [fresh])
        inspect(0, 1, 0)
        self.agent.decide(fresh, "defer", reason=self.note, until="stop")
        inspect(1, 0, 0)
        deferred = pairs.evaluate(previous, LINE_OUTSIDE, 5)["rounds"][0]["history"][-1]
        self.assertEqual(deferred["deferredFrom"], "decision-" + fresh)
        later = self.agent.check("stop")[0]["ids"][0]
        self.assertNotEqual(later, fresh)
        self.agent.decide(later, "adopt")
        inspect(0, 0, 0)
        self.agent.close()
        self.agent.join("editor", "worker", "beta", "new")
        cut = source.journal(self.work, self.repository, previous)
        self.assertEqual(cut, source.journal(self.work, self.repository))
        self.assertEqual(cut.bindings[-1].held, ())
        self.assertFalse(cut.bindings[0].active)

    @cost("tool")
    def test_observer_never_reads_prose_delivers_or_changes_the_checkout(self):
        self.begin()
        with patch("factory.services.pair_moves.verify_scope"):
            self.agent.status("handoff", "finish", REV, BASE, self.note)
        self.agent.check("stop")
        self.peer.leave("editor", "private-topic", self.note)
        before = self.work.ask({"status": {}})
        reader = authority()
        actual = source.itl_work.Work
        def read_only(root):
            reader = Mock(spec=["ask"])
            reader.ask.side_effect = actual(root).ask
            return reader
        def files():
            return {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        snapshot_before = files()
        with (patch.object(source, "LocalAuthority", return_value=reader),
              patch.object(source.itl_work, "Work", side_effect=read_only),
              patch.object(Notes, "read", side_effect=AssertionError),
              patch.object(source.time, "time_ns", return_value=50)):
            first = source.read(self.root)
            self.assertEqual(first, source.read(self.root))
        self.assertEqual(before, self.work.ask({"status": {}}))
        self.assertEqual(snapshot_before, files())
        self.assertEqual(first["coverage"]["gaps"], [])
        self.assertEqual(first["rounds"][0]["actions"][0]["reason"], "check-return")
        self.assertEqual(reader.receipt.call_count, 2)
        for private in (self.note.read_text(), "private-topic", "private-worker", "private-reviewer",
                        str(self.root), source.pairing.session(self.agent.actor), test_pairs.pairs.digest(self.note.read_bytes())):
            self.assertNotIn(private, json.dumps(first))
            self.assertNotIn(private, answer(first, "--full")[1])

    @cost("tool")
    def test_value_only_owner_change_between_reads_expires_the_previous_report(self):
        self.begin()
        self.agent.status("working", "finish", REV)
        before = source.journal(self.work, self.repository)
        other = self.room("replacement")
        actual = self.work.ask
        def ask(*questions):
            if "value" in questions[0] and not getattr(ask, "replaced", False):
                ask.replaced = True
                other.join("editor", "worker", "alpha", "run", replace=self.member)
            return actual(*questions)
        with patch.object(self.work, "ask", side_effect=ask):
            result = source.journal(self.work, self.repository, before)
        self.assertEqual(result.problem, "")
        self.assertEqual(before.seq, result.seq)
        self.assertNotEqual(before.head, result.head)
        self.assertEqual(result.bindings[0].generation, 2)
        self.assertEqual(result, source.journal(self.work, self.repository))
        view = pairs.evaluate(result, LINE_OUTSIDE, 10)
        self.assertFalse(view["rounds"][0]["seats"][0]["current"])


if __name__ == "__main__":
    unittest.main()
