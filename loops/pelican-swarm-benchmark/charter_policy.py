"""Which recorded decisions survive a different vote or reopening policy?"""
from collections import Counter
from itertools import product

import charter
from accord_policy import KEEP, RULES, decide

CAP = (1,2,3)


def path(t,events,a,i,keep,rule,cap,minimum=1):
    gates = []
    for r in t[a]:
        n = r["n"]
        votes = [events[r[s]]["code"] for s in ("left","right","chair")]
        retain = decide(keep,*(v=="KEEP" for v in votes))
        gate = dict(round=n,votes=votes,observed_keep=r["kept"],keep=retain)
        gates.append(gate)
        if retain!=r["kept"]:
            if n==0:
                return dict(gates=gates,rounds=0,last=r["base"] if retain else r["edit"],
                            need="debate",unsupported=[t[a][1]["ask"]])
            # Identical prose may have a different reason or source ID.
            # Neither worker's response to the changed handoff is observed.
            return dict(gates=gates,rounds=n-1,last=r["base"] if retain else r["edit"],
                        need="debate",unsupported=[r["critic"],r["defender"]])
        if not n:
            continue
        polls = [events[r[s]]["code"] for s in ("critic","defender")]
        more = n<cap and (n<minimum or decide(rule,*(v=="MORE" for v in polls)))
        gate.update(polls=polls,observed_more=r["again"],more=more)
        if not more:
            return dict(gates=gates,rounds=n,last=r["last"],need="ballot" if r["again"] else "same",
                        unsupported=[])
        if not r["again"]:
            return dict(gates=gates,rounds=n,last=r["last"],need="debate",
                        unsupported=[charter.key(a,"ask",n+1,i)])
    raise ValueError("incomplete path")


def compare_paths(data,study,arms,keep,rule,cap,*,minimum=1):
    """Replay a binding vote followed by a required rewrite and optional rounds."""
    if keep not in KEEP or rule not in RULES or type(cap) is not int or cap not in CAP or type(minimum) is not int or minimum not in CAP:
        raise ValueError(f"unknown {study} rule")
    stories = []
    for i,c in enumerate(data["cases"]):
        if study not in c:
            continue
        t = c[study]
        paths = {a:path(t,data["events"],a,i,keep,rule,cap,minimum) for a in arms}
        needs = [k for p in paths.values() for k in p["unsupported"]]
        status = "same"
        if any(p["need"]=="debate" for p in paths.values()):
            status = "debate"
        elif any(p["need"]=="ballot" for p in paths.values()):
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
    return dict(revision=data[study],selected=summary,stories=stories)


def replay(data,keep="majority",rule="both",cap=2):
    return compare_paths(data,"charter",charter.ARMS,keep,rule,cap)


def compare(data,*args):
    result = replay(data,*args)
    result["policies"] = [replay(data,*q)["selected"] for q in product(KEEP,RULES,CAP)]
    return result
