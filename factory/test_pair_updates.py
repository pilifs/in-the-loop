"""Terminal work updates from invented observations, including early closure and overlapping rounds."""
from dataclasses import replace
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.python import itl_work
from factory import run
from factory.commands.pairs import update_lines
from factory import test_pairs_desk as desk
from factory.base import pairing
from factory.base.refs import key
from factory.services import pair_evidence as evidence, pair_updates as source
from factory.rules import pair_updates as updates
from factory.rules.pairs import Binding, Fact, Inclusion, Journal, Writer

BASE, HEAD, OTHER, LINE, JOURNAL = (c * 40 for c in "abcde")
WORKER = Fact(1, "w", "PairAssigned", "w", actor="one", seat="Cedar", role="worker", team="wood", round="first")
REVIEWER = replace(WORKER, seq=2, id="r", member="r", actor="two", role="reviewer", seat="Oak")
W = Binding("w", True, 1, "one", active_generation=1)
R = Binding("r", True, 1, "two", active_generation=1)
HAND = Fact(3, "h", "PairHandoff", "w", actor="one", phase="part", state="handoff", base=BASE, revision=HEAD, report=True)
REVIEW = replace(HAND, seq=4, id="v", member="r", actor="two", state="reviewed")
CLOSE_W = Fact(5, "cw", "PairHandoff", "w", actor="one", state="closed")
CLOSE_R = replace(CLOSE_W, seq=6, id="cr", member="r", actor="two")
LEFT_W = Binding("w", False)
LEFT_R = Binding("r", False)
OUTSIDE = Writer(LINE, JOURNAL, (Inclusion(HEAD, "outside"),))
LANDED = Writer(LINE, JOURNAL, (Inclusion(HEAD, "accepted", LINE, BASE, LINE, JOURNAL),))


def journal(*events, bindings=(W, R), **changes):
    return replace(Journal("repo", "1" * 64, 10, (WORKER, REVIEWER, *events), bindings), **changes)


def rows(cut, writer=OUTSIDE, issues=None):
    return updates.board(updates.prepare(cut), writer, 123, issues)["updates"]


def row(*events, writer=OUTSIDE, **options):
    result, = rows(journal(*events, **options), writer)
    return result


class Notices(unittest.TestCase):
    def test_review_and_inclusion_are_independent(self):
        self.assertEqual(row()["kind"], "active")
        self.assertEqual(row(HAND)["kind"], "handoff")
        match = row(HAND, REVIEW)
        self.assertEqual(match["kind"], "reviewed")
        self.assertIn("outside", match["message"])
        for state in ("accepted", "satisfied", "indirect"):
            writer = replace(LANDED, results=(Inclusion(HEAD, state),))
            for reports in [(HAND,), (HAND, REVIEW)]:
                item = row(*reports, writer=writer)
                self.assertEqual((item["kind"], item["integration"]), ("included", state))
                self.assertIn(HEAD[:12] + " is on the line", item["message"])
                self.assertNotIn("approved", str(item))

    def test_inclusion_preserves_open_review_and_support_blocker(self):
        extra = replace(REVIEWER, seq=5, member="l", id="l", actor="third", seat="Pine")
        bindings = (W, R, Binding("l", True, 1, "third"))
        partial = row(HAND, REVIEW, extra, bindings=bindings, writer=LANDED)
        self.assertEqual(partial["review"], "partial")
        for item in [row(HAND, writer=LANDED), partial]:
            self.assertIn("on the line", item["message"])
            self.assertIn("Review still open", item["message"])
        self.assertNotIn("still open", row(HAND, REVIEW, writer=LANDED)["message"])
        log = replace(extra, role="log")
        blocker = replace(HAND, seq=6, id="issue", member="l", actor="third", state="blocked")
        for writer in (LANDED, OUTSIDE):
            item = row(HAND, REVIEW, log, blocker, bindings=bindings, writer=writer)
            self.assertEqual((item["open"], item["kind"]), (["Cedar", "Oak"], "blocked"))
            self.assertIn("Pine", item["message"])
            self.assertEqual("on the line" in item["message"], writer == LANDED)

    def test_only_the_independent_location_survives_incomplete_scope(self):
        for line, word in [(LANDED, "on the line"), (OUTSIDE, "outside the line")]:
            for item in [row(replace(HAND, base=""), REVIEW, writer=line),
                         row(replace(HAND, report=False), REVIEW, writer=line),
                         row(HAND, REVIEW, writer=replace(line, unknown_bases=(BASE,)))]:
                self.assertEqual((item["kind"], item["integration"]), ("check", line.results[0].state))
                self.assertIn(word, item["message"])
        for state in ("unknown", "conflict"):
            item = row(HAND, writer=replace(LANDED, results=(Inclusion(HEAD, state),), unknown_bases=(BASE,)))
            self.assertNotIn("on the line", item["message"])

    def test_uncertain_base_contradicted_handoff_and_rechecks_withhold_success(self):
        cut = updates.prepare(journal(HAND, REVIEW))
        for change, visible in [(lambda r: r.update(baseReplaced=None), True),
                                (lambda r: r["review"].update(state="no-current-handoff"), True),
                                (lambda r: r["seats"][0]["progress"].update(revision=OTHER), False),
                                (lambda r: r["actions"].append(dict(reason="check-binding")), False),
                                (lambda r: r["actions"].append(dict(reason="check-writer")), False)]:
            view = updates.pairs.evaluate(cut, LANDED, 0)
            change(view["rounds"][0])
            with patch.object(updates.pairs, "evaluate", return_value=view):
                item, = updates.board(cut, LANDED, 0)["updates"]
            self.assertEqual(item["kind"], "check")
            self.assertEqual("on the line" in item["message"], visible)

    def test_new_worker_keeps_a_previous_location_separate_until_a_new_handoff(self):
        new = replace(WORKER, seq=6, id="new", member="new", actor="three", seat="Pine")
        work = replace(HAND, seq=7, id="work", member="new", actor="three", state="working", revision=OTHER)
        bindings = (LEFT_W, R, replace(W, member="new", owner="three"))
        story = (HAND, REVIEW, CLOSE_W, new, work)
        for line, word in [(LANDED, "on the line"), (OUTSIDE, "outside the line")]:
            item = row(*story, bindings=bindings, writer=line)
            self.assertEqual((item["kind"], item["handoff"], item["integration"]), ("active", None, None))
            self.assertEqual(item["earlierHandoff"]["revision"], HEAD)
            self.assertIn("Pine working", item["message"])
            self.assertIn("Earlier handoff (Cedar)", item["message"])
            self.assertIn(word, item["message"])
        next_hand = replace(work, seq=8, id="next", state="handoff")
        for extra in [(next_hand,), (next_hand, replace(work, id="again", seq=9))]:
            self.assertNotIn(HEAD[:12], str(row(*story, *extra, bindings=bindings, writer=LANDED)))

    def test_close_in_either_order_and_keep_the_remaining_owner(self):
        for close, bindings, remaining in [(CLOSE_W, (LEFT_W, R), "Oak"), (CLOSE_R, (W, LEFT_R), "Cedar")]:
            cut = journal(HAND, REVIEW, close, bindings=bindings)
            self.assertEqual(updates.writer_inputs(updates.prepare(cut)), ([HEAD], [BASE]))
            self.assertEqual(rows(cut)[0]["kind"], "handoff")
            self.assertEqual(rows(cut, LANDED)[0]["open"], [remaining])
            self.assertEqual(rows(cut, LANDED)[0]["kind"], "included")
            for field in ("replaced_bases", "unknown_bases"):
                self.assertEqual(rows(cut, replace(LANDED, **{field: (BASE,)}))[0]["kind"], "check")
        done = journal(HAND, REVIEW, CLOSE_W, CLOSE_R, bindings=(LEFT_W, LEFT_R))
        self.assertEqual(rows(done), [])
        self.assertEqual(updates.writer_inputs(updates.prepare(done)), ([], []))
        self.assertEqual(rows(journal(HAND, CLOSE_R, replace(CLOSE_W, seq=7), bindings=(LEFT_W, LEFT_R))), [])

    def test_next_assignment_and_support_do_not_take_over_the_old_round(self):
        log = replace(WORKER, seq=7, member="l", id="l", role="log", actor="support", seat="Log")
        new = replace(WORKER, seq=8, member="n", id="n", round="second", actor="three")
        bindings = (LEFT_W, R, Binding("l", True, 1, "support"), Binding("n", True, 2, "three"))
        cut = journal(HAND, REVIEW, CLOSE_W, log, new, bindings=bindings)
        self.assertEqual([(r["kind"], r["open"]) for r in rows(cut, LANDED)],
                         [("included", ["Oak"]), ("active", ["Cedar"])])
        self.assertEqual(rows(journal(HAND, CLOSE_W, CLOSE_R, log, bindings=(LEFT_W, LEFT_R, bindings[2]))), [])

    def test_replacement_even_at_equal_sequence_never_revives_old_work(self):
        owner = replace(W, owner="new", generation=2)
        fresh = replace(HAND, actor="new")
        for events in [(), (HAND,), (fresh, replace(HAND, seq=5, id="old"))]:
            cut = journal(*events, bindings=(owner, R))
            self.assertEqual(updates.writer_inputs(updates.prepare(cut)), ([], []))
            self.assertEqual(rows(cut, LANDED)[0]["kind"], "check")
        self.assertEqual(row(fresh, bindings=(owner, R))["kind"], "handoff")
        replaced = replace(CLOSE_W, actor="new")
        self.assertEqual(row(HAND, replaced, bindings=(LEFT_W, R), writer=LANDED)["kind"], "check")
        self.assertEqual(row(fresh, replaced, bindings=(LEFT_W, R), writer=LANDED)["kind"], "included")

    def test_silent_replacement_keeps_the_open_seat_and_generation(self):
        def change(actor, generation):
            return row(bindings=(replace(W, owner=actor, generation=generation), R))

        silent = change("new", 2)
        self.assertEqual((silent["open"], silent["uncertain"], silent["kind"]), (["Cedar", "Oak"], [], "check"))
        self.assertNotEqual(silent["material"], change("new", 3)["material"])
        self.assertNotEqual(silent["material"], change("another", 2)["material"])
        self.assertNotEqual(change("", 2)["material"], change("", 3)["material"])

    def test_move_grace_lasts_only_until_the_desk_would_ask_for_a_check(self):
        def moving(at, now=61000):
            event = Fact(4, "move", "PairMove", "w", at=at, actor="one")
            cut = updates.prepare(journal(HAND, event, bindings=(replace(W, moving="move"), R)))
            return updates.board(cut, LANDED, now)["updates"][0]

        self.assertEqual(moving(1001)["kind"], "active")
        for at in (1000, 0, 61001):
            self.assertEqual(moving(at)["kind"], "check")

    def test_missing_worker_evidence_and_blocker_are_both_visible(self):
        blocked = replace(REVIEW, state="blocked")
        second = replace(WORKER, seq=5, member="x", id="x", seat="Pine", actor="three")
        for item in [row(blocked, CLOSE_W, bindings=(LEFT_W, R)),
                     row(blocked, second, bindings=(W, R, Binding("x", True, 1, "three")))]:
            self.assertEqual(item["kind"], "check")
            self.assertIn("Oak", item["message"])
            self.assertIn("handoff", item["message"])

    def test_supersession_and_resumption_retire_the_earlier_match(self):
        later = replace(HAND, seq=5, id="later")
        self.assertEqual(row(HAND, REVIEW), row(HAND, REVIEW, later, writer=replace(OUTSIDE, line=OTHER)))
        superseded = row(HAND, REVIEW, replace(later, revision=OTHER), writer=LANDED)
        self.assertEqual(superseded["kind"], "check")
        self.assertNotIn(HEAD[:12], str(superseded))
        for state in ("working", "waiting", "testing", "blocked", "incomplete"):
            resumed = replace(later, state=state, revision="")
            item = row(HAND, REVIEW, resumed, writer=LANDED)
            self.assertEqual(item["kind"], "blocked" if state in ("blocked", "incomplete") else "active")
            self.assertIsNone(item["handoff"])
            self.assertEqual(row(HAND, REVIEW, resumed, replace(HAND, id="again", seq=6))["kind"], "handoff")

    def test_review_from_another_base_is_visible_without_extending_coverage(self):
        # The two bases reported for the same head in zip-4, including after the worker left.
        shorter = replace(REVIEW, base=OTHER)
        item = row(HAND, shorter)
        self.assertEqual((item["kind"], item["review"]), ("handoff", "unmatched"))
        self.assertEqual(item["otherReviewBases"], [OTHER])
        self.assertIn("different base", item["message"])
        after = row(HAND, shorter, CLOSE_W, bindings=(LEFT_W, R), writer=LANDED)
        self.assertEqual((after["kind"], after["otherReviewBases"]), ("included", [OTHER]))
        again = row(HAND, shorter, replace(HAND, id="resume", seq=5, state="working"),
                    replace(HAND, id="again", seq=6))
        self.assertEqual(again["otherReviewBases"], [])

    def test_material_uses_full_scope_and_ownership_but_ignores_unrelated_activity(self):
        first = row(HAND)["material"]
        same = row(HAND, replace(HAND, seq=4, id="repeat"), seq=40, writer=replace(OUTSIDE, line=OTHER))
        self.assertEqual(first, same["material"])
        for options in [dict(repository="other"), dict(bindings=(replace(W, generation=2), R)),
                        dict(bindings=(W, replace(R, active_generation=2)))]:
            self.assertNotEqual(first, row(HAND, **options)["material"])
        for change in [dict(base=OTHER), dict(phase="new")]:
            self.assertNotEqual(first, row(replace(HAND, **change))["material"])
        rev = HEAD[:12] + "f" * 28
        revision = row(replace(HAND, revision=rev), writer=replace(OUTSIDE, results=(Inclusion(rev, "outside"),)))
        self.assertEqual(row(HAND)["message"], revision["message"])
        self.assertNotEqual(first, revision["material"])

    def test_check_blocker_and_inclusion_are_distinct(self):
        blocked = replace(REVIEW, state="incomplete")
        for writer in (LANDED, OUTSIDE):
            item = row(HAND, blocked, writer=writer)
            self.assertEqual(item["kind"], "blocked")
            self.assertIn("Oak", item["message"])
            self.assertIn("on the line" if writer == LANDED else "outside", item["message"])
        for writer in (replace(LANDED, problem="writer-moved"), replace(LANDED, problem="writer-unavailable"),
                       replace(LANDED, results=(Inclusion(HEAD, "conflict"),)), replace(LANDED, results=())):
            item = row(HAND, blocked, writer=writer)
            self.assertEqual(item["kind"], "check")
            self.assertIn("Oak", item["message"])
            self.assertNotIn("on the line", item["message"])
        for cut in [journal(HAND, paused=True), journal(HAND, bindings=(W,)), journal(replace(HAND, base=HEAD)),
                    journal(HAND, bindings=(replace(W, generation=0), R)), journal(replace(HAND, report=False))]:
            self.assertEqual(rows(cut, LANDED)[0]["kind"], "check")
        self.assertNotIn("on the line", rows(journal(HAND), LANDED, {(BASE, HEAD): "unrelated"})[0]["message"])

    def test_contradictory_history_or_receipts_fail_closed(self):
        for cut in [journal(HAND, CLOSE_W), journal(HAND, bindings=(W, W)), journal(HAND, seq=1),
                    journal(HAND, CLOSE_W, replace(HAND, seq=7), bindings=(LEFT_W, R))]:
            with self.assertRaises(ValueError):
                rows(cut, LANDED)
        with self.assertRaises(ValueError):
            rows(journal(HAND), replace(LANDED, results=LANDED.results + OUTSIDE.results))


class Capture(unittest.TestCase):
    """An isolated ITL fixture. Exercise Work itself and accept only read requests."""

    def setUp(self):
        self.repo = Mock()
        self.repo.read_text.return_value = "repo"
        self.authority = desk.authority()
        self.work = itl_work.Work(run=self.ask)
        self.head = "1" * 64
        self.events, self.names, self.queues = [], {}, {}
        self.actor = itl_work.agent("codex", "private-owner")
        self.owner = pairing.session(self.actor)
        member = key(["assignment", "Cedar", "wood", "first"])
        self.names.update({"pairs/active/Cedar": member, "pairs/owner/Cedar": self.owner,
                           self.owner: "Cedar", "pairs/workspace/editor": "Cedar"})
        self.append("PairAssigned", member, seat="Cedar", role="worker", team="wood", round="first", workspace="editor")
        self.append("PairHandoff", "2"*32, member=member, phase="part", state="handoff",
                    base=BASE, revision=HEAD, report={"id": "private-report"})
        for topic in ("held", "offered"):
            data = dict(sender="7"*64, recipient=member, earliest="checkpoint", topic=topic)
            event = self.append("PairAdvice", key([topic]), **data)
            self.names[evidence.slot(data)] = event["event"]["id"]
            if topic == "held":
                self.queues["pairs/held/" + member] = [event]
        self.append("PairBoundary", "5"*32, point="stop", member=member)
        offer = self.append("PairOffer", "6"*32, member=member, advice=key(["offered"]), boundary="5"*32)
        self.queues["pairs/inbox/" + member] = [offer]

    def append(self, kind, identity, **data):
        event = dict(kind=kind, version=1, id=identity, actor=self.actor, data=data, inputs=[])
        row = dict(seq=len(self.events)+1, event=event, recorded=dict(at=10))
        self.events.append(row)
        return row

    def ask(self, args, text, directory, timeout):
        self.assertEqual(args, ["itl", "work", "ask"])
        answers = []
        for q in json.loads(text)["questions"]:
            if "status" in q:
                consumers = [dict(consumer=c, outstanding=len(items)) for c, items in self.queues.items()]
                answers.append(dict(events=len(self.events), paused=False, consumers=consumers))
            elif "value" in q:
                name = q["value"]
                answers.append(dict(name=name, generation=int(name in self.names), value=self.names.get(name)))
            else:
                query = q["list"]
                if "consumer" in query:
                    self.assertTrue(query["open"])
                    rows = self.queues[query["consumer"]]
                else:
                    rows = [r for r in self.events if r["event"]["kind"] == query["keys"]["kind"]]
                answers.append(dict(events=rows, after=None))
        return 0, json.dumps(dict(head=self.head, seq=len(self.events), answers=answers)), ""

    def capture(self):
        return source.capture(self.work, self.authority, self.repo, "repo")

    def test_no_private_text_or_effect_on_the_journal_and_both_queues(self):
        def snapshot():
            return json.dumps([self.head, self.names, self.events, self.queues])

        before = snapshot()
        with patch("factory.services.pairs.Notes.read", side_effect=AssertionError):
            for _ in range(2):
                result = self.capture()
                self.assertEqual(result["updates"][0]["integration"], "accepted")
                for private in ("private-owner", self.owner, "private-report", "offered", "held"):
                    self.assertNotIn(private, json.dumps(result))
        self.assertEqual(before, snapshot())

    def test_one_capture_covers_eight_names_without_private_data(self):
        def read(root, **options):
            return source.capture(self.work, self.authority, self.repo, "repo", **options)

        with patch.object(source, "read", side_effect=read) as capture, \
                patch("factory.services.pairs.Notes.read", side_effect=AssertionError):
            for extra in ((), tuple("ABCDEFG")):
                self.authority.reset_mock()
                capture.reset_mock()
                data = source.watch(None, "Cedar", 120, also=extra)
                self.assertEqual(capture.call_count, 1)
                self.authority.receipt.assert_called_once()
                self.assertEqual(data["updates"][0]["kind"], "included")
                self.assertEqual(data.get("unresolved", []), list(extra))
                for private in ("private-owner", self.owner, "private-report", "offered", "held"):
                    self.assertNotIn(private, json.dumps(data))

    def test_reverse_binding_workspace_and_assignment_are_required(self):
        for name in (self.owner, "pairs/workspace/editor"):
            with patch.dict(self.names, {name: "Elsewhere"}):
                self.assertEqual(self.capture()["updates"][0]["kind"], "check")
        self.authority.receipt.assert_not_called()
        self.events[0]["event"]["data"]["team"] = "other"
        with self.assertRaises(ValueError):
            self.capture()

    def test_owner_replacement_during_read_retries_at_the_same_sequence(self):
        def change_owner(_):
            self.head = "2"*64
            other = pairing.session(itl_work.agent("codex", "new"))
            self.names.update({"pairs/owner/Cedar": other, other: "Cedar"})
            return desk.receipt()

        self.authority.receipt.side_effect = change_owner
        result = self.capture()
        self.assertEqual(result["cut"]["head"], "2"*64)
        self.assertEqual(result["updates"][0]["kind"], "check")
        self.assertIsNone(result["updates"][0]["handoff"])
        self.authority.receipt.assert_called_once()

    def test_second_movement_repository_change_or_expiry_discards_success(self):
        def move(_):
            self.head = "2"*64 if self.head[0] == "1" else "3"*64
            return desk.receipt()

        self.authority.receipt.side_effect = move
        self.assertEqual(self.capture()["problems"], ["journal-moved"])
        self.assertEqual(self.authority.receipt.call_count, 2)
        self.authority.receipt.side_effect = None
        self.repo.read_text.return_value = "other"
        self.assertIsNone(self.capture()["updates"])
        self.repo.read_text.return_value = "repo"
        for when in (60010, 9):
            with patch.object(source, "now_ms", side_effect=[10, when, when]):
                self.assertEqual(self.capture()["problems"], ["observation-expired"])
        with patch.object(source.time, "monotonic", side_effect=[10, 70]):
            self.assertIsNone(self.capture()["updates"])

    def test_writer_only_motion_control_and_loss(self):
        before, after = {"ref": HEAD}, {"ref": OTHER}
        self.authority.mode.side_effect = [before, after, after, after]
        self.assertEqual(self.capture()["updates"][0]["kind"], "included")
        self.assertEqual(self.authority.receipt.call_count, 2)
        self.authority.mode.side_effect = [before, after] * 2
        result = self.capture()
        self.assertEqual((result["problems"], result["updates"][0]["kind"]), (["writer-moved"], "check"))
        self.authority.look.side_effect = OSError("private")
        self.authority.ancestor.reset_mock()
        self.authority.ancestor.side_effect = OSError("private")
        lost = self.capture()
        self.authority.ancestor.assert_not_called()
        self.assertIn("Inclusion", lost["updates"][0]["message"])
        self.assertIsNone(lost["cut"]["line"])
        self.assertEqual(lost["problems"], ["writer-unavailable"])
        self.assertIsNone(lost["updates"][0]["integration"])

    def test_refusal_or_preview_gives_no_receipt_but_a_different_merge_can_include(self):
        # The accepted receipt lookup cannot see a preview or a refused request.
        self.authority.receipt.return_value = None
        self.authority.ancestor.side_effect = lambda a, b: (a, b) == (BASE, HEAD)
        first = self.capture()
        self.assertEqual(first["updates"][0]["integration"], "outside")
        self.authority.ancestor.side_effect = None
        merged = self.capture()
        self.assertEqual(merged["cut"]["seq"], first["cut"]["seq"])
        self.assertEqual(merged["updates"][0]["integration"], "indirect")
        self.authority.ancestor.side_effect = lambda a, b: (a, b) != (BASE, HEAD)
        self.assertEqual(self.capture()["updates"][0]["kind"], "check")
        self.authority.ancestor.side_effect = [True, OSError("missing base")]
        item, = self.capture()["updates"]
        self.assertEqual((item["kind"], item["integration"]), ("check", "indirect"))


class Wait(unittest.TestCase):
    def watch(self, *stream, name="Cedar", seconds=60, also=()):
        elapsed = 0
        sleeps = []

        def sleep(delay):
            nonlocal elapsed
            sleeps.append(delay)
            elapsed += delay

        with (patch.object(source, "read", side_effect=stream) as read,
              patch.object(source.time, "monotonic", side_effect=lambda: elapsed),
              patch.object(source.time, "sleep", side_effect=sleep)):
            data = source.watch(None, name, seconds, also=also)
            self.assertEqual(read.call_count, len(sleeps) + 1)
            return data, sleeps

    def observation(self, *events, writer=OUTSIDE, **edits):
        return updates.board(updates.prepare(journal(HAND, REVIEW, *events, **edits)), writer, 5)

    def test_same_work_sequence_sees_inclusion_after_unrelated_and_repeat_reads(self):
        first = self.observation()
        other = self.observation(replace(HAND, seq=7, id="repeat"), seq=13, writer=replace(OUTSIDE, line=OTHER))
        final = self.observation(writer=LANDED, seq=13)
        result, sleeps = self.watch(first, other, final)
        self.assertEqual((result["wait"], sleeps), ("included", [15, 15]))
        self.assertEqual(self.watch(final)[1], [])
        self.assertEqual(self.watch(first, first, first, seconds=18), (dict(first, wait="timeout"), [15, 3]))

    def test_named_wait_ends_on_ownership_change_new_candidate_blocker_or_gap(self):
        first = self.observation()
        second = replace(HAND, seq=7, id="new", revision=OTHER)
        next_line = replace(OUTSIDE, results=(Inclusion(OTHER, "outside"),))
        for view, reason in [(self.observation(second, writer=next_line), "changed"),
                             (self.observation(bindings=(replace(W, generation=2), R)), "changed"),
                             (self.observation(CLOSE_W, bindings=(LEFT_W, R)), "no-assignment"),
                             (self.observation(replace(REVIEW, seq=5, state="blocked")), "blocked"),
                             (source.unavailable("journal-moved"), "check")]:
            result, sleeps = self.watch(first, view)
            self.assertEqual((result["wait"], sleeps), (reason, [15]))
            self.assertNotIn("is on the line", str(result))
        self.assertEqual(self.watch(first, name="cedar")[0]["updates"], [])

    def several(self, *extra, bindings=(W, R), writer=OUTSIDE, now=5, repository="repo"):
        # Same round spelling on two teams. The third assignment is unrelated.
        events = [WORKER, REVIEWER, HAND, REVIEW]
        live = list(bindings)
        for name in ("Ash", "Birch"):
            events.append(replace(WORKER, seq=len(events)+1, team=name, id=name, seat=name, member=name))
            live.append(replace(W, member=name))
        events.extend(extra)
        cut = Journal(repository, "1"*64, events[-1].seq, tuple(events), tuple(live))
        return updates.board(updates.prepare(cut), writer, now, with_editors=True)

    def test_shared_wait_ignores_equivalent_and_unrelated_reports_through_the_final_read(self):
        a = self.several()
        repeat = replace(HAND, id="again", seq=7)
        b = self.several(repeat, now=3_600_000, writer=replace(OUTSIDE, line=OTHER))
        other = replace(HAND, member="Birch", state="blocked", id="unrelated", seq=8)
        c = self.several(repeat, other)
        names = ("Ash", "Cedar", "Oak", "Ash")
        quiet, sleeps = self.watch(a, b, c, also=names, seconds=18)
        self.assertEqual((quiet["wait"], sleeps), ("timeout", [15, 3]))
        self.assertEqual(list(quiet["scope"]), ["Ash", "Cedar", "Oak"])
        self.assertEqual([r["team"] for r in quiet["updates"]], ["wood", "Ash"])
        self.assertEqual(quiet, self.watch(a, b, c, name="Oak", also=("Cedar", "Ash"), seconds=18)[0])
        changed = replace(HAND, member="Ash", id="last", seq=9, state="testing")
        result, sleeps = self.watch(a, b, self.several(repeat, other, changed), also=names, seconds=18)
        self.assertEqual((result["wait"], sleeps), ("changed", [15, 3]))
        self.assertEqual([row["reasons"] for row in result["updates"]], [[], ["changed"]])
        self.assertEqual(result["updates"][1]["seatChanges"][0]["reasons"], ["report-changed"])

    def test_simultaneous_blocker_and_inclusion_in_either_order_and_on_first_read(self):
        blocked = replace(HAND, member="Ash", id="block", seq=7, state="blocked")
        both = self.several(blocked, writer=LANDED)
        for reading in (both, dict(both, updates=both["updates"][::-1])):
            for stream in [(reading,), (self.several(), reading)]:
                result, sleeps = self.watch(*stream, also=("Ash",))
                self.assertEqual(sleeps, [15] * (len(stream)-1))
                self.assertEqual(result["wait"], "blocked")
                why = {r["team"]: r["reasons"] for r in result["updates"]}
                self.assertIn("blocked", why["Ash"])
                self.assertIn("included", why["wood"])
                text = run.render(update_lines(result))
                for part in ("Ash/first", "wood/first", "blocked", "on the line"):
                    self.assertIn(part, text)
        for change, reason in [(self.several(blocked), "blocked"), (self.several(writer=LANDED), "included")]:
            reverse = dict(change, updates=change["updates"][::-1])
            self.assertEqual(self.watch(reverse, also=("Ash",))[0]["wait"], reason)

    def test_one_selected_assignment_closes_or_is_reused_while_its_partner_stays(self):
        start = self.several()
        close = replace(CLOSE_W, seq=7)
        moved = replace(WORKER, id="new", member="new", round="later", seq=8)
        for also in (("Ash",), ("Ash", "Oak")):
            for reuse in (False, True):
                events = (close, moved) if reuse else (close,)
                live = (LEFT_W, R, replace(W, member="new", generation=3, active_generation=3)) if reuse else (LEFT_W, R)
                data, _ = self.watch(start, self.several(*events, bindings=live), also=also)
                self.assertEqual(data["wait"], "no-assignment")
                self.assertEqual(data["unresolved"], ["Cedar"])
                state = data["scope"]["Cedar"]
                self.assertEqual(state["status"], "reassigned" if reuse else "assignment-lost")
                self.assertEqual(state["initial"]["assignment"], "w")
                self.assertIsNone(state["current"])
                self.assertNotIn("later", {r["round"] for r in data["updates"]})
                self.assertEqual(next(r["open"] for r in data["updates"] if r["team"] == "wood"), ["Oak"])
        first = self.observation()
        second = self.observation(CLOSE_W, moved, bindings=(LEFT_W, R, replace(W, member="new", generation=3)))
        single, _ = self.watch(first, second)
        self.assertEqual((single["wait"], single["updates"]), ("no-assignment", []))

    def test_replacement_and_handoff_changes_are_separate_even_for_same_sequence_or_prefix(self):
        a = self.several()
        new = self.several(bindings=(W, replace(R, owner="next", generation=2, active_generation=3)))
        result, _ = self.watch(a, new, also=("Oak", "Ash"))
        self.assertEqual(result["wait"], "check")
        self.assertEqual(result["scope"]["Oak"]["status"], "owner-changed")
        self.assertEqual(result["scope"]["Cedar"]["status"], "resolved")
        self.assertEqual(result["unresolved"], ["Oak"])
        changes = result["updates"][0]["seatChanges"]
        self.assertEqual([(p["seat"], p["after"]["generation"]) for p in changes], [("Oak", 2)])
        # A changed partner can change this round even if not explicitly requested.
        self.assertEqual(self.watch(a, new, also=("Ash",))[0]["updates"][0]["seatChanges"], changes)
        rev = HEAD[:12] + "f"*28
        handoff = replace(HAND, seq=7, id="later", revision=rev)
        other = self.several(handoff, writer=replace(OUTSIDE, results=(Inclusion(rev, "outside"),)))
        result, _ = self.watch(a, other, also=("Ash",))
        self.assertIn("handoff-changed", result["updates"][0]["reasons"])
        self.assertEqual(result["updates"][0]["handoff"]["revision"], rev)

    def test_partial_or_missing_never_returns_the_previous_answer(self):
        start = self.several()
        gap = self.several(writer=replace(OUTSIDE, problem="writer-unavailable"))
        for final in (gap, source.unavailable("source-unavailable"), self.several(repository="elsewhere")):
            result, sleeps = self.watch(start, final, also=("Ash",))
            self.assertEqual((result["wait"], sleeps), ("check", [15]))
            self.assertNotIn("Still outside the line", str(result))
            if final is gap:
                self.assertEqual(result["cut"]["seq"], start["cut"]["seq"])
                self.assertEqual(result["problems"], ["writer-unavailable"])
                self.assertIsNone(result["updates"][0]["integration"])
                self.assertIn("check", result["updates"][0]["reasons"])
            else:
                self.assertIsNone(result["updates"])
                self.assertEqual(result["unresolved"], ["Ash", "Cedar"])
        result, sleeps = self.watch(start, also=("ash", "Ash", "Absent"))
        self.assertEqual((result["wait"], sleeps), ("no-assignment", []))
        self.assertEqual(result["unresolved"], ["Absent", "ash"])
        self.assertEqual(len(result["updates"]), 2)
        with self.assertRaises(KeyboardInterrupt):
            self.watch(start, KeyboardInterrupt(), also=("Ash",))

    def test_unconfirmed_partner_and_status_only_change_in_a_quiet_round(self):
        quiet = self.several()
        uncertain = self.several(bindings=(W,))
        data, sleeps = self.watch(uncertain, name="Oak", also=("Ash",))
        self.assertEqual((data["wait"], sleeps), ("check", []))
        self.assertEqual(data["unresolved"], ["Oak"])
        self.assertEqual(data["scope"]["Oak"]["status"], "unconfirmed")
        # The worker is active without a handoff. Only the reviewer's report changes.
        resume = replace(HAND, id="back", state="working", seq=7)
        update = replace(REVIEW, id="fresh", state="testing", seq=8)
        active = self.several(resume)
        changed = self.several(resume, update)
        def material(board):
            return next(r["material"] for r in board["updates"] if r["team"] == "wood")

        self.assertNotEqual(material(quiet), material(active))
        self.assertEqual(material(active), material(changed))
        data, _ = self.watch(active, changed, also=("Ash",))
        self.assertEqual(data["wait"], "changed")
        entry, = [r for r in data["updates"] if r["seatChanges"]]
        self.assertEqual(entry["seatChanges"][0]["after"]["state"], "testing")


class Terminal(unittest.TestCase):
    def command(self, data, *args):
        out, err = [], []
        with patch.object(source, "read", return_value=data):
            code = run.run(["pairs", "updates", *args], out=out.append, err=err.append)
        return code, "".join(out or err)

    def test_help_wait_bounds_and_literal_seat_escape(self):
        help_text = self.command(None, "--help")[1]
        self.assertIn("pairs updates [NAME] [--wait SECONDS]", help_text)
        self.assertIn("pairs -- updates", help_text)
        for args in [("--wait", "15"), ("Cedar", "--wait", "301"), ("Cedar", "--wait", "-1"),
                     ("Cedar", "--wait", "word"), ("Cedar", "Oak"), ("",)]:
            self.assertEqual(self.command(None, *args)[0], 2)
        with patch("factory.services.pairs.Pairs") as participant:
            participant.return_value.board.return_value = []
            self.assertEqual(run.run(["pairs", "--", "updates"], out=lambda s: None), 0)
            participant.return_value.board.assert_called_once_with("updates")

    def test_multiple_seats_are_bounded_before_any_read_and_short_output_names_every_round(self):
        names = list("ABCDEFGH")
        with patch.object(source, "read", side_effect=AssertionError):
            for words in [("--also", "A"), ("A", "--also"), ("A", "--also", ""),
                          ("A", "--also", "bad name"), ("Z", "--also", *names),
                          ("A", "--also", *(["A"]*32)), ("A", "--also", "B", "--wait", "301")]:
                self.assertEqual(run.run(["pairs", "updates", *words], err=lambda line: None), 2)
        people = tuple(replace(WORKER, seq=i, seat=n, member=n, id=n, round=n) for i, n in enumerate(names, 1))
        live = tuple(replace(W, member=n) for n in names)
        docs = tuple(replace(HAND, id="h"+n, member=n, seq=i, state="blocked") for i, n in enumerate(names, 9))
        cut = Journal("repo", "head", 16, people+docs, live)
        data = updates.board(updates.prepare(cut), OUTSIDE, 1000, with_editors=True)
        options = ("H", "--also", *names, "--also", "A", "--wait", "60")
        code, text = self.command(data, *options)
        self.assertEqual(code, 0)
        self.assertLessEqual(len(text.splitlines()), run.LINES)
        for name in names:
            self.assertIn(f"wood/{name}", text)
        raw = json.loads(self.command(data, *options, "--json")[1])
        self.assertEqual(list(raw["scope"]), names)
        self.assertTrue(all("blocked" in r["reasons"] for r in raw["updates"]))
        self.assertNotIn("wait", json.loads(self.command(data, "H", "--also", "A", "--json")[1]))
        code, failed = self.command(source.unavailable("source-unavailable"), *options)
        self.assertEqual(code, 3)
        for name in names:
            self.assertIn(f"{name} (unavailable)", failed)

    def test_full_range_and_short_overflow_belong_to_the_same_snapshot(self):
        cut = updates.prepare(journal(HAND, replace(REVIEW, base=OTHER)))
        data = updates.board(cut, LANDED, 1000)
        data["updates"] = [dict(data["updates"][0], round=f"round-{i}") for i in range(17)]
        code, short = self.command(data)
        self.assertEqual(code, 0)
        self.assertIn("1970-01-01 00:00:01 UTC", short)
        self.assertIn("Cedar, Oak", short)
        self.assertIn(HEAD[:12], short)
        self.assertNotIn(HEAD, short)
        self.assertIn("4 more lines with --full", short)
        full = self.command(data, "--full")[1]
        self.assertIn("round-16", full)
        self.assertIn(f"{BASE}..{HEAD}", full)
        self.assertIn(OTHER, full)
        self.assertEqual(json.loads(self.command(data, "--json")[1]), data)

    def test_empty_selection_unreadable_source_and_unconfirmed_ownership_are_distinct(self):
        data = updates.board(updates.prepare(journal(HAND)), LANDED, 0)
        code, text = self.command(data, "cedar")
        self.assertEqual(code, 0)
        self.assertIn("No matching", text)
        self.assertEqual(json.loads(self.command(data, "Cedar", "--wait", "300", "--json")[1])["wait"], "included")
        with patch.object(pairing, "common_dir", side_effect=OSError("private text")):
            failed = source.read(None)
        code, text = self.command(failed, "Cedar")
        self.assertEqual(code, 3)
        self.assertIn("unavailable", text)
        self.assertNotIn("private text", text)
        self.assertNotIn("No matching", text)
        self.assertIsNone(json.loads(self.command(failed, "--json")[1])["updates"])
        uncertain = updates.board(updates.prepare(journal(HAND, bindings=(W,))), LANDED, 0)
        code, text = self.command(uncertain, "Oak")
        self.assertEqual(code, 3)
        self.assertIn("Oak (unconfirmed)", text)
        self.assertNotIn("on the line", text)

    def test_attention_order_and_scope_of_a_named_read(self):
        events, bindings = [], []
        for i, kind in enumerate(reversed(updates.ORDER)):
            name, partner = f"w{i}", f"r{i}"
            revision = HEAD if kind == "included" else OTHER
            events.extend([replace(WORKER, seq=len(events)+1, id=name, member=name, seat=name, round=kind),
                           replace(REVIEWER, seq=len(events)+2, id=partner, member=partner, seat=partner, round=kind)])
            bindings.extend([replace(W, member=name), replace(R, member=partner)])
            if kind != "active":
                events.append(replace(HAND, seq=len(events)+1, id="h"+name, member=name, revision=revision,
                                      base=revision if kind == "check" else BASE))
            if kind in ("reviewed", "blocked"):
                events.append(replace(REVIEW, seq=len(events)+1, id="v"+name, member=partner, revision=revision,
                                      state=kind))
        cut = Journal("repo", "head", len(events), tuple(events), tuple(bindings))
        data = updates.board(updates.prepare(cut), replace(LANDED, results=(*LANDED.results, Inclusion(OTHER, "outside"))), 0)
        self.assertEqual([r["kind"] for r in data["updates"]], list(updates.ORDER))
        self.assertEqual(self.command(data)[0], 3)
        selected = next(r for r in data["updates"] if r["kind"] == "included")
        for name in selected["open"]:
            code, text = self.command(data, name, "--json")
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(text)["updates"], [selected])


if __name__ == "__main__":
    unittest.main()
