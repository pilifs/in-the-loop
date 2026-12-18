"""Verify the small handoff, changed answers, input differences and disclosure paths."""
from argparse import ArgumentParser
from collections import Counter
from statistics import median
from time import perf_counter

from review import load, view, QUESTION
from itl_inference import Ledger, encode, require
from quick import differences, describe, load as quick_load, majority


def check_compact(h,data):
    index,rows = quick_load()
    require(h.revision==index["revision"],"unexpected quick view revision")
    initial = dict(differences(index,rows))
    for i,c in enumerate(data["cases"]):
        if "charter" not in c:
            require(c["id"] not in index["stories"],"unobserved debate")
            continue
        t = c["charter"]
        books,ids,paths,repeats = describe(rows,index["stories"][c["id"]],i)
        match = initial[c["id"]]
        left,right = (t[a][0] for a in view.charter.ARMS)
        codes = [data["events"][r["memo"]]["code"] for r in (left,right)]
        require(match["advice"]==(None if "?" in codes else codes[0]!=codes[1])
                and match["submission"]==(left["last"]!=right["last"])
                and match["text"]!=h[f"charter/reopen/marks/{c['id']}"]["facts"]["same_text"],
                "different opening counts")
        require(books==t["grades"] and repeats==t["repeat"],"different panels")
        for a,path in paths.items():
            for r,d in zip(path,t[a],strict=True):
                polls = [d["critic"],d["defender"]] if d["n"] else []
                require((r["last"],r["kept"],r["votes"],r["polls"])==
                        (d["last"],d["kept"],[d[s] for s in view.charter.VOTERS],polls),
                        "different worker decision")
            for step,n in (("reopen",0),("first",1),("terminal",-1)):
                f = h[f"charter/{step}/{a}/{c['id']}"]["facts"]
                book = path[n]["last"]
                require(ids[book]==str(f["identity"]) and f["reversed"]==(path[0]["last"]!=t["old"]),
                        "wrong version")
                for field,keys in (("majority",books[book]),("repeat",repeats[book])):
                    require(majority(rows,keys)=={None:"?",True:"YES",False:"NO"}[f.get(field)],
                            "different outside verdict")
    print("Compact view matches each advanced version, decision and verdict")


def routes(engine,data):
    checks = []
    for i,c in enumerate(data["cases"]):
        if "charter" not in c:
            continue
        t = c["charter"]
        ballot = "post/"+t["final"]
        panel = f"prompt/chartergrill-{i}"
        for a in view.charter.ARMS:
            first = t[a][0]
            memo = "post/"+first["memo"]
            for k in t["grades"][t["base"]]+t["grades"][t["proposal"]]:
                # Both paths use this source, in different forms. Only the
                # supervisor has a second route through the other memo.
                for s in (first["left"],first["right"],t[a][1]["ask"]):
                    checks.append((("post/"+k,memo,"prompt/"+s),True,False))
                checks.append((("post/"+k,memo,panel),True,True))
        for book in t["grades"]:
            hidden = t["repeat"][book].copy()
            if book not in (t["base"],t["proposal"]):
                hidden.extend(t["grades"][book])
            checks.extend((("post/"+k,ballot,panel),False,False) for k in hidden)
    for exclude in ([],["dispatch control"]):
        actual = engine.bypass([q for q,_,_ in checks],exclude_labels=exclude)["comparisons"]
        for row,(q,via,around) in zip(actual,checks,strict=True):
            require((row["through"],row["bypass"])==(via,around),f"wrong paths {q}")
    print("Paths with and without dispatch",len(checks)*2)


def input_differences(engine,data,copies=2500):
    """Check the treatment, the intermediary and two kinds of repeat."""
    from itertools import chain, repeat
    pairs = []
    for c in data["cases"]:
        if "charter" not in c:
            continue
        t = c["charter"]
        m,n = t["marks"][0],t["notes"][0]
        pairs.extend([("prompt/"+a,"prompt/"+b) for a,b in (
            (m["memo"],n["memo"]),(m["left"],n["left"]),(m["left"],m["right"]),
            (t["grades"][t["base"]][0],t["repeat"][t["base"]][0]))])
    result = engine.input_diffs(pairs)
    items = result["comparisons"]
    for i in range(0,len(items),4):
        memo,vote,peers,read = (row["diff"] for row in items[i:i+4])
        require(memo["change"]=="relabeled" and memo["suffix"]==0
                and memo["left"]["width"]==memo["right"]["width"]==6,"wrong disclosure interval")
        l,r = memo["left"]["first"],memo["right"]["first"]
        ordinal = str(memo["prefix"]+1)
        require(l["id"]==r["id"] and l["label"]==ordinal+" choice" and r["label"]==ordinal+" review",
                "wrong first disclosure")
        require(vote["change"]=="replaced" and vote["left"]["width"]==vote["right"]["width"]==1
                and vote["suffix"]==0 and ["prompt/"+vote[side]["first"]["id"].removeprefix("post/")
                                           for side in ("left","right")]==items[i]["targets"],
                "wrong first forwarded message")
        require(peers["change"]==read["change"]=="same","different direct dependencies on repeats")
    print("Paired requests",len(items),result["changes"])
    start = perf_counter()
    scaled = engine.input_diffs(chain.from_iterable(repeat(pairs,copies)),counts=True)
    seconds = perf_counter()-start
    expected = {k:dict(v,pairs=v["pairs"]*copies) for k,v in result["changes"].items()}
    require(scaled==dict(revision=result["revision"],pairs=len(items)*copies,changes=expected),
            "different streamed counts")
    print("Repeated queries over the same recorded pairs",scaled["pairs"],"seconds",round(seconds,4))


def incremental(h,data):
    q = dict(QUESTION,measure="majority",where=dict(step="terminal"))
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
        if "charter" not in c:
            continue
        for a in view.charter.ARMS:
            row = h[f"charter/terminal/{a}/{c['id']}"]
            if withheld is None and a=="notes" and "majority" in row["facts"]:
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
        j = int(row["source"].startswith("charter.csv:"))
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
            first = next(c["charter"] for c in data["cases"] if "charter" in c)
            sides = [["prompt/"+first["notes"][0][s]] for s in ("left","right")]
            require("same" in engine.input_changes(*sides)["changes"],"different memo response inputs")
            print("First comparison including indexing (s)",round(perf_counter()-start,3))
            routes(engine,data)
            input_differences(engine,data)
            across_history(engine,h)
