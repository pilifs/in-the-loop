"""Replay access and debate rules until a worker or voter needs a new input."""
from collections import Counter
from itertools import product

import petition
import treaty_policy

ACCESS = ("author","either","both","always","never")
RULES = ("both","either","critic","defender")
CAP = (2,3,4)


def permits(t,events,access):
    a,b = (events[k]["code"]=="OPEN" for k in t["petitions"][:2])
    return dict(author=t["opened"],either=a or b,both=a and b,always=True,never=False)[access]


def replay(data,access="author",rule="both",cap=3):
    """Keep the recorded petitions. Stop separately on each path before considering the ballot."""
    if access not in ACCESS or rule not in RULES or type(cap) is not int or cap not in CAP:
        raise ValueError("unknown petition rule")
    stories = []
    events = data["events"]
    for i,c in enumerate(data["cases"]):
        if "petition" not in c:
            continue
        t = c["petition"]
        opened = permits(t,events,access)
        paths = {}
        for a in petition.ARMS:
            if a=="choice" and opened!=t["opened"]:
                paths[a] = dict(gates=[],rounds=0,need="debate",last=t["base"])
            else:
                paths[a] = treaty_policy.path(t[a],events,rule,2,cap)
        needs = [f"j{a}ask{p['rounds']+1}-{i}" for a,p in paths.items() if p["need"]=="debate"]
        if not needs and any(p["need"]=="ballot" for p in paths.values()):
            needs.append(t["final"])
        row = dict(story=c["id"],paths=paths,opened=opened,unsupported=needs)
        if not needs:
            row.update(chosen=t["last"],ruling=t["ruling"])
        stories.append(row)
    counts = Counter("same" if not r["unsupported"] else "ballot"
                     if r["unsupported"][0].startswith("petitionvote-") else "debate" for r in stories)
    summary = dict(access=access,rule=rule,cap=cap,crews=len(stories),opened=sum(r["opened"] for r in stories),
                   retained=counts["same"],new_ballot=counts["ballot"],new_debate=counts["debate"],
                   recorded_rounds=sum(p["rounds"] for r in stories for p in r["paths"].values()))
    return dict(revision=data["petition"],selected=summary,stories=stories)


def compare(data,*args):
    result = replay(data,*args)
    result["policies"] = [replay(data,*q)["selected"] for q in product(ACCESS,RULES,CAP)]
    return result
