"""Did the information reach the author anywhere except through the memo?"""
from collections import Counter
from pathlib import Path
import sys
from time import perf_counter

from review import load, QUESTION
from itl_inference import Ledger, encode, pin, require


def demands(data):
    for i,c in enumerate(data["cases"]):
        for r in c["rounds"]:
            end = f"{r['n']}-{i}"
            for part in ("objectboard","stand"):
                for arm in ("brief","echo","file"):
                    yield ("post/"+part+end,"post/digest"+end,"prompt/"+arm+end)


def verify(h,data,binary):
    triples = list(demands(data))
    tick = perf_counter()
    with h.native(binary) as index:
        index.bypass(triples[:1])
        print("Index and first comparison (ms)",round(1000*(perf_counter()-tick),3))
        tick = perf_counter()
        result = index.bypass(triples)
        elapsed = 1000*(perf_counter()-tick)
        counts = Counter()
        for (s,m,t),r in zip(triples,result["comparisons"],strict=True):
            side = t.startswith("prompt/file")
            require(r["through"] and r["bypass"]==side, "missing or unexpected route")
            require(side==(s in [x[1] for x in h[t]["links"]]), "check prepared fields")
            counts[r["through"],r["bypass"]] += 1
        print(len(triples),"routes through memo and outside it",dict(counts),"ms",round(elapsed,3))
        # A result computed by comparing an edit with the original defense
        # can have an outside path that the author never got.
        s,m,t = triples[3]
        print("Same defense, memo and targets")
        for row in index.bypass([(s,m,t),(s,m,t.removeprefix("prompt/")),triples[5]])["comparisons"]:
            print(row)


def incremental(h):
    journal = Ledger()
    watch = journal.watch_patterns(**QUESTION)
    last = max(i for i,r in enumerate(h.rows()) if r["kind"]=="retention")
    for n,r in enumerate(h.rows()):
        if n==last:
            before = watch.answer()
            snapshot = pin(encode(before))
            require(before==journal.patterns(**QUESTION),"prior replay differs")
            start = perf_counter()
        journal.add(**r)
        if r["kind"]=="retention":
            state = watch.directions()
        if n==last:
            print("Add",r["id"],"and recount (µs)",round(1e6*(perf_counter()-start),2))
            print("Before",before["revision"],"unresolved",len(before["unresolved"]))
            print("After",state["revision"],state["cases"])
    require(watch.answer()==h.patterns(**QUESTION) and pin(encode(before))==snapshot,"replay differs")


def pool(binary):
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"java-formal-verification"))
    import pool_status
    h = pool_status.inventory(pool_status.RECEIPTS.read_bytes(),pool_status.PIN)
    calls = [r["facts"] for r in h.rows() if r["kind"]=="attempt" and r["facts"].get("stage")=="decide"]
    triples = [("plan-"+f["primary"][-1],"status/"+f["item"],f["id"]) for f in calls]
    with h.native(binary) as index:
        for held in ([],sorted({f["item"] for f in calls})):
            print("Pool held",held)
            result = index.bypass(triples,hold=held)
            print(Counter((f["route"],f["attached"],b["through"],b["bypass"])
                          for f,b in zip(calls,result["comparisons"],strict=True)))
            for r in result["comparisons"]:
                via = index.via(r["target"],r["handoff"],hold=held)
                require(r["through"]==(r["source"] in via["toward_handoff"]) and
                        r["bypass"]==(r["source"] in via["toward_target"]), "different route")


if __name__=="__main__":
    binary = sys.argv[1] if len(sys.argv)>1 else "itl"
    ledger,data = load()
    verify(ledger,data,binary)
    incremental(ledger)
    pool(binary)
