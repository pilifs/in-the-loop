"""Replay the disclosure decision up to the first edit and blind rereadings."""
from itertools import product

LEAD = ("assigned", "repeat", "cross")
PANEL = ("assigned", "one", "repeat", "cross", "four")
EXPAND = ("never", "split", "agree")


def partner(slot, rule):
    model, number = slot
    if rule=="repeat":
        return model+("2" if number=="1" else "1")
    return ("l" if model=="h" else "h")+number


def replay(data, lead="assigned", panel="assigned", expand="never"):
    """Hold all four starting responses fixed. Vary who gets heard."""
    if lead not in LEAD or panel not in PANEL or expand not in EXPAND:
        raise ValueError("invalid disclosure rule")
    stories, unsupported, gaps = [], {}, {}
    for i,c in enumerate(data["cases"]):
        if not c["active"]:
            continue
        first = c["lead"] if lead=="assigned" else partner(c["lead"],lead)
        order = [first, *(s for s in c["order"] if s != first)]
        size = c["access"] if panel=="assigned" else panel
        shown = order if size=="four" else [first]
        if size in ("repeat","cross"):
            shown.append(partner(first,size))
        r = c["rounds"][0]
        grades = {r["before"][s] for s in shown}
        if (expand=="split" and {"YES","NO"} <= grades or
                expand=="agree" and len(shown)>1 and "?" not in grades and len(grades)==1):
            shown = order
        votes = {r["before"][s] for s in shown}
        same = shown == (c["order"] if c["access"]=="four" else [c["lead"]])
        item = dict(story=c["id"], shown=shown, split={"YES","NO"}<=votes,
                    unclear="?" in votes, same_input=same)
        if not same:
            # No response on file to this new request. The other crew has a different story.
            unsupported[f"clash1-{i}"] = c["id"]
        else:
            item["edit"] = r["edit"]
            for slot in c["order"]:
                k = f"{slot}1-{i}"
                e = data["events"].get(k)
                if not e or e.get("missing"):
                    gaps[k] = e["error"] if e else "no recorded attempt"
        stories.append(item)
    summary = dict(lead=lead, panel=panel, expand=expand, reviews=sum(len(s["shown"]) for s in stories),
                   split=sum(s["split"] for s in stories), unclear=sum(s["unclear"] for s in stories),
                   known_edits=len(stories)-len(unsupported), new_debates=len(unsupported),
                   missing_readings=len(gaps))
    return dict(revision=data["revision"],selected=summary,stories=stories,unsupported=unsupported,gaps=gaps)


def compare(data,*args):
    result = replay(data,*args)
    result["policies"] = [replay(data,*opts)["selected"] for opts in product(LEAD,PANEL,EXPAND)]
    return result
