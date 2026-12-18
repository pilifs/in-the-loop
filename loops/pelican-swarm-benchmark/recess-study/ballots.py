"""Recount blind choices without opening the full history or the worker debate."""
from argparse import ArgumentParser
from pathlib import Path
import sys
if not Path(__file__).with_name("itl_inference.py").exists():
    sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"engine/python"))
from itl_inference import Ledger

PIN = "4b2b758a14fb6ac30357c3a555238e2b381638885a1a17c5502d08e7e05e3fe2"
EARLY = [f"early/{i}" for i in range(1,5)]
LATE = [f"late/{i}" for i in range(1,5)]
GROUPS = {"all":{}, "new":dict(early_same=True,late_same=False),
          "identical":dict(early_same=True,late_same=True), "distinct":dict(early_same=False)}


def query(where):
    return dict(kind="recess-ballot",by=["story"],arm="slot",arms=EARLY+LATE,measure="endpoint",where=where)


def read(path,group,minimum):
    with path.open("rb") as stream:
        h = Ledger.read(stream,expected=PIN)
    watch = h.watch_patterns(**query(GROUPS[group]))
    print("A hit means a vote for the alternative to the opening manuscript.")
    print("Direct order twice, then reverse twice. Identical texts keep separate slots.")
    for n in ([minimum] if minimum else range(1,5)):
        r = watch.threshold_match(EARLY,LATE,minimum=n,bounds=True)
        counts = r["matches"]
        print("Minimum",n,"· early",counts["left"],"· late",counts["right"],
              "· late minus early",r["low"],"to",r["high"])
        for cell in r["cells"]:
            print(" ",cell["cases"],"crew(s) like",cell["example"]["story"],
                  "· early votes",cell["left_only"],"· late votes",cell["right_only"])


if __name__=="__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("ballots",type=Path,nargs="?",default=Path(__file__).with_name("ballots.jsonl"))
    p.add_argument("--minimum",type=int,choices=range(1,5))
    p.add_argument("--group",choices=GROUPS,default="all")
    args = p.parse_args()
    read(args.ballots,args.group,args.minimum)
