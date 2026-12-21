"""Recheck what the report reached, what arrived late and what was missing in Pool."""
from collections import Counter
from pathlib import Path
import sys
from time import perf_counter

from review import load
from itl_inference import Ledger, encode, pin, require


def routes(h, data, binary):
    # Message data and dispatch both count as dependencies. For a report
    # used only in a prompt there must be no edge to its controls.
    expected = {}
    for k,e in data["events"].items():
        if e.get("feedback"):
            expected.setdefault("test/"+e["feedback"],set()).add("post/"+k)
        if e["stage"] in ("attack5","advance"):
            for vote in e["controls"]:
                if data["events"][vote]["stage"] == "appeal":
                    expected["test/"+data["events"][vote]["feedback"]].add("post/"+k)
    first = perf_counter()
    with h.native(binary) as index:
        bases = ["test/"+c["base"] for c in data["cases"]]
        sample = index.consumers(bases[:1])
        print("Index and first answer (ms)",round((perf_counter()-first)*1000,3))
        start = perf_counter()
        ans = index.consumers(expected)
        elapsed = 1000*(perf_counter()-start)
        observed = ans["consumers"]
        require({k:set(v) for k,v in observed.items()} == expected,"different uses for a report")
        for i,k in enumerate(bases):
            require(observed[k] == [f"post/report-{i}"], "report leaked to another edit")
        print("Checked",len(observed),"reports, first consumers",dict(sorted(Counter(map(len,observed.values())).items())),
              "ms",round(elapsed,3))
        edits = [f"test/{c['chosen']}" for c in data["cases"][:3]]
        print("Three edits",*edits,"first stops",index.plan(edits)["stops"])
        print("Holding first election",index.consumers(edits,hold=[next(k for k in observed[edits[0]]
              if k.startswith("post/advance-"))])["stops"])
        require(index.consumers(bases[:1]) == sample,"first answer changed")


def incremental(h):
    # Append in observation order. The final Report is a real, later arrival.
    question = dict(kind="revision", by=["story"], arm="stage", arms=["quiet","twin","report"],measure="passed")
    fresh = Ledger()
    watcher = fresh.watch_patterns(**question)
    last = max(n for n,r in enumerate(h.rows()) if r["kind"] == "revision" and r["facts"]["stage"]=="report")
    for n,r in enumerate(h.rows()):
        if n == last:
            before = watcher.answer()
            snapshot = pin(encode(before))
            require(fresh.patterns(**question)==before,"earlier answer changed")
            tick = perf_counter()
        fresh.add(**r)
        if r["kind"]=="revision":
            counts = watcher.directions()
        if n == last:
            print("Final Report added and counted (µs)", round((perf_counter()-tick)*1e6,2))
            print(r["id"],"before",before["revision"],len(before["unresolved"]),"unresolved")
            print("After",counts["revision"],counts["cases"])
    require(watcher.answer()==h.patterns(**question) and snapshot==pin(encode(before)),
            "incremental and full answers differ")


def pool(binary):
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"java-formal-verification"))
    import pool_status
    h = pool_status.inventory(pool_status.RECEIPTS.read_bytes(),pool_status.PIN)
    lookups = [r["facts"]["lookup"] for r in h.rows() if r["kind"]=="lookup"]
    with h.native(binary) as index:
        q = index.consumers(lookups+["choice/"+k for k in lookups])
    print("Pool",h.revision)
    for k in ("0-5-ask","2-4-ask","choice/0-5-ask","choice/2-4-ask"):
        print(k,[(e,q["stops"][e]) for e in q["consumers"][k]])
    print("First stops per lookup",dict(Counter(tuple(q["stops"][s] for s in q["consumers"][k]) for k in lookups)))


if __name__=="__main__":
    binary = sys.argv[1] if len(sys.argv)>1 else "itl"
    ledger, data = load()
    routes(ledger,data,binary)
    incremental(ledger)
    pool(binary)
