"""Which paths have the inputs for another vote? This calculation dispatches none."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from itertools import product
import json

from quick import ARMS, load

SCOPES = ("studio","crew","path")
NEEDS = ("all","arguments")


def evaluate(index,rows,scope,needs):
    """Group pending inputs by the proposed synchronization boundary."""
    if scope not in SCOPES or needs not in NEEDS:
        raise ValueError("unknown review rule")
    missing = defaultdict(list)
    paths = []
    for story in index["stories"]:
        i = int(story[-4:])-1
        for a in ARMS:
            edit = f"a{a}edit1-{i}"
            if rows[edit][1]["status"].split("+")[-1]!="ok":
                raise ValueError("expected a recorded proposal")
            group = {"studio":(),"crew":(story,),"path":(story,a)}[scope]
            waits = missing[group]
            required = ["casekeep","casetake"]
            if needs=="all":
                required.extend(prefix+s for prefix in ("","again") for s in ("one","two","three"))
            for s in required:
                k = f"a{a}{s}1-{i}"
                if rows[k][1]["status"].split("+")[-1]!="ok":
                    waits.append(k)
            paths.append(dict(story=story,arm=a,proposal=edit,missing=waits))
    ready = Counter()
    for row in paths:
        if not row["missing"]:
            ready[row["story"]] += 1
    return dict(scope=scope,needs=needs,paths=paths,
                eligible=sum(ready.values()),both=sum(n==2 for n in ready.values()))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--story",type=int)
    parser.add_argument("--json",action="store_true")
    args = parser.parse_args()
    index,rows = load()
    name = None if args.story is None else f"story-{args.story:04}"
    if name and name not in index["stories"]:
        parser.error("story outside the recorded crews")
    results = []
    for pair in product(SCOPES,NEEDS):
        r = evaluate(index,rows,*pair)
        if name:
            r["paths"] = [p for p in r["paths"] if p["story"]==name]
        results.append(r)
    if args.json:
        print(json.dumps(dict(revision=index["revision"],rules=results),sort_keys=True))
        return
    print("Required replies on file · eligible paths · crews with both paths")
    for r in results:
        print(f"{r['scope']:7} {r['needs']:10} {r['eligible']:3} {r['both']:3}")
        if name:
            for p in r["paths"]:
                gaps = p["missing"]
                print("   ",p["proposal"],"·",len(gaps),"missing",*gaps[:3],"…" if len(gaps)>3 else "")
    print("No vote on these rewrites was recorded. Timing and outcomes under a new rule remain unknown.")


if __name__=="__main__":
    main()
