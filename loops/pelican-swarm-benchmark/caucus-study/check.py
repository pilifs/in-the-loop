"""Verify the small handoff, changed answers, input differences and disclosure paths."""
from argparse import ArgumentParser
from collections import Counter
from statistics import median
from time import perf_counter

from review import load, view, QUESTION
from itl_inference import Ledger, encode, require
from quick import differences, describe, load as quick_load, majority
import barriers


def check_compact(h,data):
    index,rows = quick_load()
    require(h.revision==index["revision"],"unexpected quick view revision")
    initial = dict(differences(index,rows))
    for i,c in enumerate(data["cases"]):
        if "caucus" not in c:
            require(c["id"] not in index["stories"],"unobserved debate")
            continue
        t = c["caucus"]
        books,ids,paths,repeats = describe(rows,index["stories"][c["id"]],i)
        match = initial[c["id"]]
        left,right = (t[a][0] for a in view.caucus.ARMS)
        require(match["initial"]==[left["initial_keep"],right["initial_keep"]]
                and match["binding"]==(left["last"]!=right["last"])
                and match["retried"]==t["retried"]
                and match["text"]!=h[f"caucus/reopen/closed/{c['id']}"]["facts"]["same_text"],
                "different opening counts")
        require(books==t["grades"] and repeats==t["repeat"],"different panels")
        for a,path in paths.items():
            r,d = path[0],t[a][0]
            require((r["last"],r["kept"],r["votes"])==
                    (d["last"],d["kept"],[d[s] for s in view.caucus.VOTERS]),
                    "different worker decision")
            for step,n in (("reopen",0),("first",1)):
                f = h[f"caucus/{step}/{a}/{c['id']}"]["facts"]
                book = path[n]["edit" if n else "last"]
                require(ids[book]==str(f["identity"]) and f["reversed"]==(path[0]["last"]!=t["old"]),
                        "wrong version")
                for field,keys in (("majority",books[book]),("repeat",repeats[book])):
                    require(majority(rows,keys)=={None:"?",True:"YES",False:"NO"}[f.get(field)],
                            "different outside verdict")
    print("Compact view matches each binding decision, proposal and verdict")
    missing = set(data["caucusMissing"])
    for scope in barriers.SCOPES:
        for needs in barriers.NEEDS:
            result = barriers.evaluate(index,rows,scope,needs)
            groups = {}
            for c in data["cases"]:
                if "caucus" not in c:
                    continue
                for a in view.caucus.ARMS:
                    r = c["caucus"][a][1]
                    keys = {r["casekeep"],r["casetake"]}
                    if needs=="all":
                        keys.update(c["caucus"]["grades"][r["edit"]],c["caucus"]["repeat"][r["edit"]])
                    groups[c["id"],a] = keys & missing
            for row in result["paths"]:
                target = row["story"],row["arm"]
                expected = set().union(*(blocked for k,blocked in groups.items() if
                                         scope=="studio" or k==target or scope=="crew" and k[0]==target[0]))
                require(expected==set(row["missing"]),"different required replies")
            print(scope,needs,result["eligible"],"paths with inputs",result["both"],"paired crews")


def routes(engine,data):
    """Check distinct direct and indirect paths, including after a handoff."""
    checks = []
    for i,c in enumerate(data["cases"]):
        if "caucus" not in c:
            continue
        t = c["caucus"]
        require(t["final"] is None,"unexpected ballot")
        panel = "prompt/"+t["open"][1]["edit"]
        memo = "post/"+t["open"][0]["memo"]
        for k in t["grades"][t["base"]]+t["grades"][t["proposal"]]:
            for a in view.caucus.ARMS:
                # Open gets two additional paths outside the original memo.
                first = t[a][0]
                for s in (first["scout"],first["guard"],first["judge"],t[a][1]["ask"]):
                    checks.append((("post/"+k,memo,"prompt/"+s),True,a=="open"))
            checks.append((("post/"+k,memo,panel),True,True))
        for book in t["grades"]:
            hidden = t["repeat"][book].copy()
            if book not in (t["base"],t["proposal"]):
                hidden.extend(t["grades"][book])
            checks.extend((("post/"+k,memo,panel),False,False) for k in hidden)
    for exclude in ([],["dispatch control"]):
        actual = engine.bypass([q for q,_,_ in checks],exclude_labels=exclude)["comparisons"]
        for row,(q,via,around) in zip(actual,checks,strict=True):
            require((row["through"],row["bypass"])==(via,around),f"wrong paths {q}")
    print("Paths with and without dispatch",len(checks)*2)


def disclosure(engine,h,data):
    """Inspect all the new requests, including every author, reader and supervisor."""
    sources,expected,controls = [],{},[]
    for c in data["cases"]:
        if "caucus" not in c:
            continue
        t = c["caucus"]
        reports = ["post/"+k for book in (t["base"],t["proposal"]) for k in t["grades"][book]]
        for readings in (t["grades"],t["repeat"]):
            sources.extend("post/"+k for group in readings.values() for k in group)
        for j,s in enumerate(("scout","guard")):
            x,y = ["prompt/"+t[a][0][s] for a in view.caucus.ARMS]
            old = "prompt/"+t["original"][j]
            controls.extend([(old,x),(x,y)])
            pos = len(h[old]["links"])-1
            expected[y] = [dict(id=k,position=n,label=f"{n+1} review") for n,k in enumerate(reports,pos)]
    targets = [r["id"] for r in h.rows() if r["kind"]=="prompt" and r["source"].startswith("caucus.csv:")]
    start = perf_counter()
    rows = engine.occurrences(sources,targets)
    elapsed = perf_counter()-start
    unknown = {"prompt/"+k:"gap" for k in data["caucusMissing"] if not data["events"][k]["attempts"]}
    require(rows["unknown"]==unknown and {k:v for k,v in rows["occurrences"].items() if v}==expected,
            "unexpected direct appearance of a report")
    require(engine.occurrences(sources,targets,counts=True)=={k:v for k,v in rows.items() if k!="occurrences"},
            "inconsistent counts")
    print("Unobserved target inputs",len(unknown))
    print(len(rows["sources"]),"reports ×",len(targets),"requests ·",len(targets)*len(rows["sources"]),
          "possible pairs ·",len(expected),"requests saw reports ·",sum(rows["counts"].values()),
          "matches · warm seconds",round(elapsed,4))
    results = engine.input_diffs(controls)["comparisons"]
    for j in range(0,len(results),2):
        x,y = results[j]["diff"],results[j+1]["diff"]
        require(x["change"]=="same" and y["change"]=="inserted" and
                y["left"]["width"]==1 and y["right"]["width"]==7,
                "changed control or wrong insert length")
    print("Initial controls and changed prompts",len(results))


def incremental(h,data):
    q = dict(QUESTION,measure="majority",where=dict(step="first"))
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
        if "caucus" not in c:
            continue
        for a in view.caucus.ARMS:
            row = h[f"caucus/first/{a}/{c['id']}"]
            if withheld is None and a=="open" and "majority" in row["facts"]:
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


def across_history(engine,h):
    """Check a whole-history join independently by indexing exact input sequences."""
    from itl_inference import DEPENDENCIES
    targets = [[],[]]
    signatures = [Counter(),Counter()]
    for row in h.rows():
        if row["kind"]!="prompt":
            continue
        j = int(row["source"].startswith("caucus.csv:"))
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
            first = next(c["caucus"] for c in data["cases"] if "caucus" in c)
            sides = [["prompt/"+first["open"][0][s]] for s in ("scout","guard")]
            require("same" in engine.input_changes(*sides)["changes"],"different memo response inputs")
            print("First comparison including indexing (s)",round(perf_counter()-start,3))
            routes(engine,data)
            disclosure(engine,h,data)
            across_history(engine,h)
