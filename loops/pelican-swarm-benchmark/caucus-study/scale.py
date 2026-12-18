"""Compare every single-story Caucus prompt with earlier prompts for the same story."""
from argparse import ArgumentParser
from collections import Counter
from itertools import product
from time import perf_counter

from review import load
from itl_inference import require


def groups(data):
    """Keep each prompt at most once. Exclude group judgments."""
    events = data["events"]
    seen = set()
    for c in data["cases"]:
        if "caucus" not in c:
            continue
        t = c["caucus"]
        first = t["closed"][0]["scout"]
        cut = c["events"].index(first)
        earlier,new = [],[]
        for j,key in enumerate(c["events"]):
            if events[key].get("story")!=c["id"]:
                continue
            require(key not in seen,"duplicate comparison target")
            seen.add(key)
            (earlier if j<cut else new).append("prompt/"+key)
        require("prompt/"+first in new and "prompt/"+t["open"][1]["edit"] in new,"expected the proposal")
        yield c["id"],earlier,new


def uses(engine,h):
    """Count direct contribution references on every stored prompt, including duplicates."""
    from itl_inference import DEPENDENCIES
    sources,targets = [],[]
    expected,unknown = Counter(),{}
    for row in h.rows():
        if row["kind"]=="post":
            sources.append(row["id"])
        elif row["kind"]=="prompt":
            targets.append(row["id"])
            if row["mode"] in ("gap","opaque"):
                unknown[row["id"]] = row["mode"]
            else:
                expected.update(k for rel,k,*_ in row["links"] if rel in DEPENDENCIES)
    start = perf_counter()
    actual = engine.occurrences(sources,targets,counts=True)
    elapsed = perf_counter()-start
    require(actual["counts"]=={s:expected[s] for s in sources} and actual["unknown"]==unknown,
            "direct input counts disagree with the independent scan")
    print("Visible contribution uses",sum(actual["counts"].values()),"across",len(targets),
          "prompts and",len(sources),"posts · unknown inputs",len(unknown),
          "· no observed direct use",sum(n==0 for n in actual["counts"].values()),
          "· warm native seconds including transfer",round(elapsed,4))


def compare(engine,data):
    cases = list(groups(data))
    # Ask the sparse Cartesian comparison one crew at a time, then compare
    # the entire stream using the ordered-pair API with bounded memory.
    start = perf_counter()
    expected = Counter()
    witnesses = {}
    for _,left,right in cases:
        cells = engine.input_changes(left,right)["changes"]
        for k,v in cells.items():
            expected[k] += v["pairs"]
            witnesses.setdefault(k,v["example"])
    middle = perf_counter()
    stream = (pair for _,left,right in cases for pair in product(left,right))
    result = engine.input_diffs(stream,counts=True)
    end = perf_counter()
    require(result["changes"]=={k:dict(pairs=n,example=witnesses[k]) for k,n in expected.items()},
            "counts or witnesses differ")
    print("Same-story comparisons on",len(cases),"books with",
          sum(len(a) for _,a,_ in cases),"earlier and",sum(len(b) for _,_,b in cases),"new prompts")
    print("Distinct pairs",result["pairs"],"with no repeated queries in either calculation")
    print("Grouped Cartesian seconds",round(middle-start,4),"· streamed pairs seconds",round(end-middle,4))
    for kind in sorted(expected):
        left,right = witnesses[kind]
        print(kind,expected[kind],left,right)
    print("Equal dependencies can still correspond to different tasks, workers and request bytes.")


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--binary",default="itl")
    args = parser.parse_args()
    h,data = load()
    print(h.revision)
    with h.native(args.binary) as engine:
        engine.input_diffs([("prompt/draft-0","prompt/draft-0")])
        uses(engine,h)
        compare(engine,data)
