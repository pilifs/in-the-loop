"""Unattended work uses a disposable journal, signed list and simulated notice clients."""
from pathlib import Path
import os
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost
from engine.python import itl_work as itl
from factory import dispatch_bundle
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.commands import dispatch
from factory.rules import blanket as policy
from factory.rules.pair_dispatch import canonical, digest
from factory.services import dispatch_approval as terminal, dispatch_blanket as window, dispatch_decisions as notes
from factory.services import dispatch_groups as groups, dispatch_installation, dispatch_lab, dispatch_list as lists
from factory.services.dispatch_delivery import Deliveries


class Shift(unittest.TestCase):
    def setUp(self):
        self.lab = lab = self.enterContext(dispatch_lab.rehearsal(2))
        self.d = lab.dispatch
        self.d.programs = Mock()
        self.d.programs.queue.return_value = True
        self.d.clock = lambda: 100
        self.desk = Deliveries(self.d)
        self.work = self.d.work
        # This fixture has one writer. Reuse identical read responses only between journal writes.
        # Cache bytes so callers still decode a fresh result on every read.
        run, reads = self.work._run, {}
        def transport(args, text, directory, timeout):
            if args[2] not in ("ask", "list", "show"):
                reads.clear()
                return run(args, text, directory, timeout)
            lookup = tuple(args), text
            if lookup not in reads:
                reads[lookup] = run(args, text, directory, timeout)
            return reads[lookup]
        self.work._run = transport
        self.seats = ["Birch-W", "Birch-R"]
        self.author = lab.actors[dispatch_lab.ADVISOR]
        self.page = lab.packet.parent / "album.md"
        self.page.write_text("Prepare a leaf index. Choose a layout and check the colors.")
        self.enterContext(patch.object(terminal, "foreground"))
        self.enterContext(patch.object(terminal, "display"))
        self.sign = self.enterContext(patch.object(terminal, "sign", side_effect=lambda _, raw: lab.sign(raw)))
        self.enterContext(patch.object(dispatch_installation, "connect", return_value=self.d))
        self.enterContext(patch.object(window.sources, "tip", return_value="a"*40))
        entries = [dict(queue=q, title="Leaf index", pages=[str(self.page)], pairs=["Birch"]) for q in ("Q1", "Q2")]
        lab.packet.write_bytes(canonical(dict(entries=entries)))
        self.book = lists.freeze(self.d, self.author, lab.packet)
        self.members = {s: self.work.value(pairing.active(s))[0] for s in self.seats}

    def open(self, unattended=True, *, hold=False, hold_queue=("Q2",), directions=None):
        options = ["--unattended"] if unattended else []
        if directions is not None:
            options.extend(["--directions", str(directions)])
        if hold:
            options.append("--hold-landings")
        if hold_queue:
            options.extend(["--hold-queue", *hold_queue])
        self.assertEqual(terminal.operator(["open", "--blanket", "--hours", "1", "--list", self.book, *options]), 0)
        self.grant, self.ref = window.current(self.d)
        self.assertEqual(policy.unattended(self.grant), unattended)
        # A separately packaged reader must also recognize the signed format after the window ends.
        archive = self.lab.packet.parent / "dispatch"
        if archive.exists():
            return
        dispatch_bundle.build(archive)
        result = subprocess.run([archive, "decisions", self.grant["number"]], text=True, capture_output=True,
                                env=dict(PATH=os.environ["PATH"], CLAUDE_CODE_SESSION_ID=self.author["id"]), timeout=4)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Advisor notes only", result.stdout)

    def report(self, name, state, text=None):
        member = self.members[name]
        ref = key(["closed", member]) if state == "closed" else uuid.uuid4().hex
        data = dict(member=member, state=state, phase="album")
        if state in ("handoff", "reviewed"):
            data.update(base="a"*40, revision="b"*40)
        if text:
            raw = text.encode()
            folder = self.lab.packet.parent / "state/in-the-loop/pairs" / key(str(self.lab.packet.parent / "git/.git"))
            folder.mkdir(parents=True, exist_ok=True)
            (folder / digest(raw)).write_bytes(raw)
            data.update(digest=digest(raw), report={"in": "pairs", "id": digest(raw)})
        ops = [itl.record(ref, "PairHandoff", 1, "pairs/"+ref, data, actor=self.lab.actors[name], inputs=[member])]
        if state == "closed":
            marker = pairing.active(name)
            ops.append(itl.put(marker, None, self.work.value(marker)[1]))
        self.work.apply(*ops)
        return ref

    def close(self):
        for name in self.seats:
            self.report(name, "closed")

    def join(self, number, *, report=True):
        for name in self.seats:
            member = key(["assignment", name, "Birch", number])
            marker = pairing.active(name)
            data = dict(self.work.show(self.members[name])["event"]["data"], round=number)
            self.work.apply(itl.record(member, "PairAssigned", 1, "pairs/"+member, data,
                                       actor=self.lab.actors[name], inputs=[]),
                            itl.put(marker, member, self.work.value(marker)[1]))
            self.members[name] = member
            if report:
                self.report(name, "working")

    def packet(self, category="queue", reference="Q1", number="Birch-q1", text="Prepare the index.", seats=None):
        seats = seats or self.seats
        section = dict(category=category, reference=reference, sensitive="no", text=text, members=seats)
        if number:
            section.update(round=number)
        return dict(seats=seats, everybody="Check the colors.", message="Leaf album",
                    sections=[section], expires="1970-01-01T02:00:00Z")

    def send(self, *packets, yours=()):
        self.lab.packet.write_bytes(canonical(dict(messages=list(packets), yours=list(yours),
                                                  windows=dict(zip(self.seats, [1, 2])))))
        expected = self.grant["number"] if policy.unattended(self.grant) else ""
        return dispatch.group.__wrapped__(self.desk, self.author, self.lab.packet, window=expected)

    def released(self, result):
        self.assertEqual(len(result.data["batches"]), 1, result.lines)
        self.assertNotIn("dispatch-approve", "\n".join(result.lines))
        _, batch = result.data["batches"][0]
        return self.desk.manifest(batch)

    def collect(self, message):
        replies = []
        for seat in message["recipients"]:
            actor = self.lab.actors[seat["name"]]
            replies.append(self.desk.read(seat["delivery"], actor))
            self.desk.read(seat["delivery"], actor, acknowledge=True)
        return replies

    def start(self):
        self.close()
        self.open()
        start = self.released(self.send(self.packet()))
        self.assertIn("main:18 may choose", self.collect(start)[0])
        self.join("Birch-q1")

    @cost("tool")
    def test_one_opening_covers_the_start_a_choice_and_followup_after_restart(self):
        self.start()
        self.desk = Deliveries(self.d)
        question = self.report("Birch-W", "waiting", "Order by leaf size or by color?")
        packet = self.packet("answer", dict(question=question, queue="Q1"), None, "Use option two.", ["Birch-W"])
        reply = self.released(self.send(packet))
        self.assertIn("Use option two.", self.collect(reply)[0])
        self.assertEqual(self.send(packet).data["batches"], [])
        self.close()
        follow = self.released(self.send(self.packet("followup", "Q1", "second", "Review the index again.")))
        self.assertIn("Start round second", self.collect(follow)[0])
        self.assertEqual(self.sign.call_count, 1)
        self.assertEqual(len(list(self.work.events(kind=policy.APPROVAL))), 3)
        self.assertEqual(list(self.work.events(kind="DispatchChatApproval")), [])

    @cost("tool")
    def test_parked_exceptions_do_not_offer_approval_or_block_a_sibling(self):
        self.close()
        self.open()
        held = self.packet("queue", "Q2", "Birch-q2")
        result = self.send(held, self.packet(), yours=["Which project comes next?"])
        self.released(result)
        self.assertEqual(set(notes.latest(self.d, self.grant, self.ref)), {"1-1", "1-direct-1"})
        self.assertIn("held queue item", notes.latest(self.d, self.grant, self.ref)["1-1"]["reason"])
        self.assertNotIn("dispatch-approve", "\n".join(groups.listing(self.d, 1)))
        with self.assertRaisesRegex(Problem, "no personal fallback"):
            groups.prepare(self.d, "1-1")
        self.assertEqual(window.release(self.desk, self.author, "1-all")[1], [])
        self.assertEqual(self.d.programs.queue.call_count, 1)

    @cost("tool")
    def test_directions_and_answers_recheck_the_active_work_at_first_read(self):
        self.start()
        bad = self.packet("direction", "Q3", None)
        self.assertFalse(self.send(bad).data["batches"])
        instruction = self.released(self.send(self.packet("direction", "Q1", None, "Correct the labels.")))
        self.assertIn("Correct the labels.", self.collect(instruction)[0])
        question = self.report("Birch-W", "waiting", "Choose a color.")
        msg = self.released(self.send(self.packet("answer", dict(question=question, queue="Q1"),
                                                  None, "Choose green.", ["Birch-W"])))
        self.report("Birch-W", "working")
        with self.assertRaisesRegex(Problem, "no longer waiting"):
            self.collect(msg)

    @cost("tool")
    def test_ordinary_grants_keep_drafting_and_do_not_gain_routine_decisions(self):
        self.open(unattended=False)
        result = self.send(self.packet("direction", "Q1", None))
        self.assertNotIn("batches", result.data)
        self.assertIn("dispatch-approve", "\n".join(result.lines))
        self.assertEqual(window.release(self.desk, self.author, "1-all")[1], [])
        self.assertEqual(list(self.work.events(kind=policy.APPROVAL)), [])

    @cost("tool")
    def test_an_offered_start_needs_the_same_window_until_first_read(self):
        from factory.services import dispatch_impact
        self.close()
        self.open()
        message = self.released(self.send(self.packet()))
        impact = dispatch_impact.inspect(self.d, self.ref)
        self.assertFalse(impact.gaps)
        self.assertTrue(any(r.state == "accepted" and "ends on replacement" in r.effect for r in impact.deliveries))
        self.open(unattended=False)
        with self.assertRaisesRegex(Problem, "not active"):
            dispatch.group.__wrapped__(self.desk, self.author, self.lab.packet, window="B1")
        with self.assertRaisesRegex(Problem, "replaced"):
            self.collect(message)
        self.assertEqual(self.d.programs.queue.call_count, 1)

    @cost("tool")
    def test_changed_page_and_deadline_stop_unread_work_without_personal_fallback(self):
        self.close()
        self.open()
        message = self.released(self.send(self.packet()))
        original = self.page.read_bytes()
        self.page.write_text("Different work.")
        with self.assertRaisesRegex(Problem, "page changed"):
            self.collect(message)
        self.page.write_bytes(original)
        # The window ends before the message itself.
        self.d.clock = lambda: self.grant["until"]
        with self.assertRaisesRegex(Problem, "expired"):
            self.collect(message)

    @cost("tool")
    def test_busy_pair_waits_and_sensitive_items_are_never_released(self):
        self.open()
        uncertain = self.packet()
        uncertain["sections"][0]["sensitive"] = "unsure"
        result = self.send(self.packet(), uncertain, self.packet(text="Skip the review."),
                           self.packet("followup", "Q1", "more"))
        self.assertFalse(result.data["batches"])
        self.assertIn("retry release after both close", "\n".join(result.lines))
        self.assertEqual(set(notes.latest(self.d, self.grant, self.ref)), {"1-2", "1-3", "1-4"})
        self.close()
        self.assertEqual(len(window.release(self.desk, self.author, "1-1")[1]), 1)
        self.assertEqual(self.d.programs.queue.call_count, 1)

    @cost("tool")
    def test_close_waits_for_the_landing_and_preserves_ordinary_review(self):
        from factory.services import dispatch_line as line
        self.start()
        self.report("Birch-W", "handoff", "Index checked.")
        self.report("Birch-R", "reviewed", "Layout matches.")
        packet = self.packet("close", dict(team="Birch", round="Birch-q1"), None, "Check the landing and close.")
        with patch.object(line, "missing", return_value=["b"*40]), patch.object(line, "tip", return_value=b"c"*40), \
                patch.object(line, "git", return_value=b""):
            result = self.send(packet)
            self.assertIn("try again after the landing", "\n".join(result.lines))
            self.assertEqual(notes.latest(self.d, self.grant, self.ref), {})
        with patch.object(line, "missing", return_value=[]), patch.object(line, "confirmation", return_value="Landed."):
            _, batches = window.release(self.desk, self.author, "2-all")
            self.assertEqual(len(batches), 1)
            message = self.desk.manifest(batches[0][1])
            self.assertIn("close this round", self.collect(message)[0])
        self.assertEqual(self.sign.call_count, 1)

    @cost("tool")
    def test_superseded_answer_or_direction_does_not_block_the_seat_or_poison_its_mailbox(self):
        from factory.services import dispatch_blanket_limits as limits, dispatch_line as line
        from factory.services import dispatch_recipient as recipient, dispatch_window as view
        self.start()
        worker = self.lab.actors["Birch-W"]
        question = self.report("Birch-W", "waiting", "Choose a color.")
        answer = self.released(self.send(self.packet("answer", dict(question=question, queue="Q1"),
                                                     None, "Choose green.", ["Birch-W"])))
        answer_batch = self.work.show(answer["recipients"][0]["delivery"])["event"]["data"]["batch"]
        self.report("Birch-W", "working")
        with self.assertRaisesRegex(Problem, "no longer waiting"):
            self.collect(answer)
        page = recipient.mailbox(self.desk, worker)
        self.assertTrue(page["empty"] and not page["gap"], page)
        self.assertEqual(self.desk.status(answer_batch)[0]["availability"], "superseded")
        # Advancing past the 30-minute idle threshold must not count the superseded answer as a miss.
        self.d.clock = lambda: 100 + policy.LIMITS["idle"] + 60
        _, stopped, outstanding, _ = limits.inspect(self.d, self.grant, self.ref)
        self.assertFalse(stopped)
        self.assertNotIn("Birch-W", outstanding)
        self.assertNotIn("Unconfirmed deliveries", "\n".join(view.summary(self.desk, self.author)))
        # Follow-on direction succeeds; once Birch-W posts testing, the unread direction also retires cleanly.
        direction = self.released(self.send(self.packet("direction", "Q1", None, "Adjust the legend.", ["Birch-W"])))
        self.report("Birch-W", "testing")
        with self.assertRaisesRegex(Problem, "report changed since this direction was frozen"):
            self.collect(direction)
        page = recipient.mailbox(self.desk, worker)
        self.assertTrue(page["empty"] and not page["gap"], page)
        self.report("Birch-W", "handoff", "Index checked.")
        self.report("Birch-R", "reviewed", "Layout matches.")
        close_packet = self.packet("close", dict(team="Birch", round="Birch-q1"), None, "Check the landing and close.")
        with patch.object(line, "missing", return_value=[]), patch.object(line, "confirmation", return_value="Landed."):
            closed = self.released(self.send(close_packet))
            self.assertIn("close this round", self.collect(closed)[0])
        # A modified signed page on disk must still fail closed as a mailbox gap.
        self.close()
        again = self.released(self.send(self.packet("followup", "Q1", "second", "Review again.")))
        original = self.page.read_bytes()
        try:
            self.page.write_text("Tampered work.")
            with self.assertRaisesRegex(Problem, "page changed"):
                self.collect(again)
            self.assertTrue(recipient.mailbox(self.desk, worker)["gap"])
        finally:
            self.page.write_bytes(original)

    @cost("tool")
    def test_replacing_an_unattended_window_frees_unread_starts_closes_holds_and_window_view(self):
        from factory.services import dispatch_blanket_audit as audit, dispatch_impact
        from factory.services import dispatch_line as line, dispatch_window as view
        self.close()
        self.open(hold=True)
        unread = self.released(self.send(self.packet()))
        impact = dispatch_impact.inspect(self.d, self.ref)
        self.assertFalse(impact.gaps)
        self.assertTrue(any("no verified read · no continuing hold after replacement" in r.hold
                            for r in impact.deliveries))
        # Replace B1 with unattended B2 (without landing holds); unread B1 start cannot block B2 or keep a hold.
        self.open(hold=False)
        with self.assertRaisesRegex(Problem, "replaced"):
            self.collect(unread)
        self.assertEqual(audit.holds(self.desk), [])
        summary = "\n".join(view.summary(self.desk, self.author))
        self.assertNotIn("Unconfirmed deliveries", summary)
        self.assertIn("Q1 for Birch", summary)
        restarted = self.released(self.send(self.packet()))
        self.assertIn("Start round Birch-q1", self.collect(restarted)[0])
        self.join("Birch-q1")
        # Replacing a window after an unread accepted close also allows a fresh close in the replacement window.
        self.report("Birch-W", "handoff", "Index checked.")
        self.report("Birch-R", "reviewed", "Layout matches.")
        close_packet = self.packet("close", dict(team="Birch", round="Birch-q1"), None, "Check the landing and close.")
        with patch.object(line, "missing", return_value=[]), patch.object(line, "confirmation", return_value="Landed."):
            old_close = self.released(self.send(close_packet))
            self.open(hold=False)
            with self.assertRaisesRegex(Problem, "replaced"):
                self.collect(old_close)
            self.assertEqual(len(self.send(close_packet).data["batches"]), 0)  # Birch-q1 started in B2, not B3.
            # Personal approval can still finish the pair once B2 ended before first read.
            self.open(unattended=False)
            fresh_group = self.send(close_packet).data["group"]
            docs, _, _ = groups.prepare(self.d, f"{fresh_group}-1")
            self.assertEqual(len(docs), 1)

    @cost("tool")
    def test_an_unknown_offer_keeps_the_hold_across_window_replacement(self):
        from factory.services import dispatch_blanket_audit as audit, dispatch_impact
        self.close()
        self.open(hold=True, hold_queue=())
        self.d.programs.queue.return_value = False
        self.released(self.send(self.packet("queue", "Q2", "Birch-q2")))
        self.assertIn("landing hold survives", "\n".join(dispatch_impact.inspect(self.d, self.ref).lines()))
        self.open(hold=False, hold_queue=())
        self.assertEqual(len(audit.holds(self.desk)), 1)
        self.d.programs.queue.return_value = True
        self.assertEqual(self.send(self.packet("queue", "Q2", "Birch-q2")).data["batches"], [])

    @cost("tool")
    def test_partial_release_defer_failure_and_active_pair_window_prompt(self):
        from factory.services import dispatch_window as view
        self.open()
        held = self.packet("queue", "Q2", "Birch-q2")
        result = self.send(self.packet(), held, yours=["Need a scope choice?"])
        self.assertFalse(result.data["batches"])
        self.assertIn("retry release after both close", "\n".join(result.lines))
        self.assertEqual(set(notes.latest(self.d, self.grant, self.ref)), {"1-2", "1-direct-1"})
        # Do not prompt dispatch park for temporary "pair still active" waits (parking would block retry).
        summary = "\n".join(view.summary(self.desk, self.author))
        self.assertNotIn("not recorded yet", summary)
        self.close()
        # Retrying a single message selector must not re-walk unrelated direct items.
        lines, batches = window.release(self.desk, self.author, "1-1")
        self.assertEqual(len(batches), 1)
        self.assertFalse(any("1-direct-1" in line for line in lines), lines)
        self.collect(self.desk.manifest(batches[0][1]))
        self.join("Birch-q1")
        # A journal outage while parking one refusal must not block releasing a valid sibling message.
        bad = self.packet("direction", "Q3", None)
        good = self.packet("direction", "Q1", None, "Keep the legend compact.")
        with patch.object(notes, "record", side_effect=itl.Unavailable("journal busy")):
            sibling = self.send(bad, good)
        self.assertEqual(len(sibling.data["batches"]), 1)
        self.assertTrue(any("could not record (journal or evidence unavailable)" in line for line in sibling.lines))
        # A transient journal outage during release_one must not permanently park the draft.
        self.collect(self.desk.manifest(sibling.data["batches"][0][1]))
        self.close()
        follow = self.packet("followup", "Q1", "second", "Double-check the colors.")
        with patch.object(window, "release_one", side_effect=itl.Unavailable("journal busy")):
            retry = self.send(follow)
        self.assertFalse(retry.data["batches"])
        self.assertTrue(any("not now, try again" in line for line in retry.lines))
        self.assertNotIn(f"{retry.data['group']}-1", notes.latest(self.d, self.grant, self.ref))
        _, released = window.release(self.desk, self.author, f"{retry.data['group']}-1")
        self.assertEqual(len(released), 1)


    @cost("tool")
    def test_direction_tracks_each_recipient_from_join_through_first_read(self):
        from factory.services import dispatch_blanket_limits as limits, dispatch_recipient as recipient
        self.close()
        self.open(directions=6)
        self.assertEqual(self.grant["limits"]["directions"], 6)
        self.collect(self.released(self.send(self.packet())))
        self.join("Birch-q1", report=False)
        message = self.released(self.send(self.packet("direction", "Q1", None, "Adjust the legend.")))
        worker, reviewer = message["recipients"]
        self.assertEqual(message["group"]["checked"]["sections"][0]["reports"], dict.fromkeys(self.seats))
        self.assertIn("Adjust the legend.", self.desk.read(worker["delivery"], self.lab.actors["Birch-W"]))
        self.desk.read(worker["delivery"], self.lab.actors["Birch-W"], acknowledge=True)
        self.report("Birch-W", "waiting", "Which colors?")
        self.assertEqual(set(limits.inspect(self.d, self.grant, self.ref)[2]), {"Birch-R"})
        actor = self.lab.actors["Birch-R"]
        self.assertIn("Adjust the legend.", self.desk.read(reviewer["delivery"], actor))
        self.desk.read(reviewer["delivery"], actor, acknowledge=True)
        self.report("Birch-W", "working")
        later = self.released(self.send(self.packet("direction", "Q1", None, "Use green.")))
        self.report("Birch-R", "testing")
        self.assertTrue(recipient.mailbox(self.desk, actor)["empty"])
        self.assertEqual(set(limits.inspect(self.d, self.grant, self.ref)[2]), {"Birch-W"})
        self.assertIn("Use green.", self.desk.read(later["recipients"][0]["delivery"], self.lab.actors["Birch-W"]))

    @cost("tool")
    def test_answers_allow_routine_work_and_only_the_signed_page(self):
        self.start()
        report = self.report("Birch-W", "waiting", "Which option?")
        def answer(text):
            return self.packet("answer", dict(question=report, queue="Q1"), None, text, ["Birch-W"])
        other = self.page.with_name("other.md")
        other.write_bytes(self.page.read_bytes())
        bad = self.send(answer("Read other.md."), answer("Start a new round."), answer("Skip the review."))
        self.assertFalse(bad.data["batches"])
        reasons = notes.latest(self.d, self.grant, self.ref)
        self.assertIn("signed work pages", reasons["2-1"]["reason"])
        self.assertIn("separate start", reasons["2-2"]["reason"])
        text = "Implement option two and create a helper. Fix the index in album.md."
        msg = self.released(self.send(answer(text)))
        reply, = self.collect(msg)
        self.assertIn(text, reply)
        self.assertEqual(reply.count(self.page.read_text()), 1)

    @cost("tool")
    def test_a_window_ending_after_freeze_preserves_the_group_number(self):
        self.close()
        self.open()
        original = window.release
        def cutoff(*args):
            self.d.clock = lambda: self.grant["until"]
            return original(*args)
        with patch.object(window, "release", side_effect=cutoff):
            result = self.send(self.packet())
        self.assertEqual(result.code, dispatch.LATER)
        self.assertEqual(result.data["group"], 1)
        self.assertIn("dispatch show 1", " ".join(result.lines))
        self.assertEqual(list(self.work.events(kind=policy.APPROVAL)), [])
        self.d.programs.queue.assert_not_called()


class Terms(unittest.TestCase):
    def test_the_direction_allowance_does_not_expand_other_limits(self):
        cap = dict(policy.LIMITS, directions=4)
        policy.limits(cap, delegated=True)
        with self.assertRaises(Problem):
            policy.limits(cap)
        for count in (True, 0, 61):
            with self.assertRaises(Problem):
                policy.limits(dict(cap, directions=count), delegated=True)
        part = dict(category="direction", team="A", source="direction A/first")
        policy.budget(cap, [[part]]*3, [part])
        for limits, section, count in ((policy.LIMITS, part, 2), (cap, part, 4),
                                       (cap, dict(part, category="followup", source="followup Q1"), 2)):
            with self.assertRaisesRegex(Problem, "source section limit"):
                policy.budget(limits, [[section]]*count, [section])

    def test_delegation_needs_a_list_and_an_explicit_window(self):
        d = Mock()
        with patch.object(terminal, "foreground"), patch.object(window.permission, "signed") as sign:
            with self.assertRaisesRegex(Problem, "requires --blanket --list"):
                window.authorize(d, unattended=True)
            sign.assert_not_called()
        seats = [dict(team="Birch", role=r, round="birch") for r in pairing.EDITORS]
        page = dict(category="answer", reference=dict(question="a"*32, page="album.md"), sensitive="no")
        choice = dict(page, reference=dict(question="a"*32, queue="Q1"))
        self.assertEqual(policy.describe(page, seats)["source"], policy.describe(choice, seats, delegated=True)["source"])
        for text in ("Start a new round.", "Join another pair.", "Run pairs finish now."):
            with self.assertRaises(Problem):
                policy.same_round(text)
        with self.assertRaises(Problem):
            policy.describe(choice, seats)
        with self.assertRaises(Problem):
            policy.describe(page, seats, delegated=True)
        with self.assertRaises(Problem):
            policy.describe(dict(category="defect", reference="esc-"+"b"*32, round="x", sensitive="no"),
                            seats, delegated=True)

    def test_five_pair_shift_counts_further_rounds_and_routine_messages(self):
        # Synthetic volume only. The journal does not reveal the content or eligibility of past chat approvals.
        shift = []
        for i in range(13):
            team = "team" + str(i % 5)
            number = team + "-q" + str(i + 1)
            seats = [dict(team=team, role=r, round=number) for r in pairing.EDITORS]
            messages = [dict(category="queue", reference="Q"+str(i+1), round=number)]
            if i < 11:
                messages.append(dict(category="direction", reference="Q"+str(i+1)))
            if i < 9:
                messages.append(dict(category="close", reference=dict(team=team, round=number)))
            for message in messages:
                section = [policy.describe(dict(message, sensitive="no"), seats, delegated=True)]
                policy.budget(policy.LIMITS, shift, section)
                shift.append(section)
        self.assertEqual(len(shift), 33)
        extra = dict(category="followup", reference="Q13", sensitive="no", round="another")
        with self.assertRaisesRegex(Problem, "pair round limit"):
            policy.budget(policy.LIMITS, shift, [policy.describe(extra, seats, delegated=True)])

    def test_unattended_refusals_and_defer_errors_stay_bounded(self):
        from factory.services import dispatch_recipient as recipient, dispatch_unattended as unattended
        for why in ("the member is no longer waiting", "the commissioned pair is no longer active",
                    "use an answer with the exact waiting report", "report changed since this direction was frozen",
                    "queue entry was reassigned", "start outside this window or cancelled"):
            self.assertEqual(recipient._refusal(Mock(), {}, Problem(why)), "ended", why)
        for why in ("page changed", "source changed since freezing"):
            self.assertEqual(recipient._refusal(Mock(), {}, Problem(why)), "gap", why)
        with patch.object(notes, "latest", side_effect=itl.Unavailable("secret internal detail")):
            line = unattended.defer(Mock(), Mock(), {"number": "B1"}, "ref", "1-1", "held queue item")
        self.assertIn("journal or evidence unavailable", line)
        self.assertNotIn("secret internal detail", line)
