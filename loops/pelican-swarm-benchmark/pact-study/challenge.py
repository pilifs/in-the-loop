"""Recompute the paired change on Pelican and the incomplete Commons Pool panel."""
from argparse import ArgumentParser
from collections import Counter
from io import BytesIO
from itertools import product
from pathlib import Path
from statistics import median
import sys
from time import perf_counter

from quick import ARMS, PEERS, load, reports

LOOPS = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(LOOPS.parent/"engine/python"),str(LOOPS/"java-formal-verification")]
from itl_inference import Ledger, require
import pool_status

FACTORS = dict(display=ARMS,peer=PEERS,copy=("first","second"))
QUERY = dict(kind="reading",by=["story"],arm="slot",measure="answer",
             arms=["/".join(v) for v in product(*FACTORS.values())])


def pool():
    h = pool_status.inventory(pool_status.RECEIPTS.read_bytes(),pool_status.PIN)
    print("Commons Pool lookup receipts",h.revision)
    factors = dict(menu=["plain","domain"],model=["claude-haiku-5-5","gpt-6-luna"])
    for row in list(h.rows()):
        if row["kind"]=="lookup":
            f = row["facts"]
            h.add("slot/"+row["id"],"slot","menu-by-model/v1",mode="derived",
                  facts=dict(f,slot=f["view"]+"/"+f["model"]),gaps=row["gaps"],
                  links=[("from",row["id"],"lookup")])
    q = h.watch_patterns(kind="slot",by=["item","order"],arm="slot",measure="route",
                         arms=["/".join(v) for v in product(*factors.values())])
    r = q.interaction(factors,"menu","model",bounds="replay")
    print("Menu change by model",r["groups"],r["complete"],"range",r["low"],r["high"])
    require((r["groups"],r["complete"]["groups"],r["low"],r["high"])==(9,1,-10,4),
            "unexpected Pool comparison")


def readings():
    index,rows = load()
    for c in index["cases"]:
        change,protect = c["prior"]["target"],c["prior"]["protect"]
        for arm,peer,n,k in reports(c):
            line,r = rows[k]
            copy = "first" if n==1 else "second"
            f = dict(story=c["id"],slot="/".join((arm,peer,copy)),display=arm,peer=peer,copy=copy)
            if protect!="?" and c["changed"] is not None:
                f["loss"] = int(protect) in c["changed"]
            if "?" not in (change,protect):
                f["conflict"] = change==protect
            if r["code"] in ("KEEP","TAKE"):
                f["answer"] = r["code"]
            yield k,line,f


def interaction(watch):
    return watch.interaction(FACTORS,"display","peer",bounds="KEEP")


def compare(records):
    h = Ledger()
    for k,line,f in records:
        h.add(k,"reading",f"pact.csv:{line}",mode="derived",facts=f,
              gaps={} if "answer" in f else dict(answer="unclear vote"))
    for where in ({},dict(loss=True),dict(loss=True,conflict=True),dict(loss=True,conflict=False)):
        w = h.watch_patterns(**QUERY,where=where)
        r = interaction(w)
        print(where or "All",r["groups"],"groups",r["complete"],"range",r["low"],"to",r["high"])
        if where==dict(loss=True):
            print("Forecast supported" if r["low"]>0 else "Forecast defeated" if r["high"]<=0 else "Open")
    w = h.watch_patterns(**QUERY)
    slots = QUERY["arms"]
    # In product order, flipping bit 0 swaps copies and bit 2 swaps displays.
    for label,mask in (("Repeat",1),("Display",4),("Display across copies",5)):
        comparisons = [(slot,slots[i^mask]) for i,slot in enumerate(slots) if i<(i^mask)]
        rows = w.pairwise(comparisons)["pairs"]
        print(label,{field:sum(row[field] for row in rows) for field in ("changed","same","unresolved")})
    stable = Counter()
    for cell in w.crossed(FACTORS,bounds="KEEP")["factors"]:
        print(cell["field"],cell["edges"])
    # Count stable reversals separately from changes that disappear on a repeat.
    for role in PEERS:
        order = [k for k in slots if "/"+role+"/" in k]
        for c in load()[0]["cases"]:
            values = w.case(dict(story=c["id"]))["slots"]
            a,b,x,y = (values[k][0].get("value") for k in order)
            if None in (a,b,x,y):
                stable[role,"gap"] += 1
            elif a!=b or x!=y:
                stable[role,"varied within display"] += 1
            elif a==x:
                stable[role,"same throughout"] += 1
            else:
                stable[role,"both switched to "+x] += 1
    print("Two copies per worker",dict(sorted(stable.items())))


def scale(records,batches):
    """Replay fixed observations at new batch keys. No additional model evidence."""
    start = perf_counter()
    empty = Ledger()
    with Ledger.spool(BytesIO(empty.export()),expected=empty.revision) as h:
        watch = h.watch_patterns(**dict(QUERY,by=["batch","story"]))
        times = []
        for batch in range(batches):
            for k,line,f in records:
                h.add(f"{batch}/{k}","reading","repeated panel",mode="derived",facts=dict(f,batch=batch),
                      gaps={} if "answer" in f else dict(answer="unclear vote"))
            tick = perf_counter()
            result = interaction(watch)
            times.append(perf_counter()-tick)
            if not batch:
                first = result
                elapsed = perf_counter()-start
            for key in ("low","high","groups"):
                require(result[key]==(batch+1)*first[key],"different range")
            require(all(result["complete"][k]==v*(batch+1) for k,v in first["complete"].items()),
                    "different paired change")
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
