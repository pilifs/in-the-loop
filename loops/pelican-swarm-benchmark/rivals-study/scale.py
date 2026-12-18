"""Find which routes remain when the shared drafts are held fixed."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter

from review import discussion
from quick import load, reports
from itl_inference import Ledger, require

OMIT = ["dispatch control"]



def routes(engine,crew):
    i = int(crew["id"][-4:])-1
    prior = ["post/"+crew["prior"][s] for s in ("base","ask","defend","terms","pledge","counter")]
    held,shared = [],[]
    for arm,peer,n,k in reports(crew):
        handed = n==1 and (arm==crew["shown"])==(peer=="critic")
        (shared if handed else held).append("post/"+k)
    shared.sort(key=lambda k:"defender" in k)
    drafts = ["prompt/"+k[5:] for k in shared+held]
    debate = [f"prompt/arivalsask{s}0-{i}" for s in ("critic","defender")]
    report = f"prompt/rivalsgrill-{i}"
    direct = engine.occurrences([*prior,*shared,*held],drafts+debate+[report])["occurrences"]
    for target in drafts+debate:
        expected = prior+([] if target in drafts else shared)
        require([r["id"] for r in direct[target]]==expected,"different evidence supplied")
    path = engine.origins(report,report,exclude_labels=OMIT)["shared"]
    require(set(held).isdisjoint(path) and set(shared)<=set(path),"different drafts upstream of supervisor")
    # The original requests are also supplied directly, bypassing both rivals.
    fixed = engine.origins(report,report,hold=shared,exclude_labels=OMIT)["shared"]
    require(set(prior)<=set(fixed),"lost an independent evidence route")
    return crew["shown"],len(shared),len(held)


def audit(engine,h,crews):
    before,after = defaultdict(list),defaultdict(list)
    for row in h.rows():
        if row["kind"]!="post":
            continue
        story = row["facts"].get("story")
        if story in crews:
            if row["source"].startswith("rivals.csv:"):
                after[story].append("prompt/"+row["id"].removeprefix("post/"))
            else:
                before[story].append(row["id"])
    require(before.keys()==after.keys()==crews.keys(),"missing story")
    counts,exposures = Counter(),Counter()
    grouped = individual = 0
    examples = {}
    for story,targets in after.items():
        c = crews[story]
        exposures[routes(engine,c)] += 1
        i = int(story[-4:])-1
        # Which earlier posts could reach a request through the shared critic manuscript?
        handoff = f"post/rivalsdraft{c['shown']}critic10-{i}"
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
                examples.setdefault(label,(s,handoff,target))
            require(row==dict(handoff=handoff,target=target,counts=expected,examples=first),"different partition")
            counts.update(expected)
    print("Critic priority, shared and withheld books checked through the supervisor",dict(exposures))
    print("Distinct triples",sum(counts.values()),dict(counts))
    print("Grouped seconds",round(grouped,3),"· separate partitions",round(individual,3))
    print("First witnesses",engine.bypass(examples.values(),exclude_labels=OMIT,witnesses=True)["comparisons"])


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--binary",default="itl")
    parser.add_argument("--history",type=Path,required=True)
    parser.add_argument("--spool",type=Path)
    args = parser.parse_args()
    index,_ = load()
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
            audit(engine,h,crews)


if __name__=="__main__":
    main()
