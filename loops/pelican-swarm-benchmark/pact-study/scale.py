"""Find which routes remain when the two worker votes are held fixed."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter

from review import discussion
from quick import PEERS, load
from itl_inference import Ledger, require

OMIT = ["dispatch control"]


def routes(engine,crew):
    """Follow direct evidence, the card and the two released votes separately."""
    i = int(crew["id"][-4:])-1
    previous = ["post/"+crew["prior"][s] for s in ("base","ask","defend","terms","edit")]
    card = f"post/pactcard-{i}"
    arms = ("plain","card")
    audits = [f"prompt/pactaudit{arm}{role}{n}-{i}" for arm in arms for role in PEERS for n in (1,2)]
    challenge = f"prompt/apactaskcritic0-{i}"
    targets = [*audits,challenge]
    direct = engine.occurrences([*previous,card],targets)["occurrences"]
    for target in targets:
        expected = previous+([card] if "auditcard" in target else [])
        require([r["id"] for r in direct[target]]==expected,"different evidence supplied")
    shared = [f"post/pactaudit{crew['shown']}{role}1-{i}" for role in PEERS]
    for held in ([],shared[:1],shared[1:],shared):
        path = engine.origins(challenge,challenge,hold=held,exclude_labels=OMIT)["shared"]
        require((card in path)==(crew["shown"]=="card" and held!=shared),"unexpected route via the check")
    # Were opening pledges supplied again to the supervisor, or earlier in the chain?
    first = [f"post/apact{s}1-{i}" for s in ("pledge","counter")]
    report = f"prompt/pactgrill-{i}"
    require(not engine.occurrences(first,[report])["occurrences"][report],"first bargain sent directly")
    path = engine.origins(report,report,exclude_labels=OMIT)["shared"]
    return crew["shown"],sum(k in path for k in first)


def audit(engine,h,crews):
    before,after = defaultdict(list),defaultdict(list)
    for row in h.rows():
        if row["kind"]!="post":
            continue
        story = row["facts"].get("story")
        if story in crews:
            if row["source"].startswith("pact.csv:"):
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
        # Which earlier posts could reach a request through the opening critic vote?
        handoff = f"post/pactaudit{c['shown']}critic1-{i}"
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
    print("Shared display and first concessions upstream of the supervisor",dict(exposures))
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
