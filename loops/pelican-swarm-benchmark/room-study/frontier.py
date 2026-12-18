"""Check the client, reviewer and dispatch boundaries on two different applications."""
import argparse
from collections import Counter
from pathlib import Path
import sys
from time import perf_counter

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
sys.path.insert(0,str(HERE.parents[1]/"java-formal-verification"))
import pool_status
import room_review
from itl_inference import Ledger, encode, pin, require


def java(binary):
    h = pool_status.inventory(pool_status.RECEIPTS.read_bytes(),pool_status.PIN)
    slots = [row["id"] for row in h.rows() if row["kind"]=="reading"]
    result_ids = [row["id"] for row in h.rows()]
    plans = {"plan-1","plan-2"}
    with h.native(binary) as index:
        result = index.frontier(slots)
        empty = [k for k in slots if result["stops"].get(k)=="gap"]
        jobs = [k.split("/",1)[1] for k in slots if k not in empty]
        observed = index.frontier(jobs)["inputs"]
        fixed = index.frontier(jobs,hold=[k for k in result_ids if k.startswith("status/")])["inputs"]
    print("Pool",h.revision,len(jobs),"readings",len(empty),"gaps")
    counts = Counter()
    for k in jobs:
        require(k in result["inputs"]["reading/"+k], "reading omitted its actual decision")
        if not k.endswith("-status"):
            continue
        first = k.removesuffix("status")
        selected = observed[first+"selected"]
        require(selected==observed[first+"repeat"],"repeat boundaries differ")
        if plans.intersection(selected):
            counts["already"] += 1
        elif plans.intersection(observed[k]):
            counts["new"] += 1
            print(first+"ask","→",*(h["reading/"+first+a]["facts"]["parent"]
                                      for a in ("selected","repeat","status")))
            if not plans.intersection(fixed[k]):
                counts["via status projection"] += 1
        else:
            counts["other"] += 1
    print("Registration on the frontier",dict(counts))


def check(h,data,binary):
    events = data["events"]
    keys = ["prompt/"+k for k in events]
    with h.native(binary) as index:
        first = perf_counter()
        initial = index.frontier([keys[0]])
        print("Build and first answer (ms)",round(1000*(perf_counter()-first),3))
        tick = perf_counter()
        all_inputs = index.frontier(keys)["inputs"]
        print("Prompt queries",len(keys),"elapsed (ms)",round(1000*(perf_counter()-tick),3))
        require(all_inputs[keys[0]]==initial["inputs"][keys[0]],"first answer changed")
        for k,e in events.items():
            prompt = "prompt/"+k
            expected = {"post/"+s for s in e["parents"]}
            require(set(all_inputs[prompt])==expected,"prompt sources differ")
        short = [k for k,e in events.items() if e["stage"]=="short"]
        analysis = index.frontier(short)["inputs"]
        returning = []
        for key in short:
            _, i = key.split("-")
            objection = "post/object1-"+i
            require(objection in analysis[key] and objection in all_inputs["prompt/full-"+i] and
                    objection not in all_inputs["prompt/"+key],"earlier objection route differs")
            if events[key]["check"]["returned"]:
                returning.append(key)
        print("Earlier pairs reappeared without direct objection",len(returning),returning[:5])
        # Changing an objection crosses a model boundary. A policy replay
        # can reuse observed answers only as long as their inputs stay fixed.
        changed = ["post/"+s+"-0" for s in ("object1","reply1","edit1")]
        plan = index.plan(changed)
        print("Three edits",changed,"first stops",plan["stops"])


def update(h):
    q = dict(kind="manuscript",by=["story"],arm="stage",left="full",right="short",measure="passed")
    growing = Ledger()
    view = growing.watch_pairs(**q)
    last = max(i for i,row in enumerate(h.rows()) if row["kind"]=="manuscript" and row["facts"]["stage"]=="short")
    for i,row in enumerate(h.rows()):
        if i==last:
            before = view.answer()
            saved = pin(encode(before))
            require(before==growing.pairs(**q),"earlier snapshot differs")
            tick = perf_counter()
        growing.add(**row)
        if i==last:
            report = view.directions()
            print("Late row and update (us)",round((perf_counter()-tick)*1e6,2),report["cases"])
        elif row["kind"]=="manuscript":
            view.directions()
    require(view.answer()==h.pairs(**q) and pin(encode(before))==saved,"incremental answer differs")
    print("Before",before["revision"],"unresolved",len(before["unresolved"]),"after",h.revision)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", default="itl")
    parser.add_argument("--java-only",action="store_true")
    args = parser.parse_args()
    java(args.binary)
    if not args.java_only:
        from review import load
        graph,book = load()
        check(graph,book,args.binary)
        update(graph)
