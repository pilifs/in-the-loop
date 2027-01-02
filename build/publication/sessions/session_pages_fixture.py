"""Bounded offline exercise for session pages. Generates only invented records."""
import argparse
from dataclasses import asdict
from hashlib import sha256
import io
import json
from pathlib import Path
import resource
import sqlite3
import subprocess
import sys
import tempfile
import time

from factory.services import session_events as events, session_pages as pages
from factory.services.session_history import Incomplete, digest, encode

REPO, TIP, OLD = "a"*32, "b"*40, "c"*40
HEAD = "invented-original-head"
CASES = {"small": (0, 32, False), "many": (0, 5510, False), "large": (0, 2, True),
         "long-record": (0, 1, "long"),
         **{str(n): (n, 1, False) for n in (1023, 1024, 1025)}}
START, END = b'{"type":"system","text":"', b'"}\n'


def _record(n, size):
    start = START + "é".encode() + str(n).encode()
    return start + b"x" * (size - len(start) - len(END)) + END


def _payload(n, large):
    if large == "long":
        yield _record(n, pages.RELEASE_RECORD)
    elif large and n == 1:
        # The first byte of the next record's two-byte letter ends page zero.
        yield _record(0, pages.PAGE - 1 - len(START))
        for i in range(1025):
            yield _record(i + 1, pages.PAGE)
    else:
        yield _record(n, 13000)


class _Source(io.RawIOBase):
    def __init__(self, blocks):
        self.blocks = blocks
        self.pending = b""

    def readable(self):
        return True

    def readinto(self, target):
        if not self.pending:
            self.pending = memoryview(next(self.blocks, b""))
        n = min(len(target), len(self.pending))
        target[:n] = self.pending[:n]
        self.pending = self.pending[n:]
        return n


def _info(n, large):
    h, size = sha256(), 0
    for data in _payload(n, large):
        h.update(data)
        size += len(data)
    return h.hexdigest(), size


def _ref(n):
    return f"{n:032x}"


def _events(count):
    if count:
        def event(kind, i, **fields):
            return events.event(kind, _ref(i), repo=REPO, occurred="2026-12-27T00:00:00.000Z",
                                actor={"kind": "unknown"}, **fields)
        yield event("CutObserved", 1, session=_ref(10001), stream=_ref(10002),
                    generation=1, source=_ref(10003), boundary=1)
        for n in range(2, count + 1):
            prior = dict(revises=_ref(n-1)) if n > 2 else dict(observation=_ref(1))
            yield event("CutRevised" if n > 2 else "CutSealed", n, normalizer=_ref(10004), redaction=_ref(10005),
                        decisions=_ref(20000+n), length=1, digest=digest(b"x"), **prior)


def _page():
    return dict(title="Invented session", note="", status="ended", policy=1,
                approval=digest(b"fixture only"), gzipBytes=0, brief=None)


def streams(case, source=None):
    count, total, large = CASES[case]
    def occurrences():
        for n in range(2, count + 1):
            yield dict(occurrence=_ref(n), session=_ref(10001), stream=_ref(10002), generation=1,
                       origin="itl", client="pi", access="ordinary", kind="main", cutId=None, cut=_ref(n),
                       current=n == count, state="verified", visibility="private", bytes=1, sha256=digest(b"x"))
        for n in range(total):
            sha, length = _info(n, large)
            if source is not None:
                source.execute("INSERT INTO objects VALUES (?,?)", (sha, n))
            yield dict(occurrence=f"item-{n}", session=f"public-{n}", stream=f"stream-{n}", generation=1,
                       origin=("traces", "changes-traces", "llm-dlc-traces")[n % 3],
                       client="opencode", access="ordinary", kind="main", cutId=digest(encode(n)), cut=None,
                       current=True, state="verified", visibility="public", bytes=length, sha256=sha)

    def grants():
        for n in range(total):
            sha, length = _info(n, large)
            yield [f"item-{n}", dict(id=f"public-{n}", receipt="legacy-verified", sha256=sha, bytes=length,
                                     url=None, metadata=digest(encode(_page())))]

    return pages.Streams(_events(count), [OLD, TIP], occurrences(), [["item-0", OLD], ["item-1", TIP]] if case == "large"
                         else [["item-0", OLD]], grants(), ([f"item-{n}", _page()] for n in range(total)),
                         [dict(as_of="2026-12-27", models={})])


def _measure():
    """A new interpreter for each phase. The reader has no source database or saved index."""
    case, folder, phase, pin, receipt = json.load(sys.stdin)
    folder = Path(folder)
    path = folder / "history"
    count, total, large = CASES[case]
    pin = pages.Pin(**dict(pin, counts=tuple(pin["counts"]), lengths=tuple(pin["lengths"])))
    work = pages.Work()
    start = verified = time.perf_counter()

    def progress(point):
        nonlocal verified
        if point == "verified":
            verified = time.perf_counter()

    if phase == "produce":
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            source = sqlite3.connect(Path(tmp) / "invented")
            try:
                source.execute("CREATE TABLE objects(sha TEXT PRIMARY KEY,n INTEGER)")
                def open_object(sha):
                    n, = source.execute("SELECT n FROM objects WHERE sha=?", (sha,)).fetchone()
                    return io.BufferedReader(_Source(_payload(n, large)))

                receipt = asdict(pages.produce(path, pin, lambda: pin, streams(case, source), open_object, work=work))
            finally:
                source.close()
    else:
        receipt = pages.Receipt(**dict(receipt, pin=pin))
        answer = pages.read(path, receipt, lambda: pin, lambda *_: True, work=work, progress=progress,
                            revision=OLD if phase == "lookup" else None)
        assert answer["coverage"]["occurrences"] == total + max(0, count-1)
        assert answer["inventory"]["events"] == count and answer["coverage"]["visible"] == total
        assert work.objects == total and not answer["partial"]
        if phase == "lookup":
            assert answer["trace"]["bindings"][0]["session"] == "public-0"
        receipt = None
    elapsed = time.perf_counter()
    print(json.dumps(dict(receipt=receipt, peakKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                          totalMs=round((elapsed-start)*1000, 2),
                          afterVerificationMs=round((elapsed-verified)*1000, 2) if phase != "produce" else 0,
                          **vars(work))))


def exercise(case):
    import experiment
    experiment.require()
    count, total, _ = CASES[case]
    pin = pages.pin(REPO, TIP, HEAD, count, streams(case))
    with tempfile.TemporaryDirectory() as folder:
        print(case, "events", count, "occurrences", total + max(0, count-1), "page", pages.PAGE)
        receipt = None
        for phase in ("produce", "verify", "lookup"):
            run = subprocess.run([sys.executable, "-B", "-c", "from factory.session_pages_fixture import _measure; _measure()"],
                                 input=json.dumps([case, folder, phase, asdict(pin), receipt]),
                                 text=True, stdout=subprocess.PIPE, check=True)
            work = json.loads(run.stdout)
            receipt = work.pop("receipt") or receipt
            if case in ("many", "large"):
                assert work["decoded"] > 64 << 20
            print(phase, json.dumps(work, sort_keys=True))
        if case == "large":
            copy = pages.Receipt(**dict(receipt, pin=pin))
            try:
                pages.read(Path(folder) / "history", copy, lambda: pin, lambda *_: True, revision=TIP)
            except Incomplete as error:
                assert error.state == "unsupported whole-session approval"
                print(error.state)
            else:
                raise AssertionError("large approval accepted")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=CASES)
    exercise(parser.parse_args().case)
