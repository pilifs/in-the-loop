"""CAM-06 on a disposable repository, journal and writer. Every agent, receipt and edit is invented."""
from __future__ import annotations

from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import contextlib
import shutil
import subprocess
import sys
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import test_campaign_integration as private
from factory.base.problem import Problem
from factory.base.refs import LINE, WriterError, encoded, key
from factory.landing import campaign_line, commit_origin, commit_writer, landing_record
from factory.older.sync_commands import writer as canonical
from factory.rules import campaign_admission as rules, campaign_queue as queue
from factory.services import campaign_fixture as lab, dispatch_campaign_lab, dispatch_lab, pair_moves, writer_gc
from factory.services.campaign_admission import Admission, Returning
from factory.services.dispatch_campaign import Permissions
from factory.services.dispatch_files import Vault
from factory.services.pair_dispatch import Dispatch
from cost_tier import cost  # noqa: E402

A, B, D, M, R, WRITER, spec = private.A, private.B, private.D, private.M, private.R, private.WRITER, private.spec
OLD, NEW, GOOD, OTHER = (letter * 40 for letter in "abcd")


class Rules(unittest.TestCase):
    """What can be decided without a journal, Git or a writer."""

    def test_an_attempt_is_settled_only_by_what_the_writer_has(self):
        def settled(reply, landed=False, **facts):
            return rules.disposition(reply, landed, **dict(dict(current=True), **facts))
        self.assertEqual([settled(None, current=False), settled(None, withdrawn=True)], ["never-sent"] * 2)
        with self.assertRaisesRegex(Problem, "can still be sent"):
            settled(None)
        self.assertEqual(settled("unknown"), "unknown")
        self.assertEqual(settled("unknown", landed=True, current=False), "accepted")
        self.assertEqual(settled("accepted", landed=True), "accepted")
        for final in (dict(current=False), dict(withdrawn=True), dict(refusals=["checks"]), dict(refusals=["trouble", "owner"])):
            self.assertEqual(settled("unknown", **final), "refused")
        for again in ("paused", "generation", "trouble", "interrupted", "fence"):
            self.assertEqual(settled("unknown", refusals=[again]), "unknown", again)
        for reply in ("refused", "never-sent"):
            self.assertEqual(settled(reply), reply)
        for reply, landed in ((None, True), ("refused", True), ("never-sent", True), ("accepted", False)):
            with self.subTest(reply=reply), self.assertRaisesRegex(Problem, "Investigate"):
                settled(reply, landed)

    def test_a_receipt_answers_only_the_attempt_that_was_recorded(self):
        sent = rules.attempt(dict(submission="commit/x", freeze=key("f"), expectedBase=OLD, revision=GOOD, more=1))
        receipt = dict(submission="commit/x", attempt=key(sent), before=OLD, candidate=GOOD, evidence=dict(campaignReturn=dict(freeze=key("f"))))
        self.assertTrue(rules.answered(sent, receipt))
        for change in (dict(submission="commit/y"), dict(attempt=key("another")), dict(before=NEW), dict(candidate=OTHER),
                       dict(evidence=dict(campaignReturn=dict(freeze=key("g"))))):
            self.assertFalse(rules.answered(sent, dict(receipt, **change)), change)

    def test_the_lock_is_shared_only_within_one_thread(self):
        integration = private.Integration.__new__(private.Integration)
        integration._deciding, integration.name, integration.work = None, "atlas", SimpleNamespace(root=Path("/nowhere"))
        taken = []

        @contextlib.contextmanager
        def lock(*_):
            if taken:
                raise Problem("another pair operation")
            taken.append(1)
            yield
            taken.pop()

        def other():
            with integration.deciding():
                self.fail("two threads decide at once")

        with patch.object(private.pairs.seats, "common_dir", return_value=None), patch.object(private.pairs.seats, "lock", lock):
            with integration.deciding(), integration.deciding(), ThreadPoolExecutor(1) as pool:
                self.assertIsInstance(pool.submit(other).exception(), Problem)
            with integration.deciding():
                self.assertEqual(taken, [1])
        self.assertEqual(taken, [])

    def test_every_new_commit_has_somebody_who_answers_for_it(self):
        rows = [[GOOD, OLD, NEW], [NEW, OLD]]
        self.assertEqual(rules.coverage(rows, [(A, {NEW})], {GOOD}), {GOOD: "automatic merge", NEW: [A]})
        self.assertEqual(rules.coverage([[NEW, OLD]], [(B, {NEW}), (A, {NEW})], set()), {NEW: sorted([A, B])})
        for rows, own, automatic in ((rows, {NEW}, set()), (rows, set(), {GOOD}), ([[NEW, OLD]], set(), {NEW}), ([], {NEW}, set())):  # noqa: B020  The rows are built before the loop starts.
            with self.assertRaises(Problem):
                rules.coverage(rows, [(A, own)], automatic)

    def test_a_return_with_a_missing_outcome_or_another_receipt_is_incomplete(self):
        receipt = dict(task=A, revision=NEW)
        good = dict(required={A: key("check")}, members={A: receipt}, included=[key(receipt)], revision=GOOD)
        rules.complete(good)
        for change in (dict(required={A: key("check"), B: key("check")}), dict(members={}), dict(included=[key("other")]), dict(revision="HEAD")):
            with self.subTest(change), self.assertRaises((Problem, ValueError)):
                rules.complete(dict(good, **change))


ON = dict(campaigns=[key("atlas")])


class Line(unittest.TestCase):
    """What the writer reads from Git, with stand-ins for its answers."""
    HEAD, SEATS = (campaign_line.ref("atlas", name) for name in ("head", "seats"))

    def writer(self, *rows):
        def call(*args, data=None):
            return "".join("\0".join(row) + "\n" for row in rows).encode() if args[0] == "for-each-ref" else self.fail(args)
        return SimpleNamespace(call=call, ancestor=lambda *_: False, root=Path("/nowhere"))

    def test_nothing_is_even_read_before_the_writer_has_enrolled_a_campaign(self):
        for mode in (dict(mode="active"), dict(mode="active", campaigns=[])):
            campaign_line.check(object(), mode, OLD, NEW)  # Refs or not: nobody asks for them.
            with self.assertRaisesRegex(WriterError, "not the private head"):
                campaign_line.check(object(), mode, OLD, NEW, "atlas")

    def test_a_lost_or_damaged_private_ref_stops_the_landing(self):
        good = ((self.HEAD, "commit", GOOD, ""), (self.SEATS, "blob", OLD, ""))
        self.assertEqual(campaign_line.kept(self.writer(*good), key("atlas")), dict(head=GOOD, seats=OLD))
        for rows in ((), good[:1], good[1:], ((self.HEAD, "commit", GOOD, "refs/heads/main"), good[1]), ((self.HEAD, "tag", GOOD, ""), good[1]),
                     (good[0], (self.SEATS, "commit", OLD, "")), (*good, (self.HEAD.replace("head", "pins/x"), "blob", OLD, ""))):
            with (self.subTest(rows), patch.object(campaign_line, "_workspaces", return_value={}), patch.object(campaign_line, "_placed", return_value=set()),
                  patch.object(campaign_line, "_commits", return_value=(set(), [])), self.assertRaisesRegex(WriterError, "lost|link or damaged")):
                campaign_line.check(self.writer(*rows), ON, OLD, NEW)

    def test_one_equal_file_is_chance_and_a_whole_equal_change_is_a_copy(self):
        private = {("card", "1"), ("LICENSE", "2")}
        def answer(mine):
            def placed(_, base, tip):
                return mine if tip == NEW else private if tip == GOOD else set()
            with (patch.object(campaign_line, "_workspaces", return_value={}), patch.object(campaign_line, "seats", return_value=dict(campaign="atlas", since=None, workspaces={}, released={})),
                  patch.object(campaign_line, "_commits", side_effect=lambda _, tips, base: ({*tips}, [[GOOD, OLD]] if GOOD in tips else [])),
                  patch.object(campaign_line, "_placed", side_effect=placed), patch.object(campaign_line, "_fork", return_value=OLD)):
                return campaign_line.holding(self.writer((self.HEAD, "commit", GOOD, ""), (self.SEATS, "blob", OLD, "")), OLD, NEW, ON["campaigns"])
        self.assertEqual(answer({("LICENSE", "2"), ("mine", "3")}), {})
        self.assertEqual(answer(set()), {})
        self.assertRegex(answer(private | {("mine", "3")})[key("atlas")][1], "copy")

    # guards: esc-19a02d54493f4dffbc446354ab5c2ff9
    def test_what_was_prepared_in_a_reserved_workspace_stays_private_wherever_it_stands_now(self):
        here, there, commits = key("Ash-W"), key("Yew-W"), [letter * 40 for letter in "12345"]
        rows = [dict(id=key(n), kind=landing_record.PREPARED, data=dict(candidate=commit), origin=dict(workspace=where))
                for n, (commit, where) in enumerate(zip(commits, (here, there, here, here, here)))]
        rows[3]["kind"] = "LandingRequested"
        del rows[1]["origin"]

        def private(since=None, workspaces=None, released=None, gone=()):
            def read(after):
                return dict(records=rows[[None, *(r["id"] for r in rows)].index(after):])
            def call(*_, data):
                return "".join("missing\n" if oid in gone else "commit\n" for oid in data.decode().split()).encode()
            writer = SimpleNamespace(ref=lambda _: rows[-1]["id"], record=SimpleNamespace(read=read), call=call)
            return campaign_line._prepared(writer, dict(since=since, workspaces=workspaces or {}, released=released or {}))
        self.assertEqual(private(workspaces={"Ash-W": here}), [commits[0], commits[2], commits[4]])
        self.assertEqual(private(workspaces={"Yew-W": there}), [])
        self.assertEqual(private(since=rows[0]["id"], workspaces={"Ash-W": here}), [commits[2], commits[4]])  # Not what was there before.
        self.assertEqual(private(released={here: rows[2]["id"]}), [commits[0], commits[2]])  # Nor what came after the release.
        self.assertEqual([private(released={here: ""}), private(since=rows[1]["id"], released={here: rows[1]["id"]})], [[], []])
        self.assertEqual(private(workspaces={"Ash-W": here}, gone=commits[:1]), [commits[2], commits[4]])
        # And that is what the decision goes by. Neither the head nor a workspace leads to this commit.
        seated = dict(campaign="atlas", since=None, workspaces={"Ash-W": here}, released={})
        writer = self.writer((self.HEAD, "commit", OLD, ""), (self.SEATS, "blob", OLD, ""))
        writer.ancestor, writer.ref = lambda revision, _: revision == OLD, lambda _: rows[-1]["id"]
        writer.record, listed = SimpleNamespace(read=lambda after: dict(records=rows)), writer.call
        writer.call = lambda *args, data=None: b"commit\n" * 3 if args[0] == "cat-file" else listed(*args)
        with (patch.object(campaign_line, "_workspaces", return_value={"Ash-W": [OLD]}), patch.object(campaign_line, "seats", return_value=seated),
              patch.object(campaign_line, "_commits", side_effect=lambda _, tips, base: ({*tips}, [])), patch.object(campaign_line, "_placed", return_value=set()),
              patch.object(campaign_line, "_fork", return_value=OLD)):
            self.assertRegex(campaign_line.holding(writer, OLD, commits[4], ON["campaigns"])[key("atlas")][1], "commits")
            self.assertEqual(campaign_line.holding(writer, OLD, commits[1], ON["campaigns"]), {})

    def test_a_campaign_reserves_no_workspace_later(self):
        seated = dict(campaign="atlas", since=None, workspaces={"Ash-W": key("place")}, released={})
        writer = self.writer((self.HEAD, "commit", OLD, ""), (self.SEATS, "blob", OLD, ""))
        writer.ref, writer.mode = lambda _: None, lambda: ON
        with patch.object(campaign_line, "seats", return_value=seated), self.assertRaisesRegex(WriterError, "not later: Birch-W"):
            campaign_line.reserve(writer, "atlas", {"Ash-W": Path("/a"), "Birch-W": Path("/b")})

    def test_a_private_commit_counts_until_the_line_has_it(self):
        def answer(landed):
            writer = self.writer((self.HEAD, "commit", GOOD, ""), (self.SEATS, "blob", OLD, ""))
            writer.ancestor = lambda revision, _: revision in landed
            def commits(_, tips, base):
                self.assertFalse(landed & {*tips})
                return {*tips, GOOD}, []
            with (patch.object(campaign_line, "_workspaces", return_value={}), patch.object(campaign_line, "seats", return_value=dict(campaign="atlas", since=None, workspaces={}, released={})),
                  patch.object(campaign_line, "_commits", side_effect=commits), patch.object(campaign_line, "_placed", return_value=set())):
                return campaign_line.holding(writer, OLD, NEW, ON["campaigns"])
        self.assertRegex(answer(set())[key("atlas")][1], "commits")
        self.assertEqual(answer({GOOD}), {})

    def test_reservations_that_cannot_be_read_are_not_taken_for_none(self):
        def seats(text):
            return campaign_line.seats(SimpleNamespace(call=lambda *_: text.encode()), OLD)
        good = dict(campaign="atlas", since=OLD, workspaces=dict(a=key("a")), released={key("b"): ""})
        self.assertEqual(seats(encoded(good)), good)
        self.assertEqual(seats(encoded(dict(good, since=None)))["since"], None)
        for text in ("", "[]", "{}", *(encoded({k: v for k, v in good.items() if k != left}) for left in good),
                     *(encoded(dict(good, **wrong)) for wrong in (dict(campaign=1), dict(since=1), dict(workspaces=["a"]), dict(workspaces=dict(a=1)),
                                                                  dict(released=[]), dict(released=dict(b=1)), dict(more=1)))):
            with self.subTest(text), self.assertRaisesRegex(WriterError, "can't be read"):
                seats(text)

    def test_a_missing_reserved_workspace_stops_the_landing(self):
        with (patch.object(campaign_line, "seats", return_value=dict(campaign="atlas", since=None, workspaces={"Ash-W": key("place")}, released={})), patch.object(campaign_line, "_workspaces", return_value={}),
              patch.object(campaign_line, "_commits", return_value=(set(), [])), patch.object(campaign_line, "_placed", return_value=set())):
            with self.assertRaisesRegex(WriterError, "Ash-W, which is gone"):
                campaign_line.check(self.writer((self.HEAD, "commit", GOOD, ""), (self.SEATS, "blob", OLD, "")), ON, OLD, NEW)

    def test_one_receipt_answers_for_the_parent_too(self):
        self.assertEqual(commit_writer.receipt_aliases("commit/x", {}), {})
        self.assertEqual(commit_writer.receipt_aliases("commit/x", dict(campaignReturn=dict(parent="Q801"))), {"campaign-return/Q801": None})


@cost("tool")
@unittest.skipUnless(shutil.which("itl") and shutil.which("jj"), "needs the local ITL client and jj")
class Workshop(unittest.TestCase):
    do, assign, make, review, trial = (getattr(private.Workshop, name) for name in ("do", "assign", "make", "review", "trial"))

    def begin(self, *specs):
        self.enterContext(patch.object(pair_moves.run_common, "loops_in", return_value=[]))
        checks = dict(whole=private.whole, units=private.units, rate=lambda p, r: private.answer(private.value(p, r, "rate", 0) > 0))
        self.j = self.enterContext(lab.workshop(("Ash", "Birch", "Yew"), checks=checks))
        located = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=self.j.homes / "Ash-W", text=True).strip()
        self.assertIn(Path(located), (self.j.root, self.j.homes / "Ash-W"))  # Never the checkout under test.
        self.writer, self.services = lab.canonical(self.j)
        self.a = self.again()
        self.i, self.b, self.q = self.a.i, self.a.i.branch, self.a.i.queue
        proposal = lab.proposal(self.j, ("Ash", "Birch"))
        required = {t["task"]: t["check"] for t in specs}
        proposal["frozen"] = queue.commission(proposal, required)
        first = self.b.campaigns.admit(D, proposal)
        self.b.open(M, "atlas", "atlas-merge", key("open"))
        self.b.protect(M, "atlas")
        self.j.protect(self.b.campaigns.inspect("atlas"), ("dispatch",))
        with self.assertRaisesRegex(Problem, "protections required"):
            self.b.campaigns.change(D, "atlas", first, 1, "start", key("start"))
        self.a.reserve(D)
        self.b.campaigns.change(D, "atlas", first, 1, "start", key("start"))
        self.do("commission", required=required)
        self.do("plan", specs=list(specs))
        self.i.start(D, R)
        actors = dispatch_lab.fixtures(self.j, dict(seats=[]), {})
        verifier, signer = self.enterContext(dispatch_lab.signer(self.j.env, None))
        top = self.j.root.parent
        dispatch = Dispatch(self.j, Vault(top / "grants"), key("workshop"), verifier)
        self.operator = dispatch_campaign_lab.Trial(dispatch_lab.Lab(dispatch, top / "packet", actors, signer), int(time.time()))
        dispatch.clock = lambda: self.operator.now
        self.desk = Permissions(dispatch)
        self.terms = {name: dict(phase="card", goal="Check the card.", areas=[]) for name in required}
        self.grant = self.operator.sign(self.desk.prepare("atlas", "Test the album.", self.terms, until=self.operator.now + 3600))

    def again(self):
        """As a new process would open it after a crash."""
        return Admission(self.j, "atlas", commit_writer.Authority(self.j.root) if hasattr(self, "a") else self.writer, self.services)

    def change(self, action, **fields):
        view = self.b.campaigns.inspect("atlas")
        return self.b.campaigns.change(D, "atlas", view["head"], view["generation"], action, key(action), **fields)

    def line(self):
        return self.writer.ref(LINE)

    def moves(self):
        """How often the line has moved, and how often with the campaign."""
        head, landed = self.writer.ref(commit_writer.JOURNAL), []
        while head:
            doc, _ = self.writer.read(head)
            landed.append(bool(doc.get("evidence", {}).get("campaignReturn")))
            head = doc["previous"]
        return len(landed) - 1, sum(landed)

    def ordinary(self, **edits):
        """An ordinary pair's change on the current line."""
        place = self.j.homes / "Yew-W"
        pair_moves.jj(place, "new", self.line(), snapshot=True)
        return self.make(place, **edits)

    def land(self, revision, name="ordinary/"):
        return canonical.submit(self.services, self.writer, name + revision, self.line(), revision)

    def prepare(self, place, **edits):
        """A commit with the writer's own tools, which leave a record of the workspace. Then the workspace moves on."""
        before, revision = pair_moves.inspect(place).parent, self.make(place, **edits)
        origin = commit_origin.Operation.start(place).selected(1, revision, revision, sorted(edits), [])
        self.writer.request("commit/" + key(revision), before, revision, prepared=True, origin=origin)
        pair_moves.jj(place, "new", before, snapshot=True)
        return revision

    def refused(self, revision, why="private work of the campaign atlas", direct=True):
        before = self.line()
        with self.assertRaisesRegex(Problem, why):
            self.land(revision)
        if not direct:
            return
        # Also for whoever goes straight to the writer.
        request = self.writer.request("direct/" + revision, before, revision)
        answer = self.writer.admit(request["attempt"], lambda *_: self.fail("evaluated private work"))
        self.assertEqual(answer["state"], "blocked")
        self.assertRegex(answer["reason"], why if self.writer.ancestor(before, revision) else "expected parent")
        self.assertEqual(self.line(), before)

    def finished(self, **edits):
        """One accepted contribution, and the queue has nothing left to do."""
        ash = self.assign("Ash", A)
        self.i.advance(M, self.trial(self.review(ash, **edits or dict(units=4))))
        for room in ash[:2]:
            room.close()
        self.do("finish")

    def frozen(self, **edits):
        self.finished(**edits)
        return self.approve()

    def approve(self):
        found = self.i.freeze(M)
        self.i.verdict(R, found, True)
        return found


class Return(Workshop):
    @cost("tool")
    def test_a_campaign_lands_once_while_ordinary_work_goes_on(self):
        self.begin(spec(A))
        self.assertEqual(self.land(self.ordinary(title="ordinary"))["state"], "accepted")
        self.assertEqual(self.writer.mode()["campaigns"], [key("atlas")])
        self.finished(units=4)
        first = self.i.freeze(M)
        with self.assertRaisesRegex(Problem, "stale or already attempted"):  # The line has moved since the campaign began.
            self.a.submit(WRITER, first)
        self.assertEqual(self.a.settle(WRITER, first)["result"], "never-sent")
        merged = self.trial()
        self.i.verdict(R, merged, True)
        self.i.advance(M, merged)
        frozen, before = self.approve(), self.line()
        for actor in (M, D, R):
            with self.assertRaisesRegex(Problem, "only the canonical watcher"):
                self.a.submit(actor, frozen)
        answer = self.a.submit(WRITER, frozen)
        self.assertEqual((answer["result"], answer["before"], answer["after"]), ("accepted", before, self.b.head("atlas")))
        self.assertEqual((self.line(), self.moves()), (answer["after"], (2, 1)))
        self.assertEqual(self.again().submit(WRITER, frozen), answer)
        self.assertEqual(self.moves(), (2, 1))
        found = self.a.outcomes()
        self.assertEqual({k: found["tasks"][A][k] for k in ("canonical", "submission")}, dict(canonical="indirect", submission=answer["submission"]))
        self.assertEqual((found["parent"], found["receipt"]["descriptor"], found["places"]),
                         ("Q801", answer["descriptor"], {"the line": True, "develop": False, "main": False}))
        coverage = self.writer.receipt("campaign-return/Q801")["evidence"]["campaignReturn"]["coverage"]
        self.assertEqual(sorted(map(str, coverage.values())), sorted([str([A]), "automatic merge", "automatic merge"]))
        self.assertEqual(self.land(self.ordinary(later=1))["state"], "accepted")
        # The writer's clean-up knows both names of the receipt.
        refs = dict(row.split() for row in self.writer.call("for-each-ref", "--format=%(refname) %(objectname)", commit_writer.PREFIX).decode().splitlines())
        writer_gc.descriptors(self.writer, refs)

    @cost("tool")
    def test_a_pause_right_before_the_decision_moves_nothing_and_the_old_permission_never_returns(self):
        self.begin(spec(A))
        frozen, step, seen = self.frozen(), self.writer.record.step, []

        def pause(*args, **kwargs):
            """The writer has checked everything and holds its lock. Now somebody pauses."""
            if not seen:
                seen.append(self.change("pause"))
            return step(*args, **kwargs)

        evaluated = canonical.Evidence.evaluate
        def last(check, request, satisfied):
            found = evaluated(check, request, satisfied)
            self.writer.record.step = pause
            return found

        with patch.object(canonical.Evidence, "evaluate", last):
            answer = self.a.submit(WRITER, frozen)
        self.writer.record.step = step
        self.assertEqual((answer["result"], self.moves(), self.b.campaigns.inspect("atlas")["state"]), ("refused", (0, 0), "paused"))
        self.assertRaises(Problem, self.change, "close")
        self.assertRaises(Problem, self.change, "release", team="Ash")
        self.assertEqual(self.land(self.ordinary(title="during the pause"))["state"], "accepted")
        self.change("resume")
        self.assertEqual(self.a.submit(WRITER, frozen)["result"], "refused")
        self.assertEqual(self.moves(), (1, 0))

    @cost("tool")
    def test_a_pause_waits_for_the_decision_and_then_finds_the_one_receipt(self):
        self.begin(spec(A))
        frozen, tried = self.frozen(), []

        def lost(attempt):
            """The line has moved. The locks are still held, and nobody has heard of it."""
            with self.assertRaisesRegex(Problem, "another pair operation"):
                self.change("pause")
            tried.append(attempt)
            raise InterruptedError("lost reply")

        with patch.object(self.writer.record, "landed", side_effect=lost), self.assertRaises(InterruptedError):
            self.a.submit(WRITER, frozen)
        self.assertEqual((len(tried), self.moves()), (1, (1, 1)))
        self.assertEqual(self.a._reply(frozen), "unknown")
        self.change("pause")
        answer = self.again().submit(WRITER, frozen)
        self.assertEqual((answer["result"], answer["attempt"], answer["after"]), ("accepted", tried[0], self.line()))
        self.assertEqual(self.again().submit(WRITER, frozen)["descriptor"], answer["descriptor"])
        self.assertEqual([e["result"] for e in self.i.history() if e["action"] == "writer"], ["unknown", "accepted"])
        self.assertEqual(self.moves(), (1, 1))
        for blocked in (("close", {}), ("release", dict(team="Ash"))):  # Not while it is paused.
            self.assertRaises(Problem, self.change, blocked[0], **blocked[1])
        self.change("resume")
        self.b.protect(M, "atlas")
        ours = self.prepare(self.j.homes / "Ash-W", ours=1)
        self.refused(ours)
        self.change("close")
        self.change("release", team="Ash")
        self.assertTrue(self.a.reserve(D))
        self.assertFalse(self.a.reserve(D))
        self.refused(ours)
        # Ash is an ordinary pair again. Birch isn't yet.
        for team, free in (("Ash", True), ("Birch", False)):
            place = self.j.homes / (team + "-W")
            pair_moves.jj(place, "new", self.line(), snapshot=True)
            made = self.prepare(place, **{team: 1})
            if free:
                self.assertEqual(self.land(made)["state"], "accepted")
            else:
                self.refused(made)

    @cost("tool")
    def test_a_writer_that_died_in_the_middle_of_its_step_is_finished_before_anything_is_settled(self):
        self.begin(spec(A))
        frozen, command = self.frozen(), self.writer.command

        def killed(*args, **kwargs):
            found = command(*args, **kwargs)
            if args[0] == "update-ref" and b"campaign" not in (kwargs.get("data") or b"") and LINE.encode() in (kwargs.get("data") or b""):
                raise KeyboardInterrupt
            return found

        with patch.object(self.writer, "command", side_effect=killed), self.assertRaises(KeyboardInterrupt):
            self.a.submit(WRITER, frozen)
        self.assertEqual(self.again().settle(WRITER, frozen)["result"], "accepted")
        self.assertEqual(self.moves(), (1, 1))


class Replacement(Workshop):
    @cost("tool")
    def test_a_line_that_moves_during_admission_leads_to_one_reviewed_repair(self):
        self.begin(spec(A))
        frozen, evaluated, moved = self.frozen(units=5), canonical.Evidence.evaluate, []

        def race(check, request, satisfied):
            if request["submission"].startswith("commit/") and not moved:
                moved.append(self.land(self.ordinary(pace=3))["after"])
            return evaluated(check, request, satisfied)

        with patch.object(canonical, "submit", side_effect=InterruptedError), self.assertRaises(InterruptedError):
            self.a.submit(WRITER, frozen)
        # Recorded as sent, and the writer has never heard of it. Until that is settled nothing takes its place.
        self.assertEqual(self.a.settle(WRITER, frozen)["result"], "unknown")
        self.assertRaises(Problem, self.i.writer, WRITER, frozen, "never-sent", key("silence"))
        with patch.object(canonical.Evidence, "evaluate", race):
            answer = self.a.submit(WRITER, frozen)
        self.assertEqual((answer["result"], self.moves(), self.line()), ("refused", (1, 0), moved[0]))
        old = key(self.a._sent(frozen))
        self.assertEqual([r["attempt"] for r in answer["attempts"]], [old])
        failed = self.trial()
        self.i.reopen(D, failed)
        again = self.assign("Ash", A, "two")
        correction = self.trial(self.review(again, units=3))
        self.i.verdict(R, correction, True)
        self.i.advance(M, correction)
        for room in again[:2]:
            room.close()
        self.do("finish")
        current = self.i.freeze(M)
        self.assertRaises(Problem, self.a.submit, WRITER, current)  # Not reviewed yet, and the old review doesn't count.
        self.i.verdict(R, current, True)
        with patch.object(self.writer.record, "landed", side_effect=InterruptedError), self.assertRaises(InterruptedError):
            self.a.submit(WRITER, current)
        self.assertEqual(self.a.submit(WRITER, frozen)["result"], "refused")
        answer = self.a.submit(WRITER, current)
        self.assertEqual((answer["result"], answer["before"], self.moves()), ("accepted", moved[0], (2, 1)))
        self.assertEqual(self.a.settle(WRITER, frozen)["result"], "refused")  # Its work is on the line now, by the replacement.
        row = self.a.outcomes()["tasks"][A]
        self.assertEqual((row["attempt"], row["submission"]), (2, answer["submission"]))
        self.assertEqual(self.writer.receipt("campaign-return/Q801")["evidence"]["campaignReturn"]["replaces"], dict(freeze=frozen, result="refused", attempt=old))
        asked = [r["data"] for r in self.writer.record._rows(self.writer.ref(landing_record.CHAIN), None) if r["kind"] == "LandingRequested"]
        self.assertEqual({r["replaces"] for r in asked if r["attempt"] == answer["attempt"] and "replaces" in r}, {old})

    @cost("tool")
    def test_only_the_exact_reviewed_return_passes_the_last_check(self):
        self.begin(spec(A))
        frozen = self.frozen(units=4)
        good, base, head = self.a.document(frozen), self.line(), self.b.head("atlas")
        tree = self.writer.call("show", "-s", "--format=%T", head).decode().strip()
        same = self.writer.call("-c", "user.name=Trial", "-c", "user.email=a@example.invalid", "commit-tree", tree, "-p", base, "-m", "the same files").decode().strip()
        place = self.j.homes / "atlas-merge"
        edited = self.make(place, units=3)
        self.a._note(frozen, "unknown", rules.attempt(good))

        def answer(candidate, document, name="commit/try-"):
            request = self.writer.request(name + key([candidate, document])[:12], base, candidate)
            found = self.writer.admit(request["attempt"], lambda *_: dict(integrity=dict(errors=0)), returning=Returning(self.a, document))
            self.assertEqual((found["state"], self.line()), ("blocked", base), found)
            return found["reason"]

        self.assertRegex(answer(same, good), "not the private head")
        self.assertRegex(answer(edited, good), "not the private head")
        self.assertRegex(answer(head, good), "another attempt")  # The right commit under another name.
        request = self.writer.request(good["submission"], base, head)  # And under the right name, asked for by somebody else.
        found = self.writer.admit(request["attempt"], lambda *_: dict(integrity=dict(errors=0)), returning=Returning(self.a, good))
        self.assertRegex(found["reason"], "another attempt")
        with patch.object(self.writer.record, "unanswered", return_value=[dict(kind="LandingRefused", data=dict(reason="owner"))]):
            self.assertEqual(self.a.settle(WRITER, frozen)["result"], "unknown")  # What the writer said to them says nothing about ours.
        for change in (dict(members={}), dict(included=[]), dict(review=key("other")), dict(checks=key("other")), dict(generation=2),
                       dict(coverage={})):
            with self.subTest(change):
                self.assertRegex(answer(head, dict(good, **change)), "changed after it was sent")
        for revision in (same, edited):
            self.refused(revision)
        # The reviewer takes the permission back and gives it again. That is another decision, and another attempt.
        self.i.verdict(R, frozen, False)
        self.i.verdict(R, frozen, True)
        self.assertNotEqual(self.i.ready(frozen, sent=True)["submission"], good["submission"])
        found = self.a.submit(WRITER, frozen)
        self.assertEqual((found["result"], self.moves()), ("refused", (0, 0)))
        self.assertIn("another attempt", found["why"])
        again = self.i.freeze(M)
        self.assertNotEqual(again, frozen)
        self.assertRaises(Problem, self.a.submit, WRITER, again)
        self.i.verdict(R, again, True)
        with self.assertRaisesRegex(Problem, "can still be sent"):
            self.a.settle(WRITER, again)
        self.assertEqual(self.a.submit(WRITER, again)["result"], "accepted")
        # If one of the writer's two names for the receipt is lost, nobody may take that for a refusal.
        receipt = self.writer.receipt
        for lost in ("campaign-return/Q801", self.a._sent(again)["submission"]):
            with patch.object(self.writer, "receipt", side_effect=lambda name: None if name == lost else receipt(name)):
                with self.subTest(lost), self.assertRaisesRegex(Problem, "Investigate"):
                    self.a.settle(WRITER, again)


class Exclusion(Workshop):
    @cost("tool")
    def test_private_work_lands_by_no_other_way_also_after_the_campaign_is_abandoned(self):
        self.begin(spec(A), spec(B, 2))
        ash, birch = self.assign("Ash", A), self.assign("Birch", B)
        self.i.advance(M, self.trial(self.review(ash, units=5)))
        failed = self.trial(self.review(birch, rate=3))
        self.assertRaises(Problem, self.i.advance, M, failed)
        self.writer.set_mode("paused")  # Another generation of the control state keeps the campaign.
        self.writer.set_mode("active")
        self.assertTrue(commit_writer.Authority(self.j.root).mode()["campaigns"])
        child, tried = (e["source"] for e in self.i.history() if e["action"] == "trial")
        unreported = self.make(self.j.homes / "Birch-W", later=1)
        # Ash reports a second revision and then puts it aside. No workspace leads to it any more.
        pair_moves.sync(ash[0])
        aside = self.make(ash[0].root, aside=1)
        ash[0].status("working", "card", revision=aside)
        pair_moves.jj(ash[0].root, "new", self.b.head("atlas"), snapshot=True)
        yew = self.j.homes / "Yew-W"
        own = self.ordinary(title="own")
        pair_moves.jj(yew, "new", own, child, snapshot=True)
        partial = self.make(yew, more=1)
        pair_moves.jj(yew, "new", tried, snapshot=True)
        descendant = self.make(yew, rate=1)
        pair_moves.jj(yew, "new", self.line(), snapshot=True)
        copied = self.make(yew, units=5, note=1)
        for name, revision in dict(head=self.b.head("atlas"), child=child, rejected=tried, unreported=unreported, aside=aside, partial=partial,
                                   descendant=descendant, copied=copied).items():
            with self.subTest(name):
                self.refused(revision, direct=name in ("child", "copied"))
        from factory.landing.writer_workspace import land_candidate
        for target in (child, "Birch-W"):
            for preview in (True, False):
                with self.assertRaisesRegex(Problem, "private work of the campaign atlas"):
                    land_candidate(self.services, self.writer, target, dry_run=preview)
        self.assertEqual(land_candidate(self.services, self.writer, own)["state"], "accepted")
        self.change("pause")
        self.refused(child)
        self.change("abandon")
        self.refused(child)
        self.assertEqual(self.land(self.ordinary(after=1))["state"], "accepted")
        self.assertEqual(self.moves(), (2, 0))


if __name__ == "__main__":
    unittest.main()
