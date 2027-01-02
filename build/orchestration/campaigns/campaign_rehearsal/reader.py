"""From the records of the real parts to the facts that the judge reads. Each fact names the record it comes from, and nothing is filled in.

A source is a record of the throwaway journal or of the writer, with its document: id, seq or nth, kind, actor, data and doc. Some kinds come from the
rehearsal itself, because no part records them: `Ref`, where a private branch stands in Git, `Line`, a movement of the line, `Ran`, a check that ran again without
a record, `Outcomes`, what Q112 answers about each contribution, `Kept`, which private revisions Git can still show, `Decisions`, what is open in the queue,
`Answer`, what the writer says to a return that is over, `Grant`, a global stop or a grant whose messages are used up, `Trouble`, what the rehearsal put in, and `Refused`, a call that a part refused, with what it would have done.

The reader believes no summary that it can work out itself, and it follows each reference. A record that nobody here knows stops it, and so do two records
that can't both be true. So a run with a damaged record is never judged by halves.
"""
from __future__ import annotations

from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import campaign_admission as admission, campaign_integration as integration, campaign_queue as queue
from .facts import PERSON

DISPATCHER, OPERATOR = "campaign-fixture-dispatcher", "campaign-trial-operator"
WRITER, NOTICES, OWN = "campaign-return-fixture", "dispatch-notices", "the rehearsal"  # who answers for a return, who sends ordinary messages, and who looks at Git
RECEIPTS = "campaign-receipts"  # who tells the queue what the records of the messages and of the pairs say
SEEN = ("Ref", "Line", "Ran", "Outcomes", "Kept", "Decisions", "Answer", "Grant", "Trouble", "Begins", "Cannot", "Refused")  # the kinds of the rehearsal itself
# What needs no fact, because another record says the same or it changes nothing that the judge asks about.
QUIET = {
    "CampaignDecision": {"settle", "reopen"},                                                   # the queue and the integration say what these are about
}
RECEIPT = ("submission", "attempt", "before", "after", "candidate", "descriptor")  # what the evidence of an acceptance says
SILENT = ("PairMove", "PairMoveChecked", "DispatchDraft", "LandingRecordStarted")
CHAINED = ("CampaignBranch", "CampaignDecision", "CampaignQueueEntry")  # each names the one before it, and the first one the admission


# Who may write what. Of everything else the facts say who it was, and the judge decides.
MANAGER = {"CampaignBranch": {"open", "advance", "incorporate"}, "CampaignDecision": {"open"}, "CampaignIntegration": {"trial", "advance", "freeze"},
           "CampaignQueueEntry": {"commission", "plan", "depend", "discover", "assign", "block", "resume", "accept", "reconcile", "correction", "finish"}}
OTHERS = {DISPATCHER: {"CampaignDecision": {"hold", "clear", "release", "reopen"}, "CampaignIntegration": {"start", "reopen"}, "CampaignQueueEntry": {"reopen"}},
          "campaign-queue-fixture": {"CampaignQueueEntry": {"branch", "review", "input", "ruling"}}}  # Q111 writes the first two, and the rehearsal the others in Filip's place
# These come together with a decision about the campaign, or with two, and name the state before it.
BEHIND = {"commission": 1, "assign": 1, "accept": 1, "reconcile": 1, "reopen": 1, "finish": 2}
MESSAGE = "campaign/dispatch/v1/"  # the names of messages and receipts begin with it
GIVES = ("start", "follow-up")  # the messages that give out an assignment
HEARD = dict(unknown="delivery", sent="delivery", received="delivery", active="activity") | {"in-review": "activity"}  # what the queue calls each step of an assignment
READ = {"read", "acknowledged"}


class Unknown(ValueError):
    """A record that this reader can't read. Leaving it out silently could hide what went wrong."""


class Contradiction(Unknown):
    """Two records that can't both be true, or one that refers to nothing."""


def about(round_):
    """The work of an ordinary round. No record names it, so the rehearsal names each round after its work, and a second one `time.2`."""
    return round_.partition(".")[0]


def need(condition, why):
    if not condition:
        raise Contradiction(why)


def short(task):
    """`time` for `harbour/task/time`."""
    return task.rpartition("/")[2]


def place(one):
    return dict(ref=one["id"], seq=one.get("seq"))


def progress(trail):
    """The steps that the records of one assignment make true, each with how many of these records it takes. The queue hears of them in this order."""
    now, did, steps = {}, set(), []
    for count, (_, role, kind, state) in enumerate(trail, 1):
        if kind == "delivery":
            now[role] = state
        elif role == "worker":
            did.add(state)
        both = {now.get("worker"), now.get("reviewer")}
        for status, after, holds in (("unknown", ("assigned", "sent"), "unknown" in both), ("sent", ("assigned", "unknown"), both <= {"accepted", *READ}), ("received", ("sent",), both <= READ),
                                     ("active", ("received",), did & {"working", "testing", "handoff"}), ("in-review", ("active",), "handoff" in did)):
            if holds and (steps[-1][0] if steps else "assigned") in after:
                steps.append((status, count))
    return steps


class Campaign:
    """What the later records of one campaign refer to."""

    def __init__(self, name, data):
        self.name, self.manager, self.generation, self.people = name, data["manager"], 1, data["members"]
        self.terms = {name: data[name] for name in ("campaign", "parent", "edition", "frozen")}
        self.seats = {one["owner"]: one["seat"] for one in data["members"]}
        self.teams = {}
        for one in data["members"]:
            self.teams.setdefault(one["team"], {})[one["role"]] = one["seat"]
        self.before, self.state, self.tip = None, "admitted", data["base"]  # tip: where the queue believes the branch to be
        self.needs, self.opened, self.attempts, self.reviewer, self.asked = {}, {}, {}, None, {}
        self.work, self.count = {}, {}           # the assignment of each round, and how many each pair has had
        self.trials, self.freezes, self.reviews, self.accepted, self.step = {}, {}, {}, {}, None
        self.verdicts, self.required = {}, None  # those about the whole, and what the queue was commissioned with
        self.private, self.landed = set(), {}    # its own revisions, and where the line stands after each accepted return
        self.sent, self.accepts = {}, {}         # the attempt of each return as it was sent, and the writer's receipt for it
        self.open = None                         # what is left, once somebody has looked
        self.decided, self.tried = {}, None                         # the last decision about it, and the trial of the last step
        self.answers, self.reopened = {}, (None, {})                # what the writer said last about each return, and the last reopening
        self.states, self.moves, self.taken = [], [], set()         # all of them, those about its branch, and the reviews whose contribution got onto the branch
        self.inside = set()                                         # every contribution in the branch, also an older version of one
        self.connected, self.grant, self.begun = False, None, None  # whether the queue hears from Q146, the grant that counts now, and the start of the private integration
        self.versions, self.version, self.placed = {}, {}, {}       # how often the input of a task has changed, and by assignment, as of which version and where it was given out
        self.trails, self.heard, self.closes, self.joined = {}, {}, {}, set()  # by assignment: its records in their order, how many steps the queue has heard of, who has joined and closed

    def stands(self, back=0):
        """The last decision about the branch, or one before it."""
        return self.moves[-1 - back] if len(self.moves) > back else dict(id=None, data={})

    def owner(self, seat):
        return next(owner for owner, one in self.seats.items() if one == seat)


class Reader:
    def __init__(self, sources):
        self.sources, self.facts, self.campaigns = list(sources), [], {}
        self.batches, self.deliveries, self.members, self.carries = {}, {}, {}, {}
        self.people, self.rounds, self.handed = {}, {}, {}  # which seat an owner has, each round that a seat joined, each report
        self.signed = {}                                    # the parts of each approved ordinary message: for whom, and which landings it waits for
        self.at_work, self.begun = {}, False                # the ordinary round that a seat is in now. What was there before the story begins is no part of it
        self.last, self.names, self.sent = {}, {}, {}       # the last record of each chain, one name for each session, and the last message of each kind to somebody
        self.asked, self.returns = {}, {}                   # what the writer was asked for, and which freeze belongs to a submission
        self.landed, self.turned = {}, {}                   # who has moved the line to where, with the writer's own words for it, and the record that refused an attempt

    @property
    def story(self):
        return self.begun or bool(self.campaigns)

    def tell(self, source, kind, **fact):
        self.facts.append({"kind": kind, **{name: value for name, value in fact.items() if value is not None}, "ref": source["id"]})

    def who(self, campaign, actor):
        """The word for whoever made a record. The operator's signature stands for Filip."""
        name = actor.get("id")
        return {DISPATCHER: "dispatcher", OPERATOR: PERSON}.get(name) or ("manager" if actor.get("owner") == campaign.manager else campaign.seats.get(actor.get("owner"), name))

    def read(self):
        for source in self.sources:
            kind, action = source["kind"], source["data"].get("action")
            if kind in CHAINED:
                self.chained(source)
            need((kind in SEEN) == (source["actor"].get("id") == OWN), f"{kind} comes from somebody else")
            if kind not in SEEN:
                self.belongs(source)
            if action in QUIET.get(kind, ()) or kind in SILENT:
                continue
            if not hasattr(type(self), kind):
                raise Unknown(f"nobody reads {kind} {action or ''}".strip())
            getattr(self, kind)(source)
        for name, campaign in self.campaigns.items():  # the journal can know of an acceptance before the writer's record is read
            for subject, line in campaign.landed.items():
                need(found := self.landed.get(line), f"{name} counts as landed, and the writer has no record of it")
                need(found == dict(by=subject, before=campaign.freezes[subject]["base"], attempt=campaign.sent[subject], landing=campaign.accepts[subject]["descriptor"]),
                     f"{name} counts as landed, and the writer's record is about something else")
        return self.facts

    def belongs(self, one):
        """What every record has to say, whatever it is about: who wrote it, the document it names, and the state of the campaign as of which it was written."""
        kind, data, actor, action = one["kind"], one["data"], one["actor"], one["data"].get("action")
        if owner := actor.get("owner"):
            need(self.names.setdefault(owner, actor["id"]) == actor["id"], f"one session has two names, {self.names[owner]} and {actor['id']}")
        if "document" in data and "doc" in one:
            need(key({name: value for name, value in one["doc"].items() if name != "said"}) == data["document"], f"the document of a {kind} is another one than it names")
        campaign = self.campaigns.get(data.get("campaign"))
        if not campaign or kind == "CampaignAdmitted":
            return
        need(data.get("generation", campaign.generation) == campaign.generation, f"a {kind} of {campaign.name} is from the time of another manager")
        if "membership" in data:
            need(data["membership"] == campaign.states[-1 - (BEHIND.get(action, 0) if kind == "CampaignQueueEntry" else 0)], f"a {kind} of {campaign.name} belongs to an earlier state of the campaign")
        if action in MANAGER.get(kind, ()):
            self.by_manager(one)
        for name, writes in OTHERS.items():
            need(action not in writes.get(kind, ()) or actor.get("id") == name, f"the {action} of {campaign.name} is by {actor.get('id')}")
        if kind == "CampaignDecision":
            need(action != "settle" or DISPATCHER == actor.get("id") or actor.get("owner") == campaign.manager, f"the settle of {campaign.name} is by {actor.get('id')}")
            campaign.states.append(one["id"])
            campaign.decided = data

    def chained(self, one):
        """Also a record that needs no fact has to be there."""
        name = one["data"]["campaign"]
        need(name in self.campaigns, f"{name} was never admitted")
        before = self.last.get((one["kind"], name))
        if one["data"].get("action") != "commission" or before:  # the queue begins with its commission
            need(one["data"].get("previous") == (before or self.campaigns[name].admitted), f"a {one['kind']} of {name} is missing before {one['id'][:12]}")
        self.last[one["kind"], name] = one["id"]

    # Q107, who takes part and in which phase it is.

    def CampaignAdmitted(self, one):
        data = one["data"]
        campaign = self.campaigns[data["campaign"]] = Campaign(data["campaign"], data)
        campaign.admitted = one["id"]
        campaign.states.append(one["id"])
        wanted = next((later["data"]["required"] for later in self.sources if later["kind"] == "CampaignQueueEntry" and later["data"]["campaign"] == campaign.name
                       and later["data"]["action"] == "commission"), None)
        if wanted is not None:  # the admission has only their digest
            need(queue.commission(data, wanted) == data["frozen"], f"{campaign.name} was admitted for something else than its queue says")
            campaign.required = wanted
        self.tell(one, "campaign", owner=campaign.name, state="admitted", by=self.who(campaign, one["actor"]), manager=campaign.manager, generation=1, parent=data["parent"],
                  base=data["base"], check="whole", requires=sorted(map(short, wanted)) if wanted is not None else None)
        self.tell(one, "seats", owner=campaign.name, seats=[seat for team in campaign.teams.values() for seat in (team["worker"], team["reviewer"])], result="taken")

    def CampaignDecision(self, one):
        data = one["data"]
        campaign, action = self.campaigns[data["campaign"]], data["action"]
        more = {}
        if action == "open":
            campaign.opened[data["evidence"]] = data
            return
        if action in ("hold", "clear"):
            return self.tell(one, "hold", owner=campaign.name, revision=data["item"], state="on" if action == "hold" else "off")
        if action == "release":
            team = campaign.teams[data["team"]]
            return self.tell(one, "seats", owner=campaign.name, seats=[team["worker"], team["reviewer"]], result="freed")
        if action == "pause":
            campaign.before = campaign.state
        if action == "replace":
            campaign.manager, campaign.generation = data["replacement"], campaign.generation + 1
            more = dict(manager=campaign.manager, generation=campaign.generation)
        states = {"start": "active", "pause": "paused", "replace": "paused", "resume": campaign.before, "consolidate": "consolidating", "close": "closed", "abandon": "abandoned"}
        if action not in states:
            raise Unknown(f"nobody reads the decision {action}")
        campaign.state = states[action]
        if action in ("close", "abandon"):  # the decision itself names neither the receipt nor what is left. What somebody looked up before it does
            more = dict(receipt=next(iter(campaign.landed), None), open=campaign.open, why=f"see {data['evidence'][:12]}")
        self.tell(one, "campaign", owner=campaign.name, state=campaign.state, by=self.who(campaign, one["actor"]), **more)

    # Q108, what is sent, and the ordinary messages beside it.

    def CampaignPermission(self, one):
        campaign, action = self.campaigns[one["data"]["campaign"]], one["data"]["action"]
        if action not in ("approve", "revoke"):
            raise Unknown(f"nobody reads the permission {action}")
        campaign.grant = one if action == "approve" else None
        self.tell(one, "grant", owner=campaign.name, state="open" if action == "approve" else "revoked", by=self.who(campaign, one["actor"]))

    def CampaignDispatch(self, one):
        self.batches[one["id"]] = one["doc"]
        self.by_sender(one, one["doc"])
        doc, campaign = one["doc"], self.campaigns[one["data"]["campaign"]]
        need(one["data"]["operation"] == doc["operation"] and campaign.grant and one["data"]["grant"] == doc["grant"] == campaign.grant["id"], f"a message of {campaign.name} says something else than its text, or goes out under another grant")
        if said := doc["assignment"]:
            self.fits(said, work := self.work(campaign.name, said["team"], said["round"]), "a message")
            need(doc["arguments"]["item"] == work["item"] and doc["recipients"] == [member for member in campaign.people if member["team"] == work["team"]], f"a message about {said['round']} names another assignment or other people")
            if doc["operation"] in GIVES:
                need(work["item"] not in campaign.trails, f"{said['round']} is given out by two messages")
                campaign.trails[work["item"]] = [(place(one), None, "message", doc["operation"])]
            if doc["operation"] == "close":
                need(doc["arguments"]["after"]["local"] in campaign.taken and campaign.reviews[doc["arguments"]["after"]["local"]]["work"] is work, f"a message closes {said['round']}, whose contribution isn't on the branch")

    def by_sender(self, one, doc):
        need(one["actor"].get("owner") == doc["sender"], f"a {one['kind']} comes from somebody else than it says")
        if doc["operation"] != "parent":  # the only message that comes from above the manager
            self.by_manager(one)

    def by_manager(self, one):
        campaign = self.campaigns[one["data"]["campaign"]]
        need(one["actor"].get("owner") == campaign.manager, f"a {one['kind']} of {campaign.name} isn't by its manager")

    def CampaignDelivery(self, one):
        data, doc = one["data"], self.batches[one["data"]["batch"]]
        self.by_sender(one, doc)
        campaign = self.campaigns[data["campaign"]]
        need(not doc["assignment"] or campaign.seats.get(data["owner"]) in campaign.teams[doc["assignment"]["team"]].values(), f"a message of {campaign.name} goes to somebody else")
        self.addressed(one, data, doc, campaign)
        if work := doc["assignment"]:  # the others go to the parent and give nobody work
            owner = data["owner"]
            self.deliveries[one["id"]] = dict(owner=owner, sender=campaign.manager), dict(id=one["id"], owner=campaign.name, to=campaign.seats[owner], what=doc["operation"], about=short(work["task"]),
                                                                generation=work["generation"], session=campaign.count.get(work["team"], 1))
            if doc["operation"] in GIVES:
                self.carries[one["id"]] = campaign, self.work(campaign.name, work["team"], work["round"])["item"], self.role(campaign, work["team"], campaign.seats[owner])
                self.trace(one, *self.carries[one["id"]], "delivery", "pending")

    def addressed(self, one, data, doc, campaign):
        """A message to one seat, or the replacement of one that was withdrawn. Its name says which. Only a replacement may go out under a later grant."""
        before, slot = data.get("previous"), (data["batch"], data["owner"])
        need(data["document"] == key(doc) and campaign.grant and data["grant"] == (campaign.grant["id"] if before else doc["grant"]), f"a CampaignDelivery of {campaign.name} has another text or grant than its message")
        need(self.sent.get(slot) == before and one["id"] == key([MESSAGE, "retry", *slot, before, data["grant"]] if before else [MESSAGE, *slot]), "a message is sent twice, or replaces another one than it says")
        self.sent[slot] = one["id"]

    def CampaignReceipt(self, one):
        need(one["id"] == key([MESSAGE, one["data"]["delivery"], one["data"]["result"]]), "a receipt has the name of another one")
        self.received(one)
        if carried := self.carries.get(one["data"]["delivery"]):
            self.trace(one, *carried, "delivery", one["data"]["result"])

    @staticmethod
    def role(campaign, team, seat):
        return next(role for role, one in campaign.teams[team].items() if one == seat)

    # Q146, from which the queue hears of messages and work.

    def CampaignReceiptConnection(self, one):
        data = one["data"]
        campaign = self.campaigns.get(data["campaign"])
        need(campaign and one["actor"].get("id") == DISPATCHER and one["id"] == key([one["kind"], data]), "a queue is connected by somebody who can't, or to nothing")
        need(not campaign.connected and not campaign.work, f"the queue of {campaign.name} is connected twice, or after its first assignment")
        need(campaign.grant and (data["grant"], data["queue"], data["integration"]) == (
             campaign.grant["id"], self.last.get(("CampaignQueueEntry", campaign.name)), campaign.begun),
             f"the queue of {campaign.name} is connected to something else than its own records")
        campaign.connected = True

    @staticmethod
    def trace(one, campaign, item, role, kind, state):
        """One more record of this assignment. What a seat does before it has read the message counts for nothing."""
        trail = campaign.trails.get(item, [])
        if kind == "delivery" or any(who == role and how in READ for _, who, _, how in trail):
            trail.append((place(one), role, kind, state))

    def heard(self, one, campaign, work):
        """A step that the queue takes over from Q146. Which records it has to rest on is worked out here once more, up to the one that made it true."""
        data, item, trail = one["data"], work["item"], campaign.trails.get(work["item"])
        need(campaign.connected == ("observed" in data) == (one["actor"]["id"] == RECEIPTS), f"the queue of {campaign.name} hears of {work['round']} from somebody who can't know it")
        if not campaign.connected:
            return
        if data["action"] == "withdrawn":
            seen = self.stops(campaign, work, trail)
        else:
            nth = campaign.heard[item] = campaign.heard.get(item, 0) + 1
            status, count = (progress(trail or []) + [(None, 0)] * nth)[nth - 1]
            need(status == data["status"] and HEARD.get(status) == data["action"], f"the queue counts {work['round']} as {data['status']}, and its records don't say so")
            seen = [where for where, *_ in trail[:count]]
        need(data["observed"] == seen, f"the queue counts {work['round']} as {data.get('status', 'withdrawn')} because of other records than its own")
        need(data.get("taskVersion") == campaign.version[item], f"the queue hears of {work['round']} for another version of its task")
        if trail:  # the digest for an assignment that never went out has the state of the journal in it, which no record repeats
            fields = {name: data[name] for name in ("item", "task", "observed", "taskVersion", "status") if name in data}
            need(data["reason"] == key(["campaign-receipt/v1", work, data["action"], fields]), f"the reason for a step of {work['round']} belongs to something else")

    @staticmethod
    def stops(campaign, work, trail):
        """What shows that nobody works on an assignment any more: whoever has read it or joined has closed, and a message that nobody has read is withdrawn."""
        item, proofs = work["item"], []
        for role in ("worker", "reviewer"):
            sent = [(where, state) for where, who, kind, state in trail or () if (who, kind) == (role, "delivery")]
            read = any(state in READ for _, state in sent)
            if read or (item, role) in campaign.joined:
                need((item, role) in campaign.closes, f"{work['round']} is taken back, and its {role} hasn't closed")
                proofs.append(campaign.closes[item, role])
            if trail and not read:
                need(sent and sent[-1][1] == "withdrawn", f"{work['round']} is taken back, and its message to the {role} isn't")
                proofs.append(sent[-1][0])
        proofs.sort(key=lambda where: where["seq"])
        if trail:
            return [trail[0][0], *proofs]
        need(campaign.grant, f"{work['round']} is taken back without a grant")
        return sorted([campaign.placed[item], place(campaign.grant), *proofs], key=lambda where: where["seq"])

    def DispatchDelivery(self, one):
        """An ordinary message is free text, so nobody can say what it asks for."""
        seat = self.people.get(owner := one["data"]["owner"])
        need(seat, "an ordinary message goes to somebody who never joined")
        round_ = self.at_work.get(seat) or seat.rpartition("-")[0]  # its round, or only the pair
        part = next((part for part in self.signed.get(one["data"]["batch"], ()) if seat in part["members"]), None)
        need(part, "an ordinary message that nobody has approved")
        for revision in part["landed"] if seat == part["members"][0] else ():
            self.tell(one, "task", owner=round_, task=about(round_), state="blocked", pair=seat.rpartition("-")[0], after=revision, why="it waits for the line")
        self.deliveries[one["id"]] = dict(owner=owner, sender=NOTICES), dict(id=one["id"], owner=round_, to=seat, what="message", about=about(round_))

    def DispatchReceipt(self, one):
        self.received(one)

    def received(self, one):
        found, result = self.deliveries.get(one["data"]["delivery"]), one["data"]["result"]
        if not found:
            need(one["kind"] == "CampaignReceipt" and any(row["kind"] == "CampaignDelivery" and row["id"] == one["data"]["delivery"] for row in self.sources), "a receipt for no message")
            return  # one to the parent
        sent, row = found
        if result in ("read", "acknowledged"):
            need(one["actor"].get("owner") == sent["owner"], f"somebody else reads the message to {row['to']}")
        else:
            need(sent["sender"] in (one["actor"].get("owner"), one["actor"]["id"]) or (result, one["actor"]["id"]) == ("withdrawn", DISPATCHER), f"somebody else says what became of the message to {row['to']}")
        if result in ("attempting", "acknowledged"):
            return
        if result != "read" or "result" not in row:  # a message can be read before its sender knows that it went out
            row["result"] = {"accepted": "sent", "offered": "sent", "read": "sent", "stale": "refused", "expired": "refused"}.get(result, result)
            self.tell(one, "message", **row)
        if result == "read":
            self.tell(one, "effect", message=row["id"])

    # The rounds, private ones of Q109 and ordinary ones.

    def PairAssigned(self, one):
        """The records of an ordinary round name no task, so the round stands for it. One of a campaign has a record of its own, one from before any campaign is over."""
        data, owner = one["data"], one["actor"]["owner"]
        need(self.people.setdefault(owner, data["seat"]) == data["seat"], f"one session has two seats, {self.people[owner]} and {data['seat']}")
        self.rounds[one["id"]] = dict(data, owner=owner, id=one["id"], seq=one.get("seq"))
        if not self.story or any(row["kind"] == "CampaignRound" and row["data"]["member"] == one["id"] for row in self.sources):
            return
        if data["role"] == "worker":
            self.tell(one, "task", owner=data["round"], task=about(data["round"]), state="assigned", pair=data["team"])
        self.tell(one, "joined", owner=data["round"], seat=data["seat"], task=about(data["round"]))
        self.at_work[data["seat"]] = data["round"]
        self.pair(one, data, "taken", all)

    def pair(self, one, data, result, how):
        """An ordinary round has the pair from the join of the second partner until neither of them is in it any more."""
        seats = [f"{data['team']}-W", f"{data['team']}-R"]
        if how(self.at_work.get(seat) == data["round"] for seat in seats):
            self.tell(one, "seats", owner=data["round"], seats=seats, result=result)

    def CampaignRound(self, one):
        data, joined = one["data"], self.rounds.get(one["data"]["member"], {})
        campaign, work = self.campaigns[data["campaign"]], self.work(data["campaign"], data["team"], data["round"])
        need(all(joined.get(name) == data[name] for name in ("seat", "team", "round")) and campaign.seats.get(joined["owner"]) == data["seat"], f"{data['seat']} isn't who joined {data['round']}")
        member = next(one for one in campaign.people if one["owner"] == joined["owner"])
        need(one["actor"].get("owner") == joined["owner"], f"somebody else says that {data['seat']} joins {data['round']}")
        need(all(joined.get(name) == member[name] for name in ("role", "folder", "workspace")), f"{data['seat']} joins {data['round']} in another role or place than the campaign admitted")
        need((data["base"], data["branch"], one["id"]) == (work["base"], campaign.stands()["id"], key(["campaign-round", data["member"]])), f"{data['seat']} joins {data['round']} on something else than it was given")
        self.members[data["member"]] = dict(data, work=work)
        role = self.role(campaign, data["team"], data["seat"])
        campaign.joined.add((work["item"], role))
        for record in (joined, one):
            self.trace(record, campaign, work["item"], role, "round", "joined")
        self.tell(one, "joined", owner=campaign.name, seat=data["seat"], task=short(work["task"]))

    def PairHandoff(self, one):
        data, state = one["data"], one["data"]["state"]
        self.handed[one["id"]] = one
        round_ = self.rounds.get(data["member"])
        need(round_ and round_["owner"] == one["actor"].get("owner"), "a report by somebody who isn't in that round")
        if state not in ("working", "waiting", "testing", "blocked", "incomplete", "handoff", "reviewed", "closed"):
            raise Unknown(f"nobody reads the report {state}")
        need(state != "closed" or (data["phase"], one["id"]) == (round_["round"], key(["closed", data["member"]])), f"{round_['seat']} closes {round_['round']} under another name")
        if found := self.members.get(data["member"]):
            self.reported(one, found)
            if state == "closed":
                self.tell(one, "closed", owner=found["campaign"], seat=found["seat"], task=short(found["work"]["task"]))
        elif state == "closed" and self.at_work.get(round_["seat"]) == round_["round"]:  # and not a round from before the story
            self.tell(one, "closed", owner=round_["round"], seat=round_["seat"], task=about(round_["round"]))
            self.at_work.pop(round_["seat"], None)
            self.pair(one, round_, "freed", lambda still: not any(still))
        elif self.story and state == "reviewed":  # the text of the report says yes or no, its record doesn't
            if (verdict := one["doc"]["text"].strip()) not in ("yes", "no"):
                raise Unknown(f"nobody can tell what the review of {round_['round']} says")
            given = [row["data"] for row in self.handed.values() if row["data"]["state"] == "handoff" and (by := self.rounds[row["data"]["member"]])["team"] == round_["team"] and by["round"] == round_["round"]]
            need(given and all(given[-1][name] == data[name] for name in ("revision", "base")), f"the review of {round_['round']} is about something else than was handed over")
            self.tell(one, "review", owner=round_["round"], task=about(round_["round"]), revision=data["revision"], base=data["base"], verdict=verdict)
            if verdict == "yes":
                self.tell(one, "task", owner=round_["round"], task=round_["round"], state="reviewed", pair=round_["team"], revision=data["revision"], base=data["base"])

    def reported(self, one, member):
        """A report of a pair in a campaign. One in another phase was made by itself, and a final one about another base or without a revision is no work on this assignment."""
        data, work, campaign = one["data"], member["work"], self.campaigns[member["campaign"]]
        role = self.role(campaign, member["team"], member["seat"])
        by_hand = data.get("phase") == work["phase"] and one["id"] != key(["begun", data["member"]])
        if data["state"] == "closed":
            campaign.closes[work["item"], role] = place(one)
        if data["state"] not in ("handoff", "reviewed") or by_hand and data.get("report") and data.get("base") == work["base"] and data.get("revision") not in (None, work["base"]):
            self.trace(one, campaign, work["item"], role, "work" if by_hand else "report", data["state"] if by_hand else None)

    def CampaignBranch(self, one):
        """What was decided about the branch. The integration says why, and `Ref` where the branch really stands."""
        campaign, action = self.campaigns[one["data"]["campaign"]], one["data"]["action"]
        if action not in MANAGER["CampaignBranch"]:
            raise Unknown(f"nobody reads the branch's {action}")
        need((action == "open") == (not campaign.moves) and (campaign.moves or one["data"]["head"] == campaign.tip), f"the branch of {campaign.name} begins somewhere else than the campaign")
        campaign.moves.append(one)

    # Q110, the tasks.

    def work(self, campaign, team, round_):
        found = self.campaigns[campaign].work.get((team, round_))
        need(found, f"nobody has given {team} the round {round_}")
        return found

    @staticmethod
    def fits(said, work, what):
        need(all(said.get(name) == value for name, value in work.items() if name != "item" or "item" in said), f"{what} doesn't fit the assignment of {work['round']}")

    def given(self, campaign, data):
        """What the queue has given to this pair. Its record names no task, but the decision before it has the digest of the whole assignment. Only one task fits that."""
        opened = campaign.opened.get(data["reason"])
        need(opened and (opened["team"], opened["previous"]) == (data["team"], data["membership"]), f"nobody has opened the assignment of {data['round']}")
        for task in campaign.needs:
            for attempt in range(1, campaign.attempts.get(task, 0) + 2):
                work = dict(campaign.terms, version=1, manager=campaign.manager, generation=campaign.generation, membership=data["membership"], attempt=attempt, base=campaign.tip,
                            task=queue.task_id(campaign.name, task), team=data["team"], round=data["round"], phase=data["phase"])
                if key(work) == opened["item"]:
                    campaign.attempts[task] = attempt
                    return dict(work, item=opened["item"])
        raise Contradiction(f"no task fits the assignment of {data['round']}")

    def CampaignQueueEntry(self, one):
        data = one["data"]
        campaign, action = self.campaigns[data["campaign"]], data["action"]
        if action in ("plan", "discover"):
            for spec in data["specs"]:
                campaign.needs[short(spec["task"])] = [short(need) for need in spec["needs"]]
            if data.get("scope") == "uncertain":  # it waits until Filip has said whether it belongs to the campaign
                campaign.asked[data["reason"]] = short(data["specs"][0]["task"])
                self.tell(one, "question", id=data["reason"], owner=campaign.name, about=campaign.asked[data["reason"]], state="open")
        elif action == "depend":
            campaign.needs[short(data["task"])] = [short(need) for need in data["needs"]]
            self.changed(campaign, short(data["task"]))
        elif action == "assign":
            number = campaign.count[data["team"]] = campaign.count.get(data["team"], 0) + 1
            for seat in campaign.teams[data["team"]].values() if number > 1 else ():
                self.tell(one, "session", seat=seat, number=number)
            need((data["team"], data["round"]) not in campaign.work, f"{data['round']} is given out twice")
            work = campaign.work[data["team"], data["round"]] = self.given(campaign, data)
            task = short(work["task"])
            campaign.version[work["item"]], campaign.placed[work["item"]] = campaign.versions.get(task, 1), place(one)
            self.tell(one, "task", owner=campaign.name, task=task, state="assigned", pair=data["team"], round=data["round"], by=self.who(campaign, one["actor"]), needs=campaign.needs.get(task) or None)
        elif action in ("delivery", "activity", "withdrawn"):
            work = next((work for work in campaign.work.values() if (work["task"], work["item"]) == (data["task"], data["item"])), None)
            need(work, "the queue sees work on something that nobody has given out")
            self.heard(one, campaign, work)
            if data.get("status") == "active":
                joined = next((row["base"] for row in self.members.values() if row["work"] is work and row["seat"].endswith("-W")), None)
                self.tell(one, "task", owner=campaign.name, task=short(data["task"]), state="active", pair=work["team"], base=joined, needs=campaign.needs.get(short(data["task"])) or None)
        elif action == "block":  # what a manager may settle alone is a delay. Everything else is Filip's
            campaign.asked[data["reason"]] = short(data["task"])
            holder = next((work["team"] for work in reversed(campaign.work.values()) if work["task"] == data["task"]), None)
            self.tell(one, "task", owner=campaign.name, task=short(data["task"]), state="blocked", pair=holder, why=data["issue"], by=self.who(campaign, one["actor"]))
            self.tell(one, "question", id=data["reason"], owner=campaign.name, about=short(data["task"]), state="open")
        elif action in ("resume", "ruling"):
            need(campaign.asked.get(data["decision"]) == short(data["task"]), "an answer to no question")
            if data.get("answer") not in (None, "retain"):
                raise Unknown(f"nobody reads the answer {data['answer']}")
            self.tell(one, "question", id=data["decision"], owner=campaign.name, about=campaign.asked[data["decision"]], state="answered", by=PERSON if action == "ruling" else "manager")
        elif action == "reconcile":
            work = next((work for work in campaign.work.values() if work["item"] == data["item"]), None)
            need(work, "the queue takes back what nobody has given out")
            need((campaign.decided["action"], campaign.decided.get("item"), campaign.decided["evidence"], data["task"]) == ("settle", work["item"], data["reason"], work["task"]), "the queue takes back something else than was decided")
            self.tell(one, "task", owner=campaign.name, task=short(work["task"]), state="superseded", pair=work["team"], why="the assignment is taken back", by=self.who(campaign, one["actor"]))
        elif action in ("review", "accept", "correction", "branch", "finish"):
            self.follows(data, campaign, action)
        elif action == "reopen":
            same = {name: data[name] for name in ("task", "team", "trial", "failure", "mainline", "expectedBase", "disposition")}
            need((campaign.decided["action"], campaign.decided["evidence"], data["reason"], data["tip"]) == ("reopen", campaign.reopened[0], campaign.reopened[0], campaign.tip)
                 and all(campaign.decided[name] == campaign.reopened[1][name] == value for name, value in same.items()), "the queue reopens something else than was decided")
            campaign.inside.discard(key(campaign.accepted.get(short(data["task"]))))  # it is still in the branch, and doesn't count any more
            campaign.versions[short(data["task"])] = campaign.versions.get(short(data["task"]), 1) + 1  # Q111 says what is reopened, and why
        elif action == "input":
            for task in sorted(self.changed(campaign, short(data["task"])), key=lambda task: (task != short(data["task"]), task)):
                campaign.accepted.pop(task, None)
                self.tell(one, "task", owner=campaign.name, task=task, state="superseded", why="its input changed" if task == short(data["task"]) else "it needs what changed", by=self.who(campaign, one["actor"]))
        elif action != "commission":
            raise Unknown(f"nobody reads the queue's {action}")

    @staticmethod
    def follows(data, campaign, action):
        """The queue repeats what the integration has recorded, so it needs no fact. But it has to say the same."""
        if action == "branch":
            need((data["tip"], set(data["included"]), data["reason"]) == (campaign.tip, campaign.inside, campaign.tried), f"the queue of {campaign.name} has another branch than the integration")
        elif action == "finish":
            need((campaign.decided["action"], campaign.decided["evidence"]) == ("consolidate", data["reason"]), f"the queue of {campaign.name} finishes without the decision")
        else:
            work = next((work for work in campaign.work.values() if (work["task"], work["item"]) == (data["task"], data["item"])), None)
            need(work, f"the queue has the {action} of something that nobody has given out")
            if action == "review":
                review = campaign.reviews.get(data["review"])
                local = campaign.accepted.get(short(work["task"]), {})
                need(review and review["work"] is work and (review["revision"], review["criteria"], local.get("review"), local.get("checks"), campaign.tried) == (data["revision"], data["criteria"], data["review"], data["checks"], data["reason"]), "the queue has another review than the integration")
            if action == "accept":
                local = campaign.accepted.get(short(work["task"]))
                need(local and local["round"] == work["round"] and (campaign.decided["action"], campaign.decided.get("item"), campaign.decided["evidence"]) == ("settle", work["item"], data["reason"]), "the queue accepts something else than the integration")

    @staticmethod
    def changed(campaign, task):
        """The queue takes back a task and everything that needs it. Each of them has another version from now on."""
        changed, more = {task}, True
        while more:
            more = {task for task, needs in campaign.needs.items() if changed & set(needs)} - changed
            changed |= more
        campaign.versions.update({task: campaign.versions.get(task, 1) + 1 for task in changed})
        return changed

    # Q111, trials, reviews and the return.

    def checked(self, one, campaign, suite, revision, sources):
        """The check of the whole at one revision, with the contributions whose own check was part of it. Its result has to follow from the named ones."""
        named = suite["named"]
        need(suite["revision"] == revision, "a check looked at another revision")
        try:
            result = integration.result(named)
        except Problem as why:
            raise Contradiction(f"a check says {why}") from None
        need(suite["result"] == result, f"a check says {suite['result']}, and its parts say {result}")
        if "whole" in named:  # without it nobody has checked the whole
            self.tell(one, "check", owner=campaign.name if campaign else "line", revision=revision, check="whole", result=result, covers=sorted(task for task in sources if named.get(task) in ("passed", "failed")))
        return result

    def reviewed(self, one, campaign, doc):
        """The assignment of a review. Both reports have to be there, by the two seats of this round, about the same revision and base."""
        work, seats = self.work(campaign.name, doc["work"]["team"], doc["work"]["round"]), campaign.teams[doc["work"]["team"]]
        self.fits(doc["work"], work, "a review")
        need(doc["item"] == work["item"], "a review is about another assignment")
        for role, state in (("worker", "handoff"), ("reviewer", "reviewed")):
            said, report = doc["reports"][role], self.handed.get(doc["reports"][role]["report"])
            need(report, f"the report of the {role} is missing")
            joined = self.members.get(said["member"])
            need(joined and joined["work"] is work and joined["seat"] == seats[role], f"the {role} has another round")
            need(report["data"]["member"] == said["member"] and report["data"]["state"] == said["state"] == state
                 and report["actor"].get("owner") == said["owner"] == campaign.owner(seats[role]), f"the report isn't by the {role}")
            need(all(report["data"][name] == said[name] == wanted for name, wanted in (("revision", doc["revision"]), ("base", work["base"]), ("phase", work["phase"]))), f"the report of the {role} is about something else")
            need(all(said[name] == work[name] for name in ("team", "round", "generation")) and said["seq"] == report["seq"], f"the report of the {role} belongs to another assignment")
        need(one["actor"].get("owner") == campaign.owner(seats["reviewer"]), "the review isn't by the reviewer of the pair")
        return work

    def CampaignIntegration(self, one):
        campaign, doc, action = self.campaigns[one["data"]["campaign"]], one["doc"], one["data"]["action"]
        name = campaign.name
        need(one["data"]["branch"] == campaign.stands(action == "advance")["id"], f"the integration's {action} is about another state of the branch")
        if action in ("trial", "freeze"):
            need(doc["queue"] == self.last.get(("CampaignQueueEntry", name)), f"the integration's {action} is about another state of the queue")
        if action == "writer":
            need(doc["evidence"] == key(doc["said"]), "the words of the writer are others than the record names")
        if action == "start":
            campaign.reviewer, campaign.begun = doc["reviewer"], one["id"]
        elif action == "review":
            work = self.reviewed(one, campaign, doc)
            task = short(work["task"])
            campaign.reviews[one["id"]] = dict(work=work, revision=doc["revision"], criteria=doc["criteria"])
            campaign.private.add(doc["revision"])
            self.tell(one, "review", owner=name, task=task, revision=doc["revision"], base=work["base"], verdict="yes" if doc["positive"] is True else "no")
            if doc["positive"] is True:
                self.tell(one, "task", owner=name, task=task, state="reviewed", pair=work["team"], revision=doc["revision"], base=work["base"])
        elif action == "trial":
            self.trial(one, campaign, doc)
        elif action == "verdict":
            subject = campaign.trials.get(doc["subject"]) or campaign.freezes.get(doc["subject"])
            need(subject and subject.get("operation") != "child", "a verdict about nothing")
            need(one["actor"].get("owner") == campaign.reviewer, "the verdict isn't by the reviewer of the whole")
            campaign.verdicts[one["id"]] = doc["subject"], doc["positive"]
            self.tell(one, "review", owner=name, revision=subject["candidate"], base=subject.get("base") or subject["line"], verdict="yes" if doc["positive"] is True else "no")
        elif action == "advance":
            self.advance(one, campaign, doc)
        elif action == "freeze":
            need(doc["candidate"] == campaign.tip and {short(task): row for task, row in doc["members"].items()} == campaign.accepted, "a return holds something else than what was accepted")
            need(doc["required"] == campaign.required, "a return was asked for something else than the campaign")
            campaign.freezes[one["id"]] = doc
            need(self.checked(one, campaign, doc["checks"], doc["candidate"], list(campaign.accepted)) == "passed" and {"whole", *campaign.accepted} <= set(doc["checks"]["named"]),
                 "a return is frozen without the passing check of the whole and of each contribution")
            self.tell(one, "freeze", owner=name, revision=doc["candidate"], base=doc["base"])
        elif action == "writer":
            need(frozen := campaign.freezes.get(doc["subject"]), "an answer about no return")
            need(one["actor"].get("id") == WRITER, "the answer about a return isn't by the writer")
            said, why = doc["said"], None
            campaign.answers[doc["subject"]] = doc["result"], one["id"]
            if doc["result"] == "unknown":
                need(said == admission.attempt(said) and (said["freeze"], said["expectedBase"], said["revision"]) == (doc["subject"], frozen["base"], frozen["candidate"]), "something else was sent than the frozen return")
                self.returns[said["submission"]], campaign.sent[doc["subject"]] = doc["subject"], key(said)
            elif doc["result"] == "accepted":
                need(self.returns.get(said["submission"]) == doc["subject"] and said["attempt"] == campaign.sent[doc["subject"]] and (said["before"], said["after"], said["candidate"]) == (frozen["base"], frozen["candidate"], frozen["candidate"]),
                     "something else was accepted than the frozen return")
                campaign.landed[doc["subject"]] = said["after"]
                campaign.accepts[doc["subject"]] = {name: said[name] for name in RECEIPT}
            else:
                why = said["why"] or ", ".join(row["reason"] for row in said["attempts"] if row["own"] and row["reason"])
                need(why, "nobody says why the return came to nothing")
                need(all(row["attempt"] == campaign.sent.get(doc["subject"]) for row in said["attempts"] if row["own"]), "the reason belongs to another attempt")
            self.tell(one, "submit", id=doc["subject"], owner=name, candidate=frozen["candidate"], base=frozen["base"], result=doc["result"],
                      contains=sorted(row["revision"] for row in frozen["members"].values()), why=why if doc["result"] == "refused" else None)
        elif action == "reopen":
            need(doc["trial"] in campaign.trials and doc["freeze"] in campaign.freezes, "a reopening after nothing")
            trial, frozen = campaign.trials[doc["trial"]], campaign.freezes[doc["freeze"]]
            need((doc["mainline"], doc["failure"], [doc["task"]], doc["expectedBase"], (doc["disposition"], doc["writer"])) == (trial["line"], trial["result"], trial["affected"], frozen["base"], campaign.answers.get(doc["freeze"])),
                 "a reopening says something else than its trial and its return")
            campaign.reopened = key({name: value for name, value in doc.items() if name != "control"}), doc
            campaign.state = "active"
            self.tell(one, "campaign", owner=name, state="active", by=self.who(campaign, one["actor"]), repair=short(doc["task"]), submission=doc["freeze"], trial=campaign.trials[doc["trial"]]["candidate"])
        else:
            raise Unknown(f"nobody reads the integration's {action}")

    def trial(self, one, campaign, doc):
        campaign.trials[one["id"]] = doc
        line, tasks, results = doc["line"] if doc["operation"] != "child" else None, [short(task) for task in doc["members"]], []
        need(all(campaign.accepted.get(short(task)) == row for task, row in doc["members"].items()), "a trial counts a contribution that nobody has accepted")
        if doc["review"]:
            review = campaign.reviews.get(doc["review"])
            need(review and review["revision"] == doc["source"], "a trial of something that nobody has reviewed")
            tasks.append(short(review["work"]["task"]))
        if doc.get("individual"):  # without a review it is the new line that was looked at alone
            suite = doc["individual"]
            results.append(self.checked(one, campaign, suite, doc["source"], tasks[-1:]) if doc["review"] else integration.result(suite["named"]))
            need(results[-1] == suite["result"], "the check of the line alone contradicts itself")
        if doc.get("checks"):
            results.append(self.checked(one, campaign, doc["checks"], doc["candidate"], tasks))
        need(doc["operation"] in ("child", "line", "repair") and (doc["operation"] == "line") == (not doc["review"]), "a trial of an unknown kind")
        bad = [result for result in results if result != "passed"]
        need(doc["result"] == (bad[-1] if bad else "passed" if doc.get("checks") else "conflict"), "a trial says something else than its checks")
        if doc["result"] == "conflict":
            self.tell(one, "conflict", owner=campaign.name, revision=doc["source"], head=doc["before"], affected=self.only(doc["affected"]))
        if doc["result"] != "passed":
            self.tell(one, "head", owner=campaign.name, before=doc["before"], after=doc.get("candidate"), adds=[doc["source"]] if doc["review"] else [], result="refused", mainline=line,
                      affected=self.only(doc["affected"]), why=f"the trial is {doc['result']}")

    def advance(self, one, campaign, doc):
        trial, local = campaign.trials.get(doc["trial"]), doc["local"]
        need(trial and trial["result"] == "passed" and (trial["before"], trial["candidate"], trial["checks"]) == (doc["before"], doc["after"], doc["checks"]), "a step that nobody has tried with success")
        need(bool(local) == bool(trial["review"]), "a step takes in another contribution than its trial")
        if local:
            work = campaign.reviews[trial["review"]]["work"]
            self.fits(local, {name: value for name, value in work.items() if name != "item"}, "an acceptance")
            need((local["review"], local["revision"], local["checks"]) == (trial["review"], trial["source"], key(trial["checks"])), "an acceptance goes back to another review or check")
            campaign.accepted[short(local["task"])] = local
            campaign.taken.add(trial["review"])
            campaign.inside.add(key(local))
        need(doc["receipt"] == (key(local) if local else None), "the receipt of a step is another one")
        need(doc["members"] == campaign.people, "a step names other members than the campaign has")
        said, moved = doc["accepted"], campaign.stands()["data"]
        child = trial["operation"] == "child"
        if child:
            need(said == local, "a step accepts something else than its contribution")
        else:
            need(all(said[name] == value for name, value in campaign.terms.items()) and (said["manager"], said["generation"]) == (campaign.manager, campaign.generation)
                 and (said["mainline"], said["revision"], said["expectedHead"], said["checks"]) == (trial["line"], doc["after"], doc["before"], key(trial["checks"]))
                 and said["membership"] == one["data"]["membership"], "a step accepts another line than its trial")
            need(campaign.verdicts.get(said["review"]) == (doc["trial"], True), "a step takes in a line without its positive review")
        need((moved.get("action"), moved.get("head"), moved.get("evidence"), moved.get("revision"), moved.get("mainline")) == ("advance" if child else "incorporate", doc["after"], key(said), local["revision"] if child else None, None if child else trial["line"]),
             "the branch has moved for something else than this step")
        campaign.tip, campaign.tried = doc["after"], doc["trial"]
        campaign.private.add(doc["after"])
        campaign.step = dict(id=one["id"], before=doc["before"], after=doc["after"], adds=[trial["source"]] if trial["review"] else [])
        campaign.moving = dict(line=trial["line"] if trial["operation"] != "child" else None, local=local)
        self.tell(one, "step", owner=campaign.name, **campaign.step)

    @staticmethod
    def only(tasks):
        return short(tasks[0]) if len(tasks) == 1 else [short(task) for task in tasks] or None

    # Q112, the writer's own record of what it was asked for and what became of it.

    def LandingRequested(self, one):
        self.asked[one["id"]] = one
        data = one["data"]
        if frozen := self.returns.get(data["submission"]):  # exactly what was recorded before it was sent, and in place of what
            campaign = next(campaign for campaign in self.campaigns.values() if frozen in campaign.freezes)
            doc, order = campaign.freezes[frozen], list(campaign.freezes)
            need((data.get("attempt"), data["before"], data["candidate"]) == (campaign.sent[frozen], doc["base"], doc["candidate"]), "the writer was asked for something else than the return that was sent")
            need(one["doc"]["asked"] == doc["candidate"] and {row["revision"] for row in doc["members"].values()} <= set(one["doc"]["contains"]), "Git finds something else in the request than was frozen")
            earlier = campaign.sent.get(order[order.index(frozen) - 1]) if order.index(frozen) else None
            need(data.get("replaces") == earlier and one["inputs"] == ([self.turned[earlier]] if earlier in self.turned else []), "the request doesn't name the attempt that it replaces")

    def request(self, one):
        """The request that this answer belongs to, and the freeze if it is the return of a campaign. Then Q111's record has the answer."""
        found = self.asked.get(one["inputs"][0]) if one["inputs"] else None
        need(found and all(found["data"].get(name) == one["data"].get(name) for name in ("submission", "attempt")), "an answer of the writer to no request")
        return found, self.returns.get(one["data"]["submission"])

    def asks(self, one, request, result, why=None):
        """Somebody asks for something else than a return. It is the work of a campaign, or of the ordinary round that reported it."""
        revision = request["doc"]["asked"]
        owner = next((name for name, campaign in self.campaigns.items() if revision in campaign.private), None) or next(
            (round_["round"] for row in self.handed.values() if row["data"].get("revision") == revision and (round_ := self.rounds.get(row["data"]["member"]))), None)
        need(owner, f"nobody has reported {revision[:12]}, and somebody asks for it")
        self.tell(one, "submit", id=request["id"], owner=owner, candidate=revision, base=request["data"]["before"], contains=request["doc"]["contains"], result=result, why=why)

    def LandingRefused(self, one):
        request, frozen = self.request(one)
        need(one["data"]["candidate"] == request["data"]["candidate"], "the writer has refused something else than it was asked for")
        self.turned[one["data"].get("attempt")] = one["id"]
        if not frozen:
            self.asks(one, request, "refused", one["data"]["reason"])
            if one["data"]["reason"] == "conflict":
                self.tell(one, "conflict", owner=self.facts[-1]["owner"], revision=request["doc"]["asked"], head=request["data"]["before"])

    def CommitLanded(self, one):
        request, frozen = self.request(one)
        need(one["data"]["line"] == request["data"]["candidate"], "the writer has landed something else than it was asked for")
        self.landed[one["data"]["line"]] = dict(by=frozen or request["id"], before=request["data"]["before"], attempt=one["data"]["attempt"], landing=one["data"]["landing"])
        if not frozen:
            self.asks(one, request, "accepted")

    # What the rehearsal itself looked at.

    def Outcomes(self, one):
        data = one["data"]
        self.campaigns[data["campaign"]].open = [short(task) if "/" in task else task for task in data["open"]]
        for task, receipt in sorted(data["tasks"].items()):
            if receipt:
                self.tell(one, "link", owner=data["campaign"], task=short(task), receipt=self.returns.get(receipt, receipt))

    def Ref(self, one):
        data = one["data"]
        campaign = self.campaigns[data["campaign"]]
        step, campaign.step = campaign.step, None
        if not step or data["head"] != step["after"]:  # nobody has recorded why the branch stands there
            return self.tell(one, "head", owner=campaign.name, before=data["before"], after=data["head"], adds=[], result="advanced", contains=data["contains"], edits=data["edits"])
        self.tell(one, "head", owner=campaign.name, before=data["before"], after=data["head"], adds=step["adds"], result="advanced", mainline=campaign.moving["line"],
                  contains=data["contains"], edits=data["edits"], step=step["id"])
        if local := campaign.moving["local"]:  # the queue has counted it since the step was recorded, and nobody may use it before the branch has moved
            self.tell(one, "task", owner=campaign.name, task=short(local["task"]), state="on branch", pair=local["team"])

    def Ran(self, one):
        """A check that a part repeated and didn't record. The rehearsal supplies the checks, so it has seen it."""
        data = one["data"]
        if not data["campaign"]:  # the line has no check of the whole of its own, so the rehearsal runs it on each state
            need(any(fact["kind"] == "line" and fact["after"] == data["revision"] for fact in self.facts), "a check of something that was never on the line")
            return self.checked(one, None, data, data["revision"], [task for task in data["named"] if task != "whole"])
        self.campaigns[data["campaign"]].private.add(data["revision"])
        self.checked(one, self.campaigns[data["campaign"]], data, data["revision"], [task for task in data["named"] if task != "whole"])

    def Refused(self, one):
        data = one["data"]
        need(data["why"] and data["would"], "a refusal without a reason or without what was refused")
        last = data["would"][-1]
        if len(data["would"]) == 1 and last["kind"] in ("message", "submit", "seats"):  # a refused one of these is a fact of its own
            return self.tell(one, last["kind"], **{**{name: value for name, value in last.items() if name != "kind"}, "result": "refused", "why": data["why"]})
        self.tell(one, "tried", owner=data["campaign"], by=data["by"], why=data["why"], would=data["would"])

    def DispatchApproval(self, one):
        self.signed[one["id"]] = one["doc"]["sections"]
        self.tell(one, "approved", id=one["id"], by=PERSON)  # the invented operator signs in Filip's place, also where a blanket approval would let main:18 do it

    def Begins(self, one):
        self.begun = True

    def Cannot(self, one):
        """A step that a part can't do yet. It is no fact about the run, and the report names it among the gaps."""
        need(one["data"]["what"] and one["data"]["why"], "a step is left out, and nobody says which or why")

    def Answer(self, one):
        data = one["data"]
        campaign = self.campaigns[data["campaign"]]
        need(found := campaign.freezes.get(data["subject"]), "somebody asks about a return that was never frozen")
        if data["result"] == "accepted":  # the answer and both of the writer's names for the receipt show exactly what was accepted before
            need(was := campaign.accepts.get(data["subject"]), "an answer about a return that nobody has accepted")
            need(data["said"] == data["own"] == data["parent"] == was, "the writer answers with another receipt than before")
            return self.tell(one, "answered", id=data["subject"], owner=campaign.name, receipt=was["descriptor"])
        need(data["result"] == "refused", "an answer to a return that isn't over")
        self.tell(one, "submit", id=data["subject"], owner=campaign.name, candidate=found["candidate"], base=found["base"], result="refused",
                  contains=sorted(row["revision"] for row in found["members"].values()), why="it is over")

    def Kept(self, one):
        for revision in one["data"]["revisions"]:
            self.tell(one, "kept", owner=one["data"]["campaign"], revision=revision)

    def Decisions(self, one):
        for name, task in sorted(one["data"]["open"].items()):
            self.tell(one, "question", id=name, owner=one["data"]["campaign"], about=short(task), state="open")

    def Grant(self, one):
        data = one["data"]
        self.tell(one, "grant", owner=data["campaign"], state=data["state"], why=data.get("why"), by=data.get("by"))

    def Trouble(self, one):
        self.tell(one, "trouble", what=one["data"]["what"], who=one["data"].get("who"))

    def Line(self, one):
        found = self.landed.get(one["data"]["after"])
        need(not found or found["before"] == one["data"]["before"], "the line has moved from somewhere else than the writer says")
        self.tell(one, "line", **one["data"], receipt=found["by"] if found else "nobody")


def read(sources):
    return Reader(sources).read()
