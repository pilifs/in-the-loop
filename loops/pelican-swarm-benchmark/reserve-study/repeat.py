"""Apply the incremental comparison to copies of the same verified draft selections."""
from argparse import ArgumentParser
from io import BytesIO
from statistics import median
from time import perf_counter

from review import view
from quick import load, timeline, match
from itl_inference import Ledger, require


def records():
    index,rows = load()
    for c in index["cases"]:
        b = timeline(c,rows)["branches"]
        for slot in view.DESIGN["arms"]:
            priority,peer,copy = slot.split("/")
            k = f"rivalsdraft{priority}{peer}{1 if copy=='first' else 2}0-{int(c['id'][-4:])-1}"
            f = dict(story=c["id"],slot=slot,repeat=k in b["repeat"]["books"],swap=k in b["swap"]["books"])
            if match(c,k) is not None:
                f["both"] = match(c,k)
            yield k,f


def measure(batches):
    rows = list(records())
    empty = Ledger()
    start = perf_counter()
    with Ledger.spool(BytesIO(empty.export()),expected=empty.revision) as h:
        q = dict(view.DESIGN,by=["batch","story"])
        w = h.watch_patterns(**q)
        times = []
        for batch in range(1,batches+1):
            for k,f in rows:
                h.add(f"{batch}/{k}",q["kind"],"copied draft",mode="derived",facts=dict(f,batch=batch),
                      gaps={} if "both" in f else dict(both="unavailable"))
            tick = perf_counter()
            r = w.selected_match("repeat","swap",bounds=True)
            times.append(perf_counter()-tick)
            totals = [r["low"],r["high"],*(v for pair in r["matches"].values() for v in pair.values())]
            if batch==1:
                first,elapsed = totals,perf_counter()-start
            require(r["through"]==len(h) and totals==[n*batch for n in first],"different result")
        print(len(h),"observations · first batch seconds",round(elapsed,4),"· elapsed",round(perf_counter()-start,2))
        print("Incremental batch and summary ms",round(median(times)*1000,2),
              "p95",round(sorted(times)[len(times)*95//100]*1000,2))


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--batches",type=int,default=1)
    args = parser.parse_args()
    require(args.batches>0,"supply a positive batch count")
    measure(args.batches)
