"""Join the disposable CAM-02, CAM-03 and CAM-05 records to a CAM-04 attempt."""
from __future__ import annotations

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import full_sha, key
from factory.rules import campaign_dispatch as dispatch, campaign_receipts as rules
from factory.rules.campaigns import DISPATCHER, owner, require
from factory.services.campaign_queue import CampaignQueue, RECORDER
from factory.services.campaign_integration import Integration
from factory.services.campaigns import PREFIX
from factory.services import dispatch_campaign as sending

CONNECTION = "CampaignReceiptConnection"


def _slot(campaign):
    return PREFIX + pairing.word(campaign, "campaign") + "/receipts"


def _inputs(data):
    return sorted(data[name] for name in ("membership", "grant", "queue", "integration"))


def _connection(work, campaign):
    slot = _slot(campaign)
    ref, generation = work.value(slot)
    if (ref, generation) == (None, 0):
        return None
    row = ref and work.show(ref)
    require(row and generation == 1, "missing or replaced receipt connection")
    event = row["event"]
    data = event["data"]
    require(event["kind"] == CONNECTION and event["version"] == 1 and event["item"] == slot
            and event["actor"] == DISPATCHER and data["campaign"] == campaign
            and event["id"] == ref == key([CONNECTION, data]) and event["inputs"] == _inputs(data),
            "invalid receipt connection")
    return ref


def connected(work, campaign):
    """The original choice survives grant replacement, revocation and restart."""
    return bool(getattr(work, "real", False) and _connection(work, campaign))


def _source(row, kind, state):
    return dict(kind=kind, state=state, ref=row["event"]["id"], seq=row["seq"])


def _rounds(work, ticket, pair):
    """Find the exact private rounds even after the first member has closed."""
    members = {m["seat"]: m for m in pair}
    found = {}
    for row in work.events(kind="CampaignRound", campaign=ticket["campaign"]):
        e = row["event"]
        data = e["data"]
        if data["team"] != ticket["team"] or data["round"] != ticket["round"]:
            continue
        who = members.get(data["seat"])
        ref = data["member"]
        original = work.show(ref)
        require(who and original and original["event"]["kind"] == "PairAssigned"
                and who["owner"] == owner(e["actor"]) == owner(original["event"]["actor"])
                and e["id"] == key(["campaign-round", ref]) and ref in e["inputs"]
                and data["generation"] == ticket["generation"] and data["seat"] not in found
                and all(original["event"]["data"].get(k) == who[k]
                        for k in ("team", "seat", "role", "folder", "workspace"))
                and original["event"]["data"]["round"] == ticket["round"]
                and original["seq"] < row["seq"], "different campaign round")
        found[data["seat"]] = (original, row)
    return found


def _reports(work, member, who):
    result = []
    for row in work.events(kind="PairHandoff", member=member):
        event = row["event"]
        require(event["inputs"] == [member] and owner(event["actor"]) == who["owner"]
                and event["data"]["member"] == member, "different report owner")
        result.append(row)
    return result


def closures(work, ticket, pair):
    rounds = _rounds(work, ticket, pair)
    closed = {}
    for who in pair:
        if who["seat"] not in rounds:
            continue
        _, row = rounds[who["seat"]]
        member = row["event"]["data"]["member"]
        reports = _reports(work, member, who)
        if not reports or reports[-1]["event"]["data"]["state"] != "closed":
            continue
        last = reports[-1]
        require(last["seq"] > row["seq"] and last["event"]["id"] == key(["closed", member])
                and last["event"]["data"]["phase"] == ticket["round"]
                and work.value(pairing.active(who["seat"]))[0] != member, "unconfirmed member close")
        closed[who["owner"]] = _source(last, "round", "closed")
    return closed


def require_stopped(work, view, ticket):
    """A member could have joined after the withdrawal observation but before settlement."""
    pair = dispatch.recipients(view, ticket["team"])
    joined = _rounds(work, ticket, pair)
    if joined:
        closed = closures(work, ticket, pair)
        require(all(m["owner"] in closed for m in pair if m["seat"] in joined),
                "close every joined member before reconciling the attempt")
        return closed
    return {}


def require_closed(work, view, queue, team=None, task=None):
    """A replacement cannot erase the requirement to close a prior round."""
    for _, attempt in dispatch.attempts(queue):
        ticket = attempt["work"]
        if attempt["status"] == "retired" and (team is None or ticket["team"] == team or ticket["task"] == task):
            require_stopped(work, view, ticket)
        if (team is not None and ticket["team"] != team) or attempt["status"] not in ("on-branch", "superseded"):
            continue
        pair = dispatch.recipients(view, ticket["team"])
        require(set(closures(work, ticket, pair)) == {m["owner"] for m in pair},
                "close the previous campaign round first")


class CampaignReceipts:
    """No sending, signing, roster changes or branch writes. Read a batch or catch the queue up once."""
    def __init__(self, desk):
        self.desk, self.work = desk, desk.work

    def connect(self, actor, campaign):
        """Select recorded progress once, before the workshop assigns any work."""
        require(actor == DISPATCHER and self.work.real, "only the workshop dispatcher can connect receipts")
        if original := _connection(self.work, campaign):
            return original
        grant = self.work.value(sending.permission_slot(campaign))[0]
        require(grant, "no selected permission")
        signed, view, _ = self.desk.current(campaign, grant)
        queue = self.desk._selection(view)
        require(queue and queue["required"] and not queue["finished"]
                and len(view["outstanding"]) == 1 and not view["rounds"]
                and "released-queue-reservation" not in queue["summary"]["exceptions"]
                and not any(e["action"] == "assign" for e in queue["history"])
                and not any(r["event"]["data"]["operation"] in ("start", "follow-up")
                            for r in self.work.events(kind="CampaignDispatch", campaign=campaign)),
                "connect the commissioned queue before the first assignment")
        history = Integration(self.work, campaign).history()
        require(len(history) == 1 and history[0]["action"] == "start", "start private integration first")
        data = dict(campaign=campaign, membership=view["head"], grant=grant,
                    queue=queue["head"], integration=history[0]["id"])
        slot, ref = _slot(campaign), key([CONNECTION, data])
        self.desk.check_time(signed)
        self.work.apply(itl.record(ref, CONNECTION, 1, slot, data, actor=actor, inputs=_inputs(data)),
                        itl.put(slot, ref, 0), id=ref, expect=view["snapshot"])
        return ref

    def _start(self, ticket):
        batch = self.work.value(sending.PREFIX + "start/" + key(ticket))[0]
        require(batch, "missing recorded start")
        doc = self.desk.manifest(batch)
        require(doc["operation"] in ("start", "follow-up") and doc["assignment"] == ticket
                and doc["arguments"]["item"] == key(ticket), "wrong recorded assignment")
        return batch, doc

    def _deliveries(self, batch, doc, who):
        """Follow all withdrawn commands, including an unknown reply before a successful replacement."""
        recipient = who["owner"]
        original = sending.recipient_id(batch, recipient)
        latest, count = self.work.value(sending.PREFIX + "recipient/" + original)
        current, chain = latest or original, []
        while current:
            require(len(chain) <= count, "inconsistent delivery chain")
            row = self.work.show(current)
            self.desk._verify_receipt(current, row, recipient, doc)
            event, command = row["event"], row["command"]
            data = event["data"]
            require(data["campaign"] == doc["assignment"]["campaign"] and
                    (not chain or command["state"] == "withdrawn"), "missing prior withdrawal")
            part = [dict(_source(row, "delivery", "pending"), grant=data["grant"])]
            for receipt in self.work.events(kind="CampaignReceipt", delivery=current):
                note = receipt["event"]
                state = note["data"]["result"]
                by = recipient if state in ("read", "acknowledged") else doc["sender"]
                require(note["id"] == key([sending.PREFIX, current, state]) and note["inputs"] == [current]
                        and receipt["seq"] > row["seq"] and note["data"]["delivery"] == current
                        and (state == "withdrawn" and note["actor"] == DISPATCHER or owner(note["actor"]) == by),
                        "invalid campaign receipt source")
                part.append(_source(receipt, "delivery", state))
            expected = "acknowledged" if command["state"] == "completed" else command["state"]
            require(part[-1]["state"] == expected and (not chain or part[-1]["seq"] < chain[-1][0]["seq"]),
                    "recipient history differs from its selected command")
            chain.append(part)
            current = data.get("previous")
        require(chain[-1][0]["ref"] == original and len(chain) == count + 1, "incomplete recipient history")
        return [e for part in reversed(chain) for e in part]

    def _member(self, batch, doc, who, assignment):
        ticket = doc["assignment"]
        events = self._deliveries(batch, doc, who)
        member = None
        if assignment:
            original, joined = assignment
            member = original["event"]["id"]
            read = next((row["seq"] for row in events if row["state"] == "read"), None)
            for row, state in ((original, "assigned"), (joined, "joined")):
                fact = _source(row, "round", state)
                if read is None or row["seq"] <= read:
                    fact["rejected"] = "before-read"
                events.append(fact)
            for row in _reports(self.work, member, who):
                event = row["event"]
                data = event["data"]
                state = data["state"]
                require(row["seq"] > joined["seq"], "report before assignment")
                # An automatic sync reports the round name, even if it happens to equal the phase.
                explicit = event["id"] != key(["begun", member]) and data["phase"] == ticket["phase"]
                fact = _source(row, "activity" if explicit else "report", state)
                if read is None or row["seq"] <= read:
                    fact["rejected"] = "before-read"
                if state in ("handoff", "reviewed"):
                    fact.update(base=data.get("base"), revision=data.get("revision"))
                    if not (data.get("report") and explicit and data.get("base") == ticket["base"]
                            and data.get("revision") and data["revision"] != ticket["base"]):
                        fact["rejected"] = "wrong-final-report"
                    else:
                        full_sha(data["revision"])
                events.append(fact)
        transport = next(row for row in reversed(events) if row["kind"] == "delivery")
        return dict(seat=who["seat"], owner=who["owner"], role=who["role"], member=member,
                    delivery=transport["state"], read=transport["state"] in rules.READ,
                    acknowledged=transport["state"] == "acknowledged",
                    events=sorted(events, key=lambda r: r["seq"]))

    def _inspect(self, batch):
        doc = self.desk.manifest(batch)
        require(doc["operation"] in ("start", "follow-up"), "name the original campaign start")
        ticket = doc["assignment"]
        item, campaign = key(ticket), ticket["campaign"]
        require(connected(self.work, campaign), "workshop did not select recorded receipts")
        view = self.desk.campaigns.inspect(campaign)
        pair = dispatch.recipients(view, ticket["team"])
        require(self._start(ticket)[0] == batch and doc["recipients"] == pair, "different start or recipients")
        q = self.desk._queue(view)
        found = [(task, a) for task, a in dispatch.attempts(q) if a["work"] == dict(ticket, item=item)]
        require(len(found) == 1, "missing exact queue attempt")
        task, attempt = found[0]
        rounds = _rounds(self.work, ticket, pair)
        members = [self._member(batch, doc, m, rounds.get(m["seat"])) for m in pair]
        start = _source(self.work.show(batch), "dispatch", "scheduled")
        steps = rules.transitions(start, members)
        applied = [e for e in q["history"] if e.get("item") == item and e.get("observed")]
        closed = closures(self.work, ticket, pair)
        stops = rules.cessation(members, closed)
        withdrawn = applied and applied[-1]["action"] == "withdrawn"
        if (stops or withdrawn) and attempt["status"] not in ("on-branch", "superseded"):
            # A stop can arrive after a change of input or manager. Preserve
            # the committed prefix but never manufacture activity on the way out.
            count = sum(e["action"] != "withdrawn" for e in applied)
            # A later join cannot rewrite an already recorded stop. The
            # settlement checks such a join again on its own current cut.
            sources = applied[-1]["observed"] if withdrawn else [rules.position(start), *stops]
            steps = steps[:count] + [dict(action="withdrawn", status=None, sources=sources)]
        pending = rules.pending(attempt["work"], attempt["version"], steps, q["history"])
        result = dict(start=start, item=item, assignment=ticket, grant=doc["grant"], taskVersion=attempt["version"],
                      members=members, steps=steps, pending=pending, applied=applied,
                      closed=closed, status=attempt["status"], snapshot=view["snapshot"])
        if withdrawn and not stops:
            result["blocked"] = "joined after withdrawal, close the open round first"
        require(self.work.ask({"status": {}})["head"] == view["snapshot"], "journal changed while reading receipts")
        return result, view, q

    def inspect(self, batch):
        result, view, queue = self._inspect(batch)
        ticket, item = result["assignment"], result["item"]
        history = Integration(self.work, ticket["campaign"]).history()
        review = next((e for e in reversed(history) if e["action"] == "review" and e["item"] == item), None)
        result.update(review=None, acceptance=None)
        if review:
            row = self.work.show(review["id"])
            result["review"] = dict(_source(row, "review", "positive" if review["positive"] else "negative"),
                                    revision=review["revision"], current=False)
            try:
                self.reviewed(ticket, review["id"], positive=review["positive"], accepted=result["status"] == "on-branch")
                result["review"]["current"] = True
                if result["status"] == "on-branch":
                    ref = self.integrated(ticket, review["id"])
                    result["acceptance"] = dict(_source(self.work.show(ref), "integration", "on-branch"),
                                                receipt=queue["tasks"][ticket["task"]]["accepted"])
            except Problem as error:
                result["blocked"] = str(error)
        require(self.work.ask({"status": {}})["head"] == view["snapshot"], "changed during evidence inspection")
        return result

    def advance(self, actor, batch):
        """Derive all missing effects from one observed journal head. The next call observes the committed prefix."""
        result, view, _ = self._inspect(batch)
        ticket = result["assignment"]
        stopping = bool(result["steps"]) and result["steps"][-1]["action"] == "withdrawn"
        require(view["eligible"] and owner(actor) == view["manager"]
                and (stopping or dispatch.scope(view) == dispatch.scope(ticket)),
                "campaign held, paused or reassigned")
        if not result["pending"]:
            return []
        grant = self.work.value(sending.permission_slot(ticket["campaign"]))[0]
        require(grant, "no selected permission")
        doc = self.desk.manifest(batch)
        # Rebuild the original authorized operation, including the intake gate,
        # current task version, prerequisites and any correction reservation.
        if stopping:
            # The outgoing manager has no authority. A new authorized manager
            # can account for the old pair's stop but cannot offer the old work.
            signed, current, _ = self.desk.current(ticket["campaign"], grant)
            cut = self.desk._authorize(current, actor, ticket["team"])
        else:
            signed, cut = self.desk._recheck(actor, grant, doc, doc["recipients"][0]["owner"])
        require(cut == result["snapshot"], "different campaign cut")
        entries = [(RECORDER, step["action"], step["reason"],
                    {k: v for k, v in step.items() if k not in ("action", "reason")}) for step in result["pending"]]
        changes = CampaignQueue(self.work)._integration(ticket["campaign"], cut, entries)
        ids = [change["record"]["id"] for change in changes if "record" in change]
        self.desk.check_time(signed)
        self.work.apply(*changes, id=key(["receipt-steps", ids]), expect=cut)
        return ids

    def retract(self, actor, campaign, item):
        """Confirm an unsent assignment. A draft is not a start. Reconcile the reservation separately."""
        require(connected(self.work, campaign), "expected a connected campaign")
        grant = self.work.value(sending.permission_slot(campaign))[0]
        require(grant, "no selected permission")
        signed, view, _ = self.desk.current(campaign, grant)
        queue = self.desk._selection(view)
        match = next((a for _, a in dispatch.attempts(queue) if a["work"]["item"] == item), None)
        require(match, "no matching queue assignment")
        ticket = match["work"]
        cut = self.desk._authorize(view, actor, ticket["team"])
        names = [sending.PREFIX + "start/" + item, *sending.exclusive(dict(assignment=ticket))]
        require(all(self.work.value(name) == (None, 0) for name in names), "a start exists, use its receipts")
        assignment = next((e for e in queue["history"] if e["action"] == "assign"
                           and e["team"] == ticket["team"] and e["round"] == ticket["round"]
                           and e["membership"] == ticket["membership"]), None)
        require(assignment, "missing original queue assignment")
        for entry in queue["history"]:
            if entry["action"] == "withdrawn" and entry["item"] == item and entry.get("observed"):
                return entry["id"]
        require(match["status"] == "assigned", "expected an unstarted attempt")
        closed = require_stopped(self.work, view, ticket)
        # The journal cut covers both negative observations (no dispatch
        # marker and no open round) and these positive source positions.
        sources = [rules.position(_source(self.work.show(ref), "source", "recorded"))
                   for ref in (assignment["id"], grant)]
        sources.extend(rules.position(row) for row in closed.values())
        fields = dict(item=item, task=ticket["task"], taskVersion=match["version"],
                      observed=sorted(sources, key=lambda p: p["seq"]))
        reason = key(["campaign-unissued/v1", actor, cut, fields])
        changes = CampaignQueue(self.work)._integration(campaign, cut, [(RECORDER, "withdrawn", reason, fields)])
        identity = changes[0]["record"]["id"]
        self.desk.check_time(signed)
        self.work.apply(*changes, id=identity, expect=cut)
        return identity

    def closed(self, item):
        batch = self.work.value(sending.PREFIX + "start/" + item)[0]
        if not batch:
            return set()
        doc = self.desk.manifest(batch)
        require(key(doc["assignment"]) == item, "wrong original item")
        return set(closures(self.work, doc["assignment"], doc["recipients"]))

    def review_ticket(self, ref):
        record = pairing.event(self.work, ref, "CampaignIntegration")
        require(record["data"]["action"] == "review", "not a private review")
        name = record["data"]["campaign"]
        return self._review(name, ref)["work"]

    def _review(self, campaign, ref):
        history = Integration(self.work, campaign).history()
        entry = next((e for e in history if e["id"] == ref and e["action"] == "review"), None)
        require(entry, "no private review")
        return entry

    def last(self, item, kind):
        batch = self.work.value(sending.PREFIX + "start/" + item)[0]
        if not batch:
            return None
        name = self.desk.manifest(batch)["assignment"]["campaign"]
        rows = Integration(self.work, name).history()
        return next((e["id"] for e in reversed(rows) if e["action"] == kind and e.get("item") == item), None)

    def reviewed(self, ticket, ref, *, positive, accepted=False):
        item, campaign = key(ticket), ticket["campaign"]
        entry = self._review(campaign, ref)
        require(entry["work"] == dict(ticket, item=item) and entry["positive"] is positive
                and self.last(item, "review") == ref, "need the latest matching verdict")
        view = self.desk.campaigns.inspect(campaign)
        require(dispatch.scope(ticket) == dispatch.scope(view) and (accepted or entry["control"] == view["control"]),
                "stale private review scope")
        _, doc = self._start(ticket)
        pair = doc["recipients"]
        rounds = _rounds(self.work, ticket, pair)
        for who in pair:
            require(who["seat"] in rounds, "missing campaign member")
            member = rounds[who["seat"]][0]["event"]["id"]
            report = entry["reports"][who["role"]]
            state = "handoff" if who["role"] == "worker" else "reviewed"
            rows = _reports(self.work, member, who)
            latest = next((r for r in reversed(rows) if r["event"]["data"]["state"] == state), None)
            require(latest and latest["event"]["id"] == report["report"] and latest["seq"] == report["seq"]
                    and report["member"] == member and report["owner"] == who["owner"]
                    and report["revision"] == entry["revision"] and report["base"] == ticket["base"]
                    and report["phase"] == ticket["phase"], "private report superseded or missing")
        require(owner(entry["actor"]) == pair[1]["owner"], "different assigned reviewer")
        return entry

    def integrated(self, ticket, review):
        """Check the exact positive child, including a correction whose branch receipt names the new line."""
        campaign, item = ticket["campaign"], key(ticket)
        service = Integration(self.work, campaign)
        view = service.branch.inspect(campaign)
        require(view["eligible"] and view["branch"]["pinned"], "campaign or branch unavailable")
        _, _, expected = dispatch.accepted(view, self.desk._selection(view), item)
        verdict = self.reviewed(ticket, review, positive=True, accepted=True)
        history = service.history()
        accepted = rules.acceptance(history, view["branch"], expected, verdict)
        require(service.branch._in(expected["revision"], accepted["after"])
                and service.branch._in(accepted["after"], view["branch"]["head"]), "not on this private history")
        service._validate_members(history, {ticket["task"]: expected})
        require(self.work.ask({"status": {}})["head"] == view["snapshot"], "acceptance changed")
        return accepted["id"]
