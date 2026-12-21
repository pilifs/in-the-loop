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
                if row["source"].startswith("duet.csv:"):
                    if row["facts"]["stage"]=="aduetchair0":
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

    # One shared source list per story. Compare all four count classes
    # and their first examples with separate ancestor partitions.
    counts = Counter()
    grouped = individual = 0
    examples = {}
    omit = ["dispatch control"]
    require(new.keys()==memos.keys(),"missing handoff")
    for story,requests in new.items():
        sources,memo = earlier[story],memos[story]
        pairs = [(memo,t) for t in requests]
        start = perf_counter()
        rows = engine.handoffs(sources,pairs,exclude_labels=omit)["comparisons"]
        grouped += perf_counter()-start
        for target,row in zip(requests,rows,strict=True):
            start = perf_counter()
            check = engine.via(target,memo,exclude_labels=omit)
            groups = {k:set(check[k]) for k in ("through_only","bypass_only","both")}
            individual += perf_counter()-start
            expected = dict.fromkeys([*groups,"neither"],0)
            first = {}
            for s in sources:
                if s in groups["both"]:
                    label = "both"
                elif s in groups["through_only"]:
                    label = "through_only"
                elif s in groups["bypass_only"]:
                    label = "bypass_only"
                else:
                    label = "neither"
                expected[label] += 1
                first.setdefault(label,s)
                examples.setdefault(label,(s,memo,target))
            require(row==dict(handoff=memo,target=target,counts=expected,examples=first),"different partition")
            counts.update(expected)
    print("Distinct triples",sum(counts.values()),"· no dispatch links ·",dict(counts))
    print("Including preparation and transfer · grouped seconds",round(grouped,3),
          "· separate partitions",round(individual,3))
    for label,r in zip(examples,engine.bypass(examples.values(),exclude_labels=omit,witnesses=True)["comparisons"],
                       strict=True):
        require((r["through"],r["bypass"])==(label in ("both","through_only"),label in ("both","bypass_only")),
                "wrong example")
        print(label,r)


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
