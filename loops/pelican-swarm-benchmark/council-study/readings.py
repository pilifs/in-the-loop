"""Ask if the reader consistently favored the edit that passed the echo check at a disputed ballot."""
from collections import Counter
from review import load
from itl_inference import require


def report(h,data):
    votes = h.watch_patterns(kind="ballot",by=["story"],arm="stage",
                             arms=["forward","reverse","same"],measure="picked")
    events = data["events"]
    patterns, ties, passed, selected = Counter(),Counter(),Counter(),Counter()
    lengths, changes = Counter(),Counter()
    for i,c in enumerate(data["cases"]):
        k = c["id"]
        decision = votes.case(dict(story=k))
        picks = [decision["slots"][name][0]["value"] for name in ("forward","reverse","same")]
        if c["identities"][0] == c["identities"][2]:
            ties[tuple(events[f"{stage}-{i}"]["code"] for stage in ("forward","reverse","same"))] += 1
            continue
        a,b = (events[f"{arm}-{i}"]["check"]["passed"] for arm in ("bare","recall"))
        if None in picks:
            patterns["unresolved"] += 1
            print("Unresolved",k)
        else:
            forward,reverse,same = picks
            case = ("consistent" if reverse==forward==same else "position" if forward==same else
                    "repeat alone differed" if reverse==forward else "original alone differed")
            patterns[case] += 1
            selected[case] += int(c["selected"])
            if a!=b:
                passed[case, a if forward=="bare" else b] += 1
    print("Identical texts, positions across three ballots",dict(ties))
    print("Different texts, votes grouped by selected version")
    for group in patterns:
        print(group,patterns[group],"selected",selected[group],"original chose pass / miss when split",
              passed[group,True],passed[group,False])
    require(patterns.total()+ties.total()==len(data["cases"]),"missed ballots")
    for i,c in enumerate(data["cases"]):
        for n in range(4,c["rounds"]+1):
            e = events[f"write{n}-{i}"]
            lengths[n] += 1
            changes[n] += e["check"]["changed"]>0
            if n>5 and f"clarify{n-1}-{i}" in events:
                old = events[f"write{n-1}-{i}"]["check"]
                print("Clarification extended",c["id"],"round",n,"positions changed",e["check"]["changed"],
                      "passes",old["passed"],e["check"]["passed"])
    print("Edited at least one spread position",[(n,changes[n],lengths[n]) for n in sorted(lengths)])


if __name__=="__main__":
    report(*load())
