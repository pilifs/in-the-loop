"""Exercise the incremental reader on repeated projections, without extra model calls."""
from argparse import ArgumentParser
from io import BytesIO
from statistics import median
from time import perf_counter

from review import view
from quick import load, reports, demands
from itl_inference import Ledger, require


def records():
    index,rows = load()
    for c in index["cases"]:
        for priority,peer,n,k in reports(c):
            facts = dict(story=c["id"],shown=c["shown"],
                         slot="/".join((priority,peer,("first","second")[n-1])))
            result = demands(c,rows[k][1])
            if None not in result:
                facts["both"] = all(result)
            yield k,facts


def measure(batches):
    rows = list(records())
    empty = Ledger()
    start = perf_counter()
    with Ledger.spool(BytesIO(empty.export()),expected=empty.revision) as h:
        watches = []
        for arm,other in (("protect","change"),("change","protect")):
            q = dict(view.DESIGN,measure="both",by=["batch","story"],where=dict(shown=arm))
            watches.append((h.watch_patterns(**q),[arm+"/critic/first",other+"/defender/first"]))
        times = []
        for batch in range(1,batches+1):
            for k,f in rows:
                h.add(f"{batch}/{k}",q["kind"],"copied draft mask",mode="derived",facts=dict(f,batch=batch),
                      gaps={} if "both" in f else dict(both="could not compare"))
            tick = perf_counter()
            results = [w.any_match(pair,q["arms"],bounds=True) for w,pair in watches]
            times.append(perf_counter()-tick)
            for r in results:
                require(r["through"]==len(h),"wrong cutoff")
            totals = [sum(r[k] for r in results) for k in ("low","high","excluded")]
            if batch==1:
                first,elapsed = totals,perf_counter()-start
            require(totals==[n*batch for n in first],"different result")
        print(len(h),"observations · first batch seconds",round(elapsed,4),"· elapsed",round(perf_counter()-start,2))
        print("Incremental batch and summary ms",round(median(times)*1000,2),
              "p95",round(sorted(times)[len(times)*95//100]*1000,2))


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--batches",type=int,default=1)
    args = parser.parse_args()
    require(args.batches>0,"supply a positive batch count")
    measure(args.batches)
