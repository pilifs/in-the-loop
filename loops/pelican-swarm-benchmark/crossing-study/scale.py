"""Check all earlier contributions against the new requests for the same story."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter

from review import load
from quick import load as quick_load
from itl_inference import DEPENDENCIES, Ledger, require


def audit(engine,h):
    # Keep the whole recorded inventory, including planned and missing
    # contributions. Exclude multi-story decisions from the route survey.
    earlier,new,memos = defaultdict(list),defaultdict(list),{}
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
            story = row["facts"].get("story")
            if story:
                if row["source"].startswith("crossing.csv:"):
                    if row["facts"]["stage"]=="crossingmemo":
                        require(story not in memos,"duplicate handoff")
                        memos[story] = row["id"]
                    new[story].append("prompt/"+row["id"].removeprefix("post/"))
                else:
                    earlier[story].append(row["id"])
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
    require(new.keys()==memos.keys(),"missing handoff")
    for story,requests in new.items():
        sources,memo = earlier[story],memos[story]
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


def screen(h,binary):
    print(h.revision,len(h),"observations",flush=True)
    start = perf_counter()
    with h.native(binary) as engine:
        engine.input_diffs([("prompt/draft-0","prompt/draft-0")])
        print("Index and first comparison (s)",round(perf_counter()-start,3),flush=True)
        audit(engine,h)


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--binary",default="itl")
    parser.add_argument("--history",type=Path,help="reuse an exported history at the study revision")
    parser.add_argument("--spool",type=Path,help="keep verified rows in a temporary file here")
    args = parser.parse_args()
    if args.history:
        start = perf_counter()
        revision = quick_load()[0]["revision"]
        with args.history.open("rb") as stream, Ledger.spool(stream,expected=revision,directory=args.spool) as h:
            print("Verified spool (s)",round(perf_counter()-start,3),flush=True)
            screen(h,args.binary)
    else:
        if args.spool:
            parser.error("--spool needs --history")
        screen(load()[0],args.binary)
