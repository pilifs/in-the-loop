"""Audit what could reach each debate and supervisor with and without dispatch controls."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter

from review import discussion
from quick import load, timeline
from itl_inference import Ledger, require

OMIT = ["dispatch control"]



def routes(engine,c,t):
    """Check every private boundary, including cases that declined both offers."""
    sources = ["post/"+k for k in c["drafts"]]
    prefix = [f"post/{c['prior'][f]}" for f in ("base","ask","defend","terms","pledge","counter")]
    required = {}
    controls,blind = [],[]
    for a,b in t["branches"].items():
        for inv in b["invites"].values():
            request = inv["request"]
            required["prompt/"+request] = prefix+["post/"+k for k in t["original"]]
            if inv["decision"]:
                required["prompt/"+inv["decision"]] = required["prompt/"+request]+[
                    "post/"+request,"post/"+inv["offer"]]
            if a==c["shown"]:
                controls.append("post/"+request)
                if inv["decision"]:
                    controls.append("post/"+inv["decision"])
        for k in b["opening"][2:4]:
            required["prompt/"+k] = prefix+["post/"+v for v in b["books"]]
        blind.extend("post/"+k for k in b["reads"])
    all_ids = list(dict.fromkeys(v for ids in required.values() for v in ids))
    direct = engine.occurrences(all_ids,list(required))["occurrences"]
    for k,ids in required.items():
        require([r["id"] for r in direct[k]]==ids,"unexpected handoff "+k)
    report = "prompt/reservegrill-"+str(int(c["id"][-4:])-1)
    whole = set(engine.origins(report,report)["shared"])
    text = set(engine.origins(report,report,exclude_labels=OMIT)["shared"])
    nominees = {"post/"+k for k in t["branches"][c["shown"]]["books"]}
    require(text.intersection(sources)==nominees,"unexpected opportunity to read")
    require(set(controls)<=whole-text and whole.isdisjoint(blind),"wrong controls or blind readings")
    return c["shown"],len(whole.intersection(sources)),len(controls)


def audit(engine,h,crews,rows):
    before,after = defaultdict(list),defaultdict(list)
    for row in h.rows():
        if row["kind"]!="post":
            continue
        story = row["facts"].get("story")
        if story in crews:
            if row["source"].startswith("reserve.csv:"):
                after[story].append("prompt/"+row["id"].removeprefix("post/"))
            else:
                before[story].append(row["id"])
    require(before.keys()==after.keys()==crews.keys(),"missing story")
    counts,exposures = Counter(),Counter()
    grouped = individual = 0
    examples = {}
    for story,targets in after.items():
        c = crews[story]
        t = timeline(c,rows)
        exposures[routes(engine,c,t)] += 1

        # Which earlier posts could reach a request through the shared critic manuscript?
        handoff = "post/"+t["branches"][c["shown"]]["books"][0]
        sources = [k for k in before[story] if k!=handoff]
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
                examples.setdefault(label,(s,handoff,target))
            require(row==dict(handoff=handoff,target=target,counts=expected,examples=first),"different partition")
            counts.update(expected)
    print("Debate, upstream drafts with controls, private decisions outside shared text",dict(exposures))
    print("Distinct triples",sum(counts.values()),dict(counts))
    print("Grouped seconds",round(grouped,3),"· separate partitions",round(individual,3))
    print("First witnesses",engine.bypass(examples.values(),exclude_labels=OMIT,witnesses=True)["comparisons"])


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
