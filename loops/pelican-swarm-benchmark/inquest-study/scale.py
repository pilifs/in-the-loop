"""Find which routes remain when the opening account is held fixed."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter

from review import discussion
from quick import PEERS, load, requests
from itl_inference import Ledger, require

OMIT = ["dispatch control"]


def routes(engine,crew,rows):
    """Direct fields, ancestry via reports and whole-card ancestry are distinct."""
    i = int(crew["id"][-4:])-1
    table = ["post/"+v[0] for v in crew["votes"]]
    opening = ["post/"+crew["memo"][0],f"post/verifiedtotal-{i}",
               *("post/"+k for k,_,_ in crew["prior"][:2])]
    named,actual = [],set()
    for peer,position in requests(crew,rows).items():
        if position=="?":
            continue
        ref = f"post/checked{peer}-{i}"
        named.append(ref)
        selected = table[int(position)-1]
        actual.add(selected)
        for display in ("raw","named"):
            target = f"prompt/inquestaudit{display}{peer}1-{i}"
            result = engine.occurrences(table,[target])["occurrences"][target]
            require(len(result)==1 and result[0]["id"]==selected,"wrong ballot supplied")
            paths = engine.bypass([(s,ref,target) for s in table],hold=opening,exclude_labels=OMIT)
            for s,r in zip(table,paths["comparisons"],strict=True):
                require(r["bypass"]==(s==selected) and r["through"]==(display=="named"),
                        "unexpected route around the checked name")
    target = f"prompt/ainquestaskcritic0-{i}"
    require(not engine.occurrences(table,[target])["occurrences"][target],"ballot reached the peer directly")

    def visible(hold):
        a = engine.origins(target,target,hold=hold,exclude_labels=OMIT)
        return set(table).intersection(a["shared"])

    replies = [f"post/inquestaudit{crew['shown']}{s}1-{i}" for s in PEERS]
    expanded = set(table) if crew["shown"]=="named" and named else actual
    require(visible(opening)==expanded and visible(opening+named)==actual and
            not visible(opening+replies),"different routes through the two handoffs")
    return len(expanded),len(actual)


def audit(engine,h,crews,rows):
    before,after = defaultdict(list),defaultdict(list)
    for row in h.rows():
        if row["kind"]!="post":
            continue
        story = row["facts"].get("story")
        if story in crews:
            if row["source"].startswith("inquest.csv:"):
                after[story].append("prompt/"+row["id"].removeprefix("post/"))
            else:
                before[story].append(row["id"])
    require(before.keys()==after.keys()==crews.keys(),"missing story")
    counts,exposures = Counter(),Counter()
    grouped = individual = 0
    examples = {}
    for story,targets in after.items():
        c = crews[story]
        exposures[routes(engine,c,rows)] += 1
        i = int(story[-4:])-1
        # Could these earlier observations reach a request through the critic's answer?
        handoff = f"post/inquestaudit{c['shown']}critic1-{i}"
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
    print("Ancestral votes before and after holding the checked names",dict(exposures))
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
