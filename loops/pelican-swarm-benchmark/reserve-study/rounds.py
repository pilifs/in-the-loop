"""When both peers asked to stop, what else did the recorded path contain?"""
from argparse import ArgumentParser
from collections import Counter
from quick import load, timeline


def follow(c,rows,t):
    """Use whole-book equality and aligned word labels as separate checks."""
    row = rows[c["final"]][1]
    stages = t["rounds"]
    i = int(c["id"][-4:])-1
    books = [c["prior"]["base"],*(f"rivalsdraft{a}{s}{n}0-{i}"
             for a in ("protect","change") for s in ("critic","defender") for n in (1,2)),
             *(r["edit"] for r in stages)]
    texts = dict(zip(books,row["identities"],strict=True))
    words = dict(zip(books,row["scenes"].split("+"),strict=True))
    base = words[books[0]]
    x,y = c["prior"]["target"],c["prior"]["protect"]

    def result(k):
        if "-" in (base,words[k]) or "?" in (x,y):
            return "?"
        a,b = int(x)-1,int(y)-1
        change = words[k][a]!=base[a]
        protect = words[k][b]==base[b]
        return "B" if change and protect else "C" if change else "P" if protect else "-"

    def votes(keys):
        return tuple(rows[k][1]["code"] for k in keys)

    outcomes = []
    for r in stages:
        proposal,advanced = r["edit"],r["last"]
        action = "veto" if r["kept"] else "unchanged" if texts[proposal]==texts[r["base"]] else "new"
        outcomes.append(dict(result=result(advanced),proposal=result(proposal),action=action,
                             votes=votes(r["votes"]),poll=votes(r["poll"])))
    return dict(start=result(t["start"]),submitted=result(t["last"]),rounds=outcomes,
                different=texts[t["start"]]!=texts[t["last"]],texts=texts)


def study(index,rows,earliest=1):
    cuts,counts,later = [],Counter(),Counter()
    print("Original requests · B both, C change only, P protection only, - neither, ? unavailable")
    print("Story / debate / start / proposals / winners / submission / ballot / ruling / first early stop")
    for c in index["cases"]:
        t = timeline(c,rows)
        r = follow(c,rows,t)
        turns = r["rounds"]
        stop = next((n for n,v in enumerate(turns,1)
                     if earliest<=n<4 and v["poll"]==("DONE","DONE")),None)
        counts["crews"] += 1
        counts["ballot "+t["pick"]] += 1
        counts["different submission"] += r["different"]
        counts["supervisor "+t["ruling"]] += 1
        counts["at seven with more requested"] += len(turns)==7 and turns[-1]["poll"]==("MORE","MORE")
        for v in turns:
            counts[v["action"]] += 1
            counts["split"] += set(v["votes"][:2])=={"KEEP","TAKE"}
            counts["both want more"] += v["poll"]==("MORE","MORE")
        print(c["id"][-4:],c["shown"],r["start"],"".join(v["proposal"] for v in turns),
              "".join(v["result"] for v in turns),r["submitted"],t["pick"],t["ruling"],stop or "·")
        if stop:
            cuts.append((c,t,r,stop))
    print("Recorded",dict(counts))
    print("If two DONE votes could stop rounds",earliest,"through 3, these ballots would need fresh inputs")
    print("Story / poll lines / unsupported ballot / later rounds / later changes accepted / fifth round / final choice")
    for c,t,r,n in cuts:
        changes = sum(s["action"]=="new" for s in r["rounds"][n:])
        reached = len(r["rounds"])>=5
        options = ("start","early winner","other")
        ids = [r["texts"][k] for k in (t["start"],t["rounds"][n-1]["last"])]
        submitted = r["texts"][t["last"]]
        choice = "both" if ids==[submitted]*2 else options[ids.index(submitted) if submitted in ids else 2]
        print(c["id"][-4:],*(rows[k][0] for k in t["rounds"][n-1]["poll"]),c["final"],
              len(r["rounds"])-n,changes,reached,choice)
        later["crews"] += 1
        later["rounds"] += len(r["rounds"])-n
        later["changes accepted"] += changes
        later["reached five"] += reached
        later["submitted outside early options"] += choice=="other"
    print("After those polls on the recorded path",dict(later))
    print("No ballot, supervisor decision or reader response is inferred on a shortened path.")


if __name__=="__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--earliest",type=int,choices=(1,2,3),default=1)
    args = p.parse_args()
    study(*load(),earliest=args.earliest)
