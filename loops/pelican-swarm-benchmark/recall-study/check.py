"""Check packet delivery to prepared inputs, blind spots and incremental counts offline."""
import argparse
from collections import Counter
import gc
from statistics import median
from time import perf_counter

from review import load, QUESTION
from itl_inference import Ledger, encode, pin, require


def routes(h,data,binary):
    paths,expected,align,offsets = [],[],[],[]
    for i,c in enumerate(data["cases"]):
        if "recall" not in c:
            continue
        for arm,b in c["recall"]["branches"].items():
            for votes in b["votes"].values():
                short = "prompt/"+votes["short"]
                for view,k in votes.items():
                    # On Hold, a review absent from the first debate may have
                    # reached a later request through a direct archive lookup.
                    for slot in c["order"][1:]:
                        source = f"post/{slot}0-{i}"
                        target = "prompt/"+k
                        paths.append((source,"post/"+b["base"],target))
                        expected.append((arm=="open", arm=="open" or
                                         (view=="linked" and b["request"]=="READERS")))
                    if view!="short":
                        align.append((short,"prompt/"+k))
                        offsets.append(0 if view=="echo" else len(b["opened"]))
                if b["rounds"]:
                    for view,k in votes.items():
                        paths.append(("post/"+k,f"post/{arm}object1-{i}","prompt/"+b["rounds"][0]["edit"]))
                        expected.append((view=="linked",view=="linked"))
    start = perf_counter()
    with h.native(binary) as index:
        index.bypass(paths[:1])
        print("First route including index (ms)",round(1000*(perf_counter()-start),2))
        start = perf_counter()
        results = index.bypass(paths,exclude_labels=["dispatch control"])["comparisons"]
        print("Routes (ms)",round(1000*(perf_counter()-start),2),len(paths),dict(Counter(expected)))
        for r,pair in zip(results,expected,strict=True):
            require((r["through"],r["bypass"])==pair,f"unexpected route {r}")
        start = perf_counter()
        rows = index.align(align)["comparisons"]
        print("Ordered inputs (ms)",round(1000*(perf_counter()-start),2),len(rows),dict(Counter(offsets)))
        for r,offset in zip(rows,offsets,strict=True):
            a = r["alignment"]
            require(a["positions"]==list(range(offset,offset+10)) and a["added"]==list(range(offset)),
                    "unexpected packet or reordered input")


def add(h,r,idx=None):
    key,f,g = r
    if idx is not None:
        key = f"{idx}/{key}"
        f = dict(f,story=f"{idx}/{f['story']}")
    h.add(key,"recall-decision","projection",facts=f,gaps=g)


def measure(rows,scale):
    h = Ledger()
    watch = h.watch_patterns(**QUESTION)
    times = []
    for j,r in enumerate(rows):
        start = perf_counter()
        add(h,r)
        current = watch.coverage()
        times.append((perf_counter()-start)*1e6)
        if j==1:
            earlier = current
            digest = pin(encode(earlier))
    require(current==h.watch_patterns(**QUESTION).coverage() and earlier["coverage"][0]["pattern"][-1]=="absent"
            and digest==pin(encode(earlier)),"late result differs")
    print("Append and update (µs)",round(median(times),2),"median",round(sorted(times)[len(times)*95//100],2),"p95")
    if not scale:
        return
    times,totals = [],Counter()
    start = perf_counter()
    for _ in range(24):
        h = Ledger()
        watch = h.watch_patterns(**QUESTION)
        for batch in range(35):
            for r in rows:
                add(h,r,batch)
            tick = perf_counter()
            live = watch.coverage()
            times.append(perf_counter()-tick)
        require(live==h.watch_patterns(**QUESTION).coverage(),"different grouped counts or examples")
        totals.update(live["cases"])
    print("Replicated observations",len(rows)*24*35,"across 24 complete-case shards",dict(totals),
          "seconds including cold verification",round(perf_counter()-start,2),
          "median update per batch (ms)",round(median(times)*1000,2))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary")
    parser.add_argument("--scale",action="store_true")
    args = parser.parse_args()
    h,data = load()
    if args.binary:
        routes(h,data,args.binary)
    rows = [(r["id"],r["facts"],r["gaps"]) for r in h.rows() if r["kind"]=="recall-decision"]
    del h,data
    gc.collect()
    measure(rows,args.scale)
