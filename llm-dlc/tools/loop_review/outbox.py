"""Ordered requests and acknowledgements for a shadow copy of the assembly inbox."""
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
    return dict(reviewSha256=review, batch=batch, requests=requests)


class Journal:
    """One outstanding batch. Only committed requests may reach the sink."""

    def __init__(self, plan, events=()):
        self.plan = plan
        self.events = []
        self.head = digest(encode([SCHEMA, plan["reviewSha256"], plan["batch"]]))
        self.pending = []
        self.delivered = {}
        for event in events:
            self.apply(event)

    @property
    def done(self):
        return len(self.delivered)

    def proposal(self, observed=None):
        if self.done >= len(self.plan["requests"]):
            raise ValueError("journal extends beyond the reviewed inbox")
        base = dict(position=len(self.events) + 1, previous=self.head)
        if not self.pending:
            if observed is not None:
                raise ValueError("cannot acknowledge before a request")
            return dict(base, requests=self.plan["requests"][self.done:self.done + self.plan["batch"]])
        if observed != self.expected():
            raise ValueError("sink differs from committed inbox requests")
        return dict(base, acknowledge=observed)

    def expected(self):
        return {r["effect"]: digest(encode(r) + b"\n") for r in self.pending}

    def apply(self, event):
        if encode(event) != encode(self.proposal(event.get("acknowledge"))):
            raise ValueError(f"unexpected event at inbox position {len(self.events) + 1}")
        if not self.pending:
            self.pending = event["requests"]
        else:
            self.delivered.update(event["acknowledge"])
            self.pending = []
        self.events.append(event)
        self.head = digest(encode(event))

    def reconcile(self, inventory):
        """Require every acknowledged file. An outstanding batch may be partially visible."""
        expected = self.delivered.copy()
        expected.update((key, sha) for key, sha in self.expected().items() if key in inventory)
        if expected != inventory:
            raise ValueError("missing, conflicting or unsolicited inbox output")

    def packet(self, inventory):
        self.reconcile(inventory)
        return dict(schema=SCHEMA, reviewSha256=self.plan["reviewSha256"], batch=self.plan["batch"],
                    events=self.events.copy(), head=self.head, outputs=inventory.copy())


def verify(report, packet):
    selected = plan(report, packet["batch"])
    state = Journal(selected, packet["events"])
    if encode(packet) != encode(state.packet(packet["outputs"])):
        raise ValueError("inbox journal differs from this review or head")
    rows = []
    for i, request in enumerate(selected["requests"]):
        key = request["effect"]
        position = i // packet["batch"] * 2 + 1
        status = ("acknowledged" if i < state.done else
                  "awaiting acknowledgement" if key in packet["outputs"] else
                  "pending" if position <= len(state.events) else "unrequested")
        rows.append(dict(request, position=position, status=status, sha256=packet["outputs"].get(key)))
    return dict(reviewSha256=selected["reviewSha256"], journalSha256=digest(encode(packet)), head=state.head,
                batch=packet["batch"], events=len(state.events), supported=len(rows), acknowledged=state.done,
                outputs=len(packet["outputs"]), flagged=sum(r["flagged"] for r in rows[:state.done]),
                pending=len(state.pending), complete=state.done == len(rows), rows=rows)


def require_prefix(prior, packet):
    if (prior["batch"] != packet["batch"] or prior["events"] != packet["events"][:len(prior["events"])]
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
