"""Would the mediator have reported a split on another pair of ballots?"""
from argparse import ArgumentParser
from collections import Counter
from itertools import product
from pathlib import Path
from runpy import run_path
import sys

HERE = Path(__file__).resolve().parent
LOOPS = HERE.parents[1]
sys.path[:0] = [str(LOOPS.parent/"engine/python"), str(LOOPS/"java-formal-verification")]
import pool_status
from itl_inference import Ledger, require


def reports(watch, key, orders, repeats):
    """Hold order and repeat fixed. Keep a place for every scheduled comparison."""
    for order,arm in product(orders,repeats):
        row = watch.case(dict(key,order=order,arm=arm))
        if not row or row["status"]=="unresolved":
            yield None
        else:
            yield tuple(row[side][0]["value"] for side in ("left","right"))


def summarize(pairs):
    """A split must keep the same direction to persist."""
    differences = {p for p in pairs if p and p[0]!=p[1]}
    return Counter(first=int(pairs[0] in differences), any=int(bool(differences)),
                   repeated=int(any(a==b and a in differences for a,b in zip(pairs[::2],pairs[1::2],strict=True))),
                   stable=int(bool(differences) and len(set(pairs))==1),
                   competing=int(len(differences)>1), incomplete=int(None in pairs))


def crossed_menu(h):
    """Use each cyclic order as a separate case, including undispatched slots."""
    factors = dict(view=["plain","domain"],copy=["selected","repeat"])
    arms = ["/".join(pair) for pair in product(*factors.values())]
    source = h.revision
    rows = [r for r in h.rows() if r["kind"]=="reading" and r["facts"]["arm"]!="status"]
    for r in rows:
        f = r["facts"]
        facts = {k:f[k] for k in ("item","model","order")}
        facts["slot"] = f["view"]+"/"+f["arm"]
        gaps = {}
        if "parent" in f:
            facts["parent"] = f["parent"]
        else:
            gaps["parent"] = r["gaps"]["parent"]
        h.add("menu/"+r["id"],"menu",source,mode="derived",facts=facts,gaps=gaps,
              links=[("from",r["id"],"planned reading")])
    w = h.watch_patterns(kind="menu",by=["item","model","order"],arm="slot",arms=arms,measure="parent")
    for result in w.crossed(factors)["factors"]:
        print("Commons Pool",result["field"],result["edges"],"· cases",result["cases"])
        for d in result["directions"]:
            if d["left"]!=d["right"]:
                print(" ",d["left"],"→",d["right"],d["edges"],"· example",*d["ids"])


def pool():
    h = pool_status.inventory(pool_status.RECEIPTS.read_bytes(), pool_status.PIN)
    watch = h.watch_pairs(kind="reading", by=["item","model","order","arm"], arm="view",
                          left="plain", right="domain", measure="parent")
    menu = pool_status.trial.RECORDS
    orders = [list(menu[j:]+menu[:j]) for j in range(len(menu))]
    print("Commons Pool", h.revision)
    print("Plain / domain · plan first, replay first, coverage first · selected and repeat in each")
    totals = Counter()
    for (item,_),(_,model) in product(pool_status.trial.CASES,pool_status.trial.CLIENTS):
        key = dict(item=item,model=model)
        pairs = list(reports(watch,key,orders,["selected","repeat"]))
        totals.update(summarize(pairs))
        print(item,model,*("/".join(pair) if pair else "—" for pair in pairs))
        for j,order in enumerate(orders):
            if not any(a and a[0]!=a[1] for a in pairs[2*j:2*j+2]):
                continue
            row = watch.case(dict(key,order=order,arm="selected"))
            for side in ("left","right"):
                facts = h[row[side][0]["id"]]["facts"]
                print(" ",facts["view"],facts["lookup"],facts["route"],"·",order[0],"first")
    print("Six case and client combinations",dict(totals))
    crossed_menu(h)


def old_cases():
    """Recover the earlier votes independently of the Duet selection."""
    prior = run_path(str(HERE.parent/"crossing-study/quick.py"))
    index,rows = prior["load"]()
    print("Crossing", index["revision"])
    cases = {}
    for story,t in index["stories"].items():
        if "path" not in t:
            continue
        i = int(story[-4:])-1
        grades,ids,paths,_,_ = prior["describe"](rows,t,i)
        books = [paths[a][-1]["last"] for a in ("brief","file")]
        a,b = [prior["majority"](rows,grades[k]) for k in books]
        pick = prior["code"](rows,t["final"])
        require(pick in ("1","2","3") and "?" not in (a,b),"unclear earlier verdict")
        same = ids[books[0]]==ids[books[1]]
        if same:
            label = "identical writing"
        elif a==b:
            label = "equal majorities"
        else:
            require((a,b)==("YES","NO"),"unexpected earlier split")
            label = "Brief alone YES, ballot "+t["order"][int(pick)-1]
        # Duet assigns the first seat in each neighboring trio.
        keys = [grades[k][0] for k in books]
        grades = [prior["code"](rows,k) for k in keys]
        require(set(grades)<={"YES","NO"},"unclear prior grade")
        cases[story] = books,same,label,"".join(v[0] for v in grades),[rows[k][0] for k in keys]
    return cases


def pelican(show_all):
    from quick import load
    old = old_cases()
    index,rows = load()
    require(len(index["cases"])==len(old)==54 and {c["id"] for c in index["cases"]}==set(old),
            "selection differs from Crossing")
    print("Duet",index["revision"])
    orders = ["direct","reverse"]
    repeats = ["first","second"]
    slots = list(product(["retell","reread"],orders,repeats))
    h = Ledger()
    totals,seats = {},{}
    for stage,names in (("before","BF"),("after","SE")):
        print(stage,"· retell / reread · direct twice then reversed twice · B Brief, F File, S start, E end")
        watch = h.watch_pairs(kind=stage, by=["story","order","arm"], arm="question",
                              left="retell", right="reread", measure="pick")
        for case in sorted(index["cases"],key=lambda c:c["id"]):
            story = case["id"]
            i = int(story[-4:])-1
            before,same,label,seat,prior_lines = old[story]
            shape = rows[case["final"]][1]["identities"]
            keys = before+[f"aduetedit{j}-{i}" for j in range(1,len(shape)-1)]
            ids = dict(zip(keys,shape,strict=True))
            require(case["before"]==before and (shape[0]==shape[1])==same,
                    "different starting manuscripts")
            if stage=="after":
                x,y = case["after"]
                label = "identical writing" if ids[x]==ids[y] else "different writing"
            lines = []
            for j,(question,order,arm) in enumerate(slots,1):
                k = f"duet{stage}{j}-{i}"
                line,row = rows[k]
                lines.append(line)
                facts = dict(story=story,order=order,arm=arm,question=question)
                code = row["code"]
                require(code in ("1","2","?"),"unexpected ballot")
                gap = {}
                if code=="?":
                    gap["pick"] = "unclear position"
                else:
                    facts["pick"] = (names if order=="direct" else names[::-1])[int(code)-1]
                h.add(k,stage,f"duet.csv:{line}",mode="derived",facts=facts,gaps=gap)
            pairs = list(reports(watch,dict(story=story),orders,repeats))
            counts = summarize(pairs)
            counts["stories"] = 1
            for direction in (names,names[::-1]):
                counts[direction] = pairs.count(tuple(direction))
            totals.setdefault((stage,label),Counter()).update(counts)
            selected = stage=="before" and seat[0]!=seat[1]
            if selected:
                # Keep this question answerable even if its rereading partner is missing.
                picks = [h[f"duetbefore{j}-{i}"]["facts"].get("pick") for j in range(1,5)]
                target = names[seat.index("Y")]
                matches = "incomplete" if None in picks else picks.count(target)
                group = "equal" if label=="equal majorities" else "different"
                seats.setdefault(group,Counter())[matches] += 1
            if show_all or selected or label.startswith("Brief") or counts["stable"] or counts["competing"]:
                print(story,label,*("".join(p) if p else "—" for p in pairs),"· duet.csv lines",*lines)
                if stage=="before":
                    print("  Seat",seat,"· crossing.csv lines",*prior_lines)
            if i==529 and stage=="before":
                print("Forecast for 0530", "unresolved" if None in pairs else
                      "failed" if counts["BF"]==4 else "held")
    print("Two-letter codes count pairs. Other fields count stories.")
    for key,counts in sorted(totals.items()):
        print(*key,dict(counts))
    for group,counts in seats.items():
        print("Earlier majorities",group,"· retell votes for the seat’s sole YES",dict(counts))


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--all",action="store_true",help="show all scheduled report pairs and lines")
    args = parser.parse_args()
    pelican(args.all)
    pool()
