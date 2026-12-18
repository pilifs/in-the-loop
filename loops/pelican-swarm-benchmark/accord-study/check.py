"""Verify the portable comparison, missing votes, blind inputs and native routes."""
from argparse import ArgumentParser
from collections import Counter
from statistics import median
from time import perf_counter

from review import load, view, QUESTION, policy
import choices
from itl_inference import Ledger, encode, require
from quick import describe, load as quick_load, majority


def check_compact(h,data):
    index,rows = quick_load()
    require(h.revision==index["revision"],"unexpected quick view revision")
    for i,c in enumerate(data["cases"]):
        if "accord" not in c:
            require(c["id"] not in index["stories"],"unobserved debate")
            continue
        t = c["accord"]
        books,ids,paths,repeats = describe(rows,index["stories"][c["id"]],i)
        for a,path in paths.items():
            for r,d in zip(path,t[a],strict=True):
                require((r["last"],r["kept"],r["votes"],r["polls"])==
                        (d["last"],d["kept"],[d[s] for s in ("left","right","chair")],
                         [d["critic"],d["defender"]]),"different worker decision")
            for step,n in (("first",0),("second",1),("terminal",-1)):
                f = h[f"accord/{step}/{a}/{c['id']}"]["facts"]
                book = path[n]["last"]
                require(ids[book]==str(f["identity"]),"wrong version")
                for field,keys in (("majority",books[book]),("repeat",repeats[a] if n==-1 else [])):
                    require(majority(rows,keys)=={None:"?",True:"YES",False:"NO"}[f.get(field)],
                            "different outside verdict")
    policies = choices.compare(index,rows)
    for (opening,later),totals in policies.items():
        check = Counter()
        for c in data["cases"]:
            t = c.get("accord")
            if not t:
                continue
            one,two = t["vote"][:2]
            def keep(r,rule):
                return policy.decide(rule,*(data["events"][r[k]]["code"]=="KEEP" for k in ("left","right","chair")))
            if keep(one,opening)!=one["kept"]:
                check["unknown"] += 1
                continue
            same = keep(two,later)==two["kept"]
            check["changed"] += not same
            if keep(two,later):
                keys = t["grades"] if one["kept"] else one["grades"]
            else:
                keys = two["grades"]
            check[view.prior.majority([data["events"][k]["code"] for k in keys])] += 1
        require(all(totals[k]==check[k] for k in ("unknown","changed","YES","NO","?")) and
                totals["low"]<=totals["high"],"different local choices")
    print(len(policies),"rules checked for round two")
    print("Compact view matches each advanced version, decision and verdict")


def incremental(h,data):
    q = dict(QUESTION,where=dict(step="terminal"))
    stream = Ledger()
    watch = stream.watch_patterns(**q)
    fields = ["repeat","agreed"]
    watch.sensitivity(fields)
    elapsed = []

    def append(row):
        start = perf_counter()
        stream.add(row["id"],row["kind"],row["source"],facts=row["facts"],gaps=row["gaps"])
        now = watch.sensitivity(fields)
        elapsed.append((perf_counter()-start)*1e6)
        return now

    def check(snapshot):
        require(snapshot==stream.watch_patterns(**q).sensitivity(fields),"different sensitivity")
        require(watch.answer()==stream.patterns(**q),"different comparison")

    withheld = None
    for c in data["cases"]:
        if "accord" not in c:
            continue
        for a in view.accord.ARMS:
            row = h[f"accord/terminal/{a}/{c['id']}"]
            if withheld is None and a=="vote" and "majority" in row["facts"]:
                withheld = row
            else:
                append(row)
    before = watch.sensitivity(fields)
    frozen = encode(before)
    check(before)
    restored = append(withheld)
    check(restored)
    def counts(result):
        return [(cell["values"],cell["cases"]) for cell in result["cells"]]
    require(counts(restored)==counts(h.watch_patterns(**q).sensitivity(fields)),"wrong restored counts")
    late = append(dict(withheld,id="late",facts={k:v for k,v in withheld["facts"].items() if k!="repeat"},
                       gaps={"repeat":"unobserved new reading"}))
    check(late)
    require(frozen==encode(before) and late["cases"]["unresolved"]>restored["cases"]["unresolved"],
            "late duplicate did not withdraw a resolved case")
    print("Withheld",withheld["id"],before["cases"],"restored",restored["cases"],"late duplicate",late["cases"])
    print(len(elapsed),"updates with sensitivity µs median",round(median(elapsed),2),
          "p95",round(sorted(elapsed)[len(elapsed)*95//100],2))


def routes(engine,data):
    checks = []
    for i,c in enumerate(data["cases"]):
        if "accord" not in c:
            continue
        t = c["accord"]
        ballot = "post/"+t["final"]
        panel = f"prompt/accordgrill-{i}"
        tests = [*t["grades"],*t["repeat"]["vote"],*t["repeat"]["adopt"]]
        for a in view.accord.ARMS:
            for r in t[a]:
                if a=="adopt" or r["n"]>1:
                    tests.extend(r["grades"])
                # Both arguments and each vote reached the decision to reopen.
                for s in ("casekeep","casetake"):
                    checks.append((("post/"+r[s],"post/"+r["chair"],"prompt/"+r["critic"]),True,True))
            # Final worker votes can control which text is read. Their words
            # never reach this new outside reader through the manuscript.
            chair = "post/"+t[a][-1]["chair"]
            for k in t["repeat"][a]:
                checks.append(((chair,"prompt/"+k,"post/"+k),False,None if a=="vote" or len(t[a])==2 else False))
        checks.extend((("post/"+k,ballot,panel),False,False) for k in tests)
    for exclude in ([],["dispatch control"]):
        actual = engine.bypass([q for q,_,_ in checks],exclude_labels=exclude)["comparisons"]
        for row,(q,via,around) in zip(actual,checks,strict=True):
            require((row["through"],row["bypass"])==(via,not exclude if around is None else around),
                    f"wrong paths {q}")
    print("Paths with and without dispatch",len(checks)*2)


def across_history(engine,h):
    """Check a whole-history join independently by indexing exact input sequences."""
    from itl_inference import DEPENDENCIES
    targets = [[],[]]
    signatures = [Counter(),Counter()]
    for row in h.rows():
        if row["kind"]!="prompt":
            continue
        j = int(row["source"].startswith("accord.csv:"))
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
    start = perf_counter()
    h,data = load()
    print(h.revision,len(h),"observations rebuilt in",round(perf_counter()-start,3),"seconds")
    check_compact(h,data)
    incremental(h,data)
    if args.binary:
        start = perf_counter()
        with h.native(args.binary) as engine:
            first = next(c["accord"] for c in data["cases"] if "accord" in c)
            sides = [["prompt/"+first["vote"][0][s]] for s in ("left","right")]
            require("same" in engine.input_changes(*sides)["changes"],"different advocacy inputs")
            print("First comparison including indexing (s)",round(perf_counter()-start,3))
            routes(engine,data)
            across_history(engine,h)
