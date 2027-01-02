"""Only invented histories, including owner changes without a new event."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory import test_pairs_desk as desk
from factory.operational import pairs_board, pairs_capture, pairs_wire
from factory.rules.pairs import Binding, Fact, Inclusion, Journal, Writer
from factory.services import pair_evidence as evidence

INFO = dict(scope="1"*32, epoch="2"*32, version=1, checked=1000, expires=61000)
EVENTS = (desk.WORKER, desk.REVIEW, desk.status(3), desk.status(4, "r", "reviewed"))
PAIR = Journal("synthetic", "a"*64, 4, EVENTS, (desk.W, desk.R))


def show(*extra, bindings=PAIR.bindings, line=desk.LINE_OUTSIDE, head=PAIR.head):
    journal = replace(PAIR, head=head, events=EVENTS+extra, bindings=bindings, seq=extra[-1].seq if extra else PAIR.seq)
    return pairs_board.board(journal, line, **INFO)


def histories(count, *, close=False):
    events, bindings = [], []
    for i in range(count):
        member = f"member{i}"
        events.append(replace(desk.WORKER, id=member, member=member, seq=i+1, round=str(i), seat=member))
        bindings.append(Binding(member, not close, 1, "one"))
    if close:
        for i in range(count):
            member = f"member{i}"
            events.append(desk.status(count+i+1, member, "closed", actor="one"))
    return replace(PAIR, seq=len(events), events=tuple(events), bindings=tuple(bindings))


class JournalReader:
    """A paged ITL reader with separately mutable ownership and recorded history."""
    def __init__(self):
        self.actor = evidence.itl_work.agent("codex", "fixture")
        self.member = "a"*64
        self.events, self.cursors = [], []
        self.owner = evidence.pairing.session(self.actor)
        self.head = "1"*64

    def append(self, kind, **data):
        seq = len(self.events)+1
        event = dict(kind=kind, version=1, id=self.member if seq == 1 else f"{seq:064x}", actor=self.actor, data=data)
        self.events.append(dict(seq=seq, event=event, recorded=dict(at=seq)))

    def ask(self, *questions):
        names = {"pairs/active/INK": self.member, "pairs/owner/INK": self.owner, self.owner: "INK"}
        answers = []
        for q in questions:
            if "status" in q:
                answers.append(dict(events=len(self.events), paused=False, consumers=[]))
            elif "value" in q:
                answers.append(dict(name=q["value"], value=names.get(q["value"]), generation=1))
            elif "show" in q:
                answers.append(next((e for e in self.events if e["event"]["id"] == q["show"]), None))
            else:
                query = q["list"]
                self.cursors.append(query["after"])
                rows = [e for e in self.events[query["after"]:] if e["event"]["kind"] == query["keys"]["kind"]]
                rows = rows[:query["limit"]]
                answers.append(dict(events=rows, after=rows[-1]["seq"] if len(rows)==query["limit"] else None))
        return dict(head=self.head, seq=len(self.events), answers=answers)


class Mapping(unittest.TestCase):
    def test_closing_only_the_worker_preserves_verified_inclusion(self):
        line = evidence.writer(desk.authority(), [desk.REV])
        before, = show(line=line)["rounds"]
        after, = show(desk.status(5, state="closed"), bindings=(replace(desk.W, active=False), desk.R),
                      line=line, head="c"*64)["rounds"]
        self.assertFalse(after["closed"])
        self.assertEqual([p["cleanup"] for p in after["seats"]], ["closed", "due"])
        self.assertEqual((after["integration"], after["baseReplaced"], after["gaps"]), ("accepted", None, []))
        for field in ("id", "incoming", "admitted"):
            self.assertEqual(after[field], before[field])

    def test_the_same_receipt_survives_both_closure_orders(self):
        line = evidence.writer(desk.authority(), [desk.REV])
        accepted = show(line=line)
        before, = accepted["rounds"]
        original = {s["role"]: s["id"] for s in before["seats"]}
        self.assertNotEqual(before["incoming"], before["admitted"])
        for first, last in ((desk.W, desk.R), (desk.R, desk.W)):
            with self.subTest(first=first.member):
                close = Fact(5, "first", "PairHandoff", first.member, actor=first.owner, state="closed")
                end = Fact(6, "last", "PairHandoff", last.member, actor=last.owner, state="closed")
                one = show(close, bindings=(Binding(first.member, False), last), line=line, head="b"*64)
                both = show(close, end, bindings=(Binding("w", False), Binding("r", False)), line=line, head="c"*64)
                for board in (one, both):
                    row, = board["rounds"]
                    self.assertEqual((board["writerPin"], board["gaps"]), (accepted["writerPin"], []))
                    self.assertEqual((row["integration"], row["review"]), ("accepted", "unknown"))
                    for field in ("id", "incoming", "admitted"):
                        self.assertEqual(row[field], before[field])
                still, = one["rounds"]
                self.assertFalse(still["closed"])
                self.assertIs(still["baseReplaced"], False if last == desk.W else None)
                survivor = original["worker" if last == desk.W else "reviewer"]
                retired, = (s for s in still["seats"] if s["cleanup"] == "closed")
                self.assertNotIn(retired["id"], original.values())
                self.assertEqual([(a["reason"], a["seat"]) for a in still["actions"]], [("cleanup", survivor)])
                done, = both["rounds"]
                self.assertTrue(done["closed"])
                self.assertIn(retired, done["seats"])
                self.assertIsNone(done["baseReplaced"])
                self.assertEqual(done["actions"], [])

    def test_new_worker_does_not_inherit_a_closed_workers_receipt(self):
        line = evidence.writer(desk.authority(), [desk.REV])
        close = Fact(5, "closed", "PairHandoff", "w", actor="one", state="closed")
        new = replace(desk.WORKER, seq=6, id="new", member="new", actor="three")
        work = Fact(7, "work", "PairHandoff", "new", actor="three", state="working")
        bindings = (Binding("w", False), desk.R, Binding("new", True, 1, "three"))
        row, = show(close, new, work, bindings=bindings, line=line, head="d"*64)["rounds"]
        previous, _, current = row["seats"]
        self.assertEqual((previous["cleanup"], previous["progress"]), ("closed", "handoff"))
        self.assertEqual((current["cleanup"], current["progress"], current["revision"]), ("open", "working", None))
        self.assertEqual((row["review"], row["integration"]), ("no-current-handoff", "unreported"))
        self.assertEqual((row["incoming"], row["admitted"]), (None, None))
        self.assertEqual([(a["reason"], a["seat"]) for a in row["actions"]], [("observe", current["id"])])

    def test_equal_endpoints_and_historical_writer_gaps(self):
        equal = replace(PAIR, events=EVENTS[:2]+(replace(EVENTS[2], base=desk.REV),), seq=3)
        self.assertEqual(pairs_board.writer_inputs(equal), ([], [desk.REV]))
        for writer in (evidence.writer(desk.authority(), [desk.REV]), Writer("", "", problem="writer-unavailable")):
            row, = pairs_board.board(equal, writer, **INFO)["rounds"]
            self.assertEqual((row["integration"], row["admitted"]), ("no-change", None))
            self.assertEqual(row["incoming"], row["seats"][0]["revision"])
            self.assertEqual([a["reason"] for a in row["actions"]], ["review"])
        for state in ("unknown", "conflict"):
            line = Writer(desk.TIP, desk.DESCRIPTOR, (Inclusion(desk.REV, state),))
            current = show(line=replace(line, unknown_bases=(desk.BASE,)))
            self.assertEqual(current["gaps"], ["writer-base-unknown", "writer-"+state])
            closed = show(desk.status(5, state="closed"), desk.status(6, "r", "closed"), line=line,
                          bindings=tuple(replace(b, active=False) for b in PAIR.bindings))
            row, = closed["rounds"]
            self.assertEqual((closed["state"], row["integration"], row["actions"], row["gaps"]),
                             ("complete", state, [], []))

    def test_writer_control_and_current_base_move_independently_of_receipts(self):
        changed = show(line=replace(desk.LINE_OUTSIDE, control=desk.TIP))
        self.assertNotEqual(show()["writerPin"], changed["writerPin"])
        self.assertEqual(show()["rounds"], changed["rounds"])
        self.assertNotIn(desk.TIP.encode(), pairs_wire.encode(changed))
        self.assertNotIn(b"comingUp", pairs_wire.encode(changed))
        self.assertEqual(pairs_board.writer_inputs(replace(PAIR, bindings=(replace(desk.W, owner="later"),desk.R))),
                         ([], []))
        authority = desk.authority()
        authority.mode.return_value = dict(ref=desk.TIP, excluded=[desk.MERGE])
        authority.receipt.return_value = None
        authority.ancestor.side_effect = lambda old, new: (old, new) == (desk.MERGE, desk.BASE)
        line = evidence.writer(authority, *pairs_board.writer_inputs(PAIR))
        row, = show(line=line)["rounds"]
        self.assertIs(row["baseReplaced"], True)
        self.assertEqual([a["reason"] for a in row["actions"]], ["move"])
        accepted = evidence.writer(desk.authority(), [desk.REV])
        row, = show(line=replace(accepted, unknown_bases=(desk.BASE,)))["rounds"]
        self.assertEqual((row["integration"], row["baseReplaced"]), ("accepted", None))
        self.assertEqual(row["gaps"], ["writer-base-unknown"])
        self.assertEqual([a["reason"] for a in row["actions"]], ["check-writer"])

    def test_only_approved_team_names_and_numbered_rounds_are_visible(self):
        def row(team, round_name, *names):
            assigned = tuple(replace(e, team=team, round=round_name, seat=s) for e, s in zip(EVENTS, names))
            cut = replace(PAIR, events=assigned + EVENTS[2:])
            return pairs_board.board(cut, desk.LINE_OUTSIDE, **INFO)["rounds"][0]

        for team, names in (("ink", ("INK", "in-r")), ("zip", ("zi-r", "ZIP")), ("mat", ("MAT", "ma-r")),
                            ("age", ("AGE", "ad-r")), ("prf", ("PRF", "pr-r")), ("merge", ("pr-r", "PRF")),
                            ("door", ("INK", "in-r")), ("ask", ("SET", "se-r"))):
            shown = row(team, team+"-123", *names)
            self.assertEqual(shown["label"], team+"-123")
            self.assertEqual(tuple(s["label"] for s in shown["seats"]), names)
            self.assertEqual(shown["review"], "observed-match")
            for seat in shown["seats"]:
                self.assertRegex(seat["phase"], r"^phase-[a-f0-9]{12}$")
                self.assertNotEqual(seat["id"], seat["label"])
        for name in ("ink", "ink-0", "ink-01", "ink-1000000", "ink-2-more", "INK-2", "mat-2", "ink-２"):
            shown = row("ink", name, "ink", "ma-r")
            self.assertRegex(shown["label"], r"^round-[a-f0-9]{12}$")
            for seat in shown["seats"]:
                self.assertRegex(seat["label"], r"^seat-[a-f0-9]{12}$")
        other = row("door", "ink-1", "SET", "se-r")
        self.assertRegex(other["label"], r"^round-[a-f0-9]{12}$")
        for seat in other["seats"]:
            self.assertRegex(seat["label"], r"^seat-[a-f0-9]{12}$")
        unknown = row("new", "new-1", "INK", "in-r")
        self.assertTrue(unknown["label"].startswith("round-"))
        self.assertTrue(all(s["label"].startswith("seat-") for s in unknown["seats"]))

    def test_silent_assignment_and_silent_successor_are_distinct(self):
        assigned = replace(desk.WORKER, actor=desk.W.owner)
        cut = replace(PAIR, events=(assigned,), seq=1, bindings=(desk.W,))
        first = pairs_board.board(cut, desk.LINE_OUTSIDE, **INFO)
        self.assertEqual(first["rounds"][0]["seats"][0]["progress"], "assigned")
        new = replace(cut, bindings=(replace(desk.W, owner="successor", generation=2),))
        after = pairs_board.board(new, desk.LINE_OUTSIDE, **INFO)
        self.assertEqual(after["rounds"][0]["seats"][0]["progress"], "unknown")
        self.assertEqual(after["gaps"], ["current-owner-report"])

    def test_match_retraction_pins_and_no_text(self):
        doc = show()
        row, = doc["rounds"]
        self.assertEqual((doc["state"], row["review"]), ("complete", "observed-match"))
        self.assertEqual([a["reason"] for a in row["actions"]], ["verify"])
        self.assertEqual(row["incoming"], row["seats"][0]["revision"])
        raw = pairs_wire.encode(doc)
        for value in ("finish", "w-r", desk.REV[:12], "synthetic", "workspace", "assignment", "reportPath"):
            self.assertNotIn(value.encode(), raw)
        for repeat in (show(desk.status(5)), show(line=replace(desk.LINE_OUTSIDE, line=desk.TIP))):
            self.assertEqual(repeat["rounds"], doc["rounds"])
        resumed = show(desk.status(5, state="working"), desk.status(6))["rounds"][0]
        self.assertEqual(resumed["review"], "unmatched")
        self.assertNotEqual(resumed["material"], row["material"])
        changed = show(head="f"*64)
        self.assertNotEqual(changed["workPin"], doc["workPin"])
        self.assertEqual(changed["writerPin"], doc["writerPin"])

    def test_replacement_erases_candidate_actions_and_old_boundary_then_recovers(self):
        stop = Fact(5, "s", "PairBoundary", "w", point="stop", actor="one")
        new = (replace(desk.W, generation=2, owner="successor"), desk.R)
        line = evidence.writer(desk.authority(), [desk.REV])
        earlier = show(stop, line=line)["rounds"][0]
        row = show(stop, bindings=new, line=line)["rounds"][0]
        seat = row["seats"][0]
        self.assertNotEqual(earlier["seats"][0]["id"], seat["id"])
        self.assertEqual((seat["progress"], seat["phase"], seat["revision"], seat["boundary"]), ("unknown", None, None, None))
        self.assertIn("current-owner-report", row["gaps"])
        self.assertEqual((row["integration"], row["incoming"], row["admitted"]), ("unreported", None, None))
        self.assertEqual([a["reason"] for a in row["actions"]], ["check-binding"])
        current = show(stop, desk.status(6, actor="successor"), bindings=new, line=line)["rounds"][0]
        self.assertEqual(current["integration"], "accepted")
        self.assertIsNone(current["seats"][0]["boundary"])
        self.assertEqual(current["review"], "observed-match")  # Both current actors now report the same range.

    def test_a_seat_without_a_report_is_no_gap(self):
        advisor = Fact(5, "adv", "PairAssigned", "adv", seat="adv", role="advisor", team="demo", round="one")
        doc = show(advisor, bindings=(desk.W, desk.R, Binding("adv", True, 1, "three")))
        self.assertEqual((doc["state"], doc["rounds"][0]["seats"][2]["progress"]), ("complete", "assigned"))
        # A closed round stays listed for a while and must not keep the board partial either.
        gone = tuple(replace(b, active=False) for b in (desk.W, desk.R, Binding("adv", True)))
        ends = desk.status(6, state="closed"), desk.status(7, "r", "closed"), desk.status(8, "adv", "closed", actor="three")
        doc = show(advisor, *ends, bindings=gone)
        self.assertEqual((doc["state"], doc["rounds"][0]["closed"]), ("complete", True))
        # A report left out because its owner was replaced is a gap, even if the successor only closes.
        doc = show(advisor, *ends[:1], replace(ends[1], actor="successor"), ends[2], bindings=gone)
        self.assertEqual((doc["gaps"], doc["rounds"][0]["seats"][1]["progress"]), (["current-owner-report"], "unknown"))

    def test_work_resumed_by_the_previous_owner_still_ends_their_stop(self):
        stop = Fact(5, "s", "PairBoundary", "w", point="stop", actor="one")
        note = Fact(7, "n", "PairAdvice", "w", point="checkpoint")
        new = replace(desk.W, generation=2, owner="successor", held=("n",))
        row, = show(stop, desk.status(6, state="working"), note, bindings=(new, desk.R))["rounds"]
        self.assertEqual([a["reason"] for a in row["actions"]], ["check-binding"])
        self.assertEqual(row["seats"][0]["progress"], "unknown")

    def test_verified_writer_label_survives_replacement_and_a_single_receipt_gap(self):
        authority = desk.authority()
        authority.current_revision.side_effect = lambda revision: desk.TIP
        authority.ancestor.side_effect = lambda before, after: (before, after) != (desk.MERGE, desk.TIP)
        for receipt, state in ((desk.receipt(), "accepted"), (desk.receipt(True), "satisfied"),
                               (None, "indirect"), (dict(desk.receipt(), candidate=desk.TIP), "conflict"), ({}, "unknown")):
            authority.receipt.return_value = receipt
            doc = show(line=evidence.writer(authority, [desk.REV]))
            row, = doc["rounds"]
            self.assertEqual(row["integration"], state)
            self.assertEqual(bool(row["admitted"]), state in ("accepted", "satisfied"))
            self.assertNotEqual(row["admitted"], row["incoming"])  # The merge that took it in, not the candidate.
            self.assertTrue(doc["writerPin"])
            self.assertEqual(row["gaps"], ["writer-"+state] if state in ("unknown", "conflict") else [])
            self.assertEqual(doc["workPin"], show()["workPin"])
        lost = show(line=replace(desk.LINE_OUTSIDE, problem="writer-moved"))
        self.assertIsNone(lost["writerPin"])
        self.assertEqual(lost["gaps"], ["writer-moved", "writer-unknown"])

    def test_partial_offer_unknown_counts_and_stable_action_identity(self):
        stop = Fact(5, "stop", "PairBoundary", "w", actor="one", point="stop")
        a = Fact(6, "a", "PairAdvice", "w", point="checkpoint")
        b = replace(a, seq=7, id="b")
        offer = Fact(9, "o", "PairOffer", "w", advice="a", boundary="start")
        first = show(stop, a, b, bindings=(replace(desk.W, held=("a", "b")), desk.R))
        after = show(stop, a, b, replace(stop, seq=8, point="start", id="start"), offer,
                     bindings=(replace(desk.W, held=("b",), inbox=("a",)), desk.R))
        old, new = [d["rounds"][0]["actions"][0] for d in (first, after)]
        self.assertEqual(old["id"], new["id"])
        self.assertNotEqual(old["material"], new["material"])
        self.assertEqual(new["reason"], "check-offers")
        uncertain = show(stop, a)
        self.assertIn("queues", uncertain["gaps"])
        self.assertIsNone(uncertain["rounds"][0]["seats"][0]["held"])

    def test_most_recent_closures_first_no_actions_and_never_drop_open_work(self):
        doc = pairs_board.board(histories(10, close=True), desk.LINE_OUTSIDE, **INFO)
        labels = pairs_board.Labels(INFO["scope"], INFO["epoch"])
        self.assertEqual([r["id"] for r in doc["rounds"]],
                         [labels.opaque("round", pairs_board.key(["synthetic", "demo", str(i)])) for i in range(9, 1, -1)])
        self.assertTrue(all(r["closed"] and not r["actions"] for r in doc["rounds"]))
        for bad in (histories(65), replace(PAIR, problem="journal-unavailable"), replace(PAIR, seq=3)):
            self.assertRaises(ValueError, pairs_board.board, bad, desk.LINE_OUTSIDE, **INFO)
        self.assertEqual(pairs_board.board(histories(0), desk.LINE_OUTSIDE, **INFO)["rounds"], [])

    def test_the_writer_is_asked_only_about_rounds_that_are_shown(self):
        def shown(rounds, still_open):
            cut = histories(rounds, close=True)
            events = []
            for e in cut.events:
                if e.kind != "PairAssigned" and int(e.member[6:]) < still_open:
                    continue
                if e.kind != "PairAssigned":
                    events.append(replace(desk.status(1, e.member), id="h"+e.member, revision=f"{int(e.member[6:]):040x}"))
                events.append(e)
            events += [replace(desk.status(1, f"member{i}"), id=f"h{i}", actor="one", revision=f"{i:040x}") for i in range(still_open)]
            events = [replace(e, seq=n, actor="one") for n, e in enumerate(events, 1)]
            seats = tuple(replace(b, active=int(b.member[6:]) < still_open) for b in cut.bindings)
            return replace(cut, seq=len(events), events=tuple(events), bindings=seats)
        cut = shown(30, 3)
        asked, bases = pairs_board.writer_inputs(cut)
        self.assertEqual(bases, [desk.BASE])
        self.assertEqual([int(r, 16) for r in asked], [0, 1, 2, *range(22, 30)])
        full, part = (pairs_board.board(cut, Writer(desk.TIP, desk.DESCRIPTOR, tuple(Inclusion(r, "outside") for r in revisions)), **INFO)
                      for revisions in (pairs_board.rules.candidates(cut.events), asked))
        self.assertEqual((full, full["state"], len(full["rounds"])), (part, "complete", 11))

    # guards: esc-7f15a4231695048b8cb01b44e0560e0f
    def test_a_reading_starts_over_while_the_journal_or_the_line_moves_but_not_forever(self):
        def answer(head, first):
            status = dict(events=3, consumers=[], paused=False)
            pages = [dict(events=[], after=None) for _ in evidence.KINDS] if first else []
            return dict(head=head*64, seq=3, answers=[status, *pages])
        work = Mock()
        ok, moved = desk.LINE_OUTSIDE, replace(desk.LINE_OUTSIDE, problem="writer-moved")
        for ends, lines, problem, passes in (("a", [ok], "", 1), ("bbbba", [ok]*5, "", 5), ("bbbbb", [ok]*5, None, 5),
                                             ("aaaaa", [moved]*4 + [ok], "", 5), ("aaaaa", [moved]*5, "writer-moved", 5)):
            with self.subTest(ends=ends, problem=problem), patch.object(evidence, "writer", side_effect=lines) as writer:
                work.ask.side_effect = [answer(*a) for end in ends for a in (("a", True), (end, False))]
                if problem is None:
                    self.assertRaises(ValueError, pairs_capture.capture, work, desk.authority(), "fixture")
                else:
                    cut, line = pairs_capture.capture(work, desk.authority(), "fixture")
                    self.assertEqual((cut.head, line.problem), ("a"*64, problem))
                self.assertEqual(writer.call_count, passes)

    # guards: esc-594cd58fce2e493986ebe5c78d7debac
    def test_a_long_reading_keeps_what_it_covered_while_the_journal_grows(self):
        work = JournalReader()
        work.append("PairAssigned", seat="INK", team="ink", round="ink-4", role="worker")

        def report(state):
            work.append("PairHandoff", member=work.member, phase="one", state=state)
            work.head = f"{len(work.events):064x}"

        def read(previous=None, *, pause=lambda: False, grows=0):
            """The journal grows behind each of the first GROWS looks at the owners, so their position no longer holds."""
            work.cursors.clear()
            left = [grows]

            def ask(*questions):
                if left[0] and "value" in questions[0]:
                    left[0] -= 1
                    report("waiting")
                return work.ask(*questions)
            return pairs_capture.capture(Mock(ask=ask), desk.authority(), "fixture", previous, pause=pause)

        for state in ("working", "testing")*2 + ("working",):
            report(state)
        with patch.object(evidence, "PAGE", 2):
            cut = read(grows=2)
            # Each repeated look begins behind the last position, not at zero.
            self.assertEqual([work.cursors.count(n) for n in (0, 6, 7)], [len(evidence.KINDS)]*3)
            self.assertEqual(cut, read())
            # Time is up once all four pages were read and the owners have moved. That is worth keeping, but it is no observation.
            part, line = read(pause=iter([False]*4 + [True]).__next__, grows=1)
            self.assertEqual(([e.seq for e in part.events], part.head, part.seq, line), ([*range(1, 9)], "", 8, None))
            self.assertRaises(ValueError, pairs_board.board, part, desk.LINE_OUTSIDE, **INFO)
            # The same if there is time left, but no look in five found the owners still.
            tried, line = read(grows=5)
            self.assertEqual(([e.seq for e in tried.events], tried.head, line), ([*range(1, 14)], "", None))
            # The journal has grown. The next attempt reads only the rest and ends like a reading from zero.
            whole = read(part)
            self.assertEqual((min(work.cursors), whole), (8, read()))
            # Two kinds still have pages, up to 3 and up to 16. Only the nearer end leaves nothing out.
            for _ in range(3):
                work.append("PairBoundary", member=work.member, point="checkpoint")
            part, _ = read(pause=lambda: True)
            self.assertEqual(([e.seq for e in part.events], part.seq), ([1, 2, 3], 3))
            self.assertEqual(read(part), read())
        report("blocked")
        # A short suffix is always finished, however late. Keeping a part of it would hide the board for nothing.
        self.assertEqual(read(whole[0], pause=lambda: True), read())
        self.assertRaises(pairs_capture.Unstable, read, whole[0], pause=lambda: True, grows=9)

    def test_suffix_matches_full_history_with_new_events_and_same_sequence_changes(self):
        work, authority = JournalReader(), desk.authority()
        events, cursors, member, append = work.events, work.cursors, work.member, work.append

        def read(previous=None):
            cursors.clear()
            cut, line = pairs_capture.capture(work, authority, "fixture", previous)
            self.assertEqual(min(cursors), previous.events[-1].seq if previous and previous.events else 0)
            return cut, pairs_board.board(cut, line, **INFO)

        append("PairAssigned", seat="INK", team="ink", round="ink-4", role="worker")
        first, _ = read()
        append("PairHandoff", member=member, phase="one", state="working")
        append("PairHandoff", member=member, phase="two", state="handoff", base=desk.BASE, revision=desk.REV)
        work.head = "2"*64
        with patch.object(evidence, "PAGE", 1):
            latest, board = read(first)
            self.assertEqual((latest, board), read())
        authority.mode.return_value = dict(ref=desk.REV)
        again, moved = read(latest)
        self.assertEqual(again, latest)
        self.assertNotEqual(moved["writerPin"], board["writerPin"])
        work.owner, work.head = "pairs/session/"+"b"*64, "3"*64
        changed, replaced = read(latest)
        self.assertEqual((changed, replaced), read())
        self.assertIsNone(replaced["rounds"][0]["incoming"])
        self.assertNotEqual(replaced["workPin"], board["workPin"])
        lost = events.pop()
        self.assertRaises(ValueError, read, changed)
        for step in range(3):  # Another history in the same place, longer than the remembered one.
            append("PairHandoff", member=member, phase="one", state="working")
            events[-1]["event"]["id"] = f"{step+100:064x}"
        work.head = "4"*64
        self.assertRaises(ValueError, read, changed)
        self.assertNotIn(lost["event"]["id"], [e.id for e in read()[0].events])
        # The last pair fact survives, but a trailing unrelated event
        # becomes a report when an older copy grows along a different path.
        append("Other")
        work.head = "5"*64
        mixed, _ = read()
        append("Other")
        work.head = "6"*64
        self.assertEqual(read(mixed), read())
        events[-2]["event"].update(kind="PairHandoff", data=dict(member=member, phase="new", state="blocked"))
        work.head = "7"*64
        self.assertRaises(ValueError, read, mixed)
        self.assertEqual(read()[0].events[-1].state, "blocked")
        events[-3]["event"]["data"]["phase"] = "different"
        events[-2]["event"]["kind"] = "Other"
        self.assertRaises(ValueError, read, mixed)
