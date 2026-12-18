"""Check which shared mistakes a lookup could reach, before grading the replies."""
from collections import Counter
from fractions import Fraction
from quick import ballot, load, reports, requests, result

DISPUTE = "dispute"
MISTAKE = "shared mistake"
AGREE = "correct agreement"
UNCLEAR = "unclassified"


def compare(c):
    truth = ballot(c)
    x,y = (r[2] for r in c["prior"][:2])
    if "?" in x+y+truth:
        return [UNCLEAR]*8
    return [DISPUTE if a!=b else MISTAKE if a!=v else AGREE
            for a,b,v in zip(x,y,truth,strict=True)]


def examine(index,rows):
    groups = ("forecast","other clear","unclear")
    counts = {g:Counter() for g in groups}
    paired,missing,extra = Counter(),Counter(),Counter()
    for c in index["cases"]:
        truth = ballot(c)
        kinds = compare(c)
        g = ("unclear" if UNCLEAR in kinds else
             "forecast" if DISPUTE in kinds and MISTAKE in kinds else "other clear")
        totals = counts[g]
        sought = requests(c,rows)
        opened = {int(n)-1 for n in sought.values() if n!="?"}
        unknown = list(sought.values()).count("?")
        totals["stories"] += 1
        totals["invalid"] += unknown
        for kind in set(kinds):
            hit = sum(kinds[j]==kind for j in opened)
            totals[kind,"all"] += kinds.count(kind)
            totals[kind,"opened"] += hit
            # A missing reference could duplicate a hit, or reach any unopened ballot.
            totals[kind,"upper"] += min(hit+unknown,kinds.count(kind))
        if len(opened)==1 and not unknown:
            j, = opened
            other = j^1  # Duet repeated each question and order twice in adjacent slots.
            extra["duplicate"] += 1
            extra[kinds[other]] += 1
            extra["changed vote"] += truth[j]!=truth[other]
            print(c["id"],"both chose",j+1,kinds[j],"· paired vote",other+1,kinds[other],
                  "·",truth[j],"→",truth[other])
        raw = {}
        for display,role,copy,k in reports(c):
            code = rows[k][1]["code"]
            state = result(truth,sought[role],code)
            if state=="no ballot":
                missing[display,code] += 1
                continue
            if code=="UNKNOWN":
                state = "abstain"
            totals[display,state] += 1
            if display=="raw":
                raw[role,copy] = state
            else:
                paired[raw[role,copy],state] += 1
    for g,v in counts.items():
        print(g,v["stories"],"stories ·",v["invalid"],"invalid lookups")
        for k in (DISPUTE,MISTAKE,AGREE,UNCLEAR):
            if v[k,"all"]:
                print(k,v[k,"opened"],"of",v[k,"all"],"· possible maximum",v[k,"upper"])
        for display in ("raw","named"):
            print(display,*[f"{v[display,k]} {k}" for k in ("correct","wrong","abstain","unclear")])
    v = counts["forecast"]
    def gap(a,b):
        return Fraction(v[DISPUTE,a],v[DISPUTE,"all"])-Fraction(v[MISTAKE,b],v[MISTAKE,"all"])
    lo,hi = gap("opened","upper"),gap("upper","opened")
    print(f"Disputes minus shared mistakes · {float(lo):+.2%} to {float(hi):+.2%}")
    print("Forecast supported" if lo>0 else "Forecast defeated" if hi<=0 else "Direction open")
    print("Raw → Named on valid lookups, matched on story, worker and copy")
    for (a,b),n in sorted(paired.items()):
        print(a,"→",b,n)
    for (display,code),n in sorted(missing.items()):
        print("No ballot",display,code,n)
    print("If both chose the same vote, what else could we show?",dict(sorted(extra.items())))


if __name__=="__main__":
    examine(*load())
