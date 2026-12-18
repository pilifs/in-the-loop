"""Which original requirements did an edit repair, preserve or lose?"""
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys


def misses(f):
    tests = dict(beats=f["beats"] == 12, open=f["open"] > 0, close=f["close"] > 0,
                 middle=f["middle"] == 0, stale=f["stale"] == 0)
    return {key for key, ok in tests.items() if not ok}


def report(h):
    question = json.loads(Path(__file__).with_name("independent.json").read_bytes())["question"]
    arms = question["arms"]
    rows = h.patterns(**question)
    print("Clinic", h.revision, "· excluded observations", len(rows["excluded"]),
          "· missing keys", len(rows["unknown"]), "· unresolved stories", len(rows["unresolved"]))
    groups, replaced = defaultdict(Counter), defaultdict(list)
    authors = Counter()
    for row in rows["same"] + rows["changed"]:
        edits = [h[row["slots"][a][0]["id"]]["facts"] for a in arms]
        previous, = {f["previous"] for f in edits}
        before = misses(h[previous]["facts"])
        group = {("middle",): "interior only", ("close", "open"): "both ends only"}.get(
            tuple(sorted(before)), "other")
        after = [misses(f) for f in edits]
        bits = "".join("0" if faults else "1" for faults in after)
        groups[group][bits] += 1
        story = row["case"]["story"]
        if group == "interior only":
            authors[edits[0]["model"]] += 1
            if bits in ("001", "110"):
                print(story, previous, bits)
        for arm, faults in zip(arms, after):
            if faults and before.isdisjoint(faults):
                replaced[arm].append(story)
    print("Authors with just an interior hit", dict(authors))
    print("Passes in order", *arms, "· last two columns count 001 and 110")
    for label, counts in [("all", sum(groups.values(), Counter())), *sorted(groups.items())]:
        passed = [sum(n for bits, n in counts.items() if bits[i] == "1") for i in range(len(arms))]
        print(label, "of", counts.total(), "·", *passed, "·", counts["001"], counts["110"])
    for arm in arms:
        print(arm, "cleared every former miss but lost a different requirement", *sorted(replaced[arm]))
    # A missed draft without an explicit request falls outside this question.
    for arm in arms:
        key = arm + "-534"
        print(key, "excluded", key in rows["excluded"], h[key]["facts"]["ask"], h[key]["facts"]["passed"])
    return groups


def pool(h):
    """Compare agreement with the recorded parent and highlighted observation separately."""
    arms = ("selected", "repeat", "status")
    rows = h.patterns(kind="reading", by=["lookup"], arm="arm", arms=arms, measure="parent")
    print("Pool", h.revision, "· unresolved lookups", len(rows["unresolved"]))
    print("Fields disagreeing with the record in order", *arms)
    unchanged = 0
    for row in rows["same"] + rows["changed"]:
        ids = [row["slots"][a][0]["id"] for a in arms]
        if not h[ids[-1]]["facts"]["attached"]:
            unchanged += 1
            continue
        fields = []
        for key in ids:
            checks = h[key.removeprefix("reading/") + "/comparison"]["facts"]
            fields.append("+".join(k for k in ("parent", "focus") if not checks["matches_" + k]) or "none")
        print(row["case"]["lookup"], *fields)
    print("Complete lookups with the rule already present", unchanged)


if __name__ == "__main__":
    from review import load
    h, data = load()
    report(h)
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "java-formal-verification"))
    import pool_status
    pool(pool_status.inventory(pool_status.RECEIPTS.read_bytes(), pool_status.PIN))
