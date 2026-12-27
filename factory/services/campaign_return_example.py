"""Inert Q242 comparison on one recorded Q113 failure. No campaign or dispatch effect path.

Only the rehearsal uses these identities. A linked digest identifies a specific
fixture record. It cannot establish that a person consented or a human reviewed.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from engine.python import itl_work as itl
from factory.base.problem import Problem
from factory.base.refs import key
from factory.campaign_rehearsal import objective, reader, scenarios
from factory.rules import campaign_integration as integration
from factory.rules.campaigns import DISPATCHER, owner, require
from . import campaign_fixture as fixture
from .dispatch_campaign import OPERATOR, PREFIX

MANAGER, WORKER, PEER, WHOLE = map(fixture.agent, ("harbour", "Cedar-W", "Cedar-R", "harbour-whole"))
TASK = "harbour/task/time"
OTHER = "harbour/task/kilometres"
WRITER = itl.service("return-example-observer")
# Only a disposable Work journal with its own event kinds uses these steps.
STEPS = (("ask", MANAGER), ("answer", OPERATOR), ("resume", DISPATCHER), ("reopen", DISPATCHER),
         ("request", MANAGER), ("worker-read", WORKER), ("reviewer-read", PEER), ("edit", WORKER),
         ("review", PEER), ("checks", MANAGER), ("whole-review", WHOLE), ("accept-example", WRITER))


def observation(doc):
    """Use only recorded sources. Reuse Q113's reader and its exact combined-failure observation."""
    rows, terms = doc["rows"], doc["terms"]
    facts = reader.read(rows)
    seen = scenarios.Seen(facts)
    require(not seen.broken and not seen.gaps, "uncertain failure history")
    at, refusal = scenarios._wrong_together(seen)
    require(refusal["before"] == doc["good"], "wrong passing head")
    try:
        scenarios.given_out(seen, "harbour", "time", at, len(facts))
    except scenarios.Missing:
        pass
    else:
        raise Problem("existing correction already observed")
    require(rows[-1]["kind"] == "CampaignDecision" and rows[-1]["data"]["action"] == "pause"
            and rows[-1]["actor"]["id"] == DISPATCHER["id"], "missing dispatcher pause")
    require(doc["refusal"] == dict(revision="need the latest matching verdict",
                                   reopen="need a current freeze", manager="only the dispatcher may reopen",
                                   advance="stale or unsuccessful trial", paused="campaign is paused"),
            "no observed authority gap")
    approvals = [r for r in rows if r["kind"] == "CampaignPermission"]
    require(len(approvals) == 1 and approvals[0]["id"] == doc["grant"] == key([PREFIX, terms])
            and approvals[0]["data"]["document"] == key(terms) and terms["action"] == "approve"
            and terms["start"] <= doc["time"] < terms["until"]
            and "combined-repair" not in terms["operations"], "different recorded grant")
    commission = terms["commission"]
    require(commission["campaign"] == "harbour" and commission["manager"] == owner(MANAGER)
            and commission["base"] == doc["base"] and set(terms["work"]) == {TASK, OTHER},
            "wrong campaign or base")
    integration.reviewer(commission, owner(WHOLE), WHOLE)
    events = [r for r in rows if r["kind"] == "CampaignIntegration"]
    require([r["data"]["action"] for r in events] == ["start", "review", "trial", "advance", "review", "trial"]
            and not any(r["kind"].startswith(("Landing", "Commit", "Submission")) for r in rows),
            "earlier attempt needs independent settlement")
    require(all(key(r["doc"]) == r["data"]["document"] for r in events), "changed trial document")
    start, first, left, accepted, second, joint = events
    require(start["doc"]["reviewer"] == owner(WHOLE), "different whole reviewer")
    require([first["id"], second["id"], joint["id"]] == [doc["first"], doc["second"], doc["trial"]],
            "wrong review or trial")
    for review, trial, name in ((first, left, "kilometres"), (second, joint, "time")):
        r, t = review["doc"], trial["doc"]
        require(r["positive"] is True and r["work"]["task"] == "harbour/task/" + name
                and r["work"]["base"] == t["line"] == doc["base"]
                and t["operation"] == "child" and t["freeze"] is None and t["review"] == review["id"]
                and t["individual"] == dict(result="passed", revision=r["revision"],
                                            named={"whole": "passed", name: "passed"})
                and t["source"] == r["revision"], "not two individually passing contributions")
    work, trial = second["doc"], joint["doc"]
    require(left["doc"]["result"] == "passed" and accepted["doc"]["trial"] == left["id"]
            and accepted["doc"]["checks"]["result"] == "passed"
            and accepted["doc"]["after"] == trial["before"] == doc["good"]
            and trial["members"][OTHER]["review"] == first["id"] and set(trial["members"]) == {OTHER}
            and trial["candidate"] == refusal["after"] and trial["result"] == "failed" and trial["affected"] == []
            and trial["checks"] == dict(result="failed", revision=trial["candidate"],
                                        named=dict(kilometres="passed", time="failed", whole="failed")),
            "not the recorded combination")
    item = work["item"]
    require(work["work"]["item"] == item and work["work"]["team"] == "Cedar"
            and work["work"]["generation"] == commission["generation"]
            and work["work"]["manager"] == commission["manager"]
            and work["work"]["frozen"] == commission["frozen"], "changed assignment")
    for role, actor in (("worker", WORKER), ("reviewer", PEER)):
        report = work["reports"][role]
        require(any(m["team"] == "Cedar" and m["role"] == role and m["owner"] == owner(actor)
                    for m in commission["members"]), "different authorized recipient")
        require(report["owner"] == owner(actor) and report["team"] == "Cedar" and report["round"] == "cedar-1"
                and report["revision"] == work["revision"] and report["base"] == doc["base"]
                and report["phase"] == work["work"]["phase"], "different report binding")
    mark = [r["data"] for r in rows if r["kind"] == "CampaignQueueEntry" and r["data"]["action"] == "correction"]
    require(len(mark) == 1 and mark[0]["task"] == TASK and mark[0]["item"] == item and
            mark[0]["reason"] == key({k: v for k, v in trial.items() if k != "control"}), "different held item")
    messages = [r for r in rows if r["kind"] == "CampaignDispatch"]
    require(len(messages) == 2 and all(r["data"]["grant"] == doc["grant"] and r["data"]["operation"] == "start"
                                       for r in messages), "unexpected earlier issue")
    return Window(scope=key(doc), grant=doc["grant"], sequence=terms["sequence"],
                  base=doc["base"], head=doc["good"], item=item, owner=owner(WORKER), reviewer=owner(PEER),
                  until=terms["until"], now=doc["time"], used=len(messages), cap=terms["limits"]["messages"])


@dataclass(frozen=True)
class Window:
    scope: str
    grant: str
    sequence: int
    base: str
    head: str
    item: str
    owner: str
    reviewer: str
    until: int
    now: int
    used: int
    cap: int
    prior: str = "no attempt"
    revoked: bool = False
    held: bool = False
    paused: bool = False  # An additional stop after the recorded pause.
    certain: bool = True


def boundary(expected, seen):
    """All prior attempts are absent in this one case. No inference of non-submission from a timeout."""
    require(seen.prior == "no attempt", "settle prior outcome with the writer, do not repeat an acceptance")
    require(seen.revoked is False and seen.held is False and seen.paused is False and seen.certain is True,
            "permission, hold, pause or uncertainty blocks progress")
    require(type(seen.now) is int and expected.now <= seen.now < expected.until and expected.used < expected.cap,
            "clock or budget")
    require(key(asdict(seen) | {"now": expected.now}) == key(asdict(expected)),
            "grant, scope, assignment or base changed")


def edit(tree):
    """Only trusted local fixture code runs. Never execute text loaded from the recording."""
    before = {**objective.BASE, **objective.CAMPAIGN["kilometres"], **objective.CAMPAIGN["time"]}
    before["card.py"] = before["card.py"].replace(' m"', ' km"')
    require(key(before) == tree and not objective.passes(before, "whole"), "different failing tree")
    after = dict(before)
    after["card.py"] = before["card.py"].replace("minutes(length(points))", "minutes(length(points) * 1000)")
    require(before != after, "missing unit conversion")
    return after


def payload(source, window, name, prior):
    """Construct the only proposed request and the evidence required after each recorded receipt."""
    intent = dict(scope=window.scope, trial=source["trial"], task=TASK, item=window.item,
                  worker=window.owner, reviewer=window.reviewer, head=window.head, base=window.base,
                  grant=window.grant, sequence=window.sequence, until=window.until,
                  file="card.py", change="Convert kilometres to metres at the call to minutes.")
    if name in ("ask", "answer", "resume", "reopen", "request"):
        return dict(intent=intent, step=name, proposalOnly=True)
    if name.endswith("-read"):
        return dict(request=prior["request"], recipient=window.owner if name == "worker-read" else window.reviewer)
    if name == "edit":
        require("worker-read" in prior and "reviewer-read" in prior, "missing receipt")
        return dict(tree=key(edit(source["tree"])), before=source["tree"], task=TASK, file="card.py")
    if name == "review":
        return dict(edit=prior["edit"], priorReview=source["second"], verdict="positive")
    if name == "checks":
        repaired = edit(source["tree"])
        checks = {n: objective.passes(repaired, n) for n in ("whole", "time", "route", "pace")}
        require(all(checks.values()), "new combined checks failed")
        return dict(tree=key(repaired), review=prior["review"], checks=checks)
    if name == "whole-review":
        return dict(edit=prior["edit"], checks=prior["checks"], verdict="positive")
    require(name == "accept-example", "unknown step")
    return dict(whole=prior["whole-review"], checks=prior["checks"], request=prior["request"],
                edit=prior["edit"], proposalOnly=True)


def event(source, expected, live, previous, name, actor):
    """Validate exactly one further step. The proposal can never supply a campaign credential."""
    boundary(expected, live)
    require(len(previous) < len(STEPS) and (name, actor) == STEPS[len(previous)],
            "wrong actor, missing step or duplicate")
    refs = {row["data"]["step"]: row["id"] for row in previous}
    body = payload(source, expected, name, refs)
    data = dict(scope=expected.scope, step=name, evidence=key(body))
    inputs = [previous[-1]["id"]] if previous else []
    if name == "reviewer-read":
        inputs.append(refs["request"])
    if name.endswith("-read"):
        inputs.append(delivery(expected, refs["request"], owner(actor))[0])
    inputs.sort()
    return dict(id=key(["inert-return/1", data, actor, inputs]), actor=actor, data=data, inputs=inputs)


def delivery(cut, request, recipient):
    data = dict(scope=cut.scope, owner=recipient, request=request)
    return key(["trial inbox", data]), data


def verify(source, cut, records):
    """The two inbox commands must have actual answers by their original recipients."""
    prior = []
    inbox, received = {}, {}
    for seq, row in enumerate(records, 1):
        saved = row["event"]
        require(type(row["seq"]) is int and row["seq"] == seq and row["by"] == saved["actor"] and saved["version"] == 1
                and saved["item"] == "example/" + saved["id"], "journal position or actor changed")
        if saved["kind"] == "ReturnExampleInbox":
            require(prior and prior[-1]["data"]["step"] == "request" and saved["actor"] == MANAGER,
                    "no scoped request")
            request = prior[-1]["id"]
            who = saved["data"]["owner"]
            ref, data = delivery(cut, request, who)
            require(who in (cut.owner, cut.reviewer) and who not in inbox and saved["id"] == ref
                    and saved["data"] == data and saved["inputs"] == [request], "wrong delivery")
            inbox[who] = row["outcome"]
            continue
        require(saved["kind"] == "ReturnExampleStep" and not row["outcome"], "unexpected evidence kind")
        name = saved["data"]["step"]
        want = event(source, cut, cut, prior, name, saved["actor"])
        require(all(saved[k] == v for k, v in want.items()), "different actor, evidence or chain")
        if name.endswith("-read"):
            who = owner(saved["actor"])
            require(who in inbox and inbox[who] == dict(state="completed", answer=saved["id"]),
                    "missing owner receipt")
            received[who] = saved["id"]
        prior.append(want)
    if any(row["data"]["step"] == "request" for row in prior):
        require(set(inbox) == {cut.owner, cut.reviewer}, "missing issued commands")
        for who, outcome in inbox.items():
            if who not in received:
                require(outcome == dict(state="recorded", answer=None), "unknown notice outcome")
    return prior


def check(source, steps):
    """Require recorded actors and both actual reads. A narrative correction supplies neither."""
    prior = verify(source, observation(source), steps)
    return "proposal complete" if len(prior) == len(STEPS) else "uncovered · " + STEPS[len(prior)][0]


def replay(recording):
    """The real grant never reaches a correction, whatever the separate proposal says."""
    require(recording["format"] == "q242-example/1", "unknown example")
    source, stopped = recording["throughPause"], recording["revocationControl"]
    terms = source["terms"]
    cancel = dict(format=terms["format"], action="revoke", namespace=terms["namespace"],
                  campaign="harbour", grant=source["grant"])
    require(len(stopped["stop"]) == 1, "missing revocation observation")
    row = stopped["stop"][0]
    require(row["kind"] == "CampaignPermission" and row["data"]["action"] == "revoke"
            and row["seq"] == source["rows"][-1]["seq"] + 1 and row["actor"]["id"] == OPERATOR["id"]
            and row["id"] == key([PREFIX, cancel]) and row["data"]["document"] == key(cancel)
            and stopped["refusal"] == "campaign permission revoked or replaced", "unconfirmed revocation")
    return dict(current="uncovered · no authorized correction", head=source["good"], authorized=False,
                proposal=check(source, recording["independentProposal"]))
