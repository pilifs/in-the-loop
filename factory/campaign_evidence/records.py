"""Check each claimed effect against the journal, including records with no narrated effect."""
from collections import Counter, defaultdict

from engine.python import itl_work as itl
from factory.base.refs import key
from factory.rules import campaign_branches, campaign_dispatch, campaign_queue, campaigns
from factory.rules.pair_dispatch import digest
from factory.services import campaign_queue as queue, dispatch_campaign as dispatch

from .audit import exact, require
from .integration import Integration


def actor(row):
    """Recover the original actor only if the independent seat owner agrees."""
    user = row["actor"]
    name = user["id"]
    if "owner" not in user:
        return itl.service(name)
    client, = [c for c in ("codex", "claude", "agy") if key([c, name]) == user["owner"]]
    return itl.agent(client, name)


def short(name):
    return name.rsplit("/", 1)[-1]


class Records:
    def __init__(self, audit, bounds):
        self.audit, self.bounds = audit, bounds
        self.expect = audit.expect
        self.seen, self.active, self.cuts = {}, {}, {}
        self.branches, self.branch_ids = {}, {}
        self.queues, self.queue_ids, self.positions = {}, {}, Counter()
        self.works, self.rounds, self.sessions = {}, {}, Counter()
        self.grants, self.batches, self.deliveries = {}, {}, {}
        self.people, self.members, self.progress = {}, {}, {}
        self.commission, self.unconfirmed_heads = {}, set()
        self.integration = Integration(self)

    def check(self, rows):
        history = defaultdict(list)
        self.joined = {r["data"]["member"] for r in rows if r["kind"] == "CampaignRound"}
        for row in rows:
            kind, data = row["kind"], row["data"]
            if kind in ("CampaignAdmitted", "CampaignDecision"):
                history[data["campaign"]].append(dict(data, id=row["id"], actor=actor(row)))
            if kind == "CampaignQueueEntry" and data["action"] == "commission":
                require(data["campaign"] not in self.commission)
                self.commission[data["campaign"]] = data["required"]
        # Apply the native pure membership rules. Resolve reservations only
        # against the membership prefix already visible at their own sequence.
        for group in history.values():
            self.cuts.update(queue._cuts(dict(history=group)))
        seq = 0
        for index, row in enumerate(rows):
            kind, data, ident = row["kind"], row["data"], row["id"]
            require(ident not in self.seen and type(row["seq"]) is int)
            self.audit.current = row
            if kind in ("Ref", "Ran", "Line", "Refused"):
                require(ident == f"seen-{index}" and row["seq"] == seq and row["actor"] == {"id": "the rehearsal"})
                self.integration.observation(row)
            else:
                seq += 1
                require(row["seq"] == seq and row["actor"]["id"] != "the rehearsal")
                self.bounds.event(row, actor(row))
                self.event(row)
            self.seen[ident] = row
        self.bounds.end(seq)
        for name, view in self.active.items():
            if view["holds"]:
                self.audit.missing("outstanding-hold")
            if view["outstanding"]:
                self.audit.missing("unsettled-work")
            if view["state"] not in campaigns.TERMINAL:
                self.audit.missing("open-campaign")
            if view["state"] == "closed" and name not in self.integration.acceptances:
                self.audit.missing("missing-admission")
            if name not in self.queues:
                self.audit.missing("absent-queue")
        for batch in self.batches.values():
            if batch["pending"]:
                self.audit.missing("missing-recipient")
        if self.unconfirmed_heads:
            self.audit.missing("unconfirmed-branch-step")
        for item in self.deliveries.values():
            if item["state"] not in ("acknowledged", "withdrawn", "stale", "expired"):
                self.audit.missing("unresolved-delivery")
        self.integration.end()

    def event(self, row):
        k, d, i, user = row["kind"], row["data"], row["id"], actor(row)
        name, action = d.get("campaign"), d.get("action")
        if k in ("CampaignDecision", "CampaignAdmitted", "CampaignBranch"):
            require(i == campaigns.event_id(user, k, d))
        if k == "CampaignAdmitted":
            require(name not in self.active)
            view = self.active[name] = self.cuts[i]
            wanted = self.commission.get(name)
            if wanted:
                require(campaign_queue.commission(d, wanted) == d["frozen"])
            seats = []
            teams = dict.fromkeys(m["team"] for m in view["members"])
            for team in teams:
                for m in campaign_dispatch.recipients(view, team):
                    earlier = self.seen[m["assignment"]]
                    require(earlier["kind"] == "PairAssigned" and earlier["actor"]["owner"] == m["owner"]
                            and all(earlier["data"][field] == m[field] for field in ("seat", "team", "role", "folder", "workspace")))
                    seats.append(m["seat"])
            self.expect("campaign", owner=name, state="admitted", by="dispatcher", manager=d["manager"],
                        generation=1, parent=d["parent"], base=d["base"], check="whole",
                        requires=sorted(map(short, wanted)) if wanted else None)
            self.expect("seats", owner=name, result="taken", seats=seats)
        elif k == "CampaignDecision":
            before = self.active[name]
            require(d["previous"] == before["head"])
            view = self.active[name] = self.cuts[i]
            if action in ("hold", "clear"):
                self.expect("hold", owner=name, revision=d["item"], state="on" if action == "hold" else "off")
            elif action == "release":
                self.expect("seats", owner=name, result="freed",
                            seats=[m["seat"] for m in campaign_dispatch.recipients(before, d["team"])])
            elif action not in ("open", "settle", "reopen"):
                by = "dispatcher" if user == campaigns.DISPATCHER else "manager"
                self.expect("campaign", owner=name, state=view["state"], by=by,
                            **(dict(manager=view["manager"], generation=view["generation"]) if action == "replace" else {}))
        elif k == "CampaignBranch":
            view = self.active[name]
            require(d["previous"] == self.branch_ids.get(name, next(r for r in self.cuts
                    if self.cuts[r]["campaign"] == name)) and d["membership"] == view["head"]
                    and d["generation"] == view["generation"])
            dispatcher = user == campaigns.DISPATCHER
            require(dispatcher or campaigns.owner(user) == view["manager"])
            if action == "retire":
                require(dispatcher and not view["retained"])
                self.audit.missing("retirement-workspace")
            if action == "open":
                require(view["state"] not in campaigns.TERMINAL and d["head"] == view["base"])
            if action in ("advance", "incorporate"):
                require(not dispatcher and not view["holds"] and
                        (view["eligible"] or action == "incorporate" and view["state"] == "consolidating"))
            self.branches[name] = campaign_branches.step(self.branches.get(name), d)
            self.branch_ids[name] = i
            if action in ("advance", "incorporate"):
                self.unconfirmed_heads.add(i)
        elif k == "CampaignQueueEntry":
            self.queue(row, user)
        elif k == "CampaignIntegration":
            self.integration.check(row, user)
        elif k in ("PairAssigned", "PairHandoff", "CampaignRound", "PairMove", "PairMoveChecked"):
            self.pair(row, user)
        elif k in ("DispatchDelivery", "CampaignDelivery", "CampaignDispatch", "CampaignReceipt",
                   "DispatchReceipt", "DispatchApproval", "DispatchDraft", "CampaignPermission"):
            self.messages(row, user)
        else:
            self.audit.missing("unsupported-event")

    def queue(self, row, user):
        d, i = row["data"], row["id"]
        name, action, cut = d["campaign"], d["action"], d["membership"]
        require(cut in self.seen and d.get("previous") == self.queue_ids.get(name) and queue._identity(user, d) == i)
        view = self.cuts[cut]
        require(view["campaign"] == name and view["position"] >= self.positions[name])
        before = self.queues.get(name, campaign_queue.empty(view))
        # The native fold advances a private accumulator in place.
        versions = {t: v["version"] for t, v in before["tasks"].items()}
        state, _, related = queue._apply(before, view, user, d)
        for pos, link in enumerate(related, view["position"] + 1):
            require(link in self.seen and self.cuts[link]["position"] == pos)
        self.bounds.inputs(row, queue._inputs(d, related))
        self.positions[name] = view["position"] + len(related)
        require(self.positions[name] == self.active[name]["position"])
        self.queues[name], self.queue_ids[name] = state, i
        if action == "assign":
            team, number = d["team"], d["round"]
            task, = [t for t in state["tasks"].values() if t.get("held") and t["held"]["work"]["round"] == number]
            work = task["held"]["work"]
            require(work["team"] == team and work["item"] in self.active[name]["outstanding"])
            self.works[work["item"]] = self.rounds[name, team, number] = work
            self.sessions[name, team] += 1
            if self.sessions[name, team] > 1:
                for m in campaign_dispatch.recipients(view, team):
                    self.expect("session", seat=m["seat"], number=self.sessions[name, team])
            self.expect("task", owner=name, state="assigned", pair=team, round=number, by="manager",
                        task=short(work["task"]), needs=[short(n) for n in task["needs"]] or None)
        elif action == "activity" and d["status"] == "active":
            work = self.works[d["item"]]
            require(work["task"] == d["task"])
            self.expect("task", owner=name, task=short(work["task"]), state="active",
                        pair=work["team"], base=work["base"])
        elif action == "input":
            changed = {t for t, v in state["tasks"].items() if v["version"] != versions[t]}
            require(d["task"] in changed)
            for task in sorted(changed, key=lambda t: (t != d["task"], t)):
                self.integration.included[name].pop(task, None)
                self.expect("task", owner=name, task=short(task), state="superseded", by=user["id"],
                            why="its input changed" if task == d["task"] else "it needs what changed")
        elif action == "withdrawn":
            self.audit.missing("withdrawn-work")
        elif action == "review":
            record = self.seen[d["review"]]
            require(record["kind"] == "CampaignIntegration" and record["doc"]["item"] == d["item"]
                    and record["doc"]["revision"] == d["revision"] and record["doc"]["positive"] is True)

    def exchange(self, view, doc):
        """Validate the two ends of a coordination message. It gives nobody a task."""
        op, args = doc["operation"], doc["arguments"]
        target, = doc["recipients"]
        require(doc["assignment"] is None and doc["evidence"])
        terms = self.bounds.grants.get(doc["grant"])
        if not terms:
            self.audit.missing("exchange-origin")
        else:
            require(op in terms["operations"] and terms["membership"] == doc["evidence"][0])
            origin = terms["origin"]
        if op == "parent":
            require(not args and target == dict(owner=view["manager"], seat="manager", role="manager")
                    and doc["sender"] != view["manager"] and (not terms or doc["sender"] == origin["owner"]))
        else:
            require(doc["sender"] == view["manager"] and target["owner"] != view["manager"]
                    and (not terms or target == dict(origin, seat=origin["name"])))
            if op == "summary":
                require(set(args) == {"asof"} and args["asof"] in doc["evidence"]
                        and self.cuts[args["asof"]]["campaign"] == view["campaign"])
            elif "task" in args:
                require(set(args) == {"task", "reason"} and args["reason"] in ("scope", "decision")
                        and args["task"] in self.queues[view["campaign"]]["tasks"])
                require(any(self.seen[e]["kind"] == "CampaignQueueEntry" and
                            self.seen[e]["data"]["campaign"] == view["campaign"] for e in doc["evidence"]))
            else:
                require(set(args) == {"item", "reason"} and args["reason"] in ("scope", "authority", "decision", "uncertain")
                        and self.works[args["item"]]["campaign"] == view["campaign"]
                        and any(self.seen[e]["data"].get("item") == args["item"] for e in doc["evidence"]))

    def replacement(self, data, sent, ident):
        batch, recipient, grant = data["batch"], data["owner"], data["grant"]
        prior = data["previous"]
        require(sent["latest"].get(recipient) == prior and self.deliveries[prior]["state"] == "withdrawn"
                and ident == dispatch.replacement(batch, recipient, prior, grant))
        original = sent["doc"]["grant"]
        if grant != original:
            before, after = (self.bounds.grants.get(g) for g in (original, grant))
            if not before or not after:
                self.audit.missing("replacement-grant")
                return
            earlier = dict(before["commission"], control=after["commission"]["control"])
            require(exact(earlier, after["commission"]) and sent["doc"]["operation"] in after["operations"]
                    and all(exact(before[k], after[k]) for k in ("origin", "objective", "work", "namespace")))

    def messages(self, row, user):
        d, k, i = row["data"], row["kind"], row["id"]
        name, who = d.get("campaign"), row["actor"].get("owner")
        if k == "CampaignPermission":
            require(user == dispatch.OPERATOR and d["action"] in ("approve", "revoke"))
            view = self.active[name]
            opening = d["action"] == "approve"
            prior = self.grants.get(name, (None,))[0]
            witnessed = self.bounds.permission(row, view, prior)
            if opening:
                self.grants[name] = (i, view["generation"])
            else:
                require(self.grants.pop(name))
            self.expect("grant", owner=name, by="Filip", state="open" if opening else "revoked",
                        missing=None if witnessed else "grant-document")
        elif k == "CampaignDispatch":
            view, doc = self.active[name], row["doc"]
            self.bounds.inputs(row, dispatch.inputs(doc))
            require(view["eligible"] and self.grants[name] == (d["grant"], view["generation"])
                    and d["grant"] == doc["grant"] and d["operation"] == doc["operation"]
                    and doc["sender"] == who and who and dispatch.batch_id(doc) == i
                    and key(doc) == d["document"] and set(doc["evidence"]) <= self.seen.keys())
            pending = {s["owner"] for s in doc["recipients"]}
            if doc["operation"] in campaign_dispatch.EXCHANGE:
                self.exchange(view, doc)
                self.batches[i] = dict(pending=pending, work=None, doc=doc, latest={}, campaign=name)
                return
            require(who == view["manager"])
            item = doc["arguments"]["item"]
            work = self.works[item]
            require(exact(dict(doc["assignment"], item=item), work) and item == key(doc["assignment"])
                    and work["campaign"] == name and work["generation"] == view["generation"])
            require(exact(doc["recipients"], campaign_dispatch.recipients(view, work["team"])))
            require(any(self.seen[e]["data"].get("item") == item for e in doc["evidence"]))
            self.bounds.work(doc, work)
            if doc["operation"] != "start":
                self.audit.missing("unverified-operation")
            self.batches[i] = dict(pending=pending, work=work, doc=doc, latest={}, campaign=name)
        elif k == "CampaignDelivery":
            batch, recipient = d["batch"], d["owner"]
            sent, view = self.batches[batch], self.active[name]
            doc, work = sent["doc"], sent["work"]
            require(who == doc["sender"] and sent["campaign"] == name and d["document"] == key(doc)
                    and self.grants[name] == (d["grant"], view["generation"]))
            if "previous" in d:
                self.replacement(d, sent, i)
            else:
                require(recipient in sent["pending"] and d["grant"] == doc["grant"]
                        and i == dispatch.recipient_id(batch, recipient))
                sent["pending"].remove(recipient)
            sent["latest"][recipient] = i
            message = None
            if work:
                message = dict(id=i, owner=name, to=self.people[recipient], what=doc["operation"],
                               about=short(work["task"]), generation=work["generation"], session=self.sessions[name, work["team"]])
            self.deliveries[i] = dict(actor=recipient, sender=who, state=None, item=work and work["item"],
                                      campaign=name, generation=view["generation"], grant=d["grant"], message=message)
        elif k == "DispatchDraft":
            require(who == d["author"])
            self.audit.missing("ordinary-approval-material")
        elif k == "DispatchApproval":
            require(self.seen[d["draft"]]["kind"] == "DispatchDraft" and user == itl.service("dispatch-rehearsal")
                    and i == key(["approval", d["draft"], d["manifest"]]))
        elif k == "DispatchDelivery":
            approval, seat = self.seen[d["batch"]], self.people[d["owner"]]
            require(approval["kind"] == "DispatchApproval" and d["manifest"] == approval["data"]["manifest"]
                    and i == key([approval["data"]["draft"], seat]) and user == actor(approval))
            team = seat.rsplit("-", 1)[0]
            self.deliveries[i] = dict(actor=d["owner"], sender="dispatch-notices", state=None,
                                      message=dict(id=i, owner=team, to=seat, what="message", about=team))
        else:
            delivery, state = d["delivery"], d["result"]
            entry = self.deliveries[delivery]
            private = "item" in entry
            require(private == (k == "CampaignReceipt"))
            require(i == key([dispatch.PREFIX if private else "receipt", delivery, state]))
            if not (private and state == "withdrawn" and user == campaigns.DISPATCHER):
                require((who or user["id"]) == entry["actor" if state in ("read", "acknowledged") else "sender"])
            previous, body = entry["state"], entry["message"]
            require(previous in {
                "attempting": (None,), "accepted": ("attempting",), "offered": ("attempting",),
                "unknown": ("attempting",), "withdrawn": (None, "attempting", "accepted", "unknown") if private else (None,),
                "expired": (None,), "stale": (None,),
                "read": ("attempting", "accepted", "offered", "unknown") if private else
                        (None, "attempting", "accepted", "offered", "unknown"),
                "acknowledged": ("read",),
            }[state])
            if private and state in ("attempting", "read"):
                view = self.active[entry["campaign"]]
                require(view["eligible"] and self.grants[entry["campaign"]] == (entry["grant"], entry["generation"]))
            entry["state"] = state
            if body is None:
                return
            if state == "read":
                if previous in (None, "attempting"):
                    self.expect("message", **body, result="sent")
                self.expect("effect", message=delivery)
            elif state not in ("attempting", "acknowledged"):
                self.expect("message", **body, result={"accepted": "sent", "offered": "sent",
                            "expired": "refused", "stale": "refused"}.get(state, state))

    def pair(self, row, user):
        d, k, i, who = row["data"], row["kind"], row["id"], campaigns.owner(user)
        if k == "PairAssigned":
            seat, number, team = d["seat"], d["round"], d["team"]
            require(i == key(["assignment", seat, team, number]) and self.people.setdefault(who, seat) == seat)
            if self.active and i not in self.joined:
                if d["role"] == "worker":
                    self.expect("task", owner=number, task=number, state="assigned", pair=team)
                self.expect("joined", owner=number, seat=seat, task=number)
            return
        member = d["member"]
        assignment = self.seen[member]
        require(assignment["kind"] == "PairAssigned" and actor(assignment) == user)
        seat = assignment["data"]
        if k == "CampaignRound":
            name = d["campaign"]
            work = self.rounds[name, d["team"], d["round"]]
            require(i == key(["campaign-round", member]) and d["branch"] == self.branch_ids[name]
                    and d["generation"] == self.active[name]["generation"] == work["generation"]
                    and d["base"] == work["base"] and all(d[x] == seat[x] for x in ("team", "seat", "round")))
            pair = campaign_dispatch.recipients(self.active[name], d["team"])
            reads = {v["actor"] for v in self.deliveries.values() if v.get("item") == work["item"]
                     and v["state"] in ("read", "acknowledged")}
            require({m["owner"] for m in pair} == reads and who in reads)
            self.members[member] = work
            self.expect("joined", owner=name, seat=d["seat"], task=short(work["task"]))
        elif k == "PairHandoff":
            self.progress[member] = row
            state, number = d["state"], seat["round"]
            if d.get("report"):
                require(row.get("doc") and digest(row["doc"]["text"].encode()) == d["digest"] == d["report"]["id"])
            if state == "closed":
                require(i == key(["closed", member]))
                work = self.members.get(member)
                if work or self.active:
                    self.expect("closed", owner=work["campaign"] if work else number, seat=seat["seat"],
                                task=short(work["task"]) if work else number)
            elif member not in self.members and self.active and state == "reviewed":
                verdict = row["doc"]["text"].strip()
                require(seat["role"] == "reviewer" and verdict in ("yes", "no"))
                self.expect("review", owner=number, task=number, revision=d["revision"], base=d["base"], verdict=verdict)
                if verdict == "yes":
                    self.expect("task", owner=number, task=number, pair=seat["team"], state="reviewed",
                                revision=d["revision"], base=d["base"])
