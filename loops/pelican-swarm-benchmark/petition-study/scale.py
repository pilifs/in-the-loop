"""Exercise the repeat query at scale with marked copies of the first two rounds."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
import csv
import io
import json
from time import perf_counter

from quick import INDEX, read, table


def workload():
    raw = io.StringIO(table().decode("ascii"))
    raw.readline()
    rows = {r["id"]:r for r in csv.DictReader(raw)}
    for story,t in json.loads(read("selection.json",INDEX))["stories"].items():
        i = int(story.split("-")[1])-1
        identities = rows[t["final"]]["identities"]
        offset = 3 if f"jsealededit3-{i}" in rows else 2
        for a,start in (("sealed",0),("choice",offset)):
            for n in (1,2):
                for slot in ("one","two","three"):
                    code = rows[f"j{a}{slot}{n}-{i}"]["code"]
                    yield (i,int(identities[start+n])),{"YES":True,"NO":False,"?":None}[code]


def run(samples,copies):
    from itl_inference import Ledger
    counts = defaultdict(Counter)
    for key,value in samples:
        counts[key][value] += copies
    same = changed = unknown = 0
    for votes in counts.values():
        a,b,m = (votes[x] for x in (False,True,None))
        same += (a*(a-1)+b*(b-1))//2
        changed += a*b
        unknown += m*(a+b)+m*(m-1)//2

    h = Ledger()
    watch = h.watch_repeats(kind="copy",by=["story","text"],measure="yes")
    start = perf_counter()
    for j in range(copies):
        for k,((story,text),value) in enumerate(samples):
            h.add(str(j*len(samples)+k),"copy","scale fixture",mode="derived",
                  facts=dict(story=story,text=text,yes=value))
        summary = watch.summary()
    elapsed = perf_counter()-start
    expected = dict(same=same,changed=changed,unresolved=unknown)
    if summary["pairs"]!=expected or summary["through"]!=len(samples)*copies:
        raise ValueError("repeat counts differ")
    print("Synthetic copies",copies,"· original readings",len(samples),"· rows",len(h))
    print("Pairs",sum(expected.values()),expected)
    print("Append and update once per copy",round(elapsed,3),"seconds",h.revision)


if __name__=="__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"engine/python"))
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--copies",type=int,default=2)
    args = parser.parse_args()
    if args.copies<1:
        parser.error("expected a positive number of copies")
    run(list(workload()),args.copies)
