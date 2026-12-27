"""CAM-01. Atomic membership in a disposable ITL journal. No live command or journal discovery."""
from __future__ import annotations

from factory.base import pairing
from factory.base.refs import key
from factory.rules import campaigns as rules
from factory.rules.campaigns import require
from engine.python import itl_work as itl

PREFIX = "campaign/v1/"


def protection(state, part):
    return PREFIX + "fixture/" + state["campaign"] + "/" + part


def binding(state, control):
    return key([[state[k] for k in ("campaign", "parent", "frozen", "base", "manager", "generation")], control])


def _values(work, names):
    return {r["name"]: r for r in pairing.values(work, *sorted(names))}


def _commission(state):
    return {pairing.reservation(field, state[field]) for field in ("parent", "frozen")}


def rounds(work, **keys):
    """The rounds that campaigns opened for their own participants, by assignment and in the journal's order."""
    return {row["event"]["data"]["member"]: row["event"]["data"] for row in work.events(kind="CampaignRound", **keys)}


def _roster(work, state):
    """Check both directions, including the recorded close. A window title or a stopped flag proves nothing.
    Returns who has a round of this campaign open."""
    teams = state["retained"]
    if not teams:
        return {}
    members = {m["seat"]: m for m in state["members"] if m["team"] in teams}
    expected = {"pairs/session/" + state["manager"]: None, "dispatch/standing/entry/" + state["parent"]: None}
    assignments, known, editing, own = {}, {}, {}, rounds(work, campaign=state["campaign"])
    for row in work.events(kind="PairAssigned"):
        event = row["event"]
        data = event["data"]
        assignments[data["seat"]] = known[event["id"]] = event
        if data["role"] in pairing.EDITORS:
            editing.setdefault((data["team"], data["round"]), {})[data["seat"]] = event
    closed = {r["event"]["data"]["member"]: r["event"] for r in work.events(kind="PairHandoff")}
    owners = {state["manager"]}
    # An open partner can keep the round busy even after the first seat closed.
    commissioned = [known[m["assignment"]]["data"] for m in members.values() if m["assignment"] in known]
    prior, open_ = {(data["team"], data["round"]) for data in commissioned}, {}
    for seat, event in assignments.items():
        data = event["data"]
        if data["team"] in teams or (data["team"], data["round"]) in prior:
            expected[pairing.active(seat)] = None
    for name, m in members.items():
        ref = m["assignment"]
        original, latest, end = known.get(ref), assignments.get(name), closed.get(ref)
        require(original and original["data"]["seat"] == name and rules.owner(original["actor"]) == m["owner"]
                and all(m[k] == original["data"].get(k) for k in ("role", "workspace", "folder")),
                "changed assignment or workspace")
        require(end and end["id"] == key(["closed", ref]) and end["data"]["state"] == "closed"
                and end["inputs"] == [ref] and end["actor"] == original["actor"], "no confirmed close")
        if latest["id"] != ref:  # Since then only rounds of this campaign, with the same owner, workspace and team.
            require(latest["id"] in own and latest["actor"] == original["actor"]
                    and all(m[k] == latest["data"].get(k) for k in ("role", "team", "workspace", "folder")),
                    "changed assignment or workspace")
            end = closed.get(latest["id"])
            if not (end and end["id"] == key(["closed", latest["id"]]) and end["actor"] == original["actor"]):
                open_[name] = latest["id"]
        session = "pairs/session/" + m["owner"]
        owners.add(m["owner"])
        expected.update({pairing.active(name): open_.get(name), "pairs/owner/" + name: session, session: name,
                         "pairs/home/" + name: m["folder"], "pairs/workspace/" + m["workspace"]: name})
        if name not in open_:  # In an open round its owner reconciles an interrupted move. The others go on.
            expected["pairs/moving/" + name] = None
    # Standing dispatch reserved the original editor IDs, before any regrouping.
    sources = [{n: m["assignment"] for n, m in members.items() if m["team"] == t} for t in teams]
    for previous in prior:
        editors = editing.get(previous, {})
        require(sorted(e["data"]["role"] for e in editors.values()) == sorted(pairing.EDITORS),
                "ambiguous previous pair")
        sources.append({name: event["id"] for name, event in editors.items()})
    for source in sources:
        expected["dispatch/standing/start/" + key(source)] = None
    # Approval can outlive a round. A receipt alone does not settle an assignment.
    for row in work.events(kind="DispatchDelivery"):
        if row["event"]["data"]["owner"] in owners:
            require(row["command"]["state"] == "withdrawn", "outstanding ordinary offer")
    current = _values(work, expected)
    for name, value in expected.items():
        require(current[name]["value"] == value, "assignment, owner, workspace or standing reservation changed")
        if name.startswith("pairs/active/"):
            require(current[name]["generation"] > 0, "missing assignment history")
    return open_


def _fold(work, campaign):
    """Reconstruct the exact chain, including prior managers and evidence, from events alone."""
    state, history, previous = None, [], None
    for row in work.events(item=PREFIX + campaign):
        event = row["event"]
        data, actor, kind = event.get("data", {}), event["actor"], event["kind"]
        require(event["version"] == 1 and data.get("campaign") == campaign
                and event["id"] == rules.event_id(actor, kind, data), "incompatible campaign history")
        if state is None:
            require(kind == "CampaignAdmitted" and event["inputs"] == sorted(m["assignment"] for m in data["members"]),
                    "missing or inconsistent admission")
            state = rules.admission(data, actor)
        else:
            require(kind == "CampaignDecision" and data["previous"] == previous
                    and event["inputs"] == [previous], "forked campaign history")
            state = rules.decide(state, actor, **{k: v for k, v in data.items() if k not in ("campaign", "previous")})
        previous = event["id"]
        history.append(dict(id=previous, actor=actor, **data))
    return state, previous, history


class Campaigns:
    """Use the inspected head and generation for writes. Successful retries return only the original receipt."""
    def __init__(self, journal):
        from .campaign_fixture import Journal
        require(type(journal) is Journal, "campaigns require the isolated fixture")
        self.work = journal

    def _snapshot(self, campaign):
        pairing.word(campaign, "campaign ID")
        cut = self.work.ask({"status": {}}, {"value": "dispatch/stopped"}, {"value": PREFIX + campaign})
        status, stopped, selected = cut["answers"]
        state, head, history = _fold(self.work, campaign)
        require((head, len(history)) == (selected["value"], selected["generation"]), "campaign history changed")
        open_ = {}
        control = dict(paused=status["paused"], stopped=stopped["value"] is not None,
                       journalGeneration=status["generation"], dispatchGeneration=stopped["generation"])
        if state:
            claims = rules.resources(state) | _commission(state)
            require(all(r["value"] == campaign for r in _values(self.work, claims).values()),
                    "inconsistent campaign ownership")
            open_ = _roster(self.work, state)
        return cut["head"], control, state, head, history, open_

    def _ready(self, state, control):
        if control["paused"] or control["stopped"]:
            return False
        names = [protection(state, p) for p in rules.PROTECTIONS]
        return all(r["value"] == binding(state, control) for r in _values(self.work, names).values())

    def inspect(self, campaign):
        cut, control, state, head, history, open_ = self._snapshot(campaign)
        require(state, "unknown campaign")
        ready = self._ready(state, control)
        require(cut == self.work.ask({"status": {}})["head"], "journal changed during inspection")
        return dict(state, head=head, history=history, snapshot=cut, control=control, protected=ready, rounds=open_,
                    eligible=ready and state["state"] == "active" and not state["holds"])

    def lookup(self, field, value):
        """Find membership by seat, team, session digest, workspace, folder digest or permanent commission."""
        require(field in ("seat", "team", "owner", "workspace", "folder", "parent", "frozen"), "unknown resource")
        marker = pairing.reservation(field, pairing.word(value))
        campaign, _ = self.work.value(marker)
        if campaign is None:
            return None
        view = self.inspect(campaign)
        # A manager's integration workspace is claimed with the branch (campaign_workspaces), not with the roster.
        place = {pairing.reservation(k, row["event"]["data"][k]) for row in self.work.events(kind="CampaignBranch", campaign=campaign)
                 for k in ("workspace", "folder") if k in row["event"]["data"]}
        require(marker in rules.resources(view) | _commission(view) | place, "inconsistent reservation")
        return view

    def authorize(self, actor, campaign, previous, generation, team):
        """For downstream work, pass the returned value to Work.apply(expect=...) in this same journal."""
        view = self.inspect(campaign)
        require(view["eligible"] and view["head"] == previous and rules.owner(actor) == view["manager"]
                and type(generation) is int and view["generation"] == generation and team in view["retained"],
                "campaign work is inactive or ownership changed")
        return view["snapshot"]

    def admit(self, actor, proposal):
        rules.admission(proposal, actor)
        return self._write(actor, "CampaignAdmitted", proposal)

    def change(self, actor, campaign, previous, generation, action, evidence, **fields):
        require(action != "reopen", "reopen through the failed private trial")
        data = dict(campaign=campaign, previous=previous, generation=generation, action=action, evidence=evidence, **fields)
        if self.work.real and action in ("pause", "hold", "abandon", "replace", "resume", "clear", "close"):
            with pairing.lock(pairing.common_dir(self.work.root), "campaign-state-" + campaign):
                return self._write(actor, "CampaignDecision", data)
        return self._write(actor, "CampaignDecision", data)

    def _write(self, actor, kind, data):
        campaign = data["campaign"]
        identity = rules.event_id(actor, kind, data)
        cut, control, state, head, history, open_ = self._snapshot(campaign)
        if any(entry["id"] == identity for entry in history):
            return identity
        require(not control["paused"], "journal paused")
        require(not control["stopped"] or data.get("action") in ("pause", "hold", "abandon"), "dispatch stopped")
        changes = []
        if kind == "CampaignAdmitted":
            require(state is None, "campaign ID already commissioned")
            after = rules.admission(data, actor)
            if gate := getattr(self.work, "intake_gate", None):
                changes.append(gate.parent(after, admit=True))
            require(data["base"] == self.work.base, "commission needs the exact starting revision")
            for name, row in _values(self.work, _commission(data)).items():
                require(row["generation"] == 0, "parent Q or frozen edition already commissioned")
                changes.append(itl.put(name, campaign, 0))
            inputs = sorted(m["assignment"] for m in data["members"])
        else:
            require(state and head == data["previous"], "stale campaign decision")
            after = rules.decide(state, actor, **{k: v for k, v in data.items() if k not in ("campaign", "previous")})
            if state.get("correction"):
                require(data["action"] not in ("open", "consolidate") and
                        (data["action"] != "settle" or state["state"] == "abandoned"), "use the correction queue")
            if data["action"] in ("start", "resume", "open", "consolidate", "close"):
                if gate := getattr(self.work, "intake_gate", None):
                    gate.parent(after)
                    if data["action"] == "open":
                        gate.campaign_open(campaign)
                require(self._ready(after, control), "dispatch, workspace and writer protections required")
            if data["action"] == "close" and self.work.value(PREFIX + state["campaign"] + "/integration")[0]:
                from .campaign_integration import Integration, _last
                reply = _last(Integration(self.work, state["campaign"]).history(), "writer")
                require(reply and reply["result"] == "accepted", "close follows the accepted combined return")
            if data["action"] == "release":
                require(not any(m["seat"] in open_ for m in state["members"] if m["team"] == data["team"]),
                        "both partners close their campaign round first")
            inputs = [head]
        before_keys, after_keys = rules.resources(state), rules.resources(after)
        if after_keys - before_keys:
            _roster(self.work, after)
        changed = before_keys ^ after_keys
        if changed:
            for name, row in _values(self.work, changed).items():
                adding = name in after_keys
                require(row["value"] == (None if adding else campaign), "resource already reserved")
                changes.append(itl.put(name, campaign if adding else None, row["generation"]))
        # One optimistic transaction also fences changes in the roster, deliveries and protection inputs.
        self.work.apply(*changes, itl.record(identity, kind, 1, PREFIX + campaign, data, actor=actor, inputs=inputs),
                        itl.put(PREFIX + campaign, identity, len(history)), id=identity, expect=cut)
        return identity
