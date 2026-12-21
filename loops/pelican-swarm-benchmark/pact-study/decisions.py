"""Compare demands on the same and different spreads before reading the worker votes."""
from collections import Counter
from fractions import Fraction
from itertools import product

from quick import load, reports

SAME, DIFFERENT = "Same spread", "Different spreads"
GROUPS = (SAME, DIFFERENT, "Identical text", "Unavailable")
ARMS = ("plain","card")
PEERS = ("critic","defender")


def group(c):
    if c["identical"]:
        return "Identical text"
    if c["changed"] is None:
        return "Unavailable"
    a,b = c["prior"]["target"],c["prior"]["protect"]
    if "?" in (a,b):
        return "Unavailable"
    return SAME if a==b else DIFFERENT


def bounds(v,kind):
    p,q = v["plain",kind],v["card",kind]
    return q-p-v["plain",kind,"gap"],q-p+v["card",kind,"gap"]


def examine(index,rows):
    counts = {g:Counter() for g in GROUPS}
    for c in index["cases"]:
        g = group(c)
        v = counts[g]
        v["stories"] += 1
        lost = g in (SAME,DIFFERENT) and int(c["prior"]["protect"]) in c["changed"]
        v["lost"] += lost
        code = {(arm,peer,n):rows[k][1]["code"] for arm,peer,n,k in reports(c)}
        print(c["id"],g,"·",*("".join(code[a,p,n][0] for n in (1,2))
              for a,p in product(ARMS,PEERS)))
        for arm in ARMS:
            for j,k in product((1,2),repeat=2):
                x,y = code[arm,"critic",j],code[arm,"defender",k]
                kind = "matched" if j==k else "swapped"
                if "?" in (x,y):
                    v[arm,kind,"gap"] += 1
                else:
                    v[arm,kind] += x!=y
            for peer in PEERS:
                x,y = (code[arm,peer,n] for n in (1,2))
                if "?" in (x,y):
                    v[arm,"repeat","gap"] += 1
                else:
                    v[arm,"repeat"] += x!=y
                if lost:
                    for answer in (x,y):
                        v[arm,peer] += answer=="KEEP"
                        v[arm,peer,"gap"] += answer=="?"
    for g,v in counts.items():
        print(g,v["stories"],"stories ·",2*v["stories"],"pairs per display")
        for kind in ("matched","swapped","repeat"):
            print(kind,*[f'{a} {v[a,kind]} ({v[a,kind,"gap"]} unclear)' for a in ARMS],
                  "· possible change",*bounds(v,kind))
        if v["lost"]:
            print(v["lost"],"changed protected spread · KEEP votes by critic and defender")
            for arm in ARMS:
                print(arm,*[v[arm,p] for p in PEERS])
            x,y = (bounds(v,p) for p in PEERS)
            print("Defender change minus critic change",y[0]-x[1],"to",y[1]-x[0])

    def rate(g,kind):
        v = counts[g]
        return [Fraction(n,2*v["stories"]) for n in bounds(v,kind)]

    for kind in ("matched","swapped","repeat"):
        left,right = rate(SAME,kind),rate(DIFFERENT,kind)
        lo,hi = left[0]-right[1],left[1]-right[0]
        print(f"{kind} · changes per 100 pairs, same minus different · {float(lo*100):+.2f} to {float(hi*100):+.2f}")
        if kind=="matched":
            print("Forecast supported" if lo>0 else "Forecast defeated" if hi<=0 else "Direction open")


if __name__=="__main__":
    print("First and second vote for each peer · Plain critic, defender, then Card critic, defender")
    examine(*load())
