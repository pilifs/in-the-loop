"""Compare every single-story Charter prompt with earlier prompts for the same story."""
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
        if "charter" not in c:
            continue
        t = c["charter"]
        first = t["repeat"][t["base"]][0]
        cut = c["events"].index(first)
        earlier,new = [],[]
        for j,key in enumerate(c["events"]):
            if events[key].get("story")!=c["id"]:
                continue
            require(key not in seen,"duplicate comparison target")
            seen.add(key)
            (earlier if j<cut else new).append("prompt/"+key)
        require("prompt/"+first in new and "prompt/"+t["final"] in new,"expected a complete story")
        yield c["id"],earlier,new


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
        compare(engine,data)
