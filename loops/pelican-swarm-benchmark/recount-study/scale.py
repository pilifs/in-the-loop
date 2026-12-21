"""Check earlier sources against the memo that actually reached each worker crew."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter

from review import discussion
from quick import load
from itl_inference import Ledger, require


def audit(engine,h,crews,rows):
    # Compare against all earlier contributions in the same story. Include
    # withheld ballots. Exclude multi-story decisions and dispatch edges.
    before,after = defaultdict(list),defaultdict(list)
    for row in h.rows():
        if row["kind"]!="post":
            continue
        story = row["facts"].get("story")
        if story in crews:
            if row["source"].startswith("recount.csv:"):
                after[story].append("prompt/"+row["id"].removeprefix("post/"))
            else:
                before[story].append(row["id"])
    require(before.keys()==after.keys()==crews.keys(),"missing handoff")
    counts = Counter()
    grouped = individual = 0
    omit = ["dispatch control"]
    examples = {}
    for story,requests in after.items():
        i = int(story[-4:])-1
        memo = f"post/recountaudit{crews[story]}1-{i}"
        sources = before[story]
        start = perf_counter()
        out = engine.handoffs(sources,[(memo,k) for k in requests],exclude_labels=omit)
        grouped += perf_counter()-start
        for target,row in zip(requests,out["comparisons"],strict=True):
            start = perf_counter()
            check = engine.via(target,memo,exclude_labels=omit)
            groups = {k:set(check[k]) for k in ("through_only","bypass_only","both")}
            individual += perf_counter()-start
            expected = dict.fromkeys([*groups,"neither"],0)
            first = {}
            for s in sources:
                label = next((k for k,v in groups.items() if s in v),"neither")
                expected[label] += 1
                first.setdefault(label,s)
                examples.setdefault(label,(s,memo,target))
            require(row==dict(handoff=memo,target=target,counts=expected,examples=first),"different partition")
            counts.update(expected)
        # Test the independent retrieval decision with the shared memo held fixed.
        votes = ["post/duetbefore"+str(n)+"-"+str(i) for n in range(1,9)]
        targets = [f"prompt/arecount{s}0-{i}" for s in ("count1","count2","check")]
        opened = [rows[f"arecountseek{n}0-{i}"][1]["code"]=="OPEN" for n in (1,2)]
        for target,reopened in zip(targets,[*opened,any(opened)],strict=True):
            reach = engine.origins(target,target,hold=[memo],exclude_labels=omit)
            require(set(votes).intersection(reach["shared"])==(set(votes) if reopened else set()),"unexpected path with fixed memo")
    print("Distinct triples",sum(counts.values()),dict(counts))
    print("Grouped seconds",round(grouped,3),"· separate partitions",round(individual,3))
    print("First witnesses",engine.bypass(examples.values(),exclude_labels=omit,witnesses=True)["comparisons"])


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--binary",default="itl")
    parser.add_argument("--history",type=Path,required=True)
    parser.add_argument("--spool",type=Path)
    args = parser.parse_args()
    index,rows = load()
    crews = {case["id"]:case["shown"] for case in index["cases"]}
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
