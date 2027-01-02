"""Verify one complete landing interval and carry only unfinished script deliveries across its cut."""
from __future__ import annotations

from types import SimpleNamespace

from factory.base.refs import key
from factory.services import script_dark as dark
from factory.services.script_dark import HANDLER, Gap, require
from factory.services import script_dark_render as render


def _index(state, name, ids):
    previous = state["seen"].setdefault(name, {})
    for ident in ids:
        require(ident not in previous, "repeated-" + name)
        previous[ident] = True


def _deliveries(state, current):
    # Q193 exports a cumulative snapshot. Index terminal digests, not all old payloads.
    prior = state["deliveries"]
    require(prior.keys() <= current.keys(), "delivery-missing")
    for name, row in current.items():
        tries = row["tries"]
        require(type(tries) is int and tries >= 0, "delivery-tries")
        if name in prior:
            n, settled = prior[name]
            require(tries >= n and (settled is None or settled == key(row)), "delivery-regressed")
        prior[name] = [tries, key(row) if row["state"] == "done" else None]


class Window(dark._Pass):
    """Use the same Git, decision, publication and reverse joins as the one-shot comparison."""

    def __init__(self, git, interval, state):
        events = {k:list(interval[k]) for k in dark.STREAMS}
        super().__init__(git, SimpleNamespace(events=events, end=interval["end"], deliveries=interval["deliveries"]))
        self.state = state
        self.lines, self.outputs = state["lines"], []
        self.lines.setdefault(self.end["base"], 0)
        self.queue = {}
        self.seen = state["seen"]
        self.reads = []
        self.waiting = {}
        self.retried = set()

    def _outcomes(self, at, request):
        # The landing decision is checked once. A pending script can settle many windows later.
        self.queue[request["id"]] = (at, request)

    def _restore(self):
        attempts = []
        for ident, row in self.state["open"].items():
            self.expected.add(ident)
            self.queue[ident] = (row["at"], row["request"])
            attempts.extend(row["attempts"])
            if "page" in row:
                event = row["page"]["id"]
                self.mirror[event] = row["page"]
                self.ledger[event] = row["fact"]
                self.accepted[row["fact"]["cause"]] = row["receipt"]
        self.events["attempts"][:0] = attempts

    def _finish(self, ident, at, request):
        old = self.state["open"].get(ident, {})
        prior = len(self.outputs)
        super()._outcomes(at, request)
        delivery = self.deliveries.get(HANDLER + ":" + ident)
        if not delivery:
            return
        attempts = [x for x in self.events["attempts"] if x["request"] == ident]
        if delivery["state"] != "done":
            row = dict(at=at, request=request, attempts=attempts)
            self.waiting[ident] = row
            if len(self.outputs) > prior:
                event = next(x["event"] for x in attempts if x["state"] == "lost")
                fact = self.ledger[event]
                row.update(page=self.mirror[event], fact=fact, receipt=self.accepted[fact["cause"]])
        if len(self.outputs) > prior:
            _, b, c, tree, files = self.outputs[-1]
            if b in self.seen.get("control", {}) or c in self.seen.get("control", {}):
                self.gap(at, "not-caller-only")
            if "page" in old:
                # Acknowledgment of the same durable publication. Its link was rechecked above.
                self.counts["unchanged" if b == c else "changed"] -= 1
            else:
                self.reads.append((at, b, c, tree, files))
                if request["revision"] != b:
                    self.counts["lateInputs"] += 1
            if delivery["state"] == "done" and len(attempts) > 1:
                self.retried.add(at)

    def verify(self, interval):
        state = self.state
        prior = interval["previous"]
        for name in ("mirror", "shadow", "ledger"):
            _index(state, name, getattr(self, name))
        _deliveries(state, self.deliveries)
        records = interval["records"]
        start = prior["records"] if prior else 0
        through = self.end["shadow"]["through"]
        self.through = start if prior and through == prior["last"] else 0
        for i, item in enumerate(records, start + 1):
            if item["oid"] == through:
                self.through = i
        require(self.end["records"] and self.through == self.end["records"], "relay-incomplete")
        require(not self.end["replacements"], "replacement-ambiguous")
        self._admissions(records, prior=prior, closed=True)
        _index(state, "submission", map(key, self.accepted))
        _index(state, "request", self.expected)
        for name in self.deliveries:
            if name.startswith(HANDLER + ":") and name.split(":", 1)[1] not in self.seen["request"]:
                self.gap(self.through, "extra-delivery")
        self.counts["distinctRequests"] = sum(
            e["kind"] == "ProjectionRequested" and e.get("handler") == HANDLER for e in interval["ledger"]
        )
        self.counts.update(lateInputs=0, recovered=0)
        self._restore()
        for ident, (at, request) in self.queue.items():
            self._finish(ident, at, request)
        self._extras()
        state["open"] = self.waiting
        new = interval["attempts"]
        self.counts["attempts"] = None if self.unknown_attempts else len(new)
        self.counts["duplicate"] = sum(a["state"] == "duplicate" for a in new)
        self.counts["retries"] = sum(type(a["ordinal"]) is int and a["ordinal"] > 1 for a in new)
        for commit in interval["controls"]:
            try:
                require(self.lines.get(commit, 0) > start, "old-control")
                _index(state, "control", [commit])
                render._caller(self, commit)
                self.counts["callerOnly"] += 1
            except Gap as exc:
                self.gap(self.lines.get(commit, 0), str(exc))
        return self
