"""Compare every single-story Quorum prompt with earlier prompts for the same story."""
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
        if "quorum" not in c:
            continue
        t = c["quorum"]
        first = t["lead"]
        cut = c["events"].index(first)
        earlier,new = [],[]
        for j,key in enumerate(c["events"]):
            if events[key].get("story")!=c["id"]:
                continue
            require(key not in seen,"duplicate comparison target")
            seen.add(key)
            (earlier if j<cut else new).append("prompt/"+key)
        require("prompt/"+first in new and "prompt/"+t["reply"][1]["edit"] in new,"expected the proposal")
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


def requirements(h,engine):
    """How many recorded requests used the most widely shared direct post?"""
    from itl_inference import Ledger, DEPENDENCIES
    groups,uses,posts = {},Counter(),{}
    skipped = Counter()
    for r in h.rows():
        if r["kind"]=="post":
            posts[r["id"]] = r["mode"]
        if r["kind"]!="prompt":
            continue
        if r["mode"] in ("gap","opaque"):
            skipped["unknown"] += 1
            continue
        ids = list(dict.fromkeys(k for rel,k,*_ in r["links"]
                                 if rel in DEPENDENCIES and k in posts))
        if ids:
            groups[r["id"]] = ids
            uses.update(ids)
        else:
            skipped["no direct post"] += 1
    held = next(k for k,_ in uses.most_common() if posts[k]=="external")
    actual = engine.occurrences([held],list(groups))
    targets = {k for k,v in actual["occurrences"].items() if v}
    require(len(targets)==uses[held],"different number of target requests")
    # Preserve declared modes and IDs, dropping all facts and edges from
    # the test stream. A query over the original inventory must agree.
    q = dict(kind="post",groups=groups,modes=["external","derived"])
    start = perf_counter()
    ready = set(h.requirements(**q)["ready"])
    wall = perf_counter()-start
    compact = Ledger()
    for k,mode in posts.items():
        if k!=held:
            compact.add(k,"post","projection",mode=mode,
                        gaps={"value":"unavailable"} if mode in ("gap","opaque") else {})
    w = compact.watch_requirements(**q)
    before = w.answer()
    require(before["absent"]==[held],"different withheld item")
    start = perf_counter()
    compact.add(held,"post","projection",mode=posts[held])
    summary = w.summary()
    elapsed = perf_counter()-start
    after = w.answer()
    require(ready==set(after["ready"]) and summary["ready"]==len(ready)
            and set(before["ready"])==ready-targets,"different incremental readiness")
    print("Named direct-post sets",len(groups),"· memberships",sum(uses.values()),
          "· inputs present",len(ready),"· excluded prompts",dict(skipped))
    print("Withheld",held,"· affected",len(targets),"· newly complete",len(ready&targets),
          "· append and ready counts µs",round(elapsed*1e6,1),"· full query seconds",round(wall,3))
    print("This check holds other observations fixed and tests presence alone.")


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
        requirements(h,engine)
