"""Check orders, timing, comparisons and observed routes through the full inventory."""
from argparse import ArgumentParser
from collections import Counter
from statistics import median
from time import perf_counter

from review import load, view, QUESTION
from itl_inference import Ledger, encode, require
from quick import ARMS, differences, describe, load as quick_load, majority
import timing


def check_compact(h,data):
    index,rows = quick_load()
    require(h.revision==index["revision"],"different quick view revision")
    initial = dict(differences(index,rows))
    for i,c in enumerate(data["cases"]):
        if "quorum" not in c:
            require(c["id"] not in index["stories"],"unobserved debate")
            continue
        t = c["quorum"]
        books,ids,paths = describe(rows,index["stories"][c["id"]],i)
        match = initial[c["id"]]
        require(books==t["grades"] and match["same"]==t["same_opening"] and
                match["binding"]==(t["solo_keep"]!=t["kept"]),"wrong opening or panel")
        for a,path in paths.items():
            require(len(path)==len(t[a]),"wrong path length")
            for r,d in zip(path,t[a],strict=True):
                require((r["last"],r["kept"],r["votes"])==
                        (d["last"],d["kept"],[d[s] for s in ("left","right","chair")]),"wrong vote")
            for step,n in (("reopen",0),("first",1),("terminal",-1)):
                f = h[f"quorum/{step}/{a}/{c['id']}"]["facts"]
                book = path[n]["last"]
                require(ids[book]==str(f["identity"]) and
                        majority(rows,books[book])=={None:"?",True:"YES",False:"NO"}[f.get("majority")],
                        "wrong version or verdict")
                if not match["unclear"]:
                    require(f["agrees"]==(match[a]==match["lead"]) and f["changed"]==(match[a]!=match["echo"]),
                            "wrong comparison")
    print("Compact view matches each binding decision, proposal and verdict")
    for step in ("rewrite","ballot","poll"):
        snapshot = timing.evaluate(None,step)
        at = snapshot["cut_ms"]
        past = [r for r in snapshot["paths"] if r["start_ms"]<=at]
        require(snapshot["counts"]["studio"]==0 and all(not r["waiting"] or
                r["start_ms"]+1>=max(r["prerequisite_ms"].values()) for r in past),"wrong dispatch time")
        whole = timing.evaluate(snapshot["last_ms"],step)
        require(whole["counts"]["studio"]==len(initial)*2,"studio missing replies")
        print(step,"· ms",at,snapshot["counts"])


def routes(engine,data):
    """Separate initial disclosure, later handoff and the unused repeat."""
    checks = []
    for c in data["cases"]:
        if "quorum" not in c:
            continue
        t = c["quorum"]
        lead,echo = ("post/"+t[k] for k in ("lead","echo"))
        for a in ARMS:
            via = "post/"+t[a][0]["scout"]
            for end in (t[a][0]["challenge"],t[a][1]["edit"],t[a][-1]["chair"]):
                target = "prompt/"+end
                checks.append(((lead,via,target),a=="reply",True))
                checks.append(((echo,via,target),False,False))
    for exclude in ([],["dispatch control"]):
        actual = engine.bypass([q for q,_,_ in checks],exclude_labels=exclude)["comparisons"]
        for row,(q,via,around) in zip(actual,checks,strict=True):
            require((row["through"],row["bypass"])==(via,around),f"wrong paths {q}")
    print("Paths with and without dispatch",len(checks)*2)


def disclosure(engine,h,data):
    held,critics,controls,expected = [],[],[],{}
    for c in data["cases"]:
        if "quorum" not in c:
            continue
        t = c["quorum"]
        held.append("post/"+t["echo"])
        for group in (t["grades"],c["caucus"]["grades"],c["caucus"]["repeat"]):
            held.extend("post/"+k for trio in group.values() for k in trio)
        x,y = ["prompt/"+t[a][0]["scout"] for a in ARMS]
        controls.extend([(x,"prompt/"+t["echo"]),(x,y)])
        lead = "post/"+t["lead"]
        critics.append(lead)
        expected[y] = [dict(id=lead,position=11,label="12 review")]
    targets = [r["id"] for r in h.rows() if r["kind"]=="prompt" and r["source"].startswith("quorum.csv:")]
    start = perf_counter()
    rows = engine.occurrences(held,targets,counts=True)
    elapsed = perf_counter()-start
    require(not rows["unknown"] and not any(rows["counts"].values()),"hidden reply appeared")
    print(len(rows["sources"]),"held replies ×",len(targets),"requests ·",len(targets)*len(rows["sources"]),
          "possible pairs · no direct matches · warm seconds",round(elapsed,4))
    inputs = engine.occurrences(critics,list(dict.fromkeys(k for pair in controls for k in pair)))
    require({k:v for k,v in inputs["occurrences"].items() if v}==expected,"unexpected leading vote")
    results = engine.input_diffs(controls)["comparisons"]
    for j in range(0,len(results),2):
        x,y = results[j]["diff"],results[j+1]["diff"]
        require(x["change"]=="same" and y["prefix"]==11 and
                y["left"]["width"]==0 and y["right"]["width"]==1,"wrong disclosure")
    print("Initial controls and changed prompts",len(results))
def incremental(h,data):
    q = dict(QUESTION,measure="majority",where=dict(step="first"))
    stream = Ledger()
    watch = stream.watch_patterns(**q)
    fields = ["passed","agreed"]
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
        if "quorum" not in c:
            continue
        for a in view.quorum.ARMS:
            row = h[f"quorum/first/{a}/{c['id']}"]
            if withheld is None and a=="reply" and "majority" in row["facts"]:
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
    late = append(dict(withheld,id="late",facts={k:v for k,v in withheld["facts"].items() if k!="passed"},
                       gaps={"passed":"unobserved new reading"}))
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
        j = int(row["source"].startswith("quorum.csv:"))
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
            first = next(c["quorum"] for c in data["cases"] if "quorum" in c)
            require(engine.input_changes(["prompt/"+first["solo"][0]["scout"]],["prompt/"+first["echo"]])["changes"].get("same"),"different initial inputs")
            print("First comparison including indexing (s)",round(perf_counter()-start,3))
            routes(engine,data)
            disclosure(engine,h,data)
            across_history(engine,h)
