"""Reopen the writing rooms and compare handoffs before the shortlist."""
import argparse
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import sys

import policies
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import room_review
from itl_inference import pin, require

SOURCE = "dcedf76220d8867d20afbb283d949da578264b355c04950169f4a16a23533f5a"
PINS = ["006ff35a4a75cb8bcda8c52b9b2893fa881c11b379264ca992b4e3fa6e10b92a", "e6e02cd61f6ac8b0253d5ec090a03cc7c01f71c82426008f868b437c98e6bffc"]


def load():
    raw = (HERE/"posts.csv").read_bytes()
    require(pin(raw)==SOURCE, "changed writing room table")
    return room_review.decode_rows(raw)


def summarize(data):
    events = data["events"]
    cases = data["cases"]
    print("Worker rounds per story",dict(sorted(Counter(c["rounds"] for c in cases).items())))
    print("Author    Stage    Stories   Passes   Twelve   Earlier   Within   Chosen")
    for model in ("Haiku","Luna"):
        group = [c for c in cases if c["model"]==model]
        for stage in ("draft","edit1","full","short","repeat"):
            rows = [events[k]["check"] for c in group for k in c["events"] if events[k]["stage"]==stage]
            fmt = [len(rows),sum(r["passed"] for r in rows),sum(r["beats"]==12 for r in rows)]
            if stage in room_review.rooms.ARMS:
                fmt += [sum(r["returned"] for r in rows),sum(r["within"]>0 for r in rows),
                        sum(c["pick"]==stage for c in group)]
            print(f"{model:8}  {stage:8} " + " ".join(f"{x:8}" for x in fmt))
        for a,b in combinations(room_review.rooms.ARMS,2):
            counts = Counter()
            for c in group:
                edits = {events[k]["stage"]:events[k]["check"] for k in c["events"] if "check" in events[k]}
                counts[edits[a]["passed"],edits[b]["passed"]] += 1
            print(a,b,"both, first only, second only, neither",
                  *(counts[x,y] for x in (True,False) for y in (True,False)))
    print("Stage  Edits  Unchanged  Changed  New pairs matching challenger / defender / both")
    for stage in ("edit1","full","short","repeat","edit3","edit4","edit5","edit6"):
        checks = [e["check"] for e in events.values() if e["stage"]==stage]
        n = len(checks)
        if n:
            unchanged = sum(c["changed"]==0 for c in checks)
            print(stage,n,unchanged,n-unchanged,*(sum(c[k]>0 for c in checks)
                  for k in ("challenger","defender","both")))
    for distinct in (1,2,3):
        votes = [e for e in events.values() if e["stage"]=="blind" and e["distinct"]==distinct]
        print(distinct, "distinct texts",len(votes), "positions",
              dict(Counter(next(j for j,k in enumerate(e["parents"],1) if events[k]["stage"]==e["code"])
                           if e["code"]!="?" else "?" for e in votes)),
              "chosen",dict(Counter(e["code"] for e in votes)))
    print("Worker ballot position",dict(Counter(
        next(j for j,parent in enumerate(e["parents"],1) if events[parent]["stage"]==e["code"])
        if e["code"]!="?" else "?" for e in events.values() if e["stage"]=="blind")))
    print("Worker ballot",dict(Counter(c["pick"] for c in cases)))
    for stage in ("vote3","vote4","vote5","vote6","question","assess","final"):
        print(stage, dict(Counter(e["code"] for e in events.values() if e["stage"]==stage)))
    for stage in ("vote4","vote5"):
        ballots = [e for e in events.values() if e["stage"]==stage]
        print(stage,"leading word on unresolved votes",dict(Counter(
            e["leading"] for e in ballots if e["code"]=="?")))
        print("First unsupported extra challenges",*[e["story"] for e in ballots if e["extra_round"]])
    for n in (3,4,5,6):
        transitions = Counter()
        for c in cases:
            if c["rounds"]<n:
                continue
            checks = {events[k]["stage"]:events[k]["check"]["passed"] for k in c["events"] if "check" in events[k]}
            previous = ("full" if c["pick"]=="?" else c["pick"]) if n==3 else f"edit{n-1}"
            transitions[checks[previous],checks[f"edit{n}"]] += 1
        print("Round",n,"kept pass, lost, repaired, still missed",
              *(transitions[x,y] for x in (True,False) for y in (True,False)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,help="create a fresh offline review directory")
    parser.add_argument("--early",action="store_true",help="stop at passing original drafts")
    parser.add_argument("--passing",choices=("keep",*policies.OPTIONS),default="keep")
    parser.add_argument("--missing",choices=policies.OPTIONS,default="short")
    args = parser.parse_args()
    h,data = load()
    print("Inventory",h.revision,len(h),"observations")
    summarize(data)
    result = policies.report(data,args.early,args.passing,args.missing)
    print("Selected policy",result["selected"])
    print("Observed through blind vote",next(r for r in result["policies"]
          if not r["early"] and r["passing"]==r["missing"]=="blind"))
    reviews = [h.review(**json.loads((HERE/name).read_bytes()))
               for name in ("investigator.json","independent.json")]
    discussion = h.discuss(*reviews,expected=PINS)
    for r in discussion["reviews"]:
        print(r["reviewer"],r["interpretation"])
    if args.out:
        args.out.mkdir(mode=0o700)
        for name,payload in (("history.jsonl",h.export()),("room.html",room_review.page(data)),
                             ("discussion.json",json.dumps(discussion,indent=2).encode()),
                             ("policies.json",json.dumps(result,indent=2).encode())):
            (args.out/name).write_bytes(payload)
        print("Open",(args.out/"room.html").resolve())


if __name__=="__main__":
    main()
