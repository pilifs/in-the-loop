"""Recheck the compact comparison and challenge the recorded routes offline."""
from argparse import ArgumentParser
from collections import Counter
from statistics import median
from time import perf_counter

from review import load, view, QUESTION, crossing_question
from itl_inference import DEPENDENCIES, Ledger, encode, require
from quick import ARMS, describe, load as quick_load, majority


def check_compact(h,data):
    index,rows = quick_load()
    require(h.revision==index["revision"],"different quick revision")
    for i,c in enumerate(data["cases"]):
        raw = index["stories"].get(c["id"])
        require(("quorum" in c)==bool(raw) and ("crossing" in c)==bool(raw and "path" in raw),
                "different selection")
        if "crossing" not in c:
            continue
        t = c["crossing"]
        grades,ids,paths,counts,positions = describe(rows,raw,i)
        require(grades==t["grades"] and t["phrases"]==counts,"different submissions or phrase counts")
        for a,path in paths.items():
            require(len(path)==len(t[a]),"different rounds")
            for r,d in zip(path,t[a],strict=True):
                require((r["last"],r["kept"],r["votes"])==
                        (d["last"],d["kept"],[d[s] for s in ("left","right","chair")]),"different vote")
        for a,steps in t["scenes"].items():
            for step,value in steps.items():
                book = t["echo"] if a=="echo" else paths[a][0]["edit"] if step=="first" else paths[a][-1]["last"]
                name = "opening" if a=="echo" else step
                facts = h[f"crossing/{name}/{a}/{c['id']}"]["facts"]
                require(positions[book]==value==facts.get("positions") and ids[book]==str(facts["identity"])
                        and majority(rows,grades[book])=={None:"?",True:"YES",False:"NO"}[facts.get("majority")],
                        "different match or reading")
    result = crossing_question.compare(data)
    require(result["selected"]["retained"]==len(result["stories"]) and len(result["policies"])==72,
            "recorded handoff did not replay")
    print("Rebuilt every compact ballot and checked each match and reading against the ledger")
    print("Changed rules",crossing_question.replay(data,"both","either",2)["selected"])


def routes(engine,h,data):
    """A prior losing incumbent can reach its rival, even after excluding dispatch."""
    def verify(record,excluded,holds):
        for side in ("through","bypass"):
            path = record[side+"_path"]
            labels = record[side+"_labels"]
            require(bool(path)==record[side],"wrong path flag")
            if not path:
                require(not labels,"missing path has labels")
                continue
            require(path[0]==record["source"] and path[-1]==record["target"] and
                    (record["handoff"] in path)==(side=="through"),"invalid witness")
            for u,v,label in zip(path[:-1],path[1:],labels,strict=True):
                row = h[v]
                require(v not in holds and row["mode"] not in ("gap","opaque") and label not in excluded and
                        any(link[:3]==[kind,u,label] for link in row["links"] for kind in DEPENDENCIES),
                        "path hop without eligible evidence")

    ids,held,arms,incumbent = [],[],[],[]
    hidden,targets = [],[]
    for c in data["cases"]:
        t = c.get("crossing")
        if not t:
            continue
        held.append("post/"+t["base"])
        hidden.extend("post/"+k for trio in t["grades"].values() for k in trio)
        hidden.extend(["post/"+c["quorum"]["supervisor"],"post/"+c["quorum"]["final"]])
        for a in ("brief","echo","file"):
            k = t["echo"] if a=="echo" else t[a][0]["edit"]
            target = "prompt/"+k
            ids.append(("post/"+t["rejected"],"post/"+t["memo"],target))
            arms.append(a)
            incumbent.append(t["archive"][0]==t["rejected"])
            targets.append(target)
    require(not any(engine.occurrences(hidden,targets,counts=True)["counts"].values()),"unexpected report")
    for exclude,hold in (([],[]),(["dispatch control"],[]),(["dispatch control"],held)):
        start = perf_counter()
        flags = engine.bypass(ids,hold=hold,exclude_labels=exclude)["comparisons"]
        mid = perf_counter()
        rows = engine.bypass(ids,hold=hold,exclude_labels=exclude,witnesses=True)["comparisons"]
        end = perf_counter()
        found = Counter()
        for a,prior,flag,r in zip(arms,incumbent,flags,rows,strict=True):
            require(all(r[k]==v for k,v in flag.items()),"flag mismatch")
            verify(r,exclude,hold)
            require(r["through"] and r["bypass"]==(a=="file" or not exclude or prior and not hold),
                    "unexpected route "+r["target"])
            if r["bypass"]:
                found[a] += 1
        print("Through",len(rows),"· around",dict(found),"· excluded",exclude,"· fixed",len(hold),
              "· flags ms",round((mid-start)*1000,2),"· paths ms",round((end-mid)*1000,2))


def incremental(h,data):
    q = dict(QUESTION,measure="majority")
    stream = Ledger()
    watch = stream.watch_patterns(**q)
    fields = ["passed","matched"]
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
        if "crossing" not in c:
            continue
        for a in ARMS:
            row = h[f"crossing/first/{a}/{c['id']}"]
            if withheld is None and a=="file" and "majority" in row["facts"]:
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
            first = next(c["crossing"] for c in data["cases"] if "crossing" in c)
            x,y = "prompt/"+first["brief"][0]["edit"],"prompt/"+first["echo"]
            require(engine.input_changes([x],[y])["changes"].get("same"),"different first edits")
            print("First comparison including indexing (s)",round(perf_counter()-start,3))
            routes(engine,h,data)
