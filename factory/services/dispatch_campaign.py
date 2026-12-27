"""Independent campaign permissions. The production dispatcher does not import this module."""
from __future__ import annotations

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.refs import key
from factory.base.problem import Problem
from factory.rules import campaign_dispatch as rules
from factory.rules.pair_dispatch import canonical, decode, require
from factory.rules.campaigns import owner
from .dispatch_delivery import reconcile
from .dispatch_campaign_evidence import Evidence
from . import dispatch_permission as ordinary
from .campaigns import Campaigns
from .pair_dispatch import still_current

OPERATOR = itl.service("campaign-trial-operator")
PREFIX = "campaign/dispatch/v1/"


def permission_slot(campaign):
    return PREFIX + pairing.word(campaign, "campaign") + "/grant"


class Permissions:
    def __init__(self, dispatch):
        self.campaigns = Campaigns(dispatch.work)  # Requires the exact disposable Journal.
        require(dispatch.verifier.rehearsal and dispatch.programs is None,
                "campaign messaging requires the isolated rehearsal without client programs")
        self.d, self.work = dispatch, dispatch.work

    def prepare(self, campaign, objective, work, *, until, limits=None):
        """Return unsigned canonical bytes. The signer is held by the separate operator fixture."""
        view = self.campaigns.inspect(campaign)
        return self.prepare_at(view, dict(objective=objective, work=work, start=int(self.d.clock()),
                                          until=until, limits=rules.MAXIMUM if limits is None else limits))

    def cancellation(self, campaign, grant):
        return canonical(dict(format=rules.FORMAT, action="revoke", namespace=self.d.scope,
                              campaign=pairing.word(campaign), grant=grant))

    def commit(self, raw, signature):
        """Activate or revoke only the exact selection signed by the trial operator."""
        doc = self.d.verifier.verify(raw, signature)
        require(doc.get("format") == rules.FORMAT and doc.get("namespace") == self.d.scope,
                "not a permission for this campaign rehearsal")
        action = doc["action"]
        require(action in ("approve", "revoke"), "unknown permission action")
        campaign = doc["commission"]["campaign"] if action == "approve" else doc["campaign"]
        marker = permission_slot(campaign)
        ref = key([PREFIX, doc])
        if self.work.show(ref):
            return ref  # Never reselect an old permission on retry.
        if action == "approve":
            view = self.campaigns.inspect(campaign)
            cut, prior = view["snapshot"], view["head"]
            require(self.prepare_at(view, doc) == raw, "campaign or selection changed since signing")
            require(doc["start"] <= self.d.clock() < doc["until"], "campaign permission expired")
            value, generation = ref, doc["sequence"]-1
        else:
            # The exact grant and its generation fence this revocation. No
            # independent writer can change the authority being removed.
            cut = None
            prior, generation = self.work.value(marker)
            require(prior and raw == self.cancellation(campaign, prior), "revoke the exact current grant")
            value = None
        data = dict(campaign=campaign, action=action, document=self.d.vault.save(raw),
                    proof=self.d.vault.save(signature))
        self.work.apply(itl.record(ref, "CampaignPermission", 1, marker, data, actor=OPERATOR, inputs=[prior]),
                        itl.put(marker, value, generation), expect=cut, id=ref)
        return ref

    def prepare_at(self, view, doc):
        origin = ordinary.origin(self.d)[0]
        prior, generation = self.work.value(permission_slot(view["campaign"]))
        require(not prior, "revoke the existing campaign grant first")
        return canonical(rules.permission(view, origin, self.d.scope, generation+1, doc["objective"],
                                          doc["work"], doc["limits"], doc["start"], doc["until"]))

    def signed(self, ref):
        event = pairing.event(self.work, ref, "CampaignPermission")
        data = event["data"]
        grant = self.d.verifier.verify(self.d.vault.read(data["document"]), self.d.vault.read(data["proof"]))
        require(grant.get("format") == rules.FORMAT and grant["namespace"] == self.d.scope
                and event["actor"] == OPERATOR and grant["action"] == data["action"] == "approve"
                and data["campaign"] == grant["commission"]["campaign"]
                and ref == key([PREFIX, grant]) and event["inputs"] == [grant["membership"]],
                "invalid campaign approval")
        return grant

    def current(self, campaign, ref):
        return self._check(campaign, ref, self.signed(ref))

    def _check(self, campaign, ref, g):
        try:
            view = self.campaigns.inspect(campaign)
        except Problem as exc:
            if str(exc) in ("journal changed during inspection", "campaign history changed"):
                raise itl.Refused("headMoved", str(exc)) from None
            raise
        require(self.work.value(permission_slot(campaign)) == (ref, g["sequence"])
                and g["commission"] == rules.identity(view) and view["eligible"],
                "campaign permission revoked, stopped or ownership changed")
        self.check_time(g)
        origin, advisor, _ = ordinary.origin(self.d)
        still_current(origin, g["origin"])
        return g, view, advisor

    def check_time(self, grant):
        require(grant["start"] <= self.d.clock() < grant["until"], "campaign permission expired")


def batch_id(doc):
    return key([PREFIX, "message", doc])


def recipient_id(batch, owner):
    return key([PREFIX, batch, owner])


def exclusive(assignment):
    work = assignment["assignment"]
    campaign = work["campaign"]
    return [PREFIX + "once/" + key([campaign, *which]) for which in (
        ("task", work["task"], work["attempt"]), ("round", work["team"], work["round"]))]


class CampaignDispatch(Permissions):
    """Rebuild each decision from the operator grant and the current campaign records."""

    def __init__(self, dispatch):
        super().__init__(dispatch)
        self.evidence = Evidence(dispatch)

    def document(self, digest):
        return decode(self.d.vault.read(digest))

    def _current(self, grant):
        signed = self.signed(grant)
        return self._check(signed["commission"]["campaign"], grant, signed)

    def _authorize(self, view, actor, team):
        try:
            cut = self.campaigns.authorize(actor, view["campaign"], view["head"], view["generation"], team)
        except Problem:
            if self.work.ask({"status": {}})["head"] != view["snapshot"]:
                raise itl.Refused("headMoved", "membership changed during authorization") from None
            raise
        if cut != view["snapshot"]:
            raise itl.Refused("headMoved", "assignment snapshot changed")
        return cut

    def _exchange(self, actor, ref, kind, args, g, view, advisor):
        """Fixed coordination only. An exception never carries an answer or an assignment."""
        evidence = [g["membership"]]
        if kind == "parent":
            require(actor == advisor and not args, "only the enrolled advisor can forward this parent")
            target = dict(role="manager", seat="manager", owner=view["manager"])
            body = f"Parent {view['parent']} · objective {g['objective']} · frozen edition {view['frozen']}."
            cut = view["snapshot"]
        else:
            require(owner(actor) == view["manager"], "only the current campaign manager can report")
            target = dict(g["origin"], seat=g["origin"]["name"])
            if kind == "exception":
                require(set(args) == {"item", "reason"} and args["reason"] in ("scope", "authority", "decision", "uncertain"),
                        "name the affected item and one exception category")
                work, opened, _ = rules.assignment(view, args["item"], self.document)
                team = work["team"]
                evidence.append(opened)
                body = (f"Exception for {work['task']} · {args['reason']}. Leave this decision with the person. "
                        "No answer or permission is implied.")
            else:
                require(not args or set(args) == {"asof"}, "summary uses only the recorded history")
                at = args.get("asof", view["head"])
                ids = [e["id"] for e in view["history"]]
                require(at in ids and ids.index(at) >= ids.index(g["membership"]), "summary outside this permission")
                events = view["history"][:ids.index(at)+1]
                starts = sum(e.get("action") == "open" for e in events)
                settled = sum(e.get("action") == "settle" for e in events)
                args = dict(asof=at)
                if at not in evidence:
                    evidence.append(at)
                body = f"Summary at {at}. Items opened {starts}. Settled {settled}. Outstanding {starts-settled}."
                # The manager's authorization also checks all retained reservations.
                team = view["retained"][0]
            cut = self._authorize(view, actor, team)
        return rules.message(g, ref, actor, kind, args, [target], body, evidence=evidence), g, cut

    def _build(self, actor, grant, kind, args, *, delivery=None):
        g, view, advisor = self._current(grant)
        require(isinstance(kind, str) and kind in g["operations"], "operation outside this permission")
        if kind in rules.EXCHANGE:
            return self._exchange(actor, grant, kind, args, g, view, advisor)
        require(owner(actor) == view["manager"], "only the selected campaign manager can author this message")
        require("item" in args, "name the exact outstanding item")
        item = args["item"]
        work, opened, source = rules.assignment(view, item, self.document)
        team = work["team"]
        cut = self._authorize(view, actor, team)
        pair = rules.recipients(view, team)
        to = pair
        evidence = [opened]
        if kind == "start":
            require(set(args) == {"item"} and source is None and work["task"] in g["work"],
                    "start outside signed work")
            root = g["work"][work["task"]]
            require(work["phase"] == root["phase"], "phase outside signed work")
            body = f"Start this campaign round. {root['goal']} Quick tests only."
        elif kind == "question":
            require(set(args) == {"item", "seat", "question"}, "expected a question for one original seat")
            to = [m for m in pair if m["seat"] == args["seat"]]
            require(to, "question outside the assigned pair")
            body = "Information only. " + rules.question(work, args["seat"], args["question"])
            evidence.append(self.started(item, pair, grant))
        elif kind == "follow-up":
            require(set(args) == {"item"} and source, "a discovery requires a recorded finding")
            finding, fact = self.evidence.get(source, "finding")
            require(len(finding["inputs"]) == 1, "missing origin")
            earlier = self.manifest(finding["inputs"][0])
            original = earlier["assignment"]
            require(earlier["operation"] == "start" and earlier["grant"] == grant
                    and rules.scope(original) == rules.scope(view)
                    and fact["item"] == key(original) and all(fact[k] == v for k, v in original.items())
                    and owner(finding["actor"]) in {m["owner"] for m in earlier["recipients"]},
                    "discovery outside this campaign start")
            self.started(fact["item"], earlier["recipients"], grant)
            root = g["work"][original["task"]]
            require(work["task"] not in g["work"] and work["phase"] == root["phase"]
                    and fact["area"] in root["areas"] and fact["issue"] in ("missing", "mismatch"),
                    "doubtful discovery scope · leave for personal review")
            evidence.append(source)
            body = (f"Follow up the {fact['issue']} finding about {fact['area']} in {original['task']}. "
                    f"Evidence {source}. Stay within this task. Quick tests only.")
        elif kind == "revision":
            require(set(args) == {"item", "review"}, "give the rejected review")
            evidence.append(self.started(item, pair, grant))
            review = self.evidence.reviewed(work, args["review"], positive=False)
            evidence.append(args["review"])
            body = (f"Revise {review['revision']} against the recorded review {args['review']}. "
                     "Keep this assignment. Request fresh review.")
        elif kind == "close":
            after = args.get("after")
            require(set(args) == {"item", "after"} and isinstance(after, dict) and set(after) == {"local"},
                    "close requires after.local with the exact review")
            evidence.append(self.started(item, pair, grant))
            review = self.evidence.reviewed(work, after["local"], positive=True)
            evidence.append(after["local"])
            body = (f"Check private integration of {review['revision']}. Settle advice and close this campaign "
                    "round only. No canonical landing or new assignment.")
        else:
            raise Problem("unsupported campaign action")
        if kind == "close":
            closed = self.evidence.closed(item)
            if delivery:
                require(delivery not in closed, "member already closed")
                self.evidence.integrated(work, args["after"]["local"])
            else:
                require(any(m["owner"] not in closed for m in pair), "both members already closed")
        elif self.evidence.closed(item):
            raise Problem("round is closing")
        return rules.message(g, grant, actor, kind, args, to, body, work=work, evidence=evidence), g, cut

    @reconcile
    def draft(self, actor, grant, kind, **args):
        return canonical(self._build(actor, grant, kind, args)[0])

    def manifest(self, batch):
        event = pairing.event(self.work, batch, "CampaignDispatch")
        facts = event["data"]
        doc = self.document(facts["document"])
        require(batch == batch_id(doc) and event["actor"]["kind"] == "agent"
                and owner(event["actor"]) == doc["sender"] and facts["grant"] == doc["grant"]
                and facts["operation"] == doc["operation"] and event["inputs"] == sorted([doc["grant"], *doc["evidence"]]),
                "inconsistent campaign decision")
        return doc

    def started(self, item, pair, grant=None):
        batch = self.work.value(PREFIX + "start/" + item)[0]
        require(batch, "first deliver the assignment")
        doc = self.manifest(batch)
        require((grant is None or doc["grant"] == grant) and doc["operation"] in ("start", "follow-up")
                and doc["arguments"]["item"] == item
                and doc["recipients"] == pair, "different campaign start")
        for m in pair:
            delivery = recipient_id(batch, m["owner"])
            row = self.work.show(delivery)
            require(row and row["command"]["state"] == "completed", "both members must acknowledge the start")
            self._verify_receipt(delivery, row, m["owner"], doc)
        return batch

    @reconcile
    def issue(self, actor, raw):
        proposed = decode(raw)
        require(isinstance(proposed, dict) and isinstance(proposed.get("arguments"), dict)
                and {"grant", "operation", "sender"} <= proposed.keys(), "expected a campaign draft")
        batch = batch_id(proposed)
        require(owner(actor) == proposed.get("sender"), "different sender")
        if self.work.show(batch):
            require(canonical(self.manifest(batch)) == raw, "approval changed")
            return batch
        doc, g, cut = self._build(actor, proposed["grant"], proposed["operation"], proposed["arguments"])
        require(raw == canonical(doc), "campaign draft changed")
        grant = doc["grant"]
        earlier = [self.manifest(r["event"]["id"]) for r in self.work.events(kind="CampaignDispatch", grant=grant)]
        rules.budget(g, earlier, doc)
        campaign = g["commission"]["campaign"]
        digest = self.d.vault.save(raw)
        facts = dict(campaign=campaign, document=digest, grant=grant, operation=doc["operation"])
        changes = [itl.record(batch, "CampaignDispatch", 1, PREFIX + batch, facts,
                              actor=actor, inputs=[grant, *doc["evidence"]])]
        if doc["operation"] in ("start", "follow-up"):
            names = [*exclusive(doc), PREFIX + "start/" + doc["arguments"]["item"]]
            if doc["operation"] == "follow-up":
                names.append(PREFIX + "finding/" + doc["evidence"][-1])
            for name in names:
                require(not self.work.value(name)[0], "campaign assignment already issued")
                changes.append(itl.put(name, batch, 0))
        if doc["operation"] == "close":
            changes.append(itl.put(PREFIX + "close/" + doc["arguments"]["item"], batch, 0))
        for seat in doc["recipients"]:
            recipient = seat["owner"]
            self._available(recipient)
            delivery = recipient_id(batch, recipient)
            data = dict(campaign=campaign, batch=batch, owner=recipient, document=digest)
            changes.extend([itl.issue(delivery, "CampaignDelivery", 1, PREFIX + delivery, data, actor=actor,
                                      inputs=[batch], expect=0), itl.answer(delivery, "pending", states=["recorded"])])
        self.check_time(g)
        self.work.apply(*changes, expect=cut, id=batch)
        return batch

    def _available(self, recipient):
        for row in self.work.events(kind="CampaignDelivery", owner=recipient,
                                    command_state=["pending", "attempting", "accepted", "unknown", "read"]):
            earlier = self.manifest(row["event"]["data"]["batch"])
            if (earlier["operation"] == "close" and row["command"]["state"] in ("pending", "accepted")
                    and recipient in self.evidence.closed(earlier["arguments"]["item"])):
                continue
            raise Problem("check the earlier campaign receipt")

    def status(self, batch):
        """Read all recipient states at one journal cut, without making any new offer."""
        doc = self.manifest(batch)
        people = doc["recipients"]
        ids = [recipient_id(batch, seat["owner"]) for seat in people]
        rows = self.work.ask(*({"show": delivery} for delivery in ids))["answers"]
        for seat, delivery, row in zip(people, ids, rows, strict=True):
            self._verify_receipt(delivery, row, seat["owner"], doc)
        closed = self.evidence.closed(doc["arguments"]["item"]) if doc["operation"] == "close" else set()
        return [dict(name=seat["seat"], delivery=delivery, state=row["command"]["state"],
                     receipt=row["command"].get("answer"), closed=seat["owner"] in closed)
                for seat, delivery, row in zip(people, ids, rows, strict=True)]

    def _verify_receipt(self, delivery, row, recipient, doc):
        require(row and row["event"]["kind"] == "CampaignDelivery", "missing campaign delivery")
        event, command = row["event"], row["command"]
        data, author = event["data"], event["actor"]
        batch = batch_id(doc)
        require(event["id"] == delivery == recipient_id(batch, recipient)
                and event["inputs"] == [batch] and event["item"] == PREFIX + delivery
                and command["selected"] and command["generation"] == 1
                and data["batch"] == batch and data["owner"] == recipient
                and data["document"] == key(doc) and owner(author) == doc["sender"],
                "inconsistent campaign recipient")
        state = command["state"]
        if state == "pending":
            return
        result = "acknowledged" if state == "completed" else state
        require(result in ("attempting", "accepted", "unknown", "read", "acknowledged", "withdrawn"),
                "unrecognized campaign outcome")
        expected = recipient if state in ("read", "completed") else doc["sender"]
        receipt = key([PREFIX, delivery, result])
        note = pairing.event(self.work, receipt, "CampaignReceipt")
        require(command.get("answer") == receipt and note["inputs"] == [delivery]
                and note["data"] == dict(delivery=delivery, result=result)
                and owner(note["actor"]) == expected, "invalid campaign receipt")

    def _delivery(self, actor, delivery, *, sending):
        row = self.work.show(delivery)
        require(row and row["event"]["kind"] == "CampaignDelivery", "not a campaign delivery")
        event, command = row["event"], row["command"]
        data, author = event["data"], event["actor"]
        batch = data["batch"]
        doc = self.manifest(batch)
        require(any(s["owner"] == data["owner"] for s in doc["recipients"]), "not a selected recipient")
        self._verify_receipt(delivery, row, data["owner"], doc)
        require(actor == author if sending else owner(actor) == data["owner"], "different campaign session")
        rebuilt, g, cut = self._build(author, doc["grant"], doc["operation"], doc["arguments"],
                                      delivery=data["owner"])
        require(rebuilt == doc and g["commission"]["campaign"] == data["campaign"],
                "message or assignment changed")
        return doc, command["state"], g, cut

    def _transition(self, actor, delivery, prior, result, g, cut):
        receipt = key([PREFIX, delivery, result])
        record = itl.record(receipt, "CampaignReceipt", 1, PREFIX + delivery,
                            dict(delivery=delivery, result=result), actor=actor, inputs=[delivery])
        state = "completed" if result == "acknowledged" else result
        self.check_time(g)
        outcome = self.work.apply(record, itl.answer(delivery, state, receipt, states=[prior]),
                                  expect=cut, id=receipt)
        return not outcome["repeated"]

    @reconcile
    def offer(self, actor, delivery):
        """A returned ID represents a single handover to the invented transport."""
        _, state, g, cut = self._delivery(actor, delivery, sending=True)
        if state == "pending" and self._transition(actor, delivery, state, "attempting", g, cut):
            return delivery
        return None

    @reconcile
    def outcome(self, actor, delivery, result):
        require(result in ("accepted", "unknown"), "record acceptance or an unknown result")
        _, state, g, cut = self._delivery(actor, delivery, sending=True)
        if state == result or state in ("read", "completed"):
            return False
        require(state == "attempting", "no unresolved attempt")
        return self._transition(actor, delivery, state, result, g, cut)

    @reconcile
    def read(self, actor, delivery):
        doc, state, g, cut = self._delivery(actor, delivery, sending=False)
        if state in ("read", "completed"):
            return "Reread only. Do not repeat work.\n" + doc["text"]
        require(state in ("attempting", "accepted", "unknown"), "no current offer")
        if self._transition(actor, delivery, state, "read", g, cut):
            return doc["text"]
        return "Reread only. Do not repeat work.\n" + doc["text"]

    @reconcile
    def ack(self, actor, delivery):
        _, state, g, cut = self._delivery(actor, delivery, sending=False)
        if state == "completed":
            return False
        require(state == "read", "read the original delivery first")
        return self._transition(actor, delivery, state, "acknowledged", g, cut)
