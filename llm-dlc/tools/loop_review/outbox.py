"""Ordered requests and acknowledgements for a shadow copy of the assembly inbox."""
from copy import deepcopy
import hashlib
import json
from threading import RLock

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


def items(rows):
    if not isinstance(rows, list) or any(not isinstance(r, dict) or "effect" not in r for r in rows):
        raise ValueError("invalid inbox request batch")
    return [(r["effect"], digest(encode(r) + b"\n")) for r in rows]


def header(plan):
    from . import journal
    return journal.delivery_header(plan["reviewSha256"], plan["batch"], items(plan["requests"]))


def frame(parent, event, done):
    """Encode an already verified v1 decision in the engine journal."""
    from . import journal
    step = (dict(Issue=items(event["requests"])) if "requests" in event
            else dict(Acknowledge=event["acknowledge"]))
    return journal.delivery_frame(parent, event["position"] - 1, done, step)


def frames(plan, events):
    """Independent encoder for an ordered, verified logical prefix."""
    raw = header(plan)
    yield raw
    done = 0
    for event in events:
        raw = frame(raw[-64:].decode("ascii"), event, done)
        yield raw
        done += len(event.get("acknowledge", ()))


def check_frames(stream, plan, events):
    """Require every byte, including grouping, order and EOF."""
    h = hashlib.sha256()
    for raw in frames(plan, events):
        if stream.read(len(raw)) != raw:
            raise ValueError("engine journal differs from verified inbox events")
        h.update(raw)
    if stream.read(1):
        raise ValueError("engine journal continues beyond the verified inbox")
    return h.hexdigest()


class Journal:
    """Follow a committed prefix of an externally ordered, numbered review.

    The host supplies only confirmed records to apply(). After a lost
    reply, resolve() requires a fenced suffix and a fresh sink inventory.
    All public views are detached from both the plan and the cursor.
    """

    def __init__(self, plan, events=(), *, reference=False):
        from . import native

        # ctypes releases the GIL. Keep a multi-call packet on one cut
        # even when another thread confirms or resolves an append.
        self._lock = RLock()
        self._plan = deepcopy(plan)
        self._cursor = None
        if not reference and native.library():
            self._cursor = native.Prepared({"Follower": self._plan})
            self._accepted(self._query({"Accept": list(events)}))
        else:
            self._events = []
            self._head = digest(encode([SCHEMA, self._plan["reviewSha256"], self._plan["batch"]]))
            self._pending = []
            self._delivered = {}
            for event in events:
                self.apply(event)

    def _query(self, command):
        return self._cursor.query({"Follow": command})

    @staticmethod
    def _accepted(answer):
        if "Ok" in answer:
            return answer["Ok"]
        error = answer["Err"]
        if error == "Outputs":
            raise ValueError("missing, conflicting or unsolicited inbox output")
        if error == "Head":
            raise ValueError("inbox journal differs from the fenced head")
        raise ValueError(f"unexpected event at inbox position {error['Position']}")

    @property
    def plan(self):
        return deepcopy(self._plan)

    @property
    def events(self):
        if self._cursor:
            return self._query("Records")
        return [json.loads(raw) for raw in self._events]

    @property
    def position(self):
        """Record count and digest for the next fenced read."""
        if self._cursor:
            count, head, _, _ = self._query("Position")
            return count, head
        return len(self._events), self._head

    @property
    def head(self):
        return self.position[1]

    @property
    def pending(self):
        if self._cursor:
            _, _, start, size = self._query("Position")
            return deepcopy(self._plan["requests"][start:start + size])
        return deepcopy(self._pending)

    @property
    def delivered(self):
        if self._cursor:
            return dict(self._query("Delivered"))
        return self._delivered.copy()

    @property
    def done(self):
        if self._cursor:
            return self._query("Position")[2]
        return len(self._delivered)

    def proposal(self, observed=None):
        if self._cursor:
            result = self._query({"Propose": observed})
            if isinstance(result, dict):
                return result
            if self.done >= len(self._plan["requests"]):
                raise ValueError("journal extends beyond the reviewed inbox")
            if self.pending:
                raise ValueError("sink differs from committed inbox requests")
            raise ValueError("cannot acknowledge before a request")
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
        if self._cursor:
            return dict(self._query("Pending"))
        return dict(items(self._pending))

    def apply(self, event):
        with self._lock:
            self._apply(event)

    def _apply(self, event):
        if self._cursor:
            self._accepted(self._query({"Accept": [event]}))
            return
        if not isinstance(event, dict):
            raise ValueError("invalid inbox event")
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

    def resolve(self, attempted, suffix, end, inventory):
        """Check an absent or exact last append. No failure changes the cursor."""
        with self._lock:
            return self._resolve(attempted, suffix, end, inventory)

    def _resolve(self, attempted, suffix, end, inventory):
        count, head = end
        if type(count) is not int or not 0 <= count < 2**64 or not isinstance(head, str):
            raise ValueError("invalid fenced journal head")
        records = list(suffix)
        if self._cursor:
            return self._accepted(self._query({"Resolve": [attempted, records, count, head, inventory]}))
        # Independent reader. Stage everything until the last observation agrees.
        staged = Journal(self._plan, self.events, reference=True)
        if attempted is not None:
            if not isinstance(attempted, dict) or encode(staged.proposal(attempted.get("acknowledge"))) != encode(attempted):
                raise ValueError("unexpected attempted inbox event")
        if records:
            if attempted is None or encode(records) != encode([attempted]):
                raise ValueError("unexpected event after the verified prefix")
            staged.apply(attempted)
        if staged.position != (count, head):
            raise ValueError("inbox journal differs from the fenced head")
        staged.reconcile(inventory)
        self._events, self._head = staged._events, staged._head
        self._pending, self._delivered = staged._pending, staged._delivered
        return bool(records)

    def missing(self, inventory):
        """Only the committed requests still absent from a fully checked sink."""
        if self._cursor:
            result = self._query({"Missing": inventory})
            if "Ok" in result:
                return deepcopy([self._plan["requests"][i] for i in result["Ok"]])
        else:
            visible = self._delivered.copy()
            visible.update((key, sha) for key, sha in self.expected().items() if key in inventory)
            if visible == inventory:
                return deepcopy([r for r in self._pending if r["effect"] not in inventory])
        raise ValueError("missing, conflicting or unsolicited inbox output")

    def reconcile(self, inventory):
        self.missing(inventory)

    def packet(self, inventory):
        with self._lock:
            outputs = inventory.copy()
            if self._cursor:
                return self._query({"Packet": outputs})
            self.reconcile(outputs)
            return dict(schema=SCHEMA, reviewSha256=self._plan["reviewSha256"], batch=self._plan["batch"],
                        events=self.events, head=self.head, outputs=outputs)


def _portable(selected, packet):
    state = Journal(selected, packet["events"], reference=True)
    if encode(packet) != encode(state.packet(packet["outputs"])):
        raise ValueError("inbox journal differs from this review or head")
    issued = state.done + len(state.pending)
    return ["Acknowledged" if i < state.done else
            "Visible" if r["effect"] in packet["outputs"] else
            "Pending" if i < issued else "Unrequested"
            for i, r in enumerate(selected["requests"])]


class Replay:
    """Prepare one verified review once. Every packet still has to match the full prefix."""

    def __init__(self, report, batch):
        from . import native

        self._selected = plan(report, batch)
        self._engine = native.Prepared({"Inbox": self._selected}) if native.library() else None

    @property
    def plan(self):
        return deepcopy(self._selected)

    def _check(self, packet):
        if not self._engine:
            states = _portable(self._selected, packet)
            return states, digest(encode(packet))
        result = self._engine.query({"Inbox": packet})
        if "Ok" in result:
            return result["Ok"]
        error = result["Err"]
        if error == "Outputs":
            raise ValueError("missing, conflicting or unsolicited inbox output")
        if error == "Review":
            raise ValueError("unexpected event for a different inbox review")
        if error == "Head":
            raise ValueError("inbox journal differs from this review or head")
        raise ValueError(f"unexpected event at inbox position {error['Position']}")

    def verify(self, packet):
        if (not isinstance(packet, dict) or type(packet.get("batch")) is not int
                or packet["batch"] != self._selected["batch"]
                or not isinstance(packet.get("events"), list) or not isinstance(packet.get("outputs"), dict)
                or any(not isinstance(event, dict) for event in packet["events"])):
            raise ValueError("invalid inbox events or outputs")
        states, pin = self._check(packet)
        labels = dict(Acknowledged="acknowledged", Visible="awaiting acknowledgement",
                      Pending="pending", Unrequested="unrequested")
        rows = [dict(request, position=i // packet["batch"] * 2 + 1, status=labels[state],
                     sha256=packet["outputs"].get(request["effect"]))
                for i, (request, state) in enumerate(zip(self._selected["requests"], states, strict=True))]
        done = states.count("Acknowledged")
        return dict(reviewSha256=self._selected["reviewSha256"], journalSha256=pin, head=packet["head"],
                    batch=packet["batch"], events=len(packet["events"]), supported=len(rows), acknowledged=done,
                    outputs=len(packet["outputs"]), flagged=sum(r["flagged"] for r in rows[:done]),
                    pending=states.count("Visible") + states.count("Pending"), complete=done == len(rows), rows=rows)


def verify(report, packet):
    return Replay(report, packet["batch"]).verify(packet)


def require_prefix(prior, packet):
    if (prior["batch"] != packet["batch"] or encode(prior["events"]) != encode(packet["events"][:len(prior["events"])])
            or not prior["outputs"].items() <= packet["outputs"].items()):
        raise ValueError("missing events or outputs from the earlier inbox journal")


def compare(report, path, earlier=None, expected=None, *, engine_journal=None):
    from .bundle import read

    packet = read(path)
    replay = Replay(report, packet["batch"])
    result = replay.verify(packet)
    if expected is not None and result["journalSha256"] != expected:
        raise ValueError("inbox journal differs from the supplied pin")
    if engine_journal is not None:
        with engine_journal.open("rb") as stream:
            result["engineJournalSha256"] = check_frames(stream, replay.plan, packet["events"])
    if earlier is not None:
        prior = read(earlier)
        before = replay.verify(prior)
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
    if "engineJournalSha256" in result:
        print("Checked engine journal ·", result["engineJournalSha256"])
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
            expected = {"Issue": items(event["requests"])}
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


def simulate(report, seed, runs, batch, *, engine_journal=None, every_batch=False):
    """Return the summary, selected interruption and recovered journal."""
    info, cut, _, final = interruptions(report, seed, runs, batch, engine_journal=engine_journal,
                                       every_batch=every_batch)
    return info, cut, final


def interruptions(report, seed, runs, batch, *, engine_journal=None, every_batch=True):
    """Return the report, interruption, optional first repair and completed journal."""
    from . import native

    if not native.library():
        raise ValueError("failure simulation needs the compiled engine. See engine/README.md")
    if type(seed) is not int or not 0 <= seed < 1 << 64 or type(runs) is not int or not 1 <= runs <= 4096:
        raise ValueError("expected an unsigned 64-bit seed and 1 to 4096 trials")
    selected = plan(report, batch)
    requests = selected["requests"]
    index = next((i for i, r in enumerate(requests) if r["before"] != r["flagged"]), len(requests) // 2)
    if type(every_batch) is not bool:
        raise ValueError("expected a Boolean for every_batch")
    pin = None
    if engine_journal is not None:
        with engine_journal.open("rb") as stream:
            pin = hashlib.file_digest(stream, "sha256").hexdigest()
    reply = native.query({"Failures": [selected, index, seed, runs, every_batch, pin]})
    if "Err" in reply:
        raise ValueError(f"seed {seed} · {reply['Err']}")
    result = reply["Ok"]
    cut, final = _packets(selected, result)
    if (result["interrupted"] != 2 * (index // batch) + 1 or result["head"]["next"] != len(final["events"])
            or cut["outputs"] != dict(items(requests[:index + 1]))):
        raise ValueError("simulation missed the selected interruption or final head")
    info = dict(schema="factory-delivery-simulation/v1", seed=seed, runs=runs, batch=batch,
                reviewSha256=selected["reviewSha256"], engineHead=result["head"], focus=requests[index]["job"],
                supported=len(requests), flagged=sum(r["flagged"] for r in requests),
                interruptedSha256=digest(encode(cut)), recoveredSha256=digest(encode(final)),
                interrupted=result["interrupted"], visible=len(cut["outputs"]),
                counts={k: result[k] for k in ("absent", "lost", "reused", "missing", "duplicates", "conflicts")},
                batches=result["batches"])
    if engine_journal is not None:
        with engine_journal.open("rb") as stream:
            if check_frames(stream, selected, final["events"]) != pin:
                raise ValueError("delivery journal changed during the experiment")
        info.update(schema="factory-delivery-simulation/v2", engineJournalSha256=pin)
    repair = result.get("repaired")
    if every_batch:
        # The independent reader established the exact event prefix. A
        # replacement may add the next file, never another event or file.
        through = min(index + 2, (index // batch + 1) * batch)
        if encode(repair) != encode(dict(cut, outputs=dict(items(requests[:through])))):
            raise ValueError("first repair differs from the interrupted delivery")
        info.update(schema="factory-delivery-simulation/v3", everyBatch=True, repairs=result["repairs"])
    return info, cut, repair, final


def run(args):
    from . import bundle, files

    if args.save_repair and not args.every_batch:
        raise ValueError("--save-repair requires --every-batch")
    outputs = [p.resolve() for p in (args.save_cut, args.save_repair, args.out) if p]
    if len(outputs) != len(set(outputs)):
        raise ValueError("use separate files for the journals")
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
        if args.publisher or args.receipt or outputs or args.engine_journal:
            raise ValueError("publisher, receipt and journal output options require --inbox")
        report = _generated()
        source = dict(kind="generated", jobs=len(report["rows"]))
    info, cut, repair, final = interruptions(
        report, args.seed, args.runs, args.batch if args.batch is not None else 16,
        engine_journal=args.engine_journal, every_batch=args.every_batch)
    info["source"] = source
    pin = digest(encode(info))
    if args.expect is not None and args.expect != pin:
        raise ValueError("simulation report differs from the supplied pin")
    for path, packet in ((args.save_cut, cut), (args.save_repair, repair), (args.out, final)):
        if path:
            files.put(path, encode(packet) + b"\n")
    if args.json:
        print(encode(info).decode())
    else:
        if args.engine_journal:
            print("Reproduced engine journal ·", info["engineJournalSha256"])
        counts = info["counts"]
        if args.every_batch:
            repairs = info["repairs"]
            print(f"{len(info['batches']):,} batches per trial · {2 * sum(info['batches']):,} worker restarts")
            print(f"First replacements restored {repairs['restored']:,} files · "
                  f"second replacements found {repairs['remaining']:,} holes and {repairs['complete']:,} complete batches")
        unit = "trials" if args.every_batch else "worker restarts"
        print(f"Seed {args.seed} · {args.runs:,} simulated {unit} · {source['kind']} · "
              f"{info['supported']:,} supported of {source['jobs']:,} jobs · {info['flagged']:,} flagged")
        print(f"{counts['lost']:,} lost replies · {counts['absent']:,} writes absent · "
              f"{counts['duplicates']:,} duplicates and {counts['conflicts']:,} conflicts rejected")
        print(f"Interrupted batches · {counts['reused']:,} outputs reused · {counts['missing']:,} missing restored")
        label = "Selected" if args.every_batch else "First"
        print(f"{label} interruption at {info['focus']} · {info['visible']:,} outputs visible")
        print("Interrupted journal ·", info["interruptedSha256"])
        if args.save_repair:
            print("First repair journal ·", digest(encode(repair)))
        print("Recovered journal ·", info["recoveredSha256"])
        print("Simulation SHA-256", pin)
        print("All trials matched the control in memory. No external delivery was attempted.")
    return 0
