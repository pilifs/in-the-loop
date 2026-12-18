"""Change the binding vote or continuation rule while holding earlier advice fixed."""
from itertools import product

from charter_policy import CAP, KEEP, RULES, compare_paths, decide
import caucus


def replay(data,keep="majority",rule="both",cap=2):
    if not data.get("caucusInterrupted"):
        return compare_paths(data,"caucus",caucus.ARMS,keep,rule,cap)
    if keep not in KEEP or rule not in RULES or type(cap) is not int or cap not in CAP:
        raise ValueError("unknown caucus rule")
    missing = data["caucusMissing"]
    stories = []
    for c in data["cases"]:
        if "caucus" not in c:
            continue
        t = c["caucus"]
        paths = {}
        debate = []
        for a in caucus.ARMS:
            r,proposal = t[a]
            votes = [data["events"][r[k]]["code"] for k in caucus.VOTERS]
            retain = decide(keep,*(v=="KEEP" for v in votes))
            gate = dict(round=0,votes=votes,observed_keep=r["kept"],keep=retain)
            changed = retain!=r["kept"]
            if changed:
                debate.append(proposal["ask"])
            paths[a] = dict(gates=[gate],rounds=0,last=r["base"] if retain else r["edit"],
                            need="debate" if changed else "interrupted",
                            unsupported=[proposal["ask"]] if changed else missing)
        status = "debate" if debate else "interrupted"
        stories.append(dict(story=c["id"],paths=paths,status=status,unsupported=debate or missing))
    changed = sum(r["status"]=="debate" for r in stories)
    selected = dict(keep=keep,rule=rule,cap=cap,crews=len(stories),retained=0,new_ballot=0,
                    new_debate=changed,interrupted=len(stories)-changed,recorded_rounds=0)
    return dict(revision=data["caucus"],selected=selected,stories=stories,missing=missing)


def compare(data,*args):
    result = replay(data,*args)
    result["policies"] = [replay(data,*q)["selected"] for q in product(KEEP,RULES,CAP)]
    return result
