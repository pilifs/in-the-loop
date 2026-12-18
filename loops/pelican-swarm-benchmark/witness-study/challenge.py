"""Can the missing answers reverse the comparison? Recompute from public receipts."""
from argparse import ArgumentParser
from collections import Counter
from io import BytesIO
from pathlib import Path
from statistics import median
import sys
from time import perf_counter

from quick import load

LOOPS = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(LOOPS.parent / "engine/python"), str(LOOPS / "java-formal-verification")]
from itl_inference import Ledger, decode, require
import pool_status

PAIR = dict(kind="witness-report", by=["story", "peer", "copy"], arm="timing",
            left="late", right="early", measure="swap", where=dict(step="initial", split=True))


def describe(label, result):
    c = result["complete"]
    print(label, "·", c["cases"], "complete pairs · left", c["left"], "right", c["right"],
          "· net", c["net"], "· unresolved pairs", result["cases"]["unresolved"],
          "· possible net", result["low"], "to", result["high"])
    return c["cases"], c["net"], result["low"], result["high"]


def pool():
    raw = pool_status.RECEIPTS.read_bytes()
    h = pool_status.inventory(raw, pool_status.PIN)
    print("Commons Pool", h.revision)
    menu = h.watch_pairs(kind="lookup", by=["item", "model", "order"], arm="view",
                         left="plain", right="domain", measure="route")
    parent = h.watch_pairs(kind="reading", by=["lookup"], arm="arm",
                           left="selected", right="status", measure="parent")
    require(describe("Replay requests, plain → domain", menu.bounds("replay")) == (10, 6, 0, 14),
            "different menu comparison")
    require(describe("Open recommendations, selected → status", parent.bounds("open")) == (22, 2, -12, 16),
            "different parent comparison")
    lines = {decode(line)["id"]: j for j, line in enumerate(raw.splitlines()[1:], 2)}
    for case, changed in (("0-3", "seen"), ("2-4", "parent")):
        a, b = (case + "-" + s for s in ("selected", "repeat"))
        x, y = h[a]["facts"], h[b]["facts"]
        require(x["prepared"] == y["prepared"] and h[a]["links"] == h[b]["links"] and
                {k for k in ("seen", "parent") if x[k] != y[k]} == {changed}, "different control")
        print(x["item"], "· same prepared inputs · pool-status.jsonl",
              lines[a], a, x["answer"], "→", lines[b], b, y["answer"])


def reports(index, rows):
    """Rebuild ballot membership by slot, independently of the full study reader."""
    for c in index["cases"]:
        story = c["id"]
        codes = [code for _, code in c["votes"]]
        require(set(codes) <= {"1", "2"}, "forecast needs all eight original votes")
        truth = "".join("B" if v == b else "F" for v, b in zip(codes, "11221122", strict=True))
        swapped = "".join(truth[i ^ 1] for i in range(8))
        if story == "story-0221":
            print(story, "· duet.csv lines", *(line for line, _ in c["votes"]),
                  "· actual", truth, "· exchange adjacent replies", swapped)
        for peer in ("critic", "defender"):
            for j, copy in enumerate(("first", "second"), 1):
                for timing in ("late", "early"):
                    key = f"witnessaudit{timing}{peer}{j}-{int(story[-4:])-1}"
                    line, row = rows[key]
                    code = row["code"]
                    facts = dict(story=story, peer=peer, copy=copy, timing=timing, step="initial",
                                 split=truth != swapped, unanimous=len(set(truth)) == 1)
                    if code != "?":
                        require(len(code) == 8 and set(code) <= {"B", "F"}, "invalid report")
                        facts.update(exact=truth == code, swap=truth != code and truth.count("B") == code.count("B"))
                    yield key, line, facts


def investigate(records):
    h = Ledger()
    totals = Counter()
    for key, line, f in records:
        gaps = {} if "swap" in f else dict(exact="unclear reply", swap="unclear reply")
        h.add("witness/report/" + key, PAIR["kind"], f"witness.csv:{line}", facts=f, gaps=gaps, mode="derived")
        label = "unclear" if gaps else "exact" if f["exact"] else "swap" if f["swap"] else "wrong total"
        totals[f["split"], f["timing"], f["copy"], label] += 1
        require(not (label == "swap" and f["unanimous"]), "impossible substitution")
    unanimous = {f["story"] for _, _, f in records if f["unanimous"]}
    require(len(unanimous) == 5 and len(h) == 432, "different initial panels")
    print("Witness initial reports · Late → Early · unanimous", *sorted(unanimous))
    for split, pairs in ((True, 120), (False, 96)):
        print("A repeated vote changed" if split else "All repeated votes agreed")
        for timing in ("late", "early"):
            for copy in ("first", "second"):
                print(timing, copy, {k: totals[split, timing, copy, k]
                                     for k in ("exact", "swap", "wrong total", "unclear")})
        q = dict(PAIR, where=dict(step="initial", split=split))
        result = h.watch_pairs(**q).bounds(True)
        require(sum(result["cases"].values()) == pairs and not result["unknown"], "different forecast roster")
        describe("Correct total with wrong ballots", result)
        describe("Exact ballots", h.watch_pairs(**dict(q, measure="exact")).bounds(True))
        if split:
            print("Forecast", "supported" if result["low"] > 0 else "defeated" if result["high"] <= 0 else "open")
            for cell in result["cells"]:
                if "gap" in (cell["left"], cell["right"]):
                    print(" ", cell)


def scale(records, batches):
    """Repeat the fixed evidence with distinct batch keys. No new model judgments."""
    start = perf_counter()
    empty = Ledger()
    with Ledger.spool(BytesIO(empty.export()), expected=empty.revision) as h:
        watch = h.watch_pairs(**dict(PAIR, by=["batch", *PAIR["by"]]))
        times = []
        for batch in range(batches):
            for key, _, facts in records:
                gaps = {} if "swap" in facts else dict(swap="unclear reply")
                h.add(f"{batch}/{key}", PAIR["kind"], "repeated panel", mode="derived",
                      facts=dict(facts, batch=batch), gaps=gaps)
            tick = perf_counter()
            result = watch.bounds(True)
            times.append(perf_counter() - tick)
            if not batch:
                first = result
                elapsed = perf_counter() - start
            for field in ("cases", "complete"):
                require(result[field] == {k: v*(batch+1) for k, v in first[field].items()}, "different counts")
            for field in ("low", "high"):
                require(result[field] == first[field]*(batch+1), "different bounds")
        require(first["through"] == len(records), "first snapshot changed")
        print(len(h), "replayed observations ·", result["complete"], "· revision", h.revision)
        print("First batch including writes (ms)", round(elapsed*1000, 2),
              "· median bounds update per batch (ms)", round(median(times)*1000, 2),
              "· total including writes (s)", round(perf_counter()-start, 3))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--repeat", type=int, help="also measure this many copies of the 432 reports")
    args = parser.parse_args()
    if args.repeat is not None and args.repeat < 1:
        parser.error("expected a positive repetition count")
    pool()
    evidence = list(reports(*load()))
    investigate(evidence)
    if args.repeat:
        scale(evidence, args.repeat)
