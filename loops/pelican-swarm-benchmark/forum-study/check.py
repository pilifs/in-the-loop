"""Check dispatch boundaries and count patterns as observations arrive."""
from argparse import ArgumentParser
from collections import Counter
import gc
from statistics import median
from time import perf_counter

from review import load, QUESTION
from itl_inference import Ledger, encode, pin, require


def routes(h,data,binary):
    queries,expected,align = [],[],[]
    for i,c in enumerate(data["cases"]):
        if "forum" not in c:
            continue
        for arm in ("hold","open"):
            for s in c["order"]:
                shown = arm=="open" or s==c["lead"]
                handoff = f"post/{arm}press1-{i}"
                target = f"prompt/{arm}draft3-{i}"
                queries.append((f"post/{s}0-{i}",handoff,target))
                expected.append((shown,shown))
                # An incomplete rereading cannot be in any new crew input.
                if f"{s}1-{i}" in data["events"]:
                    queries.append((f"post/{s}1-{i}",handoff,target))
                    expected.append((False,False))
        for a,b in (("first","repeat"),("reverse","again"),("first","reverse")):
            align.append((f"prompt/forum{a}-{i}",f"prompt/forum{b}-{i}"))
        for k,v in c["forum"]["ballots"].items():
            queries.append(("post/"+v["id"],f"post/forumgrill-{i}",f"prompt/forumruling-{i}"))
            expected.append((k=="shortlist",k=="shortlist"))
    start = perf_counter()
    with h.native(binary) as index:
        index.bypass(queries[:1])
        print("First query including index (ms)",round(1000*(perf_counter()-start),2))
        start = perf_counter()
        rows = index.bypass(queries,exclude_labels=["dispatch control"])["comparisons"]
        require([(r["through"],r["bypass"]) for r in rows]==expected,"incorrect disclosure path")
        print("Paths through and around",dict(Counter(expected)),"ms",round(1000*(perf_counter()-start),2))
        start = perf_counter()
        rows = index.align(align)["comparisons"]
        for j,row in enumerate(rows):
            a,b = [h[k]["links"] for k in row["targets"]]
            require(row["alignment"]["positions"]==([1,0] if j%3==2 else [0,1]), "unexpected alignment")
            require([v[1] for v in a]==[v[1] for v in (b[::-1] if j%3==2 else b)],
                    "different candidate order")
        print("Alignments",len(rows),"ms",round(1000*(perf_counter()-start),2))
        print("Repeat then reverse",rows[0],rows[2])


def measure(rows,scale):
    h = Ledger()
    watch = h.watch_patterns(**QUESTION)
    times = []
    for j,(k,f,g) in enumerate(rows):
        start = perf_counter()
        h.add(k,"forum","projection",facts=f,gaps=g)
        result = watch.agreements()
        times.append((perf_counter()-start)*1e6)
        if j==2:
            earlier = result
            digest = pin(encode(result))
    require(result==h.watch_patterns(**QUESTION).agreements() and earlier["cases"]["unresolved"]==1
            and digest==pin(encode(earlier)),"late ballot mismatch")
    print("Append and count (µs)",round(median(times),2),"median",round(sorted(times)[len(times)*95//100],2),"p95")
    if not scale:
        return
    times,totals = [],Counter()
    start = perf_counter()
    for _ in range(25):
        h = Ledger()
        w = h.watch_patterns(**QUESTION)
        for batch in range(100):
            for k,f,g in rows:
                h.add(f"{batch}/{k}","forum",k,facts=dict(f,story=f"{batch}/{f['story']}"),gaps=g)
            tick = perf_counter()
            live = w.agreements()
            times.append(perf_counter()-tick)
        require(live==h.watch_patterns(**QUESTION).agreements(),"different grouped counts or examples")
        totals.update(live["cases"])
    print("Replicated ballots",len(rows)*2500,"across 25 complete-case shards",dict(totals),
          "seconds including cold verification",round(perf_counter()-start,2),
          "median update per batch (ms)",round(median(times)*1000,2))


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--binary")
    parser.add_argument("--scale",action="store_true")
    args = parser.parse_args()
    h,data = load()
    if args.binary:
        routes(h,data,args.binary)
    rows = [(r["id"],r["facts"],r["gaps"]) for r in h.rows() if r["kind"]=="forum"]
    del h,data
    gc.collect()
    measure(rows,args.scale)
