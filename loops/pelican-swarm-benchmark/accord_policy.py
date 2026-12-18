"""Which recorded decisions survive a different vote or reopening policy?"""
from collections import Counter
from itertools import product

import accord

KEEP = ("majority","either","both","critic","defender","never")
RULES = ("both","either","critic","defender")
CAP = (2,3,4)


def decide(rule,left,right,chair=False):
    return dict(majority=left+right+chair>=2,either=left or right,both=left and right,
                critic=left,defender=right,never=False)[rule]


def path(t,events,a,i,keep,rule,cap):
    gates = []
    for r in t[a]:
        n = r["n"]
        votes = [events[r[s]]["code"] for s in ("left","right","chair")]
        retain = a=="vote" and decide(keep,*(v=="KEEP" for v in votes))
        gate = dict(round=n,votes=votes,observed_keep=r["kept"],keep=retain)
        gates.append(gate)
        if retain!=r["kept"]:
            # Identical prose may have a different reason or source ID.
            # Neither worker's response to the changed handoff is observed.
            return dict(gates=gates,rounds=n-1,last=r["base"] if retain else r["edit"],
                        need="debate",unsupported=[r["critic"],r["defender"]])
        polls = [events[r[s]]["code"] for s in ("critic","defender")]
        more = n==1 or n<cap and decide(rule,*(v=="MORE" for v in polls))
        gate.update(polls=polls,observed_more=r["again"],more=more)
        if not more:
            return dict(gates=gates,rounds=n,last=r["last"],need="ballot" if r["again"] else "same",
                        unsupported=t["repeat"][a] if r["again"] else [])
        if not r["again"]:
            return dict(gates=gates,rounds=n,last=r["last"],need="debate",
                        unsupported=[accord.key(a,"ask",n+1,i)])
    raise ValueError("incomplete path")


def replay(data,keep="majority",rule="both",cap=3):
    if keep not in KEEP or rule not in RULES or type(cap) is not int or cap not in CAP:
        raise ValueError("unknown accord rule")
    stories = []
    for i,c in enumerate(data["cases"]):
        if "accord" not in c:
            continue
        t = c["accord"]
        paths = {a:path(t,data["events"],a,i,keep,rule,cap) for a in accord.ARMS}
        needs = [k for p in paths.values() for k in p["unsupported"]]
        status = "same"
        if any(p["need"]=="debate" for p in paths.values()):
            status = "debate"
        elif needs:
            status = "ballot"
            needs.append(t["final"])
        row = dict(story=c["id"],paths=paths,status=status,unsupported=needs)
        if not needs:
            row.update(chosen=t["last"],ruling=t["ruling"])
        stories.append(row)
    counts = Counter(r["status"] for r in stories)
    summary = dict(keep=keep,rule=rule,cap=cap,crews=len(stories),retained=counts["same"],
                   new_ballot=counts["ballot"],new_debate=counts["debate"],
                   recorded_rounds=sum(p["rounds"] for r in stories for p in r["paths"].values()))
    return dict(revision=data["accord"],selected=summary,stories=stories)


def compare(data,*args):
    result = replay(data,*args)
    result["policies"] = [replay(data,*q)["selected"] for q in product(KEEP,RULES,CAP)]
    return result
