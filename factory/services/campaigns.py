"""CAM-01. Atomic membership in a disposable ITL journal. No live command or journal discovery."""
from __future__ import annotations

from factory.base import pairing
from factory.base.refs import key
from factory.rules import campaigns as rules
from factory.rules.campaigns import require
from engine.python import itl_work as itl
from factory.services.campaign_roster import observe, rounds  # noqa: F401 (the workspaces ask for the rounds here)

PREFIX = "campaign/v1/"


def protection(state, part):
    return PREFIX + "fixture/" + state["campaign"] + "/" + part


def binding(state, control):
    return key([[state[k] for k in ("campaign", "parent", "frozen", "base", "manager", "generation")], control])


def decision_lock(work, campaign):
    """Keep the campaign decision stable until its Git effect is durable."""
    return pairing.lock(pairing.common_dir(work.root), "campaign-state-" + campaign)


def _values(work, names):
    return {r["name"]: r for r in pairing.values(work, *sorted(names))}


def _commission(state):
    return {pairing.reservation(field, state[field]) for field in ("parent", "frozen")}


def _fold(work, campaign):
    """Reconstruct the exact chain, including prior managers and evidence, from events alone. With the place of the admission."""
    state, history, previous, admitted = None, [], None, 0
    for row in work.events(item=PREFIX + campaign):
        event = row["event"]
        data, actor, kind = event.get("data", {}), event["actor"], event["kind"]
        require(event["version"] == 1 and data.get("campaign") == campaign
                and event["id"] == rules.event_id(actor, kind, data), "incompatible campaign history")
        if state is None:
            require(kind == "CampaignAdmitted" and event["inputs"] == sorted(m["assignment"] for m in data["members"]),
                    "missing or inconsistent admission")
            state, admitted = rules.admission(data, actor), row["seq"]
        else:
            require(kind == "CampaignDecision" and data["previous"] == previous
                    and event["inputs"] == [previous], "forked campaign history")
            state = rules.decide(state, actor, **{k: v for k, v in data.items() if k not in ("campaign", "previous")})
        previous = event["id"]
        history.append(dict(id=previous, actor=actor, **data))
    return state, previous, history, admitted


class Campaigns:
    """Use the inspected head and generation for writes. Successful retries return only the original receipt."""
    def __init__(self, journal):
        from factory.services.campaign_fixture import Journal
        require(type(journal) is Journal, "campaigns require the isolated fixture")
        self.work = journal

    def _snapshot(self, campaign):
        pairing.word(campaign, "campaign ID")
        cut = self.work.ask({"status": {}}, {"value": "dispatch/stopped"}, {"value": PREFIX + campaign})
        status, stopped, selected = cut["answers"]
        state, head, history, admitted = _fold(self.work, campaign)
        require((head, len(history)) == (selected["value"], selected["generation"]), "campaign history changed")
        open_, changed = {}, []
        control = dict(paused=status["paused"], stopped=stopped["value"] is not None,
                       journalGeneration=status["generation"], dispatchGeneration=stopped["generation"])
        if state:
            claims = rules.resources(state) | _commission(state)
            require(all(r["value"] == campaign for r in _values(self.work, claims).values()),
                    "inconsistent campaign ownership")
            open_, changed = observe(self.work, state, since=admitted)
        return cut["head"], control, state, head, history, open_, changed

    def _ready(self, state, control):
        if control["paused"] or control["stopped"]:
            return False
        names = [protection(state, p) for p in rules.PROTECTIONS]
        return all(r["value"] == binding(state, control) for r in _values(self.work, names).values())

    def inspect(self, campaign, *, changed=False):
        """The verified campaign. After a seat has changed this refuses, unless CHANGED asks for what is still known. That view
        says under `changed` what no longer fits. It is never eligible and only serves to contain the campaign."""
        cut, control, state, head, history, open_, differs = self._snapshot(campaign)
        require(state, "unknown campaign")
        require(changed or not differs, differs and differs[0][1])
        ready = not differs and self._ready(state, control)
        require(cut == self.work.ask({"status": {}})["head"], "journal changed during inspection")
        return dict(state, head=head, history=history, snapshot=cut, control=control, protected=ready, rounds=open_,
                    changed=[dict(team=team, why=why) for team, why in differs], eligible=ready and state["state"] == "active" and not state["holds"])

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

    def pause_for_revocation(self, campaign, revocation):
        """Build the membership part of the permission transaction, even for a changed seat or a hold."""
        item = PREFIX + campaign
        state, head, history, _ = _fold(self.work, campaign)
        require(state and self.work.value(item) == (head, len(history)), "campaign history changed")
        if state["state"] == "paused" or state["state"] in rules.TERMINAL:
            return [itl.check(name=item, generation=len(history))]
        fields = dict(action="pause", generation=state["generation"], evidence=revocation)
        rules.decide(state, rules.DISPATCHER, **fields)
        data = dict(fields, campaign=campaign, previous=head)
        identity = rules.event_id(rules.DISPATCHER, "CampaignDecision", data)
        return [itl.record(identity, "CampaignDecision", 1, item, data, actor=rules.DISPATCHER, inputs=[head]),
                itl.put(item, identity, len(history))]

    def admit(self, actor, proposal):
        rules.admission(proposal, actor)
        return self._write(actor, "CampaignAdmitted", proposal)

    def change(self, actor, campaign, previous, generation, action, evidence, **fields):
        require(action != "reopen", "reopen through the failed private trial")
        data = dict(campaign=campaign, previous=previous, generation=generation, action=action, evidence=evidence, **fields)
        if self.work.real and action in ("pause", "hold", "abandon", "replace", "resume", "clear", "close"):
            with decision_lock(self.work, campaign):
                return self._write(actor, "CampaignDecision", data)
        return self._write(actor, "CampaignDecision", data)

    def _write(self, actor, kind, data):
        campaign = data["campaign"]
        identity = rules.event_id(actor, kind, data)
        cut, control, state, head, history, open_, differs = self._snapshot(campaign)
        if any(entry["id"] == identity for entry in history):
            return identity
        require(not differs or actor == rules.DISPATCHER and rules.contained(state, data, {team for team, _ in differs}),
                differs and differs[0][1])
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
                if data["action"] in ("resume", "open", "consolidate"):
                    from factory.services.dispatch_campaign import execution
                    execution(self.work, dict(after, protected=True, control=control))
            if data["action"] == "close" and self.work.value(PREFIX + state["campaign"] + "/integration")[0]:
                from factory.services.campaign_integration import Integration, _last
                reply = _last(Integration(self.work, state["campaign"]).history(), "writer")
                require(reply and reply["result"] == "accepted", "close follows the accepted combined return")
            if data["action"] == "release":
                require(not any(m["seat"] in open_ for m in state["members"] if m["team"] == data["team"]),
                        "both partners close their campaign round first")
            inputs = [head]
        before_keys, after_keys = rules.resources(state), rules.resources(after)
        if after_keys - before_keys:
            _, differs = observe(self.work, after)
            require(not differs, differs and differs[0][1])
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
