"""From the records of the real parts to the facts that the judge reads. Each fact names the record it comes from, and nothing is filled in.

A source is a record of the throwaway journal with its document: id, seq, kind, actor, data and doc. Three kinds come from the rehearsal itself,
because no part records them: `Ref`, where a private branch stands in Git, `Line`, a movement of the line, `Ran`, a check that ran again without a record,
and `Refused`, a call that a part refused, with what it would have done. A record that nobody here knows stops the reader.
What Q112 records isn't known yet. Until then its answers are the ones that Q111 lets a stand-in give.
"""
from __future__ import annotations

from .facts import PERSON

DISPATCHER, OPERATOR = "campaign-fixture-dispatcher", "campaign-trial-operator"
# What needs no fact, because another record says the same or it changes nothing that the judge asks about.
QUIET = {
    "CampaignBranch": {"open", "advance", "incorporate", "keep", "retire"},                     # `Ref` shows where the branch stands
    "CampaignDecision": {"open", "settle", "reopen"},                                           # the queue and the integration say what these are about
    "CampaignQueueEntry": {"commission", "priority", "accept", "finish", "delivery", "review", "branch", "line", "reopen", "correction", "restore", "adopt"},
    "CampaignIntegration": {"start", "line"},
}


class Unknown(ValueError):
    """A record that this reader can't read. Leaving it out silently could hide what went wrong."""


def short(task):
    """`time` for `harbour/task/time`."""
    return task.rpartition("/")[2]


class Campaign:
    """What the later records of one campaign refer to."""

    def __init__(self, name, data):
        self.name, self.manager, self.generation = name, data["manager"], 1
        self.seats = {one["owner"]: one["seat"] for one in data["members"]}
        self.teams = {}
        for one in data["members"]:
            self.teams.setdefault(one["team"], {})[one["role"]] = one["seat"]
        self.before, self.state = None, "admitted"
        self.needs, self.checks, self.required = {}, {}, []
        self.rounds, self.count = {}, {}         # what each round is about, and how many each pair has had
        self.trials, self.freezes, self.step = {}, {}, None


class Reader:
    def __init__(self, sources):
        self.sources, self.facts, self.campaigns = list(sources), [], {}
        self.batches, self.deliveries, self.members = {}, {}, {}
        # A record that gives out a task names only the pair and the round. Which task that was stands in every later record of it.
        self.tasks = {}
        for one in self.sources:
            work = (one.get("doc") or {}).get("assignment") if one["kind"] == "CampaignDispatch" else None
            if work:
                self.tasks[work["campaign"], work["team"], work["round"]] = work
            if one["kind"] == "CampaignIntegration" and one["data"]["action"] == "review":
                work = one["doc"]["work"]
                self.tasks.setdefault((work["campaign"], work["team"], work["round"]), work)

    def tell(self, source, kind, **fact):
        self.facts.append({"kind": kind, **{name: value for name, value in fact.items() if value is not None}, "ref": source["id"]})

    def who(self, campaign, actor):
        """The word for whoever made a record. The operator's signature stands for Filip."""
        name = actor.get("id")
        return {DISPATCHER: "dispatcher", OPERATOR: PERSON}.get(name) or ("manager" if actor.get("owner") == campaign.manager else campaign.seats.get(actor.get("owner"), name))

    def read(self):
        for source in self.sources:
            kind, action = source["kind"], source["data"].get("action")
            if action in QUIET.get(kind, ()) or kind in ("PairMove", "PairMoveChecked"):
                continue
            if kind == "CampaignBranch" or not hasattr(type(self), kind):
                raise Unknown(f"nobody reads {kind} {action or ''}".strip())
            getattr(self, kind)(source)
        return self.facts

    # Q107, who takes part and in which phase it is.

    def CampaignAdmitted(self, one):
        data = one["data"]
        campaign = self.campaigns[data["campaign"]] = Campaign(data["campaign"], data)
        wanted = next((later["data"]["required"] for later in self.sources if later["kind"] == "CampaignQueueEntry" and later["data"]["campaign"] == campaign.name
                       and later["data"]["action"] == "commission"), None)
        campaign.required = sorted(map(short, wanted or ()))  # the admission has only their digest, and the queue had to match it
        self.tell(one, "campaign", owner=campaign.name, state="admitted", by=self.who(campaign, one["actor"]), manager=campaign.manager, generation=1, parent=data["parent"],
                  base=data["base"], check="whole", requires=campaign.required)
        self.tell(one, "seats", owner=campaign.name, seats=[seat for team in campaign.teams.values() for seat in (team["worker"], team["reviewer"])], result="taken")

    def CampaignDecision(self, one):
        data = one["data"]
        campaign, action = self.campaigns[data["campaign"]], data["action"]
        more = {}
        if action in ("hold", "clear"):
            return self.tell(one, "hold", revision=campaign.name, state="on" if action == "hold" else "off")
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
        self.tell(one, "campaign", owner=campaign.name, state=campaign.state, by=self.who(campaign, one["actor"]), **more)

    # Q108, what is sent.

    def CampaignPermission(self, one):
        campaign = self.campaigns[one["data"]["campaign"]]
        self.tell(one, "grant", owner=campaign.name, state="open" if one["data"]["action"] == "approve" else "revoked", by=self.who(campaign, one["actor"]))

    def CampaignDispatch(self, one):
        self.batches[one["id"]] = one["doc"]

    def CampaignDelivery(self, one):
        doc = self.batches[one["data"]["batch"]]
        if work := doc["assignment"]:  # the others go to the parent and give nobody work
            campaign = self.campaigns[work["campaign"]]
            self.deliveries[one["id"]] = dict(id=one["id"], owner=campaign.name, to=campaign.seats[one["data"]["owner"]], what=doc["operation"], about=short(work["task"]),
                                              generation=work["generation"], session=campaign.count.get(work["team"], 1))

    def CampaignReceipt(self, one):
        row, result = self.deliveries.get(one["data"]["delivery"]), one["data"]["result"]
        if not row or result in ("attempting", "acknowledged"):
            return
        if result != "read" or "result" not in row:  # a message can be read before its sender knows that it went out
            row["result"] = {"accepted": "sent", "read": "sent"}.get(result, result)
            self.tell(one, "message", **row)
        if result == "read":
            self.tell(one, "effect", message=row["id"])

    # Q109, the private rounds.

    def CampaignRound(self, one):
        data = one["data"]
        self.members[data["member"]] = data

    def PairAssigned(self, one):
        """A round from before any campaign, or one of a campaign, which has its own record. An ordinary round beside it needs a reader of its own."""
        if self.campaigns and not any(row["kind"] == "CampaignRound" and row["data"]["member"] == one["id"] for row in self.sources):
            raise Unknown(f"nobody reads the ordinary round {one['data']['round']}")

    def PairHandoff(self, one):
        data = one["data"]
        if data["state"] == "closed" and (round_ := self.members.get(data["member"])):
            campaign = self.campaigns[round_["campaign"]]
            work = self.tasks.get((campaign.name, round_["team"], round_["round"]))
            self.tell(one, "closed", owner=campaign.name, seat=round_["seat"], task=short(work["task"]))

    # Q110, the tasks.

    def CampaignQueueEntry(self, one):
        data = one["data"]
        campaign, action = self.campaigns[data["campaign"]], data["action"]
        for spec in data.get("specs", ()) if action in ("plan", "discover") else ():
            campaign.needs[short(spec["task"])] = [short(need) for need in spec["needs"]]
        if action == "depend":
            campaign.needs[short(data["task"])] = [short(need) for need in data["needs"]]
        if action == "assign":
            number = campaign.count[data["team"]] = campaign.count.get(data["team"], 0) + 1
            for seat in campaign.teams[data["team"]].values() if number > 1 else ():
                self.tell(one, "session", seat=seat, number=number)
            work = self.tasks.get((campaign.name, data["team"], data["round"]))
            if work:  # without any later record nobody can say which task it was
                task = short(work["task"])
                self.tell(one, "task", owner=campaign.name, task=task, state="assigned", pair=data["team"], round=data["round"], by=self.who(campaign, one["actor"]), needs=campaign.needs.get(task) or None)
        if action == "activity" and data["status"] == "active":
            work = next(work for work in self.tasks.values() if work["campaign"] == campaign.name and data["task"] == work["task"] and self.item(work) == data["item"])
            joined = next((row["base"] for row in self.members.values() if (row["campaign"], row["team"], row["round"]) == (campaign.name, work["team"], work["round"]) and row["seat"].endswith("-W")), None)
            self.tell(one, "task", owner=campaign.name, task=short(data["task"]), state="active", pair=work["team"], base=joined)
        if action not in ("plan", "discover", "depend", "assign", "activity", "input"):
            raise Unknown(f"nobody reads the queue's {action}")
        if action == "input":
            changed, more = {short(data["task"])}, True
            while more:  # the queue takes back everything that needs it
                more = {task for task, needs in campaign.needs.items() if changed & set(needs)} - changed
                changed |= more
            for task in sorted(changed, key=lambda task: (task != short(data["task"]), task)):
                self.tell(one, "task", owner=campaign.name, task=task, state="superseded", why="its input changed" if task == short(data["task"]) else "it needs what changed", by=self.who(campaign, one["actor"]))

    @staticmethod
    def item(work):
        from factory.base.refs import key
        return work.get("item") or key(work)

    # Q111, trials, reviews and the return.

    def checked(self, one, campaign, suite, sources):
        """The check of the whole at one revision, with the contributions whose own check was part of it."""
        named = suite["named"]
        self.tell(one, "check", owner=campaign.name, revision=suite["revision"], check="whole", result=suite["result"],
                  covers=sorted(task for task in sources if named.get(task) in ("passed", "failed")))

    def CampaignIntegration(self, one):
        campaign, doc, action = self.campaigns[one["data"]["campaign"]], one["doc"], one["data"]["action"]
        name = campaign.name
        if action == "review":
            work = doc["work"]
            task = short(work["task"])
            self.tell(one, "review", owner=name, task=task, revision=doc["revision"], base=work["base"], verdict="yes" if doc["positive"] else "no")
            if doc["positive"]:
                self.tell(one, "task", owner=name, task=task, state="reviewed", pair=work["team"], revision=doc["revision"], base=work["base"])
        elif action == "trial":
            campaign.trials[one["id"]] = doc
            line, tasks = doc["line"] if doc["operation"] != "child" else None, [short(task) for task in doc["members"]]
            if doc.get("individual") and doc["review"]:  # without a review it is the new line that was looked at alone
                task = next(short(row["doc"]["work"]["task"]) for row in self.sources if row["id"] == doc["review"])
                tasks.append(task)
                self.checked(one, campaign, doc["individual"], [task])
            if doc.get("checks"):
                self.checked(one, campaign, doc["checks"], tasks)
            if doc["result"] == "conflict":
                self.tell(one, "conflict", owner=name, revision=doc["source"], head=doc["before"], affected=self.only(doc["affected"]))
            if doc["result"] != "passed":
                self.tell(one, "head", owner=name, before=doc["before"], after=doc.get("candidate"), adds=[doc["source"]] if doc["review"] else [], result="refused", mainline=line,
                          affected=self.only(doc["affected"]), why=f"the trial is {doc['result']}")
        elif action == "verdict":
            subject = campaign.trials.get(doc["subject"]) or campaign.freezes[doc["subject"]]
            self.tell(one, "review", owner=name, revision=subject["candidate"], base=subject.get("base") or subject["line"], verdict="yes" if doc["positive"] else "no")
        elif action == "advance":
            trial = campaign.trials[doc["trial"]]
            campaign.step = dict(id=one["id"], before=doc["before"], after=doc["after"], adds=[trial["source"]] if trial["review"] else [])
            campaign.moving = dict(line=trial["line"] if trial["operation"] != "child" else None, local=doc["local"])
            self.tell(one, "step", owner=name, **campaign.step)
        elif action == "freeze":
            campaign.freezes[one["id"]] = doc
            self.tell(one, "freeze", owner=name, revision=doc["candidate"], base=doc["base"])
        elif action == "writer":
            frozen = campaign.freezes[doc["subject"]]
            self.tell(one, "submit", id=doc["subject"], owner=name, candidate=frozen["candidate"], base=frozen["base"], result=doc["result"],
                      contains=sorted(row["revision"] for row in frozen["members"].values()), why="the writer says so" if doc["result"] == "refused" else None)
        elif action != "reopen":
            raise Unknown(f"nobody reads the integration's {action}")
        else:
            campaign.state = "active"
            self.tell(one, "campaign", owner=name, state="active", by=self.who(campaign, one["actor"]), repair=short(doc["task"]), submission=doc["freeze"], trial=campaign.trials[doc["trial"]]["candidate"])

    @staticmethod
    def only(tasks):
        return short(tasks[0]) if len(tasks) == 1 else [short(task) for task in tasks] or None

    # What the rehearsal itself looked at.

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
        campaign = self.campaigns[one["data"]["campaign"]]
        self.checked(one, campaign, one["data"], [task for task in one["data"]["named"] if task != "whole"])

    def Refused(self, one):
        data = one["data"]
        self.tell(one, "tried", owner=data["campaign"], by=data["by"], why=data["why"], would=data["would"])

    def Line(self, one):
        self.tell(one, "line", **one["data"])


def read(sources):
    return Reader(sources).read()
