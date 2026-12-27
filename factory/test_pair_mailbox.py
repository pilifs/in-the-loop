"""Executable Q188 comparisons. Every participant, journal, instruction and signature is disposable."""
from dataclasses import replace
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
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import LINE, key
from factory.rules import pair_mailbox as contract, pairs, review_continuity
from factory.rules.pair_mailbox import Item, Recipient, Source
from factory.services import pair_moves, pairs as rooms
from factory import test_dispatch_landings as landings
from factory.test_pair_updates import BASE, CLOSE_R, CLOSE_W, HAND, HEAD, LEFT_R, LEFT_W, OTHER, OUTSIDE, R, REVIEW, REVIEWER, W, WORKER, journal


CASES = json.loads((ROOT / "factory/contracts/pairs_mailbox_v1/examples.json").read_text())
ME = Recipient("repo", "r", "two", 1)


def sources(who=ME, **items):
    return {name: Source(who, name + "-proof", tuple(items.get(name, ()))) for name in contract.KINDS}


class Contract(unittest.TestCase):
    # guards: esc-ed64be3065be4f4d84c598da90116403
    def test_worker_and_reviewer_stops_wake_only_the_current_partner(self):
        for viewer, partner in ((ME, W), (Recipient("repo", "w", "one", 1), R)):
            def observe(*tail, previous=None):
                source = contract.round_state(viewer, journal(HAND, REVIEW, *tail), OUTSIDE)
                return contract.page(viewer, dict(sources(viewer), round=source), previous=previous)

            stop = pairs.Fact(5, "stop", "PairBoundary", partner.member, actor=partner.owner, point="stop")
            start = replace(stop, seq=6, id="start", point="start")
            baseline = observe().cursor
            for noise in (replace(stop, actor="former"), replace(stop, point="checkpoint"), replace(stop, point="handoff")):
                self.assertFalse(observe(noise, previous=baseline).changed)
            stopped = observe(stop, previous=baseline)
            self.assertTrue(stopped.changed)
            self.assertEqual([(i.kind, i.watch) for i in stopped.items], [("partner", "stop")])
            self.assertFalse(observe(stop, previous=stopped.cursor).changed)
            returned = observe(stop, start, previous=stopped.cursor)
            self.assertEqual([(i.kind, i.watch) for i in returned.items], [("partner", "start")])
            report = replace(HAND, seq=7, id="later", member=partner.member, actor=partner.owner, state="working")
            for tail in ((stop, report), (stop, start, report), (stop, replace(start, point="checkpoint"))):
                self.assertFalse(observe(*tail).items[0].watch)
            self.assertEqual(observe(stop, replace(report, state="blocked")).items[0].watch, "stop")

    # guards: esc-55e2af208e744f3c9543fe14c78581c5
    def test_one_seat_can_be_complete_without_a_review(self):
        worker = Recipient("repo", "w", "one", 1)
        solo = pairs.Journal("repo", "1"*64, 10, (WORKER,), (W,))
        for viewer, cut in ((worker, solo), (worker, journal(CLOSE_R, bindings=(W, LEFT_R))),
                            (ME, journal(HAND, REVIEW, CLOSE_W, bindings=(LEFT_W, R)))):
            source = contract.round_state(viewer, cut, OUTSIDE)
            page = contract.page(viewer, dict(sources(viewer), round=source))
            self.assertEqual(page.coverage, "complete")
            self.assertEqual(page.empty, cut == solo)
        for cut in (replace(solo, events=(WORKER, HAND)), journal(HAND, REVIEW, CLOSE_R, bindings=(W, LEFT_R))):
            self.assertEqual(contract.round_state(worker, cut, OUTSIDE).status, "partial")

    def test_only_a_real_boundary_can_check_and_only_collection_can_read(self):
        self.assertEqual(contract.plan(), contract.Plan(None, True, 0))
        self.assertEqual(contract.plan("wait", seconds=300), contract.Plan(None, False, 300))
        for point in rooms.POINTS:
            plan = contract.plan(point, request="first", returning=point == "start")
            self.assertEqual(plan.boundary, (point, "first"))
            self.assertTrue(plan.collect)
        for action, arguments in (("start", dict(request="x")), ("stop", {}),
                                  ("checkpoint", dict(request="x", seconds=1)), ("receive", dict(request="x")),
                                  ("wait", dict(seconds=True)), ("wait", dict(seconds=301)), ("wait", {})):
            with self.assertRaises((Problem, ValueError)):
                contract.plan(action, **arguments)
        self.assertEqual(set(contract.POINTS), rooms.POINTS.keys())

    def test_native_review_moves_to_the_new_range_and_clears_only_on_a_matching_report(self):
        newer = replace(HAND, seq=5, id="h2", revision=OTHER)
        again = replace(REVIEW, seq=6, id="r2", revision=OTHER)
        writer = replace(OUTSIDE, results=(*OUTSIDE.results, pairs.Inclusion(OTHER, "outside")))
        cuts = dict(first=journal(HAND, REVIEW), new=journal(HAND, REVIEW, newer),
                    rechecked=journal(HAND, REVIEW, newer, again),
                    **{"worker-closed": journal(HAND, REVIEW, CLOSE_W, bindings=(LEFT_W, R))})
        previous = None
        for name, expected, event in CASES["coverage"]:
            cut = cuts[name]
            native = pairs.evaluate(cut, writer, 0)["rounds"][0]
            observed = contract.round_state(ME, cut, writer)
            self.assertEqual(native["review"]["state"], expected)
            reviews = [item for item in observed.items if item.kind == "review"]
            self.assertEqual([(r.identity, r.state) for r in reviews], [(event, expected)] if event else [])
            if event:
                self.assertEqual(reviews[0].scope, ("part", BASE, HEAD if event == "h" else OTHER))
            else:
                self.assertEqual(observed.items[0].state, "closed")
            if name == "new":
                self.assertIn("matches an earlier handoff", review_continuity.summary(native))
            batch = contract.page(ME, dict(sources(), round=observed), previous=previous)
            self.assertTrue(batch.changed)
            previous = batch.cursor
        replaced = journal(HAND, REVIEW, bindings=(W, replace(R, owner="other", generation=2)))
        self.assertEqual(contract.round_state(ME, replaced, writer).status, "unavailable")

    def test_review_coverage_is_individual_and_a_new_owner_cannot_inherit_a_report(self):
        third = replace(REVIEWER, id="third", member="third", seat="Fir", actor="three", seq=5)
        bindings = (W, R, replace(R, member="third", owner="three"))
        cut = journal(HAND, REVIEW, third, bindings=bindings)
        for member, owner, expected in [("w", "one", "partial"), ("r", "two", "observed-match"),
                                        ("third", "three", "unmatched")]:
            selected = contract.round_state(Recipient("repo", member, owner, 1), cut, OUTSIDE)
            self.assertEqual([x.state for x in selected.items if x.kind == "review"], [expected])
        stale = journal(HAND, REVIEW, bindings=(replace(W, owner="new", generation=2), R))
        changed = contract.round_state(ME, stale, OUTSIDE)
        self.assertEqual(changed.status, "partial")
        self.assertEqual([(x.kind, x.state) for x in changed.items], [("partner", "unknown")])
        inconsistent = replace(cut, bindings=(*bindings, R))
        self.assertEqual(contract.round_state(ME, inconsistent, OUTSIDE).status, "unavailable")

    def test_old_state_does_not_mask_a_delivery_or_renew_a_quiet_wait(self):
        view = sources(round=[Item("partner", "w", "one")], checkpoint=[Item("hint", "checkpoint", "set1")])
        base = contract.page(ME, view)
        times, deadlines = [0], []

        def observe(deadline):
            deadlines.append(deadline)
            # Unrelated writes change one proof but not the selected state.
            return ME, dict(view, round=replace(view["round"], evidence=str(times[-1])))

        def wait(cursor):
            return contract.watch(3, observe, previous=cursor, clock=lambda: times[-1],
                                  sleep=lambda delay: times.append(times[-1] + delay))

        quiet = wait(base.cursor)
        self.assertEqual(times, [0, 1, 2, 3])
        self.assertEqual(set(deadlines), {3})
        self.assertFalse(quiet.changed or quiet.empty)
        view["dispatch"] = Source(ME, "new", (Item("delivery", "d", "unread"),))
        wake = wait(quiet.cursor)
        self.assertEqual(wake.items, view["dispatch"].items)
        self.assertEqual(times[-1], 3)
        view["checkpoint"] = Source(ME, "next", (Item("hint", "checkpoint", "set2"),))
        self.assertEqual(wait(wake.cursor).items, view["checkpoint"].items)

    def test_continuation_rechecks_pending_items_and_drains_both_sources(self):
        example = CASES["pages"]
        labels = dict(partner=Item("partner", "w", "one"), p2=Item("partner", "w", "two"),
                      hint=Item("hint", "checkpoint", "one"), ready=Item("hint", "checkpoint", "two"),
                      **{i: Item("offer" if i in "ab" else "delivery", i, "open") for i in "abdef"})
        cursor = None
        for i, expected in enumerate(example["expected"]):
            names = example["initial" if not i else "next"]
            views = sources(**{lane: [labels[n] for n in names if labels[n].kind in kinds]
                               for lane, kinds in contract.KINDS.items()})
            batch = contract.page(ME, views, previous=cursor, limit=example["limit"])
            self.assertEqual(batch.items, tuple(labels[n] for n in expected))
            self.assertEqual(batch.more, i + 1 < len(example["expected"]))
            cursor = batch.cursor
        self.assertFalse(contract.page(ME, views, previous=cursor).changed)

    def test_missing_and_incomplete_sources_are_not_empty_or_authority(self):
        self.assertTrue(contract.page(ME, sources()).empty)
        self.assertEqual(contract.page(ME, {}).coverage, "unavailable")
        one = sources(advice=[Item("offer", "copy", "one")])
        del one["dispatch"]
        page = contract.page(ME, one)
        self.assertEqual((page.coverage, page.empty, page.changed), ("partial", False, True))
        self.assertEqual(page.evidence["dispatch"], ("unavailable", ""))
        self.assertEqual(page.items[0].kind, "offer")
        self.assertFalse(contract.page(ME, one, previous=page.cursor).changed)
        self.assertTrue(contract.page(ME, sources(), previous=page.cursor).changed)
        partial = dict(one, advice=replace(one["advice"], status="partial"))
        self.assertEqual(contract.page(ME, partial).items, page.items)
        with self.assertRaises(ValueError):
            contract.page(ME, sources(advice=[Item("delivery", "copy", "one")]))
        changed = replace(ME, generation=2)
        for result in [contract.page(changed, one), contract.page(changed, sources(changed), previous=page.cursor)]:
            self.assertEqual((result.coverage, result.items, result.cursor), ("ownership-changed", (), None))


@cost("tool")
class Native(unittest.TestCase):
    """The existing throwaway signer, ITL work journal and Git line. No notices or real clients."""

    def setUp(self):
        # Use the landing fixture without inheriting and running its other test methods.
        self.lab = lab = landings.Landing()
        self.addCleanup(lab.doCleanups)
        lab.setUp()
        self.work = lab.d.work
        self.root = lab.lab.packet.parent / "git"
        self.assertTrue((self.root / ".git").is_dir())
        where = subprocess.check_output(["git", "rev-parse", "--absolute-git-dir"], cwd=self.root, text=True,
                                        env=dict(HOME=str(self.root.parent), PATH="/usr/bin:/bin", GIT_CONFIG_NOSYSTEM="1"),
                                        timeout=4)
        self.assertEqual(Path(where.strip()), self.root.resolve() / ".git")
        self.enterContext(patch.dict(os.environ, XDG_STATE_HOME=str(self.root.parent / "notes"), ITL_HOOKS="off"))
        self.enterContext(patch.object(pairing, "location", side_effect=lambda p: p.name))
        self.enterContext(patch.object(pair_moves, "ready"))
        self.rooms = {}
        for name, fields in CASES["people"].items():
            folder = self.root / name
            folder.mkdir()
            room = rooms.Pairs(folder, work=self.work, actor=lab.who.get(name) or itl.agent("codex", name))
            if name != "Sketch":  # The signing fixture already enrolled the advisor.
                room.join(name, *fields)
            self.rooms[name] = room
        self.reader = self.rooms["Maple-R"]
        self.worker = self.rooms["Maple-W"]
        me, _ = self.reader.current()
        self.binding = Recipient("trial", me.id, pairing.session(self.reader.actor), 1)
        self.ids = {}

    def leave(self, label):
        sender, recipient, topic, body, at = CASES["notes"][label]
        path = self.root.parent / "note"
        path.write_text("From an invented sender · via Pairs\n" + body)
        ref, release, _ = self.rooms[sender].leave(recipient, topic, path, at=at)
        self.assertEqual(release, at)
        self.ids[label] = ref

    def head(self):
        return self.work.ask({"status": {}})["seq"]

    def writes(self, since):
        return [row["event"]["kind"] for row in self.work.events(after=since, limit=16)]

    def offers(self, batch):
        return [i for group in batch for i in group["ids"]]

    def snapshot(self):
        # Discovery is metadata-only. Pairs.inbox and the trusted read are separate comparisons.
        me, _ = self.reader.current()
        self.assertEqual(self.binding.assignment, me.id)
        status = self.work.ask({"status": {}})
        pending = self.work.events(consumer=rooms.address("held", me.id), open=True, limit=16)
        eligible = [r["event"]["id"] for r in pending if r["event"]["data"]["earliest"] == "checkpoint"]
        self.assertEqual(self.reader.waiting(), len(eligible))
        hint = (Item("hint", "checkpoint", key(eligible)),) if eligible else ()
        offers = tuple(Item("offer", row["event"]["data"]["advice"], row["event"]["id"])
                       for row in self.work.events(consumer=rooms.address("inbox", me.id), open=True, limit=16))
        # In this disposable history the other assignment is resolved from
        # the same active team and round. No name is passed to snapshot.
        group = self.work.events(kind="PairAssigned", team=me.data["team"], newest=True, limit=16)
        partner, = [r["event"]["id"] for r in group if (d := r["event"]["data"])["role"] == "worker"
                    and d["round"] == me.data["round"] and self.work.value(pairing.active(d["seat"]))[0] == r["event"]["id"]]
        current = Item("partner", partner, self.reader.progress(partner).get("state", "assigned"))
        views = {name: Source(self.binding, key([name, status["head"]]), items)
                 for name, items in dict(round=(current,), checkpoint=hint, advice=offers).items()}
        desk, actor = self.lab.desk, self.reader.actor
        try:
            deliveries = tuple(Item("delivery", ref, "read" if desk.ticket(ref, actor).state == "read" else "unread")
                               for ref in desk.inbox(actor))
            stamp = key(["dispatch", [(x.identity, x.version) for x in deliveries]])
            views["dispatch"] = Source(self.binding, stamp, deliveries)
        except (itl.Unavailable, itl.Unrecorded):
            views["dispatch"] = Source(self.binding, "", (), "unavailable")
        return self.binding, views

    @cost("tool")
    def test_breaks_preserve_cutoffs_audiences_equal_copies_and_decisions(self):
        peer = self.reader
        for label in ("first", "second", "dependency", "outside"):
            self.leave(label)
        self.assertNotEqual(self.ids["first"], self.ids["second"])
        other = self.rooms["Sketch"]
        with self.assertRaises(Problem):
            other.leave("Maple-R", "early", self.root.parent / "note", at="handoff")
        with self.assertRaises(Problem):
            self.rooms["Fir-W"].leave("Maple-R", "early", self.root.parent / "note", at="checkpoint")
        for name, room in self.rooms.items():
            if room != peer:
                self.assertEqual(room.waiting(), 0, name)
                self.assertEqual(room.inbox(), [], name)
        row, = self.worker.board("Maple-R")
        self.assertEqual(row["held"], 4)
        self.assertFalse(self.worker.check("stop", "own-stop"))
        self.assertFalse(peer.inbox())
        self.assertEqual(peer.waiting(), 2)
        for action, request, count, expected, effects in CASES["peer"]:
            if action in ("late", "replacement"):
                self.leave(action)
            start = self.head()
            if request:
                selected = contract.plan(action, request=request)
                batch = peer.check(*selected.boundary)
            else:
                if action.startswith("decide"):
                    for label in ["first"] if action == "decide-first" else ["second", "dependency", "outside", "replacement"]:
                        peer.decide(self.ids[label], "decline")
                batch = peer.inbox()
            self.assertEqual(self.writes(start), effects, action)
            self.assertEqual(peer.waiting(), count, action)
            self.assertEqual(self.offers(batch), [self.ids[k] for k in expected], action)
            self.assertEqual(self.offers(peer.inbox()), self.offers(batch))
            if action == "checkpoint":
                self.assertEqual(len(batch), 1)  # same topic and digest, two answerable IDs
            if action == "replacement":
                self.assertEqual(self.work.show("decision-" + self.ids["late"])["event"]["data"]["decision"], "superseded")
                with self.assertRaises(Problem):
                    peer.decide(self.ids["late"], "adopt")
        self.assertFalse(self.lab.desk.inbox(peer.actor))
        for action, request, expected in CASES["start"]:
            if action == "after-stop":
                self.leave("returned")
                action = "stop"  # Retry the earlier cutoff.
            before = self.head()
            plan = contract.plan(action, request=request, returning=action == "start")
            self.assertEqual(self.offers(peer.check(*plan.boundary)), [self.ids[k] for k in expected])
            if action == "start":
                self.assertEqual(self.writes(before), ["PairBoundary", "PairOffer"])
        self.assertNotEqual(self.ids["returned"], self.ids["outside"])

    @cost("tool")
    def test_conditional_instruction_and_checkpoint_are_visible_together_but_settle_separately(self):
        lab, peer = self.lab, self.reader
        desk, actor = lab.desk, peer.actor
        self.leave("first")
        self.leave("outside")
        lab.approve(["Maple-R"], [lab.a])
        delivery, = lab.ids
        # Deliberately no transport offer. The signed instruction is discovered from the journal.
        for action, hint, offers, states, writes in CASES["mixed"]:
            start = self.head()
            if action == "before":
                with self.assertRaises(Problem):
                    desk.read(delivery, actor)
            if action == "landed":
                lab.git("update-ref", LINE, lab.a)
                self.assertFalse(desk.inbox(self.worker.actor))
                with self.assertRaises(Problem):
                    desk.read(delivery, self.worker.actor)
                with self.assertRaises(Problem):
                    desk.read(delivery, actor, acknowledge=True)
            if action == "withdrawn-line":
                lab.git("update-ref", LINE, lab.start)
                with self.assertRaises(Problem):
                    desk.read(delivery, actor)
            if action == "checkpoint":
                peer.check(*contract.plan(action, request="ready").boundary)
            if action == "read":
                # The native receipt committed but the caller never received the text.
                transition = desk.transition

                def interrupted(*args, **kwargs):
                    transition(*args, **kwargs)
                    raise InterruptedError

                with patch.object(desk, "transition", interrupted), self.assertRaises(InterruptedError):
                    desk.read(delivery, actor)
            if action == "reread":
                self.assertIn("Green.", desk.read(delivery, actor))
            if action == "ack":
                desk.read(delivery, actor, acknowledge=True)
            if action == "decide":
                peer.decide(self.ids["first"], "decline")
            self.assertEqual(self.writes(start), writes, action)
            cut = self.head()
            with patch.object(peer.notes, "read", side_effect=AssertionError("disclosed advice during discovery")):
                observed = self.snapshot()
                page = contract.page(*observed)
                self.assertEqual([e.kind for e in page.items].count("hint"), hint)
                self.assertEqual([e.identity for e in page.items if e.kind == "offer"], [self.ids[n] for n in offers])
                self.assertEqual([e.version for e in page.items if e.kind == "delivery"], states)
                self.assertEqual([e.identity for e in page.items if e.kind == "delivery"], [delivery] * len(states))
                if action == "landed":
                    time = [0]
                    quiet = contract.watch(1, lambda end: self.snapshot(), previous=page.cursor,
                                           clock=lambda: time[-1], sleep=lambda delay: time.append(time[-1] + delay))
                    self.assertFalse(quiet.changed)
                    self.assertEqual(time, [0, 1])
            self.assertEqual(self.offers(peer.inbox()), [self.ids[k] for k in offers])
            self.assertEqual(self.head(), cut)
            if action == "read":
                # Recovery uses the zero-second inbox. A native timed Codex
                # wait omits an already-read, unacknowledged instruction.
                with patch("factory.services.dispatch_delivery.time") as timer:
                    timer.monotonic.side_effect = [0, 2]
                    self.assertEqual(desk.inbox(actor, 1), [])
                self.assertEqual(desk.inbox(actor), [delivery])
                self.assertEqual(self.head(), cut)
        self.assertEqual(self.worker.board("Maple-R")[0]["held"], 1)
        self.assertEqual(self.work.show(delivery)["command"]["state"], "completed")
        for result in ("read", "acknowledged"):
            event = self.work.show(key(["receipt", delivery, result]))["event"]
            self.assertEqual(event["actor"], actor)
            self.assertEqual(event["inputs"], [delivery])
            self.assertEqual(event["data"], dict(delivery=delivery, result=result))
        # A completed receipt remains even if expiry now forbids recovery.
        cut = self.head()
        with patch.object(lab.d, "clock", return_value=86501), self.assertRaises(Problem):
            desk.read(delivery, actor)
        self.assertEqual(self.head(), cut)
        native = self.work.events

        def outage(**query):
            if query.get("kind") == "DispatchDelivery":
                raise itl.Unavailable("invented outage")
            return native(**query)

        prior = contract.page(*self.snapshot()).cursor
        cut = self.head()
        with patch.object(self.work, "events", side_effect=outage):
            gap = contract.page(*self.snapshot(), previous=prior)
            self.assertTrue(gap.changed)
            self.assertEqual(gap.coverage, "partial")
            self.assertEqual(gap.evidence["dispatch"][0], "unavailable")
        self.assertEqual(self.head(), cut)
        self.assertTrue(contract.page(*self.snapshot(), previous=gap.cursor).changed)
        cursor = None
        for state, coverage, changed in CASES["availability"]:
            inputs = dict(sources(self.binding), dispatch=Source(self.binding, "status", (), state))
            result = contract.page(self.binding, inputs, previous=cursor)
            self.assertEqual((result.coverage, result.changed), (coverage, changed))
            self.assertEqual(result.empty, state == "complete")
            cursor = result.cursor

    @cost("tool")
    def test_ownership_change_between_discovery_and_use_invalidates_old_actions(self):
        self.leave("first")
        lab, peer = self.lab, self.reader
        lab.approve(["Maple-R"], [lab.a])
        lab.git("update-ref", LINE, lab.a)
        delivery, = lab.ids
        self.assertEqual(lab.desk.inbox(peer.actor), [delivery])
        peer.check("checkpoint", "before-change")
        me, _ = peer.current()
        other = rooms.Pairs(peer.root, work=self.work, actor=itl.agent("codex", "new-maple"))
        other.join("Maple-R", *CASES["people"]["Maple-R"], replace=me.id)
        cut = self.head()
        with self.assertRaises(Problem):
            peer.inbox()
        with self.assertRaises(Problem):
            peer.decide(self.ids["first"], "adopt")
        with self.assertRaises(Problem):
            lab.desk.read(delivery, peer.actor)
        for name, room in (("former", peer), ("current", other)):
            offers, deliveries = CASES["ownership"][name]
            self.assertEqual(lab.desk.inbox(room.actor), deliveries)
            if room is other:
                self.assertEqual(self.offers(room.inbox()), [self.ids[k] for k in offers])
        self.assertEqual(self.head(), cut)
