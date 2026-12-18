"""Did a passing first edit stay repaired? Inspect all groups before filtering."""
from collections import Counter
from itertools import product

ARMS = ("full", "short", "repeat")


def report(data):
    events = data["events"]
    groups = {(m,d,e): [] for m,d,e in product(("Haiku","Luna"), (False,True), (True,False))}
    phrases = {a: Counter() for a in ARMS}
    for case in data["cases"]:
        checks = {events[k]["stage"]:events[k]["check"] for k in case["events"] if "check" in events[k]}
        passed = {k:v["passed"] for k,v in checks.items()}
        full,short,repeat = (passed[a] for a in ARMS)
        pick = case["pick"]
        # Separate an unknown vote from its actual dispatch fallback.
        chosen = checks["full" if pick=="?" else pick]
        vote = None if pick=="?" else chosen["passed"]
        d,e = passed["draft"],passed["edit1"]
        flags = dict(full=full, short=short, repeat=repeat, picked=vote is True,
                     unknown=vote is None, dispatched=chosen["passed"],
                     full_only=full and not short, short_only=short and not full,
                     both_full=full and repeat and not short,
                     only_short=short and not full and not repeat,
                     flip=full!=repeat, repeat_only=repeat and not full,
                     first_only=full and not repeat, fixed=not e and vote is True)
        if e and vote is False:
            flags["lost"] = True
            flags["alternative" if any((full,short,repeat)) else "none"] = True
            flags["format" if chosen["beats"]!=12 else "echo"] = True
        groups[case["model"],d,e].append((case["id"],flags))
        for arm in ARMS:
            check = checks[arm]
            phrases[arm].update(returned=check["returned"], within=check["within"]>0)
    result = []
    for (model,d,e),rows in groups.items():
        counts = Counter(k for _,flags in rows for k,v in flags.items() if v)
        examples = {k:next(i for i,f in rows if f.get(k)) for k in counts}
        result.append(dict(model=model,draft=d,edit1=e,stories=len(rows),counts=counts,examples=examples))
    return dict(revision=data["revision"],groups=result,phrases=phrases)


def summarize(data):
    result = report(data)
    print("Initial checks · 0 miss, 1 pass. Full, Short, Repeat and picked count passes.")
    fields = ("full short repeat picked unknown dispatched full_only short_only both_full only_short "
              "flip first_only repeat_only fixed lost alternative none format echo").split()
    print("Author draft edit1 stories",*fields)
    for group in result["groups"]:
        c = group["counts"]
        print(group["model"],int(group["draft"]),int(group["edit1"]),group["stories"],*(c[k] for k in fields))
    print("Stories with resurfacing word pairs · any / within a spread")
    for arm,c in result["phrases"].items():
        print(arm,c["returned"],c["within"])


if __name__=="__main__":
    from review import load
    h,data = load()
    summarize(data)
