"""Measure sensitivity updates on explicitly synthetic copies of endpoint ballots."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import sys
from time import perf_counter

from quick import describe, load, majority

sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"engine/python"))
from itl_inference import Ledger, require


def workload():
    index,rows = load()
    numbers = {"YES":True,"NO":False,"?":None}
    for story,t in index["stories"].items():
        i = int(story.split("-")[1])-1
        books,_,paths,repeats = describe(rows,t,i)
        yield [(numbers[majority(rows,books[paths[a][-1]["last"]])],numbers[majority(rows,repeats[a])])
               for a in ("adopt","vote")]


def scale(samples,copies):
    # A case belongs to exactly one shard. Check all values independently
    # before combining counts. Split at whole case boundaries only.
    expected = Counter(tuple(zip(*case)) for case in samples)
    total = Counter()
    begin = perf_counter()
    for start in range(0,copies,250):
        h = Ledger()
        watch = h.watch_patterns(kind="copy",by=["case"],arm="arm",arms=["adopt","vote"],measure="initial")
        count = min(250,copies-start)
        for j in range(start,start+count):
            for index,case in enumerate(samples):
                for a,(first,repeat) in zip(("adopt","vote"),case,strict=True):
                    h.add(str(len(h)),"copy","synthetic",mode="derived",
                          facts=dict(case=j*len(samples)+index,arm=a,initial=first,repeat=repeat))
            current = watch.sensitivity(["repeat"])
        cells = {tuple(map(tuple,row["values"])):row["cases"] for row in current["cells"]}
        require(cells=={k:n*count for k,n in expected.items()},"different cell counts")
        total.update(cells)
    print("Synthetic rows",len(samples)*2*copies,"· cases",sum(total.values()),"· copies",copies,
          "· shards",(copies+249)//250,"· cells",len(total))
    print("Append and query once per copy",round(perf_counter()-begin,3),"seconds")


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--copies",type=int,default=2)
    args = parser.parse_args()
    if args.copies<1:
        parser.error("expected a positive number of copies")
    scale(list(workload()),args.copies)
