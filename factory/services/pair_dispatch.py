"""Terminal dispatch on an injected ITL journal. No transport runs during review."""
from __future__ import annotations

from pathlib import Path
import time
import uuid

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import pair_dispatch as rules
from factory.rules.pair_dispatch import canonical, identity, require
from factory.services.dispatch_files import read_file

CONTROL = "dispatch/stopped"
MAX_AGE = 24 * 3600


def intake(d):
    """Only the joint fixture has an intake reader. A message cannot choose or disable it."""
    work = getattr(d, "work", None)
    gate = getattr(work, "intake_gate", None) if isinstance(work, pairing.ReservationJournal) else None
    if gate is not None:
        require(d.verifier.rehearsal and gate.d.scope == d.scope and gate.d.vault.folder == d.vault.folder,
                "wrong joint rehearsal")
    return gate


def slot(draft):
    return "dispatch/draft/" + identity(draft)


def event(actor, kind, ref, facts, *inputs):
    return itl.record(ref, kind, 1, "dispatch/" + ref, facts, actor=actor, inputs=inputs)


def answers(work, *questions):
    return work.ask(*questions)["answers"]


def last_closed(work, missing):
    """Only a recorded close of the newest assignment can stand in for an open seat."""
    refs = {}
    for row in work.events(kind="PairAssigned", newest=True):
        event = row["event"]
        name = event["data"]["seat"]
        if name not in missing or name in refs:
            continue
        ref = event["id"]
        closed = work.show(key(["closed", ref]))
        record = (closed or {}).get("event", {})
        require(event["data"]["role"] in pairing.EDITORS and record.get("kind") == "PairHandoff"
                and record["data"]["state"] == "closed" and record["data"]["member"] == ref
                and record["inputs"] == [ref] and record["actor"] == event["actor"],
                f"{name} has no active assignment or confirmed close")
        refs[name] = ref
        if len(refs) == len(missing):
            break
    return refs


def _bindings(work, names):
    """Discover immutable assignment IDs, then read all mutable bindings together."""
    require(1 <= len(names) <= rules.MAX_SEATS + 1 and len(set(names)) == len(names))
    active = [pairing.active(name) for name in names]
    initial = answers(work, *({"value": k} for k in active))
    missing = {n for n, row in zip(names, initial) if not row["value"] and row["generation"]}
    closed = last_closed(work, missing) if missing else {}
    ids = [row["value"] or closed.get(n) for n, row in zip(names, initial)]
    for name, ref in zip(names, ids):
        require(ref, f"{name} has no active assignment")
    rows = answers(work, *({"show": ref} for ref in ids))
    keys = [CONTROL]
    targets = []
    for name, ref, row in zip(names, ids, rows, strict=True):
        require(row and row["event"]["kind"] == "PairAssigned", "unknown assignment")
        record = row["event"]
        data, actor = record["data"], record["actor"]
        require(data["seat"] == name and data["role"] != "watcher", "watcher and changed seats excluded")
        require(actor.get("client") in rules.ROUTES, "unsupported client")
        owner = pairing.session(actor)
        expected = {pairing.active(name): None if name in closed else ref, "pairs/owner/" + name: owner, owner: name,
                    "pairs/moving/" + name: None}
        if data.get("workspace"):
            expected["pairs/workspace/" + data["workspace"]] = name
            expected["pairs/home/" + name] = data["folder"]
        keys.extend(expected)
        target = dict(name=name, client=actor["client"], owner=owner.split("/")[-1],
                      assignment=ref, team=data["team"], role=data["role"], round=data["round"])
        targets.append((target, expected, actor))
    snapshot = work.ask({"status": {}}, *({"value": k} for k in dict.fromkeys(keys)))
    status, *values = snapshot["answers"]
    state = {row["name"]: row for row in values}
    require(not status["paused"] and state[CONTROL]["value"] is None, "dispatch stopped or work paused")
    moving = None
    for (target, expected, actor), start in zip(targets, initial, strict=True):
        active_key = pairing.active(target["name"])
        require(state[active_key] == start, "round changed during lookup")
        move = "pairs/moving/" + target["name"]
        if state[move]["value"] is not None:
            moving = target["name"]
        require(all(state[k]["value"] == v for k, v in expected.items() if k != move),
                f"assignment, owner or workspace changed for {target['name']}")
        # A completed sync leaves the owner intact. Guard in-flight moves only until the write.
        # Normalize only the one generation consumed by close. Keep the real
        # generation in the atomic guards, and every other owner binding intact.
        bound = dict(state)
        if target["name"] in closed:
            bound[active_key] = dict(start, value=target["assignment"], generation=start["generation"] - 1)
        target["binding"] = key([status["generation"], [bound[k] for k in expected if not k.startswith("pairs/moving/")]])
    return targets, snapshot, moving


def roster(work, names):
    targets, snapshot, moving = _bindings(work, names)
    require(moving is None, f"workspace moving for {moving}")
    return targets, snapshot


def recipient_moving(work, seat):
    """Only the status display can distinguish a sync from a changed binding."""
    targets, _, moving = _bindings(work, [seat["name"]])
    still_current(targets[0][0], seat)
    return moving is not None


def guards(snapshot):
    return [itl.check(name=v["name"], generation=v["generation"]) for v in snapshot["answers"][1:]]


def still_current(actual, expected):
    require(actual == {k: v for k, v in expected.items() if k not in ("route", "delivery")},
            f"recipient changed for {actual['name']}, exclude that seat or refresh the draft")


class Dispatch:
    """The caller supplies a trusted scope and public verifier, never the document."""

    def __init__(self, work, vault, scope, verifier, *, clock=time.time):
        self.work, self.vault, self.scope = work, vault, identity(scope)
        self.verifier, self.clock = verifier, clock
        self.programs = None

    def draft(self, path, author, actor):
        path = Path(path).absolute()
        raw = read_file(path)
        from factory.services.dispatch_line import finalize
        packet = finalize(self, rules.packet(raw))
        if gate := intake(self):
            checks = gate.guards()
            stamp = gate.preflight(packet, [{} for _ in packet["sections"]])
        names = packet["seats"]
        fixed = "expires" in packet
        if fixed or self.programs or not self.verifier.rehearsal:
            self.expiry(rules.deadline(packet))
        roles, snapshot = roster(self.work, list(dict.fromkeys([author, *names])))
        by, _, who = roles[0]
        require(who == actor and by["role"] == "actions", "only the assigned actions advisor drafts")
        if self.programs:
            for seat, _, client in roles:
                self.programs.check(self, seat["name"], client)
        current = {seat["name"]: seat for seat, _, _ in roles}
        ref = key(["draft", self.scope, uuid.uuid4().hex])
        proposal = rules.freeze(raw, scope=self.scope, occurrence=ref, author=author,
                                seats=[current[name] for name in names])
        proposal.update(origin=by, path=str(path), packet=packet)
        if gate:
            proposal["intake"] = stamp
        facts = dict(document=self.vault.save(canonical(proposal)), scope=self.scope, author=by["owner"])
        changes = [event(actor, "DispatchDraft", ref, facts), itl.put(slot(ref), "open", 0)]
        if fixed:
            # One pending terminal line per advisor. Submit and invalidate its predecessor atomically.
            latest = "dispatch/latest/" + key([self.scope, author])
            old, generation = self.work.value(latest)
            changes.append(itl.put(latest, ref, generation))
            if old and self.work.value(slot(old)) == ("open", 1):
                previous = self.proposal(old)
                require(previous["author"] == author, "previous draft belongs to another advisor")
                changes.append(itl.put(slot(old), "superseded", 1))
        self.work.apply(*guards(snapshot), *(checks if gate else []), *changes)
        return ref

    def proposal(self, ref):
        entry = pairing.event(self.work, identity(ref), "DispatchDraft")
        data = entry["data"]
        doc = rules.decode(self.vault.read(data["document"]))
        rules.validate_packet(doc["packet"])
        rules.label(doc["author"])
        require(data["scope"] == self.scope, "draft from another activation, ask for a new line")
        require(doc["scope"] == data["scope"] and doc["draft"] == ref
                and doc["origin"]["owner"] == data["author"] == pairing.session(entry["actor"]).split("/")[-1],
                "wrong draft scope or author")
        return doc

    def check_source(self, doc, selected):
        ref = doc["draft"]
        state = self.work.value(slot(ref))
        require(state[0] != "superseded", "draft replaced, use the newer number")
        require(state == ("open", 1), "draft is no longer open")
        if "group" in doc:
            raw = canonical(doc["packet"])
        else:
            try:
                raw = read_file(doc["path"])
            except Problem:
                raise Problem("draft file missing or unreadable, ask for a new line") from None
        require(rules.digest(raw) == doc["source"], "packet changed, submit a new draft")
        # A group signs the frozen audience, never a replacement session.
        # Recheck each individual target on delivery so one stale seat cannot
        # hold back the other seats. Keep the original single-draft contract.
        if "group" in doc:
            selected = []
        names = list(dict.fromkeys([doc["author"], *(t["name"] for t in selected)]))
        entries, snapshot = roster(self.work, names)
        if self.programs:
            for seat, _, client in entries:
                self.programs.check(self, seat["name"], client)
        current = {t["name"]: t for t, _, _ in entries}
        still_current(current[doc["author"]], doc["origin"])
        require(current[doc["author"]]["role"] == "actions", "author changed")
        for target in selected:
            still_current(current[target["name"]], target)
        rebuilt = rules.freeze(raw, scope=self.scope, occurrence=ref, author=doc["author"],
                               seats=doc["recipients"])
        if any(rules.landed(s) for s in rebuilt["packet"]["sections"]):
            rebuilt["packet"].setdefault("expires", doc["packet"]["expires"])
        require(rebuilt["packet"] == doc["packet"], "packet changed, submit a new draft")
        rebuilt.update(origin=doc["origin"])
        if gate := intake(self):
            rebuilt["intake"] = gate.validate(doc, "draft")
        if "group" in doc:
            rebuilt.update(group=doc["group"])
        else:
            rebuilt.update(path=doc["path"])
        require(canonical(doc) == canonical(rebuilt), "inconsistent draft")
        return snapshot

    def review(self, ref, expires, *, exclude=(), edit=None):
        doc = self.proposal(ref)
        require("group" not in doc, "use the numbered approval line for this message")
        self.expiry(expires)
        selected = rules.select(doc, expires, exclude=exclude, edit=edit)
        self.check_source(doc, selected["recipients"])
        return selected

    def expiry(self, expires):
        now = self.clock()
        require(type(expires) is int and now < expires, "approval expired")
        require(expires <= now + MAX_AGE, "expiry exceeds 24 hours")

    def issuance(self, manifest, proof, *, chat_actor=None, standing_actor=None, blanket_actor=None, standing_doc=None,
                 queue_actor=None):
        ref = manifest["draft"]
        actor = itl.service("dispatch-rehearsal") if self.verifier.rehearsal else itl.PERSON
        channel = "rehearsal" if self.verifier.rehearsal else "terminal"
        kind = "DispatchApproval"
        if blanket_actor:
            from factory.rules.blanket import APPROVAL
            actor, kind = blanket_actor, APPROVAL
        elif standing_actor:
            from factory.services.dispatch_history import APPROVAL
            actor, kind = standing_actor, APPROVAL
        elif chat_actor:
            actor, kind = chat_actor, "DispatchChatApproval"
        elif not self.verifier.rehearsal:
            from factory.services.dispatch_signing import terminal
            terminal()
        gate = intake(self)
        if queue_actor is not None:
            require(gate and gate.queue_enabled and kind == "DispatchApproval" and self.verifier.rehearsal,
                    "one-time assignments need the enrolled trial")
            actor, kind = queue_actor, "DispatchQueueApproval"
        require(("selection" in manifest) == (kind == "DispatchQueueApproval"), "wrong one-time approval route")
        pin = key(manifest) if gate else self.vault.save(canonical(manifest))
        batch = key(["approval", ref, pin])
        scope_checks = []
        if gate:
            doc = standing_doc if standing_actor else self.proposal(ref)
            require(doc and bool(standing_actor) == ("standing" in doc), "missing source for issuance")
            rules.verify_selection(doc, manifest)
            scope_checks = gate.issue(doc, manifest, batch)
            self.vault.save(canonical(manifest))
        facts = dict(draft=ref, manifest=pin, proof=proof, channel=channel)
        if queue_actor is not None:
            facts["selection"] = manifest["selection"]
        if standing_actor:
            facts["grant"] = manifest["standing"]["grant"]
        if blanket_actor:
            facts["grant"] = manifest["blanket"]["grant"]
        from factory.services.dispatch_close import reserve
        changes = [*scope_checks, *reserve(self, manifest, batch), itl.put(slot(ref), batch, 1),
                   event(actor, kind, batch, facts, ref)]
        # Only the disposable reservation journal supports campaigns. Include
        # these generations in the same write as the actual delivery commands.
        if isinstance(self.work, pairing.ReservationJournal):
            require(self.verifier.rehearsal, "reservations require a rehearsal")
            group = manifest.get("group", {})
            prefix = f"{group['number']}-{group['index']} · " if "index" in group else ""
            for seat in manifest["recipients"]:
                old = pairing.event(self.work, seat["assignment"], "PairAssigned")["data"]
                resources = {k: old[k] for k in ("workspace", "folder") if k in old}
                try:
                    changes.extend(self.work.ordinary_checks(seat=seat["name"], team=seat["team"],
                                                             owner=seat["owner"], **resources))
                except Problem as exc:
                    raise Problem(f"{prefix}{seat['name']} · {exc}") from None
            requests = manifest.get("standing", {}).get("request", {})
            queues = [group.get("queue"), requests.get("queue")]
            queues += [r.get("reference") for r in group.get("requests", []) if r.get("category") == "queue"]
            for number in queues:
                if isinstance(number, str):
                    changes.extend(self.work.ordinary_checks(parent=number))
        for target in manifest["recipients"]:
            delivery = target["delivery"]
            command = dict(batch=batch, owner=target["owner"], manifest=pin, route=target["route"])
            changes.extend([itl.issue(delivery, "DispatchDelivery", 1, "dispatch/" + delivery,
                                      command, actor=actor, inputs=[batch], expect=0),
                            itl.answer(delivery, "pending", states=["recorded"])])
        return batch, changes

    def release(self, payload, signature, *, fresh=False):
        """One decision per occurrence, even for different edits and concurrent confirmations."""
        manifest = self.verifier.verify(payload, signature)
        ref = identity(manifest["draft"])
        doc = self.proposal(ref)
        if self.programs or not self.verifier.rehearsal:
            rules.deadline(doc["packet"])
        rules.verify_selection(doc, manifest)
        require("group" not in doc, "use the numbered approval line for this message")
        pin = rules.digest(payload)
        batch, changes = self.issuance(manifest, self.vault.save(signature))
        if self.work.value(slot(ref)) == (batch, 2):
            require(not fresh, "already approved, reuse the line for status")
            previous = pairing.event(self.work, batch, "DispatchApproval")
            require(previous["data"]["manifest"] == pin, "approval mismatch")
            return batch
        snapshot = self.check_source(doc, manifest["recipients"])
        self.expiry(manifest["expires"])
        result = self.work.apply(*guards(snapshot), *changes, id=key(["release", ref, pin]))
        require(not fresh or not result["repeated"], "already approved, reuse the line for status")
        return batch

    def close(self, ref, *, withdraw_by=None):
        doc = self.proposal(ref)
        selected, generation = self.work.value(slot(ref))
        if withdraw_by is not None:
            require(selected == "open" and pairing.session(withdraw_by).endswith("/" + doc["origin"]["owner"]),
                    "only the author can withdraw an open draft")
            actor, reason = withdraw_by, "withdrawn"
        else:
            if not self.verifier.rehearsal:
                from factory.services.dispatch_signing import terminal
                terminal()
            actor = itl.service("dispatch-rehearsal") if self.verifier.rehearsal else itl.PERSON
            reason = "cancelled"
        require(generation in (1, 2) and selected not in ("withdrawn", "cancelled", "superseded"), "already closed")
        self.work.apply(itl.put(slot(ref), reason, generation),
                        event(actor, "DispatchClosed", key([ref, reason]), dict(draft=ref, reason=reason), ref))
