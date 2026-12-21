"""Check repeat disagreements, disclosure paths and native comparison counts offline."""
from argparse import ArgumentParser
from collections import Counter
from itertools import combinations
from statistics import median
from time import perf_counter

from review import load, view
from itl_inference import Ledger, encode, require


def incremental(h):
    q = view.REPEATS
    copy = Ledger()
    watch = copy.watch_repeats(**q)
    elapsed = []

    def submit(row):
        start = perf_counter()
        copy.add(row["id"],row["kind"],row["source"],facts=row["facts"],gaps=row["gaps"])
        answer = watch.summary()
        elapsed.append((perf_counter()-start)*1e6)
        return answer

    initial = h.repeats(**q)
    pairs = Counter()
    for group in initial["groups"]:
        for a,b in combinations(group["records"],2):
            x,y = a["value"],b["value"]
            pairs["unresolved" if None in (x,y) else "same" if x==y else "changed"] += 1
    require(pairs==Counter(initial["pairs"]),"pair count differs from enumeration")
    # Work on a small projection, retaining the original observation IDs.
    # Withhold one member of the first conflicting pair, restore it and add
    # a late gap. The source remains fixed.
    withheld = initial["first_change"][1]
    for group in initial["groups"]:
        for row in group["records"]:
            if row["id"]!=withheld:
                submit(h[row["id"]])
    before = watch.summary()
    frozen = encode(before)
    require(watch.answer()==copy.repeats(**q),"different incomplete answer")
    held = h[withheld]
    current = submit(held)
    require(watch.answer()==copy.repeats(**q) and current["pairs"]==initial["pairs"]
            and current["cases"]==initial["cases"],"different restored answer")
    missing = {k:v for k,v in held["facts"].items() if k!=q["measure"]}
    late = submit(dict(held,id="late",facts=missing,gaps={"yes":"unknown"}))
    require(watch.answer()==copy.repeats(**q) and encode(before)==frozen and
            late["pairs"]["unresolved"]>current["pairs"]["unresolved"],"changed answer")
    print("Withheld",withheld,before["pairs"],"restored",current["pairs"],"late gap",late["pairs"])
    print(len(elapsed),"appends with repeat counts µs median",round(median(elapsed),2),
          "p95",round(sorted(elapsed)[len(elapsed)*95//100],2))


def routes(engine,data):
    checks = []
    for i,c in enumerate(data["cases"]):
        if "petition" not in c:
            continue
        t = c["petition"]
        vote = "post/"+t["final"]
        panel = f"prompt/petitiongrill-{i}"
        tests = list(t["grades"])
        for k in t["advice"]:
            old = "post/"+k
            checks.append(((old,vote,panel),t["opened"],t["opened"]))
            for key in t["petitions"]:
                checks.append(((old,"post/"+t["base"],"prompt/"+key),False,False))
            for a in view.petition.ARMS:
                first = "post/"+t[a][0]["ask"]
                given = a=="choice" and t["opened"]
                for r in t[a]:
                    checks.append(((old,first,"prompt/"+r["edit"]),given,given))
        for a in view.petition.ARMS:
            for r in t[a]:
                tests.extend(r["grades"])
        checks.extend((("post/"+k,vote,panel),False,False) for k in tests)
    for exclude in ([],["dispatch control"]):
        actual = engine.bypass([q for q,_,_ in checks],exclude_labels=exclude)["comparisons"]
        for row,(q,via,around) in zip(actual,checks,strict=True):
            require((row["through"],row["bypass"])==(via,around),f"wrong paths {q}")
    print("Paths with and without dispatch",len(checks)*2)


def compare(engine,data):
    events = data["events"]
    def inputs(k):
        e = events[k]
        return e["parents"]+([e["feedback"]] if e["feedback"] else [])
    def change(l,r):
        a,b = inputs(l),inputs(r)
        if a==b:
            return "same" if events[l]["fields"]==events[r]["fields"] else "relabeled"
        small,large = sorted((a,b),key=len)
        gap = len(large)-len(small)
        if gap and any(large[:i]+large[i+gap:]==small for i in range(len(small)+1)):
            return "inserted" if small==a else "removed"
        return "replaced"

    # Check a simpler independent algorithm within each story. Direct
    # inputs are disjoint between crews, so all other pairs replace IDs.
    arms = dict(sealed=[],choice=[])
    expected, examples, seen = Counter(),{},set()
    for c in data["cases"]:
        if "petition" not in c:
            continue
        t = c["petition"]
        records = [[k for r in t[a] for k in [r["ask"],r["defend"],r["reply"],r["terms"],r["edit"],
                                                *r["grades"],r["critic"],r["defender"]]] for a in arms]
        used = {v for branch in records for k in branch for v in inputs(k)}
        require(used.isdisjoint(seen),"cross-crew inputs")
        seen.update(used)
        for a,rows in zip(arms,records):
            arms[a].extend("prompt/"+k for k in rows)
        for l in records[0]:
            for r in records[1]:
                label = change(l,r)
                expected[label] += 1
                examples.setdefault(label,["prompt/"+l,"prompt/"+r])
    left,right = arms.values()
    expected["replaced"] += len(left)*len(right)-sum(expected.values())
    start = perf_counter()
    result = engine.input_changes(left,right)
    seconds = perf_counter()-start
    require({k:v["pairs"] for k,v in result["changes"].items()}==expected,"different distribution")
    for k,row in result["changes"].items():
        if k!="replaced":
            require(row["example"]==examples[k],"different first example")
    print("Native comparisons",result["pairs"],dict(expected),"seconds",round(seconds,4))
    print("Examples",result["changes"])


def across_history(engine,h):
    """Check a whole-history join independently by indexing exact input sequences."""
    from itl_inference import DEPENDENCIES
    targets = [[],[]]
    signatures = [Counter(),Counter()]
    for row in h.rows():
        if row["kind"]!="prompt":
            continue
        j = int(row["source"].startswith("petition.csv:"))
        targets[j].append(row["id"])
        if row["mode"] not in ("gap","opaque"):
            signatures[j][tuple((key,label) for kind,key,label,*_ in row["links"] if kind in DEPENDENCIES)] += 1
    expected = sum(n*signatures[1][key] for key,n in signatures[0].items())
    start = perf_counter()
    result = engine.input_changes(*targets)
    seconds = perf_counter()-start
    counts = {k:v["pairs"] for k,v in result["changes"].items()}
    require(sum(counts.values())==result["pairs"] and counts.get("same",0)==expected,
            "different historical input counts")
    print("Earlier × new",list(map(len,targets)),result["pairs"],counts,"seconds",round(seconds,4))
    print("Examples across history",result["changes"])


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--binary")
    args = parser.parse_args()
    h,data = load()
    print(h.revision,len(h),"observations")
    incremental(h)
    if args.binary:
        first = next(c["petition"] for c in data["cases"] if c.get("petition",{}).get("opened"))
        start = perf_counter()
        with h.native(args.binary) as engine:
            sides = [["prompt/"+first[a][0]["ask"]] for a in view.petition.ARMS]
            require("inserted" in engine.input_changes(*sides)["changes"],"missing extra assessment")
            print("First comparison including indexing (s)",round(perf_counter()-start,3))
            routes(engine,data)
            compare(engine,data)
            across_history(engine,h)
