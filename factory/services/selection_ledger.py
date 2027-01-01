"""One ordered stream in an isolated ITL journal. Recheck both the signature and its effects on recovery."""
from __future__ import annotations

from datetime import datetime, timezone
import uuid

from engine.python import itl_work as itl
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules.pair_dispatch import canonical, decode, digest, require
from factory.rules.planning_selection import DESK, OPERATOR, State
from factory.services.dispatch_signing import Verifier

FORMAT = "planning-selection/1"
STREAM = "planning/intake/v1"
MAX_AGE = 300


class OperatorPin(Verifier):
    namespace = "itl-planning-intake-trial-v1"


class DeskPin(Verifier):
    namespace = "itl-planning-accounting-trial-v1"


def role(action):
    require(action in OPERATOR + DESK, "unknown intake purpose")
    return "operator" if action in OPERATOR else "desk"


def utc(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


class Ledger:
    def __init__(self, journal, vault, copies, pins, clock):
        from factory.services.queue_installation import QueueJournal
        if type(journal) is QueueJournal:
            self.recorder = itl.service("dispatch-lab")
        else:
            # These two older fixtures are deliberately absent from the dispatcher bundle.
            from factory.services.selection_fixture import Journal
            from factory.services.campaign_fixture import Journal as CampaignJournal
            require(type(journal) in (Journal, CampaignJournal), "only isolated planning rehearsals are available")
            self.recorder = itl.service("planning-trial" if type(journal) is Journal else "campaign-fixture")
        require(type(pins["operator"]) is OperatorPin and type(pins["desk"]) is DeskPin
                and all(p.rehearsal for p in pins.values()) and pins["operator"].public != pins["desk"].public,
                "only isolated planning rehearsals are available")
        self.work, self.vault, self.copies, self.clock = journal, vault, copies, clock
        require(pins == journal.pins, "wrong installation pins")
        self.pins = journal.pins
        self.repository, self.context = journal.repository, journal.context
        self._verified = set()

    def document(self, state, action, facts):
        who = role(action)
        return dict(format=FORMAT, purpose=self.pins[who].namespace, actor=who, repository=self.repository,
                    context=self.context, previous=state.last, submission=uuid.uuid4().hex,
                    time=utc(self.clock()), action=action, facts=facts)

    def _verify(self, raw, proof, who):
        pin = self.pins[who]
        checked = who, digest(raw), digest(proof)
        doc = decode(raw) if checked in self._verified else pin.verify(raw, proof)
        require(doc["format"] == FORMAT and doc["purpose"] == pin.namespace and role(doc["action"]) == who
                and doc["actor"] == who and doc["context"] == self.context and doc["repository"] == self.repository,
                "wrong intake signer, target or context")
        self._verified.add(checked)
        return doc

    def read(self):
        for _ in range(3):
            snap = self.work.ask({"value": STREAM}, {"status": {}})
            events = list(self.work.events(item=STREAM))
            if self.work.ask({"status": {}})["head"] == snap["head"]:
                break
        else:
            raise Problem("intake changed during read")
        selected, status = snap["answers"]
        require(not status["paused"], "intake journal paused")
        state = State()
        for row in events:
            event = row["event"]
            data, rid = event["data"], event["id"]
            require(event["kind"] == "PlanningIntake" and event["version"] == 1 and data["context"] == self.context
                    and row["recorded"]["by"] == self.recorder
                    and event["inputs"] == ([state.last] if state.last else []) and row["recorded"]["request"] == rid,
                    "incompatible receipt chain")
            who = event["actor"]["id"]
            require(who in self.pins and event["actor"] == itl.service(who), "unexpected intake actor")
            doc = self._verify(self.vault.read(data["manifest"]), self.vault.read(data["proof"]), who)
            require(key(doc) == rid and state.apply(doc, rid) == data["outcome"], "inconsistent signed receipt")
        require((selected["value"], selected["generation"]) == (state.last, len(state.history)),
                "missing or changed intake head")
        return state, snap["head"]

    def content(self, item):
        raw = self.vault.read(item["sha256"])
        require(len(raw) == item["size"], "wrong frozen length")
        return raw

    def commit(self, state, cut, doc, sign, *, blobs=(), recheck=None):
        # Freeze the caller's data before sending anything to a signer.
        raw = canonical(doc)
        doc = decode(raw)
        rid, who = key(doc), role(doc["action"])
        before = len(state.history)
        result = state.apply(doc, rid)
        if recheck:
            recheck()
        proof = sign(raw)
        self._verify(raw, proof, who)
        if recheck:
            recheck()
        for body in blobs:
            self.vault.save(body)
        if doc["action"] in ("submit", "inventory", "queue"):
            for item in doc["facts"]["members"] + doc["facts"].get("covers", []):
                self.content(item)
        data = dict(context=self.context, outcome=result, manifest=self.vault.save(raw), proof=self.vault.save(proof))
        previous = doc["previous"]
        if recheck:
            recheck()
        self.work.apply(itl.record(rid, "PlanningIntake", 1, STREAM, data, actor=itl.service(who),
                                   inputs=[previous] if previous else []),
                        itl.put(STREAM, rid, before), expect=cut, id=rid)
        return rid

    def find(self, *, prefix="", member=None, since=""):
        """No paths are reopened. A journal failure must never become an answer of 'absent'."""
        require(prefix or member or since, "supply a receipt prefix, member or UTC time")
        try:
            state, _ = self.read()
        except (itl.WorkError, OSError, Problem):
            return dict(status="unknown", receipts=[])
        found = []
        for rid, facts in state.receipts.items():
            doc = state.history[rid]
            names = [m["id"] for m in facts["members"]]
            if rid.startswith(prefix) and doc["time"] >= since and (not member or member in names):
                found.append(dict(receipt=rid, short=rid[:12], time=doc["time"], members=names,
                                  results={r["id"]: r for r in state.report(rid)}, mode="trial", source=doc["action"]))
        return dict(status="committed" if found else "absent", receipts=found)
