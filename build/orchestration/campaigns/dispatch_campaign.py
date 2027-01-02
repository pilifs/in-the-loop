"""Independent campaign permissions. The production dispatcher does not import this module."""
from __future__ import annotations

from contextlib import ExitStack

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.refs import key
from factory.base.problem import Problem
from factory.rules import campaign_dispatch as rules
from factory.rules.pair_dispatch import EARLIER_WORK, PROCEDURE, QUICK_WORK, canonical, decode, require
from factory.rules.campaigns import DISPATCHER, owner
from factory.services.dispatch_delivery import reconcile
from factory.services.dispatch_campaign_evidence import Evidence
from factory.services import dispatch_permission as ordinary
from factory.services.campaigns import Campaigns, decision_lock
from factory.services.pair_dispatch import CONTROL, intake, still_current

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

    @reconcile
    def commit(self, raw, signature):
        """Activate or revoke only the exact selection signed by the trial operator."""
        doc = self.d.verifier.verify(raw, signature)
        require(doc.get("format") == rules.FORMAT and doc.get("namespace") == self.d.scope,
                "not a permission for this campaign rehearsal")
        action = doc["action"]
        require(action in ("approve", "revoke"), "unknown permission action")
        campaign = doc["commission"]["campaign"] if action == "approve" else doc["campaign"]
        marker = permission_slot(campaign)
        # The last return check and a delayed private pin hold this same lock
        # through their Git transaction. Neither a renewal nor a revocation can pass it.
        with ExitStack() as locks:
            if getattr(self.work, "real", False):
                try:
                    locks.enter_context(decision_lock(self.work, campaign))
                except Problem as exc:
                    if action == "revoke":
                        raise Problem(f"{exc}. Campaign decision lock unavailable. Retry the same signed revocation.") from exc
                    raise
            return self._commit(campaign, marker, doc, raw, signature)

    def _commit(self, campaign, marker, doc, raw, signature):
        ref = key([PREFIX, doc])
        if self.work.show(ref):
            return ref  # Never reselect an old permission on retry.
        action, changes = doc["action"], []
        if action == "approve":
            view = self._inspect(campaign)
            cut, prior = view["snapshot"], view["head"]
            require(self.prepare_at(view, doc) == raw, "campaign or selection changed since signing")
            require(doc["start"] <= self.d.clock() < doc["until"], "campaign permission expired")
            value, generation = ref, doc["sequence"]-1
        else:
            # Fence only the two selections. An unrelated campaign may be busy.
            cut = None
            prior, generation = self.work.value(marker)
            require(prior and raw == self.cancellation(campaign, prior), "revoke the exact current grant")
            changes = self.campaigns.pause_for_revocation(campaign, ref)
            value = None
        data = dict(campaign=campaign, action=action, document=self.d.vault.save(raw),
                    proof=self.d.vault.save(signature))
        if action == "approve":
            self.work.bind_dispatch(self.d)
            self.check_time(doc)
        self.work.apply(itl.record(ref, "CampaignPermission", 1, marker, data, actor=OPERATOR, inputs=[prior]),
                        itl.put(marker, value, generation), *changes, expect=cut, id=ref)
        return ref

    def prepare_at(self, view, doc):
        if gate := intake(self.d):
            gate.parent(view, terms=doc)
        origin = ordinary.origin(self.d)[0]
        prior, generation = self.work.value(permission_slot(view["campaign"]))
        require(not prior or self.signed(prior)["until"] <= self.d.clock(), "revoke the active campaign grant first")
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

    def _inspect(self, campaign):
        before = self.work.ask({"status": {}})["head"]
        try:
            return self.campaigns.inspect(campaign)
        except Problem as exc:
            if self.work.ask({"status": {}})["head"] != before:
                raise itl.Refused("headMoved", str(exc)) from None
            raise

    def _check(self, campaign, ref, g):
        view = self._inspect(campaign)
        advisor = self._validate(view, ref, g)
        return g, view, advisor

    def _validate(self, view, ref, g, *, execution=False):
        if gate := intake(self.d):
            gate.parent(view, terms=g)
        require(self.work.value(permission_slot(view["campaign"])) == (ref, g["sequence"]),
                "campaign permission revoked or replaced")
        require(not view["control"]["stopped"] and not view["control"]["paused"], "dispatch stopped or journal paused")
        require(view["state"] == "active" or execution and view["state"] == "consolidating", "campaign is " + view["state"])
        require(not view["holds"], "campaign on hold")
        require(g["commission"] == rules.identity(view) and (view["protected"] if execution else view["eligible"]),
                "campaign manager, ownership or protections changed")
        origin, advisor, _ = ordinary.origin(self.d)
        still_current(origin, g["origin"])
        self.check_time(g)
        return advisor

    def check_time(self, grant):
        require(grant["start"] <= self.d.clock() < grant["until"], "campaign permission expired")


def execution(work, view, *, returning=False, members=None, assignment=None):
    """Read the selected signature, never a cached permission. The caller fences the view until its effect."""
    ref, generation = work.value(permission_slot(view["campaign"]))
    if not returning and (ref, generation) == (None, 0):
        return None  # Standalone component exercise before any permission exists.
    require(ref, "no current campaign permission")
    reader = getattr(work, "campaign_dispatch", None)
    require(reader and reader.work is work, "missing campaign permission reader")
    desk = CampaignDispatch(reader)
    grant = desk.signed(ref)
    if assignment:
        task, phase = assignment
        named = grant["work"].get(task["task"])
        # A discovery has no signed task of its own yet. Dispatch must still
        # establish its source and area before the pair can take the work.
        require(named and named["phase"] == phase or not named and task["origin"],
                "assignment outside signed work")
    for name, receipt in (members or {}).items():
        if name in grant["work"]:
            require(grant["work"][name]["phase"] == receipt["phase"], "wrong phase for this permission")
        if name not in grant["work"] or generation > 1 and desk._proof(view["campaign"]) is desk.receipts:
            # A renewed grant cannot relabel work already done for a different goal.
            ticket = desk.receipts.review_ticket(receipt["review"])
            require(ticket["campaign"] == view["campaign"] and ticket["task"] == name
                    and ticket["phase"] == receipt["phase"], "different reviewed task")
            batch = desk.started(ticket["item"], rules.recipients(view, ticket["team"]))
            start = desk.manifest(batch)
            original = desk.signed(start["grant"])
            require(grant["objective"] == original["objective"]
                    and (grant["work"][name] == original["work"].get(name) if name in grant["work"]
                         else start["operation"] == "follow-up" and grant["work"] == original["work"]),
                    "accepted work outside renewed permission")
    desk._validate(view, ref, grant, execution=True)
    return ref


def batch_id(doc):
    return key([PREFIX, "message", doc])


def inputs(doc):
    return sorted({doc["grant"], *doc["evidence"]})


def recipient_id(batch, owner):
    return key([PREFIX, batch, owner])


def replacement(batch, recipient, prior, grant):
    return key([PREFIX, "retry", batch, recipient, prior, grant])


def exclusive(assignment):
    work = assignment["assignment"]
    campaign = work["campaign"]
    return [PREFIX + "once/" + key([campaign, *which]) for which in (
        ("task", work["task"], work["attempt"]), ("round", work["team"], work["round"]))]


class CampaignDispatch(Permissions):
    """Rebuild each decision from the operator grant and the current campaign records."""

    def __init__(self, dispatch):
        super().__init__(dispatch)
        from factory.services.campaign_receipts import CampaignReceipts
        self.receipts = CampaignReceipts(self)
        self.evidence = Evidence(dispatch)

    def _proof(self, campaign):
        from factory.services.campaign_receipts import connected
        return self.receipts if connected(self.work, campaign) else self.evidence

    def document(self, digest):
        return decode(self.d.vault.read(digest))

    def _current(self, grant):
        signed = self.signed(grant)
        return self._check(signed["commission"]["campaign"], grant, signed)

    def _queue(self, view):
        """Only a journal without a commissioned CAM-04 queue uses the document stand-in."""
        campaign = view["campaign"]
        ref, generation = self.work.value("campaign-queue/v1/" + campaign)
        if generation == 0 and ref is None:
            return None
        from factory.services.campaign_queue import CampaignQueue
        try:
            queue = CampaignQueue(self.work).inspect(campaign)
        except Problem as exc:
            if self.work.ask({"status": {}})["head"] != view["snapshot"]:
                raise itl.Refused("headMoved", str(exc)) from None
            raise
        if ref != queue["head"]:
            raise itl.Refused("headMoved", "queue selection changed")
        require(ref, "missing queue selection")
        return queue

    def _selection(self, view):
        queue = self._queue(view)
        if queue is not None and queue["membership"] != view["head"]:
            raise itl.Refused("headMoved", "queue and membership observed at different times")
        if queue is not None:
            require(queue["eligible"] and rules.scope(queue) == rules.scope(view) and queue["base"] == view["base"],
                    "different campaign queue")
        return queue

    def assignment(self, view, item, kind):
        queue = self._selection(view)
        proof = self._proof(view["campaign"])
        if queue and item not in view["outstanding"] and kind in ("close", "closed", "superseded"):
            work, opened, expected = rules.accepted(view, queue, item)
            ref = proof.integrated(work, expected["review"])
            if proof is self.evidence:
                _, receipt = self.evidence.get(ref, "local-acceptance", item)
                require(receipt == dict(expected, item=item), "queue and private acceptance differ")
            return work, opened, None
        work, opened, source = rules.assignment(view, item, self.document, queue=queue,
                                                asking=kind in ("exception", "question"))
        if queue and kind in ("start", "follow-up"):
            team = work["team"]
            if proof is self.receipts:
                from factory.services.campaign_receipts import require_closed
                require_closed(self.work, view, queue, team, work["task"])
                if not self.work.value(PREFIX + "start/" + item)[0]:
                    require(queue["tasks"][work["task"]]["held"]["status"] == "assigned",
                            "start before any delivery observation")
            else:
                owners = {m["owner"] for m in rules.recipients(view, team)}
                for _, previous in rules.attempts(queue):
                    if previous["status"] == "on-branch" and previous["work"]["team"] == team:
                        prior = previous["work"]["item"]
                        if self.work.value(PREFIX + "start/" + prior)[0]:
                            require(owners <= self.evidence.closed(prior), "close the previous campaign round first")
        if queue is not None and source and kind == "follow-up":
            _, finding = self.evidence.get(source, "finding")
            require(queue["tasks"][work["task"]]["origin"] == [finding["task"]], "different discovery origin")
        return work, opened, source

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
            if kind == "exception" and set(args) == {"task", "reason"}:
                decision, event = rules.pending(self._selection(view), args["task"], args["reason"])
                evidence.append(event)
                team = view["retained"][0]
                body = (f"Exception for {args['task']} · {args['reason']} · pending decision {decision}. "
                        "Leave this decision with the person. No answer or permission is implied.")
            elif kind == "exception":
                require(set(args) == {"item", "reason"} and args["reason"] in ("scope", "authority", "decision", "uncertain"),
                        "name the affected item and one exception category")
                work, opened, _ = self.assignment(view, args["item"], kind)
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
                queue = self._selection(view)
                if queue:
                    items = {a["work"]["item"] for _, a in rules.attempts(queue)}
                    events = [e for e in events if e.get("item") in items]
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

    def _dependency(self, view, grant, after, *, delivering):
        """Manager scheduling may narrow a start to an earlier private review."""
        require(isinstance(after, dict) and set(after) == {"local"}, "expected a private after.local condition")
        review = after["local"]
        proof = self._proof(view["campaign"])
        if proof is self.receipts:
            fact = proof.review_ticket(review)
        else:
            _, fact = proof.get(review, "review")
        require(rules.scope(fact) == rules.scope(view), "dependency outside the campaign")
        pair = rules.recipients(view, fact["team"])
        start = self.started(fact["item"], pair, grant)
        original = self.manifest(start)["assignment"]
        require(key(original) == fact["item"], "wrong prior assignment")
        if proof is self.receipts:
            proof.reviewed(original, review, positive=True, accepted=fact["item"] not in view["outstanding"])
        else:
            proof.reviewed(original, review, positive=True)
        if delivering:
            proof.integrated(original, review)
        return review

    def _build(self, actor, grant, kind, args, *, delivery=None, legacy=False):
        g, view, advisor = self._current(grant)
        require(isinstance(kind, str) and kind in g["operations"], "operation outside this permission")
        if kind in rules.EXCHANGE:
            return self._exchange(actor, grant, kind, args, g, view, advisor)
        require(owner(actor) == view["manager"], "only the selected campaign manager can author this message")
        require("item" in args, "name the exact outstanding item")
        item = args["item"]
        work, opened, source = self.assignment(view, item, kind)
        proof = self._proof(view["campaign"])
        team = work["team"]
        cut = self._authorize(view, actor, team)
        pair = rules.recipients(view, team)
        to = pair
        evidence = [opened]
        terms = EARLIER_WORK if legacy else QUICK_WORK
        if kind == "start":
            require(args.keys() <= {"item", "after"} and work["task"] in g["work"],
                    "start outside signed work")
            root = g["work"][work["task"]]
            require(work["phase"] == root["phase"], "phase outside signed work")
            body = f"Start this campaign round. {root['goal']} {terms}"
        elif kind == "question":
            if intake(self.d):
                from factory.rules.planning_dispatch import STATUS
                require(args.get("question") == STATUS, "only the fixed status question is in scope")
            args = dict(dict(occurrence=1), **args)
            require(set(args) == {"item", "seat", "question", "occurrence"}
                    and type(args["occurrence"]) is int and args["occurrence"] > 0,
                    "expected a question for one original seat and a positive occurrence")
            to = [m for m in pair if m["seat"] == args["seat"]]
            require(to, "question outside the assigned pair")
            body = "Information only. " + rules.question(work, args["seat"], args["question"])
            evidence.append(self.started(item, pair, grant))
        elif kind == "follow-up":
            require(args.keys() <= {"item", "after"} and source, "a discovery requires a recorded finding")
            finding, fact = self.evidence.get(source, "finding")
            require(len(finding["inputs"]) == 1, "missing origin")
            earlier = self.manifest(finding["inputs"][0])
            original = earlier["assignment"]
            require(earlier["operation"] == "start" and (earlier["grant"] == grant or
                    self._same_scope(earlier["grant"], grant))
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
                    f"Evidence {source}. Stay within this task. {terms}")
        elif kind == "revision":
            require(set(args) == {"item", "review"}, "give the rejected review")
            evidence.append(self.started(item, pair, grant))
            review = proof.reviewed(work, args["review"], positive=False)
            evidence.append(args["review"])
            body = (f"Revise {review['revision']} against the recorded review {args['review']}. "
                     "Keep this assignment. Request fresh review.")
        elif kind == "close":
            after = args.get("after")
            require(set(args) == {"item", "after"} and isinstance(after, dict) and set(after) == {"local"},
                    "close requires after.local with the exact review")
            evidence.append(self.started(item, pair, grant))
            if proof is self.receipts:
                require(item not in view["outstanding"], "waiting for private integration")
                review = proof.reviewed(work, after["local"], positive=True, accepted=True)
            else:
                review = proof.reviewed(work, after["local"], positive=True)
            evidence.append(after["local"])
            body = (f"Check private integration of {review['revision']}. Settle advice and close this campaign "
                    "round only. No canonical landing or new assignment.")
        else:
            raise Problem("unsupported campaign action")
        if kind == "close":
            closed = proof.closed(item)
            if delivery:
                require(delivery not in closed, "member already closed")
                if proof is self.evidence:
                    proof.integrated(work, args["after"]["local"])
            else:
                require(any(m["owner"] not in closed for m in pair), "both members already closed")
        elif proof.closed(item):
            raise Problem("round is closing")
        if kind in ("start", "follow-up") and "after" in args:
            review = self._dependency(view, grant, args["after"], delivering=delivery is not None)
            evidence.append(review)
            body += f" Depends on private acceptance of review {review}."
        message = rules.message(g, grant, actor, kind, args, to, body, work=work, evidence=evidence)
        if kind in ("start", "follow-up") and not legacy:
            message["procedure"] = PROCEDURE
        return message, g, cut

    @reconcile
    def draft(self, actor, grant, kind, **args):
        return canonical(self._build(actor, grant, kind, args)[0])

    def manifest(self, batch):
        return self._decision(batch, pairing.event(self.work, batch, "CampaignDispatch"))

    def _decision(self, batch, event):
        facts = event["data"]
        doc = self.document(facts["document"])
        require(batch == batch_id(doc) and event["actor"]["kind"] == "agent"
                and owner(event["actor"]) == doc["sender"] and facts["grant"] == doc["grant"]
                and facts["operation"] == doc["operation"] and event["inputs"] == inputs(doc),
                "inconsistent campaign decision")
        return doc

    def _same_scope(self, earlier, current):
        before, after = self.signed(earlier), self.signed(current)
        # Only a freshly validated current grant can resume after a stop.
        # Compare identity here, leaving its independently verified stop
        # generation intact in _check and the final journal head comparison.
        prior = dict(before["commission"], control=after["commission"]["control"])
        return (prior == after["commission"] and
                all(before[field] == after[field] for field in ("origin", "objective", "work")))

    def started(self, item, pair, grant=None):
        batch = self.work.value(PREFIX + "start/" + item)[0]
        require(batch, "first deliver the assignment")
        doc = self.manifest(batch)
        require((grant is None or doc["grant"] == grant or self._same_scope(doc["grant"], grant)) and doc["operation"] in ("start", "follow-up")
                and doc["arguments"]["item"] == item
                and doc["recipients"] == pair, "different campaign start")
        for m in pair:
            delivery = self.latest(batch, m["owner"])
            row = self.work.show(delivery)
            require(row and row["command"]["state"] in ("read", "completed"), "both members must read the start")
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
        earlier = list(self._usage(grant).values())
        rules.budget(g, earlier, doc)
        campaign = g["commission"]["campaign"]
        digest = self.d.vault.save(raw)
        facts = dict(campaign=campaign, document=digest, grant=grant, operation=doc["operation"])
        decision = itl.record(batch, "CampaignDispatch", 1, PREFIX + batch, facts, actor=actor, inputs=inputs(doc))
        self._decision(batch, decision["record"])
        changes = [decision]
        if doc["operation"] == "parent" and intake(self.d):
            changes.append(itl.put(PREFIX + "contact/" + campaign, batch, 0))
        if doc["operation"] in ("start", "follow-up"):
            names = [*exclusive(doc), PREFIX + "start/" + doc["arguments"]["item"]]
            if doc["operation"] == "follow-up":
                names.append(PREFIX + "finding/" + doc["evidence"][1])
            for name in names:
                require(not self.work.value(name)[0], "campaign assignment already issued")
                changes.append(itl.put(name, batch, 0))
        if doc["operation"] == "close":
            args = doc["arguments"]
            changes.append(itl.put(PREFIX + "close/" + args["item"] + "/" + args["after"]["local"], batch, 0))
        for seat in doc["recipients"]:
            recipient = seat["owner"]
            self._available(recipient, doc)
            delivery = recipient_id(batch, recipient)
            data = dict(campaign=campaign, batch=batch, owner=recipient, document=digest, grant=grant)
            changes.extend([itl.issue(delivery, "CampaignDelivery", 1, PREFIX + delivery, data, actor=actor,
                                      inputs=[batch], expect=0), itl.answer(delivery, "pending", states=["recorded"])])
        self.check_time(g)
        self.work.apply(*changes, expect=cut, id=batch)
        return batch

    def _available(self, recipient, doc):
        # Reports share an advisor. Their own budget bounds them, and no
        # report gives the recipient an assignment or answers a question.
        if doc["operation"] in rules.EXCHANGE:
            return
        for row in self.work.events(kind="CampaignDelivery", owner=recipient,
                                    command_state=["pending", "attempting", "accepted", "unknown"]):
            earlier = self.manifest(row["event"]["data"]["batch"])
            if earlier["operation"] in rules.EXCHANGE:
                continue
            if earlier["operation"] == "close":
                args = earlier["arguments"]
                item = args["item"]
                proof = self._proof(earlier["assignment"]["campaign"])
                current = proof.last(item, "review")
                if recipient in proof.closed(item) or (current and current != args["after"]["local"]):
                    continue  # That member can no longer act on this close.
            raise Problem("check the earlier campaign receipt")

    @reconcile
    def status(self, batch):
        """Read all recipient states at one journal cut, without making any new offer."""
        doc = self.manifest(batch)
        people = doc["recipients"]
        originals = [recipient_id(batch, seat["owner"]) for seat in people]
        selected = self.work.ask(*({"value": PREFIX + "recipient/" + ref} for ref in originals))
        ids = [r["value"] or ref for r, ref in zip(selected["answers"], originals, strict=True)]
        closed = (self._proof(doc["assignment"]["campaign"]).closed(doc["arguments"]["item"])
                  if doc["operation"] == "close" else set())
        snapshot = self.work.ask(*({"show": delivery} for delivery in ids))
        if snapshot["head"] != selected["head"]:
            raise itl.Refused("headMoved", "recipient state changed during inspection")
        rows = snapshot["answers"]
        for seat, delivery, row in zip(people, ids, rows, strict=True):
            self._verify_receipt(delivery, row, seat["owner"], doc)
        return [dict(name=seat["seat"], delivery=delivery, state=row["command"]["state"],
                     receipt=row["command"].get("answer"), closed=seat["owner"] in closed)
                for seat, delivery, row in zip(people, ids, rows, strict=True)]

    def _verify_receipt(self, delivery, row, recipient, doc):
        require(row and row["event"]["kind"] == "CampaignDelivery", "missing campaign delivery")
        event, command = row["event"], row["command"]
        data, author = event["data"], event["actor"]
        batch = batch_id(doc)
        if "previous" in data:
            expected_id = replacement(batch, recipient, data["previous"], data["grant"])
            inputs = sorted([batch, data["grant"], data["previous"]])
        else:
            require(data["grant"] == doc["grant"], "different original permission")
            expected_id, inputs = recipient_id(batch, recipient), [batch]
        require(event["id"] == delivery == expected_id
                and event["inputs"] == inputs and event["item"] == PREFIX + delivery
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
        if state == "completed":
            self._read_receipt(delivery, recipient)
        expected = recipient if state in ("read", "completed") else doc["sender"]
        receipt = key([PREFIX, delivery, result])
        note = pairing.event(self.work, receipt, "CampaignReceipt")
        require(command.get("answer") == receipt and note["inputs"] == [delivery]
                and note["data"] == dict(delivery=delivery, result=result)
                and ((result == "withdrawn" and note["actor"] == DISPATCHER) or owner(note["actor"]) == expected),
                "invalid campaign receipt")

    def latest(self, batch, recipient):
        original = recipient_id(batch, recipient)
        current, _ = self.work.value(PREFIX + "recipient/" + original)
        return current or original

    def _usage(self, grant):
        # If a fresh grant covers a recovery, the same assignment can have
        # multiple recipients or attempts. Charge it only once in that grant.
        batches = {r["event"]["id"] for r in self.work.events(kind="CampaignDispatch", grant=grant)}
        batches.update(r["event"]["data"]["batch"]
                       for r in self.work.events(kind="CampaignDelivery", grant=grant))
        return {b: self.manifest(b) for b in batches}

    def _ticket(self, delivery):
        row = self.work.show(delivery)
        require(row and row["event"]["kind"] == "CampaignDelivery", "not a campaign delivery")
        event = row["event"]
        data = event["data"]
        batch = data["batch"]
        doc = self.manifest(batch)
        require(any(s["owner"] == data["owner"] for s in doc["recipients"]), "not a selected recipient")
        self._verify_receipt(delivery, row, data["owner"], doc)
        require(self.latest(batch, data["owner"]) == delivery, "delivery replaced")
        return row, doc

    def _delivery(self, actor, delivery, *, sending):
        row, doc = self._ticket(delivery)
        data, author = row["event"]["data"], row["event"]["actor"]
        require(actor == author if sending else owner(actor) == data["owner"], "different campaign session")
        state = row["command"]["state"]
        if not sending and state in ("read", "completed"):
            # This cannot authorize a new action. Preserve an earlier read
            # for its exact recipient even if the manager or permission ended.
            self._read_receipt(delivery, data["owner"])
            cut = self.work.ask({"status": {}}, {"value": CONTROL})
            status, stop = cut["answers"]
            require(not stop["value"] and not status["paused"], "dispatch stopped or journal paused")
            return doc, state, None, cut["head"]
        g, cut = self._recheck(author, data["grant"], doc, data["owner"])
        require(g["commission"]["campaign"] == data["campaign"], "wrong campaign")
        return doc, state, g, cut

    def _recheck(self, actor, grant, doc, recipient):
        rebuilt, g, cut = self._build(actor, grant, doc["operation"], doc["arguments"], delivery=recipient,
                                      legacy="procedure" not in doc)
        require(dict(rebuilt, grant=doc["grant"]) == doc, "message or assignment changed")
        if grant != doc["grant"]:
            require(self._same_scope(doc["grant"], grant),
                    "different scope for recovery")
        return g, cut

    def _read_receipt(self, delivery, recipient):
        ref = key([PREFIX, delivery, "read"])
        note = pairing.event(self.work, ref, "CampaignReceipt")
        require(note["inputs"] == [delivery] and owner(note["actor"]) == recipient
                and note["data"] == dict(delivery=delivery, result="read"), "no verified previous read")

    @reconcile
    def withdraw(self, actor, delivery):
        """Contain an unread attempt. A concurrent first read defeats the withdrawal."""
        row, doc = self._ticket(delivery)
        data = row["event"]["data"]
        view = self._inspect(data["campaign"])
        if actor == DISPATCHER:
            require(not view["control"]["paused"], "journal paused")
            cut = view["snapshot"]
        else:
            require(actor == row["event"]["actor"], "only the original sender or fixture dispatcher")
            if doc["operation"] == "parent":
                require(ordinary.origin(self.d)[1] == actor, "advisor changed")
                cut = view["snapshot"]
            else:
                require(view["retained"], "no retained team")
                team = (doc["assignment"] or {}).get("team", view["retained"][0])
                cut = self._authorize(view, actor, team)
        state = row["command"]["state"]
        if state in ("read", "completed", "withdrawn"):
            return state
        self._transition(actor, delivery, state, "withdrawn", None, cut)
        return "withdrawn"

    @reconcile
    def retry(self, actor, delivery, grant):
        """Explicitly replace a withdrawn command. Never reuse a notice or change the audience."""
        row = self.work.show(delivery)
        require(row and row["event"]["kind"] == "CampaignDelivery", "not a campaign delivery")
        data = row["event"]["data"]
        require(actor == row["event"]["actor"] and row["command"]["state"] == "withdrawn",
                "withdraw the exact unread delivery first")
        batch, recipient = data["batch"], data["owner"]
        ref = replacement(batch, recipient, delivery, grant)
        if self.work.show(ref):
            return ref
        _, doc = self._ticket(delivery)
        g, cut = self._recheck(actor, grant, doc, recipient)
        earlier = self._usage(grant)
        if batch not in earlier:
            rules.budget(g, list(earlier.values()), doc)
        self._available(recipient, doc)
        original = recipient_id(batch, recipient)
        marker = PREFIX + "recipient/" + original
        prior, generation = self.work.value(marker)
        require((prior or original) == delivery, "another recipient attempt was selected")
        issue = itl.issue(ref, "CampaignDelivery", 1, PREFIX + ref, dict(data, grant=grant, previous=delivery),
                          actor=actor, inputs=[batch, grant, delivery], expect=0)
        self.check_time(g)
        self.work.apply(itl.check(command=delivery, state=["withdrawn"]), itl.put(marker, ref, generation),
                        issue, itl.answer(ref, "pending", states=["recorded"]), expect=cut, id=ref)
        return ref

    def inbox(self, actor):
        """List collectible notices for this owner without creating an offer."""
        found = []
        for row in self.work.events(kind="CampaignDelivery", owner=owner(actor),
                                    command_state=["attempting", "unknown", "accepted", "read"]):
            delivery = row["event"]["id"]
            try:
                self._delivery(actor, delivery, sending=False)
            except Problem:
                continue  # A stale assignment is still visible in the sender's status.
            found.append(delivery)
        return found

    def _transition(self, actor, delivery, prior, result, g, cut):
        receipt = key([PREFIX, delivery, result])
        record = itl.record(receipt, "CampaignReceipt", 1, PREFIX + delivery,
                            dict(delivery=delivery, result=result), actor=actor, inputs=[delivery])
        state = "completed" if result == "acknowledged" else result
        if g is not None:
            self.check_time(g)
        else:
            require(result in ("withdrawn", "acknowledged"), "new effects need an active grant")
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

    def _reread(self, delivery, state, cut):
        """A verified prior reader may continue the exact work across a signed renewal."""
        row, doc = self._ticket(delivery)
        event = row["event"]
        data = event["data"]
        try:
            selected, _ = self.work.value(permission_slot(data["campaign"]))
            require(selected, "campaign permission revoked")
            grant, head = self._recheck(event["actor"], selected, doc, data["owner"])
            require(grant["commission"]["campaign"] == data["campaign"], "wrong campaign")
            current = self.work.ask({"show": delivery})
            if current["head"] != head or current["answers"][0]["command"]["state"] != state:
                raise itl.Refused("stateMoved", "read status changed")
            self.check_time(grant)
        except Problem as exc:
            if self.work.ask({"status": {}})["head"] != cut:
                raise itl.Refused("headMoved", "permission changed during reread") from None
            return (f"Reread only. This instruction no longer applies ({exc}). Start nothing from it. "
                    "For work in progress, pause at a safe point and ask the person.")
        if state == "read":
            return "Earlier read unconfirmed. Check what is already done, then continue only unfinished work."
        return ("Already acknowledged. This is a reread. Check what is already done before continuing. "
                "Do not repeat completed work.")

    @reconcile
    def read(self, actor, delivery):
        doc, state, g, cut = self._delivery(actor, delivery, sending=False)
        if state in ("read", "completed"):
            return self._reread(delivery, state, cut) + "\n" + doc["text"]
        require(state in ("attempting", "accepted", "unknown"), "no current offer")
        if self._transition(actor, delivery, state, "read", g, cut):
            return doc["text"]
        raise itl.Refused("stateMoved", "first read already recorded")

    @reconcile
    def ack(self, actor, delivery):
        _, state, g, cut = self._delivery(actor, delivery, sending=False)
        if state == "completed":
            return False
        require(state == "read", "read the original delivery first")
        return self._transition(actor, delivery, state, "acknowledged", g, cut)
