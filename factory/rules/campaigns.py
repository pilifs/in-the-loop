"""Campaign membership v1. One immutable admission followed by decisions on its exact head."""
from __future__ import annotations

import re

from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import full_sha, key

DISPATCHER = {"kind": "service", "id": "campaign-fixture-dispatcher", "known": "process"}
PROTECTIONS = ("dispatch", "workspace", "writer")
TERMINAL = ("closed", "abandoned")


def require(condition, why):
    if not condition:
        raise Problem(why)


def digest(value):
    require(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value), "expected a digest")
    return value


def owner(actor):
    require(isinstance(actor, dict) and actor.get("kind") == "agent" and actor.get("client")
            and actor.get("id"), "expected an identified manager or pair session")
    return pairing.session(actor).split("/")[-1]


def validate(proposal):
    """The frozen roster describes the exact previous assignments. Never fill in a new owner on retry."""
    require(isinstance(proposal, dict) and
            set(proposal) == {"campaign", "parent", "edition", "frozen", "base", "manager", "members"},
            "incomplete or unknown commission")
    require(isinstance(proposal["campaign"], str) and isinstance(proposal["parent"], str), "expected campaign and Q")
    pairing.word(proposal["campaign"], "campaign ID")
    require(re.fullmatch(r"Q[1-9][0-9]{0,15}", proposal["parent"]), "expected one parent Q")
    require(type(proposal["edition"]) is int and proposal["edition"] > 0, "expected a numbered edition")
    digest(proposal["frozen"])
    full_sha(proposal["base"])
    digest(proposal["manager"])
    members = proposal["members"]
    require(isinstance(members, list) and 4 <= len(members) <= 10, "allocate two to five pairs")
    teams = {}
    for m in members:
        require(isinstance(m, dict) and set(m) == {"seat", "team", "role", "workspace", "folder", "owner", "assignment"}
                and all(isinstance(value, str) for value in m.values()),
                "incomplete or unknown member")
        for field in ("seat", "team", "workspace"):
            pairing.word(m[field], field)
        for field in ("folder", "owner", "assignment"):
            digest(m[field])
        teams.setdefault(m["team"], []).append(m["role"])
    require(all(sorted(roles) == sorted(pairing.EDITORS) for roles in teams.values()),
            "each team needs one worker and one reviewer")
    for field in ("seat", "workspace", "folder", "owner", "assignment"):
        require(len({m[field] for m in members}) == len(members), f"duplicate {field}")
    require(all(m["owner"] != proposal["manager"] for m in members), "manager cannot occupy a seat")
    return sorted(teams)


def admission(proposal, actor):
    require(actor == DISPATCHER, "only the fixture dispatcher can admit")
    teams = validate(proposal)
    return dict(proposal, version=1, state="admitted", generation=1, retained=teams, holds=[], outstanding={},
                previousState=None)


def decide(state, actor, action, *, generation, evidence, **fields):
    """Reduce a decision without reading the journal. Evidence is a reference digest, never its contents."""
    require(type(generation) is int and generation == state["generation"], "stale manager generation")
    digest(evidence)
    dispatcher = actor == DISPATCHER
    require(dispatcher or owner(actor) == state["manager"], "not the current manager")
    if action in ("start", "replace", "resume", "clear", "close", "abandon", "release", "reopen"):
        require(dispatcher, "only the fixture dispatcher can do this")
    expected = {"replace": {"replacement"}, "release": {"team"}, "hold": {"item"}, "clear": {"item"},
                "reopen": {"task", "team", "item", "expectedBase", "mainline", "trial", "disposition", "failure"},
                "open": {"team", "item"}, "settle": {"item"}}
    require(set(fields) == expected.get(action, set()), "wrong fields for campaign decision")
    if "team" in fields:
        require(fields["team"] in state["retained"], "team is not reserved")
    if "item" in fields:
        item = digest(fields["item"])
    phase, held, work = state["state"], state["holds"], state["outstanding"]
    require(state["retained"], "membership already released")
    if action == "pause":
        require(phase in ("admitted", "active", "consolidating"), "cannot pause here")
        return dict(state, state="paused", previousState=phase)
    if action == "replace":
        require(phase == "paused", "pause before replacing the manager")
        successor = digest(fields["replacement"])
        require(successor != state["manager"] and all(m["owner"] != successor for m in state["members"]),
                "replacement needs a different session")
        return dict(state, manager=successor, generation=generation + 1)
    if action == "abandon":
        require(phase not in TERMINAL, "already terminal")
        return dict(state, state="abandoned", previousState=phase)
    if action == "hold":
        require(item not in held, "hold already recorded")
        return dict(state, holds=sorted([*held, item]))
    if action == "clear":
        require(item in held, "unknown hold")
        return dict(state, holds=[h for h in held if h != item])
    if action == "settle":
        require(item in work, "unknown outstanding item")
        require(dispatcher or phase == "active", "dispatcher must reconcile inactive work")
        return dict(state, outstanding={k: v for k, v in work.items() if k != item})
    require(not held, "unresolved hold")
    if action == "reopen":
        require(phase == "consolidating" and not work, "only a settled consolidation can reopen")
        require(fields["disposition"] in ("refused", "never-sent")
                and fields["failure"] in ("failed", "conflict"), "need a settled return and a failed trial")
        require(full_sha(fields["expectedBase"]) != full_sha(fields["mainline"]), "the line has not moved")
        digest(fields["trial"])
        prefix = state["campaign"] + "/task/"
        require(isinstance(fields["task"], str) and fields["task"].startswith(prefix), "wrong campaign task")
        pairing.word(fields["task"][len(prefix):])
        return dict(state, state="active", correction=dict(fields, generation=generation),
                    outstanding={item: fields["team"]})
    if action == "open":
        require(phase == "active" and item not in work, "work requires an active campaign and fresh item")
        if repair := state.get("correction"):
            require(fields["team"] == repair["team"] and set(work) == {repair["item"]},
                    "only the responsible pair can take the correction")
        return dict(state, outstanding={**work, item: fields["team"]})
    if action == "resume":
        require(phase == "paused", "campaign is not paused")
        return dict(state, state=state["previousState"], previousState=None)
    require(not work, "reconcile outstanding work first")
    if action == "release":
        require(phase in TERMINAL, "end the campaign before releasing a pair")
        return dict(state, retained=[t for t in state["retained"] if t != fields["team"]])
    transitions = {("admitted", "start"): "active", ("active", "consolidate"): "consolidating",
                   ("consolidating", "close"): "closed"}
    require((phase, action) in transitions, "invalid campaign transition")
    after = dict(state, state=transitions[phase, action])
    if action == "consolidate":
        after.pop("correction", None)
    return after


def contained(state, data, teams):
    """What the dispatcher may still record after a seat of one of these TEAMS has changed. None of it starts work, and a changed
    team keeps its reservation. First stop the campaign, then reconcile it, then release the others."""
    action, over = data["action"], state["state"] in TERMINAL
    return (action in ("pause", "hold", "abandon") or action == "settle" and (over or state["state"] == "paused")
            or over and (action == "clear" or action == "release" and data["team"] not in teams))


def resources(state):
    """Physical and logical names both matter. A closed round still has a home folder."""
    if not state or not state["retained"]:
        return set()
    keys = {("owner", state["manager"])}
    for m in state["members"]:
        if m["team"] in state["retained"]:
            keys.update((field, m[field]) for field in ("team", "seat", "owner", "workspace", "folder"))
    return {pairing.reservation(field, value) for field, value in keys}


def event_id(actor, kind, data):
    return key(["campaign/v1", actor, kind, data])
