"""Exercise the file-backed watch with copies of observed ballot choices."""
from argparse import ArgumentParser
from io import BytesIO
from statistics import median
from time import perf_counter

from quick import load, timeline
from ballots import EARLY, LATE, Ledger, query
from itl_inference import require


def records():
    index,rows = load()
    for c in index["cases"]:
        t = timeline(c,rows)
        for when,keys in t["reads"].items():
            for j,k in enumerate(keys,1):
                f = dict(story=c["id"],slot=f"{when}/{j}")
                v = t["endpoint"][when][j-1]
                if v is not None:
                    f["endpoint"] = v
                yield k,f


def measure(batches):
    rows = list(records())
    empty = Ledger()
    start = perf_counter()
    with Ledger.spool(BytesIO(empty.export()),expected=empty.revision) as h:
        q = dict(query({}),by=["batch","story"])
        w = h.watch_patterns(**q)
        times = []
        for batch in range(1,batches+1):
            for k,f in rows:
                h.add(f"{batch}/{k}",q["kind"],"copied ballot",mode="derived",facts=dict(f,batch=batch),
                      gaps={} if "endpoint" in f else dict(endpoint="unavailable"))
            tick = perf_counter()
            r = w.threshold_match(EARLY,LATE,minimum=3,bounds=True)
            times.append(perf_counter()-tick)
            totals = [r["low"],r["high"],*(v for pair in r["matches"].values() for v in pair.values())]
            if batch==1:
                first,elapsed = totals,perf_counter()-start
            require(r["through"]==len(h) and totals==[n*batch for n in first],"different result")
        print(len(h),"observations · first batch seconds",round(elapsed,4),"· elapsed",round(perf_counter()-start,2))
        print("Incremental batch and summary ms",round(median(times)*1000,2),
              "p95",round(sorted(times)[len(times)*95//100]*1000,2))
        for n in range(1,5):
            tick = perf_counter()
            r = w.threshold_match(EARLY,LATE,minimum=n,bounds=True)
            print("Recount minimum",n,"· ms",round((perf_counter()-tick)*1000,3),r["matches"])


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--batches",type=int,default=1)
    args = parser.parse_args()
    require(args.batches>0,"supply a positive batch count")
    measure(args.batches)
