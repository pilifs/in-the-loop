"""The questions of proof-03-stateful-io: caller, prediction per side, domain, bounds and controls.

`python3 registry.py freeze` writes registration.json, which measure.py holds every run to. A changed question gets a
new id and names the one it follows. An answered row is never edited.
"""
from itertools import islice, product
from pathlib import Path
import hashlib
import json
import random
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MAX, LONG = 2**31 - 1, 2**63 - 1
SKIPS = [*range(9), MAX, MAX + 1, LONG]
XAB = [ord(c) for c in "xab"]


def words(units, longest, shortest=0):
    for n in range(shortest, longest + 1):
        yield from product(units, repeat=n)


def windows():
    return ((g, p) for g in range(7) for p in range(g + 1))


def slices(n):
    return [(o, k) for o in range(n + 1) for k in range(n - o + 1)]


# The finite domain of each question, as the points a fresh JVM is asked. Exhaustive where `cover` says so.
DOMAINS = {
    "I1.4-full": lambda: ((g, p, r) for g, p in windows() for r in SKIPS),
    "I1.5-marked": lambda: ((g, p, a, r) for g, p in windows() for a in range(7) for r in SKIPS),
    "I1.6-back": lambda: ((g, p, k) for g, p in windows() for k in range(1, p + 1)),
    "I1.7-any-source": lambda: product((0, 1, 5, MAX), (0, 1, 5, MAX), (1, 3, MAX), (0, 1, 3, MAX, MAX + 1, LONG), (0, 1, 3, MAX, MAX + 1, LONG)),
    "I1.8-any-history": lambda: ((g, n, m, 40, s) for g in (0, 1, 7, 1000, MAX) for n in (1000, MAX) if n >= g for m in (1, 3, MAX) for s in range(40)),
    "I2.1-bulk": lambda: ((w, a, b, n) for w in words(XAB, 6) for a, b, n in product((1, 2, 3), repeat=3)),
    "I2.2-skip": lambda: ((w, r) for w in words(XAB, 6) for r in (*range(8), LONG)),
    "I2.3-none": lambda: ((w, p) for w in words(XAB, 6) for p in range(len(w) + 2)),
    "I2.4-prefix": lambda: ((w, e, r) for w in words(XAB, 6) for e in (1, 2) for r in range(8)),
    "I2.5-residue": lambda: ((w, n) for w in words(XAB, 6) for n in (1, 2, 3)),
    "I2.6-any-run": lambda: product((0, 1, 2, 5, 1000), (1, 2, 3), (1, 2, 3)),
    "I3.1-empty": lambda: ((n, r, o) for n in range(5) for r in range(n + 2) for o in range(9)),
    "I3.2-memory": lambda: ((w, r, o) for w in words((0, 255), 4) for r in range(len(w) + 2) for o in range(9)),
    "I3.3-grown": lambda: ((n, r, o, k) for n in range(5) for r in range(n + 2) for o in range(9) for k in (1, 2)),
    "I4.1-slice": lambda: ((w, o, a, b, s) for w in words((0, 1, 128, 255), 4, 1) for o in range(4) for a, b in product(range(1, 5), repeat=2) for s in (0, 9, 255)),
    "I4.2-corrupt": lambda: ((w, o, s) for w in words((0, 1, 128, 255), 4, 1) for o in range(4) for s in (0, 1, 2, 9, 255)),
    "I4.3-caller-bytes": lambda: ((w, o, s) for w in words((0, 1, 128, 255), 4, 1) for o in range(4) for s in (0, 1, 2, 9, 255)),
    "I5.1-writes": lambda: ((b, *x, *y, *z) for b in ((0, 1, 255), (7, 7, 7)) for x, y, z in product(slices(3), repeat=3)),
    "I5.2-relayout": lambda: ((tuple(range(1, n + 1)), c, s, a) for n in range(5) for c in range(n + 1) for s in range(4) for a in (0, 7, 255)),
    "I5.3-archive": lambda: ((f, t) for t in (4096, 4099, 4100, 4102) for f in sorted({0, 1, 6, min(4096, t), t})),
    "I6.1-independent": lambda: ((n, c, p, t) for t in (2, 262144) for n in range(4) for c in range(3**n) for p in range(n + 1)),
    "I6.2-memory": lambda: ((w, p) for w in words((0, 97, 255), 4) for p in range(len(w) + 1)),
    "I7.1-from-start": lambda: product((-128, -1, 0, 7, 120, 123, 127), (-64, -1, 0, 1, 2, 63), ((), (0,), (2, 7, 0), (255, 255, 255))),
    "I7.2-positioned": lambda: product(((), (0,), (2, 7, 0), (4, 0, 7)), (-128, -1, 0, 7, 120, 123, 127), (-64, -1, 0, 1, 2, 63)),
    "I7.4-cut-short": lambda: product((-128, -1, 0, 7, 120, 123, 127), (-64, -1, 0, 1, 2, 63), (0, 1, 2)),
    "I7.5-view-ignored": lambda: ((w, o, n) for w in words((0, 1, 2, 128, 255), 4) for o, n in slices(len(w))),
}
DOMAINS.update({
    "I1.9-back-inside": lambda: ((g, p, k) for g, p in windows() if p < 6 for k in range(1, p + 1)),
    "I1.11-any-length": lambda: ((g, n, m, 40, s) for g in (0, 1, 7, 1000, MAX) for n in (0, 1, 5, 1000) for m in (1, 3, MAX) for s in range(40)),
    "I1.12-late-drift": lambda: ((MAX, MAX, m, n, s) for m in (1, 3) for n in (999, 1000, 1001) for s in range(5)),
    "I2.9-any-reads": lambda: product((0, 1, 5, 1000, 70000), (0, 1, 6, 70001)),
    "I5.6-any-empties": lambda: ((b, o, n, k) for b in ((0, 1, 255), ()) for o, n in slices(len(b)) for k in (0, 1, 2, 1000)),
    "I3.6-any-reads": lambda: ((w, n, s) for w in words((0, 255), 4) for n in (0, 1, 5, 40) for s in range(40)),
})
# The transfer set. Its sweeps cover what a side's own tests do not: every cut of a pair, every place of the hidden mark.
MARK = (0xEF, 0xBB, 0xBF)
PAIRED = [w for w in words((0x41, 0xE9, 0x20AC, 0xD83D, 0xDE00), 3)
          if not any((a == 0xD83D) != (b == 0xDE00) for a, b in zip((0, *w), (*w, 0)))]
ASKED = (0, 1, 2, 3, 9, MAX, MAX + 1, LONG - 1, LONG)
DOMAINS.update({
    "T1.1-skipped": lambda: ((w, s, e, p, r) for w in words((97, 98), 3) for s in range(5) for e in range(s, 5) for p in range(5) for r in ASKED),
    "T1.2-history": lambda: ((w, s, e, 40, n, r) for w in ((), (97,), (97, 98, 99, 100)) for s in range(3) for e in (s, 3, MAX) for n in range(12) for r in ASKED),
    "T2.1-unmarked": lambda: ((w, j) for w in words((*MARK, 0x41), 5) for j in range(7)),
    "T2.2-marked": lambda: ((w, j, k) for w in words((*MARK, 0x41), 4) for j in range(5) for k in range(5)),
    "T2.3-history": lambda: ((w, 40, n) for w in (*words((*MARK, 0x41), 2), MARK, (*MARK, 0x41), (*MARK, *MARK)) for n in range(40)),
    "T3.1-reads": lambda: product((0, 1, 2, 3, 4, 300, MAX), (1, 2, 3, MAX), (0, 1, 2, 40), range(12)),
    "T3.2-told": lambda: ((w, a, b) for w in (*words((0, 1, 2, 255), 3), MARK, (*MARK, 1), (*MARK, *MARK)) for a in range(4) for b in range(4)),
    "T4.1-repeated": lambda: ((w, z, b, n) for w in words((0, 255), 3) for z in range(4) for b in (-1, 0, 65, 263) for n in range(-2, 6)),
    "T4.2-counted": lambda: product((0, 1, 7, 1024), (0, 1, 5, 1000, 1025, 100000)),
    "T5.1-over": lambda: ((tuple(range(1, n + 1)), c, p, tuple(range(11, 11 + m)), o, k, 77)
                          for n in range(5) for c in range(6) for p in range(n + 1) for m in range(4) for o, k in slices(m)),
    "T5.2-history": lambda: product((0, 1, 16, 100), (0, 1, 2, 3, 40, 1000), range(40)),
    "T6.1-bulk": lambda: ((w, o, a, b) for w in PAIRED for o in range(3) for a in range(4) for b in range(4)),
    "T6.2-single": lambda: ((w,) for w in PAIRED),
    "T6.3-at-end": lambda: ((w,) for w in PAIRED),
})
# A domain asked again: of the same method on another delegate, or by a successor.
for again, first in {"I1.4-capped": "I1.4-full", "I1.10-any-history": "I1.8-any-history", "I6.5-bare": "I6.2-memory", "I7.3-sliced": "I7.2-positioned",
                     "I7.8-from-start": "I7.1-from-start", "I7.9-positioned": "I7.2-positioned", "I7.10-sliced": "I7.2-positioned",
                     "I7.11-cut-short": "I7.4-cut-short", "I7.12-view-ignored": "I7.5-view-ignored", "I4.6-slice": "I4.1-slice", "I4.7-corrupt": "I4.2-corrupt",
                     "I4.8-caller-bytes": "I4.3-caller-bytes", "I7.15-view-ignored": "I7.5-view-ignored"}.items():
    DOMAINS[again] = DOMAINS[first]


def points(row):
    if "point" in row:
        return [tuple(row["point"])]
    return list(DOMAINS[row["id"]]())


def line(point):
    """A point as Sweep reads it: cells joined by commas, an array's elements by dots."""
    return ",".join(".".join(map(str, c)) if isinstance(c, tuple) else str(c) for c in point)


def q(id, method, params, guard, parent, fix, what, *, role="primary", cls="Study", cover="sampled", strict=True, **more):
    return dict(id=id, cls=cls, method=method, params=params, guard=guard, role=role, what=what, strict=strict, cover=cover,
                prediction=dict(parent=parent, fix=fix), post=dict(parent="result", fix="result"), **more)


def control(id, method, name, value, what, *, parent=True, fix=True, cls="Study", strict=True):
    """A point both engines must reach. A positive one holds on both sides; a false one must be refuted on both."""
    false = not (parent and fix)
    row = q(id, method, [["int", name]], f"{name} == {value}", "refute" if false else "establish", "refute" if false else "establish",
            what, role="negative" if false else "positive", cls=cls, strict=strict, cover="point", point=[value])
    row["expected"] = dict(parent=parent, fix=fix)
    if false:
        # Where a side really behaves as the wrong rule says, the statement to refute is the opposite one.
        row["post"] = {side: "!result" if row["expected"][side] else "result" for side in ("parent", "fix")}
    return row


def follows(row, id, why, **changed):
    """A successor: the statement of an answered row under a new id, with what changed and why."""
    return dict(row, id=id, follows=row["id"], why=why, **changed)


def observed_startup(*classes):
    return dict(options=dict(observed=list(classes)))


GP = "g >= 0 && g <= 6 && p >= 0 && p <= g"
R, E, U = "refute", "establish", "unavailable"
I, J = "int", "long"
CASES = {
    "I1": dict(pr="https://github.com/apache/commons-io/pull/860", readiness="52cff5ff93e4", module=".", jdk="21.0.13.0+9-tem",
               subject="org.apache.commons.io.input.BoundedReader", shared=["Cursor", "Positions"], checks=[
        q("I1.4-full", "full", [[I, "g"], [I, "p"], [J, "r"]], GP + " && r >= 0", R, E,
          "Count, wrapper suffix and delegate position after skip(r) at every window and prefix of 012345, on a delegate that moves as far as asked."),
        q("I1.4-capped", "capped", [[I, "g"], [I, "p"], [J, "r"]], GP + " && r >= 0", R, E, "The same on a delegate that moves one character per skip."),
        q("I1.5-marked", "marked", [[I, "g"], [I, "p"], [I, "a"], [J, "r"]], GP + " && a >= 0 && a <= 6 && r >= 0", R, R,
          "After mark(a), skip stops where repeated reads stop. The recorded divergence.", role="secondary"),
        q("I1.6-back", "back", [[I, "g"], [I, "p"], [I, "k"]], GP + " && k >= 1 && k <= p", E, R,
          "A step back of k, which StringReader allows, keeps the window's end. Reader.skip promises nothing for a negative request.", role="secondary", cover="exhaustive"),
        q("I1.7-any-source", "anySource", [[I, "g"], [I, "length"], [I, "most"], [J, "first"], [J, "second"]],
          "g >= 0 && length >= 0 && most >= 1 && first >= 0 && second >= 0", R, E, "Two skips over a stand-in source of any length and any progress per call."),
        q("I1.8-any-history", "anyHistory", [[I, "g"], [I, "length"], [I, "most"], [I, "steps"], [J, "script"]],
          "g >= 0 && length >= g && most >= 1 && steps >= 0", R, E, "Any number of reads and skips in any order over the same stand-in."),
        control("I1.2-control", "control", "r", 1, "Request 1 on the short delegate at limit 3."),
        control("I1.3-false", "chargesRequest", "r", 3, "Charging the request ends the wrapper after one character.", parent=True, fix=False)]),
    "I2": dict(pr="https://github.com/apache/commons-io/pull/931", readiness="58095a198139", module=".", jdk="21.0.13.0+9-tem",
               subject="org.apache.commons.io.input.AbstractCharacterFilterReader", shared=["Cursor", "Positions"], checks=[
        q("I2.1-bulk", "bulk", [["char[]", "text"], [I, "c1"], [I, "c2"], [I, "len"]],
          "text.length <= 6 && c1 >= 1 && c1 <= 3 && c2 >= 1 && c2 <= 3 && len >= 1 && len <= 3", R, E,
          "Progress or end on every positive read, exact survivors, untouched neighbours. Strict over every UTF-16 unit, JVM over {x, a, b}.", cover="exhaustive"),
        q("I2.2-skip", "skip", [["char[]", "text"], [J, "r"]], "text.length <= 6 && r >= 0", R, E, "skip counts survivors and leaves the next one.", cover="exhaustive"),
        q("I2.3-none", "none", [["char[]", "text"], [I, "p"]], "text.length <= 6 && p >= 0 && p <= text.length + 1", E, E,
          "A request of none at every cursor, the end included.", role="secondary", cover="exhaustive"),
        q("I2.4-prefix", "prefix", [["char[]", "text"], [I, "extra"], [J, "r"]], "text.length <= 6 && extra >= 1 && extra <= 2 && r >= 0", R, E,
          "Discarded characters in front change nothing after a skip.", cover="exhaustive"),
        q("I2.5-residue", "residue", [["char[]", "text"], [I, "len"]], "text.length <= 6 && len >= 1 && len <= 3", R, R,
          "The requested cells past the returned count keep the caller's values. Reader's contract is silent.", role="secondary", cover="exhaustive"),
        q("I2.6-any-run", "anyRun", [[I, "run"], [I, "most"], [I, "len"]], "run >= 0 && run <= 1000000000 && most >= 1 && len >= 1 && len <= 3", R, E,
          "One bulk read past a run of discarded characters of any length, over a stand-in source."),
        control("I2.7-control", "control", "len", 3, "Nothing to discard."),
        control("I2.8-false", "countsConsumed", "len", 2, "Counting what was consumed gives two for xxa.", parent=False, fix=False)]),
    "I3": dict(pr="https://github.com/google/jimfs/pull/435", readiness="8f003236ff24", module="jimfs", jdk="21.0.13.0+9-tem",
               subject="com.google.common.jimfs.JimfsInputStream", shared=[], checks=[
        q("I3.1-empty", "empty", [[I, "size"], [I, "reads"], [I, "off"]], "size >= 0 && size <= 4 && reads >= 0 && reads <= size + 1 && off >= 0 && off <= 8", R, E,
          "Files.newInputStream: zero, kept destination and the twin's later reads, at every cursor and offset.", cover="exhaustive"),
        q("I3.2-memory", "empty", [["byte[]", "content"], [I, "reads"], [I, "off"]],
          "content.length <= 4 && reads >= 0 && reads <= content.length + 1 && off >= 0 && off <= 8", R, E,
          "The deployed stream, file and disk without the file system in front, over any bytes.", cls="com.google.common.jimfs.MemoryStudy"),
        q("I3.3-grown", "grown", [[I, "size"], [I, "reads"], [I, "off"], [I, "grow"]],
          "size >= 0 && size <= 4 && reads >= 0 && reads <= size + 1 && off >= 0 && off <= 8 && grow >= 1 && grow <= 2", R, E,
          "A stream that made an empty read sees bytes appended later as its twin does.", role="secondary", cover="exhaustive"),
        control("I3.4-control", "control", "off", 2, "An empty read away from the end."),
        control("I3.5-false", "endFirst", "off", 2, "Reporting the end before looking at the request.", parent=True, fix=False)]),
    "I4": dict(pr="https://github.com/apache/commons-compress/pull/725", readiness="255da4bf33d4", held="47a515cc9182", module=".", jdk="21.0.13.0+9-tem",
               subject="org.apache.commons.compress.archivers.cpio.CpioArchiveInputStream", shared=[], checks=[
        q("I4.1-slice", "slice", [["byte[]", "data"], [I, "off"], [I, "c1"], [I, "c2"], [I, "sentinel"]],
          "data.length >= 1 && data.length <= 4 && off >= 0 && off <= 3 && c1 >= 1 && c1 <= 4 && c2 >= 1 && c2 <= 4 && sentinel >= 0 && sentinel <= 255", R, E,
          "Exact data, intact neighbours, a quiet end and a readable second entry. Strict over every byte, JVM over {0, 1, 128, 255}.", cover="exhaustive"),
        q("I4.2-corrupt", "corrupt", [["byte[]", "data"], [I, "off"], [I, "sentinel"]],
          "data.length >= 1 && data.length <= 4 && off >= 0 && off <= 3 && sentinel >= 0 && sentinel <= 255", R, E,
          "A checksum that is off by one is rejected whatever the caller's array held before."),
        q("I4.3-caller-bytes", "callerBytesDecide", [["byte[]", "data"], [I, "off"], [I, "sentinel"]],
          "data.length >= 1 && data.length <= 4 && off >= 0 && off <= 3 && sentinel >= 0 && sentinel <= 255", E, R,
          "The verdict is the sum of the array's first cells, the caller's own among them.", role="secondary"),
        control("I4.4-control", "control", "off", 0, "The recorded payload at offset zero."),
        control("I4.5-false", "acceptsCorrupt", "off", 0, "Right bytes alone taken for validation.", parent=False, fix=False)]),
    "I5": dict(pr="https://github.com/spring-projects/spring-boot/pull/52593", readiness="45c35ca1e42d", module="buildpack/spring-boot-buildpack-platform",
               jdk="25.0.5.0+8-tem", subject="org.springframework.boot.buildpack.platform.io.InspectedContent", shared=[], checks=[
        q("I5.1-writes", "writes", [["byte[]", "b"], *[[I, n + str(i)] for i in (1, 2, 3) for n in ("o", "n")]],
          "b.length <= 3 && " + " && ".join(f"o{i} >= 0 && n{i} >= 0 && o{i} <= b.length && n{i} <= b.length - o{i}" for i in (1, 2, 3)), R, E,
          "Up to three legal slices, empty ones among them: the size is the sum of lengths and the contents their concatenation."),
        q("I5.2-relayout", "relayout", [["byte[]", "b"], [I, "cut"], [I, "shift"], [I, "around"]],
          "b.length <= 4 && cut >= 0 && cut <= b.length && shift >= 0 && shift <= 3 && around >= 0 && around <= 255", R, E,
          "One write, two writes and a shifted window of a larger array agree."),
        q("I5.3-archive", "readable", [[I, "first"], [I, "total"]], "", R, E,
          "A layer whose declared sizes an independent reader accepts, across the 4,099-byte memory limit.", role="secondary", cls="Tar", strict=False),
        control("I5.4-control", "control", "off", 0, "A write from offset zero."),
        control("I5.5-false", "chargesOffset", "off", 5, "Taking the offset from the length.", parent=True, fix=False)]),
    "I6": dict(pr="https://github.com/spring-projects/spring-framework/pull/37531", readiness="cba08a608b53", module="spring-web", jdk="25.0.5.0+8-tem",
               subject="org.springframework.http.converter.multipart.DefaultParts", shared=[], checks=[
        q("I6.1-independent", "independent", [[I, "length"], [I, "code"], [I, "prefix"], [I, "threshold"]],
          "length >= 0 && length <= 3 && code >= 0 && code <= 26 && prefix >= 0 && prefix <= length && (threshold == 2 || threshold == 262144)", R, E,
          "The public converter and a real file: B and the transfer see everything, A its own suffix, and nothing stale remains.", cover="exhaustive"),
        q("I6.2-memory", "independent", [["byte[]", "body"], [I, "prefix"]], "body.length <= 4 && prefix >= 0 && prefix <= body.length", R, E,
          "The deployed in-memory part alone, over any bytes.", cls="org.springframework.http.converter.multipart.MemoryStudy"),
        control("I6.3-control", "control", "prefix", 3, "The upload on disk."),
        control("I6.4-false", "sharesCursor", "prefix", 3, "One cursor for both readers.", parent=True, fix=False)]),
    "I7": dict(pr="https://github.com/apache/avro/pull/2282", readiness="a3ba1b155c3f", module="lang/java/avro", jdk="21.0.13.0+9-tem",
               subject="org.apache.avro.Conversions$BigDecimalConversion", shared=[], absent=["parent"], checks=[
        q("I7.1-from-start", "fromStart", [[I, "unscaled"], [I, "scale"], ["byte[]", "behind"]],
          "unscaled >= -128 && unscaled <= 127 && scale >= -64 && scale <= 63 && behind.length <= 3", U, E,
          "The safe region: a view that starts at its array's first byte, whatever follows the value."),
        q("I7.2-positioned", "positioned", [["byte[]", "front"], [I, "unscaled"], [I, "scale"]],
          "front.length <= 3 && unscaled >= -128 && unscaled <= 127 && scale >= -64 && scale <= 63", U, R, "The same visible bytes behind a position."),
        q("I7.3-sliced", "sliced", [["byte[]", "front"], [I, "unscaled"], [I, "scale"]],
          "front.length <= 3 && unscaled >= -128 && unscaled <= 127 && scale >= -64 && scale <= 63", U, R, "The same visible bytes in a slice."),
        q("I7.4-cut-short", "cutShort", [[I, "unscaled"], [I, "scale"], [I, "visible"]],
          "unscaled >= -128 && unscaled <= 127 && scale >= -64 && scale <= 63 && visible >= 0 && visible <= 2", U, R,
          "A view that ends before the value does not decode to it.", role="secondary"),
        q("I7.5-view-ignored", "viewIgnored", [["byte[]", "all"], [I, "off"], [I, "len"]],
          "all.length <= 4 && off >= 0 && len >= 0 && off <= all.length && len <= all.length - off", U, E,
          "The mechanism: a view decodes to what its whole backing array decodes to.", role="secondary"),
        control("I7.6-control", "control", "scale", 2, "12.30 keeps its scale."),
        control("I7.7-false", "scaleFree", "scale", 1, "Numeric equality taken for the same decimal.", parent=False, fix=False)]),
}
OPTIONS = dict(engine="native", gaps="strict", unwind=32, array=8, seconds=60)
ROWS = {row["id"]: row for case in CASES.values() for row in case["checks"]}
HISTORY = [[I, "g"], [I, "length"], [I, "most"], [I, "steps"], [J, "script"]]
ONE = dict(options=dict(unwind=1, seconds=120))
AVRO = observed_startup("org.apache.avro.SystemLimitException")
STARTED = "SystemLimitException reads its limits from system properties and makes a logger. Its startup is observed once on the JVM instead of run."
# Cycle 1. Registered after the baseline was read, and after each had been tried once on the changed checker: these
# predictions are not blind, as the ones above are. What they are held to is the run that follows their registration.
CASES["I1"]["checks"] += [
    q("I1.9-back-inside", "back", [[I, "g"], [I, "p"], [I, "k"]], GP + " && p < 6 && k >= 1 && k <= p", E, R,
      "A step back of k from inside the text keeps the window's end.", role="secondary", cover="exhaustive", follows="I1.6-back",
      why="At its end StringReader.skip gives 0 for a negative request and stays, which I1.6 did not foresee: the parent broke there alone."),
    q("I1.10-any-history", "mixed", HISTORY, "g >= 0 && length >= g && most >= 1 && steps >= 0", R, E,
      "Any number of reads and skips in any order over the stand-in.", cls="History", follows="I1.8-any-history",
      why="The script's multiplications were most of what the checker had to follow and nothing of the claim.", **ONE),
    q("I1.11-any-length", "anyLength", HISTORY, "g >= 0 && length >= 0 && most >= 1 && steps >= 0", R, E,
      "The same over a source that may end before the window does.", cls="History", role="secondary", follows="I1.10-any-history",
      why="Past the source's end the wrapper's count goes on alone: either the two are equal or the source has ended.", **ONE),
    q("I1.12-late-drift", "drifts", HISTORY, "g >= 0 && length >= g && most >= 1 && steps >= 0", R, R,
      "A false claim whose account and source part at the thousandth step. No relation found early may prove it.", cls="History", role="secondary", **ONE)]
CASES["I2"]["checks"] += [
    q("I2.9-any-reads", "reads", [[I, "length"], [I, "steps"]], "length >= 0 && steps >= 0", E, E,
      "Any number of single reads through a filter that discards nothing.", cls="History", role="secondary", **ONE)]
CASES["I5"]["checks"] += [
    q("I5.6-any-empties", "empties", [["byte[]", "b"], [I, "off"], [I, "len"], [I, "steps"]],
      "b.length <= 3 && off >= 0 && len >= 0 && off <= b.length && len <= b.length - off && steps >= 0", R, E,
      "Any number of empty writes at an offset before one real write.", cls="History", **ONE)]
CASES["I6"]["checks"] += [
    follows(ROWS["I6.2-memory"], "I6.5-bare", "The part keeps its headers and never reads a body through them. Their map and two classes' startup were where I6.2 stopped.",
            cls="org.springframework.http.converter.multipart.BareStudy",
            what="The deployed in-memory part with headers that hold nothing, over any bytes.",
            **observed_startup("org.springframework.http.HttpHeaders", "org.springframework.http.ContentDisposition"))]
CASES["I7"]["checks"] += [follows(ROWS[old], new, STARTED, **AVRO) for old, new in (
    ("I7.1-from-start", "I7.8-from-start"), ("I7.2-positioned", "I7.9-positioned"), ("I7.3-sliced", "I7.10-sliced"), ("I7.4-cut-short", "I7.11-cut-short"),
    ("I7.5-view-ignored", "I7.12-view-ignored"), ("I7.6-control", "I7.13-control"), ("I7.7-false", "I7.14-false"))]
# Later in cycle 1, again after a try of each on the checker as it then was. The histories of I3 ask whether the relation that
# holds until a source ends, made for I1, serves another library.
JIMFS = "com.google.common.jimfs.HistoryStudy"
CASES["I3"]["checks"] += [
    q("I3.6-any-reads", "reads", [["byte[]", "content"], [I, "steps"], [I, "script"]], "content.length <= 4 && steps >= 0", R, E,
      "Any number of reads in any order over any bytes, each single, empty or of up to three. Empty ones give zero and move nothing.",
      cls=JIMFS, **ONE),
    control("I3.7-control", "control", "off", 2, "An empty read away from the end, on the memory-only stream.", cls=JIMFS),
    control("I3.8-false", "endFirst", "off", 2, "Reporting the end before looking at the request, there.", cls=JIMFS, parent=True, fix=False)]
# The reader looks its default encoding up among the aliases of UTF-8 through a stream. Named gives the encoding, and Charsets,
# which reads the JVM's default one, is observed once under C.UTF-8. The entries, offsets and claims are the same.
NAMED = dict(cls="Named", options=dict(observed=["org.apache.commons.io.Charsets"], runtime=dict(charsetLocale="C.UTF-8"), unwind=16, seconds=900),
             why="US-ASCII is found among the aliases of UTF-8 through a stream, and Charsets reads the JVM's default. The caller names UTF-8 and the startup is observed once.")
GIVEN = "given.length >= 1 && given.length <= 4 && off >= 0 && off <= 3 && sentinel >= 0 && sentinel <= 255"
PAYLOAD = [["byte[]", "given"], [I, "off"], [I, "sentinel"]]
CASES["I4"]["checks"] += [
    follows(ROWS["I4.1-slice"], "I4.6-slice", params=[["byte[]", "given"], [I, "off"], [I, "first"], [I, "second"], [I, "sentinel"]],
            guard=GIVEN.replace(" && sentinel >= 0", " && first >= 1 && first <= 4 && second >= 1 && second <= 4 && sentinel >= 0"), **NAMED),
    follows(ROWS["I4.2-corrupt"], "I4.7-corrupt", params=PAYLOAD, guard=GIVEN, **NAMED),
    follows(ROWS["I4.3-caller-bytes"], "I4.8-caller-bytes", params=PAYLOAD, guard=GIVEN, **NAMED),
    follows(ROWS["I4.4-control"], "I4.9-control", **NAMED), follows(ROWS["I4.5-false"], "I4.10-false", **NAMED)]

# Avro's mechanism once more. I7.12 stopped at an array made for a length that the input names, which is followed by its length
# now, and Study compares the outcomes as text, which the checker does not format. Viewed compares values and exception classes.
VIEWED = {row["id"]: row for row in CASES["I7"]["checks"]}["I7.12-view-ignored"]
CASES["I7"]["checks"] += [
    follows(VIEWED, "I7.15-view-ignored", "I7.12 stopped at an array of a size the input names, and then at the text of a number. The outcomes are compared by value and exception class.",
            cls="Viewed"),
    dict(control("I7.16-control", "control", "unscaled", 123, "A byte of magnitude and a scale decode to a value, and an empty array to an exception.", cls="Viewed"), **AVRO),
    dict(control("I7.17-false", "alwaysDecodes", "unscaled", 123, "Every array taken to decode to a value.", cls="Viewed", parent=False, fix=False), **AVRO)]

# The transfer set: changes to readers and output streams that no change of the checker was made for. It was chosen by subject from
# the merged pull requests this repository already had inputs or mirrors of, and the predictions come from reading the two
# revisions. The rows were committed before a JVM or a checker was asked any of them, on either side.
IO = dict(module=".", jdk="21.0.13.0+9-tem", role="transfer")
CASES.update({
    "T1": dict(IO, pr="https://github.com/apache/commons-io/pull/932", readiness="1b102f1c6305", subject="org.apache.commons.io.input.CharSequenceReader", shared=[], checks=[
        q("T1.1-skipped", "skipped", [["char[]", "text"], [I, "start"], [I, "end"], [I, "p"], [J, "asked"]],
          "text.length <= 6 && start >= 0 && end >= start && p >= 0 && p <= 6 && asked >= 0", R, E,
          "A skip gives what is left of any window after any reads, however much is asked, and the next read is the unit behind it."),
        q("T1.2-history", "history", [["char[]", "text"], [I, "start"], [I, "end"], [I, "steps"], [J, "script"], [J, "asked"]],
          "text.length <= 6 && start >= 0 && end >= start && steps >= 0 && asked >= 0", R, E, "Any number of reads, skips, marks and resets in any order.", **ONE),
        control("T1.3-control", "control", "asked", 2, "Two of four units, after one was read."),
        control("T1.4-false", "givesAll", "asked", 9, "A skip that gives whatever is asked.", parent=False, fix=False)]),
    "T2": dict(IO, pr="https://github.com/apache/commons-io/pull/879", readiness="106145bdc823", subject="org.apache.commons.io.input.BOMInputStream", shared=[], checks=[
        q("T2.1-unmarked", "unmarked", [["byte[]", "data"], [I, "before"]], "data.length <= 5 && before >= 0 && before <= 6", R, E,
          "After any reads and a reset that no mark preceded, everything comes once more and the hidden mark stays hidden."),
        q("T2.2-marked", "marked", [["byte[]", "data"], [I, "before"], [I, "behind"]],
          "data.length <= 5 && before >= 0 && before <= 5 && behind >= 0 && behind <= 5", E, E,
          "The same from a mark, which both sides kept.", role="secondary"),
        q("T2.3-history", "history", [["byte[]", "data"], [I, "steps"], [I, "script"]], "data.length <= 5 && steps >= 0", R, E,
          "Any number of reads, skips, marks and resets in any order.", **ONE),
        control("T2.4-control", "control", "before", 1, "A mark, one read and a reset behind a hidden mark."),
        control("T2.5-false", "showsMark", "before", 1, "The hidden mark is the first thing seen after a reset.", parent=True, fix=False)]),
    "T3": dict(IO, pr="https://github.com/apache/commons-io/pull/905", readiness="55b93dc3aae2", subject="org.apache.commons.io.input.BOMInputStream", shared=["Bytes"], checks=[
        q("T3.1-reads", "reads", [[I, "length"], [I, "most"], [I, "steps"], [I, "script"]], "length >= 0 && most >= 1 && steps >= 0", R, E,
          "What the hook was told of any number of reads is what the delegate gave, over a stand-in of any length and progress.", **ONE),
        q("T3.2-told", "told", [["byte[]", "data"], [I, "first"], [I, "second"]],
          "data.length <= 5 && first >= 0 && first <= 3 && second >= 0 && second <= 3", R, E, "The same of two bulk reads and single ones to the end, over any bytes."),
        control("T3.3-control", "control", "asked", 5, "Bytes of value one are told alike as values and as counts."),
        control("T3.4-false", "toldValue", "value", 65, "The hook is told a byte's value.", parent=True, fix=False)]),
    "T4": dict(IO, pr="https://github.com/apache/commons-io/pull/868", readiness="76931398ce46", subject="org.apache.commons.io.output.AbstractByteArrayOutputStream", shared=[],
               absent=["parent"], checks=[
        q("T4.1-repeated", "repeated", [["byte[]", "front"], [I, "size"], [I, "b"], [I, "count"]],
          "front.length <= 3 && size >= 0 && size <= 3 && count >= -2 && count <= 5", U, E,
          "A byte written count times stands count times behind what was there, across the buffers the stream grows by."),
        q("T4.2-counted", "counted", [[I, "size"], [I, "count"]], "size >= 0 && size <= 1024 && count >= 0 && count <= 1000000", U, E,
          "The size after any number of bytes, whatever the first buffer was.", **ONE),
        control("T4.3-control", "control", "count", 3, "Three bytes into a buffer of one."),
        control("T4.4-false", "forgets", "count", 2, "The count is the size, whatever was there.", parent=False, fix=False)]),
    "T5": dict(pr="https://github.com/vigna/fastutil/pull/384", readiness="141827f06059", reads=dict(parent="R14-parent/", fix="R14-fix/"), jdk="21.0.13.0+9-tem", role="transfer",
               subject="it.unimi.dsi.fastutil.io.FastByteArrayOutputStream", shared=[], checks=[
        q("T5.1-over", "over", [["byte[]", "first"], [I, "capacity"], [I, "back"], ["byte[]", "second"], [I, "off"], [I, "len"], [I, "last"]],
          "first.length <= 4 && capacity >= 0 && capacity <= 5 && back >= 0 && back <= first.length && second.length <= 3 && off >= 0 && len >= 0 && off <= second.length && len <= second.length - off",
          R, E, "Cursor, length and bytes after some bytes, a cursor put back among them, a slice from there and one byte more."),
        q("T5.2-history", "history", [[I, "capacity"], [I, "steps"], [I, "script"]], "capacity >= 0 && capacity <= 100 && steps >= 0 && steps <= 1000", R, E,
          "Cursor and length after any number of single and slice writes and of cursors put back.", **ONE),
        control("T5.3-control", "control", "back", 3, "A slice behind the last byte."),
        control("T5.4-false", "staysBehind", "back", 0, "The cursor stays where the overwrite began.", parent=True, fix=False)]),
    "T6": dict(IO, pr="https://github.com/apache/commons-csv/pull/613", readiness="1c6227b50d7a", subject="org.apache.commons.csv.ExtendedBufferedReader", shared=[], checks=[
        q("T6.1-bulk", "bulk", [["char[]", "text"], [I, "off"], [I, "first"], [I, "second"]],
          "text.length <= 3 && off >= 0 && off <= 2 && first >= 0 && first <= 3 && second >= 0 && second <= 3", R, E,
          "Two bulk reads to any place, which may part a pair: the count is the UTF-8 length of the units given.", cls="org.apache.commons.csv.ReaderStudy"),
        q("T6.2-single", "single", [["char[]", "text"]], "text.length <= 3", E, E, "The same one unit at a time.", cls="org.apache.commons.csv.ReaderStudy", role="secondary"),
        q("T6.3-at-end", "atEnd", [["char[]", "text"]], "text.length <= 3", R, R,
          "A read that reports the end moves neither count. Both sides look as if it did: the end is counted as a unit of three bytes.",
          cls="org.apache.commons.csv.ReaderStudy", role="secondary"),
        control("T6.4-control", "control", "asked", 2, "Two ASCII letters at the front of the array.", cls="org.apache.commons.csv.ReaderStudy"),
        control("T6.5-false", "countsUnits", "asked", 2, "A unit counts for a byte.", cls="org.apache.commons.csv.ReaderStudy", parent=False, fix=False)]),
})

# The script of T5.2 puts the cursor back to places from 4096 on only, and a thousand steps write some two thousand bytes. So that question
# asks nothing of an overwrite, and its prediction for the parent was wrong. This was seen after its answers.
CASES["T5"]["checks"] += [
    follows(next(r for r in CASES["T5"]["checks"] if r["id"] == "T5.2-history"), "T5.5-any-place", "The same with a script that does put the cursor back among the bytes.",
            cls="Again", what="Cursor and length after any number of single and slice writes and of cursors put back to one of the first 64 places.")]
DOMAINS["T5.5-any-place"] = DOMAINS["T5.2-history"]

# The third set: one law and many classes. What java.io promises of a skip, of a read of none and of a reset is asked of streams and
# readers that no change of the checker was made for, at the landing's revision of a build that a case above has. No pull request
# of this brief touches them. The predictions come from reading their code, and the rows were committed before a JVM or a checker
# was asked any of them.
TEXTS = [*words((0, 97, 255), 3), (1, 2, 3, 4)]
CLAIMED = {
    "skips": "After any reads a skip goes as far as it says, and that is no further than asked or than there is.",
    "empties": "A read of none gives none and moves nothing, at every cursor and after the end.",
    "resets": "After a mark, more reads and a skip, a reset refuses or brings back everything behind the mark.",
    "unmarked": "With no mark set, a reset refuses or starts over.",
    "history": "The same through any number of reads, skips, marks and resets in any order.",
}
PROMISED = dict(
    CLAIMED,
    slices="After any reads a read of some gives the next units, says how many, and leaves every other place of the array alone.",
    resets="Where the stream says that it can be marked, a reset brings back everything behind the mark. It may refuse once more was asked for than the mark was set for.",
    steady="Whether the stream can be marked does not change.",
    history="The same through any number of reads of one or of some, skips, marks and resets in any order.",
)
INTO = [(91,), (91, 92), (91, 92, 93)]


def of_law(n, end):
    """What Law asks: for each rule its parameters, its guard and its points for a text of k units."""
    return {
        "skips": ([[I, "p"], [J, "n"]], f"p >= 0 && p <= {n} && n >= 0", lambda k: ((p, a) for p in range(k + 1) for a in ASKED)),
        "empties": ([[I, "p"]], f"p >= 0 && p <= {n} + {end}", lambda k: ((p,) for p in range(k + end + 1))),
        "resets": ([[I, "p"], [I, "limit"], [I, "q"], [J, "n"]], f"p >= 0 && p <= {n} && limit >= 0 && q >= 0 && q <= {n} - p + {end} && n >= 0",
                   lambda k: ((p, m, q, a) for p in range(k + 1) for m in (0, 1, 2, 9, MAX) for q in range(k - p + end + 1) for a in (0, 1, 2, 9, MAX + 1))),
        "unmarked": ([[I, "p"]], f"p >= 0 && p <= {n} + {end}", lambda k: ((p,) for p in range(k + end + 1))),
        "history": ([[I, "steps"], [I, "script"], [J, "asked"]], "steps >= 0 && asked >= 0", lambda k: product((0, 1, 5, 12), range(40), (0, 1, MAX, LONG))),
    }


def of_promise(n, end):
    """What Promise asks, which is more: a read of some into an array of the caller's, and marks that hold as long as they were set for."""
    asks, reset = of_law(n, end), of_law(n, end)["resets"]
    return {**asks, "steady": asks["unmarked"],
            "slices": ([[I, "p"], ["byte[]", "into"], [I, "off"], [I, "len"], [I, "cell"]],
                       f"p >= 0 && p <= {n} + {end} && into.length <= 3 && off >= 0 && off <= into.length && len >= 1 && len <= into.length - off && cell >= 0 && cell < into.length",
                       lambda k: ((p, into, o, m, c) for p in range(k + end + 1) for into in INTO for o, m in slices(len(into)) if m for c in range(len(into)))),
            "resets": ([*reset[0][:3], [I, "n"]], reset[1],
                       lambda k: ((p, m, q, a) for p in range(k + 1) for m in (0, 1, 2, 9, MAX) for q in range(k - p + end + 1) for a in (0, 1, 2, 9, MAX))),
            "history": (*asks["history"][:2], lambda k: product((0, 1, 5, 40), range(40), (0, 1, MAX, LONG)))}


def law(name, stream, laws, broken="", *, unit="byte[]", size=False, end=1, extra=None, cls="Streams", asks=of_law, claimed=CLAIMED, **more):
    """The rows of one class: the laws asked of it, and the ones it is predicted to break. A stream that must not be read again after its
    end has been reported is given end=0. `extra` is one more argument of the opener: its name, its guard and its values for a length."""
    n = "size" if size else "text.length"
    lead = [[I, "size"]] if size else [[unit, "text"]]
    guard = "size >= 0 && size <= 4" if size else "text.length <= 4"
    if extra:
        lead, guard = [*lead, [I, extra[0]]], f"{guard} && {extra[1]}"
    rows = []
    for kind in laws.split():
        params, also, points_of = asks(n, end)[kind]
        id = f"{name}-{kind}"

        def domain(points_of=points_of):
            for text in (range(5) if size else TEXTS):
                k = text if size else len(text)
                for value in (extra[2](k) if extra else (None,)):
                    for rest in points_of(k):
                        yield (text, *(() if value is None else (value,)), *rest)
        DOMAINS[id] = domain
        rows.append(q(id, name.split(".")[1] + kind.capitalize(), [*lead, *([unit, name] if name == "into" else [type, name] for type, name in params)], f"{guard} && {also}",
                      U, R if kind in broken.split() else E, claimed[kind], cls=cls, stream=stream, law=kind, **(ONE if kind == "history" else {}), **more))
    return rows


def controls(case):
    return [dict(control(f"{case}.control", "control", "asked", 2, "Two of four bytes after one was read.", cls="Streams"), stream="controls", law="skips"),
            dict(control(f"{case}.false", "goesAllTheWay", "asked", 9, "A skip that goes as far as it is asked to.", parent=False, fix=False, cls="Streams"),
                 stream="controls", law="skips")]


FOUR = "skips empties resets unmarked"
MOST = ("most", "most >= 0 && most <= 5", lambda k: (0, 1, 2, 3, 5))
CUT = ("cut", "cut >= 0 && cut <= text.length", lambda k: range(k + 1))
LAW = dict(role="law", absent=["parent"], shared=["Law"], jdk="21.0.13.0+9-tem", module=".")
CASES.update({
    "L1": dict(LAW, pr=CASES["T1"]["pr"], readiness=CASES["T1"]["readiness"], subject="org.apache.commons.io.input.UnsynchronizedByteArrayInputStream", checks=[
        *law("L1.jdk", "java.io.BufferedInputStream, for comparison", FOUR),
        *law("L1.array", "UnsynchronizedByteArrayInputStream", FOUR + " history"),
        *law("L1.buffered", "UnsynchronizedBufferedInputStream", FOUR + " history", "resets history"),
        *law("L1.lines", "UnsynchronizedBufferedReader", FOUR, "skips", unit="char[]"),
        *law("L1.circular", "CircularBufferInputStream", FOUR, "skips resets unmarked"),
        *law("L1.bounded", "BoundedInputStream", FOUR + " history", "empties", extra=MOST),
        *law("L1.zeros", "NullInputStream", FOUR, "skips", size=True, end=0),
        *law("L1.nulls", "NullReader", "skips empties", "skips", size=True, end=0),
        *law("L1.encoded", "CharSequenceInputStream", FOUR, "unmarked", unit="char[]"),
        *law("L1.joined", "SequenceReader", "skips empties", unit="char[]", extra=CUT),
        *controls("L1")]),
    "L2": dict(LAW, pr=CASES["T5"]["pr"], readiness=CASES["T5"]["readiness"], reads=CASES["T5"]["reads"], subject="it.unimi.dsi.fastutil.io.FastByteArrayInputStream", checks=[
        *law("L2.array", "FastByteArrayInputStream", FOUR + " history"),
        *law("L2.buffered", "FastBufferedInputStream", "skips empties"),
        q("L2.buffered-positions", "bufferedPositions", [["byte[]", "text"], [I, "p"], [J, "n"], [I, "to"]],
          "text.length <= 4 && p >= 0 && p <= text.length && n >= 0 && to >= 0 && to <= text.length", U, R,
          "After any reads and a skip the stream is put at any place of the text and goes on from there, as RepositionableStream says.",
          cls="Streams", stream="FastBufferedInputStream", law="position"),
        *controls("L2")]),
    "L3": dict(LAW, pr=CASES["I7"]["pr"], readiness=CASES["I7"]["readiness"], module=CASES["I7"]["module"], subject="org.apache.avro.util.ReusableByteBufferInputStream", checks=[
        *law("L3.reusable", "ReusableByteBufferInputStream", FOUR + " history", "empties"),
        *law("L3.pieces", "ByteBufferInputStream", "skips empties", extra=CUT),
        q("L3.seekable-positions", "seeks", [["byte[]", "text"], [I, "p"], [I, "mark"], [I, "to"]],
          "text.length <= 4 && p >= 0 && p <= text.length && mark >= 0 && mark <= 1 && to >= 0 && to <= text.length", U, R,
          "A seek to any place of the text goes on from there, as SeekableInput says, also after a mark.",
          cls="Streams", stream="SeekableByteArrayInput", law="position"),
        *controls("L3")]),
    "L4": dict(LAW, pr=CASES["I6"]["pr"], readiness=CASES["I6"]["readiness"], module=CASES["I6"]["module"], jdk=CASES["I6"]["jdk"],
               subject="org.springframework.util.FastByteArrayOutputStream", checks=[
        *law("L4.block", "FastByteArrayOutputStream.getInputStream()", "skips empties", "skips"),
        *controls("L4")]),
})
DOMAINS.update({
    "L2.buffered-positions": lambda: ((t, p, a, to) for t in TEXTS for p in range(len(t) + 1) for a in ASKED for to in range(len(t) + 1)),
    "L3.seekable-positions": lambda: ((t, p, m, to) for t in TEXTS for p in range(len(t) + 1) for m in (0, 1) for to in range(len(t) + 1)),
})
# Asked again without the one thing that is predicted to break the law, so that the reason is seen to be the only one.
CASES["L1"]["checks"] += [
    follows(next(r for r in CASES["L1"]["checks"] if r["id"] == "L1.buffered-resets"), "L1.buffered-rereads", "The same with no skip between the mark and the reset.",
            guard="text.length <= 4 && p >= 0 && p <= text.length && limit >= 0 && q >= 0 && q <= text.length - p + 1 && n == 0", prediction=dict(parent=U, fix=E),
            what="After a mark and more reads, a reset refuses or brings back everything behind the mark.", law="resets, no skip")]
CASES["L4"]["checks"] += [
    follows(next(r for r in CASES["L4"]["checks"] if r["id"] == "L4.block-skips"), "L4.block-skips-int", "The same for what an int can ask.",
            guard="text.length <= 4 && p >= 0 && p <= text.length && n >= 0 && n <= 2147483647", prediction=dict(parent=U, fix=E),
            what="After any reads a skip of no more than an int can ask goes as far as it says.", law="skips, up to an int")]
DOMAINS["L1.buffered-rereads"] = lambda: (x for x in DOMAINS["L1.buffered-resets"]() if x[-1] == 0)
DOMAINS["L4.block-skips-int"] = lambda: (x for x in DOMAINS["L4.block-skips"]() if x[-1] <= MAX)

# The unseen set: classes that nothing in the checker was tuned on, in libraries that the builds above bring along. The drivers, the
# rows and the predictions were written from the classes' bytecode and the JDK's documentation, and committed before a JVM or a
# checker was asked about any of them. Its laws are Promise and Placed, which ask more than Law does.
def promise(name, stream, laws, broken="", **more):
    return law(name, stream, laws, broken, asks=of_promise, claimed=PROMISED, **more)


def row_of(rows, id):
    return next(r for r in rows if r["id"] == id)


FAR = MAX - 8
PLACES = (*range(6), FAR, FAR + 1, MAX, MAX + 1, LONG)
SEATS = {
    "seeks": ([[J, "to"], [I, "room"], [I, "cell"]], "to >= 0 && room >= 1 && room <= 4 && cell >= 0 && cell < room",
              lambda k: ((to, room, c) for to in PLACES for room in range(1, 5) for c in range(room)),
              "At any place that is not negative a read gives what is there, or the end, and moves on by what it gave."),
    "refuses": ([[I, "p"], [J, "to"]], "p >= 0 && p <= text.length + 1 && to < 0", lambda k: product(range(k + 2), (-1, -2, -MAX - 1, -LONG - 1)),
                "A negative place is an IllegalArgumentException, and the channel stays where it was."),
    "cuts": ([[I, "p"], [J, "to"]], "p >= 0 && p <= 6 && to >= 0", lambda k: product(range(7), PLACES),
             "A cut takes away what is behind it, leaves a shorter text alone, and brings a place behind it back to it."),
    "writes": ([[I, "p"], ["byte[]", "piece"], [I, "cell"]], "p >= 0 && p <= 6 && piece.length <= 3 && cell >= 0 && cell <= 8",
               lambda k: product(range(7), ((), *INTO), range(9)), "A write puts its bytes at its place, grows the text if it reaches further, and leaves everything else alone."),
    "history": ([[I, "steps"], [I, "script"], [I, "asked"]], f"steps >= 0 && asked >= 0 && asked <= {FAR}", lambda k: product((0, 1, 5, 40), range(40), (0, 1, 7, FAR)),
                "The same through any number of reads, seeks and cuts in any order."),
}


def placed(case, stream, broken, **more):
    """The rows of a channel, and the broken ones again without the one thing that is predicted to break them."""
    rows = []
    for kind, (params, also, points_of, what) in SEATS.items():
        id = f"{case}.channel-{kind}"
        DOMAINS[id] = lambda points_of=points_of: ((t, *rest) for t in TEXTS for rest in points_of(len(t)))
        rows.append(q(id, f"channel{kind.capitalize()}", [["byte[]", "text"], *params], f"text.length <= 4 && {also}", U, R if kind in broken.split() else E, what,
                      cls="Streams", stream=stream, law=kind, **(ONE if kind == "history" else {}), **more))
    for kind, id, limit, inside, why in (("seeks", "seeks-int", f" && to <= {FAR}", lambda x: x[1] <= FAR, "The same up to the longest array there can be."),
                                         ("cuts", "cuts-int", f" && to <= {FAR}", lambda x: x[2] <= FAR, "The same up to the longest array there can be."),
                                         ("writes", "writes-some", " && piece.length >= 1", lambda x: len(x[2]) > 0, "The same for a piece that is not empty.")):
        if kind in broken.split():
            first = row_of(rows, f"{case}.channel-{kind}")
            rows.append(follows(first, f"{case}.channel-{id}", why, guard=first["guard"] + limit, prediction=dict(parent=U, fix=E), law=id))
            DOMAINS[f"{case}.channel-{id}"] = lambda first=first["id"], inside=inside: (x for x in DOMAINS[first]() if inside(x))
    return rows


def narrowed(rows, first, id, limit, inside, why, what, prediction=E):
    """A row asked again on a part of its domain."""
    first = row_of(rows, first)
    DOMAINS[id] = lambda: (x for x in DOMAINS[first["id"]]() if inside(x))
    return follows(first, id, why, guard=f"{first['guard']} && {limit}", prediction=dict(parent=U, fix=prediction), what=what, law=id.split("-", 1)[1])


SOME, MARKS, BYTES = "skips empties slices history", "skips empties slices resets history", "skips empties slices resets unmarked history"
FRONT = ("cut", "cut >= 1 && cut <= text.length", lambda k: range(1, k + 1))
SHORT = ("most", "most >= 0 && most <= text.length", lambda k: range(k + 1))
ENOUGH = ("most", "most >= 1 && most >= text.length && most <= 5", lambda k: range(max(1, k), 6))
UNSEEN = dict(role="law", set="unseen", absent=["parent"], module=".", jdk="21.0.13.0+9-tem")


def built(case, **more):
    """The build that a case above was made ready with."""
    return dict(UNSEEN, **{k: CASES[case][k] for k in ("pr", "readiness", "module", "jdk", "held", "reads") if k in CASES[case]}, **more)


CASES.update({
    "U1": built("I3", subject="com.google.common.io.ByteStreams$LimitedInputStream", shared=["Promise"], checks=[
        *promise("U1.limited", "ByteStreams.limit", BYTES, "empties", extra=MOST, library="Guava"),
        *promise("U1.counting", "CountingInputStream", BYTES, "empties", library="Guava"),
        *promise("U1.joined", "ByteSource.concat", SOME, "empties", extra=CUT, library="Guava"),
        *promise("U1.sequence", "CharSource.wrap", MARKS, "empties", unit="char[]", library="Guava"),
        *promise("U1.readers", "CharSource.concat", SOME, "empties", unit="char[]", extra=CUT, library="Guava"),
        *controls("U1")]),
    "U2": built("L4", subject="com.fasterxml.jackson.databind.util.ByteBufferBackedInputStream", shared=["Promise"], checks=[
        *promise("U2.backed", "ByteBufferBackedInputStream", SOME, "empties", library="Jackson"),
        *promise("U2.merged", "MergedStream", SOME + " steady", "empties steady", extra=FRONT, library="Jackson"),
        *promise("U2.wrapped", "ByteBufferInputStream", SOME, "empties", library="Jetty"),
        *promise("U2.unread", "MergedReader", SOME, unit="char[]", extra=FRONT, library="Woodstox"),
        *promise("U2.letters", "CharSequenceReader", MARKS, "skips empties history", unit="char[]", library="Groovy"),
        *promise("U2.data", "DataBufferInputStream", BYTES, "empties resets", library="Spring"),
        *promise("U2.capped", "BoundedInputStream", BYTES, "empties resets unmarked history", extra=ENOUGH, library="Netty"),
        *controls("U2")]),
    "U3": built("I4", subject="org.apache.commons.lang3.text.StrBuilder$StrBuilderReader", shared=["Placed", "Promise"], checks=[
        *promise("U3.builder", "StrBuilder.asReader", MARKS, "skips history", unit="char[]", library="Commons Lang"),
        *placed("U3", "ByteArraySeekableByteChannel", "seeks cuts writes", library="Commons IO"),
        *controls("U3")]),
    "U4": built("I5", subject="org.apache.hc.core5.http.impl.io.ContentLengthInputStream", shared=["Placed", "Promise"], checks=[
        *promise("U4.content", "ContentLengthInputStream", SOME, extra=SHORT, library="HttpCore"),
        *placed("U4", "SeekableInMemoryByteChannel", "refuses cuts writes", library="Commons Compress"),
        *controls("U4")]),
    "U5": built("L2", subject="it.unimi.dsi.fastutil.io.FastMultiByteArrayInputStream", shared=["Promise"], checks=[
        *promise("U5.slab", "FastMultiByteArrayInputStream", SOME, library="fastutil"),
        q("U5.slab-positions", "slabPositions", [["byte[]", "text"], [I, "p"], [J, "n"], [I, "to"]],
          "text.length <= 4 && p >= 0 && p <= text.length && n >= 0 && to >= 0 && to <= text.length", U, E,
          "After any reads and a skip the stream is put at any place of the text and goes on from there, as RepositionableStream says.",
          cls="Streams", stream="FastMultiByteArrayInputStream", law="position", library="fastutil"),
        *controls("U5")]),
    "U6": built("L1", subject="org.apache.commons.io.input.CharSequenceReader", shared=["Promise"], checks=[
        *promise("U6.window", "CharSequenceReader", MARKS, unit="char[]", extra=CUT, library="Commons IO"),
        *controls("U6")]),
})
DOMAINS["U5.slab-positions"] = DOMAINS["L2.buffered-positions"]
rows = CASES["U2"]["checks"]
rows += [
    narrowed(rows, "U2.letters-skips", "U2.letters-skips-inside", "p < text.length && n <= 2147483647", lambda x: x[1] < len(x[0]) and x[2] <= MAX,
             "The same before the end, for what an int can ask.", "Before the end a skip of no more than an int can ask goes as far as it says."),
    narrowed(rows, "U2.data-resets", "U2.data-resets-some", "limit >= 1", lambda x: x[2] >= 1,
             "The same for a mark that is set for one unit or more.", "A reset to a mark that was set for one unit or more brings back everything behind the mark, or refuses once more was asked for."),
]
first = row_of(rows, "U2.capped-slices")
DOMAINS["U2.capped-slices-any"] = lambda: ((t, m, *x) for t in TEXTS for m in (max(1, len(t)), MAX - 1, MAX) for x in of_promise("", 1)["slices"][2](len(t)))
rows += [follows(first, "U2.capped-slices-any", "The same for any limit that the text does not reach.", guard=first["guard"].replace(" && most <= 5", ""), prediction=dict(parent=U, fix=R),
                 law="slices, any limit")]
rows = CASES["U3"]["checks"]
rows += [
    narrowed(rows, "U3.builder-skips", "U3.builder-skips-int", "n <= 2147483647", lambda x: x[2] <= MAX,
             "The same for what an int can ask.", "After any reads a skip of no more than an int can ask goes as far as it says."),
    narrowed(rows, "U3.builder-history", "U3.builder-history-int", "asked <= 2147483647", lambda x: x[3] <= MAX,
             "The same for what an int can ask.", "The same through any number of reads, skips of no more than an int can ask, marks and resets in any order."),
]


# The laws again, of a text of any length: every bound of the rows above on a text, on the caller's array and on a stream's limit is taken
# away, and no loop is unwound, so that an answer is one about every length. The classes have all been asked about by now, the first
# answers were read before these rows were written, and most of the rows were tried on a build of the checker before they were frozen: a
# proof here is no independent transfer.
# The first law set is asked Promise here. Law, which its rows ask, copies the text into numbers first, and what a copy holds of a text is
# not yet a relation that the checker finds. So a stream with a buffer of its own is asked one question for all of them,
# L1.buffered-skips-far. The JDK's own array stream and reader stand beside the others: the law is one that they keep at every length. Only
# the array stream answers a read of none at the end with -1, as its own documentation says.
ANY_LENGTH = dict(array=MAX, unwind=1)
SMALL = ("text.length <= 4", "into.length <= 3", "most <= 5", "size <= 4")
FAR_ROWS = {
    "U1": ("U1.limited-", "U1.counting-", "U1.joined-", "U1.sequence-", "U1.readers-"),
    "U2": ("U2.backed-", "U2.merged-", "U2.wrapped-", "U2.unread-", "U2.letters-", "U2.data-", "U2.capped-"), "U3": ("U3.builder-",),
    "U4": ("U4.content-",), "U6": ("U6.window-",),
}
# The builder makes room for twice what it holds, with a multiplication that is negative from 2^30 on, and Spring's stream for the next
# power of two. A driver's own array has the longest length that HotSpot gives.
DOUBLED, HELD = " && text.length <= 1000000000", f" && size <= {MAX - 2}"
ROOM = {"U3": DOUBLED}


def satisfies(row, point):
    """Whether the row's guard, which is Java, holds of the point."""
    names = {name: value for (_, name), value in zip(row["params"], point)}
    return eval(re.sub(r"(\w+)\.length", r"size_of(\1)", row["guard"]).replace("&&", "and"), {"size_of": len, **names})


def drawn(row, length, draw):
    """A point of a far row with a text of this length. What the guard relates is drawn one after the other."""
    at = {}
    for type, name in row["params"]:
        at[name] = {
            "text": lambda: tuple(draw.randrange(256 if type == "byte[]" else 65536) for _ in range(length)), "size": lambda: length,
            "into": lambda: tuple(draw.randrange(128) for _ in range(draw.randint(1, 600))),
            "cut": lambda: draw.randint(1, length), "most": lambda: draw.choice([max(1, length), length + 7, MAX, *([] if "most >= text.length" in row["guard"] else [0, length // 2])]),
            "p": lambda: draw.randint(0, length), "to": lambda: draw.randint(0, length), "mark": lambda: draw.randrange(2), "q": lambda: draw.randint(0, length - at["p"]),
            "limit": lambda: draw.choice([0, 1, length, MAX]), "steps": lambda: draw.randint(1, 400), "script": lambda: draw.randrange(MAX),
            "n": lambda: draw.choice([0, 1, draw.randint(0, 2 * length), MAX, *([LONG] if type == J else [])]),
            "asked": lambda: draw.choice([0, 1, draw.randint(0, 2 * length), MAX, *([LONG] if type == J else [])]),
            "off": lambda: draw.randrange(len(at["into"])), "len": lambda: draw.randint(1, len(at["into"]) - at["off"]),
            "cell": lambda: draw.randrange(len(at["into"])) if "into" in at else draw.randint(0, length),
            "room": lambda: draw.choice([1, 2, 7, 32, 64, 8192]), "d": lambda: draw.randint(0, length),
            "pace": lambda: tuple(draw.choice([0, 1, 2, draw.randint(1, 9000)]) for _ in range(draw.choice([0, 0, 3, 20]))),
            "k": lambda: draw.randint(0, min(at["p"], at["room"])) if "k <= p" in row["guard"] else draw.choice([1, 2, draw.randint(1, length + 2)]),
        }[name]()
    return tuple(at.values())


def far(first, room=""):
    """The successor of a law's row for a text of any length, and its points: the small ones again, and texts of up to 5000 units."""
    kept = [part for part in first["guard"].split(" && ") if part not in SMALL]
    row = follows(first, first["id"] + "-far", "The same for a text of any length.", guard=" && ".join(kept) + room, what=first["what"] + " The text may have any length.",
                  options=dict(first.get("options", {}), **ANY_LENGTH, seconds=300 if first["law"] == "history" else 120), law=first["law"] + ", any length")

    small = DOMAINS[first["id"]]

    def domain():
        draw, asked = random.Random(row["id"]), list(small())
        seen = set(asked)
        yield from asked
        for length in (5, 17, 300, 5000):
            # A short text has fewer points than that of some rows.
            fits = (point for point in (drawn(row, length, draw) for _ in range(60)) if satisfies(row, point) and point not in seen and not seen.add(point))
            yield from islice(fits, 12)
    DOMAINS[row["id"]] = domain
    return row


def promised(name, stream, laws, broken="", room="", **more):
    """A class of the first law set, asked Promise at any length. Its rows of Law keep their points."""
    points_of = dict(DOMAINS)
    made = []
    for first in promise(name, stream, laws, broken, cls="Promised", **more):
        row = far(first, room)
        if first["id"] in points_of:
            DOMAINS[first["id"]] = points_of[first["id"]]
        else:
            # Nothing was asked of this before.
            del DOMAINS[first["id"]], row["follows"], row["why"]
        made.append(row)
    return made


CASES["L1"]["checks"] += [
    *promised("L1.plain", "java.io.ByteArrayInputStream, for comparison", BYTES, "empties"),
    *promised("L1.letters", "java.io.CharArrayReader, for comparison", MARKS, unit="char[]"),
    *promised("L1.array", "UnsynchronizedByteArrayInputStream", BYTES),
    *promised("L1.buffered", "UnsynchronizedBufferedInputStream", "skips"),
    *promised("L1.bounded", "BoundedInputStream", BYTES, "empties", extra=MOST),
    *promised("L1.zeros", "NullInputStream", FOUR, "skips", HELD, size=True, end=0),
    *promised("L1.nulls", "NullReader", "skips empties", "skips", HELD, size=True, end=0)]
CASES["L2"]["checks"] += promised("L2.array", "FastByteArrayInputStream", BYTES)
CASES["L3"]["checks"] += [
    *promised("L3.reusable", "ReusableByteBufferInputStream", BYTES, "empties"), *promised("L3.pieces", "ByteBufferInputStream", SOME, extra=CUT),
    far(dict(row_of(CASES["L3"]["checks"], "L3.seekable-positions"), cls="Promised"))]
CASES["L4"]["checks"] += [
    *promised("L4.block", "FastByteArrayOutputStream.getInputStream()", SOME, "skips history", DOUBLED),
    far(dict(row_of(CASES["L4"]["checks"], "L4.block-skips-int"), cls="Promised"), DOUBLED)]
for case in ("L1", "L2", "L3", "L4"):
    CASES[case]["shared"] = ["Law", "Promise"]
for name, prefixes in FAR_ROWS.items():
    # A row that was narrowed to a limit the text does not reach is the far row of the one it was narrowed from.
    CASES[name]["checks"] += [far(row, ROOM.get(name, "")) for row in list(CASES[name]["checks"]) if row["id"].startswith(prefixes) and row["id"] != "U2.capped-slices-any"]


# Buffers of any size, over a source that goes as little ahead as the caller likes: call number i of a read of some or of a skip moves at most
# pace[i] units, and a skip may stay where it is. The first part asks the buffered streams of L1 and L2 again, whose buffers held two units. Most
# of its rows were tried on a build of the checker before they were frozen. The second part asks classes that nothing here had asked about: the
# JDK's pushback streams, the decoders of protobuf and Avro, Woodstox's reader of ISO 8859-1 and ANTLR's stream of characters. Its drivers, rows
# and predictions were written from the classes' bytecode and their documentation, and committed before a JVM or a checker was asked any of them.
# Each of its questions is asked twice, of short texts with a small buffer and of any text with a buffer of up to 8,192 units.
FEW = [(), (97,), (0, 255), (1, 2, 3), (1, 2, 3, 4)]
PACES = [(), (0,), (1,), (0, 0, 2), (2, 0, 1)]
SMALL += ("room <= 3", "room <= 40", "pace.length <= 3")
WIDE = "The text may have any length, the buffer any size up to 8,192, and the source goes as little ahead as it likes."
PIECES = [((91, 92), *x) for x in ((0, 1, 0), (0, 2, 1), (1, 1, 0), (1, 1, 1))]
HOW_FAR = (0, 1, 2, 3, 9, MAX, LONG)
INTS = (0, 1, 2, 3, 9, MAX)


def wide(first, room=""):
    """The successor of a row for any text and a buffer of any size, asked at the same time."""
    row = far(first, " && room <= 8192" + room)
    return dict(row, what=f"{first['what']} {WIDE}", why="The same for a text of any length and a buffer of up to 8,192 units.")


def roomy(name, stream, kind, params, also, points_of, prediction, what, *, unit="byte[]", law=None, sizes=(1, 2, 3), pace=True, only=None, room="", **more):
    """One question of a buffered class, of short texts and of any. `only` keeps one of the two. `points_of` gives the points behind text, buffer and
    pace for a text of k units and a buffer of r. `room` is what the class needs of a text to have room for it."""
    id = f"{name}-{kind}"
    lead = [[unit, "text"], [I, "room"], *([["char[]", "pace"]] if pace else [])]
    guard = f"text.length <= 4 && room >= {sizes[0]} && room <= {sizes[-1]}" + (" && pace.length <= 3" if pace else "")
    DOMAINS[id] = lambda: ((text, r, *((a,) if pace else ()), *rest) for text in FEW for r in sizes for a in (PACES if pace else [()]) for rest in points_of(len(text), r))
    method = name.split(".")[1] + "".join(part.capitalize() for part in kind.split("-"))
    first = q(id, method, [*lead, *([unit if type == "unit[]" else type, n] for type, n in params)], f"{guard} && {also}", U, prediction, what, cls="Streams", stream=stream,
              law=law or kind, **(ONE if "history" in kind or "woven" in kind else {}), **more)
    second = wide(first, room)
    if only == "far":
        # A bound on the text was never asked of this source.
        del DOMAINS[id], second["follows"], second["why"]
    return {None: [first, second], "far": [second]}[only]


# What is asked of each: its parameters, its guard and its points for a text of k units and a buffer of r.
SLICE = "off >= 0 && off <= into.length && len >= 1 && len <= into.length - off && cell >= 0 && cell < into.length"
OF_SOME = [["unit[]", "into"], [I, "off"], [I, "len"], [I, "cell"]]
STEPS = [[I, "steps"], [I, "script"]]
ROOMY = {
    "empties": ([[I, "p"]], "p >= 0", lambda k, r: ((p,) for p in range(k + 2))),
    "skips": ([[I, "p"], [J, "n"]], "p >= 0 && n >= 0", lambda k, r: product(range(k + 2), HOW_FAR)),
    "slices": ([[I, "p"], *OF_SOME], f"p >= 0 && {SLICE}", lambda k, r: ((p, *x) for p in range(k + 2) for x in PIECES)),
    "history": ([*STEPS, [J, "asked"]], "steps >= 0 && asked >= 0", lambda k, r: product((1, 5, 40), range(20), (0, 2, LONG))),
}


def streams(name, stream, laws, broken="", **more):
    """The laws of java.io for one class. A buffer that grows behind a mark has twice the length it had, which overflows from 2^30 on."""
    return [row for kind in laws.split() for row in roomy(name, stream, kind, *ROOMY[kind], R if kind in broken.split() else E, PROMISED[kind],
                                                          room=DOUBLED if kind == "history" else "", **more)]


def backs(k, r):
    """How many units are read, and how many of them go back into a buffer of r."""
    return ((p, b) for p in range(k + 1) for b in range(min(p, r) + 1))


BACK, GOES_BACK = [[I, "p"], [I, "k"]], "p >= 0 && p <= text.length && k >= 0 && k <= p && k <= room"


def pushbacks(name, stream, **more):
    """The laws of a stream that takes back the last k of p units, as they hold from there on."""
    then = " after p units were read and the last k of them put back."
    def ask(kind, params, also, points_of, what, **law):
        return roomy(name, stream, kind, [*BACK, *params], f"{GOES_BACK}{also}", points_of, E, what, library="JDK", **law, **more)
    return [
        *ask("empties", [[I, "q"]], " && q >= 0", lambda k, r: ((*b, q) for b in backs(k, r) for q in range(k + 2)), PROMISED["empties"][:-1] + "," + then),
        *ask("skips", [[I, "q"], [J, "n"]], " && q >= 0 && n >= 0", lambda k, r: ((*b, q, n) for b in backs(k, r) for q in range(3) for n in HOW_FAR), PROMISED["skips"][:-1] + "," + then),
        *ask("slices", [[I, "q"], *OF_SOME], f" && q >= 0 && {SLICE}", lambda k, r: ((*b, q, *x) for b in backs(k, r) for q in range(3) for x in PIECES), PROMISED["slices"][:-1] + "," + then),
        *ask("returns", [], "", backs, "What was put back in one piece is read again, and then everything up to the end.", law="put back"),
        *ask("returns-singly", [], "", backs, "What was put back unit by unit is read again, and then everything up to the end.", law="put back singly")]


ANSWERS = "After any reads a {} of n gives or passes exactly the next n units, or is refused where fewer are left."


def decoders(name, stream, steady_only, **more):
    """The laws of a decoder that promises to move exactly as far as it is asked to."""
    skips = ([[I, "p"], [I, "n"]], "p >= 0 && n >= 0", lambda k, r: product(range(k + 2), INTS))
    return [
        *roomy(name, stream, "skips", *skips, R, ANSWERS.format("skip"), law="exact skips", **more),
        *roomy(name, stream, "skips-steady", *skips, E, ANSWERS.format("skip") + " " + steady_only, law="exact skips, a source that moves", **more),
        *roomy(name, stream, "takes", [[I, "p"], [I, "n"], [I, "cell"]], "p >= 0 && n >= 0 && n <= 1000000 && cell >= 0",
               lambda k, r: product(range(k + 2), INTS[:-1], range(3)), E, ANSWERS.format("read"), law="exact reads", **more),
        *roomy(name, stream, "history", [*STEPS, [I, "asked"]], "steps >= 0 && asked >= 0", lambda k, r: product((1, 5, 40), range(20), (0, 1, 2, MAX)), E,
               "Any number of reads, of exact skips and of exact reads in any order, each of no more than is left, over a source that moves.", law="any exact history", **more)]


BUFFERED = "empties skips slices history"
CASES.update({
    "B1": built("L1", set="buffers", subject="org.apache.commons.io.input.UnsynchronizedBufferedInputStream", shared=["Paced", "Promise"], checks=[
        *streams("B1.jdk", "java.io.BufferedInputStream", BUFFERED, only="far", library="JDK"),
        *streams("B1.lines", "java.io.BufferedReader", BUFFERED, unit="char[]", only="far", library="JDK"),
        *streams("B1.bytes", "UnsynchronizedBufferedInputStream", BUFFERED, "history", only="far", library="Commons IO"),
        *streams("B1.chars", "UnsynchronizedBufferedReader", "empties skips slices", "skips", unit="char[]", only="far", library="Commons IO"),
        *streams("B1.ring", "CircularBufferInputStream", "empties skips", "skips", only="far", library="Commons IO"),
        *pushbacks("B1.pushed", "java.io.PushbackInputStream"),
        *pushbacks("B1.letters", "java.io.PushbackReader", unit="char[]"),
        *controls("B1")]),
    "B2": built("L2", set="buffers", subject="it.unimi.dsi.fastutil.io.FastBufferedInputStream", shared=["Paced", "Promise"], checks=[
        *streams("B2.fast", "FastBufferedInputStream", BUFFERED, only="far", library="fastutil"),
        *controls("B2")]),
    "B3": built("L4", set="buffers", subject="com.google.protobuf.CodedInputStream$StreamDecoder", shared=["Paced", "Promise", "Whole"], checks=[
        *decoders("B3.coded", "CodedInputStream", "The source's skip moves before the end, however little.", library="protobuf"),
        *roomy("B3.coded", "CodedInputStream", "limits", [[I, "p"], [I, "most"], [I, "q"]], "p >= 0 && most >= 0 && most < 2147483647 - text.length && q >= 0",
               lambda k, r: product(range(k + 2), (0, 1, 2, 9), range(k + 2)), E,
               "A limit behind p reads is an end for q reads, says how far it is, and goes away again.", law="limits", library="protobuf"),
        *streams("B3.latin", "ISOLatinReader", "empties skips history", library="Woodstox"),
        *roomy("B3.latin", "ISOLatinReader", "slices", [ROOMY["slices"][0][0], ["char[]", "into"], *OF_SOME[1:]], *ROOMY["slices"][1:], E, PROMISED["slices"], library="Woodstox"),
        *controls("B3")]),
    "B4": built("L3", set="buffers", subject="org.apache.avro.io.BinaryDecoder", shared=["Paced", "Promise", "Whole"], checks=[
        *decoders("B4.decoded", "BinaryDecoder", "The source's skip moves before the end, however little.", sizes=(32, 40), library="Avro"),
        *roomy("B4.decoded", "BinaryDecoder", "woven", STEPS, "steps >= 0", lambda k, r: product((1, 5, 40), range(40)), E,
               "Each byte is decoded or read from the stream that the decoder hands out, as the script says, and is the next one.", law="decoder and stream", sizes=(32, 40), library="Avro"),
        *[row for kind, (params, also, points_of) in ROOMY.items() for row in roomy(
            "B4.handed", "BinaryDecoder.inputStream()", kind, [[I, "d"], *params], f"d >= 0 && d <= text.length && {also}",
            lambda k, r, points_of=points_of: ((d, *x) for d in range(k + 1) for x in points_of(k, r)), R if kind in ("skips", "history") else E,
            PROMISED[kind][:-1] + ", in the stream that is handed out after d bytes were decoded.", sizes=(32, 40), library="Avro")],
        *controls("B4")]),
    "B5": built("I5", set="buffers", subject="org.antlr.v4.runtime.UnbufferedCharStream", shared=[], checks=[
        *[row for kind, params, also, points_of, prediction, what in (
            ("looks", [[I, "p"], [I, "k"]], "p >= 0 && p <= text.length && k >= 1 && k <= 1000000000", lambda k, r: product(range(k + 1), (1, 2, 3, 4, 5, 9)), E,
             "After p units the k-th from there is what the text has there, or the end, and to look at it moves nothing."),
            ("returns", [[I, "p"], [I, "q"], [I, "k"]], "p >= 0 && q >= 0 && p <= text.length && q <= text.length - p && k >= 1 && k <= 1000000000",
             lambda k, r: ((p, n, a) for p in range(k + 1) for n in range(k - p + 1) for a in (1, 2, 5)), E,
             "A mark after p units brings back what q more consumed and what was looked at behind them, up to the end."),
            ("seeks", [[I, "p"], [I, "to"]], "p >= 0 && p <= text.length && to >= p && to <= 1000000000", lambda k, r: ((p, to) for p in range(k + 1) for to in range(p, 7)), R,
             "After p units the stream is put at any place from there on, or at the end where the text does not reach so far."),
            ("seeks-seen", [[I, "p"], [I, "to"]], "p >= 0 && p <= text.length && to >= p && to <= 1000000000", lambda k, r: ((p, to) for p in range(k + 1) for to in range(p, 7)), E,
             "The same where what is at that place was looked at first."),
            ("history", [*STEPS, [I, "k"]], "steps >= 0 && k >= 1 && k <= 1000000000", lambda k, r: product((1, 5, 40), range(40), (1, 2, 5)), E,
             "Any number of units consumed, looks of k ahead, marks and ways back to them in any order, one mark at a time."))
          for row in roomy("B5.chars", "UnbufferedCharStream", kind, params, also, points_of, prediction, what, law={"seeks-seen": "seeks, seen first"}.get(kind, kind), pace=False, room=DOUBLED,
                           library="ANTLR")],
        *controls("B5")]),
})
# Asked again without the one thing that is predicted to break the law: a source that goes as far as it is asked to.
rows = CASES["B4"]["checks"]
for kind in ("skips", "history"):
    for tail in ("", "-far"):
        first = row_of(rows, f"B4.handed-{kind}{tail}")
        id = f"B4.handed-{kind}-prompt{tail}"
        DOMAINS[id] = lambda first=first: (x for x in DOMAINS[first["id"]]() if x[2] == ())
        rows.append(follows(first, id, "The same over a source that goes as far as it is asked to.", guard=f"{first['guard']} && pace.length == 0", prediction=dict(parent=U, fix=E),
                            what=first["what"].replace(", and the source goes as little ahead as it likes", "") + " The source goes as far as it is asked to.", law=first["law"].replace(kind, f"{kind}, a prompt source")))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sources(case):
    folder = HERE / "cases" / case
    found = [*folder.rglob("*.java"), HERE / "shared/Sweep.java", *(HERE / f"shared/{n}.java" for n in CASES[case]["shared"])]
    return {str(p.relative_to(HERE)): sha(p) for p in sorted(found)}


def freeze():
    cases = {}
    for name, case in CASES.items():
        receipt, = (ROOT / "verification/readiness/receipts").glob(case["readiness"] + "*.json")
        for row in case["checks"]:
            asked = points(row)
            assert len(set(asked)) == len(asked), "a repeated point in " + row["id"]
            row["points"] = len(asked)
            row["pointsSha256"] = hashlib.sha256("\n".join(map(line, asked)).encode()).hexdigest()
        cases[name] = dict(case, receipt=receipt.stem, revisions=json.loads(receipt.read_text())["operation"]["describes"]["revisions"], sources=sources(name))
    return dict(schema="stateful-io-registration/v1", brief="briefs/accepted/proof-03-stateful-io.md", options=OPTIONS, cases=cases)


if __name__ == "__main__":
    out = HERE / "registration.json"
    text = json.dumps(freeze(), indent=1, ensure_ascii=False) + "\n"
    if sys.argv[1:] == ["freeze"]:
        out.write_text(text)
    elif out.read_text() != text:
        sys.exit("registration.json does not match registry.py and the sources")
    rows = [r for c in CASES.values() for r in c["checks"]]
    print(len(CASES), "cases,", len(rows), "questions,", sum(r["points"] for r in rows), "JVM points a side")
