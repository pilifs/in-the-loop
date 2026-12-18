"""Replay decisions up to the first different request on each worker thread."""
from itertools import product

PREFER = ("reader","kept","addressed","passed")
EXTEND = ("either","both","critic","defender")


def replay(data, prefer="reader", extend="either", cap=5):
    """Keep the blind choice on ties or missing measures. Never infer a changed reply."""
    if prefer not in PREFER or extend not in EXTEND or type(cap) is not int or cap not in range(2,6):
        raise ValueError("unknown board rule")
    events = data["events"]
    stories, stops, changed = [], {}, {}
    for i,c in enumerate(data["cases"]):
        if not c["active"]:
            continue
        item = dict(story=c["id"], group=c["group"])
        stories.append(item)
        for r in c["rounds"]:
            n = r["n"]
            suffix = f"{n}-{i}"
            pick = r["pick"]+suffix
            other = ("file" if r["pick"]=="brief" else "brief")+suffix
            # A different check implies different manuscript words. Both workers
            # received the chosen version, even when the ballot itself is reused.
            swap = (prefer!="reader" and events[pick]["check"][prefer] is False
                    and events[other]["check"][prefer] is True)
            item.update(round=n, edit=other if swap else pick, override=swap)
            if swap:
                for side in ("left","right"):
                    stops[side+suffix] = [c["id"]]
                item["needs"] = "reactions"
                break
            l,rgt = r["left"]=="MORE",r["right"]=="MORE"
            more = dict(either=l or rgt,both=l and rgt,critic=l,defender=rgt)[extend]
            if n>=2 and (n>=cap or not more):
                item["final"] = pick
                item["passed"] = events[pick]["check"]["passed"]
                if pick!=c["last"]:
                    changed.setdefault(c["group"],[]).append(c["id"])
                break
            if not r["again"]:
                stops[f"objectboard{n+1}-{i}"] = [c["id"]]
                item["needs"] = "debate"
                break
    unresolved = {s["group"] for s in stories if "needs" in s}
    # With a different version, do not assume identical bytes across rounds.
    for group,ids in changed.items():
        if group not in unresolved:
            stops[f"match-{group}"] = ids
    matches = len(set(changed)-unresolved)
    totals = dict(prefer=prefer,extend=extend,cap=cap,overrides=sum(s["override"] for s in stories),
                  finals=sum("final" in s for s in stories),passes=sum(s.get("passed",False) for s in stories),
                  matches=matches,unchanged=len(stories)//2-len(unresolved)-matches,stops=len(stops))
    return dict(revision=data["revision"],selected=totals,stories=stories,unsupported=stops)


def compare(data,*args):
    result = replay(data,*args)
    result["policies"] = [replay(data,*opts)["selected"] for opts in product(PREFER,EXTEND,range(2,6))]
    return result
