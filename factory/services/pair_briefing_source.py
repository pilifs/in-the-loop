"""A disposable briefing producer using the register and single writer from the reading rehearsal."""
from __future__ import annotations

from pathlib import Path
from threading import RLock
import time

from factory.base.refs import key
from factory.contracts.pairs_briefing_v1 import check as wire
from factory.operational import database
from factory.rules import pair_briefing as rules
from . import pair_briefing_store as store

NAME = "request-rehearsal"
TTL = 3 * 3600_000
GENERAL = "general"


def now_ms():
    return time.time_ns() // 1_000_000


def _review(name, until, *, stamp="sample", summary=None, state=None):
    return dict(kind="review", key=name, ref=stamp, until=until, waitingFor=None,
                state=state or ("other" if name == GENERAL else "working"),
                summary=summary or ("The meeting date is open." if name == GENERAL else "The pair is studying sample tiles."))


def _slot(name, worker, until, links=()):
    seats = [] if name == GENERAL else [
        dict(role="worker", owner=worker, name=name.capitalize() if worker == "first" else "New"+name.capitalize(), window=7),
        dict(role="reviewer", owner="reader", name="Sage"+name.capitalize(), window=None)]
    return dict(kind="slot", key=name, ref="roster", until=until, seats=seats, dependsOn=list(links),
                sources=["journal"] if seats else ["watcher"])


def _item(name, refs, until):
    return dict(kind="recommendation" if name == "meeting" else "note", key=name, ref="tiles", until=until,
                subjects=refs, dependsOn=refs, title="Which date works?" if name == "meeting" else "Label comparison",
                body="Friday leaves time to compare the samples.", queueId=None, gate=None)


def _record(base, changes):
    return dict(op="record", author="advisor", audience="fixture", base=base, changes=changes)


def _event(name, until, owner=None):
    event = dict(kind="report", subject=name, status="known", ref="sample", until=until)
    if owner:
        event.update(kind="assignment", ref="binding", binding=dict(worker=owner, reviewer="reader",
                     round=None if name == "lime" else "tiles"))
    elif name == GENERAL:
        event.update(kind="watcher")
    else:
        event.update(role="worker")
    return event


def _ids(state, doc):
    """Join only the verified projection of this exact private state."""
    keys = sorted(state.get("slots", {}))
    return {s["id"]: k for k, s in zip(keys, doc["subjects"], strict=True)}


def binding(row):
    return key([row["type"], row["seats"]])


def _cut(state, doc, targets):
    """Fingerprints include source occurrences and earlier decisions, never the wall clock alone."""
    ids = _ids(state, doc)
    subjects = wire.index(doc["subjects"])
    cuts = {}
    for target in targets:
        if target not in ids:
            continue
        stack, visited = [target], {}
        while stack:
            token = stack.pop()
            if token in visited:
                continue
            name, row = ids[token], subjects[token]
            visited[token] = [state["slots"][name]["revision"], row["seats"], state["marks"][name],
                              state["reviews"].get(name, {}).get("revision"), row["freshness"]]
            stack.extend(row["dependsOn"])
        cuts[target] = key(visited)
    return cuts


class Source:
    """Only this writer projects changes. It never consumes the live configuration."""

    def __init__(self, home, *, clock=now_ms):
        home = Path(home)
        if home != Path.home() or not home.name.startswith("briefing-") or home.resolve(strict=True) != home:
            raise ValueError("expected an isolated rehearsal home")
        self.clock = clock
        self.mode = "ready"
        self._writer = RLock()

    def _project(self, state, scope, epoch, version, at):
        doc = rules.project(state, scope, epoch, version, at)
        if "code" in doc:
            return doc
        ready = self.mode in ("ready", "failing", "silent")
        status = "ready" if ready else ("unknown" if self.mode == "paused" else "offline")
        doc.update(interpreter=dict(label="Advisor", state=status),
                   canRefresh=bool(ready and doc["subjects"]))
        # This is a display prop, not an identifier of a dispatch group. Only
        # the explicit scene change can replace it. A confirmation cannot.
        for name, item in zip(sorted(state.get("items", {})), doc["items"], strict=True):
            if name == "meeting":
                revision = state["items"][name]["revision"]
                # Removing the old action and adding a new one retires every
                # reference to the previous prop. Confirming it retains its ID.
                item["id"] = key([item["id"], revision])[:32]
                if item["freshness"] == "current":
                    item["group"] = dict(number=1000+revision, revision=key([scope, epoch, "prop", revision])[:32],
                                         state="pending")
        return wire.validate("briefing", wire.encode(doc), status=200, now=at)

    def _write(self, batch=None, *, rebuild=False, apply=rules.apply):
        with self._writer:
            return store.update(NAME, batch, apply, self._project, rebuild=rebuild, clock=self.clock)

    def recover(self, rotate=False):
        # Seal an already committed publication. An uncommitted change that
        # cannot be completed forces a new epoch and retires the prior request.
        try:
            return self.ingest(rebuild=rotate)
        except database.Error as error:
            if str(error) != "interrupted":
                raise
            return self.ingest(rebuild=True)

    def ingest(self, *, rebuild=False):
        return self._write(rebuild=rebuild)

    def _observe(self, source, events):
        cursor = store.status(NAME)
        pos = cursor["positions"].get(source, 0)
        self._write(dict(op="observe", source=source, base=cursor["revision"], after=pos,
                         events=[dict(event, seq=pos+n) for n, event in enumerate(events, 1)]))

    def create(self, count=3):
        if type(count) is not int or not 3 <= count <= 64:
            raise ValueError("invalid fixture size")
        store.create(NAME)
        end = self.clock()+TTL
        pairs = ["amber", "blue", "lime"] + [f"pair{n}" for n in range(3, count)]
        self._observe("journal", [_event(name, end, "first") for name in pairs])
        self._observe("watcher", [_event(GENERAL, end)])
        slots = [_slot(GENERAL, None, end)]
        for n, name in enumerate(pairs):
            links = [pairs[n-1]] if n and name != "lime" else []
            slots.append(_slot(name, "first", end, links))
        self._write(_record(store.status(NAME)["revision"], slots + [
            _item("meeting", [GENERAL], end), _item("comparison", pairs[:2], end)]))
        reviews = [_review(name, end, state="unassigned" if name == "lime" else None) for name in [*pairs, GENERAL]]
        return self._write(_record(store.status(NAME)["revision"], reviews))

    def read(self, read_only=False):
        with self._writer:
            doc = store.read(NAME, clock=self.clock)
        if "code" in doc:
            raise database.Error(doc["code"])
        if read_only:
            doc.update(epoch=key([doc["epoch"], "read-only"])[:32], canRefresh=False)
        return wire.validate("briefing", wire.encode(doc), status=200, now=self.clock())

    def _snapshot(self):
        """Read the evidence and the version covering it, behind the same witness."""
        cfg, witness = store._fixture(NAME)
        seal = store._witness(witness)
        with database.reader(cfg) as db, db:
            db.execute("BEGIN")
            cut = store._cursor(db)
            if key(cut) != seal:
                raise database.Error("unavailable")
            state = store._load(db, "advisor_projection", "state", store.STATE)
            if key(state) != cut["state"]:
                raise database.Error("unavailable")
            view = store._view(db, cut)
        if seal != store._witness(witness) or "code" in view:
            raise database.Error("withheld")
        store._check(view, cut)
        wire.validate("briefing", wire.encode(view), status=200, now=self.clock())
        return state, view, cut["revision"]

    def change(self, action, target=None):
        """An invented arrival from the rehearsal's control pipe. No browser route invokes this."""
        with self._writer:
            self._change(action, target)

    def _change(self, action, target):
        state, doc, revision = self._snapshot()
        end = self.clock()+TTL
        if action == "group":
            self._write(_record(revision, [_item("meeting", [GENERAL], end), _review(GENERAL, end)]))
            return
        name = _ids(state, doc).get(target)
        if name in (GENERAL, None):
            raise ValueError("invalid subject")
        if action == "report":
            self._observe("journal", [_event(name, end)])
        elif action == "replace":
            owner = f"next{revision}"
            self._observe("journal", [_event(name, end, owner)])
            changes = [_slot(name, owner, end, state["slots"][name]["dependsOn"])]
            if name in state["reviews"]:
                changes.append(dict(kind="withdraw", key=name, target="review", ref="replacement"))
            self._write(_record(revision+1, changes))
        else:
            raise ValueError("invalid observation")

    def capture(self, record):
        state, doc, _ = self._snapshot()
        targets = record["receipt"]["targets"]
        outlines = wire.index(doc["subjects"])
        names = _ids(state, doc)
        cuts = _cut(state, doc, targets)
        eligible = {t for t in targets if t in outlines and binding(outlines[t]) == record["owners"][t]}
        # A submitted target can receive only its own descriptive evidence.
        # Unselected dependencies provide coverage context and never receive an answer.
        subjects = []
        for t in targets:
            if t in eligible:
                row = outlines[t]
                name = names[t]
                previous = state["reviews"].get(name)
                wording = None
                if (previous and row["freshness"] != "unknown" and previous["until"] > self.clock()
                        and previous["revision"] >= state["slots"][name]["revision"]
                        and previous["revision"] >= state.get("bindings", {}).get(name, {}).get("revision", 0)):
                    wording = {k: previous[k] for k in ("summary", "state", "waitingFor")}
                subjects.append(dict(id=t, citation=cuts[t], freshness=row["freshness"],
                                     previous=wording, reasons=row["reasons"],
                                     linked=[dict(id=d, freshness=outlines[d]["freshness"]) for d in row["dependsOn"]]))
        # Send the approved fixture wording of each reviewable item. The
        # interpreter sees no group number, revision or routing instructions.
        items = []
        for name, item in zip(sorted(state["items"]), doc["items"], strict=True):
            saved = state["items"][name]
            if (set(item["dependsOn"]) <= eligible and item["freshness"] != "unknown"
                    and saved["until"] > self.clock() and saved["author"] == "advisor"):
                items.append(dict(id=item["id"], citation=key(item), title=saved["title"],
                                  body=saved["body"], gate=saved["gate"], dependsOn=item["dependsOn"]))
        packet = dict(subjects=subjects, items=items)
        packet["cut"] = key([record["uid"], record["attempt"], doc["epoch"], packet])
        if len(wire.encode(packet)) > store.VIEW:
            raise ValueError("oversized evidence")
        return packet

    def prepare(self, record):
        """Validate a proposed answer against both the claim packet and the latest private cut."""
        state, doc, base = self._snapshot()
        packet, answer = record["packet"], record["answer"]
        rules.fields(answer, "cut subjects items")
        rules.require(answer["cut"] == packet["cut"] and type(answer["subjects"]) is list)
        rules.require(type(answer["items"]) is list)
        possible = {i["id"]: dict(id=i["id"], citation=i["citation"]) for i in packet["items"]}
        citations = wire.index(answer["items"])
        rules.require(all(possible.get(k) == v for k, v in citations.items()))
        replies = wire.index(answer["subjects"])
        sent = wire.index(packet["subjects"])
        rules.require(replies.keys() == sent.keys())
        for token, suggestion in replies.items():
            outcome = suggestion["outcome"]
            rules.fields(suggestion, "id citation outcome" + (" summary" if outcome == "updated" else ""))
            rules.require(suggestion["citation"] == sent[token]["citation"])
            rules.require(outcome in ("updated", "unchanged", "unavailable", "failed"))
            if outcome == "updated" and suggestion["summary"] != "The advisor reviewed the latest sample.":
                # Never retain or reconsider unapproved wording. An invalid
                # envelope still rejects the entire response.
                del suggestion["summary"]
                suggestion["outcome"] = "failed"
        targets = record["receipt"]["targets"]
        outlines = wire.index(doc["subjects"])
        cuts = _cut(state, doc, targets)
        names = _ids(state, doc)
        changes, results = [], []
        stamp = "r" + record["uid"][:30]
        for token in targets:
            row = outlines.get(token)
            if token not in sent or not row or record["owners"][token] != binding(row):
                outcome = "superseded"
            elif row["freshness"] == "unknown":
                outcome = "unavailable"
            elif cuts[token] != sent[token]["citation"]:
                outcome = "changed-again"
            else:
                suggestion = replies[token]
                outcome = suggestion["outcome"]
                name = names[token]
                if outcome == "unchanged":
                    old = state["reviews"].get(name)
                    if (not old or old["reviewBy"] <= self.clock()
                            or sent[token]["previous"] != {k: old[k] for k in ("summary", "state", "waitingFor")}):
                        results.append(dict(id=token, outcome="failed"))
                        continue
                    # Preserve the actual assertion and its expiry. Never extend the original authority.
                    changes.append(dict(_review(name, old["until"], stamp=stamp, summary=old["summary"],
                                                state=old["state"]), waitingFor=old["waitingFor"],
                                        descriptive=old["descriptive"], reviewBy=old["reviewBy"]))
                elif outcome == "updated":
                    changes.append(_review(name, self.clock()+TTL, stamp=stamp,
                                           summary=suggestion["summary"], state="other"))
            results.append(dict(id=token, outcome=outcome))
        covered = {r["id"] for r in results if r["outcome"] in ("updated", "unchanged")}
        for name, item in zip(sorted(state["items"]), doc["items"], strict=True):
            if (item["id"] in citations and set(item["dependsOn"]) <= covered
                    and key(item) == citations[item["id"]]["citation"]):
                changes.append(dict(kind="confirm", key=name, ref=stamp))
        batch = _record(base, changes) if changes else None
        if len(changes) > 128 or len(wire.encode(batch)) > store.BATCH:
            raise ValueError("oversized decision")
        return dict(batch=batch, results=results, epoch=doc["epoch"])

    def published_at(self, plan):
        """Match the exact registered input, even after a later report or owner replacement."""
        if not plan["batch"]:
            return None
        cfg, witness = store._fixture(NAME)
        revision = plan["batch"]["base"] + 1
        with database.reader(cfg) as db, db:
            db.execute("BEGIN")
            cut = store._cursor(db)
            if key(cut) != store._witness(witness):
                raise database.Error("interrupted")
            if cut["epoch"] != plan["epoch"] or revision > cut["revision"]:
                return None
            event = store._event(db, revision)
            if event["batch"] != plan["batch"]:
                return None
            store._check(store._view(db, cut), cut)
        if key(cut) != store._witness(witness):
            raise database.Error("interrupted")
        return event["at"]

    def publish(self, plan, guard):
        def guarded(*args):
            state = rules.apply(*args)
            guard()  # Still in the write transaction, before changing the witness.
            return state

        self._write(plan["batch"], apply=guarded)
        at = self.published_at(plan)
        if at is None:
            raise database.Error("missing-publication")
        return at
