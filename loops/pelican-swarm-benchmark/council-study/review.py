"""Open both histories, replay worker decisions and compare independent readings offline."""
import argparse
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import council
import council_policy
import council_review
from itl_inference import pin, require

SOURCE = "1a6c45ea459faf991563d56d6c9a9528e07e45128d0f045503a46715d4703d36"
PINS = ["098b87392cd2538677b419507f0bcb9787215d63e1d350b1ff9774e64c3b171e","2f43421482a5db9481b5bf984814a44277fa5ddba1f2fa417037a9c4deb96e8e"]


def load():
    raw = (HERE/"council.csv").read_bytes()
    require(pin(raw)==SOURCE,"changed council table")
    return council_review.decode_rows(raw,(HERE.parent/"room-study/posts.csv").read_bytes())


def summarize(h,data):
    print("Inventory",h.revision,len(h),"observations")
    cases,events = data["cases"],data["events"]
    print("Stories",len(cases),"requests",dict(Counter(c["request"] for c in cases)))
    print("Last revision",dict(sorted(Counter(c["rounds"] for c in cases).items())))
    print("Pass counts by author and edition")
    print("Author   New word  Cases  Bare Copy Recall   Stale word on Bare Copy Recall")
    for model in ("Haiku","Luna"):
        for changed in (False,True):
            indexes = [i for i,c in enumerate(cases) if c["model"]==model and (c["old"]!=c["word"])==changed]
            totals = [sum(bool(events[f"{s}-{i}"]["check"][field]) for i in indexes)
                      for field in ("passed","stale") for s in council.EDITS]
            print(f"{model:8} {str(changed):10} {len(indexes):4}",*(f"{x:4}" for x in totals))
    print("Each row gives values in the order shown")
    for kind,arms,field,where in [("revision",council.EDITS,"passed",{}),
                                 ("ballot",council.READS,"picked",dict(distinct=True)),
                                 ("ballot",council.READS,"position",dict(distinct=True))]:
        q = dict(kind=kind,by=["story"],arm="stage",arms=arms,measure=field,where=where)
        result = h.watch_patterns(**q).directions()
        print(field,*arms,result["cases"])
        for r in result["directions"]:
            print(" ",*r["values"],r["cases"])
        for left,right in combinations(arms,2):
            counts = h.watch_pairs(kind=kind,by=["story"],arm="stage",left=left,right=right,
                                   where=where,measure=field).summary()
            print(" ",field,left,right,counts["cases"])
    print("Cases with identical ballot texts",sum(c["identities"][0]==c["identities"][2] for c in cases))
    print("Identical ballot texts by position",dict(Counter(events[f"forward-{i}"]["code"]
          for i,c in enumerate(cases) if c["identities"][0]==c["identities"][2])))
    for stage in ("decide4","decide5","clarify5","decide6","clarify6","decide7","clarify7",
                  "decide8","clarify8","decide9","query","ready"):
        print(stage,dict(Counter(e["code"] for e in events.values() if e["stage"]==stage)))
    clarified = Counter()
    outcomes = Counter()
    prior = Counter()
    for i,c in enumerate(cases):
        if not c["selected"]:
            continue
        previous = events[f"{c['pick']}-{i}"]["check"]
        last = events[c["last"]]["check"]
        outcomes[previous["passed"],last["passed"],events[f"ready-{i}"]["code"]] += 1
        for n in range(4,c["rounds"]+1):
            k = f"clarify{n}-{i}"
            if k in events:
                clarified[events[f"decide{n}-{i}"]["leading"],events[k]["code"]] += 1
            check = events[f"write{n}-{i}"]["check"]
            prior[n,previous["passed"],check["passed"]] += 1
            previous = check
    print("Clarifications by leading word and answer",dict(clarified))
    print("Transitions by round, previous pass, next pass",dict(sorted(prior.items())))
    print("Shortlist pass, final pass, supervisor",dict(sorted(outcomes.items())))
    for k in ("recommend-0","recommend-1"):
        e = events[k]
        if e["code"]=="?":
            print(e["model"],"unresolved")
        else:
            book = events[e["parents"][int(e["code"])-1]]
            print(e["model"],book["story"],book["id"],book["check"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,help="new directory for the offline review")
    for name in ("unchanged","changed"):
        parser.add_argument("--"+name,choices=council_policy.RULES,default="forward")
    parser.add_argument("--guard",action="store_true",help="take the other edit if it alone passes")
    args = parser.parse_args()
    h,data = load()
    summarize(h,data)
    result = council_policy.report(data,args.unchanged,args.changed,args.guard)
    print("Selected policy",result["selected"])
    print("First unsupported elections",*result["unsupported"])
    reviews = [h.review(**json.loads((HERE/file).read_bytes())) for file in ("investigator.json","independent.json")]
    discussion = h.discuss(*reviews,expected=PINS)
    for r in discussion["reviews"]:
        print(r["reviewer"],r["interpretation"])
    if args.out:
        args.out.mkdir(mode=0o700)
        for name,payload in (("history.jsonl",h.export()),("council.html",council_review.page(data)),
                             ("discussion.json",json.dumps(discussion,indent=2).encode()),
                             ("policies.json",json.dumps(result,indent=2).encode())):
            (args.out/name).write_bytes(payload)
        print("Open",(args.out/"council.html").resolve())


if __name__=="__main__":
    main()
