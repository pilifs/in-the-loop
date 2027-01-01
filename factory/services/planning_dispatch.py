"""Receipt-bound dispatch in the joint disposable journal. No installation, transport or planning search."""
from __future__ import annotations

from functools import wraps
from types import MappingProxyType

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import blanket as policy, planning_dispatch as rule
from factory.rules.pair_dispatch import canonical, decode, digest, identity
from factory.rules.planning_dispatch import IntakeError, need
from factory.rules.planning_selection import reference
from factory.services import dispatch_list as lists, dispatch_sources as sources
from factory.services.pair_dispatch import CONTROL, guards, roster, slot, still_current
from factory.services.selection_ledger import STREAM

PREFIX = "planning/dispatch/v1/"


def owner(actor):
    return pairing.session(actor).split("/")[-1]


def checked(fn):
    """An intake refusal never offers a different signature path."""
    @wraps(fn)
    def call(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except IntakeError:
            raise
        except (Problem, itl.WorkError, OSError, ValueError, TypeError, KeyError, IndexError) as exc:
            why = str(exc) if isinstance(exc, Problem) else "missing or invalid evidence"
            raise IntakeError("intake unavailable · " + why) from None
    return call


class Gate:
    """Only the joint rehearsal constructs this object. Q119 and dispatch share an ITL transaction boundary."""
    queue_enabled = False

    def __init__(self, d, verifier, records, charters):
        from factory.services.queue_installation import QueueJournal
        assembled = type(d.work) is QueueJournal
        if not assembled:
            from factory.services.campaign_fixture import Journal
            need(type(d.work) is Journal)
        need(d.verifier.rehearsal and d.work is verifier.log.work)
        self.d, self.work, self.verifier = d, d.work, verifier
        self.context = key([rule.VERSION, d.scope, verifier.log.context])
        # An independent provider stands in for verified direct assignments and the Factory's own agreed work.
        self.records = MappingProxyType({key(row): canonical(row) for row in records})
        self.charters = MappingProxyType({k: canonical(v) for k, v in charters.items()})
        self.legacy = d.work.legacy if assembled else bool(
            d.work.value(lists.COUNT)[0] or next(d.work.events(kind="DispatchDraft", limit=1), None))
        self.work.enroll(self)

    def guards(self):
        # Fence the generation observed BEFORE verifying immutable inputs. Unrelated receipts may cause a retry.
        stream, switch = pairing.values(self.work, STREAM, CONTROL)
        need(switch["value"] is None, "dispatch stopped")
        if self.legacy:
            state, _ = self.verifier.log.read()
            need(state.legacy and state.receipts[state.legacy].get("dispatch", {}).get("context") == self.context,
                 "reconcile the transition inventory first")
        return [itl.check(name=r["name"], generation=r["generation"]) for r in (stream, switch)]

    def stamp(self, handles):
        status = self.work.ask({"status": {}})["answers"][0]
        need(not status["paused"], "journal paused")
        return dict(format=rule.VERSION, context=self.context, control=self.work.value(CONTROL)[1],
                    journal=status["generation"], units=handles)

    @checked
    def _derive(self, spec, use):
        self.guards()
        kind = spec["kind"]
        body, request, queue = [], {}, None
        if kind == "planning":
            need(set(spec) == {"kind", "ref", "part", "list"} or
                 self.queue_enabled and set(spec) == {"kind", "ref", "part", "list", "selection"})
            result = self.verifier.verify(spec["ref"], use, part=spec["part"])
            if "finalRequires" in result["member"]:
                need(spec.get("selection") == result["receipt"], "use the signed selection for this start")
            team, queue = result["assignment"], result["coverage"][spec["part"]]
            number = team + "-" + queue.lower()
            targets = result["targets"]
            need(targets[0] == dict(ref=spec["ref"], part=spec["part"]), "use the first binding of the shared Q")
            for target in targets:
                ref, part = target["ref"], target["part"]
                member = result if ref == spec["ref"] else self.verifier.verify(ref, use, part=part if use == "start" else None)
                need(member["assignment"] == team and ref["coverage"][part] == queue)
                body.append(dict(name=ref["id"], part=part, digest=ref["sha256"], ref=ref))
            if "selection" in spec:
                from factory.services import queue_authority
                terms = queue_authority.check(self, result, spec["selection"], use)
                need(spec["list"] is None and len(targets) == 1 and spec["part"] == "whole",
                     "queue authority is for one whole member")
                if terms["route"] == "blanket":
                    request = dict(category="queue", reference=queue, sensitive="no", round=number, list="A" + spec["selection"])
            elif spec["list"]:
                request = dict(category="queue", reference=queue, sensitive="no", round=number, list=spec["list"])
            proof = key(targets)
        elif kind in ("direct", "agreed", "factory"):
            need(set(spec) == {"kind", "proof"})
            proof = identity(spec["proof"])
            record = decode(self.records[proof])
            need(record["kind"] == kind and key(record) == proof)
            team, number = record["team"], record["round"]
            body.append(dict(name=kind, digest=digest(record["scope"].encode())))
        elif kind in ("defect", "finding", "review"):
            need(set(spec) == {"kind", "team", "request"})
            team, request = spec["team"], spec["request"]
            need(request["category"] == kind)
            number = request["round"]
        else:
            need(kind in rule.INFORMATION and set(spec) == {"kind", "team"})
            team = spec["team"]
            number = None
        names = lists.catalog(self.d)[pairing.word(team)]
        people, _ = lists.pair(self.d, names)
        members = [people[k]["name"] for k in pairing.EDITORS]
        seats = [dict(people[k], role=k) for k in pairing.EDITORS]
        if kind in rule.INFORMATION:
            seats = [item[0] for item in roster(self.work, members)[0]]
            number = seats[0]["round"]
            need(all(s["round"] == number for s in seats))
            proof = key([kind, [s["assignment"] for s in seats]])
            if kind == "close":
                request = dict(category="close", reference=dict(team=team, round=number), sensitive="no")
        if request:
            policy.describe(request, seats)
        if kind in ("defect", "finding", "review"):
            if kind == "review":
                _, reviewed = sources.reviewed(self.d, request["reference"])
                raw = sources.report(self.d, reviewed)
            else:
                head = sources.tip(self.d)
                raw = sources.record(self.d, kind, request["reference"], head)
                need(sources.tip(self.d) == head, "record changed during inspection")
            proof = digest(raw)
            body.append(dict(name=kind, digest=proof))
        unit = dict(spec=spec, kind=kind, context=self.context, evidence=proof, pages=body, team=team,
                    round=pairing.word(number), members=members, queue=queue, request=request)
        if "selection" in spec:
            unit["finalRequires"] = result["member"]["finalRequires"]
            unit["landings"] = result.get("after", [])
        return unit

    def plan(self, ref, part="whole", *, book=None):
        return self._save(dict(kind="planning", ref=ref, part=part, list=book))

    def selected(self, ref):
        return self._save(dict(kind="planning", ref=ref, part="whole", list=None, selection=ref["receipt"]))

    def independent(self, kind, proof):
        return self._save(dict(kind=kind, proof=proof))

    def followup(self, team, request):
        return self._save(dict(kind=request["category"], team=team, request=request))

    def information(self, kind, team):
        return self._save(dict(kind=kind, team=team))

    def _save(self, spec):
        unit = self._derive(spec, "draft")
        return self.d.vault.save(canonical(unit))

    @checked
    def unit(self, handle, use=None):
        unit = decode(self.d.vault.read(identity(handle)))
        need(unit["context"] == self.context and key(unit) == handle, "different intake context")
        if use:
            need(canonical(unit) == canonical(self._derive(unit["spec"], use)), "source changed")
        return unit

    def packet(self, handles, expires, *, after=()):
        units = [(h, self.unit(h, "draft")) for h in handles]
        pkt = rule.packet(units, expires)
        for section, (_, unit) in zip(pkt["sections"], units):
            section.update(unit["request"])
            if after:
                section["after"] = dict(landed=list(after))
        return pkt

    def entry(self, handle):
        unit = self.unit(handle, "list")
        need(unit["kind"] == "planning" and not unit["request"], "list needs the original Q binding")
        return self._entry(handle, unit)

    def _entry(self, handle, unit):
        pages = [str(self.verifier.log.copies.folder / p["digest"]) for p in unit["pages"]]
        scope = ", ".join(p["part"] for p in unit["pages"])
        return dict(queue=unit["queue"], title=f"{unit['team']} · only {scope} in page order · {handle}",
                    pages=pages, pairs=[unit["team"]])

    @checked
    def proposal(self, rows):
        checks = self.guards()
        for row in rows:
            need(canonical(row) == canonical(self.entry(row["title"].split()[-1])), "not the accepted list entry")
        return checks

    @checked
    def book(self, book):
        checks = self.guards()
        for q, entry in book["entries"].items():
            self.check_entry(entry, queue=q)
        return checks

    @checked
    def check_entry(self, item, *, queue=None):
        handle = item["title"].split()[-1]
        expected = self.entry(handle)
        self._match(item, expected, handle, queue)
        return handle

    def _match(self, item, expected, handle, queue):
        q = expected.pop("queue")
        need(queue is None or queue == q, "wrong Q")
        paths = expected.pop("pages")
        expected.update(pages=[dict(path=p, digest=p.rsplit("/", 1)[-1]) for p in paths], intake=self.stamp([handle]))
        need(canonical(item) == canonical(expected), "wrong list binding or generation")

    @checked
    def preflight(self, packet, requests, *, use="draft", member=None, frozen=False):
        handles = [s["text"].split()[-1] for s in packet["sections"]]
        need(handles and len(set(handles)) == len(handles), "missing or repeated scope")
        bound = []
        for section, handle in zip(packet["sections"], handles):
            relevant = member is None or member in section["members"]
            unit = self.unit(handle, use if relevant else None)
            if relevant and "selection" in unit["spec"]:
                need(len(handles) == 1, "each queue assignment needs one exact message")
            elif relevant and unit["request"].get("category") == "queue":
                book = lists.frozen(self.d, unit["spec"]["list"])
                # Remove only the transport fields from the just-verified unit. Its original
                # handle must match the exact ordered members, coverage, generation and team.
                original = dict(unit, request={}, spec=dict(unit["spec"], list=None))
                source = key(original)
                self._match(book["entries"][unit["queue"]], self._entry(source, original), source, unit["queue"])
            bound.append((handle, unit))
        rule.exact(packet, bound, requests, frozen=frozen)
        return self.stamp(handles)

    @checked
    def group(self, data, fallback):
        need(not fallback and not data.get("yours") and data["messages"], "no unbound suggestions or fallback")
        checks = self.guards()
        stamps = []
        for item in data["messages"]:
            packet, requests = policy.split(item)
            stamps.append(self.preflight(packet, requests))
            if any(requests):
                from factory.services.dispatch_blanket import current
                grant, ref = current(self.d)
                if any(r and r.get("category") != "close" for r in requests):
                    need(grant and ref, "no current permission for recorded sources")
                targets = roster(self.work, packet["seats"])[0]
                probe = dict(packet=packet, recipients=[seat[0] for seat in targets],
                             group=dict(requests=requests, pages=[]))
                sources.check(self.d, probe, grant, ref)
        return checks, stamps

    @checked
    def standing(self, book, request):
        kind = request["kind"]
        if kind == "start":
            row = book["entries"][request["queue"]]
            handle = self.check_entry(row, queue=request["queue"])
            need(row["pairs"] == [request["team"]] and "note" not in request, "outside accepted assignment")
            return self.stamp([handle])
        need(kind == "close" or kind == "ask" and request["question"] == rule.STATUS, "unknown informational scope")
        return self.stamp([])

    @staticmethod
    def delegated(doc):
        return any(req.get("category") in ("defect", "finding", "review")
                   or req.get("category") == "queue" and req.get("list", "").startswith("A")
                   for req in doc.get("group", {}).get("requests", []))

    @checked
    def validate(self, doc, use, member=None, *, checks=None, batch=None):
        if "standing" in doc:
            from factory.rules import standing
            from factory.services.dispatch_history import DAY
            info = doc["standing"]
            request = info["request"]
            book = lists.frozen(self.d, request["list"])
            packet, pages = standing.packet(book, info, info["at"] + DAY)
            need(doc["packet"] == packet and pages == info["pages"], "changed standing terms")
            stamp = self.standing(book, request)
        else:
            group = doc.get("group", {})
            need(not group.get("pages"), "unbound attachments")
            requests = group.get("requests", [{} for _ in doc["packet"]["sections"]])
            stamp = self.preflight(doc["packet"], requests, use=use, member=member, frozen=True)
            # A personal close uses the same review and landing as the recorded one.
            # The first freeze supplies its evidence through sources.check.
            if "checked" in group or checks is not None:
                for index, req in enumerate(requests):
                    if req.get("category") != "close":
                        continue
                    names = doc["packet"]["sections"][index]["members"]
                    if member and member not in names:
                        continue
                    from factory.services import dispatch_close as closing
                    proof = group["checked"]["sections"][index]
                    seats = [s for s in doc["recipients"] if s["name"] in names]
                    state = closing.inspect(self.d, seats, batch=batch, revision=proof["revision"], review=proof["review"])
                    need(state.remaining and member not in state.closed, "close already settled")
                    if checks is not None:
                        checks.extend(state.checks)
        need(doc.get("intake") == stamp, "missing, stale or pre-transition approval")
        return stamp

    @checked
    def issue(self, doc, manifest, batch):
        from factory.services.dispatch_standing import reservation
        checks = self.guards()
        stamp = self.validate(doc, "issue", checks=checks)
        need(manifest["proposal"] == key(doc) and manifest["sections"] == doc["packet"]["sections"]
             and manifest["message"] == doc["packet"]["message"] and manifest["everybody"] == doc["packet"]["everybody"]
             and not manifest.get("edited") and not manifest.get("currentRounds") and not manifest.get("renewed"),
             "different audience, round, deadline or work")
        if self.work.value(slot(doc["draft"])) == (batch, 2):
            return checks  # The original command can be recovered. Nothing gets issued again.
        audience, snapshot = roster(self.work, [s["name"] for s in doc["recipients"]])
        for (current, _, _), signed in zip(audience, doc["recipients"], strict=True):
            still_current(current, signed)
        checks.extend(guards(snapshot))
        for handle in stamp["units"]:
            unit = self.unit(handle)
            if unit["kind"] in rule.INFORMATION:
                continue
            if self.queue_enabled and unit.get("queue"):
                from factory.services import queue_authority
                checks.extend(queue_authority.issue(self, unit, manifest, batch))
            if unit["kind"] in policy.WORK and unit["kind"] != "queue":
                need("blanket" in manifest, "recorded follow-up requires its evidence-checked grant")
            for marker in self._markers(unit):
                prior = self.work.value(marker)[0]
                if prior:
                    old = self.work.show(prior)["event"]["data"]["manifest"]
                    for seat in decode(self.d.vault.read(old))["recipients"]:
                        change = itl.check(command=seat["delivery"], state=["pending", "withdrawn"])
                        need(self.work.show(seat["delivery"])["command"]["state"] in ("pending", "withdrawn"),
                             "reconcile the earlier delivery first")
                        checks.append(change)
                checks.append(reservation(self.d, self.work.value(lists.GRANT)[0], marker, batch))
        return checks

    def _markers(self, unit):
        return (PREFIX + "source/" + rule.claim(unit), PREFIX + "round/" + key([unit["team"], unit["round"]]))

    def assigned(self, handle):
        return self.work.value(self._markers(self.unit(handle))[0])[0] is not None

    @checked
    def delivery(self, doc, manifest, batch, seat, use):
        checks = self.guards()
        sender, snapshot = roster(self.work, [doc["author"]])
        still_current(sender[0][0], doc["origin"])
        checks.extend(guards(snapshot))
        if "chat" in manifest:
            from factory.services.dispatch_permission import active
            checks.extend(active(self.d, manifest["chat"])[1])
        if "standing" in manifest:
            ref = manifest["standing"]["grant"]
            checks.extend(lists.active(self.d, ref, lists.verify(self.d, ref)[0])[1])
        if "blanket" in manifest:
            from factory.services.dispatch_blanket import active, check_sections, verify
            ref = manifest["blanket"]["grant"]
            grant = verify(self.d, ref)
            checks.extend(active(self.d, ref, grant)[1])
            # The window reconstructs the same intake scope as part of checking its own evidence.
            check_sections(self.d, doc, grant, ref, batch=batch, name=seat["name"], use=use)
        else:
            self.validate(doc, use, seat["name"], checks=checks, batch=batch)
        for handle in doc["intake"]["units"]:
            unit = self.unit(handle)
            if seat["name"] not in unit["members"] or unit["kind"] in rule.INFORMATION:
                continue
            if self.queue_enabled and unit.get("queue"):
                from factory.services import queue_authority
                checks.extend(queue_authority.delivery(self, unit, manifest, batch, use))
            for marker in self._markers(unit):
                value, check = pairing.selected(self.work, marker)
                need(value == batch, "reservation no longer belongs to this batch")
                checks.append(check)
        return checks

    def contents(self, doc, name):
        """Only committed copies or independently recorded scope. No path discovery on read or reread."""
        from factory.services.dispatch_terminal import quoted
        lines = []
        for handle in doc["intake"]["units"]:
            unit = self.unit(handle)
            if name not in unit["members"]:
                continue
            for page in unit["pages"]:
                if unit["kind"] == "planning":
                    raw = self.verifier.log.copies.read(page["digest"])
                    lines.append(f"{unit['queue']} · {page['name']} · only {page['part']} · {page['digest']}")
                elif unit["kind"] in policy.WORK:
                    raw = self.d.vault.read(page["digest"])
                    lines.append("Only the recorded " + unit["kind"] + " is in scope.")
                else:
                    raw = decode(self.records[unit["evidence"]])["scope"].encode()
                need(digest(raw) == page["digest"])
                lines.append(quoted(raw.decode()))
        return lines

    @checked
    def parent(self, view, *, admit=False, terms=None):
        self.guards()
        state, _ = self.verifier.log.read()
        name = "campaign/" + view["campaign"]
        ref = reference(state.current[name])
        row = self.verifier.verify(ref, "allocate")
        marker = PREFIX + "parent/" + name
        contact = owner(itl.agent("codex", "invented-" + row["assignment"]))
        need(row["queues"] == [view["parent"]] and row["sha256"] == view["frozen"]
             and row["edition"] == view["edition"] and contact == view["manager"], "wrong parent or manager")
        if admit:
            return itl.put(marker, key(ref), 0)
        need(self.work.value(marker) == (key(ref), 1), "different campaign generation")
        if terms:
            need(self.charters[row["sha256"]] == canonical({k: terms[k] for k in ("objective", "work")}),
                 "different campaign commitment needs a parent amendment")

    @checked
    def campaign_open(self, campaign):
        from factory.services.dispatch_campaign import Permissions, permission_slot
        ref = self.work.value(permission_slot(campaign))[0]
        need(ref, "a campaign task needs its own active execution grant")
        Permissions(self.d).current(campaign, ref)

    @checked
    def join(self, actor, data, campaign=None):
        """Return the journal cut and issue evidence for the actual PairAssigned write."""
        from factory.services.dispatch_delivery import Deliveries
        cut = self.work.ask({"status": {}})["head"]
        team, number = data["team"], data["round"]
        if campaign:
            from factory.services import dispatch_campaign as messaging
            from factory.rules.campaign_dispatch import recipients
            desk = messaging.CampaignDispatch(self.d)
            grant = self.work.value(messaging.permission_slot(campaign))[0]
            _, view, _ = desk.current(campaign, grant)
            marker = messaging.PREFIX + "once/" + key([campaign, "round", team, number])
            batch = self.work.value(marker)[0]
            doc = desk.manifest(batch)
            pair = recipients(view, team)
            need(any(m["seat"] == data["seat"] and m["role"] == data["role"] and m["owner"] == owner(actor)
                     for m in pair), "not the campaign assignee")
            need(desk.started(doc["arguments"]["item"], pair, grant) == batch)
            desk.assignment(view, doc["arguments"]["item"], doc["operation"])
        else:
            marker = PREFIX + "round/" + key([team, number])
            batch = self.work.value(marker)[0]
            need(batch, "no approved start for this round")
            desk = Deliveries(self.d)
            m = desk.manifest(batch)
            doc = self.d.proposal(m["draft"])
            units = [self.unit(h) for h in doc["intake"]["units"]]
            unit, = [u for u in units if u["team"] == team and u["round"] == number]
            need(unit["kind"] not in rule.INFORMATION and data["seat"] in unit["members"])
            people = {s["name"]: s for s in m["recipients"]}
            for name in unit["members"]:
                seat = people[name]
                if name == data["seat"]:
                    need(owner(actor) == seat["owner"] and seat["role"] == data["role"], "different assignee")
                ticket = desk.ticket(seat["delivery"])
                need(ticket.state in ("read", "completed"), "both participants need their own read")
            if self.queue_enabled and unit.get("queue"):
                from factory.services import dispatch_line
                dispatch_line.gate(self.d, m, people[data["seat"]], pending=False)
            # Both tickets prove their readers. Recheck the shared section once at this join's cut.
            self.delivery(doc, m, batch, people[data["seat"]], "start")
        return cut, itl.put(PREFIX + "joined/" + key([data["seat"], team, number]), batch, 0)

    @checked
    def inventory(self):
        """The bounded transition cut covers opaque identifiers and digests. Its contents cannot grant work."""
        from factory.services import dispatch_blanket as blanket, dispatch_permission as chat
        cut = self.work.ask({"status": {}})
        rows = []
        for row in self.work.events():
            event = row["event"]
            if event["kind"].startswith(("Dispatch", "PairAssigned", "PairHandoff", "Campaign")):
                need(len(rows) < 512, "inventory exceeds the rehearsal bound")
                data = event["data"]
                refs = {k: data[k] for k in ("batch", "document", "manifest", "draft", "delivery", "owner",
                        "grant", "proof", "member", "state", "revision", "team", "round", "seat", "parent",
                        "campaign", "frozen", "manager") if k in data}
                rows.append(dict(event=event["id"], kind=event["kind"], digest=key(event), refs=refs,
                                 inputs=event["inputs"], state=(row.get("command") or {}).get("state")))
        amount = self.work.value(lists.COUNT)[0] or 0
        need(amount <= 100, "too many legacy lists")
        markers = [lists.GRANT, chat.PERMISSION, blanket.GRANT, CONTROL]
        books, copies = {}, {}
        for i in range(1, amount + 1):
            number = f"L{i}"
            markers.append(lists.list_key(number))
            book = lists.frozen(self.d, number)
            books[number] = key(book)
            for queue, item in book["entries"].items():
                for page in item["pages"]:
                    ref = page["digest"]
                    try:
                        self.d.vault.read(ref)
                        available = True
                    except Problem:
                        available = False
                    copies[key([number, queue, page])] = dict(queue=queue, book=number, digest=ref, available=available)
        values = pairing.values(self.work, *markers)
        need(self.work.ask({"status": {}})["head"] == cut["head"], "inventory moved")
        return dict(version=rule.VERSION, context=self.context, head=cut["head"], sequence=cut["seq"],
                    records=rows, markers=values, books=books, copies=copies)

    @checked
    def reconcile(self, receipt):
        """Report only facts linked to this selection, with actual per-seat receipts and the observed start."""
        from factory.services.dispatch_delivery import Deliveries
        state, cut = self.verifier.log.read()
        need(receipt in state.receipts, "unknown receipt")
        desk, audit = Deliveries(self.d), []
        for row in self.work.events(kind="DispatchDelivery"):
            data = row["event"]["data"]
            batch = data["batch"]
            m = desk.manifest(batch)
            doc = self.d.proposal(m["draft"])
            for handle in doc.get("intake", {}).get("units", []):
                unit = self.unit(handle)
                matches = [page for page in unit["pages"] if page.get("ref", {}).get("receipt") == receipt]
                if not matches:
                    continue
                seat, = [s for s in m["recipients"] if s["delivery"] == row["event"]["id"]]
                if seat["name"] not in unit["members"]:
                    continue
                label = key([seat["name"], unit["team"], unit["round"]])
                read = self.work.show(key(["receipt", seat["delivery"], "read"]))
                if read:
                    need(owner(read["event"]["actor"]) == seat["owner"] and read["event"]["inputs"] == [seat["delivery"]])
                audit.append(dict(batch=batch, group=m.get("group", {}).get("number"),
                                  list=m.get("standing", {}).get("request", {}).get("list") or unit["spec"]["list"],
                                  queue=unit["queue"], ids=[p["ref"]["id"] for p in matches],
                                  recipient=seat["name"], delivery=seat["delivery"], owner=seat["owner"],
                                  outcome=row["command"]["state"], read=bool(read),
                                  joined=self.work.value(PREFIX + "joined/" + label)[0] == batch))
        need(self.work.ask({"status": {}})["head"] == cut, "audit changed")
        return dict(receipt=receipt, dispositions=state.report(receipt), deliveries=audit)
