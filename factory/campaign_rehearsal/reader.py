"""From the records of the real parts to the facts that the judge reads. Each fact names the record it comes from, and nothing is filled in.

A source is a record of the throwaway journal with its document: id, seq, kind, actor, data and doc. Four kinds come from the rehearsal itself,
because no part records them: `Ref`, where a private branch stands in Git, `Line`, a movement of the line, `Ran`, a check that ran again without a record,
and `Refused`, a call that a part refused, with what it would have done.

The reader believes no summary that it can work out itself, and it follows each reference. A record that nobody here knows stops it, and so do two records
that can't both be true. So a run with a damaged record is never judged by halves.
What Q112 records isn't known yet. Until then its answers are the ones that Q111 lets a stand-in give.
"""
from __future__ import annotations

from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import campaign_integration as integration, campaign_queue as queue
from .facts import PERSON

DISPATCHER, OPERATOR = "campaign-fixture-dispatcher", "campaign-trial-operator"
WRITER, NOTICES, OWN = "campaign-return-fixture", "dispatch-notices", "the rehearsal"  # who answers for a return, who sends ordinary messages, and who looks at Git
# What needs no fact, because another record says the same or it changes nothing that the judge asks about.
QUIET = {
    "CampaignBranch": {"open", "advance", "incorporate", "keep", "retire"},                     # `Ref` shows where the branch stands
    "CampaignDecision": {"settle", "reopen"},                                                   # the queue and the integration say what these are about
    "CampaignQueueEntry": {"priority", "accept", "finish", "delivery", "review", "branch", "line", "reopen", "correction", "restore", "adopt"},
    "CampaignIntegration": {"line"},
}
SILENT = ("PairMove", "PairMoveChecked", "DispatchDraft", "DispatchApproval")
CHAINED = ("CampaignBranch", "CampaignDecision", "CampaignQueueEntry")  # each names the one before it, and the first one the admission


class Unknown(ValueError):
    """A record that this reader can't read. Leaving it out silently could hide what went wrong."""


class Contradiction(Unknown):
    """Two records that can't both be true, or one that refers to nothing."""


def need(condition, why):
    if not condition:
        raise Contradiction(why)


def short(task):
    """`time` for `harbour/task/time`."""
    return task.rpartition("/")[2]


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
        self.needs, self.opened, self.attempts, self.reviewer = {}, {}, {}, None
        self.work, self.count = {}, {}           # the assignment of each round, and how many each pair has had
        self.trials, self.freezes, self.reviews, self.accepted, self.step = {}, {}, {}, {}, None
        self.verdicts, self.required = {}, None  # those about the whole, and what the queue was commissioned with

    def owner(self, seat):
        return next(owner for owner, one in self.seats.items() if one == seat)


class Reader:
    def __init__(self, sources):
        self.sources, self.facts, self.campaigns = list(sources), [], {}
        self.batches, self.deliveries, self.members = {}, {}, {}
        self.people, self.rounds, self.handed = {}, {}, {}  # which seat an owner has, each round that a seat joined, each report
        self.last = {}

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
            need((kind in ("Ref", "Line", "Ran", "Refused")) == (source["actor"].get("id") == OWN), f"{kind} comes from somebody else")
            if action in QUIET.get(kind, ()) or kind in SILENT:
                continue
            if not hasattr(type(self), kind):
                raise Unknown(f"nobody reads {kind} {action or ''}".strip())
            getattr(self, kind)(source)
        return self.facts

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
        self.tell(one, "campaign", owner=campaign.name, state=campaign.state, by=self.who(campaign, one["actor"]), **more)

    # Q108, what is sent, and the ordinary messages beside it.

    def CampaignPermission(self, one):
        campaign, action = self.campaigns[one["data"]["campaign"]], one["data"]["action"]
        if action not in ("approve", "revoke"):
            raise Unknown(f"nobody reads the permission {action}")
        self.tell(one, "grant", owner=campaign.name, state="open" if action == "approve" else "revoked", by=self.who(campaign, one["actor"]))

    def CampaignDispatch(self, one):
        self.batches[one["id"]] = one["doc"]
        self.by_manager(one)
        if said := one["doc"]["assignment"]:
            self.fits(said, self.work(said["campaign"], said["team"], said["round"]), "a message")

    def by_manager(self, one):
        campaign = self.campaigns[one["data"]["campaign"]]
        need(one["actor"].get("owner") == campaign.manager, f"a {one['kind']} of {campaign.name} isn't by its manager")

    def CampaignDelivery(self, one):
        doc = self.batches[one["data"]["batch"]]
        self.by_manager(one)
        if work := doc["assignment"]:  # the others go to the parent and give nobody work
            campaign, owner = self.campaigns[work["campaign"]], one["data"]["owner"]
            need(campaign.seats.get(owner) in campaign.teams[work["team"]].values(), f"a message about {work['round']} goes to somebody else")
            self.deliveries[one["id"]] = dict(owner=owner, sender=campaign.manager), dict(id=one["id"], owner=campaign.name, to=campaign.seats[owner], what=doc["operation"], about=short(work["task"]),
                                                                generation=work["generation"], session=campaign.count.get(work["team"], 1))

    def CampaignReceipt(self, one):
        self.received(one)

    def DispatchDelivery(self, one):
        """An ordinary message is free text, so nobody can say what it asks for."""
        seat = self.people.get(owner := one["data"]["owner"])
        need(seat, "an ordinary message goes to somebody who never joined")
        team = seat.rpartition("-")[0]
        self.deliveries[one["id"]] = dict(owner=owner, sender=NOTICES), dict(id=one["id"], owner=team, to=seat, what="message", about=team)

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
            need(sent["sender"] in (one["actor"].get("owner"), one["actor"]["id"]), f"somebody else says what became of the message to {row['to']}")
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
        self.rounds[one["id"]] = dict(data, owner=owner)
        if not self.campaigns or any(row["kind"] == "CampaignRound" and row["data"]["member"] == one["id"] for row in self.sources):
            return
        if data["role"] == "worker":
            self.tell(one, "task", owner=data["round"], task=data["round"], state="assigned", pair=data["team"])
        self.tell(one, "joined", owner=data["round"], seat=data["seat"], task=data["round"])

    def CampaignRound(self, one):
        data, joined = one["data"], self.rounds.get(one["data"]["member"], {})
        campaign, work = self.campaigns[data["campaign"]], self.work(data["campaign"], data["team"], data["round"])
        need(all(joined.get(name) == data[name] for name in ("seat", "team", "round")) and campaign.seats.get(joined["owner"]) == data["seat"], f"{data['seat']} isn't who joined {data['round']}")
        self.members[data["member"]] = dict(data, work=work)
        self.tell(one, "joined", owner=campaign.name, seat=data["seat"], task=short(work["task"]))

    def PairHandoff(self, one):
        data, state = one["data"], one["data"]["state"]
        self.handed[one["id"]] = one
        round_ = self.rounds.get(data["member"])
        need(round_ and round_["owner"] == one["actor"].get("owner"), "a report by somebody who isn't in that round")
        if found := self.members.get(data["member"]):
            if state == "closed":
                self.tell(one, "closed", owner=found["campaign"], seat=found["seat"], task=short(found["work"]["task"]))
        elif self.campaigns and state == "closed":
            self.tell(one, "closed", owner=round_["round"], seat=round_["seat"], task=round_["round"])
        elif self.campaigns and state == "reviewed":  # the text of the report says yes or no, its record doesn't
            if (verdict := one["doc"]["text"].strip()) not in ("yes", "no"):
                raise Unknown(f"nobody can tell what the review of {round_['round']} says")
            self.tell(one, "review", owner=round_["round"], task=round_["round"], revision=data["revision"], base=data["base"], verdict=verdict)
            if verdict == "yes":
                self.tell(one, "task", owner=round_["round"], task=round_["round"], state="reviewed", pair=round_["team"], revision=data["revision"], base=data["base"])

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
        elif action == "depend":
            campaign.needs[short(data["task"])] = [short(need) for need in data["needs"]]
        elif action == "assign":
            number = campaign.count[data["team"]] = campaign.count.get(data["team"], 0) + 1
            for seat in campaign.teams[data["team"]].values() if number > 1 else ():
                self.tell(one, "session", seat=seat, number=number)
            need((data["team"], data["round"]) not in campaign.work, f"{data['round']} is given out twice")
            work = campaign.work[data["team"], data["round"]] = self.given(campaign, data)
            task = short(work["task"])
            self.tell(one, "task", owner=campaign.name, task=task, state="assigned", pair=data["team"], round=data["round"], by=self.who(campaign, one["actor"]), needs=campaign.needs.get(task) or None)
        elif action == "activity":
            work = next((work for work in campaign.work.values() if (work["task"], work["item"]) == (data["task"], data["item"])), None)
            need(work, "the queue sees work on something that nobody has given out")
            if data["status"] == "active":
                joined = next((row["base"] for row in self.members.values() if row["work"] is work and row["seat"].endswith("-W")), None)
                self.tell(one, "task", owner=campaign.name, task=short(data["task"]), state="active", pair=work["team"], base=joined)
        elif action == "input":
            changed, more = {short(data["task"])}, True
            while more:  # the queue takes back everything that needs it
                more = {task for task, needs in campaign.needs.items() if changed & set(needs)} - changed
                changed |= more
            for task in sorted(changed, key=lambda task: (task != short(data["task"]), task)):
                campaign.accepted.pop(task, None)
                self.tell(one, "task", owner=campaign.name, task=task, state="superseded", why="its input changed" if task == short(data["task"]) else "it needs what changed", by=self.who(campaign, one["actor"]))
        elif action != "commission":
            raise Unknown(f"nobody reads the queue's {action}")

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
            self.tell(one, "check", owner=campaign.name, revision=revision, check="whole", result=result, covers=sorted(task for task in sources if named.get(task) in ("passed", "failed")))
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
            need(all(report["data"][name] == said[name] == wanted for name, wanted in (("revision", doc["revision"]), ("base", work["base"]))), f"the report of the {role} is about something else")
        need(one["actor"].get("owner") == campaign.owner(seats["reviewer"]), "the review isn't by the reviewer of the pair")
        return work

    def CampaignIntegration(self, one):
        campaign, doc, action = self.campaigns[one["data"]["campaign"]], one["doc"], one["data"]["action"]
        name = campaign.name
        now = self.last.get(("CampaignDecision", name), campaign.admitted)
        need(one["data"]["membership"] == now, f"the integration's {action} belongs to an earlier state of the campaign")
        if action in ("trial", "advance", "freeze"):
            self.by_manager(one)
        if action == "start":
            campaign.reviewer = doc["reviewer"]
        elif action == "review":
            work = self.reviewed(one, campaign, doc)
            task = short(work["task"])
            campaign.reviews[one["id"]] = dict(work=work, revision=doc["revision"])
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
            self.tell(one, "submit", id=doc["subject"], owner=name, candidate=frozen["candidate"], base=frozen["base"], result=doc["result"],
                      contains=sorted(row["revision"] for row in frozen["members"].values()), why="the writer says so" if doc["result"] == "refused" else None)
        elif action == "reopen":
            need(doc["trial"] in campaign.trials and doc["freeze"] in campaign.freezes, "a reopening after nothing")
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
        need(doc["receipt"] == (key(local) if local else None), "the receipt of a step is another one")
        need(doc["members"] == campaign.people, "a step names other members than the campaign has")
        said = doc["accepted"]
        if trial["operation"] == "child":
            need(said == local, "a step accepts something else than its contribution")
        else:
            need(all(said[name] == value for name, value in campaign.terms.items()) and (said["manager"], said["generation"]) == (campaign.manager, campaign.generation)
                 and (said["mainline"], said["revision"], said["expectedHead"], said["checks"]) == (trial["line"], doc["after"], doc["before"], key(trial["checks"]))
                 and said["membership"] == one["data"]["membership"], "a step accepts another line than its trial")
            need(campaign.verdicts.get(said["review"]) == (doc["trial"], True), "a step takes in a line without its positive review")
        campaign.tip = doc["after"]
        campaign.step = dict(id=one["id"], before=doc["before"], after=doc["after"], adds=[trial["source"]] if trial["review"] else [])
        campaign.moving = dict(line=trial["line"] if trial["operation"] != "child" else None, local=local)
        self.tell(one, "step", owner=campaign.name, **campaign.step)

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
        data = one["data"]
        self.checked(one, self.campaigns[data["campaign"]], data, data["revision"], [task for task in data["named"] if task != "whole"])

    def Refused(self, one):
        data = one["data"]
        need(data["why"] and data["would"], "a refusal without a reason or without what was refused")
        self.tell(one, "tried", owner=data["campaign"], by=data["by"], why=data["why"], would=data["would"])

    def Line(self, one):
        self.tell(one, "line", **one["data"])


def read(sources):
    return Reader(sources).read()
