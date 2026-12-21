"""Does a unanimous preference survive offering the original too?"""
from collections import Counter, defaultdict
from pathlib import Path
import sys


def forum(h, data, question):
    votes = h.watch_patterns(**question)
    print("Forum", h.revision, votes.summary()["cases"])
    print("Agreement across orders", votes.agreements()["agreements"])
    counts = defaultdict(Counter)
    for i, case in enumerate(data["cases"]):
        if "forum" not in case:
            continue
        story, f = case["id"], case["forum"]
        row = votes.case({"story": story})
        if row is None or row["status"] == "unresolved":
            print("Unresolved ballot", story)
            continue
        shortlist = f["ballots"]["shortlist"]
        chosen = shortlist["pick"]
        if chosen is None:
            print("No explicit shortlist choice", story)
            continue
        if len(set(f["identities"])) != 3:
            print("Duplicate texts in base, hold, open order", story, f["identities"], chosen)
            continue
        first, repeat, reverse, again = [row["slots"][s][0]["value"] for s in question["arms"]]
        result = "base" if chosen == "base" else "kept" if chosen == first else "switched"
        if first == repeat:
            counts["First and repeat agree"][result] += 1
        if first == reverse:
            counts["First and reverse agree"][result] += 1
        if row["status"] != "same":
            counts["Divided, compared with first"][result] += 1
            continue
        counts["Unanimous"][result] += 1
        counts["Unanimous for " + first][result] += 1
        counts["Unanimous, initial split " + str(f["split"])][result] += 1
        before = h[f"branch/{first}-{i}"]["facts"]["passed"]
        after = data["events"][f["last"]]["check"]["passed"]
        counts["Word test on unanimous choice and shortlist"][(before, after)] += 1
        if result != "kept":
            print(story, "unanimous", first, shortlist["id"], *shortlist["order"], "→", chosen,
                  "word test", before, after, "supervisor", f["ruling"])
    print("Overlapping selections. Compare shortlist against the first ballot.")
    for label, group in sorted(counts.items()):
        print(label, sum(group.values()), dict(group))


def pool(h):
    arms = ["selected", "repeat", "status"]
    votes = h.watch_patterns(kind="reading", by=["lookup"], arm="arm", arms=arms, measure="parent")
    print("Pool", h.revision, votes.summary()["cases"])
    print("Agreement across conditions", votes.agreements()["agreements"])
    groups = Counter()
    rows = votes.answer()
    for row in rows["same"] + rows["changed"]:
        slots = [row["slots"][s][0] for s in arms]
        first, repeat, third = [s["value"] for s in slots]
        if first != repeat:
            continue
        inputs = [h[s["id"].removeprefix("reading/")]["facts"]["prepared"] for s in slots]
        if inputs[0] != inputs[1]:
            raise ValueError("different repeat input")
        amended = inputs[0] != inputs[2]
        groups[amended, first != third] += 1
        if first != third:
            print(row["case"]["lookup"], first, repeat, "→", third, "input changed", amended)
    print("Matching first two calls by (input changed, recommendation changed)", dict(groups))


if __name__ == "__main__":
    from review import load, QUESTION
    forum(*load(), QUESTION)
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "java-formal-verification"))
    import pool_status
    pool(pool_status.inventory(pool_status.RECEIPTS.read_bytes(), pool_status.PIN))
