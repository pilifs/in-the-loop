"""Measure Q175 on invented cuts in a fresh isolated directory. Run under lib/tools/experiment.py."""
import argparse
from collections import Counter
from contextlib import contextmanager, nullcontext
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import time
import tracemalloc
from unittest.mock import patch

from factory.base.places import scratch
from factory.services.session_archive_source import Writer
from factory.services import dark_box, session_archive as archive, session_capture as capture, session_journal
from factory.services.session_archive_store import PART, digest, rehearsal
from factory.session_archive_bursts import check, cost, isolated, snapshot
from factory.session_archive_fixture import Fixture, empty, fresh, layout, perform, permission, producer, put, say


class Answer:
    def __init__(self):
        self.running = sha256()
        self.length = 0

    def write(self, data):
        self.running.update(data)
        self.length += len(data)
        return len(data)


@contextmanager
def measure(stats, name, memory=True):
    if memory:
        tracemalloc.start()
    start = time.perf_counter_ns()
    try:
        yield
    finally:
        stats[name + "Ns"] += time.perf_counter_ns() - start
        if memory:
            peak = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
            stats[name + "Peak"] = max(stats[name + "Peak"], peak)


def restore(origin, facts, answers):
    before, stats = snapshot(origin), Counter()
    with isolated(), measure(stats, "restore", len(answers) < 100):
        reader = archive.Reader(layout(), origin, origin.reader, facts)
        for request, length, sha in answers:
            sink = Answer()
            reader.restore(request, sink)
            check((sink.length, sink.running.hexdigest()) == (length, sha), "historical version changed")
    return dict(versions=len(answers), reads=cost(origin, before), **stats)


def handoff(stats, book, authority, writer, lease, req, memory):
    with measure(stats, "open", memory):
        source = book.archive_source(req, authority, layout().sessions)
    with source, measure(stats, "transfer", memory):
        result = perform(writer, lease, req, source)
        stats["localReturned"] += source.returned
        stats["localRead"] += source._segments.octets
        stats["openVerified"] += source._segments.length
        stats["scratchPeak"] = max(stats["scratchPeak"], source._segments.scratch)
        return result


def admission(origin):
    """One disposable Git admission, real ITL journal and recovery, independently restored."""
    from factory.session_commit_fixture import Checkout, environment
    import trace_cut

    stats = Counter()
    history = Fixture()
    with scratch("archive-admission-") as folder:
        env = session_journal._environment(Path(folder))
        env.update(ITL=dark_box.program(), ITL_UNDER_TEST="1")
        env["PATH"] += os.pathsep + str(Path(shutil.which("jj")).parent)
        with patch.dict(os.environ, env, clear=True), capture.rehearsal(lambda: history.state) as owner:
            with patch.dict(os.environ, environment(owner), clear=True):
                empty()
                shop = Checkout(owner)
                path = put(owner.providers.claude / "alpha.jsonl", say("alpha") + say("beta"))
                expected = trace_cut.snapshot(path, "alpha", "", str.encode)
                with measure(stats, "prepare"):
                    req = shop.book.prepare(shop.snapshot({"a": b"example\n"}), "alpha")
                    shop.book.admit(req["attempt"])
                    prefix = shop.book.recover()
                    bound = prefix.view.required(req["candidate"])
                    seal = owner.lookup(bound["pins"][0]["cut"])
                check(not list(prefix.view.effects()), "commit granted access")
                grant, request = permission(owner.repo, seal, bound["binding"], history.classes)
                prefix = owner.journal.append(grant, request, expect=prefix.head)
                history.repo, history.view = owner.repo, prefix.view
                writer = Writer(layout(), origin, origin.reader, origin.writer, history)
                path.unlink()
                ack = handoff(stats, shop.book, history, writer, writer.claim(60), request["id"], True)
                history.view = owner.journal.append(*ack, expect=prefix.head).view
                check(not list(history.view.effects()), "unsettled archive effect")
                facts = fresh(history)
                stats.update(owner.work)
    return dict(stats=stats, transfer=cost(origin, (Counter(), Counter())),
                restore=restore(origin, facts, [(request["id"], len(expected), digest(expected))]))


@contextmanager
def proof(origin, method):
    """Measure actual origin reads. A GET fallback hashes every inherited body independently."""
    stats = Counter()
    original, conditional = origin._read, origin.unchanged

    def read(key, kind):
        body, version = original(key, kind)
        stats["originBytes"] += len(body or b"")
        return body, version

    def verify(identity, key, version):
        before = stats["originBytes"]
        if method == "get":
            body, _ = origin.get(identity, key)
            archive._require(body is not None and digest(body) == version, "inherited body differs")
        else:
            conditional(identity, key, version)
        stats["probes"] += 1
        stats["inheritedBytes"] += stats["originBytes"] - before

    with patch.object(origin, "_read", read), patch.object(origin, "unchanged", verify):
        yield stats


class EveryReference(Writer):
    """Keep the Q101 algorithm as the control, including duplicate checks."""
    _inherited = archive.Writer._inherited


def scenarios(name):
    if name in ("short", "long"):
        for i in range(4 if name == "short" else 100):
            yield dict(text=f"append {i:04d}")
    elif name == "repeat":
        for _ in range(6):
            yield dict(text="same")
    elif name == "changes":
        yield dict(text="one")
        yield dict(text="two", edit=True)
        yield dict(text="two", rotate=True)
        yield dict(text=None, policy=True)
    else:
        # One rendered record is deliberately larger than a transport part.
        # Use a distinct marker inside every 1 MiB part, even after the JSON header.
        block = "example " * (PART // 8 - 1)
        yield dict(text="".join(f"row {i:03d} " + block for i in range(int(name))))
        yield dict(text="tiny")
        yield dict(text="addition " * (2 * PART // 9))


def history_run(origin, name, method, cold, control):
    writer_type = EveryReference if control else Writer
    before, answers, stats = snapshot(origin), [], Counter()
    with producer() as history, proof(origin, method) as probes:
        for i, step in enumerate(scenarios(name)):
            # Trace short runs and large cases. Avoid biasing the long series with tracing overhead.
            trace = name != "long"
            with measure(stats, "prepare", trace):
                req = history.prepare(**step)
            stats.update(history.owner.work)
            expected = history.expected(req)
            answers.append((req, len(expected), digest(expected)))
            del expected
            if i == 0 or cold:
                writer = writer_type(layout(), origin, origin.reader, origin.writer, history)
            if i == 0:
                lease = writer.claim(60)
            ack = handoff(stats, history.book, history, writer, lease, req, trace)
            history.append(*ack)
            check(history.view.verification(history.target(req)), "missing live proof")
        facts = fresh(history)
    del history, writer
    if name.isdigit():
        check(cost(origin, before)["PUT parts"][1] == answers[-1][1], "large case reused a payload part")
    return dict(scenario=name, method=method, cold=cold, control=control, stats=stats, proof=probes,
                final=answers[-1][1], transfer=cost(origin, before), restore=restore(origin, facts, answers))


def failures(origin, method):
    """Vary a single ancestor under a warm writer. Keep the request through both pointer failures."""
    from io import BytesIO
    from factory.services.session_archive_store import Denied, LostReply, Retry
    from factory.services.session_events import Gap
    from factory.session_archive_bursts import refused

    costs, answers = {}, []
    with producer() as history, proof(origin, method):
        writer = Writer(layout(), origin, origin.reader, origin.writer, history)
        lease = writer.claim(60)
        for text in ("one", "two", "three"):
            req = history.prepare(text)
            data = history.expected(req)
            answers.append((req, len(data), digest(data)))
            if text == "one":
                first = archive._subject(history.view, req, layout().sessions)
                ancestor = archive._key(first, "parts", digest(data))
            if text != "three":
                with history.source(req) as source:
                    history.append(*perform(writer, lease, req, source))
        original = origin._bucket.open
        for fault in ("missing", "substitution"):
            def damaged(key):
                if key != ancestor:
                    return original(key)
                return None if fault == "missing" else BytesIO(b"x" * answers[0][1])

            before = snapshot(origin)
            with history.source(req) as source, patch.object(origin._bucket, "open", damaged), refused(Gap):
                perform(writer, lease, req, source)
            costs[fault] = cost(origin, before)
            check(not history.view.verification(history.target(req)) and "PUT current" not in costs[fault]
                  and "PUT receipts" not in costs[fault], "bad ancestor accepted")

        def interrupt(phase, verb, kind):
            if (phase, verb, kind) == ("before", "PUT", "current"):
                if fault == "held":
                    history.closed.add(digest(data))  # noqa: F821  Deleted only after the last call.
                elif fault == "throttled":
                    raise Retry("429")
            if (phase, verb, kind) == ("after", "PUT", "current"):
                if fault == "crash":
                    raise InterruptedError
                raise LostReply
            if (phase, verb, kind) == ("after", "PUT", "receipts"):
                raise LostReply

        origin.hook = interrupt
        for fault, error in (("held", Denied), ("throttled", Retry), ("crash", InterruptedError)):
            before = snapshot(origin)
            with history.source(req) if fault == "held" else nullcontext() as source, refused(error):
                perform(writer, lease, req, source)
            costs[fault] = cost(origin, before)
            check(not history.view.verification(history.target(req)), "early receipt")
            check("PUT receipts" not in costs[fault], "attempt installed receipt")
            history.closed.clear()
        facts = fresh(history)
    del history, writer
    # No capture owner or writer cache survives. Simulate a lost reply on the receipt itself.
    before = snapshot(origin)
    other = Writer(layout(), origin, origin.reader, origin.writer, facts)
    with measure(stats := Counter(), "retry"):
        ack = perform(other, other.claim(60), req, None)
        for event in ack:
            facts.view._add(event)
    costs["retry"] = cost(origin, before)
    check(set(k for k in costs["retry"] if k.startswith("PUT")) == {"PUT receipts"}, "repeat write")
    origin.hook = lambda *args: None
    check(not perform(other, None, req, None), "duplicate effect")
    return dict(method=method, operations=costs, stats=stats, restore=restore(origin, facts, answers))


def main():
    import experiment

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=("admission", "failures", "repeat", "short", "long", "changes", "1", "4", "8"))
    parser.add_argument("--cold", action="store_true", help="use a fresh writer for each request")
    parser.add_argument("--control", action="store_true", help="repeat probes for identical inherited versions")
    parser.add_argument("--get", action="store_true", help="verify each inherited body with a GET")
    args = parser.parse_args()
    if args.case in ("admission", "failures") and (args.control or args.cold or args.case == "admission" and args.get):
        parser.error("choose one of the history cases to compare writers")
    experiment.require()
    if args.case == "admission":
        with rehearsal(layout(), clock=lambda: 0) as origin:
            check(not list(origin._bucket.list("")), "nonempty archive")
            result = admission(origin)
    else:
        with isolated(), rehearsal(layout(), clock=lambda: 0) as origin:
            check(not list(origin._bucket.list("")), "nonempty archive")
            method = "get" if args.get else "head"
            result = (failures(origin, method) if args.case == "failures"
                      else history_run(origin, args.case, method, args.cold, args.control))
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
