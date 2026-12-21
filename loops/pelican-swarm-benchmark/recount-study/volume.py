"""Scale the membership comparison by replaying fixed ballots. No new judgments."""
from argparse import ArgumentParser
from io import BytesIO
from pathlib import Path
import sys
from statistics import median
from time import perf_counter

sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"engine/python"))
from quick import load, choices
from itl_inference import Ledger, require


def run(repetitions):
    require(repetitions>0,"expected a positive repetition count")
    index,_ = load()
    votes = [(c["id"],position,name) for c in index["cases"] for _,position,name in choices(c)]
    require(all("?" not in pair for pair in votes),"this control needs complete ballots")
    q = dict(kind="ballot",by=["batch","story"],left=dict(field="position",op="eq",value="1"),
             right=dict(field="name",op="eq",value="Brief"))
    empty = Ledger()
    start = perf_counter()
    with Ledger.spool(BytesIO(empty.export()),expected=empty.revision) as h:
        w = h.watch_overlap(**q)
        times = []
        for batch in range(repetitions):
            for story,position,name in votes:
                h.add(str(len(h)),"ballot","repeated panel",mode="derived",
                      facts=dict(batch=batch,story=story,position=position,name=name))
            now = perf_counter()
            summary = w.summary()
            times.append(perf_counter()-now)
            if batch==0:
                first = summary
                first_write = now-start
            for field in ("cases","counts"):
                require(summary[field]=={k:v*(batch+1) for k,v in first[field].items()},"different batch")
        print(len(h),"replayed observations from",len(votes),"votes ·",summary["cases"])
        print("First batch including writes (ms)",round((times[0]+first_write)*1000,2))
        print("Median update per batch (ms)",round(median(times)*1000,2),
              "· total including writes (s)",round(perf_counter()-start,3))
        require(first["through"]==len(votes),"first snapshot changed")
        print("Projection revision",h.revision)


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--repeat",type=int,default=1)
    run(parser.parse_args().repeat)
