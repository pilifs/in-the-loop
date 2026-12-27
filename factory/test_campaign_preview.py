"""Read-only campaign preview. All names, records and verifier answers are invented."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import campaign_dispatch as rules, campaign_queue as graph, campaigns as membership
from factory.rules.campaign_preview import NOW, UNKNOWN, Report
from factory.rules.pair_dispatch import canonical, decode, digest, require
from factory.rules.planning_selection import State, reference
from factory.services import campaign_fixture as lab, campaign_queue as queue, campaigns, dispatch_campaign as sender
from factory.services import dispatch_campaign_evidence as evidence, pair_dispatch, planning_dispatch, planning_selection
from factory.services.campaign_preview import preview


class Display(unittest.TestCase):
    def test_general_output_carries_counts_only(self):
        report = Report(campaign=NOW, permission=NOW, parent=UNKNOWN)
        report.details.append("reserved worker · private folder · invented session")
        report.task("atlas/task/private", NOW, "private phase")
        before = deepcopy(report)
        summary = report.render()
        self.assertEqual(before, report)
        self.assertNotIn("private", summary)
        self.assertIn("dispatchable in this fixture 1 · verified for selected parent 0", summary)
        self.assertIn("atlas/task/private", report.render(private=True))
        self.assertIn("no authority", summary)
        self.assertIn("Refresh", summary)

    def test_starts_consume_shared_and_pair_budget_but_closes_do_not(self):
        report = Report()
        limits = dict(messages=4, starts=2, discoveries=2, exchange=1, closes=3)
        earlier = [dict(operation=kind, assignment=dict(team="Ash")) for kind in ("start", "follow-up", "close", "parent", "question")]
        report.capacity(limits, earlier, ["Ash", "Birch"])
        self.assertEqual(report.headroom, 1)
        private = report.render(private=True)
        for part in ("messages 1/4", "discoveries 1/2", "closes 2/3", "exchange 0/1", "Ash 0/2", "Birch 2/2"):
            self.assertIn(part, private)


ONE, TWO = "atlas/task/index", "atlas/task/table"
MANAGER = lab.agent("atlas")
CUT = key("journal")
BASE = "a" * 40


def spec(name, priority, needs=()):
    return dict(task=name, check=key(["check", name]), priority=priority, needs=list(needs),
                shares=[], content=key(["source", name]), canonical=[])


class Snapshot:
    """Recorded answers in memory. The only grants are exact observations of a stand-in verifier."""
    def __init__(self, specs, *, limits=None, teams=("Ash", "Birch")):
        self.now, self.rows, self.values, self.blobs = 100, [], {}, {}
        with mock.patch.object(lab.Journal, "__init__", itl.Work.__init__):
            self.work = lab.Journal()
        w = self.work
        w.root = w.homes = Path("invented")
        w.base, w.real, w._enrolled, w._intake = BASE, False, False, None
        w.value, w.ask, w.events, w.show = self.value, self.ask, self.events, self.show
        w.apply = w.send = mock.Mock(side_effect=AssertionError("preview attempted a write"))
        vault = SimpleNamespace(folder=w.root, read=self.blobs.__getitem__, save=w.apply)
        verifier = SimpleNamespace(rehearsal=True, verify=self.verify)
        self.d = pair_dispatch.Dispatch(w, vault, key("trial"), verifier, clock=lambda: self.now)
        self.desk = sender.CampaignDispatch(self.d)
        self.registry = queue.CampaignQueue(w)
        required = {s["task"]: s["check"] for s in specs}
        proposal = lab.proposal(w, teams)
        proposal["frozen"] = graph.commission(proposal, required)
        for m in proposal["members"]:
            name, ref = m["seat"], m["assignment"]
            actor = lab.agent(name)
            session = pairing.session(actor)
            data = {k: m[k] for k in ("seat", "team", "role", "workspace", "folder")}
            self.record("PairAssigned", actor, dict(data, round="previous"), ref)
            self.record("PairHandoff", actor, dict(member=ref, state="closed"), key(["closed", ref]), [ref])
            self.values.update({pairing.active(name): (None, 2), "pairs/owner/" + name: (session, 1),
                                session: (name, 1), "pairs/workspace/" + name: (name, 1), "pairs/home/" + name: (m["folder"], 1)})
        self.advisor = itl.agent("claude", "invented-advisor")
        advisor = dict(seat="Sketch", team="Desk", round="trial", role="actions")
        self.record("PairAssigned", self.advisor, advisor, key("advisor"))
        session = pairing.session(self.advisor)
        self.values.update({pairing.active("Sketch"): (key("advisor"), 1), "pairs/owner/Sketch": (session, 1), session: ("Sketch", 1)})
        # A supplied history of an active campaign. No admission, activation, assignment or journal write is called.
        state = membership.admission(proposal, membership.DISPATCHER)
        for k in membership.resources(state) | campaigns._commission(state):
            self.values[k] = ("atlas", 1)
        self.member_event("CampaignAdmitted", proposal, sorted(m["assignment"] for m in proposal["members"]))
        self.decision("start")
        control = dict(paused=False, stopped=False, journalGeneration=1, dispatchGeneration=0)
        for part in membership.PROTECTIONS:
            self.values[campaigns.protection(state, part)] = (campaigns.binding(state, control), 1)
        self.entry("commission", required=required)
        self.entry("plan", specs=specs)
        allowed = {n: dict(phase="links", goal="Read the private index.", areas=["leaves"]) for n in required}
        self.proposal = decode(self.desk.prepare("atlas", "Check the album.", allowed, until=200, limits=limits))
        self.grant = key([sender.PREFIX, self.proposal])
        self.proof = key("observed proof")
        self.blobs[key(self.proposal)] = self.original = canonical(self.proposal)
        self.blobs[self.proof] = b"observed"
        data = dict(campaign="atlas", document=key(self.proposal), proof=self.proof, action="approve")
        self.record("CampaignPermission", sender.OPERATOR, data, self.grant, [self.proposal["membership"]])
        self.values[sender.permission_slot("atlas")] = (self.grant, 1)

    def verify(self, raw, proof):
        require(raw == self.original and proof == b"observed", "unverified")
        return decode(raw)

    def value(self, name):
        return self.values.get(name, (None, 0))

    def show(self, ref):
        return next((r for r in self.rows if r["event"]["id"] == ref), None)

    def events(self, *, limit=None, after=0, newest=False, command_state=None, **keys):
        def field(event, name):
            if name == "work":
                return event["data"].get("item")
            return event.get(name, event["data"].get(name))

        found = [r for r in self.rows if r["seq"] > after
                 and (not command_state or r["command"]["state"] in command_state)
                 and all(field(r["event"], k) == v for k, v in keys.items())]
        return iter((found[::-1] if newest else found)[:limit])

    def ask(self, *questions):
        result = []
        for q in questions:
            if "status" in q:
                result.append(dict(paused=False, generation=1))
            elif "show" in q:
                result.append(self.show(q["show"]))
            else:
                v, g = self.value(q["value"])
                result.append(dict(name=q["value"], value=v, generation=g))
        return dict(head=CUT, answers=result)

    def record(self, kind, actor, data, ref, inputs=(), item=None, *, status=None):
        event = dict(kind=kind, actor=actor, data=data, id=ref, inputs=list(inputs), item=item, version=1)
        self.rows.append(dict(seq=len(self.rows)+1, event=event, command=dict(state=status)))
        if item:
            self.values[item] = (ref, self.value(item)[1]+1)
        return ref

    def member_event(self, kind, data, inputs):
        actor = membership.DISPATCHER
        return self.record(kind, actor, data, membership.event_id(actor, kind, data), inputs, campaigns.PREFIX + "atlas")

    def decision(self, action, **fields):
        prior = self.value(campaigns.PREFIX + "atlas")[0]
        data = dict(campaign="atlas", previous=prior, generation=1, action=action, evidence=key(action), **fields)
        self.member_event("CampaignDecision", data, [prior])

    def entry(self, action, *, reason=None, **fields):
        state, view, _, prior = self.registry._read("atlas")
        actor = membership.DISPATCHER if action == "reopen" else queue.OBSERVER if action in graph.FIXTURE else MANAGER
        data = dict(campaign="atlas", action=action, membership=view["head"], generation=view["generation"],
                    reason=reason or key([action, fields]), **fields)
        if prior:
            data["previous"] = prior
        _, effects, linked = queue._apply(state, queue._cuts(view)[view["head"]], actor, data)
        for change in effects:
            if "record" in change:
                row = change["record"]
                self.record(row["kind"], row["actor"], row["data"], row["id"], row["inputs"], row["item"])
        self.record(queue.KIND, actor, data, queue._identity(actor, data), queue._inputs(data, linked), queue.QUEUE + "atlas")

    def assigned(self, team="Ash", phase="links", round_="first"):
        self.entry("assign", team=team, round=round_, phase=phase)
        return next(row["held"]["work"] for row in self.registry.inspect("atlas")["tasks"].values()
                    if row["held"] and row["held"]["work"]["team"] == team)

    def prior(self, work, *, pending=False):
        """Supply a historical start or pending question plus its receipts. Never call issue or deliver."""
        item = work["item"]
        doc = decode(self.desk.draft(MANAGER, self.grant, "start", item=item))
        if pending:
            doc["operation"] = "question"
        batch = sender.batch_id(doc)
        self.blobs[key(doc)] = canonical(doc)
        data = dict(campaign="atlas", document=key(doc), grant=self.grant, operation=doc["operation"])
        self.record("CampaignDispatch", MANAGER, data, batch, sender.inputs(doc))
        if not pending:
            self.values[sender.PREFIX + "start/" + item] = (batch, 1)
        for m in doc["recipients"]:
            owner = m["owner"]
            delivery = sender.recipient_id(batch, owner)
            note = key([sender.PREFIX, delivery, "read"])
            data = dict(owner=owner, document=key(doc), batch=batch, campaign="atlas", grant=self.grant)
            self.record("CampaignDelivery", MANAGER, data, delivery, [batch], sender.PREFIX + delivery,
                        status="pending" if pending else "read")
            if not pending:
                self.rows[-1]["command"].update(generation=1, selected=True, answer=note)
                self.record("CampaignReceipt", lab.agent(m["seat"]), dict(delivery=delivery, result="read"), note, [delivery])
        return batch

    def evidence(self, work, kind, actor, inputs, **fields):
        doc = dict(work, kind=kind, **fields)
        self.blobs[key(doc)] = canonical(doc)
        data = dict(campaign="atlas", source=kind, item=work["item"], document=key(doc))
        ref = evidence.record_id(actor, data, inputs)
        return self.record("CampaignEvidence", actor, data, ref, inputs)

    def accepted(self, work):
        ref = dict(task=work["task"], item=work["item"])
        for status in ("sent", "received"):
            self.entry("delivery", status=status, **ref)
        for status in ("active", "in-review"):
            self.entry("activity", status=status, **ref)
        task = lambda: self.registry.inspect("atlas")["tasks"][work["task"]]
        self.entry("review", revision=BASE, review=key("review"), checks=key("checks"), criteria=key(task()["criteria"]), **ref)
        self.entry("branch", tip="b"*40, included=[key(task()["held"]["expected"])])
        self.entry("accept", **ref)

    def selection(self):
        """An independently selected page, whose digest really does differ from the queue commitment."""
        page = b"Invented parent page"
        row = dict(id="campaign/atlas", status="accepted", scope="campaign", assignment="atlas", sha256=digest(page),
                   edition=1, queues=["Q801"], requires={}, coverage={}, binding=key("binding"), generation=1, receipt=key("receipt"))
        state = State()
        state.current[row["id"]] = row
        state.receipts[row["receipt"]] = dict(members=[row])
        state.copies.add(row["binding"])
        log = SimpleNamespace(work=self.work, read=lambda: (state, CUT), content=lambda _: page, context=key("log"),
                              repository=key("repo"), copies=SimpleNamespace(read=lambda _: page))
        charter = {k: self.proposal[k] for k in ("objective", "work")}
        planning_dispatch.Gate(self.d, planning_selection.Verifier(log), [], {row["sha256"]: charter})
        ref = reference(row)
        self.values[planning_dispatch.PREFIX + "parent/" + row["id"]] = (key(ref), 1)
        return ref

    def display(self, **options):
        return preview(self.d, MANAGER, self.proposal, **dict(dict(snapshot=CUT, grant=self.grant, private=True), **options))


class Preview(unittest.TestCase):
    def setUp(self):
        self.x = Snapshot([spec(ONE, 1), spec(TWO, 2)])

    def test_two_eligible_pairs_and_an_unsigned_proposal_change_nothing(self):
        x = self.x
        a, b = x.assigned(), x.assigned("Birch")
        before = deepcopy((x.rows, x.values, x.blobs, x.proposal))
        for work in (a, b):
            self.assertEqual(decode(x.desk.draft(MANAGER, x.grant, "start", item=work["item"]))["operation"], "start")
        shown = x.display(names={"Orchard": MANAGER})
        for line in ("dispatchable in this fixture 2", "verified for selected parent 0", "Manager Orchard", "both closed",
                     "worker Ash-W", "reviewer Birch-R", "workspace Ash-W", "check " + key(["check", ONE])):
            self.assertIn(line, shown)
        self.assertNotIn("invented-", shown)
        for text in ("Ash", "Orchard", "atlas", "private index", "album", "invented-"):
            self.assertNotIn(text, x.display(private=False))
        self.assertEqual(before, (x.rows, x.values, x.blobs, x.proposal))
        del x.values[sender.permission_slot("atlas")]
        x.proposal = decode(x.desk.prepare_at(x.desk.campaigns.inspect("atlas"), x.proposal))
        unsigned = x.display(grant=None)
        self.assertIn("fit unsigned terms 2 · dispatchable in this fixture 0", unsigned)
        self.assertIn("signature required", unsigned)
        x.work.apply.assert_not_called()

    def test_single_owner_phase_edition_goal_and_check_changes(self):
        x = self.x
        work = x.assigned(phase="labels")
        with self.assertRaisesRegex(Problem, "phase outside signed work"):
            x.desk.draft(MANAGER, x.grant, "start", item=work["item"])
        self.assertIn("phase outside signed work", x.display())
        with mock.patch.dict(x.proposal["commission"]["members"][0], owner=key("other")):
            self.assertIn("roster or control differs", x.display())
        with mock.patch.dict(x.proposal["commission"], edition=2):
            self.assertIn("edition, manager", x.display())
        with mock.patch.dict(x.proposal["work"][ONE], goal="Different goal."):
            self.assertIn("proposal, work or grant version changed", x.display())
        required = x.registry.inspect("atlas")["required"]
        self.assertIn("Proposed checks differ", x.display(checks={**required, ONE: key("another check")}))
        row = next(x.events(kind=queue.KIND, action="commission"))
        with mock.patch.dict(row["event"]["data"]["required"], {ONE: key("another check")}):
            with self.assertRaises(Problem):
                x.registry.inspect("atlas")
            self.assertIn("Missing or inconsistent", x.display())

    def test_unreadable_owner_or_stale_snapshot_cannot_look_available(self):
        x = self.x
        x.assigned()
        with mock.patch.dict(x.values, {"pairs/owner/Ash-W": (None, 2)}):
            with self.assertRaises(Problem):
                x.desk.current("atlas", x.grant)
            self.assertIn("owner, workspace or assignment unconfirmed", x.display())
        self.assertIn("Stale journal", x.display(snapshot=key("old")))
        with mock.patch.object(x.work, "ask", side_effect=itl.Unavailable("private marker")):
            self.assertNotIn("private marker", x.display())
            self.assertIn("dispatchable in this fixture 0", x.display())
        with mock.patch.object(sender.CampaignDispatch, "_usage", side_effect=lambda ref: self.moved(x)):
            self.assertIn("Journal changed during preview", x.display())

    def test_ordinary_settlement_and_the_prior_close_are_independent(self):
        x = self.x
        x.assigned()
        owner = membership.owner(lab.agent("Ash-R"))
        x.record("DispatchDelivery", MANAGER, dict(owner=owner), key("earlier"), status="read")
        self.assertIn("unsettled ordinary message", x.display())
        x.rows[-1]["command"]["state"] = "withdrawn"
        self.assertIn("dispatchable in this fixture 1", x.display())
        close = next(row for row in x.events(kind="PairHandoff") if row["event"]["actor"] == lab.agent("Ash-R"))
        close["event"]["data"]["state"] = "reviewed"
        self.assertIn("missing prior close", x.display())
        self.assertIn("dispatchable in this fixture 0", x.display())

    def moved(self, x):
        x.work.ask = lambda *_: dict(head=key("new"))
        return {}

    def test_a_verified_selection_is_not_the_task_map(self):
        x = self.x
        x.assigned()
        parent = x.selection()
        self.assertNotEqual(parent["sha256"], x.proposal["commission"]["frozen"])
        with self.assertRaisesRegex(Problem, "wrong parent"):
            x.desk.current("atlas", x.grant)
        shown = x.display(parent=parent)
        for part in ("Verified parent campaign/atlas", "Selected page " + parent["sha256"],
                     "Required task map " + x.proposal["commission"]["frozen"], "verified for selected parent 0",
                     "unverified"):
            self.assertIn(part, shown)
        self.assertNotIn("Verified parent", x.display(parent=dict(parent, edition=2)))

    def test_current_version_proof_and_clock_are_rechecked(self):
        x = self.x
        x.assigned()
        slot = sender.permission_slot("atlas")
        for marker in ((x.grant, 2), (None, 2), (key("replacement"), 3)):
            with mock.patch.dict(x.values, {slot: marker}):
                with self.assertRaisesRegex(Problem, "revoked or replaced"):
                    x.desk.current("atlas", x.grant)
                self.assertIn("revoked or replaced", x.display())
        with mock.patch.dict(x.blobs, {x.proof: b"placeholder"}):
            self.assertIn("Grant · unknown", x.display())
        self.assertIn("Grant · unknown", x.display(grant="placeholder"))
        x.now = 199
        self.assertIn("dispatchable in this fixture 1", x.display())
        x.now = 200
        with self.assertRaisesRegex(Problem, "expired"):
            x.desk.current("atlas", x.grant)
        self.assertIn("outside grant window", x.display())

    def test_no_ordinary_or_live_dispatcher_and_no_answer_past_expiry(self):
        x = self.x
        x.assigned()
        with mock.patch.object(x.d, "programs", object()):
            self.assertIn("Disposable campaign reader required", x.display())
        with mock.patch.object(x.d, "work", itl.Work()):
            self.assertIn("Disposable campaign reader required", x.display())
        actual = x.desk._usage

        def expiry(grant):
            x.now = 200
            return actual(grant)

        with mock.patch.object(sender.CampaignDispatch, "_usage", side_effect=expiry):
            self.assertIn("window changed during preview", x.display())

    def test_unsigned_and_stale_terms_cannot_stand_in_for_an_existing_grant(self):
        x = self.x
        x.assigned()
        self.assertIn("current grant still active", x.display(grant=None))
        del x.values[sender.permission_slot("atlas")]
        self.assertIn("grant version changed", x.display(grant=None))
        x.proposal = decode(x.desk.prepare_at(x.desk.campaigns.inspect("atlas"), x.proposal))
        with mock.patch.dict(x.proposal, sequence=2):
            self.assertIn("grant version changed", x.display(grant=None))
        self.assertIn("fit unsigned terms 1", x.display(grant=None))

    def test_pending_receipt_is_independent_of_budget(self):
        x = self.x
        work = x.assigned()
        x.prior(work, pending=True)
        doc = decode(x.desk.draft(MANAGER, x.grant, "start", item=work["item"]))
        with self.assertRaisesRegex(Problem, "earlier campaign receipt"):
            x.desk._available(doc["recipients"][0]["owner"], doc)
        shown = x.display()
        self.assertIn("earlier campaign receipt", shown)
        self.assertIn("Theoretical starts left 6", shown)
        self.assertIn("dispatchable in this fixture 0", shown)

    def test_pending_queue_dependencies_and_an_unclosed_partner(self):
        x = Snapshot([spec(ONE, 1), spec(TWO, 2, [ONE])])
        previous = x.assigned()
        self.assertIn(f"{TWO} · waiting · needs {ONE}", x.display())
        x.prior(previous)
        x.accepted(previous)
        work = x.assigned(round_="second")
        x.evidence(previous, "closed", lab.agent("Ash-W"), [])
        with self.assertRaisesRegex(Problem, "close the previous"):
            x.desk.draft(MANAGER, x.grant, "start", item=work["item"])
        self.assertIn("close the previous", x.display())
        x.evidence(previous, "closed", lab.agent("Ash-R"), [])
        self.assertIn("dispatchable in this fixture 1", x.display())
        x.entry("branch", tip="c"*40, included=[])
        self.assertIn(f"needs {ONE}", x.display())

    def test_drafting_can_precede_the_exact_private_receipt_required_at_delivery(self):
        x = self.x
        first = x.assigned()
        previous = x.prior(first)
        handoff = x.evidence(first, "handoff", lab.agent("Ash-W"), [previous], revision=BASE)
        review = x.evidence(first, "review", lab.agent("Ash-R"), [handoff], revision=BASE, positive=True)
        after = dict(local=review)
        second = x.assigned("Birch")
        x.desk.draft(MANAGER, x.grant, "start", item=second["item"], after=after)
        with self.assertRaisesRegex(Problem, "waiting for private integration"):
            x.desk._dependency(x.desk.campaigns.inspect("atlas"), x.grant, after, delivering=True)
        text = x.display(after={TWO: after})
        self.assertIn("waiting for private integration", text)
        self.assertIn("after private review " + review[:12], text)
        x.evidence(first, "local-acceptance", evidence.WRITER, [review], review=review, revision=BASE, checks=key("ok"))
        self.assertIn("dispatchable in this fixture 1", x.display(after={TWO: after}))

    def test_a_split_does_not_inherit_the_parents_permission(self):
        x = self.x
        a, b = ONE+"-a", ONE+"-b"
        x.entry("reshape", sources=[ONE], specs=[spec(a, 0), spec(b, 0)])
        work = x.assigned()
        with self.assertRaisesRegex(Problem, "outside signed work"):
            x.desk.draft(MANAGER, x.grant, "start", item=work["item"])
        text = x.display()
        self.assertEqual(text.count("no recorded discovery"), 2)
        self.assertIn("requires a new decision 2", text)
        self.assertIn("dispatchable in this fixture 0", text)

    def test_a_finding_needs_the_origin_reads_and_the_exact_discovery_scope(self):
        for area, allowed in (("leaves", True), ("trunk", False)):
            x = Snapshot([spec(ONE, 1)])
            first = x.assigned()
            batch = x.prior(first)
            source = x.evidence(first, "finding", lab.agent("Ash-W"), [batch], area=area, issue="missing")
            x.entry("discover", specs=[spec(TWO, 1)], source=ONE, scope="within", reason=source)
            follow = x.assigned("Birch")
            if allowed:
                x.desk.draft(MANAGER, x.grant, "follow-up", item=follow["item"])
                self.assertIn("available now · follow-up", x.display())
                prior = next(x.events(kind="CampaignDelivery"))
                prior["command"]["state"] = "pending"
                self.assertIn("both members must read", x.display())
            else:
                with self.assertRaisesRegex(Problem, "doubtful discovery"):
                    x.desk.draft(MANAGER, x.grant, "follow-up", item=follow["item"])
                self.assertIn("doubtful discovery", x.display())

    # guards: esc-4a9d792d29ce4bbcb385272810604b22
    def test_one_finding_funds_one_follow_up_and_preserves_the_next_start(self):
        x = Snapshot([spec(ONE, 0), spec(TWO, 3)], limits=dict(rules.MAXIMUM, messages=3),
                     teams=("Ash", "Birch", "Cedar", "Elm"))
        origin = x.assigned()
        batch = x.prior(origin)
        finding = x.evidence(origin, "finding", lab.agent("Ash-W"), [batch], area="leaves", issue="missing")
        a, b = "atlas/task/first", "atlas/task/second"
        for i, name in enumerate((a, b), 1):
            x.entry("discover", specs=[spec(name, i)], source=ONE, scope="within", reason=finding)
        for team in ("Birch", "Cedar"):
            task = x.assigned(team)
            # Both drafts can be built in isolation. Their issue transactions need the same finding.
            doc = decode(x.desk.draft(MANAGER, x.grant, "follow-up", item=task["item"]))
            self.assertEqual(doc["evidence"][1], finding)
        x.assigned("Elm")
        before = deepcopy(x.values)
        text = x.display()
        self.assertIn(f"{a} · Birch/first · links · available now · follow-up", text)
        self.assertIn(f"{b} · Cedar/first · links · requires a new decision · finding already used", text)
        self.assertIn(f"{TWO} · Elm/first · links · available now · start", text)
        self.assertEqual(x.values, before)
        x.entry("block", task=a, issue="delay")
        self.assertIn(f"{b} · Cedar/first · links · available now · follow-up", x.display())
        x.values[sender.PREFIX + "finding/" + finding] = (key("prior use"), 1)
        self.assertIn(f"{b} · Cedar/first · links · requires a new decision · finding already used", x.display())

    def test_a_correction_does_not_replenish_the_pairs_start_budget(self):
        x = Snapshot([spec(ONE, 1)], limits=dict(rules.MAXIMUM, starts=1))
        initial = x.assigned()
        x.prior(initial)
        x.accepted(initial)
        x.entry("finish")
        x.entry("reopen", task=ONE, team="Ash", expectedBase=BASE, mainline="c"*40, tip="b"*40,
                trial=key("trial"), disposition="never-sent", failure="conflict")
        correction = x.assigned(round_="repair")
        doc = decode(x.desk.draft(MANAGER, x.grant, "start", item=correction["item"]))
        with self.assertRaisesRegex(Problem, "pair start limit"):
            rules.budget(x.proposal, list(x.desk._usage(x.grant).values()), doc)
        text = x.display()
        self.assertIn("correction · requires a new decision · pair start limit reached", text)
        self.assertIn("Ash 0/1 · Birch 1/1", text)

    def test_a_shared_limit_is_not_promised_twice_and_a_hold_stops_both(self):
        x = Snapshot([spec(ONE, 1), spec(TWO, 2)], limits=dict(rules.MAXIMUM, messages=1))
        x.assigned()
        x.assigned("Birch")
        text = x.display()
        self.assertIn("dispatchable in this fixture 1", text)
        self.assertIn("campaign message limit reached", text)
        x.decision("hold", item=key("please wait"))
        self.assertIn("holds 1", x.display())
        self.assertIn("dispatchable in this fixture 0", x.display())


if __name__ == "__main__":
    unittest.main()
