"""Integrated mailbox trials. The journals, clients, work and signing material are disposable."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "lib/tools")]
from cost_tier import cost
from engine.python import itl_work as itl
from factory import test_pair_mailbox, test_pairs
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key, LINE
from factory.rules import pair_inbox as rules, pairs
from factory.rules.pair_dispatch import canonical
from factory.services import dispatch_approval, dispatch_list, dispatch_recipient as recipient, dispatch_standing
from factory.services import pair_evidence, pair_inbox, pair_moves, pairs as rooms
from factory.services.planning_dispatch_lab import Simulated
from factory.test_pair_mailbox import CASES
from factory.test_pair_receive import Clock, ids


class Schema(unittest.TestCase):
    def test_participant_entry_and_recovery_keep_collection_out_of_the_checkout(self):
        from factory.commands import pairs as commands
        from factory import run
        room = Mock()
        room.join.return_value = "fictional"
        joined = commands.join.__wrapped__(room, "Ash", "advisor", "Desk", "today")
        self.assertIn("python3 factory pairs mailbox", run.render(joined))
        self.assertEqual(len(room.method_calls), 1)
        data = dict(coverage="complete", result="current", recipient=None, round=None, boundary=None,
                    checkpoint=0, advice=[], offers=0, gaps=[], after="", collection=pair_inbox.READ,
                    dispatch=dict(status="complete", held=False, available=1, awaitingAck=1))
        with patch.object(pair_inbox, "mailbox", return_value=data) as check:
            answer = commands.mailbox.__wrapped__(room)
            check.assert_called_once_with(room, None, request=None, wait=0, after="")
        self.assertEqual(len(room.method_calls), 1)
        self.assertIn(pair_inbox.READ + " --recover", run.render(answer))
        self.assertNotIn("--recover", run.render(answer, as_json=True))
        self.assertNotIn("--recover", run.render(commands.receipt(dict(data, dispatch=dict(data["dispatch"], awaitingAck=0)),
                                                                  combined=True)))

    # guards: esc-61771839db234e9dae75cfde4efb2450
    def test_later_gap_or_timeout_keeps_an_earlier_verified_delivery_unless_ownership_changes(self):
        item = dict(kind="delivery", identity=key(1), version="unread", state="unread")
        cursor = recipient._cursor(key("owner"), "available", 2)
        first = recipient._page("partial", items=[item], cursor=cursor)
        missing = recipient._page("unavailable")
        changed = recipient._page("ownership-changed")
        single = rules.combine([recipient._page("partial", items=[item], gap=True)])
        self.assertEqual(single.public(), dict(status="partial", available=1, awaitingAck=0, held=False))

        def reply(code, data):
            return subprocess.CompletedProcess([], code, json.dumps(data).encode())

        def scan(*replies):
            with patch.object(subprocess, "run", side_effect=replies):
                return pair_inbox.Probe(None, pair_inbox._available, lambda: 0).scan(2)

        for final in (reply(3, missing), subprocess.TimeoutExpired("trial", 1)):
            with self.subTest(continuation=type(final).__name__):
                result = scan(reply(0, first), final)
                self.assertEqual(result.public(), single.public())
                self.assertEqual(result.items, single.items)
        self.assertEqual(rules.combine([first, missing]).public(), single.public())
        self.assertTrue(rules.combine([first, dict(missing, held=True)]).held)
        for bad in (changed, dict(missing, text="unexpected"), dict(missing, gap=False), dict(missing, items=[item]),
                    dict(missing, empty=True), dict(missing, evidence=""), dict(missing, more=True)):
            self.assertIsNone(scan(reply(0, first), reply(3, bad)).public()["available"])
        for code, data in ((3, recipient._page("complete")), (1, first), (3, missing)):
            self.assertIsNone(scan(reply(code, data)).public()["available"])
        self.assertIsNone(scan(subprocess.TimeoutExpired("trial", 1)).public()["available"])

    def test_malformed_and_old_replies_never_claim_an_empty_inbox(self):
        blank = recipient._page("complete")
        self.assertEqual(rules.combine([blank]).public()["available"], 0)
        for input_ in ([], {}, {"ids": []}, dict(blank, text="Not a probe"), dict(blank, gap=True),
                       dict(blank, empty=1), dict(blank, evidence=""), dict(blank, more=True),
                       dict(blank, items=[{"kind": "delivery"}], empty=False)):
            with self.subTest(input_=input_):
                result = pair_inbox.Probe(None, lambda *_: input_, lambda: 0).scan(1)
                self.assertIsNone(result.public()["available"])

    def test_bounded_metadata_pages_preserve_unaffected_neighbors_and_discard_a_changed_binding(self):
        def one(n, more=True, **options):
            item = dict(kind="delivery", identity=key(n), version="read", state="read")
            cursor = recipient._cursor(key("owner"), "available", n) if more else ""
            return recipient._page("partial" if more or options.get("gap") else "complete",
                                   items=[item], cursor=cursor, **options)

        few = rules.combine([one(8, held=True), one(7, gap=True), one(6, False)])
        self.assertEqual(few.public(), dict(status="partial", available=3, held=True, awaitingAck=3))
        self.assertEqual([i.identity for i in few.items], [key(8), key(7), key(6)])
        self.assertIsNone(rules.combine([one(8), recipient._page("ownership-changed")]).public()["available"])
        with self.assertRaises(ValueError):
            rules.combine([one(8), one(8)])
        fetch = Mock(side_effect=[one(n) for n in range(20, 1, -1)])
        full = pair_inbox.Probe(None, fetch, lambda: 0).scan(1)
        self.assertEqual((full.status, len(full.items), fetch.call_count), ("partial", 8, 8))

    def test_one_budget_covers_startup_and_all_pages_and_drops_late_results(self):
        clock = Clock()
        times = []

        def fetch(room, cursor, remaining):
            times.append((cursor, round(remaining, 2)))
            clock.now += .4
            return recipient._page("partial", cursor=recipient._cursor(key(1), "available", 2))

        result = pair_inbox.Probe(None, fetch, clock).scan(1)
        self.assertEqual([n for _, n in times], [.75, .35])
        self.assertEqual(times[1][0], recipient._cursor(key(1), "available", 2))
        self.assertEqual(result.status, "partial")
        self.assertLess(clock.now, 1)
        self.assertEqual(pair_inbox.Probe(None, fetch, clock).scan(1).status, "unavailable")

    def test_fixed_probe_is_scoped_and_has_no_read_or_fallback_to_another_program(self):
        room = Mock()
        room.actor = {"kind": "agent", "id": "invented", "client": "codex"}
        with (patch.object(pair_inbox.installation, "home", return_value=Path("/invented")),
              patch.dict(os.environ, XDG_STATE_HOME="/invented/.local/state"),
              patch.object(pair_inbox.person, "actor", return_value=room.actor),
              patch.object(subprocess, "run") as execute):
            room.common.samefile.return_value = False
            with self.assertRaises(ValueError):
                pair_inbox.installed(room, "", 1)
            execute.assert_not_called()
            room.common.samefile.return_value = True
            execute.return_value = subprocess.CompletedProcess([], 0, b"{}")
            pair_inbox.installed(room, "", .5)
            self.assertEqual(execute.call_args.args[0], [pair_inbox.installation.COMMAND, "inbox",
                                                         "--available", "--json", "--limit", "64"])
            self.assertEqual(execute.call_args.kwargs["timeout"], .5)
            execute.side_effect = FileNotFoundError()
            self.assertIsNone(pair_inbox.Probe(room, pair_inbox.installed, lambda: 0).scan(2).public()["available"])


class Trial(unittest.TestCase):
    def setUp(self):
        self.native = native = test_pair_mailbox.Native()
        self.addCleanup(native.doCleanups)
        native.setUp()
        self.lab = native.lab
        self.desk = self.lab.desk
        self.root = native.root
        self.check_trial_line()
        self.room = native.reader
        self.enterContext(patch.dict(os.environ, XDG_CACHE_HOME=str(self.root.parent / "cache")))
        self.enterContext(patch.object(pair_moves, "verify_scope"))
        self.enterContext(patch.object(pair_evidence, "writer", side_effect=self.writer))
        self.enterContext(patch.object(pair_evidence.LocalAuthority, "ancestor", return_value=True))
        self.enterContext(patch.object(pair_inbox, "installed", side_effect=AssertionError("no installed reader")))
        self.calls = []

    def check_trial_line(self):
        # The reader and the peer comparisons must start on the same disposable Git line.
        here = subprocess.check_output(["git", "rev-parse", LINE], cwd=self.root, timeout=4, text=True,
                                       env=dict(HOME=str(self.root.parent), PATH="/usr/bin:/bin", GIT_CONFIG_NOSYSTEM="1"))
        self.assertEqual(here.strip(), self.lab.start)

    def writer(self, authority, revisions, bases=()):
        return pairs.Writer(self.lab.start, "c"*40, tuple(pairs.Inclusion(r, "outside") for r in revisions))

    def fetch(self, room, cursor, remaining):
        self.calls.append((cursor, remaining))
        return recipient.mailbox(self.desk, room.actor, cursor=cursor, limit=1)

    def get(self, point=None, request=None, *, room=None, fetch=None, **kwargs):
        return pair_inbox.mailbox(room or self.room, point, request=request, fetch=fetch or self.fetch, **kwargs)

    def watch(self, step=lambda: None, *, room=None, fetch=None):
        clock = Clock(step)

        def check(*args):
            clock.now += .01
            return (fetch or self.fetch)(*args)

        view = self.get(room=room, wait=3, clock=clock, sleep=clock.sleep, fetch=check)
        self.assertLessEqual(clock.now, 3)
        return view

    def take(self, room, *, recover=False):
        signed = recipient.mailbox(self.desk, room.actor, collect=True, recover=recover)
        self.assertEqual(signed["text"], self.desk.read(signed["delivery"], room.actor, with_receipt=True))
        return signed

    def ack(self, room, signed):
        self.desk.read(signed["delivery"], room.actor, acknowledge=True)


@cost("tool")
class Contract(Trial):
    @cost("tool")
    def test_both_peer_and_dispatch_traces_match_the_native_writes_and_cutoffs(self):
        n = self.native
        for name in ("first", "second", "dependency", "outside"):
            n.leave(name)
        for action, request, hint, offered, writes in CASES["peer"]:
            if action in ("late", "replacement"):
                n.leave(action)
            cut = n.head()
            if action.startswith("decide"):
                for label in (["first"] if action == "decide-first" else ["second", "dependency", "outside", "replacement"]):
                    self.room.decide(n.ids[label], "decline")
            result = self.get(action if request else None, request)
            self.assertEqual(result["checkpoint"], hint)
            self.assertEqual(ids(result), [n.ids[k] for k in offered])
            self.assertEqual(ids(result), n.offers(self.room.inbox()))
            self.assertEqual(n.writes(cut), writes)
            self.assertEqual(result["coverage"], "complete", result["gaps"])
        for action, request, offered in CASES["start"]:
            if action == "after-stop":
                n.leave("returned")
                action = "stop"
            self.assertEqual(ids(self.get(action, request)), [n.ids[k] for k in offered])
        self.assertFalse(self.lab.calls)

    @cost("tool")
    def test_mixed_landing_read_interruption_and_explicit_ack_follow_the_contract(self):
        n, lab = self.native, self.lab
        n.leave("first")
        n.leave("outside")
        lab.approve(["Maple-R"], [lab.a])
        delivery, = lab.ids
        for action, hint, offered, states, writes in CASES["mixed"]:
            cut = n.head()
            if action in ("landed", "withdrawn-line"):
                lab.git("update-ref", LINE, lab.a if action == "landed" else lab.start)
            if action == "read":
                recipient.mailbox(self.desk, self.room.actor, collect=True)  # Lose the output after receipt.
            if action == "reread":
                signed = self.take(self.room, recover=True)
                self.assertEqual(signed["delivery"], delivery)
                self.assertIn("Green.", signed["text"])
            if action == "ack":
                self.ack(self.room, signed)
            if action == "decide":
                self.room.decide(n.ids["first"], "decline")
            view = self.get("checkpoint", "ready") if action == "checkpoint" else self.get()
            self.assertEqual((view["checkpoint"], ids(view)), (hint, [n.ids[k] for k in offered]))
            self.assertEqual(view["dispatch"]["available"], len(states))
            self.assertEqual(view["dispatch"]["awaitingAck"], states.count("read"))
            self.assertEqual(view["dispatch"]["held"], action in ("before", "withdrawn-line"))
            self.assertEqual(view["collection"], pair_inbox.READ if states else None)
            self.assertNotIn("Green.", json.dumps(view))
            self.assertNotIn(delivery, json.dumps(view))
            self.assertEqual(n.writes(cut), writes)
            self.assertEqual(len(self.desk.inbox(self.room.actor)), len(states))
        self.assertFalse(self.lab.calls)


@cost("tool")
class Round(Trial):
    def setUp(self):
        super().setUp()
        lab = self.lab
        self.team = {}
        roster = dict(lab.who)
        for role, suffix, client in (("worker", "W", "codex"), ("reviewer", "R", "claude")):
            name = "Larch-" + suffix
            place = self.root / name
            place.mkdir()
            actor = roster[name] = itl.agent(client, "trial-" + name)
            room = self.team[role] = rooms.Pairs(place, work=lab.d.work, actor=actor)
            room.join(name, role, "Larch", "prior")
            room.close()
        lab.d.programs = Simulated(lab.d.scope, lab.d.verifier, frozenset(
            (name, a["client"], a["id"]) for name, a in roster.items()))
        self.enterContext(patch.object(Simulated, "queue", side_effect=AssertionError("client call")))
        self.report = self.root.parent / "page.md"
        self.report.write_text("Check the leaf labels.\n")
        lab.lab.packet.write_bytes(canonical(dict(entries=[dict(queue="Q1", title="Check labels",
                                                                pages=["page.md"], pairs=["Larch"])])))
        self.book = dispatch_list.freeze(lab.d, lab.advisor, lab.lab.packet)
        with (patch.object(dispatch_approval, "foreground"), patch.object(dispatch_approval, "display"),
              patch.object(dispatch_approval, "sign", side_effect=lambda d, raw: lab.lab.sign(raw))):
            dispatch_list.authorize(lab.d, self.book, 1)

    def schedule(self, **options):
        return dispatch_standing.schedule(self.lab.d, self.lab.advisor, dict(list=self.book, team="Larch", **options))

    @cost("tool")
    def test_signed_start_feedback_two_exact_reviews_and_conditional_close_after_partner_closes(self):
        lab, n = self.lab, self.native
        self.check_trial_line()
        self.schedule(kind="start", queue="Q1")
        worker, reviewer = self.team.values()
        for role, agent in self.team.items():
            before = n.head()
            start = self.get(room=agent)
            self.assertIsNone(start["recipient"])
            self.assertEqual(start["collection"], pair_inbox.READ)
            self.assertEqual(n.head(), before)
            notice = self.take(agent)
            self.assertIn("Start round Larch-q1", notice["text"])
            self.assertIn("standing permission", notice["text"])
            self.assertIn("Check the leaf labels.", notice["text"])
            self.assertEqual(self.get(room=agent)["dispatch"]["awaitingAck"], 1)
            self.ack(agent, notice)
            self.assertEqual(n.writes(before), ["DispatchReceipt", "DispatchReceipt"])
            agent.join(agent.root.name, role, "Larch", "Larch-q1")
        worker.status("working", "labels", lab.a, lab.start)
        draft = self.get(room=reviewer)["round"]["partners"][0]["report"]
        self.assertEqual(draft["revision"], lab.a)
        note = reviewer.leave("Larch-W", "labels", self.report)[0]
        outside = n.rooms["Sketch"].leave("Larch-W", "after", self.report)[0]
        hint = self.watch(room=worker)
        self.assertEqual(hint["checkpoint"], 1)
        self.assertNotIn(outside, json.dumps(hint))
        self.assertFalse(worker.inbox())
        self.assertEqual(ids(self.get("checkpoint", "edit", room=worker)), [note])
        worker.decide(note, "adopt")
        follow = reviewer.leave("Larch-W", "scope", self.report, at="handoff")[0]
        self.assertEqual(ids(self.get("handoff", "first", room=worker)), [follow])
        worker.decide(follow, "already-handled")
        for revision in (lab.b, lab.both):
            if revision == lab.both:
                self.assertFalse(ids(self.get("handoff", "again", room=worker)))
            self.assertFalse(worker.inbox())
            worker.status("handoff", "labels", revision, lab.start, self.report)
            view = self.watch(room=reviewer)["round"]
            self.assertEqual(view["handoff"]["revision"], revision)
            self.assertEqual(view["review"]["state"], "unmatched")
            with self.assertRaises(Problem):
                self.schedule(kind="close", round="Larch-q1")
            reviewer.status("reviewed", "labels", revision, lab.start, self.report)
            seen = self.get(room=worker)["round"]
            self.assertEqual(seen["review"]["state"], "observed-match")
            self.assertEqual(seen["integration"]["state"], "outside")
        self.assertEqual(ids(self.get("stop", "done", room=worker)), [outside])
        worker.decide(outside, "decline")
        worker.close()
        self.schedule(kind="close", round="Larch-q1")
        self.assertTrue(self.get(room=reviewer)["dispatch"]["held"])
        self.assertNotIn("text", recipient.mailbox(self.desk, reviewer.actor, collect=True))
        lab.git("update-ref", LINE, lab.both)
        self.assertIsNone(self.get(room=worker)["collection"])
        self.assertEqual(self.get(room=reviewer)["collection"], pair_inbox.READ)
        close = self.take(reviewer)
        self.assertIn("Close round Larch-q1", close["text"])
        self.assertIn(lab.both, close["text"])
        self.ack(reviewer, close)
        self.assertFalse(ids(self.get("stop", "end", room=reviewer)))
        reviewer.close()
        self.assertIsNone(self.get(room=reviewer)["recipient"])
        self.assertFalse(lab.calls)


@cost("tool")
class MergeInbox(test_pairs.Sandbox):
    def setUp(self):
        super().setUp()
        from factory.services import pair_merges
        self.merge = pair_merges
        self.watcher = self.room("Watch")
        self.watcher.join("Watch", "watcher", "Desk", "duty")
        (self.root / "w").mkdir()
        (self.root / "r").mkdir()
        self.worker, self.reviewer = self.room("W", self.root / "w"), self.room("R", self.root / "r")
        self.enterContext(patch.object(pair_moves, "verify_scope"))
        self.base, self.tip = "a"*40, "b"*40
        self.worker.join("W", "worker", "Maple", "first")
        self.reviewer.join("R", "reviewer", "Maple", "first")
        self.line = self.enterContext(patch.object(pair_evidence.LocalAuthority, "ref", return_value=self.base))
        self.enterContext(patch.object(pair_evidence.LocalAuthority, "receipt", return_value=None))
        self.enterContext(patch.object(self.merge, "ordinary_paths"))
        self.enterContext(patch.object(pair_evidence.LocalAuthority, "ancestor", side_effect=lambda a, b: a == self.base))
        self.enterContext(patch.object(pair_evidence, "writer", return_value=pairs.Writer(
            self.base, "c"*40, (pairs.Inclusion(self.tip, "outside"),))))
        self.hand = self.worker.status("handoff", "first", self.tip, self.base, self.file)

    def mode(self, mode):
        with patch.object(self.merge.person, "at_terminal", return_value=True):
            self.merge.configure(rooms.Pairs(self.root, actor=itl.PERSON), mode, "Watch" if mode == "auto" else "")

    def get(self, room=None, **kwargs):
        return pair_inbox.mailbox(room or self.watcher, fetch=lambda *_: recipient._page("complete"), **kwargs)

    def review(self, clear=False):
        return self.reviewer.status("reviewed", "first", self.tip, self.base, self.file, clear=clear)

    def test_automatic_mode_requires_new_clearance_and_serializes_one_attempt(self):
        self.assertFalse(self.get()["merges"]["requests"])
        self.review()
        row, = self.get()["merges"]["requests"]
        self.assertFalse(row["ready"])
        self.assertNotIn("merges", self.get(self.worker))
        self.assertRaises(Problem, self.merge.configure, self.watcher, "auto", "Watch")
        self.mode("auto")
        self.assertFalse(self.get()["merges"]["requests"][0]["ready"])
        self.review(clear=True)
        row, = self.get()["merges"]["requests"]
        self.assertTrue(row["ready"])
        land = Mock(return_value="attempted")
        self.assertEqual(self.merge.process(self.watcher, land), "attempted")
        land.assert_called_once_with(self.tip, "--pair-request", row["id"], slow=True)
        self.assertIsNone(self.merge.process(self.watcher, land))
        with patch.object(self.merge, "holds"), patch.object(self.merge, "ordinary_paths"):
            self.merge.eligible(self.watcher, row["id"], self.tip, self.base)
            self.mode("review")
            self.assertRaises(Problem, self.merge.eligible, self.watcher, row["id"], self.tip, self.base)
        self.assertRaises(Problem, self.merge.process, self.worker, land)
        self.assertEqual(land.call_count, 1)

    def test_failed_or_ambiguous_holds_block_and_changed_ownership_reverts_to_review(self):
        self.mode("auto")
        self.review(clear=True)
        row, = self.get()["merges"]["requests"]
        hold = dict(team=row["team"], round="another", batch=key("hold"), window="B1")
        for code, answer in [(1, []), (0, {}), (0, [{}]), (0, [hold]), (0, [dict(hold, team="else", revision=self.tip)])]:
            with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], code, json.dumps(answer))):
                self.assertRaises(Problem, self.merge.holds, self.root, row)
        replacement = self.room("Other")
        replacement.join("Watch", "watcher", "Desk", "duty", replace=self.watcher.current()[0].id)
        self.assertEqual(self.get(replacement)["merges"]["mode"], "review")
        self.assertRaises(Problem, self.merge.process, self.watcher, Mock())

    def test_unenrolled_conversation_has_one_conclusive_explanation_and_never_checks_again(self):
        from factory import run
        from factory.commands import pairs as commands
        with patch.object(pair_inbox, "installed", side_effect=AssertionError("no protected check")):
            result = pair_inbox.mailbox(self.room("guest"))
        answer = commands.receipt(result, combined=True)
        self.assertEqual(run.render(answer).strip(), pair_inbox.NO_SEAT)
        self.assertIsNone(result["dispatch"]["available"])
        self.assertEqual(answer.code, 3)
        from factory.commands import dispatch
        guest = self.room("guest")
        desk = Mock(work=guest.work)
        response = dispatch._mailbox(desk, guest.actor)
        self.assertEqual(run.render(response).strip(), pair_inbox.NO_SEAT)
        self.assertEqual(response.code, 3)

    def test_a_watch_wakes_on_a_review_and_never_lands(self):
        clock = Clock(step=self.review)
        with patch.object(self.merge, "process", side_effect=AssertionError("mailbox tried a landing")):
            mail = self.get(wait=3, clock=clock, sleep=clock.sleep)
        self.assertEqual(mail["result"], "changed")
        row, = mail["merges"]["requests"]
        self.assertEqual(row["handoff"], self.hand)
        self.assertEqual(self.watcher.work.value(self.merge.ATTEMPT + row["id"]), (None, 0))

    def test_moved_line_can_replay_but_a_replaced_handoff_cannot_reuse_clearance(self):
        self.mode("auto")
        self.review(clear=True)
        self.line.return_value = "e"*40
        self.assertIn("clean replay", self.get()["merges"]["requests"][0]["reason"])
        self.line.return_value = self.base
        self.worker.status("handoff", "first", self.tip, self.base, self.file)
        self.assertFalse(self.get()["merges"]["requests"][0]["ready"])
        self.reviewer.status("blocked", "first")
        self.assertFalse(self.get()["merges"]["requests"])
        self.assertRaises(Problem, self.worker.status, "handoff", "first", self.tip, self.base, self.file, clear=True)

    def test_manual_choice_needs_the_exact_current_request_and_retains_the_hold_check(self):
        self.review()
        original, = self.get()["merges"]["requests"]
        land = Mock(return_value="attempted")
        self.assertIsNone(self.merge.process(self.watcher, land))
        self.line.return_value = "f"*40
        self.assertRaises(Problem, self.merge.process, self.watcher, land, reviewed=original["reviewKey"])
        row, = self.get()["merges"]["requests"]
        self.assertRaises(Problem, self.merge.process, self.worker, land, reviewed=row["reviewKey"])
        land.assert_not_called()
        self.assertEqual(self.merge.process(self.watcher, land, reviewed=row["reviewKey"]), "attempted")
        with patch.object(self.merge, "holds", side_effect=Problem("landing hold")):
            self.assertRaisesRegex(Problem, "landing hold", self.merge.eligible, self.watcher, row["id"], self.tip, row["line"])
        self.assertRaises(Problem, self.merge.process, self.watcher, land, reviewed=row["reviewKey"])
        self.assertEqual(land.call_count, 1)

    def test_closed_reviewer_is_not_an_unknown_review(self):
        from factory import run
        from factory.commands import pairs as commands
        self.review()
        self.reviewer.close()
        mail = self.get(self.worker)
        self.assertEqual(mail["round"]["review"]["state"], "closed-match")
        text = run.render(commands.receipt(mail, combined=True))
        self.assertIn("R closed after reporting a matching review", text)
        self.assertNotIn("review unknown", text)
        self.assertNotIn("reviewer-unconfirmed", mail["gaps"])
        self.worker.status("working", "first")
        self.worker.status("handoff", "first", self.tip, self.base, self.file)
        self.assertIn("reviewer-unconfirmed", self.get(self.worker)["gaps"])
