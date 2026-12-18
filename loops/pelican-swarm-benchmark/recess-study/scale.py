"""Trace which earlier decisions could reach reconsideration and the first supervisor."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from time import perf_counter

from review import discussion
from quick import load, timeline
from itl_inference import Ledger, require

OMIT = ["dispatch control"]


def routes(engine,c,t):
    i = int(c["id"][-4:])-1
    old = c["prior"]
    votes = ["post/"+old[s] for s in ("left","right","chair","critic","defender")]
    prior = ["post/"+old["base"],"post/"+old["edit"],*votes]
    released = ["post/"+pair[0] for pair in t["audits"][c["shown"]].values()]
    fresh = ["post/"+k for side in t["audits"].values() for pair in side.values() for k in pair]
    blind = ["post/"+k for pair in t["reads"].values() for k in pair]
    required = {"prompt/"+k[5:]:prior for k in fresh}
    for peer in ("critic","defender"):
        required[f"prompt/arecessask{peer}0-{i}"] = ["post/"+k for k in t["books"]]+released
    refs = list(dict.fromkeys(v for ids in required.values() for v in ids))
    direct = engine.occurrences(refs,list(required))["occurrences"]
    for k,ids in required.items():
        require([r["id"] for r in direct[k]]==ids,"unexpected handoff "+k)
    report = "prompt/recessgrill-"+str(i)
    whole = set(engine.origins(report,report)["shared"])
    text = set(engine.origins(report,report,exclude_labels=OMIT)["shared"])
    require(whole.isdisjoint(blind) and whole.intersection(fresh)==set(released)
            and set(released)<=text and set(votes)<=text,"unexpected dependency")
    return t["start"]==t["books"][1],t["last"]==t["books"][1]


def audit(engine,h,crews,rows):
    before,after = {k:[] for k in crews},{k:[] for k in crews}
    for row in h.rows():
        if row["kind"]!="post":
            continue
        story = row["facts"].get("story")
        if story in crews:
            if row["source"].startswith("recess.csv:"):
                after[story].append("prompt/"+row["id"].removeprefix("post/"))
            else:
                before[story].append(row["id"])
    counts,exposures = Counter(),Counter()
    grouped = individual = 0
    for story,targets in after.items():
        c = crews[story]
        t = timeline(c,rows)
        exposures[routes(engine,c,t)] += 1
        handoff = "post/"+t["audits"][c["shown"]]["critic"][0]
        sources = before[story]
        start = perf_counter()
        out = engine.handoffs(sources,[(handoff,k) for k in targets],exclude_labels=OMIT)
        grouped += perf_counter()-start
        for target,row in zip(targets,out["comparisons"],strict=True):
            start = perf_counter()
            check = engine.via(target,handoff,exclude_labels=OMIT)
            groups = {k:set(check[k]) for k in ("through_only","bypass_only","both")}
            individual += perf_counter()-start
            expected = dict.fromkeys([*groups,"neither"],0)
            first = {}
            for s in sources:
                label = next((k for k,v in groups.items() if s in v),"neither")
                expected[label] += 1
                first.setdefault(label,s)
            require(row==dict(handoff=handoff,target=target,counts=expected,examples=first),"different partition")
            counts.update(expected)
    print("Reopened the rejected submission, submitted it",dict(exposures))
    print("Distinct triples",sum(counts.values()),dict(counts))
    print("Grouped seconds",round(grouped,3),"· separate partitions",round(individual,3))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--binary",default="itl")
    parser.add_argument("--history",type=Path,required=True)
    parser.add_argument("--spool",type=Path)
    args = parser.parse_args()
    index,rows = load()
    crews = {case["id"]:case for case in index["cases"]}
    start = perf_counter()
    with args.history.open("rb") as stream, Ledger.spool(stream,expected=index["revision"],directory=args.spool) as h:
        print("Verified spool (s)",round(perf_counter()-start,3),h.revision,len(h),flush=True)
        start = perf_counter()
        print("Reviewer pins",[r["sha256"] for r in discussion(h)["reviews"]],
              "seconds",round(perf_counter()-start,3),flush=True)
        with h.native(args.binary) as engine:
            start = perf_counter()
            engine.input_diffs([("prompt/draft-0","prompt/draft-0")])
            print("Index and first comparison (s)",round(perf_counter()-start,3),flush=True)
            audit(engine,h,crews,rows)


if __name__=="__main__":
    main()
