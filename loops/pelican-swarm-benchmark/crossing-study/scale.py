"""Check all earlier contributions against the new requests for the same story."""
from argparse import ArgumentParser
from collections import Counter
from time import perf_counter

from review import load
from itl_inference import DEPENDENCIES, require


def histories(data):
    # Exclude multi-story decisions, including group appointments.
    events = data["events"]
    for c in data["cases"]:
        if "crossing" not in c:
            continue
        memo = c["crossing"]["memo"]
        cut = c["events"].index(memo)
        a,b = [],[]
        for j,k in enumerate(c["events"]):
            if events[k].get("story")==c["id"]:
                (a if j<cut else b).append(k)
        require(len(a+b)==len(set(a+b)),"duplicate contribution")
        yield ["post/"+k for k in a],"post/"+memo,["prompt/"+k for k in b]


def audit(engine,h,data):
    # Direct references, including repeats, across every stage.
    expected,missing,targets,posts = Counter(),{},[],[]
    for row in h.rows():
        if row["kind"]=="prompt":
            targets.append(row["id"])
            if row["mode"] in ("gap","opaque"):
                missing[row["id"]] = row["mode"]
            else:
                expected.update(k for rel,k,*_ in row["links"] if rel in DEPENDENCIES)
        elif row["kind"]=="post":
            posts.append(row["id"])
    start = perf_counter()
    observed = engine.occurrences(posts,targets,counts=True)
    require(observed["counts"]=={p:expected[p] for p in posts} and observed["unknown"]==missing,
            "direct reference counts differ")
    print(len(posts),"posts ·",len(targets),"prompts ·",len(missing),"unknown ·",
          sum(observed["counts"].values()),"direct uses · seconds",round(perf_counter()-start,4),flush=True)

    # A screening pass asks only for flags. Independently compare every
    # answer to the single-target partition, including absent sources.
    counts = Counter()
    flags = individual = 0
    examples = {}
    omit = ["dispatch control"]
    for sources,memo,requests in histories(data):
        for target in requests:
            start = perf_counter()
            triples = [(s,memo,target) for s in sources]
            batch = engine.bypass(triples,exclude_labels=omit)["comparisons"]
            middle = perf_counter()
            check = engine.via(target,memo,exclude_labels=omit)
            through = set(check["through_only"]+check["both"])
            around = set(check["bypass_only"]+check["both"])
            end = perf_counter()
            flags += middle-start
            individual += end-middle
            for s,r in zip(sources,batch,strict=True):
                key = r["through"],r["bypass"]
                require(key==(s in through,s in around),"different partition")
                counts[key] += 1
                examples.setdefault(key,(s,memo,target))
    print("Distinct triples",sum(counts.values()),"· no dispatch links · through and around",dict(counts))
    print("Including preparation and transfer · batch seconds",round(flags,3),
          "· separate partitions",round(individual,3))
    for r in engine.bypass(examples.values(),exclude_labels=omit,witnesses=True)["comparisons"]:
        print(r)


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--binary",default="itl")
    args = parser.parse_args()
    h,data = load()
    print(h.revision)
    with h.native(args.binary) as engine:
        engine.input_diffs([("prompt/draft-0","prompt/draft-0")])
        audit(engine,h,data)
