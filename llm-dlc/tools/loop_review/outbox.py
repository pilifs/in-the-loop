"""Ordered requests and acknowledgements for a shadow copy of the assembly inbox."""
from copy import deepcopy
import json

from . import digest, encode

SCHEMA = "factory-inbox-journal/v1"


def plan(report, batch):
    """Only supported numbered decisions. An effect is the same at any batch size."""
    if type(batch) is not int or not 1 <= batch <= 64:
        raise ValueError("expected 1 to 64 notifications per transaction")
    if report["summary"]["violations"] or not report.get("inbox"):
        raise ValueError("an inbox journal requires a reproduced numbered review without violations")
    review = digest(encode(report))
    requests = []
    for row in report["rows"]:
        notice = row.get("delivery")
        if not notice or notice["open"]:
            continue
        job = row["id"]
        effect = digest(encode([SCHEMA, review, job, row["evidence"]["commitment"]]))
        requests.append(dict(effect=effect, job=job, before=notice["before"], flagged=notice["after"]))
    if not requests:
        raise ValueError("no supported inbox decisions")
    if len({r["effect"] for r in requests}) != len(requests):
        raise ValueError("duplicate inbox effect")
    return dict(reviewSha256=review, batch=batch, requests=requests)


class Journal:
    """One outstanding batch. Only committed requests may reach the sink.

    Keep the plan private and retain the exact bytes of each accepted event.
    Proposals and exported views may be edited independently by the caller.
    """

    def __init__(self, plan, events=()):
        self._plan = deepcopy(plan)
        self._events = []
        self._head = digest(encode([SCHEMA, self._plan["reviewSha256"], self._plan["batch"]]))
        self._pending = []
        self._delivered = {}
        for event in events:
            self.apply(event)

    @property
    def plan(self):
        return deepcopy(self._plan)

    @property
    def events(self):
        return [json.loads(raw) for raw in self._events]

    @property
    def head(self):
        return self._head

    @property
    def pending(self):
        return deepcopy(self._pending)

    @property
    def delivered(self):
        return self._delivered.copy()

    @property
    def done(self):
        return len(self._delivered)

    def proposal(self, observed=None):
        return deepcopy(self._proposal(observed))

    def _proposal(self, observed):
        if self.done >= len(self._plan["requests"]):
            raise ValueError("journal extends beyond the reviewed inbox")
        base = dict(position=len(self._events) + 1, previous=self.head)
        if not self._pending:
            if observed is not None:
                raise ValueError("cannot acknowledge before a request")
            return dict(base, requests=self._plan["requests"][self.done:self.done + self._plan["batch"]])
        expected = self.expected()
        if observed != expected:
            raise ValueError("sink differs from committed inbox requests")
        return dict(base, acknowledge=expected)

    def expected(self):
        return {r["effect"]: digest(encode(r) + b"\n") for r in self._pending}

    def apply(self, event):
        # Advance from the private plan after checking the caller's bytes.
        proposal = self._proposal(event.get("acknowledge"))
        raw = encode(proposal)
        if encode(event) != raw:
            raise ValueError(f"unexpected event at inbox position {len(self._events) + 1}")
        if not self._pending:
            self._pending = proposal["requests"]
        else:
            self._delivered.update(proposal["acknowledge"])
            self._pending = []
        self._events.append(raw)
        self._head = digest(raw)

    def reconcile(self, inventory):
        """Require every acknowledged file. An outstanding batch may be partially visible."""
        expected = self._delivered.copy()
        expected.update((key, sha) for key, sha in self.expected().items() if key in inventory)
        if expected != inventory:
            raise ValueError("missing, conflicting or unsolicited inbox output")

    def packet(self, inventory):
        self.reconcile(inventory)
        return dict(schema=SCHEMA, reviewSha256=self._plan["reviewSha256"], batch=self._plan["batch"],
                    events=self.events, head=self.head, outputs=inventory.copy())


def _portable(selected, packet):
    state = Journal(selected, packet["events"])
    if encode(packet) != encode(state.packet(packet["outputs"])):
        raise ValueError("inbox journal differs from this review or head")
    issued = state.done + len(state.pending)
    return ["Acknowledged" if i < state.done else
            "Visible" if r["effect"] in packet["outputs"] else
            "Pending" if i < issued else "Unrequested"
            for i, r in enumerate(selected["requests"])]


def _replay(selected, packet):
    # The isolated cluster driver only needs Journal. A source-only reader
    # always takes the independent transition above.
    from . import native

    if (not isinstance(packet["events"], list) or not isinstance(packet["outputs"], dict)
            or any(not isinstance(event, dict) for event in packet["events"])):
        raise ValueError("invalid inbox events or outputs")
    if not native.library():
        return _portable(selected, packet)

    def items(rows):
        if not isinstance(rows, list) or any(not isinstance(r, dict) or "effect" not in r for r in rows):
            raise ValueError("invalid inbox request batch")
        return [(r["effect"], digest(encode(r) + b"\n")) for r in rows]

    head = digest(encode([SCHEMA, selected["reviewSha256"], selected["batch"]]))
    events = []
    for n, event in enumerate(packet["events"], 1):
        field = "requests" if "requests" in event else "acknowledge"
        if (set(event) != {"position", "previous", field} or type(event["position"]) is not int
                or event["position"] != n or event["previous"] != head):
            raise ValueError(f"unexpected event at inbox position {n}")
        if field == "requests":
            events.append({"Issue": items(event["requests"])})
        else:
            events.append({"Acknowledge": event["acknowledge"]})
        head = digest(encode(event))
    if (set(packet) != {"schema", "reviewSha256", "batch", "events", "head", "outputs"}
            or packet["schema"] != SCHEMA or packet["reviewSha256"] != selected["reviewSha256"]
            or packet["head"] != head):
        raise ValueError("inbox journal differs from this review or head")
    result = native.query({"Delivery": dict(width=selected["batch"], items=items(selected["requests"]),
                                           events=events, outputs=packet["outputs"])})
    if "Err" in result:
        if result["Err"] in ("MissingOrConflictingOutput", "UnsolicitedOutput"):
            raise ValueError("missing, conflicting or unsolicited inbox output")
        raise ValueError("unexpected event in inbox journal: " + result["Err"])
    return result["Ok"]


def verify(report, packet):
    selected = plan(report, packet["batch"])
    states = _replay(selected, packet)
    labels = dict(Acknowledged="acknowledged", Visible="awaiting acknowledgement",
                  Pending="pending", Unrequested="unrequested")
    rows = []
    for i, (request, state) in enumerate(zip(selected["requests"], states, strict=True)):
        rows.append(dict(request, position=i // packet["batch"] * 2 + 1, status=labels[state],
                         sha256=packet["outputs"].get(request["effect"])))
    done = states.count("Acknowledged")
    return dict(reviewSha256=selected["reviewSha256"], journalSha256=digest(encode(packet)), head=packet["head"],
                batch=packet["batch"], events=len(packet["events"]), supported=len(rows), acknowledged=done,
                outputs=len(packet["outputs"]), flagged=sum(r["flagged"] for r in rows[:done]),
                pending=states.count("Visible") + states.count("Pending"), complete=done == len(rows), rows=rows)


def require_prefix(prior, packet):
    if (prior["batch"] != packet["batch"] or encode(prior["events"]) != encode(packet["events"][:len(prior["events"])])
            or not prior["outputs"].items() <= packet["outputs"].items()):
        raise ValueError("missing events or outputs from the earlier inbox journal")


def compare(report, path, earlier=None, expected=None):
    from .bundle import read

    packet = read(path)
    result = verify(report, packet)
    if expected is not None and result["journalSha256"] != expected:
        raise ValueError("inbox journal differs from the supplied pin")
    if earlier is not None:
        prior = read(earlier)
        before = verify(report, prior)
        require_prefix(prior, packet)
        for row, old in zip(result["rows"], before.pop("rows"), strict=True):
            row["earlier"] = old["status"]
        result["earlier"] = before
    return result


def describe(result):
    if prior := result.get("earlier"):
        print(f"Earlier prefix · {prior['events']} events · {prior['acknowledged']} acknowledged · "
              f"{prior['outputs'] - prior['acknowledged']} visible without acknowledgement · "
              f"{prior['acknowledged'] + prior['pending'] - prior['outputs']} pending publication")
    print(f"Shadow inbox · {result['events']} events · {result['outputs']} outputs · "
          f"{result['acknowledged']} of {result['supported']} supported deliveries acknowledged · "
          f"{result['flagged']} flagged among them")
    print("Checked journal ·", result["journalSha256"])
    print("Local experiment only. The import signature covers neither the journal nor execution.")
