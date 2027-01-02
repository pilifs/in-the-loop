"""Only a new, durable attempt may offer a notice. Retrieval verifies the signed bytes again."""
from __future__ import annotations

from contextlib import ExitStack
from dataclasses import dataclass
from functools import partial, wraps
import os
import time

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules.pair_dispatch import identity, instructions, require, verify_selection
from factory.services.dispatch_clients import NotStarted
from factory.services import dispatch_line as line, dispatch_history as history, dispatch_standing as standing
from factory.rules.pair_dispatch import landed
from factory.rules import blanket as blanket_rules
from factory.services import dispatch_blanket as blanket, dispatch_blanket_limits as window_limits
from factory.services import dispatch_close as closing
from factory.services.pair_dispatch import CONTROL, event, guards, intake, recipient_moving, roster, slot, still_current

SERVICE = itl.service("dispatch-notices")
AWAITING_DELIVERY = {"pending", "attempting"}
STATES = AWAITING_DELIVERY | {"offered", "accepted", "unknown", "read", "completed"}


def recipient_actor():
    from factory.base import person
    actor = person.actor()
    if actor.get("client") == "codex":
        # Pairs normally groups a child with its parent. A message is narrower.
        require(os.environ.get("CODEX_THREAD_ID") == actor["id"], "use the registered root conversation")
    return actor


def reconcile(operation, *, reader=False):
    """Retry only refused journal transitions. Never repeat a transport call."""
    @wraps(operation)
    def run(self, *args, **kwargs):
        with ExitStack() as retry:
            coordinate = reader and not kwargs.get("acknowledge")
            for n in range(5):
                try:
                    return operation(self, *args, **kwargs)
                except itl.Refused as exc:
                    if n == 4 or exc.reason not in ("stateMoved", "generationMoved", "headMoved"):
                        raise
                    if coordinate and exc.reason == "headMoved":
                        # The first read can itself be the offer. Keep the head
                        # check and start again with a fresh ticket inside the lock.
                        from factory.services.dispatch_recipient import retrying
                        retry.enter_context(retrying(self.d))
                        coordinate = False
    return run


def previous_reader(work, delivery, seat):
    # A common first instruction is to close the round. Only a session that
    # actually read this delivery may continue with it across the boundary.
    read = pairing.event(work, key(["receipt", delivery, "read"]), "DispatchReceipt")
    caller = read["actor"]
    owner = "pairs/session/" + seat["owner"]
    require(read["data"] == dict(delivery=delivery, result="read") and read["inputs"] == [delivery]
            and pairing.session(caller) == owner, "invalid reader receipt")
    snapshot = work.ask({"status": {}}, {"value": CONTROL},
                        {"value": "pairs/owner/" + seat["name"]}, {"value": owner})
    status, control, forward, reverse = snapshot["answers"]
    require(not status["paused"] and not control["value"] and forward["value"] == owner
            and reverse["value"] == seat["name"], "reader is no longer the owner")
    return caller, snapshot


@dataclass(frozen=True)
class Notice:
    name: str
    route: str
    delivery: str

    @property
    def line(self):
        return f"A Pairs message is waiting. Delivery {self.delivery}."


@dataclass
class Ticket:
    batch: str
    document: dict
    seat: dict
    caller: dict
    snapshot: dict
    state: str
    checks: tuple = ()
    revisions: tuple = ()
    answer: str | None = None
    receipt_only: bool = False

    @property
    def delivery(self):
        return self.seat["delivery"]


class Deliveries:
    def __init__(self, dispatch):
        self.d = dispatch
        self.work = dispatch.work

    def manifest(self, batch):
        row = self.work.show(identity(batch))
        require(row and row["event"]["kind"] in ("DispatchApproval", "DispatchChatApproval", history.APPROVAL,
                                                blanket_rules.APPROVAL, "DispatchQueueApproval"),
                "unknown DispatchApproval record")
        approval = row["event"]
        data = approval["data"]
        expected = "rehearsal" if self.d.verifier.rehearsal else "terminal"
        require(data["channel"] == expected and batch == key(["approval", data["draft"], data["manifest"]]),
                "approval mismatch")
        payload, proof = (self.d.vault.read(data[k]) for k in ("manifest", "proof"))
        if approval["kind"] == "DispatchQueueApproval":
            from factory.services.queue_authority import verify_assignment
            manifest = verify_assignment(self.d, payload, proof, data["selection"])
        elif approval["kind"] == blanket_rules.APPROVAL:
            manifest = blanket.verify_message(self.d, payload, proof, data["grant"])
        elif approval["kind"] == history.APPROVAL:
            manifest = standing.verify(self.d, payload, proof, data["grant"])
        elif proof.startswith(b"{"):
            from factory.services.dispatch_groups import verify
            manifest = verify(self.d, payload, proof)
        else:
            manifest = self.d.verifier.verify(payload, proof)
        require(("blanket" in manifest) == (approval["kind"] == blanket_rules.APPROVAL), "wrong blanket route")
        require(("selection" in manifest) == (approval["kind"] == "DispatchQueueApproval"), "wrong selection route")
        require(("standing" in manifest) == (approval["kind"] == history.APPROVAL), "wrong standing route")
        require(("chat" in manifest) == (approval["kind"] == "DispatchChatApproval"), "wrong approval route")
        require(manifest["draft"] == data["draft"], "wrong draft")
        require(manifest["scope"] == self.d.scope, "message from another activation, ask for a new draft")
        proposal = self.d.proposal(data["draft"])
        if "standing" in manifest or "blanket" in manifest or "selection" in manifest:
            origin = proposal["origin"]
            require(manifest["author"] == origin["name"] and
                    pairing.session(approval["actor"]) == "pairs/session/" + origin["owner"],
                    "approval names a different scheduler")
        verify_selection(proposal, manifest)
        return manifest

    def ticket(self, delivery, actor=None, *, recording=False):
        """Check the actual caller and selected command, never the destination given in a notice."""
        row = self.work.show(identity(delivery))
        require(row and row["event"]["kind"] == "DispatchDelivery", "unknown delivery")
        data = row["event"]["data"]
        batch = data["batch"]
        m = self.manifest(batch)
        seat = next((s for s in m["recipients"] if s["delivery"] == delivery), None)
        require(seat and data == dict(batch=batch, owner=seat["owner"], manifest=key(m), route=seat["route"])
                and row["event"]["item"] == "dispatch/" + delivery, "not an approved delivery")
        command = row.get("command", {})
        require(command.get("state") != "withdrawn", "section withdrawn")
        require(command.get("state") in STATES and command["selected"] and command["generation"] == 1,
                "delivery is no longer selected")
        if command["state"] in ("read", "completed"):
            caller, snapshot = previous_reader(self.work, delivery, seat)
        else:
            entries, snapshot = roster(self.work, [seat["name"]])
            current, _, caller = entries[0]
            if actor == caller and current["owner"] == seat["owner"] and closing.retired(self.work, m, seat):
                raise Problem("This round is already closed. Nothing to do.")
            if "standing" in m and actor == caller and current["owner"] == seat["owner"]:
                require(current["assignment"] == seat["assignment"], standing.LAPSED)
            still_current(current, seat)
        require(actor is None or actor == caller, "only the intended session may collect this message")
        require(self.work.value(slot(m["draft"])) == (batch, 2), "delivery cancelled or superseded")
        self.d.expiry(m["expires"])
        if (recording and actor is None and command["state"] == "attempting"
                and seat["route"] in ("queue", "relay")
                and any(seat in people for people, _, _ in closing.sections(m, member=seat["name"]))):
            # A client may already have seen the notice. Pin its outcome to
            # this attempt even if the pair has since finished independently.
            return Ticket(batch, m, seat, caller, snapshot, "attempting", receipt_only=True)
        checks = []
        gate = intake(self.d)
        if gate and command["state"] not in ("read", "completed"):
            # Allow the transport to record an outcome even if work stopped
            # after its attempt. This path cannot collect or offer the message.
            if recording and actor is None and command["state"] == "attempting" and seat["route"] in ("relay", "queue"):
                return Ticket(batch, m, seat, caller, snapshot, "attempting", receipt_only=True)
            checks.extend(gate.delivery(self.d.proposal(m["draft"]), m, batch, seat,
                                        "read" if actor else "offer"))
        pending = command["state"] in AWAITING_DELIVERY
        if "chat" in m and pending:
            from factory.services.dispatch_permission import active
            checks.extend(active(self.d, m["chat"])[1])
        if "standing" in m:
            checks.extend(standing.gate(self.d, m, batch, seat, command["state"], collecting=actor is not None))
        revisions, extra = line.gate(self.d, m, seat, pending)
        if "blanket" in m:
            index, _ = line.section_for(m, seat["name"])
            part = m["group"]["checked"]["sections"][index - 1]
            if part["category"] == "close" and part["revision"] not in revisions:
                revisions = [*revisions, part["revision"]]
                line.check(self.d, revisions)
        first_read = (actor is not None and command["state"] not in ("read", "completed")
                      and m.get("group", {}).get("unattended"))
        if "blanket" in m and (first_read or (pending and (command["state"] == "pending" or actor is None))):
            checks.extend(blanket.gate(self.d, m, batch, seat))
        if command["state"] not in ("read", "completed") and (pending or actor is not None):
            checks.extend(closing.gate(self.d, m, batch, seat["name"]))
        self.d.expiry(m["expires"])
        if "chat" in m and pending:
            require(self.d.clock() < m["chat"]["until"], "chat permission expired")
        return Ticket(batch, m, seat, caller, snapshot, command["state"], tuple(checks + extra), tuple(revisions),
                      command.get("answer"))

    def stop(self, *, stopped=True):
        if not self.d.verifier.rehearsal:
            from factory.services.dispatch_signing import terminal
            terminal()
        state, generation = self.work.value(CONTROL)
        if bool(state) != stopped:
            self.work.apply(itl.put(CONTROL, True if stopped else None, generation))

    def transition(self, ticket, result, actor, *, destination=None):
        ident = ticket.delivery
        require(not ticket.receipt_only or result in ("accepted", "unknown"),
                "a transport receipt cannot offer or collect a message")
        receipt = key(["receipt", ident, result])
        state = "completed" if result == "acknowledged" else result
        changes = [*guards(ticket.snapshot), *ticket.checks, itl.check(name=slot(ticket.document["draft"]), generation=2),
                   itl.check(item="dispatch/" + ident, generation=1),
                   itl.check(command=ident, state=[ticket.state])]
        if result in ("read", "attempting", "offered") and (gate := intake(self.d)):
            doc = self.d.proposal(ticket.document["draft"])
            changes.extend(gate.delivery(doc, ticket.document, ticket.batch, ticket.seat,
                                         "read" if result == "read" else "offer"))
        if result == "attempting":
            name = "dispatch/attempt/" + ident
            prior, generation = self.work.value(name)
            if prior is not None and self.work.show(ident)["command"]["state"] != ticket.state:
                # Another courier claimed it after ticket(). Recheck the command and
                # permissions in begin(), before any transport call can take place.
                raise itl.Refused("stateMoved", "another courier claimed this delivery")
            require(prior is None, "already attempted")
            if generation:
                receipt = key(["receipt", ident, result, generation])
            changes.append(itl.put(name, key(destination) if destination else True, generation))
        changes.extend(history.mark(self.d, ticket, result))
        changes.extend(window_limits.mark(self.d, ticket, result))
        changes.extend([event(actor, "DispatchReceipt", receipt, dict(delivery=ident, result=result), ident),
                        itl.answer(ident, state, receipt, states=[ticket.state])])
        line.check(self.d, ticket.revisions)
        self.d.expiry(ticket.document["expires"])
        if "chat" in ticket.document and ticket.state in AWAITING_DELIVERY:
            require(self.d.clock() < ticket.document["chat"]["until"], "chat permission expired")
        if "standing" in ticket.document and (ticket.state == "pending" or result == "attempting"):
            require(self.d.clock() < ticket.document["standing"]["until"], "standing permission expired")
        first_read = result == "read" and ticket.document.get("group", {}).get("unattended")
        if "blanket" in ticket.document and (ticket.state == "pending" or first_read):
            require(self.d.clock() < ticket.document["blanket"]["until"], blanket.ENDED)
        # Pause affects claims but not plain writes. At the effect boundary pin the
        # same work head at which the pause state was checked.
        # A direct collection from pending is itself the initial delivery. After an
        # offer, assignment checks cover both seats without blocking on unrelated work.
        guarded = result == "attempting" or ticket.state == "pending" and (
            "standing" in ticket.document or "blanket" in ticket.document or "selection" in ticket.document)
        head = ticket.snapshot["head"] if guarded or first_read else None
        return self.work.apply(*changes, expect=head)

    @reconcile
    def begin(self, delivery, route, *, relay=None, destination=None):
        """Return the notice only to the process that made this exact transition."""
        ticket = self.ticket(delivery)
        require(ticket.seat["route"] == route, "wrong notice route")
        if route == "relay":
            self.check_relay(ticket, relay)
        if ticket.state != "pending":
            return None
        if route == "paste":
            # An inbox wait can start after the sender's status lookup.
            from factory.services.dispatch_recipient import collection
            if collection(self.d, ticket.seat["owner"]):
                return None
        result = self.transition(ticket, "attempting", SERVICE, destination=destination)
        if result["repeated"]:
            return None  # A reply was lost. Do not interpret a replay as permission.
        try:
            current = self.ticket(delivery)
        except (Problem, itl.WorkError, OSError):
            # The reservation is ours and no adapter has received the notice.
            self.not_started(delivery, destination=destination)
            raise
        if current.state != "attempting" or current.batch != ticket.batch:
            return None
        return Notice(ticket.seat["name"], route, delivery)

    def check_relay(self, ticket, actor):
        m = ticket.document
        entries, _ = roster(self.work, [m["author"]])
        author, _, who = entries[0]
        still_current(author, self.d.proposal(m["draft"])["origin"])
        require(who == actor and author["role"] == "actions" and who["client"] == "claude",
                "only the drafting Claude actions session can relay")

    @reconcile
    def finish(self, delivery, outcome, *, relay=None):
        ticket = self.ticket(delivery, recording=True)
        require(outcome in ("accepted", "offered", "unknown"), "no such transport outcome")
        if ticket.seat["route"] == "relay":
            self.check_relay(ticket, relay)
        if ticket.state in ("read", "completed"):
            return  # The recipient was faster than the sending process.
        require(ticket.state == "attempting", "this delivery has no open attempt")
        self.transition(ticket, outcome, relay or SERVICE)

    def not_started(self, delivery, *, destination=None):
        """A local refusal or failed exec can release an unexposed attempt. Never undo a read."""
        name = "dispatch/attempt/" + delivery
        value, generation = self.work.value(name)
        require(value == (key(destination) if destination else True), "expected the original reserved attempt")
        self.work.apply(itl.put(name, None, generation),
                        itl.answer(delivery, "pending", states=["attempting"]))

    def queue(self, delivery, send):
        """A synchronous client result is at most acceptance. Even a raised exception consumes the attempt."""
        notice = self.begin(delivery, "queue")
        if notice is None:
            return
        try:
            accepted = send(notice) is True
        except NotStarted:
            self.not_started(delivery)
            return
        except Exception:  # A faulty adapter consumes this attempt, never the next recipient.
            accepted = False
        self.finish(delivery, "accepted" if accepted else "unknown")

    @partial(reconcile, reader=True)
    def read(self, delivery, actor, *, acknowledge=False, with_receipt=False):
        """The participant view adds a receipt to the header without changing the original message."""
        require(actor is not None, "a reader needs a session")
        t = self.ticket(delivery, actor)
        if acknowledge:
            require(t.state in ("read", "completed"), "read this delivery first")
            if t.state == "read":
                self.transition(t, "acknowledged", actor)
            return "Acknowledged " + delivery
        from factory.services.dispatch_pages import copies
        from factory.services.dispatch_permission import utc
        pages = copies(self.d, t.document, t.seat["name"])
        if (gate := intake(self.d)) and "standing" not in t.document:
            proposal = self.d.proposal(t.document["draft"])
            if "intake" in proposal:
                pages.extend(gate.contents(proposal, t.seat["name"]))
        if t.state not in ("read", "completed"):
            self.transition(t, "read", actor)
        doc = t.document
        note = " · edited by operator" if doc["edited"] else ""
        approval = ""
        if with_receipt and t.state == "completed":
            require(t.answer == key(["receipt", delivery, "acknowledged"]), "invalid acknowledgment reference")
            row = self.work.show(t.answer)
            require(row and row["event"]["kind"] == "DispatchReceipt" and row["event"]["actor"] == actor
                    and row["event"]["inputs"] == [delivery]
                    and row["event"]["data"] == dict(delivery=delivery, result="acknowledged"),
                    "invalid acknowledgment receipt")
            at = utc(row["recorded"]["at"] // 1000)
            approval = (f"Already acknowledged at {at}. This is a reread.\n"
                        "Check what is already done before continuing. Do not repeat completed work.\n")
        if "chat" in doc:
            chat = doc["chat"]
            approval += f"Approved in main:18's chat at {utc(chat['at'])} · permission until {utc(chat['until'])}\n"
        if t.revisions:
            approval += line.confirmation(self.d, t.revisions)
            line.check(self.d, t.revisions)
            self.d.expiry(doc["expires"])
        if "blanket" in doc:
            return blanket.reader(self.d, doc, t.seat, approval, pages)
        if "standing" in doc:
            return standing.reader(self.d, doc, t.seat, approval, pages)
        if "selection" in doc:
            return "\n\n".join((f"Selected by Filip · assigned by main:18 · one ordinary start\n"
                                f"Receipt {doc['selection']} · for {t.seat['name']} · Delivery {delivery}\n"
                                f"{approval}No landing, push, publication, installation, campaign or hold exception.",
                                *instructions(doc, t.seat["name"]), *pages))
        return "\n\n".join((f"From {self.d.verifier.sender} · via Pairs\n"
                            f"Drafted by {doc['author']}{note} · for {t.seat['name']} · Delivery {delivery}\n"
                            f"{approval}Message only. No landing, push, publication or permission grant.",
                            *instructions(doc, t.seat["name"]), *pages))

    def inbox(self, actor, seconds=0):
        agy = actor.get("client") == "agy"
        limit = 28800 if agy else 300
        require(type(seconds) is int and 0 <= seconds <= limit, f"wait from 0 to {limit} seconds")
        if agy and seconds:
            from factory.services.dispatch_recipient import waiting, woke
            with waiting(self.d, actor) as fd:
                found = self._inbox(actor, seconds, include_read=True, interval=5)
                if found:
                    woke(fd, self.d.clock())
                return found
        return self._inbox(actor, seconds, include_read=not seconds, interval=1)

    def _inbox(self, actor, seconds, *, include_read, interval):
        owner = pairing.session(actor).split("/")[-1]
        visible = STATES - ({"completed"} if include_read else {"read", "completed"})
        end = time.monotonic() + seconds
        failures = 0
        while True:
            found = []
            try:
                for row in self.work.events(kind="DispatchDelivery", owner=owner, newest=True,
                                            command_state=sorted(visible)):
                    try:
                        found.append(self.ticket(row["event"]["id"], actor).delivery)
                    except Problem:
                        continue
                failures = 0
            except (itl.Unavailable, itl.Unrecorded):
                failures += 1
                if not seconds or actor["client"] != "agy" or failures > 8 or time.monotonic() >= end:
                    raise
                found.clear()
            left = end - time.monotonic()
            if found or left <= 0:
                return found
            delay = min(60, interval * 2 ** max(0, failures - 1))
            time.sleep(min(delay, left))

    def wait_decision(self, draft, actor, seconds):
        require(type(seconds) is int and 0 <= seconds <= 8 * 3600, "wait at most eight hours")
        doc = self.d.proposal(draft)
        require(pairing.session(actor) == "pairs/session/" + doc["origin"]["owner"], "wrong advisor")
        deadline = time.monotonic() + seconds
        while True:
            value, generation = self.work.value(slot(draft))
            if generation == 2 and value not in ("withdrawn", "cancelled", "superseded"):
                entries, _ = roster(self.work, [doc["author"]])
                still_current(entries[0][0], doc["origin"])
                self.d.expiry(self.manifest(value)["expires"])
                return value
            left = deadline - time.monotonic()
            if value != "open" or left <= 0:
                return None
            time.sleep(min(2, left))

    def status(self, batch):
        """Projection only. Preserve the last observation even after cancellation or expiry."""
        m = self.manifest(batch)
        ids = [s["delivery"] for s in m["recipients"]]
        active, control, status, *rows = self.work.ask(
            {"value": slot(m["draft"])}, {"value": CONTROL}, {"status": {}},
            *({"show": ref} for ref in ids))["answers"]
        if active["value"] != batch or active["generation"] != 2:
            availability = "cancelled"
        elif self.d.clock() >= m["expires"]:
            availability = "expired"
        elif control["value"] or status["paused"]:
            availability = "paused"
        else:
            availability = "open"
        permission_closed = False
        if availability == "open" and "chat" in m:
            from factory.services.dispatch_permission import active as active_permission
            try:
                active_permission(self.d, m["chat"])
            except Problem:
                permission_closed = True
        reason, busy = None, set()
        if "standing" in m and availability == "open":
            reason, busy = standing.blocked(self.d, m, batch)
        blocked = blanket.status(self.d, m, batch) if "blanket" in m and availability == "open" else {}
        closes = closing.availability(self.d, m, batch) if availability == "open" else {}
        conditions = {}
        sender_changed = False
        if any(landed(s) for s in m["sections"]) and availability == "open":
            try:
                line.sender(self.d, m)
            except Problem:
                sender_changed = True
        receipt_ids = [(row or {}).get("command", {}).get("answer") for row in rows]
        receipts = self.work.ask(*({"show": ref} for ref in receipt_ids if ref))["answers"] if any(receipt_ids) else []
        notes = {note["event"]["id"]: note for note in receipts if note}
        result = []
        for seat, row, ref in zip(m["recipients"], rows, receipt_ids, strict=True):
            state = (row or {}).get("command", {}).get("state")
            last = {"completed": "acknowledged", "attempting": "unknown", "pending": "waiting"}.get(state, state)
            note = notes.get(ref)
            delivery = seat["delivery"]
            expected = "acknowledged" if state == "completed" else state
            if (state not in STATES or not row["command"]["selected"]
                    or row["event"]["data"].get("batch") != batch
                    or (state != "pending" and (not note or ref != key(["receipt", delivery, expected])
                        or note["event"]["kind"] != "DispatchReceipt"
                        or note["event"]["data"] != dict(delivery=delivery, result=expected)))):
                last = "unknown"
            index, section = line.section_for(m, seat["name"])
            required = landed(section)
            valid = availability
            if state == "withdrawn":
                valid = last = "withdrawn"
            elif seat["name"] in closes and state not in ("read", "completed"):
                valid = closes[seat["name"]]
            elif (valid == "open" and m.get("group", {}).get("unattended")
                  and state not in ("read", "completed") and seat["name"] in blocked):
                valid = blocked[seat["name"]]
                if valid == "source changed" and state in ("pending", "accepted", "offered"):
                    from factory.services import dispatch_unattended as unattended
                    if unattended.retired(self.d, m, seat):
                        valid = "superseded"
            elif valid == "open" and state in AWAITING_DELIVERY:
                if seat["name"] in blocked:
                    valid = blocked[seat["name"]]
                elif required and sender_changed:
                    valid = "sender changed"
                elif reason and (reason != "moving" or state == "pending"):
                    valid = reason
                elif seat["name"] in busy:
                    valid = "awaiting confirmation"
                elif permission_closed:
                    valid = "permission closed"
            if valid in ("open", "moving"):
                try:
                    if state in ("read", "completed"):
                        previous_reader(self.work, delivery, seat)
                    # The wait resumes pending work only. Never hide a paste,
                    # acceptance or uncertain result behind an automatic retry.
                    elif recipient_moving(self.work, seat) and state == "pending":
                        valid = "moving"
                except Problem:
                    valid = "recipient changed" if required else "stale"
            if valid == "open" and state not in ("read", "completed") and (gate := intake(self.d)):
                try:
                    gate.delivery(self.d.proposal(m["draft"]), m, batch, seat, "offer")
                except Problem:
                    valid = "source changed"
            extra = {}
            if required:
                if index not in conditions:
                    conditions[index] = line.missing(self.d, required)
                absent = conditions[index]
                if valid == "open" and absent:
                    valid = "awaiting landing"
                extra = dict(section=index, landed=required, missing=absent)
            if seat["route"] == "paste" and valid == "open" and last in ("waiting", "offered", "read"):
                from factory.services.dispatch_recipient import collection
                hint = collection(self.d, seat["owner"])
                if hint:
                    extra[hint] = True
            result.append(dict(name=seat["name"], delivery=delivery, route=seat["route"], state=last,
                               at=(note or row or {}).get("recorded", {}).get("at"), availability=valid, **extra))
        return result
