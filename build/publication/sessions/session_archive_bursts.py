"""Measure one isolated request schedule against the Q101 fixture.

    python3 lib/tools/experiment.py -- python3 -B -m factory.session_archive_bursts 100 1

Only the timing of requests changes. Counts are origin operations, never time estimates.
"""
import argparse
from collections import Counter
from contextlib import contextmanager
from io import BytesIO
import json
import os
from pathlib import Path
from unittest.mock import patch

from factory.base.places import scratch
from factory.services import session_journal


def check(ok, why):
    if not ok:
        raise ValueError(why)


@contextmanager
def isolated():
    with scratch("archive-bursts-") as temp:
        root = Path(temp)
        with patch.dict(os.environ, session_journal._environment(root), clear=True):
            import artifacts
            check(artifacts.home() == root / "archive" and artifacts.cache_home() == root / "list-cache",
                  "archive or list cache was not redirected")
            check(not any(root.iterdir()), "expected empty scratch")
            yield


def payload(n):
    return b"".join(b"%04d\n" % i for i in range(n))


def snapshot(origin):
    return origin.counts.copy(), origin.octets.copy()


def cost(origin, before):
    counts, sizes = before
    return {k: [v, origin.octets[k] - sizes[k]] for k, v in sorted((origin.counts - counts).items())}


def submit(writer, lease, history, request, number, source):
    from factory.test_session_archive import ref

    rows = writer.perform(request, source, lease, attempt=ref(7000 + 2*number), receipt=ref(7001 + 2*number),
                          occurred="2026-12-27T00:00:00.000Z")
    for row in rows:
        history.view._add(row)
    check(len(rows) == 2 and history.view.verification(history.target(request)) == rows[-1]["id"],
          "transfer lacks a live receipt")


def transfer(origin, n, width, cold):
    from factory.services import session_archive as archive
    from factory.test_session_archive import History, layout

    extra, visits, probes = Counter(), 0, 0
    before = snapshot(origin)

    class Counted(archive.Writer):
        def _predecessor(self, *args):
            nonlocal visits
            before = origin.counts["GET receipts"]
            result = super()._predecessor(*args)
            visits += origin.counts["GET receipts"] - before
            return result

    previous = origin.unchanged

    def probe(*args):
        nonlocal probes
        probes += 1
        return previous(*args)

    history = History()
    requests, lags = [], []
    with patch.object(origin, "unchanged", probe):
        for start in range(0, n, width):
            end = min(n, start + width)
            requests.extend(history.request(payload(k)) for k in range(start + 1, end + 1))
            for i in range(start, end):
                if cold or i == 0:
                    writer = Counted(layout(), origin, origin.reader, origin.writer, history)
                if i == 0:
                    lease = writer.claim(60)
                with BytesIO(payload(i+1)) as source:
                    submit(writer, lease, history, requests[i], i, source)

                # One independent observation per completed cut, accounted for outside transfer.
                target = history.target(requests[i])
                subject = archive._subject(history.view, requests[i], layout().sessions)
                key = archive._key(subject, "current", [subject["occurrence"]["stream"], target["encoding"]])
                raw, _ = origin.get(origin.reader, key)
                extra["reads"] += 1
                extra["bytes"] += len(raw or b"")
                current = 0 if raw is None else requests.index(json.loads(raw)["request"]) + 1
                check(current == (end if i + 1 == end else start), "unexpected pointer movement")
                lags.append(i + 1 - current)
    ops = cost(origin, before)
    ops["GET current"][0] -= extra["reads"]
    ops["GET current"][1] -= extra["bytes"]
    totals = {verb: sum(c for k, (c, _) in ops.items() if k.startswith(verb)) for verb in ("PUT", "GET", "HEAD")}
    groups = [min(width, n-i) for i in range(0, n, width)]
    expected = sum(m*(m+1)//2 for m in groups) - groups[0]
    check(visits == expected and probes == 3*n*(n-1)//2, "history checks differ from plan")
    check(ops["PUT parts"] == ops["GET parts"] == [n, n*5], "payload was skipped or repeated")
    check(ops["PUT cuts"][0] == ops["PUT receipts"][0] == n, "missing durable cut")
    check(ops["PUT current"][0] == len(groups), "unexpected pointer count")
    reloads = n*(n-1)//2 if cold else 0
    check(totals == dict(PUT=3*n + len(groups), GET=4*n + len(groups) + 2*(visits + reloads),
                         HEAD=5*n + visits + probes + reloads), "unexpected transfer counts")
    summary = dict(cuts=n, width=width, coldWriter=cold, moves=len(groups), maxLag=max(lags), sumLag=sum(lags),
                   visits=visits, probes=probes, operations=totals, byObject=ops, pointerObservations=dict(extra),
                   metadataPut=sum(b for k, (_, b) in ops.items() if k.startswith("PUT") and k != "PUT parts"),
                   metadataGet=sum(b for k, (_, b) in ops.items() if k.startswith("GET") and k != "GET parts"))
    return history, requests, summary


def compare(n, width, cold):
    from factory.services import session_archive as archive, session_events as cuts
    from factory.services.session_archive_store import digest, encode, rehearsal
    from factory.test_session_archive import layout

    check(1 <= width <= n <= 100 and 9*n <= cuts.LIMIT, "require 1 <= width <= cuts <= 100")
    with rehearsal(layout(), clock=lambda: 0) as origin:
        check(not list(origin._bucket.list("")), "expected empty origin")
        history, requests, result = transfer(origin, n, width, cold)
        # Only the disposable origin and protected event/authority facts survive. No writer or source handles.
        with isolated():
            history.view = cuts.replay(history.view.repo, history.view.events.values())
            result["facts"] = digest(encode([history.view.events, history.classes]))
            reader = archive.Reader(layout(), origin, origin.reader, history)
            before = snapshot(origin)
            for k, request in enumerate(requests, 1):
                out = BytesIO()
                reader.restore(request, out)
                check(out.getvalue() == payload(k), "wrong historical bytes")
            result["restore"] = cost(origin, before)
            check(result["restore"]["GET parts"] == [n*(n+1), 5*n*(n+1)], "unexpected restore reads")
            result["restored"] = len(requests)
        return result


@contextmanager
def refused(error):
    try:
        yield
    except error:
        return
    raise ValueError("expected refusal")


def recover(origin, history, writer, lease, req, ancestor):
    """Interrupt the third transfer. Count only its source-free retry."""
    from factory.services import session_events as cuts
    from factory.services.session_archive_store import LostReply, Retry

    i = 3

    def missing(key):
        return None if key == ancestor else original(key)

    original = origin._bucket.open
    before = origin.counts["PUT receipts"], origin.counts["PUT current"]
    with patch.object(origin._bucket, "open", missing), refused(cuts.Gap):
        submit(writer, lease, history, req, i, BytesIO(payload(i)))
    check(before == (origin.counts["PUT receipts"], origin.counts["PUT current"])
          and not history.view.verification(history.target(req)), "missing ancestor accepted")

    def throttle(phase, verb, kind):
        if (phase, verb, kind) == ("before", "PUT", "current"):
            raise Retry("429")

    def lost(phase, verb, kind):
        if (phase, verb, kind) == ("after", "PUT", "current"):
            raise LostReply

    # The incomplete upload already left its part. Measure recovery separately.
    origin.hook = throttle
    with refused(Retry):
        submit(writer, lease, history, req, i, BytesIO(payload(i)))
    origin.hook = lost
    retry = snapshot(origin)
    submit(writer, lease, history, req, i, None)
    ops = cost(origin, retry)
    check("PUT parts" not in ops and ops["PUT current"][0] == 1, "unsafe retry")
    return ops


def controls():
    from factory.services import session_archive as archive
    from factory.services.session_archive_store import Denied, digest, rehearsal
    from factory.test_session_archive import History, layout

    result = {}
    for grouped in (False, True):
        with rehearsal(layout(), clock=lambda: 0) as origin:
            history = History()
            writer = archive.Writer(layout(), origin, origin.reader, origin.writer, history)
            lease = writer.claim(60)
            reader = archive.Reader(layout(), origin, origin.reader, history)
            requests = [history.request(payload(i)) for i in (1, 2, 3)] if grouped else []
            for i in (1, 2, 3):
                if not grouped:
                    requests.append(history.request(payload(i)))
                req = requests[i-1]
                if i == 2:
                    def hold(phase, verb, kind):
                        if (phase, verb, kind) == ("before", "PUT", "cuts"):
                            history.closed.add(digest(payload(i)))
                    with patch.object(origin, "hook", hold), refused(Denied):
                        submit(writer, lease, history, req, i, BytesIO(payload(i)))
                    check(not history.view.verification(history.target(req)), "hold ignored")
                    history.closed.clear()
                if i == 3:
                    result["groupedRetry" if grouped else "serialRetry"] = recover(
                        origin, history, writer, lease, req, ancestor)  # noqa: F821  Set by an earlier pass of the loop.
                else:
                    submit(writer, lease, history, req, i, BytesIO(payload(i)))
                # Even before a grouped pointer moves, an exact verified request must work.
                out = BytesIO()
                reader.restore(req, out)
                check(out.getvalue() == payload(i), "cut not available immediately")
                if i == 1:
                    (ancestor, _), = origin._bucket.list("parts-")
                    history.closed.add(digest(payload(i)))
                    out = BytesIO()
                    with refused(Denied):
                        reader.restore(req, out)
                    check(not out.getvalue(), "closed cut disclosed")
                    history.closed.clear()

        with rehearsal(layout(), clock=lambda: 0) as origin:
            history = History()
            writer = archive.Writer(layout(), origin, origin.reader, origin.writer, history)
            lease = writer.claim(60)
            versions = [(b"first", 1), (b"other", 1), (b"other-more", 2)]
            requests = [history.request(data, generation=g) for data, g in versions] if grouped else []
            for i, (data, generation) in enumerate(versions):
                if not grouped:
                    requests.append(history.request(data, generation=generation))
                submit(writer, lease, history, requests[i], i, BytesIO(data))
            del writer
            with isolated():
                reader = archive.Reader(layout(), origin, origin.reader, history)
                for req, (expected, _) in zip(requests, versions):
                    out = BytesIO()
                    reader.restore(req, out)
                    check(out.getvalue() == expected, "rewrite or rotation changed an earlier cut")
    return result


def main():
    import experiment

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cuts", type=int, nargs="?")
    parser.add_argument("width", type=int, nargs="?")
    parser.add_argument("--controls", action="store_true", help="run the isolated availability and retry cases")
    parser.add_argument("--cold", action="store_true", help="start a fresh writer at each cut")
    args = parser.parse_args()
    if args.controls and (args.cuts is not None or args.cold):
        parser.error("--controls runs separately")
    if not args.controls and args.width is None:
        parser.error("give the number of cuts and the group width")
    experiment.require()
    with isolated():
        result = controls() if args.controls else compare(args.cuts, args.width, args.cold)
        print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
