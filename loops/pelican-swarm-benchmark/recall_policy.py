"""Recount dispatches, holding the supplied discussion fixed up to the first changed request."""
from itertools import product

import recall

CAP = tuple(range(len(recall.TOPICS)+2))
RULES = ("clear","either","both")


def proceed(pair,rule):
    if rule=="clear":
        return pair!=["DONE","DONE"]
    return pair.count("MORE") >= (1 if rule=="either" else 2)


def replay(data,vote="linked",rule="clear",cap=3):
    """Vary only the opening control, extension rule and maximum extra rounds."""
    if vote not in recall.VIEWS or rule not in RULES or type(cap) is not int or cap not in CAP:
        raise ValueError("unknown recall policy")
    stories,unsupported = [],{}
    events = data["events"]
    for i,c in enumerate(data["cases"]):
        if "recall" not in c:
            continue
        r = c["recall"]
        story = c["id"]
        row = dict(story=story,actual=r["chosen"],branches={})
        stories.append(row)
        changed = False
        for arm,b in r["branches"].items():
            pair = [events[v[vote]]["code"] for v in b["votes"].values()]
            branch = row["branches"][arm] = dict(pair=pair,rounds=0,last=b["base"])
            while branch["rounds"]<cap and proceed(pair,rule):
                n = branch["rounds"]
                if n==len(b["rounds"]):
                    # No historical argument at this position, even at the original cap.
                    key = f"{arm}object{n+1}-{i}"
                    branch["needs"] = key
                    unsupported[key] = story
                    row["needs"] = "debate"
                    break
                step = b["rounds"][n]
                branch.update(rounds=n+1,last=step["edit"])
                pair = [step["left"],step["right"]]
            changed |= branch["last"]!=b["last"]
        if "needs" in row:
            continue
        if changed:
            # Require the same ordered source occurrences for historical reuse.
            row["needs"] = "ballot"
            unsupported[r["ballot"]] = story
        else:
            row.update(chosen=r["chosen"],last=r["last"],ruling=r["ruling"],
                       passed=events[r["last"]]["check"]["passed"])
    summary = dict(vote=vote,rule=rule,cap=cap,
                   supported_rounds=sum(b["rounds"] for s in stories for b in s["branches"].values()),
                   new_debates=sum("needs" in b for s in stories for b in s["branches"].values()),
                   new_ballots=sum(s.get("needs")=="ballot" for s in stories),
                   reusable=sum("chosen" in s for s in stories),
                   yes=sum(s.get("ruling")=="YES" for s in stories),
                   passed=sum(s.get("passed",False) for s in stories))
    return dict(revision=data["revision"],stories=stories,unsupported=unsupported,selected=summary)


def compare(data,*settings):
    result = replay(data,*settings)
    result["policies"] = [replay(data,*s)["selected"] for s in product(recall.VIEWS,RULES,CAP)]
    return result
