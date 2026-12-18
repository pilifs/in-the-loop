"""Separate keeping a spread, changing a target and leaving the whole text alone."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys


def board(h, data):
    question = json.loads(Path(__file__).with_name("independent.json").read_bytes())["question"]
    arms = question["arms"]
    rows = h.patterns(**question)
    print("Board", h.revision, "· excluded observations", len(rows["excluded"]),
          "· unknown filters", len(rows["unknown"]), "· incomplete retention", len(rows["unresolved"]))
    cases = {c["id"]: c for c in data["cases"]}
    groups, unclear = defaultdict(list), []
    for row in rows["same"] + rows["changed"]:
        story = row["case"]["story"]
        debate = cases[story]["rounds"][0]
        edits = [h[row["slots"][a][0]["id"]]["facts"] for a in arms]
        if any("addressed" not in f for f in edits):
            unclear.append(story)
            continue
        group = "same" if debate["target"] == debate["protect"] else "different"
        groups[group].append(edits)
    print("Unclear targets", *sorted(unclear))
    for group, stories in sorted(groups.items()):
        print(group, "spread numbers", len(stories))
        print("Arm  Kept  Changed target  Both  Both and pass  No word changes in any spread")
        for arm, column in zip(arms, zip(*stories)):
            print(arm, sum(x["kept"] for x in column), sum(x["addressed"] for x in column),
                  sum(x["kept"] and x["addressed"] for x in column),
                  sum(x["kept"] and x["addressed"] and x["passed"] for x in column),
                  sum(not x["changed"] for x in column))
        for edits in sorted(stories, key=lambda s: s[0]["story"]):
            both = [f["kept"] and f["addressed"] for f in edits]
            story = edits[0]["story"]
            if story == "story-0618" or both[0] == both[1] != both[2]:
                d = cases[story]["rounds"][0]
                print(story, edits[0]["model"], "change", d["target"], "keep", d["protect"],
                      "changes", *(x["changed"] for x in edits), "pass", *(x["passed"] for x in edits))
    print("Outside the filter, 0023. Same target and defense, mediator chose a different spread")
    print([h[a+"1-22"]["facts"]["changed"] for a in arms])


def pool(h):
    """When the highlighted fact survives, can the recommendation still change?"""
    arms = ("selected", "repeat", "status")
    rows = h.patterns(kind="reading", by=["lookup"], arm="arm", arms=arms, measure="parent")
    print("Pool", h.revision, "· incomplete lookups", len(rows["unresolved"]))
    counts = Counter()
    for row in rows["same"] + rows["changed"]:
        keys = [row["slots"][a][0]["id"] for a in arms]
        readings = [h[k]["facts"] for k in keys]
        if not readings[-1]["attached"]:
            counts["already supplied"] += 1
            continue
        checks = [h[k.removeprefix("reading/")+"/comparison"]["facts"] for k in keys]
        if not all(c["matches_focus"] for c in checks):
            label = "focus disagreement"
        elif readings[0]["parent"] != readings[1]["parent"]:
            label = "repeat differs"
        elif checks[0]["matches_parent"] == checks[-1]["matches_parent"]:
            label = "same parent agreement"
        else:
            label = "gained agreement" if checks[-1]["matches_parent"] else "lost agreement"
        counts[label] += 1
        print(row["case"]["lookup"], *(f["parent"] for f in readings), "·", label)
    print(dict(counts))


if __name__ == "__main__":
    from review import load
    board(*load())
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "java-formal-verification"))
    import pool_status
    pool(pool_status.inventory(pool_status.RECEIPTS.read_bytes(), pool_status.PIN))
