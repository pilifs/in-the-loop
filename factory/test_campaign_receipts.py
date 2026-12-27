"""Only invented work and the disposable CAM-02 and CAM-03 sources."""
from copy import deepcopy
from pathlib import Path
import shutil
import subprocess
import sys
import time
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import campaign_queue as queue, campaign_receipts as rules
from factory.rules.campaigns import DISPATCHER
from factory.services import campaign_fixture as lab, dispatch_lab, pair_moves
from factory.services.campaign_integration import Integration
from factory.services import campaign_receipts as adapter
from factory.services.dispatch_campaign import CampaignDispatch
from factory.services.dispatch_files import Vault
from factory.services.pair_dispatch import Dispatch
from cost_tier import cost  # noqa: E402


def event(seq, state, kind="delivery"):
    return dict(seq=seq, state=state, ref=key([seq, state]), kind=kind)


def member(role, *events):
    return dict(role=role, owner=key(role), events=list(events))


class Progress(unittest.TestCase):
    def setUp(self):
        self.start = event(1, "scheduled", "dispatch")
        self.worker = member("worker", event(2, "pending"), event(4, "attempting"), event(5, "accepted"),
                             event(6, "read"))
        self.peer = member("reviewer", event(3, "pending"), event(7, "attempting"), event(8, "unknown"))

    def steps(self):
        return rules.transitions(self.start, [self.worker, self.peer])

    def stages(self):
        return [e["status"] or e["action"] for e in self.steps()]

    # guards: esc-8c68f9fd897443459b23e53dc4653816
    def test_enrollment_requires_its_own_permanent_marker(self):
        desk, name = Mock(), "atlas"
        work = desk.work
        work.real = True
        grant, start, head, cut = map(key, ("grant", "start", "head", "cut"))
        slot = adapter.sending.permission_slot(name)
        entries = {slot: (grant, 1), adapter.PREFIX + name + "/integration": (start, 1)}
        work.value.side_effect = lambda k: entries.get(k, (None, 0))
        self.assertFalse(adapter.connected(work, name))
        receipts = adapter.CampaignReceipts(desk)
        view = dict(snapshot=cut, head=head, rounds={}, outstanding={key("reservation"): "Ash"})
        desk.current.return_value = ({}, view, None)
        history = [dict(action="assign")]
        desk._selection.return_value = dict(head=key("queue"), required={"card": key("card")}, history=history,
                                            finished=False, summary=dict(exceptions=[]))
        work.events.return_value = []
        integration = self.enterContext(patch.object(adapter, "Integration")).return_value
        integration.history.return_value = [dict(action="start", id=start)]
        self.assertRaises(Problem, receipts.connect, DISPATCHER, name)
        history.clear()
        self.assertRaises(Problem, receipts.connect, lab.agent(name), name)
        work.apply.assert_not_called()
        identity = receipts.connect(DISPATCHER, name)
        record, marker = work.apply.call_args.args
        self.assertEqual(work.apply.call_args.kwargs["expect"], cut)
        event = record["record"]
        self.assertEqual(marker["put"], dict(name=event["item"], value=identity, expect=0))
        work.show.return_value = dict(event=event)
        entries[event["item"]] = (identity, 1)
        entries[slot] = (None, 2)
        self.assertTrue(adapter.connected(work, name))
        self.assertEqual(receipts.connect(DISPATCHER, name), identity)
        self.assertRaises(Problem, receipts.connect, lab.agent(name), name)
        work.apply.assert_called_once()
        event["data"]["campaign"] = "other"
        self.assertRaises(Problem, adapter.connected, work, name)
        entries[event["item"]] = (None, 2)
        self.assertRaises(Problem, adapter.connected, work, name)

    def test_acknowledgment_or_join_is_not_execution(self):
        self.assertEqual(self.stages(), ["unknown"])
        self.worker["events"].extend([event(9, "acknowledged"), event(10, "joined", "round"),
                                      event(11, "working", "report")])
        self.peer["events"].extend([event(12, "read"), event(13, "acknowledged"),
                                    event(14, "working", "activity")])
        self.assertEqual(self.stages(), ["unknown", "sent", "received"])
        self.worker["events"].extend([event(15, "working", "activity"), event(16, "handoff", "activity")])
        self.assertEqual(self.stages(), ["unknown", "sent", "received", "active", "in-review"])
        self.assertEqual([e["sources"][-1]["seq"] for e in self.steps()], [8, 12, 12, 15, 16])

    def test_reordered_reads_never_duplicate_the_applied_prefix(self):
        self.worker["events"].append(event(9, "handoff", "activity"))
        self.assertEqual(self.stages(), ["unknown"])
        self.peer["events"].append(event(10, "read"))
        seen = self.steps()
        self.worker["events"].reverse()
        self.assertEqual(seen, self.steps())
        ticket = dict(item=key("item"), task="atlas/task/card")
        history = rules.pending(ticket, 3, seen, [])
        self.assertEqual(rules.pending(ticket, 3, seen, history), [])
        for end in range(len(history)):
            self.assertEqual(rules.pending(ticket, 3, seen, history[:end]), history[end:])
        for broken in (history[1:], history + history, [dict(history[0], taskVersion=2)]):
            self.assertRaises(Problem, rules.pending, ticket, 3, seen, broken)
        self.assertRaises(Problem, rules.pending, ticket, 4, seen, history)

    def test_unknown_retains_work_and_only_both_withdrawals_can_end_delivery(self):
        self.worker["events"].pop()
        self.peer["events"].append(event(9, "withdrawn"))
        self.assertEqual(self.stages(), ["unknown"])
        self.worker["events"].append(event(10, "withdrawn"))
        self.assertEqual(self.stages(), ["unknown", "withdrawn"])
        self.peer["events"].extend([event(11, "pending"), event(12, "attempting"), event(13, "read")])
        self.assertEqual(self.stages(), ["unknown"])

    def test_missing_or_mixed_receipts_stop_the_projection(self):
        for row in (event(9, "acknowledged"), event(9, "pending"), event(8, "read"),
                    event(9, "working", "activity"), deepcopy(self.peer["events"][-1])):
            with self.subTest(row):
                self.peer["events"].append(row)
                self.assertRaises(Problem, self.steps)
                self.peer["events"].pop()
        self.assertRaises(Problem, rules.transitions, self.start, [self.worker, self.worker])

    def test_close_requires_the_exact_trial_and_current_local_receipt(self):
        verdict = dict(id=key("positive"), positive=True, revision="a"*40)
        checks = dict(result="passed", named={"whole": "passed"})
        local = dict(review=verdict["id"], revision=verdict["revision"], checks=key(checks))
        trial = dict(action="trial", id=key("trial"), source=local["revision"], branch=key("previous"),
                     candidate="b"*40, review=verdict["id"], checks=checks, result="passed")
        for accepted in (local, dict(kind="mainline-acceptance", revision=trial["candidate"])):
            advance = dict(id=key("advance"), action="advance", receipt=key(local), local=local, accepted=accepted,
                           checks=checks, after=trial["candidate"], trial=trial["id"], branch=trial["branch"])
            branch = dict(history=[dict(previous=trial["branch"], head=trial["candidate"], evidence=key(accepted))])
            history = [trial, advance]
            self.assertEqual(rules.acceptance(history, branch, local, verdict), advance)
            for bad in (dict(verdict, positive=False), dict(verdict, id=key("newer")), dict(verdict, revision="c"*40)):
                self.assertRaises(Problem, rules.acceptance, history, branch, local, bad)
            for bad in ([advance], [trial], [dict(trial, result="skipped"), advance],
                        [trial, dict(advance, receipt=key("synthetic"))], [trial, dict(advance, checks={})],
                        [dict(trial, branch=key("other")), advance]):
                self.assertRaises(Problem, rules.acceptance, bad, branch, local, verdict)
            self.assertRaises(Problem, rules.acceptance, history, dict(history=[]), local, verdict)

    def test_before_read_and_mistyped_reports_stay_out_of_progress(self):
        self.worker["events"].append(dict(event(9, "handoff", "activity"), rejected="wrong-final-report"))
        self.peer["events"].extend([dict(event(10, "joined", "round"), rejected="before-read"), event(11, "read")])
        self.assertEqual(self.stages(), ["unknown", "sent", "received"])
        self.worker["events"].append(event(12, "handoff", "activity"))
        self.assertEqual(self.stages()[-2:], ["active", "in-review"])
        self.assertNotIn(9, [e["seq"] for e in self.steps()[-1]["sources"]])

    def test_every_reader_must_close_and_every_unread_command_must_be_withdrawn(self):
        worker = dict(self.worker, read=True, delivery="read")
        reviewer = dict(self.peer, read=False, delivery="unknown")
        closed = {worker["owner"]: event(10, "closed", "round")}
        self.assertFalse(rules.cessation([worker, reviewer], closed))
        reviewer["events"].append(event(11, "withdrawn"))
        reviewer["delivery"] = "withdrawn"
        self.assertFalse(rules.cessation([worker, reviewer], {}))
        self.assertEqual([e["seq"] for e in rules.cessation([worker, reviewer], closed)], [10, 11])
        reviewer.update(read=True, delivery="read")
        self.assertFalse(rules.cessation([worker, reviewer], closed))
        closed[reviewer["owner"]] = event(14, "closed", "round")
        self.assertEqual([e["seq"] for e in rules.cessation([worker, reviewer], closed)], [10, 14])

    # guards: esc-f7566f1ec36f42dd98020edcde826d86
    def test_an_unread_member_who_joined_must_also_close(self):
        worker = dict(member("worker", event(2, "pending"), event(7, "withdrawn")),
                      member=None, delivery="withdrawn", read=False)
        peer = dict(member("reviewer", event(3, "pending"), event(8, "withdrawn")),
                    member=None, delivery="withdrawn", read=False)
        pair = [worker, peer]
        self.assertEqual(len(rules.cessation(pair, {})), 2)
        peer.update(member=key("joined"))
        peer["events"].append(dict(event(5, "joined", "round"), rejected="before-read"))
        with self.subTest("both unread"):
            self.assertFalse(rules.cessation(pair, {}))
        with self.subTest("no second path"):
            self.assertNotIn("withdrawn", [e["action"] for e in rules.transitions(self.start, pair)])
        worker.update(read=True, member=key("worker-round"), delivery="read")
        closed = {worker["owner"]: event(9, "closed", "round")}
        with self.subTest("one closed reader"):
            self.assertFalse(rules.cessation(pair, closed))
        closed[peer["owner"]] = event(10, "closed", "round")
        self.assertEqual([e["seq"] for e in rules.cessation(pair, closed)], [8, 9, 10])

    # guards: esc-396d1f45461641ad986516c78724de56
    def test_retract_only_the_unissued_attempt_on_one_cut(self):
        desk = Mock()
        service = adapter.CampaignReceipts(desk)
        grant, original, item, cut = map(key, ("grant", "assignment", "task", "head"))
        ticket = dict(campaign="atlas", task="atlas/task/plan", team="Ash", item=item, attempt=1,
                      round="first", membership=key("membership"))
        attempt = dict(status="assigned", work=ticket, version=1)
        history = []
        desk._selection.return_value = dict(tasks={"plan": dict(attempts=[attempt], version=2)}, history=history)
        desk.current.return_value = (dict(), dict(), None)
        desk._authorize.return_value = cut
        slots = {adapter.sending.permission_slot("atlas"): (grant, 1)}
        desk.work.value.side_effect = lambda name: slots.get(name, (None, 0))
        desk.work.show.side_effect = lambda ref: dict(seq=1 if ref == original else 2, event=dict(id=ref))
        self.enterContext(patch.object(adapter, "connected", return_value=True))
        stopped = self.enterContext(patch.object(adapter, "require_stopped", return_value={}))
        staged = self.enterContext(patch.object(adapter, "CampaignQueue")).return_value._integration
        staged.return_value = [{"record": {"id": key("withdrawal")}}]
        call = lambda: service.retract(lab.agent("atlas"), "atlas", item)
        self.assertRaises(Problem, call)
        history.append(dict(ticket, action="assign", id=original))
        for name in [adapter.sending.PREFIX + "start/" + item, *adapter.sending.exclusive(dict(assignment=ticket))]:
            slots[name] = (None, 2)
            self.assertRaises(Problem, call)
            del slots[name]
        stopped.side_effect = Problem("still joined")
        self.assertRaises(Problem, call)
        stopped.side_effect = None
        desk.work.apply.assert_not_called()
        desk.work.apply.side_effect = Problem("head moved")
        self.assertRaises(Problem, call)
        self.assertEqual(desk.work.apply.call_args.kwargs["expect"], cut)
        desk.work.apply.side_effect = None
        identity = call()
        fields = staged.call_args.args[2][0][3]
        self.assertEqual([s["ref"] for s in fields["observed"]], [original, grant])
        self.assertEqual(fields["taskVersion"], 1)
        history.append(dict(fields, action="withdrawn", id=identity))
        self.assertEqual(call(), identity)
        self.assertEqual(desk.work.apply.call_count, 2)


@cost("tool")
@unittest.skipUnless(shutil.which("itl") and shutil.which("jj"), "requires the disposable workshop")
class Receipts(unittest.TestCase):
    @cost("tool")
    def test_delayed_read_and_lost_write_reply_resume_once_without_activity(self):
        self.enterContext(patch.object(pair_moves.run_common, "loops_in", return_value=[]))
        j = self.enterContext(lab.workshop(checks={"whole": lambda p, r: "passed"}))
        root = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=j.root, text=True, timeout=4)
        self.assertEqual(Path(root.strip()), j.root)
        self.assertNotEqual(j.root, Path(__file__).resolve().parents[1])
        actors = dispatch_lab.fixtures(j, dict(seats=[]), {})
        verifier, child = self.enterContext(dispatch_lab.signer(j.env, None))
        top = j.root.parent
        d = Dispatch(j, Vault(top / "vault"), key(["trial", str(top)]), verifier)
        signer = dispatch_lab.Lab(d, top / "packet", actors, child)
        desk, manager = CampaignDispatch(d), lab.agent("atlas")
        integration = Integration(j, "atlas")
        b, q = integration.branch, integration.queue
        task = queue.task_id("atlas", "index")
        spec = dict(task=task, check=key(["check", "index"]), content=key("tree"), priority=1,
                    needs=[], shares=[], canonical=[])
        proposal = lab.proposal(j, lab.TEAMS[:2])
        required = {task: spec["check"]}
        proposal["frozen"] = queue.commission(proposal, required)
        first = b.campaigns.admit(DISPATCHER, proposal)
        b.open(manager, "atlas", "atlas-merge", key("branch"))
        b.protect(manager, "atlas")
        j.protect(b.campaigns.inspect("atlas"), ("dispatch", "writer"))
        b.campaigns.change(DISPATCHER, "atlas", first, 1, "start", key("start"))
        q.change(manager, q.inspect("atlas"), "commission", key("required"), required=required)
        q.change(manager, q.inspect("atlas"), "plan", key("plan"), specs=[spec])
        integration.start(DISPATCHER, lab.agent("independent"))
        raw = desk.prepare("atlas", "Check the tree album.", {task: dict(phase="links", goal="Check leaves.", areas=[])},
                           until=int(time.time()) + 1200)
        grant = desk.commit(raw, signer.sign(raw))
        self.assertFalse(adapter.connected(j, "atlas"))
        connection = desk.receipts.connect(DISPATCHER, "atlas")
        q.change(manager, q.inspect("atlas"), "assign", key("assign"), team="Ash", round="one", phase="links")
        self.assertEqual(CampaignDispatch(d).receipts.connect(DISPATCHER, "atlas"), connection)
        item = q.inspect("atlas")["tasks"][task]["held"]["work"]["item"]
        body = desk.draft(manager, grant, "start", item=item)
        batch = desk.issue(manager, body)
        self.assertEqual(desk.issue(manager, body), batch)
        worker, reviewer = desk.status(batch)
        for row in (worker, reviewer):
            desk.offer(manager, row["delivery"])
        desk.read(lab.agent("Ash-W"), worker["delivery"])
        desk.outcome(manager, reviewer["delivery"], "unknown")
        apply = j.apply

        def lose(*args, **kwargs):
            apply(*args, **kwargs)
            raise InterruptedError

        with patch.object(j, "apply", side_effect=lose):
            self.assertRaises(InterruptedError, desk.receipts.advance, manager, batch)
        desk = CampaignDispatch(d)
        self.assertFalse(desk.receipts.advance(manager, batch))
        desk.read(lab.agent("Ash-R"), reviewer["delivery"])
        self.assertEqual(len(desk.receipts.advance(manager, batch)), 2)
        seen = desk.receipts.inspect(batch)
        self.assertEqual([e["status"] for e in seen["applied"]], ["unknown", "sent", "received"])
        self.assertTrue(all(m["read"] and not m["acknowledged"] for m in seen["members"]))
        self.assertRaises(Problem, q.observe, q.inspect("atlas"), "activity", key("manual"),
                          task=task, item=item, status="active")
        self.assertRaises(Problem, desk.evidence.supply, "atlas", item, "closed", lab.agent("Ash-W"), review=key("fake"))
