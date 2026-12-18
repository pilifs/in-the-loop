"""Recheck fresh and incremental answers, recorded paths and direct input prefixes."""
from collections import Counter
from itertools import combinations, islice
from statistics import median
from time import perf_counter
import argparse

from review import load, QUESTION, GRADES
from itl_inference import Ledger, encode, pin, require


def incremental(h):
    # Work on a separate projection so withholding a slot cannot edit the source.
    for q in (QUESTION,GRADES):
        copy = Ledger()
        w = copy.watch_patterns(**q)
        elapsed = []
        start = perf_counter()
        for r in h.rows():
            if r["kind"]!=q["kind"]:
                continue
            k = r["id"]
            rows = dict(kind=r["kind"],source=r["source"],facts=r["facts"],gaps=r["gaps"])
            tick = perf_counter()
            copy.add(k,**rows)
            current = w.joint_agreements("prepared")
            elapsed.append((perf_counter()-tick)*1e6)
            if len(copy)==len(q["arms"])-1:
                earlier = current
                digest = pin(encode(earlier))
        require(current==copy.watch_patterns(**q).joint_agreements("prepared") and
                current["joint"]==h.watch_patterns(**q).joint_agreements("prepared")["joint"],
                "different incremental answer")
        require(earlier["joint"][0]["pattern"][-1]=="absent" and pin(encode(earlier))==digest,
                "earlier comparison changed")
        copy.add("duplicate/"+k,**rows)
        require(w.joint_agreements("prepared")==copy.watch_patterns(**q).joint_agreements("prepared"),
                "different late duplicate")
        print(q["kind"],len(elapsed),"append and update µs median",round(median(elapsed),2),
              "p95",round(sorted(elapsed)[len(elapsed)*95//100],2),"seconds with verification",
              round(perf_counter()-start,2))


def routes(index,data):
    triples,expected = [],[]
    for i,c in enumerate(data["cases"]):
        if "exchange" not in c:
            continue
        x = c["exchange"]
        hearing = f"prompt/exchangegrill-{i}"
        for r in x["rounds"]:
            # Every chosen vote has a direct path to the hearing. With controls
            # included, votes 2 and 3 also feed the ballot and depend on vote 1.
            # With controls excluded, a route via the ballot requires a later
            # new manuscript on its slate. A repeated base slot cannot add one.
            new = any(later["pick"]!="base" for later in x["rounds"][r["n"]:])
            for role,votes in r["votes"].items():
                for v,k in votes.items():
                    triples.append(("post/"+k,"post/"+x["final"],hearing))
                    used = v==r["used"][role]
                    expected.append((used and r["n"]<4,used and new,used))
            for k in r["grades"].values():
                triples.append(("post/"+k,"post/"+x["final"],hearing))
                expected.append((False,False,False))
        objection = f"post/xobject1-{i}"
        for k in [x["lookup"],x["lookup"][3:],*x["opened"]]:
            triples.append(("post/"+k,objection,hearing))
            expected.append((k!=x["lookup"][3:],)*3)
    start = perf_counter()
    for filtered in (False,True):
        results = index.bypass(triples,exclude_labels=["dispatch control"] if filtered else [])["comparisons"]
        for row,(through,without_controls,bypass) in zip(results,expected,strict=True):
            if filtered:
                through = without_controls
            require((row["through"],row["bypass"])==(through,bypass),f"unexpected handoff {row}")
    print("Paths including and excluding dispatch",len(triples)*2,"ms",round(1000*(perf_counter()-start),2))


def compare(index,data,scale):
    keys = {}
    for c in data["cases"]:
        if "exchange" in c:
            for r in c["exchange"]["rounds"]:
                for slots in r["votes"].values():
                    for k in slots.values():
                        keys["prompt/"+k] = c["id"],r["n"]
    # All eight initial votes in one discussion should share every
    # input ID and field label. Different rounds must have different lists.
    pairs = combinations(keys,2)
    counts = Counter()
    start = perf_counter()
    while block:=list(islice(pairs,4096)):
        for (a,b),row in zip(block,index.prefixes(block)["comparisons"],strict=True):
            p = row["prefix"]
            same = p["left"]==p["right"]==p["labeled"]
            require(same==(keys[a]==keys[b]),f"unexpected vote inputs {a} {b}")
            counts["equal" if same else "part" if p["parents"] else "first differs"] += 1
        if not scale:
            break
    print("Vote pairs",sum(counts.values()),dict(counts),"seconds",round(perf_counter()-start,3))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary")
    parser.add_argument("--scale",action="store_true",help="compare every pair of worker voting requests")
    args = parser.parse_args()
    if args.scale and not args.binary:
        parser.error("--scale requires --binary")
    h,data = load()
    print(h.revision,len(h),"observations")
    incremental(h)
    if args.binary:
        start = perf_counter()
        with h.native(args.binary) as engine:
            engine.prefixes([("prompt/xobject1-"+str(i),"prompt/xguard1-"+str(i))
                             for i,c in enumerate(data["cases"]) if "exchange" in c][:1])
            print("First pair including indexing (s)",round(perf_counter()-start,3))
            routes(engine,data)
            compare(engine,data,args.scale)
