"""Recompute both predictions and look for compromises outside the two debated drafts."""
from collections import Counter

from quick import ARMS, PEERS, demands, load, reports, timeline


def match(j,values):
    if any(x and j in x for x in values):
        return "yes"
    return "?" if None in values else "no"


def examine(index,rows):
    counts = {"same":Counter(),"different":Counter(),"unclear":Counter()}
    examples = {"compromise withheld":[],"return":[],"unaligned":[]}
    total = Counter()
    for c in index["cases"]:
        target,protect = c["prior"]["target"],c["prior"]["protect"]
        group = "unclear" if "?" in (target,protect) else "same" if target==protect else "different"
        v = counts[group]
        v["stories"] += 1
        t = timeline(c,rows)
        score = {}
        for arm,peer,n,k in reports(c):
            change,keep = demands(c,rows[k][1])
            value = change if group=="same" else None if None in (change,keep) else change and keep
            score[arm,peer,n] = value
            v[arm,value] += 1
        for peer in PEERS:
            for n in (1,2):
                x,y = (score[a,peer,n] for a in ARMS)
                v["priority","?" if None in (x,y) else x!=y] += 1
            for arm in ARMS:
                x,y = (score[arm,peer,n] for n in (1,2))
                v["repeat","?" if None in (x,y) else x!=y] += 1
        if group=="different":
            shown = [demands(c,rows[k][1]) for k in t["shared"]]
            if any(all(r) for r in shown):
                v["compromise shared"] += 1
            elif any(None in r for r in shown):
                v["shared unclear"] += 1
            elif any(all(demands(c,rows[k][1])) for k in t["withheld"]):
                examples["compromise withheld"].append(c["id"])
        if t["positions"] is None:
            examples["unaligned"].append(c["id"])
        elif t["positions"]:
            examples["return"].append(c["id"])
            for j in t["positions"]:
                total[match(j,[t["earlier"]]),match(j,t["withheld"].values())] += 1

    for group,measure in (("same","changed requested spread"),("different","met both requests")):
        v = counts[group]
        print(group,"spread positions ·",v["stories"],"stories ·",4*v["stories"],"pairs ·",measure)
        for arm in ARMS:
            print(arm,v[arm,True],"known matches ·",v[arm,None],"unknown")
        net = v["change",True]-v["protect",True]
        low,high = net-v["protect",None],net+v["change",None]
        print("Change minus Protect",low,"to",high,"· forecast",
              "supported" if low>0 else "defeated" if high<=0 else "open")
        for kind in ("priority","repeat"):
            print(kind,"pairs ·",v[kind,True],"different ·",v[kind,False],"same ·",v[kind,"?"],"unknown")
    print(counts["unclear"]["stories"],"crews outside both forecasts")
    print("Distinct positions · at least one shared draft met both requests",
          counts["different"]["compromise shared"],"· unclear",counts["different"]["shared unclear"])
    for label,stories in examples.items():
        print(label,len(stories),"crews",*stories)
    print("Spreads matching the losing draft in the submission but differing in the opening winner")
    for (prior,held),n in sorted(total.items()):
        print(n,"· matched incumbent",prior,"· matched a withheld draft",held)


if __name__=="__main__":
    examine(*load())
