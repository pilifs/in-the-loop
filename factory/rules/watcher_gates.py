"""Ordinary landing evidence v1. Pure checks on the watcher's projections, never on producer files."""
from __future__ import annotations

import re

from factory.base.refs import key

IDENTITY = ("repository", "team", "round", "phase", "base", "edition", "scope", "assignment",
            "reviewers", "handoff", "revision", "expectedLine")
SCOPE = ("team", "round", "phase", "base", "edition")


class Refusal(Exception):
    """Only fixed reason codes leave the evaluator. No report contents or failed input bytes."""

    def __init__(self, reason, disposition="blocked", impact="revision"):
        super().__init__(reason)
        self.reason, self.disposition, self.impact = reason, disposition, impact


def require(ok, reason, disposition="blocked", impact="revision"):
    if not ok:
        raise Refusal(reason, disposition, impact)


def fields(row, names, reason, *, optional=(), impact="revision"):
    expected = set(names.split() if isinstance(names, str) else names)
    require(type(row) is dict and expected <= row.keys() <= expected.union(optional),
            reason, impact=impact)


def number(value, minimum=0):
    return type(value) is int and value >= minimum


def digest(value, sizes=(64,)):
    return (type(value) is str and len(value) in sizes and re.fullmatch("[0-9a-f]+", value) is not None
            and value.strip("0") != "")


def name(value):
    return type(value) is str and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}", value) is not None


def sequence(value, valid, *, required=False):
    return (type(value) is list and (not required or bool(value))
            and all(valid(entry) for entry in value) and len(set(value)) == len(value))


def version(row):
    return type(row["version"]) is int and row["version"] == 1


def identity(row):
    return {k: row[k] for k in IDENTITY}


def scope(row):
    return key({k: row[k] for k in SCOPE})


def proposal(p):
    fields(p, (*IDENTITY, "version", "generation", "control", "policy", "grant", "candidate", "tree",
               "submission", "attempt"), "proposal.shape")
    require(version(p) and digest(p["repository"], (32,)) and number(p["generation"], 1), "proposal.identity")
    require(all(name(p[k]) for k in ("team", "round", "phase"))
            and all(digest(p[k]) for k in ("assignment", "edition", "policy", "grant"))
            and digest(p["handoff"], (32, 64)) and p["scope"] == scope(p), "proposal.scope")
    require(sequence(p["reviewers"], digest, required=True) and p["reviewers"] == sorted(p["reviewers"])
            and p["assignment"] not in p["reviewers"], "proposal.reviewers")
    require(digest(p["revision"], (40, 64)) and all(digest(p[k], (len(p["revision"]),))
            for k in ("base", "expectedLine", "candidate", "tree", "control")), "proposal.revision")
    require(p["revision"] not in (p["base"], p["expectedLine"]), "revision.no-change", "review")
    require(all(type(p[k]) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,255}", p[k])
                for k in ("submission", "attempt")), "proposal.attempt")


def review(p, members, verdict, series):
    """Reconcile Q164's projection with a separately observed roster and series receipt."""
    fields(members, (*IDENTITY, "version", "active", "kind", "head", "seq", "generation",
                     "handoffDigest", "blockers", "cancelled"), "membership.shape")
    require(version(members) and identity(members) == identity(p) and members["active"] is True
            and members["cancelled"] is False and number(members["generation"], 1)
            and digest(members["head"]) and number(members["seq"], 1)
            and digest(members["handoffDigest"]), "membership.changed")
    require(members["kind"] == "ordinary", "membership.reserved", "review")
    require(members["blockers"] == [], "membership.blockers", "wait")
    fields(verdict, (*IDENTITY, "version", "handoffDigest", "series", "head", "seq", "responses",
                     "disposition", "reasons", "nextCheck", "authorized"), "verdict.shape")
    require(version(verdict) and identity(verdict) == identity(p) and number(verdict["seq"], 1)
            and all(verdict[k] == members[k] for k in ("head", "seq", "handoffDigest")), "verdict.stale")
    require(verdict["disposition"] == "clear" and verdict["nextCheck"] is True
            and verdict["authorized"] is False and verdict["reasons"] == [], "verdict.unresolved", "review")
    responses = verdict["responses"]
    require(type(responses) is list and len(responses) == len(p["reviewers"]), "verdict.incomplete")
    ids = {p["handoff"]}
    for reviewer, response in zip(p["reviewers"], responses, strict=True):
        fields(response, "reviewerAssignment review reportDigest decision disposition limitations blockers reasons",
               "verdict.response")
        require(response["reviewerAssignment"] == reviewer and digest(response["reportDigest"])
                and number(response["limitations"]), "verdict.reviewer")
        for event in (response["review"], response["decision"]):
            require(digest(event, (32, 64)) and event not in ids, "verdict.event")
            ids.add(event)
        require(response["disposition"] == "clear" and number(response["blockers"]) and not response["blockers"]
                and response["reasons"] == [], "verdict.blocker", "review")
    fields(series, "version repository base revision scope status run complete", "series.shape")
    require(version(series) and all(series[k] == p[k] for k in ("repository", "scope", "base", "revision"))
            and digest(series["run"], (32, 64)) and key(series) == verdict["series"], "series.mismatch")
    require(series["complete"] is True and series["status"] == "passed", "series.pending", "wait")


def controls(p, state, order, now):
    """Require an explicit operator inventory, including all empty lists. Return the independent push stop."""
    fields(state, "repository expectedLine generation control policy grant active scanner installed runner "
           "validFrom validUntil cancelled", "writer.shape", impact="group")
    require(number(state["generation"], 1) and all(state[k] == p[k] for k in (
        "repository", "expectedLine", "generation", "control", "policy", "grant")),
        "writer.changed", impact="group")
    require(state["active"] is True and state["cancelled"] is False and digest(state["scanner"])
            and digest(state["installed"]) and number(state["validFrom"]) and number(state["validUntil"])
            and state["validFrom"] <= now < state["validUntil"], "writer.inactive", impact="group")
    fields(order, "owner repository policy grant complete freeze localStop pushStop wait never superseded "
           "replaced heldResults idleRequired idleSince idleFor", "orders.shape", impact="group")
    require(order["owner"] == "operator" and order["complete"] is True and
            all(order[k] == p[k] for k in ("repository", "policy", "grant")), "orders.unknown", impact="group")
    require(all(type(order[k]) is bool for k in ("freeze", "localStop", "pushStop", "idleRequired"))
            and number(order["idleSince"]) and order["idleSince"] <= now and number(order["idleFor"]),
            "orders.invalid", impact="group")
    for field in ("wait", "never", "replaced", "heldResults"):
        require(sequence(order[field], lambda rev: digest(rev, (len(p["revision"]),))),
                "orders." + field, impact="group")
    require(sequence(order["superseded"], digest), "orders.editions", impact="group")
    require(not order["freeze"] and not order["localStop"], "orders.stopped", "wait", "group")
    if order["idleRequired"]:
        require(order["idleFor"] > 0 and now - order["idleSince"] >= order["idleFor"],
                "orders.idle", "wait", "group")
    require(p["edition"] not in order["superseded"], "orders.superseded")
    return order["pushStop"]


def provenance(p, added, owners):
    """Account for all introduced commits and original preparations across rewrites, including nested ones."""
    require(type(owners) is dict, "owners.missing")
    pending, visited, assignments = list(added), set(), set()
    while pending:
        revision = pending.pop()
        if revision in visited:
            continue
        require(revision in owners, "owners.missing")
        row = owners[revision]
        fields(row, "kind assignment scope predecessors", "owners.shape")
        kind = "join" if revision == p["candidate"] != p["revision"] else "ordinary"
        require(row["kind"] == kind, "owners.reserved", "review")
        require(row["assignment"] == p["assignment"] and row["scope"] == p["scope"],
                "owners.unreviewed", "review")
        require(sequence(row["predecessors"], lambda r: digest(r, (len(p["revision"]),)))
                and revision not in row["predecessors"], "owners.predecessors")
        visited.add(revision)
        assignments.add(row["assignment"])
        pending.extend(row["predecessors"])
    require(visited == owners.keys(), "owners.unrelated")
    return visited, assignments


def exclusions(orders, ancestry):
    for field in ("never", "replaced", "heldResults", "wait"):
        require(ancestry.isdisjoint(orders[field]), "orders." + field,
                "wait" if field in ("wait", "heldResults") else "blocked")
