"""Follow protected positions through the vote, later edits and the blind ballot."""
from collections import Counter, defaultdict
from quick import load, timeline


def study(index,rows):
    counts,groups,steps = Counter(),defaultdict(Counter),defaultdict(Counter)
    samples = {}
    for c in index["cases"]:
        t = timeline(c,rows)
        history = t["rounds"]
        counts["rounds",len(history)] += 1
        counts["submitted",t["pick"],"different" if t["different"] else "starting text"] += 1
        counts["supervisor",t["ruling"]] += 1
        i = int(c["id"][-4:])-1
        counts["chosen worker",rows[f"pactgrill-{i}"][1]["code"]] += 1
        if history[-1]["n"]==7:
            counts["limit",*history[-1]["poll"]] += 1
        early = next((r for r in history[:3] if r["poll"]==("DONE","DONE")),None)
        if early:
            counts["early joint stop"] += 1
            counts["still requested fifth"] += len(history)>4
        for r in history:
            x = steps[r["n"]]
            x["crews"] += 1
            x["veto"] += r["veto"]
            x["new words accepted"] += not r["veto"] and not r["same"]
            x["same text accepted"] += not r["veto"] and r["same"]
            x["peer split"] += set(r["votes"][:2])=={"KEEP","TAKE"}
            x["both want more"] += r["poll"]==("MORE","MORE")
            for field,role in (("pledge","defender"),("counter","critic")):
                state = r[role]
                g = groups[r[field]]
                g["rounds"] += 1
                for step,value in zip(("proposal","vote","terminal","submission"),state,strict=True):
                    g[step+" changed"] += value=="x"
                    g[step+" unknown"] += value=="?"
                for name,pattern in (("veto restored","x="),("later restored","xx="),("ballot restored","xxx=")):
                    if state.startswith(pattern):
                        g[name] += 1
                        samples.setdefault((r[field],name),(c["id"],r["n"],state))
            counts["negotiation",r["pledge"],r["counter"]] += 1
            if r["protect"]==r["change"]!="?":
                counts["same spread",r["pledge"],r["counter"]] += 1
            counts["decision","veto" if r["veto"] else "taken","same" if r["same"] else "different"] += 1
    for n,x in sorted(steps.items()):
        print("Round",n,dict(x))
    for key,n in counts.items():
        print(key,n)
    print("Compare words at each requested position with that round’s incumbent")
    for answer,x in sorted(groups.items()):
        print(answer,dict(x))
    for key,example in samples.items():
        print(*key,*example)


if __name__=="__main__":
    study(*load())
