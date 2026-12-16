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


def _items(rows):
    if not isinstance(rows, list) or any(not isinstance(r, dict) or "effect" not in r for r in rows):
        raise ValueError("invalid inbox request batch")
    return [(r["effect"], digest(encode(r) + b"\n")) for r in rows]


class Journal:
    """One outstanding batch. Only committed requests may reach the sink.

    Keep the plan private and retain the exact bytes of each accepted event.
    Proposals and exported views may be edited independently by the caller.
    """

    def __init__(self, plan, events=(), *, reference=False):
        self._plan = deepcopy(plan)
        self._events = []
        self._head = digest(encode([SCHEMA, self._plan["reviewSha256"], self._plan["batch"]]))
        self._engine = None
        if not reference:
            from . import native
            if native.library():
                items = _items(self._plan["requests"])
                self._engine = native.Prepared({"Delivery": [self._plan["batch"], items]})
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
        if self._engine:
            result = self._engine.query({"Propose": [len(self._events), observed]})
            if "Err" in result:
                if self._pending:
                    raise ValueError("sink differs from committed inbox requests")
                raise ValueError("cannot acknowledge before a request")
            if (span := result["Ok"]) is not None:
                return dict(base, requests=self._plan["requests"][span["start"]:span["end"]])
            return dict(base, acknowledge=observed.copy())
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
        if self._engine:
            if "Err" in self._engine.query({"Inspect": [len(self._events), inventory]}):
                raise ValueError("missing, conflicting or unsolicited inbox output")
            return
        expected = self._delivered.copy()
        expected.update((key, sha) for key, sha in self.expected().items() if key in inventory)
        if expected != inventory:
            raise ValueError("missing, conflicting or unsolicited inbox output")

    def packet(self, inventory):
        self.reconcile(inventory)
        return dict(schema=SCHEMA, reviewSha256=self._plan["reviewSha256"], batch=self._plan["batch"],
                    events=self.events, head=self.head, outputs=inventory.copy())


def _portable(selected, packet):
    state = Journal(selected, packet["events"], reference=True)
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

    head = digest(encode([SCHEMA, selected["reviewSha256"], selected["batch"]]))
    events = []
    for n, event in enumerate(packet["events"], 1):
        field = "requests" if "requests" in event else "acknowledge"
        if (set(event) != {"position", "previous", field} or type(event["position"]) is not int
                or event["position"] != n or event["previous"] != head):
            raise ValueError(f"unexpected event at inbox position {n}")
        if field == "requests":
            events.append({"Issue": _items(event["requests"])})
        else:
            events.append({"Acknowledge": event["acknowledge"]})
        head = digest(encode(event))
    if (set(packet) != {"schema", "reviewSha256", "batch", "events", "head", "outputs"}
            or packet["schema"] != SCHEMA or packet["reviewSha256"] != selected["reviewSha256"]
            or packet["head"] != head):
        raise ValueError("inbox journal differs from this review or head")
    result = native.query({"Delivery": dict(width=selected["batch"], items=_items(selected["requests"]),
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


def _generated():
    """An unsigned plan with a short final batch under the default width."""
    rows = [dict(id=f"example-{i:03d}", evidence=dict(commitment=digest(encode(i))),
                 delivery=dict(open=False, before=False, after=i == 37)) for i in range(81)]
    return dict(inbox=dict(linked=len(rows)), summary=dict(violations=0), rows=rows)


def _packets(selected, result):
    # Rebuild v1 bytes independently. Require every proposed event, every
    # commitment and the interrupted inventory to match the engine run.
    journal = Journal(selected, reference=True)
    cut = None
    for pos, entry in enumerate(result["events"], 1):
        step = entry["input"]
        if "Issue" in step:
            event = journal.proposal()
            expected = {"Issue": _items(event["requests"])}
        else:
            event = journal.proposal(journal.expected())
            expected = {"Acknowledge": event["acknowledge"]}
        if encode(entry) != encode(dict(run=0, input=expected)):
            raise ValueError(f"simulation differs from the reference at event {pos}")
        journal.apply(event)
        if pos == result["interrupted"]:
            cut = journal.packet(result["visible"])
    if cut is None or journal.done != len(selected["requests"]):
        raise ValueError("simulation omitted the interruption or final acknowledgement")
    complete = journal.packet(journal.delivered)
    require_prefix(cut, complete)
    return cut, complete


def simulate(report, seed, runs, batch):
    """Exercise a checked projection. No effects leave the memory store."""
    from . import native

    if not native.library():
        raise ValueError("failure simulation needs the compiled engine. See engine/README.md")
    if type(seed) is not int or not 0 <= seed < 1 << 64 or type(runs) is not int or not 1 <= runs <= 4096:
        raise ValueError("expected an unsigned 64-bit seed and 1 to 4096 trials")
    selected = plan(report, batch)
    requests = selected["requests"]
    index = next((i for i, r in enumerate(requests) if r["before"] != r["flagged"]), len(requests) // 2)
    reply = native.query({"Failures": [batch, _items(requests), index, seed, runs]})
    if "Err" in reply:
        raise ValueError(f"seed {seed} · {reply['Err']}")
    result = reply["Ok"]
    cut, final = _packets(selected, result)
    if (result["interrupted"] != 2 * (index // batch) + 1 or result["head"]["next"] != len(final["events"])
            or cut["outputs"] != dict(_items(requests[:index + 1]))):
        raise ValueError("simulation missed the selected interruption or final head")
    info = dict(schema="factory-delivery-simulation/v1", seed=seed, runs=runs, batch=batch,
                reviewSha256=selected["reviewSha256"], engineHead=result["head"], focus=requests[index]["job"],
                supported=len(requests), flagged=sum(r["flagged"] for r in requests),
                interruptedSha256=digest(encode(cut)), recoveredSha256=digest(encode(final)),
                interrupted=result["interrupted"], visible=len(cut["outputs"]),
                counts={k: result[k] for k in ("absent", "lost", "reused", "missing", "duplicates", "conflicts")},
                batches=result["batches"])
    return info, cut, final


def run(args):
    from . import bundle, files

    if args.inbox:
        if not args.publisher:
            raise ValueError("--inbox needs a pinned --publisher")
        package = bundle.read(args.inbox)
        report, evidence = bundle.inspect(package, publisher=args.publisher)
        if args.receipt:
            report = files.verify(args.receipt, package["history"], package["body"]["review"]["historySha256"])
        source = dict(kind="numbered review", manifestSha256=evidence["manifestSha256"],
                      publisher=evidence["publisher"], jobs=len(report["rows"]))
    else:
        if args.publisher or args.receipt or args.out or args.save_cut:
            raise ValueError("publisher, receipt and journal output options require --inbox")
        report = _generated()
        source = dict(kind="generated", jobs=len(report["rows"]))
    info, cut, final = simulate(report, args.seed, args.runs, args.batch if args.batch is not None else 16)
    info["source"] = source
    pin = digest(encode(info))
    if args.expect is not None and args.expect != pin:
        raise ValueError("simulation report differs from the supplied pin")
    if args.save_cut and args.out and args.save_cut.resolve() == args.out.resolve():
        raise ValueError("use separate files for the two journals")
    for path, packet in ((args.save_cut, cut), (args.out, final)):
        if path:
            files.put(path, encode(packet) + b"\n")
    if args.json:
        print(encode(info).decode())
    else:
        counts = info["counts"]
        print(f"Seed {args.seed} · {args.runs:,} simulated worker restarts · {source['kind']} · "
              f"{info['supported']:,} supported of {source['jobs']:,} jobs · {info['flagged']:,} flagged")
        print(f"{counts['lost']:,} lost replies · {counts['absent']:,} writes absent · "
              f"{counts['duplicates']:,} duplicates and {counts['conflicts']:,} conflicts rejected")
        print(f"Interrupted batches · {counts['reused']:,} outputs reused · {counts['missing']:,} missing restored")
        print(f"First interruption at {info['focus']} · {info['visible']:,} outputs visible")
        print("Interrupted journal ·", info["interruptedSha256"])
        print("Recovered journal ·", info["recoveredSha256"])
        print("Simulation SHA-256", pin)
        print("All trials matched the control in memory. No external delivery was attempted.")
    return 0
