"""Would one call from each model already expose the disagreement?"""
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
import sys


def appeal(h, data, question):
    print("Appeal", h.revision, *question["arms"])
    watch = h.watch_patterns(**question, where={"version":0})
    print("Start", watch.pairwise(combinations(question["arms"],2)))
    if question["arms"] != ["h1", "h2", "l1", "l2"]:
        raise ValueError("expected Haiku then Luna, two slots each")

    groups, pairs = defaultdict(Counter), defaultdict(dict)
    opposite = {"YYNN", "NNYY"}
    for c in data["cases"]:
        if not c["active"]:
            continue
        story, arm = c["id"], c["access"]
        row = watch.case({"story":story,"version":0})
        if row is None or row["status"]=="unresolved":
            print("Unclear start", story, arm)
            continue
        slots = [row["slots"][s][0] for s in question["arms"]]
        grades = "".join("Y" if s["value"] else "N" for s in slots)
        retry = any(h[s["id"]]["facts"]["attempts"]>1 for s in slots)
        # Changing the low bit swaps repeats, the next bit swaps models.
        j = question["arms"].index(c["lead"])
        same, other, alternate = (grades[j]!=grades[j^k] for k in (1,2,3))
        split = len(set(grades))>1
        tally = dict(stories=1, same=same, other=other, alternate=alternate, four=split,
                     missed=split and not other, same_only=same and not other,
                     other_only=other and not same)
        groups["All"].update(tally)
        groups["Lead "+c["lead"][0]].update(tally)
        groups["Access "+arm].update(tally)
        if not retry:
            groups["No starting reader retry"].update(tally)
        if split and not other:
            print("Missed by matching numbers", story, grades, c["lead"], arm, "retry", retry)

        r = c["rounds"][0]
        before, after = [data["events"][key]["check"] for key in (c["base"], r["edit"])]
        literal = before["passed"], after["passed"]
        change = dict(stories=1, same_text=r["identical"], gained=literal==(False, True),
                      lost=literal==(True, False), addressed=after["addressed"] is True,
                      unknown_target=after["addressed"] is None, kept=after["kept"] is True,
                      unknown_defense=after["kept"] is None)
        if grades not in opposite:
            groups["Outside opposite votes "+arm].update(change)
            continue
        groups["Opposite votes "+arm].update(change)
        groups[grades+" "+arm].update(change)
        pairs[c["group"]][arm] = literal
        print("Opposite", story, grades, arm, "lead", c["lead"], "literal", *literal,
              "identical", r["identical"], "addressed", after["addressed"], "kept", after["kept"])
    print("Outside appeal", sum(not c["active"] for c in data["cases"]))
    for key, counts in sorted(groups.items()):
        print(key, dict(counts))
    intact = [p for p in pairs.values() if len(p)==2]
    print("Both rivals initially opposite", len(intact), "one rival only", len(pairs)-len(intact))
    print("Intact pairs by literal change, one then four", dict(Counter(
        tuple(p[a][1]-p[a][0] for a in ("one","four")) for p in intact)))


def pool(h):
    """Does the first pair expose splits on the observation and disposition?"""
    print("Pool", h.revision)
    arms = ["selected", "repeat", "status"]
    q = dict(kind="reading", by=["lookup"], arm="arm", arms=arms)
    watches = [h.watch_patterns(**q, measure=m) for m in ("seen", "parent")]
    for watch in watches:
        result = watch.pairwise(combinations(arms, 2))
        print(result["question"]["measure"], result["cases"], result["pairs"])
    for lookup in ("0-3-ask", "0-1-ask"):
        print(lookup)
        for watch in watches:
            slots = watch.case({"lookup":lookup})["slots"]
            print(*(slots[s][0]["value"] for s in arms))
        calls = [slots[s][0]["id"].removeprefix("reading/") for s in arms]
        print("Distinct prepared inputs", len({h[k]["facts"]["prepared"] for k in calls}))


if __name__=="__main__":
    from review import load, QUESTION
    appeal(*load(), QUESTION)
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "java-formal-verification"))
    import pool_status
    pool(pool_status.inventory(pool_status.RECEIPTS.read_bytes(), pool_status.PIN))
