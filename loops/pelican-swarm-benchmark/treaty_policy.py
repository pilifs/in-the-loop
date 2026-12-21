"""Change worker stopping rules without filling in a missing reply."""
from collections import Counter
from itertools import product

RULES = ("either","both","critic","defender","clear")
MINIMUM = (1,2)
CAP = (2,3,4)


def path(rounds,events,rule,minimum,cap):
    gates = []
    for r in rounds:
        n = r["n"]
        if n<minimum:
            continue
        a,b = (events[r[s]]["code"] for s in ("critic","defender"))
        more = n<cap and dict(either="MORE" in (a,b),both=a==b=="MORE",
                              critic=a=="MORE",defender=b=="MORE",clear=a!="DONE" or b!="DONE")[rule]
        gates.append(dict(round=n,critic=a,defender=b,observed=r["again"],more=more,limit=n==cap))
        if more!=r["again"] or not more:
            return dict(gates=gates,last=r["edit"],rounds=n,need="debate" if more else
                        "ballot" if r["again"] else "same")
    raise ValueError("incomplete negotiation")


def replay(data,rule="either",minimum=2,cap=3):
    """Replay each pair alone. Later comparisons stay open if an earlier ballot would change."""
    if rule not in RULES or type(minimum) is not int or minimum not in MINIMUM or type(cap) is not int or cap not in CAP:
        raise ValueError("unknown stopping rule")
    stories = []
    for i,c in enumerate(data["cases"]):
        if "treaty" not in c:
            continue
        t = c["treaty"]
        paths = {a:path(t[a],data["events"],rule,minimum,cap) for a in ("plain","shared")}
        needs = [f"t{a}ask{p['rounds']+1}-{i}" for a,p in paths.items() if p["need"]=="debate"]
        if not needs and any(p["need"]=="ballot" for p in paths.values()):
            needs.append(t["final"])
        row = dict(story=c["id"],paths=paths,unsupported=needs)
        if not needs:
            row.update(chosen=t["last"],ruling=t["ruling"])
        stories.append(row)
    counts = Counter("same" if not r["unsupported"] else "ballot"
                     if r["unsupported"][0].startswith("treatyvote-") else "debate" for r in stories)
    summary = dict(rule=rule,minimum=minimum,cap=cap,crews=len(stories),
                   retained=counts["same"],new_ballot=counts["ballot"],new_debate=counts["debate"],
                   recorded_rounds=sum(p["rounds"] for r in stories for p in r["paths"].values()))
    return dict(revision=data["treaty"],selected=summary,stories=stories)


def compare(data,*args):
    result = replay(data,*args)
    result["policies"] = [replay(data,*q)["selected"] for q in product(RULES,MINIMUM,CAP)]
    return result
