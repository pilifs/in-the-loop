"""A one-attempt examination and final writer predicate. No live adapter, grant, invocation or admission."""
from __future__ import annotations

from copy import deepcopy
from threading import Lock
from typing import Protocol
from uuid import uuid4

from factory.base.refs import key
from factory.rules import watcher_gates as rules
from factory.rules import watcher_gate_holds as holds
from factory.rules.watcher_gates import Refusal, require
from factory.services import watcher_gate_git as git, watcher_gate_paths as paths


class Evidence(Protocol):
    """Implemented on the trusted side only. Never accept this interface or its records from incoming code."""

    def now(self) -> int:
        """Trusted time in whole UTC seconds."""

    def read(self, name: str, probe: str) -> dict:
        """Make a fresh observation bound to this unique probe, with an explicit completeness assertion."""

    def current(self, probe: str, evidence: str) -> bool:
        """Confirm the entire observation is still stable, through the write when inside the final fence."""


def _source(source, name, probe, start):
    impact = "group" if name in ("holds", "history", "writer", "orders") else "revision"
    try:
        answer = deepcopy(source.read(name, probe))
        rules.fields(answer, "version probe observed complete value", name+".shape", impact=impact)
        require(rules.version(answer) and answer["probe"] == probe and answer["complete"] is True
                and rules.number(answer["observed"]) and start <= answer["observed"] <= source.now(),
                name+".stale", impact=impact)
        return answer["value"]
    except Refusal:
        raise
    except Exception:
        raise Refusal(name+".unavailable", impact=impact) from None


def _recovery(reason):
    area = reason.partition(".")[0]
    if reason == "writer.moved":
        return "runner", "Rebuild on the new writer line and examine a fresh attempt."
    if reason == "revision.included":
        return "runner", "Check prior inclusion and recover the writer receipt before any retry."
    if reason == "holds.active":
        return "Filip", "Only the person can lift this exact hold. Read the whole inventory again."
    if area in ("holds", "history"):
        return "watcher", "Recover complete installed and historical hold evidence for the same cut."
    if area in ("writer", "orders"):
        return "operator", "Check the current grant, policy, stop and timing instructions."
    if area in ("verdict", "members", "membership", "series"):
        return "pair", "Supply the current handoff, unanimous verdict and exact passing series."
    if area in ("paths", "owners", "git"):
        return "watcher", "Inspect ownership, paths and changes across the entire introduced history."
    if area == "preview":
        return "watcher", "Rebuild the exact preview and resolve missing evidence or guard advice."
    return "watcher", "Read the current inputs and examine a new attempt."


def _report(p, stage, failure, evidence, push_stop, observation=None):
    row = dict(version=1, stage=stage, disposition="eligible", reason="clear", violationScope="none",
               owner="runner", next="Check again under the writer lock." if stage == "plan" else "Keep all writer checks.",
               checkpointing="blocked" if push_stop else "separate", authorized=False,
               evidence=evidence, observation=observation)
    if failure is not None:
        owner, next_step = _recovery(failure.reason)
        row.update(disposition=failure.disposition, violationScope=failure.impact, reason=failure.reason,
                   owner=owner, next=next_step, checkpointing="blocked")
    if p is not None:
        row.update(deepcopy(rules.identity(p)), writerRepository=p["writerRepository"],
                   candidate=p["candidate"], attempt=p["attempt"])
    return row


def _stable(facts):
    """A line move needs a new proposal. An unrelated Pairs event only needs a fresh observation."""
    review = {k:v for k,v in facts["verdict"].items() if k not in ("head", "seq")}
    return key([facts["request"], facts["writer"], facts["objects"], facts["paths"], facts["owners"],
                facts["members"]["generation"], review, facts["series"], facts["preview"]])


def _check(proposal, source, *, actual=None, prior=None):
    stage = "plan" if prior is None else "writer"
    p, evidence, observation, area = None, None, None, "proposal"
    try:
        rules.proposal(proposal)
        p = proposal
        actual_id = key(actual) if prior else None
        start = source.now()
        require(rules.number(start), "clock.invalid", impact="group")
        probe = key([uuid4().hex, stage, p, start])
        facts = {}
        for area in ("writer", "orders", "history", "holds", "members", "verdict", "series", "request", "objects",
                     "owners", "paths", "preview"):
            facts[area] = _source(source, area, probe, start)
        # A fresh observation is not by itself a change in the evidence for the exception desk.
        evidence, observation = key(facts), key([probe, facts])
        writer, orders, members = facts["writer"], facts["orders"], facts["members"]
        area = "holds"
        unresolved, history = holds.history(p, members, writer["installed"], facts["holds"], facts["history"])
        if prior:
            holds.continuity(prior["history"], history)
        area = "writer"
        push_stop = rules.controls(p, writer, orders, start)
        area = "verdict"
        rules.review(p, members, facts["verdict"], facts["series"])
        area = "git"
        objects = facts["objects"]
        added, touched = git.coverage(p, objects)
        git.helpers(objects)
        revisions, assignments = rules.provenance(p, added, facts["owners"])
        ancestry = revisions | set(objects["graph"])
        rules.exclusions(orders, ancestry)
        holds.check(p, unresolved, ancestry, assignments)
        area = "paths"
        paths.check(p, writer, facts["paths"], touched)
        area = "request"
        request = facts["request"]
        rules.frozen(p, writer, request, objects)
        if prior:
            require(type(actual) is dict and actual_id == key(request), "request.changed")
            require(start >= prior["observed"], "clock.reversed", impact="group")
        area = "preview"
        rules.preview(p, request, facts["preview"], added, objects)
        stable = _stable(facts)
        if prior:
            require(stable == prior["stable"], "evidence.changed")
        area = "evidence"
        require(source.current(probe, observation) is True, "evidence.moved", impact="group")
        end = source.now()
        require(rules.number(end) and start <= end < writer["validUntil"] and end-start <= writer["maxAge"],
                "evidence.expired", impact="group")
        if prior:
            require(key(actual) == key(request), "request.changed")
        return _report(p, stage, None, evidence, push_stop, observation), dict(stable=stable, history=history, observed=end)
    except Refusal as refusal:
        error = refusal
    except Exception:
        # No checkout data, report text, exception messages or filenames in a receipt.
        error = Refusal(area+".invalid", impact="group" if area in ("writer","holds","evidence") else "revision")
    return _report(p, stage, error, evidence, True, observation), None


class Examination:
    """A provisional answer with one use at Authority._admit's fence. Retries must examine anew."""

    def __init__(self, proposal, source):
        self._source, self._proposal = source, deepcopy(proposal)
        self.report, self._prior = _check(self._proposal, source)
        self.last = None
        self._lock = Lock()

    def fence(self, request):
        """The writer rejects nonempty text. None means only this additional predicate passed."""
        with self._lock:
            prior, self._prior = self._prior, None
            if prior is None:
                self.last = _report(None, "writer", Refusal("plan.unavailable"), None, True)
                return "Watcher gate refused · plan.unavailable"
            result, passed = _check(self._proposal, self._source, actual=request, prior=prior)
            reason = None if passed is not None else "Watcher gate refused · " + result["reason"]
            self.last = result
            return reason


def examine(proposal: dict, source: Evidence) -> Examination:
    return Examination(proposal, source)
