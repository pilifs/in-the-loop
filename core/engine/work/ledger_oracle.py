"""Run random requests through the writer's SQLite ledger, for `tests/ledger.rs`.

Each line is one case. A step holds the time, a request in this crate's format
and what the ledger answered. The ledger's callers choose the time, so nothing
here waits. The ledger keeps any JSON. Here each value becomes a name, and what
a worker or an answer said becomes an event. Usage: ledger_oracle.py CASES
"""
import contextlib
import hashlib
import json
from pathlib import Path
import random
import sys

CHECKOUT = Path(__file__).resolve().parents[2]
if CHECKOUT.name == "core" and not (CHECKOUT / "build/checks").is_dir() and not (CHECKOUT / "lib/tools").is_dir():
    CHECKOUT = CHECKOUT.parent  # the engine's planned place is core/engine
sys.path.insert(0, str(CHECKOUT / "llm-dlc/tools"))
from writer_ledger import Ledger, encoded  # noqa: E402

FACTS, COMMANDS = ("AgentLegEnded", "ViewPublished", "Note"), ("ContinueRun", "PrepareReview")
CONSUMERS, ITEMS = ("launch", "review", "public-transfer"), ("run/a", "run/b", "~/{c}")
# Equal in Python, or alike on screen, but different when saved.
VALUES = (None, True, 1, 1.0, 0, 0.0, -0.0, 0.1, 1e16, 10**16, 1e-7, 5e-324, 2**63 - 1, -(2**63), "", "1", "é", "e\u0301",
          "\0\x1f\x7f\u2028\U0001f600", [], [[]], {}, {"b": 1, "a": {"é": 2, "z": [1.5]}})


SOMEBODY = {"kind": "unknown"}
KINDS = [{"declare": {"kind": kind, "version": 1, "role": "input", "facts": {"n": "name"}, "optional": {"run": "name", "after": "name"},
                      "keys": {"run": "run", "commit": "after"}, "latest": kind != "Note"}} for kind in FACTS]
KINDS += [{"declare": {"kind": kind, "version": 1, "role": "input", "facts": {"n": "name"}, "keys": {"run": "run", "brief": "brief"},
                       "optional": {"run": "name", "after": "name", "brief": "name"}}} for kind in COMMANDS]
KINDS += [{"declare": {"kind": "Remark", "version": 1, "role": "input"}}]


def name(value):
    """One name for each spelling of a value."""
    return hashlib.sha256(encoded(value).encode()).hexdigest()[:16]


def event(id, kind, item, data, **more):
    data = {k: name(v) if k == "n" else v for k, v in data.items()}
    return {"id": id, "kind": kind, "version": 1, "item": item, "actor": SOMEBODY, "inputs": [], "data": data, **more}


def remark(detail):
    """The event that says what the ledger would keep as text, and its ID."""
    id = "remark-" + name(detail)
    return {"record": event(id, "Remark", "remark", {})}, id


class Refused(Exception):
    pass


class Case:
    def __init__(self, seed):
        self.random, self.ledger = random.Random(seed), Ledger(":memory:")
        self.now, self.steps = 1_000_000.0, 0
        self.docs, self.commands, self.leases, self.holder = {}, {}, [], {}

    def some(self, *choices):
        return self.random.choice(choices)

    def fields(self):
        return {"n": self.some(*VALUES), **({"run": self.some("a", "b")} if self.random.random() < 0.5 else {}),
                **({"after": self.some("c1", "c2")} if self.random.random() < 0.3 else {})}

    def consumers(self, names=CONSUMERS):
        chosen = self.random.sample(names, self.some(0, 1, 1, 2))
        return chosen + chosen[:self.some(0, 0, 0, 1)]  # Naming one twice hands it over once.

    def delivery(self, event, consumer):
        row = self.ledger.db.execute("SELECT * FROM deliveries WHERE event=? AND consumer=?",
                                     (self.commands.get(event, event), consumer)).fetchone()
        return dict(row) if row else {"state": None, "detail": None}

    def changed(self, act):
        before = self.ledger.db.total_changes
        act()
        return {"changed": self.ledger.db.total_changes > before}

    # Each returns a change in the crate's format and a function that makes it in the ledger.
    def record(self):
        name = "event-%d" % self.random.randrange(8)
        doc = self.docs.get(name)
        if doc is None or self.random.random() < 0.3:
            doc = {"id": name, "kind": self.some(*FACTS), "aggregate": self.some(*ITEMS), **self.fields(),
                   **({"generation": self.random.randrange(3)} if self.random.random() < 0.5 else {})}
        # Only commands are reviewed. The ledger's grouped claim relies on it.
        consumers = self.consumers(("launch", "public-transfer"))

        def act():
            answer = self.changed(lambda: self.ledger.insert_event(doc, consumers))
            self.docs[name] = doc
            return answer

        data = {k: v for k, v in doc.items() if k not in ("id", "kind", "aggregate", "generation")}
        return {"record": event(name, doc["kind"], doc["aggregate"], data, generation=doc.get("generation"), consumers=consumers)}, act

    def issuing(self, name, kind, item, payload, consumers, **options):
        def act():
            before = self.ledger.command(name)
            if before and encoded(before["payload"]) != encoded(payload):
                raise ValueError("Python calls 1, 1.0 and True equal. The crate never does.")
            row = self.ledger.issue("repo", name, kind, item, payload, consumers, **options)
            self.commands[name] = self.ledger.lookup(command=name)[0]["id"]
            return {"changed": before is None, "generation": row["generation"], "state": row["state"]}

        return act

    def issue(self):
        name = "command-%d" % self.random.randrange(8)
        known = self.ledger.command(name)
        if known and self.random.random() < 0.7:
            kind, item, payload = known["kind"], known["aggregate"], known["payload"]
        else:
            kind, item = self.some(*COMMANDS), self.some(*ITEMS)
            payload = {**self.fields(), "run": self.some("a", "b"), **({"brief": "x"} if self.random.random() < 0.7 else {})}
        select, consumers = self.random.random() < 0.8, self.consumers()
        generation = self.ledger.selected(item)["generation"]
        expect = self.some(None, generation, generation, max(0, generation - 1))

        act = self.issuing(name, kind, item, payload, consumers, expected=expect, select=select)
        return {"issue": event(name, kind, item, payload, consumers=consumers, expect=expect, select=select)}, act

    def supersede(self):
        """What the ledger does in one call takes several changes here."""
        item = self.some(*ITEMS)
        old, name = self.ledger.selected(item), "command-%d" % self.random.randrange(8, 14)
        former = self.ledger.command(old["command"]) if old["command"] else None
        if not former or self.ledger.command(name):
            return self.issue()
        payload, consumers = {"run": "a", "n": self.some(*VALUES)}, self.consumers()
        issue = self.issuing(name, former["kind"], item, payload, consumers, expected=old["generation"], supersede=former["id"])
        cancelled, answer = remark({"state": "cancelled", "run": former["payload"]["run"], "supersededBy": name})
        covered = {"state": "superseded", "successor": name}
        superseded, note = remark(covered)

        def act():
            answer = issue()
            self.free(former["id"], "launch")
            self.ledger.cover_command(former["id"], "launch", covered)
            return answer

        return [cancelled, superseded,
                {"answer": {"command": former["id"], "state": "cancelled", "answer": answer, "from": ["recorded", "preparing"]}},
                {"cover": {"consumer": "launch", "event": former["id"], "note": note}},
                {"issue": event(name, former["kind"], item, payload, consumers=consumers, expect=old["generation"])}], act

    def answer(self):
        if not self.commands:
            return self.issue()
        name, state = self.some(*self.commands), self.some("preparing", "started", "completed")
        answer = {"n": self.some(1, 2)}

        def act():
            row = self.ledger.answer(name, state, answer)
            return {"generation": row["generation"], "state": row["state"]}

        said, id = remark(answer)
        return [said, {"answer": {"command": name, "state": state, "answer": id}}], act

    def claim(self):
        consumer, seconds = self.some(*CONSUMERS, *[lease["consumer"] for lease in self.leases[-3:]]), self.some(0.125, 2, 8, 8)
        name = self.some(*[None] * 12, *self.docs, *self.commands)
        request = "request-%d" % self.steps

        def act():
            if group:
                leases = self.ledger.claim_reviews(seconds, now=self.now)
            else:
                lease = self.ledger.claim(consumer, seconds=seconds, now=self.now, event=self.commands.get(name, name))
                leases = [lease] if lease else []
            work = []
            for lease in leases:
                lease = {**lease, "name": lease["event"].get("command", lease["event"]["id"]), "request": request}
                self.leases.append(lease)
                self.holder[lease["name"], lease["consumer"]] = request
                # A first try has nothing to report. The ledger says so with an empty object.
                work.append([lease["name"], lease["try"], remark(lease["previous"])[1] if lease["previous"] else None])
            return {"work": work, **({"until": round((self.now + seconds) * 1000)} if work else {})}

        # The ledger groups reviews in a transaction of its own.
        group = self.alone and consumer == "review" and self.random.random() < 0.5
        ask = {"consumer": consumer, "seconds": seconds, **({"group": "brief"} if group else {"event": name} if name else {})}
        return {"claim": ask}, act

    def lease(self):
        """Mostly the latest, which may still be good. Sometimes one that somebody else has taken over."""
        return self.leases[-min(self.some(1, 1, 1, 2, 2, 3, 6), len(self.leases))] if self.leases else None

    def held(self, lease):
        return {"consumer": lease["consumer"], "event": lease["name"], "claim": lease["request"]}

    def renew(self):
        if not (lease := self.lease()):
            return self.claim()
        seconds = self.some(0.125, 1, 4)

        def act():
            if not self.ledger.renew(lease, seconds, now=self.now):
                raise Refused
            return {"until": round((self.now + seconds) * 1000)}

        held = self.held(lease)
        return {"renew": {"consumer": held["consumer"], "events": [held["event"]], "claim": held["claim"], "seconds": seconds}}, act

    def settle(self):
        if not (lease := self.lease()):
            return self.claim()
        outcome = self.some("done", "done", "retry", "retry", "blocked", "waiting")
        after = self.some(0, 0.125, 2) if outcome == "retry" else 0  # The ledger ignores it otherwise, and itl refuses it.
        detail = {"n": self.some(1, 1.0, "é"), "consecutiveFailures": self.random.randrange(3)}

        def act():
            before = self.delivery(lease["name"], lease["consumer"])
            if self.ledger.settle(lease, outcome, detail, delay=after, now=self.now):
                return {"changed": True}
            # The one addition: a worker that lost the reply may say the same thing again.
            same = (before["state"], before["detail"]) == (outcome, encoded(detail))
            if same and self.holder.get((lease["name"], lease["consumer"])) == lease["request"]:
                return {"changed": False}
            raise Refused

        said, note = remark(detail)
        return [said, {"settle": {**self.held(lease), "outcome": outcome, "after": after, "note": note}}], act

    def release(self):
        if not (lease := self.lease()):
            return self.claim()

        def act():
            released = self.ledger.release_lease(lease)
            if released:
                self.holder.pop((lease["name"], lease["consumer"]))
            return {"changed": released}

        return {"release": self.held(lease)}, act

    def target(self):
        if self.leases and self.random.random() < 0.6:
            return self.leases[-1]["name"], self.leases[-1]["consumer"]
        return self.some("event-9", *self.docs, *self.commands), self.some(*CONSUMERS)

    def free(self, name, consumer):
        """A wanted difference. Nobody holds work whose lease ran out, and a retry makes work due that was put off.
        The ledger leaves both as they are, so work that is covered already gets done once more."""
        self.ledger.db.execute(
            "UPDATE deliveries SET state='retry' WHERE event=? AND consumer=? AND (state='leased' AND expiry<=? OR state='pending' AND due>?)",
            (self.commands.get(name, name), consumer, self.now, self.now))

    def retry(self):
        name, consumer = self.target()
        if not self.alone and consumer == "public-transfer":
            return self.cover()  # An earlier change of the same request could still replace the detail.
        leased, ask, said = self.random.random() < 0.3, {"consumer": consumer, "event": name}, []
        # Whoever asks reads the detail first, and drops the count of failures itself.
        detail = self.delivery(name, consumer)["detail"]
        if consumer == "public-transfer" and detail:
            change, ask["note"] = remark({k: v for k, v in json.loads(detail).items() if k != "consecutiveFailures"})
            said = [change]

        def act():
            self.free(name, consumer)
            retried = self.ledger.retry(self.commands.get(name, name), consumer, include_leased=leased)
            if retried:
                self.holder.pop((name, consumer), None)
            return {"changed": retried}

        return [*said, {"retry": {**ask, "leased": leased}}], act

    def cover(self):
        name, consumer = self.target()
        detail = {"receipt": self.some(*VALUES)}
        said, note = remark(detail)

        def act():
            self.free(name, consumer)
            return {"changed": self.ledger.cover(self.commands.get(name, name), consumer, detail)}

        return [said, {"cover": {"consumer": consumer, "event": name, "note": note}}], act

    def step(self):
        self.steps += 1
        self.now += self.some(0, 0, 0, 0.125, 0.125, 1, 2)
        self.alone = self.random.random() < 0.7
        ways = (self.record, self.record, self.issue, self.supersede, self.answer, self.claim, self.claim, self.claim,
                self.renew, self.settle, self.settle, self.settle, self.release, self.retry, self.cover)
        made = [self.some(*ways)() for _ in range(1 if self.alone else self.some(2, 3))]
        kept = self.docs.copy(), self.commands.copy(), self.leases.copy(), self.holder.copy()
        try:
            with contextlib.nullcontext() if self.alone else self.ledger.transaction():
                answer = [act() for _, act in made]
        except (ValueError, Refused):
            answer, (self.docs, self.commands, self.leases, self.holder) = None, kept
        made = [(asked if isinstance(asked, list) else [asked], act) for asked, act in made]
        # What takes several changes here has one answer, and that is for the last.
        if answer is not None:
            answer = [a for (asked, _), last in zip(made, answer) for a in [None] * (len(asked) - 1) + [last]]
        changes = [change for asked, _ in made for change in asked]
        return [round(self.now * 1000), {"id": "request-%d" % self.steps, "by": SOMEBODY, "changes": changes}, answer]

    def state(self):
        names = {event: command for command, event in self.commands.items()}
        name = lambda event: names.get(event, event)  # noqa: E731
        read = self.ledger.db.execute
        shown = {name(row["id"]): {"consumers": []} for row in read("SELECT id FROM events ORDER BY seq")}
        for row in read("SELECT * FROM deliveries ORDER BY consumer"):
            shown[name(row["event"])]["consumers"].append([
                row["consumer"], row["state"], row["tries"], remark(json.loads(row["detail"]))[1] if row["detail"] else None,
                round(row["due"] * 1000) if row["state"] in ("pending", "retry") else None,
                round(row["expiry"] * 1000) if row["state"] == "leased" else None])
        for row in read("SELECT id FROM commands"):
            command = self.ledger.command(row["id"])
            answer = None if command["answer"] is None else remark(command["answer"])[1]
            shown[row["id"]]["command"] = [command["state"], command["generation"], answer]
        latest = {row["aggregate"]: json.loads(row["payload"])["id"] for row in read("SELECT * FROM views")}
        fields = ("outstanding", "observedThrough", "nextOutstanding", "settledThrough")
        return {
            "events": list(shown.items()),
            "items": {item: [*self.ledger.selected(item).values(), latest.get(item)] for item in ITEMS},
            "progress": {r["consumer"]: [r[fields[0]], *(name(r[f]) for f in fields[1:])] for r in self.ledger.consumer_progress()},
            "keys": [[k, v, [name(e["id"]) for e in self.ledger.lookup(**{k: v})]]
                     for k, v in (("run", "a"), ("run", "b"), ("commit", "c1"), ("commit", "c2"))],
        }


if __name__ == "__main__":
    for seed in range(int(sys.argv[1])):
        case = Case(seed)
        declared = [0, {"id": "kinds", "by": SOMEBODY, "changes": KINDS}, [None] * len(KINDS)]
        print(json.dumps([[declared, *(case.step() for _ in range(60))], case.state()], allow_nan=False))
