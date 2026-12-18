"""Inspect the first changed handoff, re-votes and blind readings on every crew."""
from collections import Counter
from quick import ARMS, OPENING, load, match, timeline


def compare(c,t,rows,arm):
    a,b = [t["branches"][k] for k in ("plain",arm)]
    n = ARMS.index(arm)
    groups = rows[c["final"]][1]["comparisons"].split("+")
    delta = []
    for step,group in zip(OPENING,groups[:8],strict=True):
        initial,success,answer,reason = [group[j]!=group[j+n] for j in range(0,12,3)]
        delta.append("I" if initial else "T" if success else "A" if answer else "R" if reason else ".")
    changed = a["books"]!=b["books"]
    switched = a["books"].index(a["start"])!=b["books"].index(b["start"])
    return changed,switched,"".join(delta)


def report():
    index,rows = load()
    trials = [(c,timeline(c,rows)) for c in index["cases"]]
    print("Opening steps",*OPENING)
    print("First difference per step · I initial request / T retry / A choice / R reason / . none")
    print("Same ordered nominations in each pair are marked =, replacements +, winner switches *")
    print("Story · Repeat vs Plain · Swap vs Plain · Blind replies Plain / Repeat / Swap")
    changes,first,reads,blind = Counter(),Counter(),Counter(),Counter()
    for c,t in trials:
        line = [c["id"][-4:]]
        for arm in ARMS[1:]:
            changed,switched,delta = compare(c,t,rows,arm)
            changes[arm,changed,switched] += 1
            first[arm,changed,delta[:2]] += 1
            line.extend(["+" if changed else "=",delta,"*" if switched else "."])
        for arm in ARMS:
            b = t["branches"][arm]
            votes = "".join(rows[k][1]["code"][0] for k in b["reads"])
            reads[arm,votes] += 1
            line.append(votes)
            if c["prior"]["target"]!=c["prior"]["protect"]:
                blind[match(c,b["start"]),votes] += 1
        print(*line)
    for label,counts in (("Debate / replaced / changed winning slot",changes),
                         ("Debate / replaced / first two challenges",first),
                         ("Debate / readings",reads),("Distinct positions / winning match / readings",blind)):
        print(label)
        for key,n in counts.items():
            print(*key,n)


if __name__=="__main__":
    report()
