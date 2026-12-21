"""Which routes disappear if we omit dispatch decisions?"""
import argparse
from collections import Counter
from pathlib import Path
import sys
from time import perf_counter

from review import load, QUESTION
from itl_inference import Ledger, encode, pin, require


def probes(data):
    for i,c in enumerate(data["cases"]):
        for r in c["rounds"]:
            end = f"{r['n']}-{i}"
            memo = "post/letter"+end
            # Link depends on the request for dispatch. No edit gets the
            # lookup answer in its initial prompt. All three get the memo.
            yield (memo,"post/lookup"+end,"post/link"+end), (True,True), (False,True)
            for arm in ("memo","link","push"):
                direct = arm=="push" or (arm=="link" and r["request"]=="OPEN")
                yield ("post/raise"+end,memo,"prompt/"+arm+end), (True,direct), (True,direct)


def check(h,data,binary):
    triples,full,filtered = zip(*probes(data))
    start = perf_counter()
    with h.native(binary) as index:
        index.bypass(triples[:1])
        print("Index and first result (ms)",round(1000*(perf_counter()-start),3))
        for labels,expected in (([],full),(["dispatch control"],filtered)):
            start = perf_counter()
            result = index.bypass(triples,exclude_labels=labels)
            elapsed = 1000*(perf_counter()-start)
            rows = result["comparisons"]
            require(not result.get("unmatched_labels"),"unknown exclusion")
            actual = tuple((r["through"],r["bypass"]) for r in rows)
            require(actual==expected,"route differs from schedule")
            print("Excluded",labels,"paths via and around",dict(Counter(actual)),"ms",round(elapsed,3))
            print("Example",rows[0])


def incremental(h):
    journal = Ledger()
    watch = journal.watch_patterns(**QUESTION)
    last = max(i for i,r in enumerate(h.rows()) if r["kind"]=="hearing")
    for n,r in enumerate(h.rows()):
        if n==last:
            before = watch.answer()
            snapshot = pin(encode(before))
            require(before==journal.patterns(**QUESTION),"prior replay differs")
            start = perf_counter()
        journal.add(**r)
        if r["kind"]=="hearing":
            state = watch.directions()
        if n==last:
            print("Add",r["id"],"and recount (µs)",round(1e6*(perf_counter()-start),2))
            print("Before",before["revision"],"unresolved",len(before["unresolved"]))
            print("After",state["revision"],state["cases"])
            require(watch.answer()==journal.patterns(**QUESTION),"incremental answer differs")
    require(watch.answer()==h.patterns(**QUESTION) and pin(encode(before))==snapshot,"replay differs")


def pool(binary):
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"java-formal-verification"))
    import pool_status
    h = pool_status.inventory(pool_status.RECEIPTS.read_bytes(),pool_status.PIN)
    calls = [r["facts"] for r in h.rows() if r["kind"]=="attempt" and r["facts"].get("stage")=="decide"]
    triples = [("plan-"+f["primary"][-1],"status/"+f["item"],f["id"]) for f in calls]
    with h.native(binary) as index:
        labels = ["registration underlying the trial rule","source field"]
        for n in range(3):
            result = index.bypass(triples,exclude_labels=labels[:n])
            print("Pool excluded",labels[:n],Counter((r["through"],r["bypass"]) for r in result["comparisons"]))
            for r in result["comparisons"]:
                via = index.via(r["target"],r["handoff"],exclude_labels=labels[:n])
                require(r["through"]==(r["source"] in via["toward_handoff"]) and
                        r["bypass"]==(r["source"] in via["toward_target"]), "different route")
                if r["target"]=="0-1-status":
                    print("First hop toward status",via["toward_handoff"].get(r["source"]))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary",nargs="?",default="itl")
    args = parser.parse_args()
    ledger,data = load()
    check(ledger,data,args.binary)
    incremental(ledger)
    pool(args.binary)
