"""What work happened after the peers first had a choice to stop?"""
from argparse import ArgumentParser
from collections import Counter
from quick import load, timeline

TURNS = ("ask","defend","terms","pledge","counter","edit","casekeep","casetake",
         "challenge","answer","left","right","chair","critic","defender")


def report(after):
    index,rows = load()
    totals,workers,missing = Counter(),Counter(),Counter()
    print("Story · cut · later rounds · veto · accepted copy · accepted change · terminal text · submitted text")
    for c in index["cases"]:
        t = timeline(c,rows)
        i = int(c["id"][-4:])-1
        ids = t["ids"]
        cut = after
        if after=="done":
            cut = next((n for n,r in enumerate(t["rounds"],1) if r["poll"]==["DONE","DONE"]),None)
            if cut is None:
                workers["no joint stop"] += 1
                continue
        if cut>=len(t["rounds"]):
            workers["no later work"] += 1
            continue
        base = t["rounds"][cut-1]["last"]
        early = {ids[t["start"]],ids[base]}
        costs = Counter()
        for n,r in enumerate(t["rounds"][cut:],cut+1):
            costs["rounds"] += 1
            costs["veto" if r["kept"] else "copy" if ids[r["base"]]==ids[r["last"]] else "changed"] += 1
            for step in TURNS:
                row = rows[f"arecess{step}{n}-{i}"][1]
                for m in row["metrics"].split("+"):
                    costs["attempts"] += 1
                    for k,v in zip(("start","duration_ms","input","cached","output"),m.split("/"),strict=True):
                        if v=="-":
                            missing[k] += 1
                        elif k!="start":
                            costs[k] += int(v)
        totals.update(costs)
        terminal = ids[t["rounds"][-1]["last"]]!=ids[base]
        outside = ids[t["last"]] not in early
        workers["continued"] += 1
        workers["different terminal"] += terminal
        workers["submitted outside earlier pair"] += outside
        workers["unchanged terminal after some change"] += not terminal and costs["changed"]>0
        print(c["id"][-4:],cut,costs["rounds"],costs["veto"],costs["copy"],costs["changed"],
              "different" if terminal else "same","outside" if outside else "available")
    print("Crews",dict(workers))
    print("Later negotiations",dict(totals))
    print("Missing measurements by field",dict(missing))
    print("Input excludes cached tokens for these workers. Durations sum overlapping calls.")
    print("An earlier ballot could choose the opening debate winner or the book at the cut.")
    print("Available means the same text was in that pair. The earlier ballot was never cast.")


if __name__=="__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--after",choices=["1","2","3","4","5","6","done"],default="4",
                   help="cut after this round or the first joint DONE in the new debate")
    a = p.parse_args()
    report(a.after if a.after=="done" else int(a.after))
