"""CAM-04. One isolated Work stream per parent, with CAM-01 reservation changes in the same transaction."""
from __future__ import annotations

from engine.python import itl_work as itl
from factory.base.refs import key
from factory.rules import campaign_queue as queue, campaigns as membership
from factory.rules.campaigns import require
from factory.services.campaigns import Campaigns, PREFIX

QUEUE = "campaign-queue/v1/"
KIND = "CampaignQueueEntry"
OBSERVER = itl.service("campaign-queue-fixture")
RECORDER = itl.service("campaign-receipts")
HEADER = {"campaign", "membership", "generation", "previous", "reason", "action", "observed", "taskVersion"}


def _cuts(view):
    """Membership at each past decision. An unrelated reservation may have advanced the current head."""
    cuts, opened = {}, {}
    for index, row in enumerate(view["history"], 1):
        data = {k: v for k, v in row.items() if k not in ("id", "actor")}
        if index == 1:
            state = membership.admission(data, row["actor"])
        else:
            del data["campaign"], data["previous"]
            state = membership.decide(state, row["actor"], **data)
            if data["action"] in ("open", "reopen"):
                opened = {**opened, data["item"]: row["previous"]}
            elif data["action"] == "settle":
                opened = {k: v for k, v in opened.items() if k != data["item"]}
        cuts[row["id"]] = dict(state, head=row["id"], position=index, opened=opened,
                               eligible=state["state"] == "active" and not state["holds"])
    return cuts


def _changes(view, actor, reason, effect, finish):
    """Only CAM-01 decisions which leave the membership resources unchanged."""
    if not effect:
        return [], []
    state, head, position = view, view["head"], view["position"]
    changes, ids = [], []
    for action in [effect] + ([dict(action="consolidate")] if finish else []):
        fields = dict(action, generation=view["generation"], evidence=reason)
        after = membership.decide(state, actor, **fields)
        require(membership.resources(after) == membership.resources(state), "unexpected ownership change")
        data = dict(fields, campaign=view["campaign"], previous=head)
        identity = membership.event_id(actor, "CampaignDecision", data)
        item = PREFIX + view["campaign"]
        changes.extend([itl.record(identity, "CampaignDecision", 1, item, data, actor=actor, inputs=[head]),
                        itl.put(item, identity, position)])
        ids.append(identity)
        state, head, position = after, identity, position + 1
    return changes, ids


def _apply(state, view, actor, data):
    action = data["action"]
    require(type(data["generation"]) is int and data["generation"] == view["generation"], "stale generation")
    if actor == RECORDER:
        task = state["tasks"].get(data["task"])
        require(action in ("delivery", "activity", "withdrawn") and data.get("observed")
                and task and task["held"] and task["held"]["version"] == data.get("taskVersion")
                and (action == "withdrawn" or task["version"] == data["taskVersion"]), "wrong receipt observation")
    elif action == "reopen":
        require(actor == membership.DISPATCHER, "only the dispatcher can reopen")
    elif action in queue.FIXTURE:
        require(actor == OBSERVER, "expected a fixture observation")
    else:
        require(membership.owner(actor) == view["manager"], "not the current manager")
    fields = {k: v for k, v in data.items() if k not in HEADER}
    after, effect = queue.fold(state, view, action, data["reason"], fields)
    changes, ids = _changes(view, actor, data["reason"], effect, action == "finish")
    return after, changes, ids


def _identity(actor, data):
    return key([QUEUE, actor, data])


def _inputs(data, linked):
    return sorted({data["membership"], *([data["previous"]] if "previous" in data else []), *linked,
                   *(row["ref"] for row in data.get("observed", []))})


class CampaignQueue:
    """No CLI, journal discovery or delivery. Campaigns rejects anything but the throwaway backend."""
    def __init__(self, journal):
        self.desk = Campaigns(journal)
        self.work = journal

    def _read(self, campaign):
        view = self.desk.inspect(campaign)
        if self.work.value(PREFIX + campaign + "/integration")[0]:
            from factory.services.campaign_workspaces import Branches
            Branches(self.work).head(campaign)  # no dependency release before reconciliation
        item, cuts = QUEUE + campaign, _cuts(view)
        state, history, head, position = queue.empty(view), [], None, 0
        for row in self.work.events(item=item):
            event = row["event"]
            data, actor = event["data"], event["actor"]
            require(event["kind"] == KIND and event["version"] == 1 and data["campaign"] == campaign
                    and event["id"] == _identity(actor, data) and data.get("previous") == head,
                    "incompatible or forked queue history")
            cut = cuts.get(data["membership"])
            require(cut and cut["position"] >= position, "wrong membership history")
            state, _, linked = _apply(state, cut, actor, data)
            position = cut["position"] + len(linked)
            require(event["inputs"] == _inputs(data, linked) and all(
                ref in cuts and cuts[ref]["position"] == cut["position"] + i
                for i, ref in enumerate(linked, 1)), "unmatched reservation history")
            head = event["id"]
            history.append(dict(id=head, actor=actor, **data))
        final = self.work.ask({"value": item})
        current, = final["answers"]
        require(final["head"] == view["snapshot"] and (current["value"], current["generation"]) == (head, len(history)),
                "journal or queue changed during inspection")
        view["opened"] = cuts[view["head"]]["opened"]
        return state, view, history, head

    def inspect(self, campaign):
        state, view, history, head = self._read(campaign)
        return dict({k: view[k] for k in queue.SCOPE}, base=view["base"], membership=view["head"], head=head,
                    history=history, eligible=view["eligible"], holds=view["holds"], control=view["control"],
                    required=state["required"], branch=state["branch"], included=state["included"],
                    line=state["line"], landed=state["landed"], **queue.inspect(state, view))

    def change(self, actor, seen, action, reason, **fields):
        """Pass the previous inspection and an immutable reason reference. Repeat exactly after uncertainty."""
        require(action in queue.MANAGER, "not a manager decision")
        return self._write(actor, seen, action, reason, fields)

    def observe(self, seen, action, evidence, **fields):
        """Stand in for delivery, progress, decision or history evidence. No production authority."""
        require(action in queue.FIXTURE, "not a fixture observation")
        return self._write(OBSERVER, seen, action, evidence, fields)

    def _integration(self, campaign, cut, entries):
        """Stage a queue sequence on the observed journal cut. Only its last step can alter membership."""
        state, view, history, head = self._read(campaign)
        require(view["snapshot"] == cut and view["protected"] and not view["holds"], "campaign changed or held")
        changes, name = [], QUEUE + campaign
        for i, (actor, action, reason, fields) in enumerate(entries):
            if action == "review":
                from factory.services.campaign_receipts import connected
                if connected(self.work, campaign):
                    require(any(e.get("observed") and e.get("item") == fields["item"]
                                and e.get("status") == "in-review" for e in history),
                            "a connected review needs recorded activity")
            data = dict(fields, action=action, reason=reason, campaign=campaign, membership=view["head"],
                        generation=view["generation"])
            if head:
                data["previous"] = head
            state, updates, linked = _apply(state, dict(view, position=len(view["history"])), actor, data)
            require(not linked or i == len(entries) - 1, "membership must change last")
            head = _identity(actor, data)
            changes.extend([*updates, itl.record(head, KIND, 1, name, data, actor=actor, inputs=_inputs(data, linked)),
                            itl.put(name, head, len(history) + i)])
        return changes

    def _write(self, actor, seen, action, reason, fields):
        require(HEADER.isdisjoint(fields), "reserved fields")
        campaign = seen["campaign"]
        data = dict(fields, action=action, reason=reason, campaign=campaign,
                    membership=seen["membership"], generation=seen["generation"])
        if seen["head"] is not None:
            data["previous"] = seen["head"]
        identity = _identity(actor, data)
        state, view, history, head = self._read(campaign)
        if any(row["id"] == identity for row in history):
            return identity
        require(view["head"] == data["membership"] and seen["head"] == head, "stale selection")
        require(view["eligible"], "campaign inactive")
        cut = view["snapshot"]
        selected = queue.inspect(state, view)["summary"]["next"] if action == "assign" else None
        if action in ("delivery", "activity", "withdrawn", "assign", "finish", "reconcile"):
            from factory.services.campaign_receipts import connected, require_closed, require_stopped
            if connected(self.work, campaign):
                require(action in ("assign", "finish", "reconcile"), "use the recorded campaign receipts")
                if action == "reconcile":
                    current = state["tasks"].get(fields.get("task"))
                    require(current and current["held"], "no current reservation")
                    require_stopped(self.work, view, current["held"]["work"])
                else:
                    require_closed(self.work, view, state, fields.get("team"), selected)
        if action in ("review", "branch", "accept", "adopt", "line"):
            require(not self.work.value(PREFIX + campaign + "/integration")[0],
                    "use the tested campaign head for evidence")
        if action in queue.MANAGER:
            # A reservation belongs to its actual team. Only queue-wide
            # decisions with no assigned team use the commission marker's team.
            task = state["tasks"].get(fields.get("task")) if isinstance(fields.get("task"), str) else None
            team = (task["held"]["work"]["team"] if task and task["held"]
                    else fields.get("team", view["retained"][0]))
            require(cut == self.desk.authorize(actor, campaign, view["head"], data["generation"], team),
                    "journal changed during authorization")
        _, changes, linked = _apply(state, dict(view, position=len(view["history"])), actor, data)
        if action in ("assign", "finish"):
            from factory.services.dispatch_campaign import execution
            assignment = (state["tasks"][selected], fields["phase"]) if action == "assign" else None
            execution(self.work, view, assignment=assignment)
        item = QUEUE + campaign
        self.work.apply(*changes, itl.record(identity, KIND, 1, item, data, actor=actor, inputs=_inputs(data, linked)),
                        itl.put(item, identity, len(history)), id=identity, expect=cut)
        return identity
