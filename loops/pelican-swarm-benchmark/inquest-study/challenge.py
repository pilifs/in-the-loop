"""Compare displays, peers and copies. Apply the same calculation to Commons Pool."""
from argparse import ArgumentParser
from collections import Counter
from io import BytesIO
from itertools import product
from pathlib import Path
from statistics import median
import sys
from time import perf_counter

from quick import ARMS, PEERS, ballot, load, reports, requests, result

LOOPS = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(LOOPS.parent/"engine/python"),str(LOOPS/"java-formal-verification")]
from itl_inference import Ledger, require
import pool_status

FACTORS = dict(display=ARMS,peer=PEERS,copy=("first","second"))
QUERY = dict(kind="reading",by=["story"],arm="slot",measure="exact",
             arms=["/".join(v) for v in product(*FACTORS.values())])


def check(h,query,dimensions,value):
    """Compare each factor to ordinary pairs on a grid of scheduled observations."""
    stats = h.watch_patterns(**query).crossed(dimensions,bounds=value)
    for row in stats["factors"]:
        factor = row["field"]
        others = [f for f in dimensions if f!=factor]
        b = row["bounds"]
        paired = h.watch_pairs(kind=query["kind"],by=[*query["by"],*others],arm=factor,
                               left=row["levels"][0],right=row["levels"][1],measure=query["measure"]).bounds(value)
        require(all(b[k]==paired[k] for k in ("low","high")) and
                all(b["complete"][k]==paired["complete"][k] for k in ("left","right","net")) and
                b["complete"]["edges"]==paired["complete"]["cases"],"different factor counts")
        print(factor,b["complete"],"range",b["low"],"to",b["high"])
    return stats


def pool():
    h = pool_status.inventory(pool_status.RECEIPTS.read_bytes(),pool_status.PIN)
    print("Commons Pool lookup receipts",h.revision)
    dimensions = dict(view=["plain","domain"],model=["claude-haiku-5-5","gpt-6-luna"])
    for row in list(h.rows()):
        if row["kind"]=="lookup":
            f = row["facts"]
            h.add("slot/"+row["id"],"slot","menu-by-model/v1",mode="derived",
                  facts=dict(f,slot=f["view"]+"/"+f["model"]),gaps=row["gaps"],
                  links=[("from",row["id"],"lookup")])
    q = dict(kind="slot",by=["item","order"],arm="slot",measure="route",
             arms=["/".join(v) for v in product(*dimensions.values())])
    r = check(h,q,dimensions,"replay")
    require([(f["bounds"]["low"],f["bounds"]["high"]) for f in r["factors"]]==[(0,14),(-3,11)],
            "unexpected Pool evidence")


def readings():
    index,rows = load()
    for c in index["cases"]:
        opened = requests(c,rows)
        for arm,peer,n,k in reports(c):
            line,r = rows[k]
            pos = opened[peer]
            state = result(ballot(c),pos,r["code"])
            copy = "first" if n==1 else "second"
            f = dict(story=c["id"],slot="/".join((arm,peer,copy)),display=arm,peer=peer,copy=copy,
                     valid=pos!="?")
            if pos!="?":
                f["order"] = "reverse" if pos in "3478" else "direct"
            if state in ("correct","wrong"):
                f["exact"] = state=="correct"
            yield k,line,f,state


def compare(records):
    h = Ledger()
    for k,line,f,state in records:
        h.add(k,"reading",f"inquest.csv:{line}",mode="derived",facts=f,
              gaps={} if "exact" in f else dict(exact=state))
    print("All scheduled answers including invalid lookups",len(h))
    check(h,QUERY,FACTORS,True)
    bounds = {}
    print("Eligible answers, holding story, peer and copy fixed")
    for order in ("direct","reverse","all"):
        valid = [r for r in records if "order" in r[2] and order in ("all",r[2]["order"])]
        print(order,dict(sorted(Counter((f["display"],s) for k,line,f,s in valid).items())))
        q = dict(kind="reading",by=["story","peer","copy"],arm="display",
                 left="raw",right="named",measure="exact")
        r = h.watch_pairs(**q,where=dict(valid=True) if order=="all" else dict(order=order)).bounds(True)
        r["pairs"] = len(valid)//2
        bounds[order] = r
        print(order,r["pairs"],"pairs · net range",r["low"],"to",r["high"])
    a,b = bounds["direct"],bounds["reverse"]
    if a["pairs"] and b["pairs"]:
        low = b["low"]/b["pairs"]-a["high"]/a["pairs"]
        high = b["high"]/b["pairs"]-a["low"]/a["pairs"]
        print(f"Extra gain with File first · {low:+.2%} to {high:+.2%}")
        print("Forecast supported" if low>0 else "Forecast defeated" if high<=0 else "Direction open")


def scale(records,batches):
    """Replay fixed observations at new batch keys. No additional model evidence."""
    start = perf_counter()
    empty = Ledger()
    with Ledger.spool(BytesIO(empty.export()),expected=empty.revision) as h:
        watch = h.watch_patterns(**dict(QUERY,by=["batch","story"]))
        times = []
        for batch in range(batches):
            for k,line,f,state in records:
                h.add(f"{batch}/{k}","reading","repeated panel",mode="derived",
                      facts=dict(f,batch=batch),gaps={} if "exact" in f else dict(exact=state))
            tick = perf_counter()
            result = watch.crossed(FACTORS,bounds=True)
            times.append(perf_counter()-tick)
            if not batch:
                first = result
                elapsed = perf_counter()-start
            for x,y in zip(first["factors"],result["factors"],strict=True):
                for key in ("low","high"):
                    require(y["bounds"][key]==(batch+1)*x["bounds"][key],"different range")
                require(all(y["edges"][k]==v*(batch+1) for k,v in x["edges"].items()),"different edge count")
        require(first["through"]==len(records) and result["through"]==len(h),"wrong cutoff")
        print(len(h),"observations · first batch seconds",round(elapsed,4),"· elapsed",round(perf_counter()-start,2))
        print("Incremental batch and summary ms",round(median(times)*1000,2),
              "p95",round(sorted(times)[len(times)*95//100]*1000,2))


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--repeat",type=int,default=0,metavar="BATCHES")
    args = parser.parse_args()
    pool()
    records = list(readings())
    compare(records)
    if args.repeat:
        scale(records,args.repeat)
