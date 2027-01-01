"""Read an inert CAM-01/03/04/05 prefix without opening an operational journal."""
from factory.base.refs import full_sha, key
from factory.landing.campaign_line import ref
from factory.rules import campaign_branches, campaign_integration, campaign_queue, campaign_restore
from factory.rules.campaigns import event_id, owner, require
from factory.rules.pair_dispatch import decode
from factory.services import campaign_queue as entries, campaigns
from factory.services.campaign_integration import KIND


def streams(name):
    member = campaigns.PREFIX + name
    return member, member + "/branch", entries.QUEUE + name, member + "/integration"


class _Prefix:
    def __init__(self, cut):
        self.rows = cut["rows"]
        self.by_id = {r["event"]["id"]: r for r in self.rows}
        require(cut["seq"] == len(self.by_id) == len(self.rows)
                and all(r["seq"] == i for i, r in enumerate(self.rows, 1)), "incomplete journal prefix")
        for tip in cut["tips"]:
            events = list(self.events(item=tip["name"]))
            require(events and len(events) == tip["generation"] and events[-1]["event"]["id"] == tip["value"],
                    "journal tail differs from its pointer")

    def events(self, *, item):
        return (r for r in self.rows if r["event"]["item"] == item)

    def event(self, identity, kind):
        row = self.by_id.get(identity)
        require(row and row["event"]["kind"] == kind, "missing assignment or report")
        return row["event"]


def _queue(log, cuts, view):
    q = campaign_queue.empty(view)
    previous, position = None, 0
    for row in log.events(item=entries.QUEUE + view["campaign"]):
        e = row["event"]
        data, actor = e["data"], e["actor"]
        at = cuts[data["membership"]]
        require(e["kind"] == entries.KIND and data.get("previous") == previous and data["campaign"] == view["campaign"]
                and e["id"] == entries._identity(actor, data) and at["position"] >= position, "inconsistent queue history")
        q, _, linked = entries._apply(q, at, actor, data)
        require(e["inputs"] == entries._inputs(data, linked) and all(
            cuts[identity]["position"] == at["position"] + n for n, identity in enumerate(linked, 1)),
            "queue and membership disagree")
        previous, position = e["id"], at["position"] + len(linked)
    return q


def _review(log, review, view):
    work = review["work"]
    for role, state in (("worker", "handoff"), ("reviewer", "reviewed")):
        report = review["reports"][role]
        member = report["member"]
        assignment = log.event(member, "PairAssigned")
        assigned = log.event(key(["campaign-round", member]), "CampaignRound")["data"]
        event = log.event(report["report"], "PairHandoff")
        actual = event["data"]
        who = owner(assignment["actor"])
        require(assigned["member"] == member and assigned["seat"] == assignment["data"]["seat"]
                and all(assigned[k] == work[k] for k in ("team", "round", "base", "generation", "campaign"))
                and event["inputs"] == [member] and actual["member"] == member and actual.get("report")
                and owner(event["actor"]) == report["owner"] == who
                and log.by_id[event["id"]]["seq"] == report["seq"]
                and report["state"] == actual["state"] == state
                and report["revision"] == actual["revision"] == review["revision"]
                and report["base"] == actual["base"] == work["base"]
                and report["phase"] == actual["phase"] == work["phase"]
                and report["team"] == assignment["data"]["team"] == work["team"]
                and report["round"] == assignment["data"]["round"] == work["round"]
                and report["generation"] == work["generation"]
                and any(m["role"] == role and m["owner"] == who and m["seat"] == assignment["data"]["seat"]
                        for m in view["members"]), "review does not match the assigned pair")
    require(review["reports"]["worker"]["seq"] < review["reports"]["reviewer"]["seq"]
            and owner(review["actor"]) == review["reports"]["reviewer"]["owner"], "wrong review order or actor")


def _checks(checks, revision, required):
    named = checks["named"]
    require(checks["revision"] == revision and "whole" in named
            and set(required) <= {key(["check", name]) for name in named}
            and campaign_integration.result(named) == checks["result"], "incomplete trial checks")


def inventory(cut, refs, bodies):
    """Check the same immutable facts both at capture and after the old installation is gone."""
    name = cut["campaign"]
    log = _Prefix(cut)
    member, branch, queue, integration = streams(name)
    require([p["name"] for p in cut["tips"]] == [member, branch, queue, integration], "missing stream")
    state, _, history, _ = campaigns._fold(log, name)
    cuts = entries._cuts(dict(history=history))
    q = _queue(log, cuts, state)
    previous, b, moves = history[0]["id"], None, {}
    for row in log.events(item=branch):
        e = row["event"]
        data = e["data"]
        require(e["kind"] == "CampaignBranch" and data["campaign"] == name and data["membership"] in cuts
                and e["id"] == event_id(e["actor"], e["kind"], data)
                and data["previous"] == previous and e["inputs"] == [previous], "broken branch history")
        b, previous = campaign_branches.step(b, data), e["id"]
        moves[previous] = data
    require(b["heads"][0] == state["base"] and q["branch"] == b["head"], "queue and private head disagree")
    expected = {ref(name): b["head"]}
    for oid in b["heads"][1:] + b["kept"]:
        expected[ref(name, "pins/" + oid)] = oid
    docs, advances, trials = {}, [], []
    required_objects = {state["base"]}
    referenced = set()
    allowed = {"CampaignAdmitted", "CampaignDecision", "CampaignBranch", entries.KIND, KIND,
               "PairAssigned", "PairHandoff", "CampaignRound"}
    for row in log.rows:
        event = row["event"]
        data = event["data"]
        require(event["kind"] in allowed and event["version"] == 1
                and data.get("campaign", name) == name, "journal contains uncovered work")
        if event["kind"] == "PairHandoff" and "revision" in data:
            required_objects.add(full_sha(data["revision"]))
        referenced.update(data[k] for k in ("reason", "evidence", "frozen") if k in data)
        referenced.update(spec["content"] for spec in data.get("specs", []))
    for row in log.events(item=integration):
        e = row["event"]
        data = e["data"]
        inputs = sorted([data["membership"], data["branch"]] + list(docs)[-1:])
        require(e["kind"] == KIND and data["campaign"] == name and data["membership"] in cuts
                and data["branch"] in moves and e["inputs"] == inputs
                and e["id"] == key([KIND, e["actor"], data, inputs]), "broken integration history")
        body = decode(bodies[data["document"]])
        doc = dict(body, **data, id=e["id"], actor=e["actor"])
        docs[e["id"]] = doc
        action = data["action"]
        if action == "start":
            _checks(doc["checks"], state["base"], [])
        elif action == "review":
            _review(log, doc, state)
            required_objects.add(full_sha(doc["revision"]))
        elif action == "trial":
            require(doc["operation"] == "child", "unsupported trial needs separate coverage")
            reviewed = docs[doc["review"]]
            task = reviewed["work"]["task"]
            require(reviewed["positive"] is True and reviewed["revision"] == doc["source"]
                    and key(q["tasks"][task]["criteria"]) == reviewed["criteria"], "missing reviewed trial input")
            _checks(doc["individual"], doc["source"], [q["required"][task]])
            for oid in {doc["source"], doc.get("candidate", doc["source"])}:
                expected[ref(name, "trials/" + oid)] = full_sha(oid)
            if "candidate" in doc:
                _checks(doc["checks"], doc["candidate"], [q["required"][t] for t in [task, *doc["members"]]])
                require(doc["result"] == doc["checks"]["result"], "trial outcome changed")
            if doc["result"] != "passed":
                attempt = next((a for a in q["tasks"][task]["attempts"] if a["work"] == reviewed["work"]), None)
                require(attempt and key({k: v for k, v in body.items() if k != "control"})
                        in attempt.get("corrections", []), "missing correction for failed trial")
            trials.append(doc)
        elif action == "advance":
            trial, local = docs[doc["trial"]], doc["local"]
            require(trial["result"] == "passed" and trial["candidate"] == doc["after"]
                    and trial["before"] == doc["before"] and trial["checks"] == doc["checks"]
                    and local == doc["accepted"] and local["review"] == trial["review"]
                    and local["revision"] == trial["source"] and local["checks"] == key(doc["checks"])
                    and key(local) == doc["receipt"] == q["tasks"][local["task"]]["accepted"]
                    and any(m["head"] == doc["after"] and m["evidence"] == doc["receipt"] for m in moves.values()),
                    "unmatched local acceptance")
            advances.append(doc)
        else:
            require(False, "uncovered integration action")
    require(ref(name, "seats") in refs, "missing workspace reservations")
    expected[ref(name, "seats")] = refs[ref(name, "seats")]
    require(refs == expected, "missing or inconsistent private refs")
    require([a["after"] for a in advances] == b["heads"][1:], "missing private advance")
    pending = cut["pending"]
    return dict(membership=state, branch=b, queue=q, documents=docs, trials=trials,
                referenceOnly=sorted(referenced - log.by_id.keys() - bodies.keys()),
                requiredObjects=sorted(required_objects), effects=campaign_restore.reconcile(pending["advances"], advances),
                editsOutsideBackup=pending["edits"], paused=True, eligible=False)
