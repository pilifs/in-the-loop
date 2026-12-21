"""Vary retrieval, continuation and length over a fixed record of worker decisions."""
from itertools import product

ACCESS = ("optional","always","never")
EXTEND = ("either","both","consensus")
CAP = (2,3,4)


def replay(data, access="optional", extend="either", cap=4):
    """Keep asking for a lookup decision. Only change how Link uses it."""
    if access not in ACCESS or extend not in EXTEND or type(cap) is not int or cap not in CAP:
        raise ValueError("unknown hearing rule")
    events = data["events"]
    stories, stops, changed = [], {}, {}
    for i,c in enumerate(data["cases"]):
        if not c["active"]:
            continue
        item = dict(story=c["id"],group=c["group"])
        stories.append(item)
        for r in c["rounds"]:
            n = r["n"]
            suffix = f"{n}-{i}"
            opened = r["request"]=="OPEN"
            item.update(round=n,base=r["base"])
            if access!="optional" and (access=="always")!=opened:
                # Even a run with those exact initial bytes is another observation.
                item.update(needs="rewrite",same_start=("push" if access=="always" else "memo")+suffix)
                stops["link"+suffix] = [c["id"]]
                break
            votes = (r["left"],r["right"])
            more = dict(either="MORE" in votes, both=votes==("MORE","MORE"),
                        consensus=votes!=("DONE","DONE"))[extend]
            if n>=2 and (n==cap or not more):
                pick = r["pick"]+suffix
                item.update(final=pick,passed=events[pick]["check"]["passed"],grade=r["grades"][r["pick"]])
                if pick!=c["last"]:
                    changed.setdefault(c["group"],[]).append(c["id"])
                break
            if not r["again"]:
                item.update(needs="debate")
                stops[f"raise{n+1}-{i}"] = [c["id"]]
                break
    unresolved = {s["group"] for s in stories if "needs" in s}
    for group in changed.keys()-unresolved:
        stops[f"duel-{group}"] = changed[group]
    totals = dict(access=access,extend=extend,cap=cap,finals=sum("final" in s for s in stories),
                  passes=sum(s.get("passed",False) for s in stories),
                  yes=sum(s.get("grade")=="YES" for s in stories),
                  rewrites=sum(s.get("needs")=="rewrite" for s in stories),
                  debates=sum(s.get("needs")=="debate" for s in stories),
                  duels=len(changed.keys()-unresolved),reusable=len(stories)//2-len(unresolved|changed.keys()))
    return dict(revision=data["revision"],selected=totals,stories=stories,unsupported=stops)


def compare(data,*args):
    result = replay(data,*args)
    result["policies"] = [replay(data,*opts)["selected"] for opts in product(ACCESS,EXTEND,CAP)]
    return result
