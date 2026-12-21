"""Would the two worker votes send the same manuscript into another debate?"""
from collections import Counter
from pathlib import Path
import sys


def recommendation(pair):
    if "MORE" in pair:
        return "requested"
    return "stop" if pair == ["DONE", "DONE"] else "unclear"


def recall(h, data, question):
    watch = h.watch_patterns(**question)
    print("Pelican", h.revision, watch.summary()["cases"])
    print("Vote coverage in Short, Echo, Linked order", watch.coverage()["coverage"])
    groups = Counter()
    for case in data["cases"]:
        if "recall" not in case:
            continue
        for branch, record in case["recall"]["branches"].items():
            votes = []
            for speaker in ("critic", "defender"):
                row = watch.case(dict(story=case["id"], branch=branch, speaker=speaker))
                replies = []
                for arm in question["arms"]:
                    [answer] = row["slots"][arm]
                    if answer["id"] != "decision/" + record["votes"][speaker][arm]:
                        raise ValueError("decision and dispatch disagree")
                    replies.append("?" if "gap" in answer else "MORE" if answer["value"] else "DONE")
                votes.append(replies)
            outcomes = [recommendation(list(pair)) for pair in zip(*votes)]
            short, echo, linked = [o == "stop" for o in outcomes]
            if linked == bool(record["rounds"]):
                raise ValueError("first debate disagrees with Linked votes")
            request = record["request"]
            groups[request, "branches"] += 1
            if short != echo:
                groups[request, "controls differ"] += 1
            elif short != linked:
                groups[request, "stop" if linked else "continue"] += 1
                if all("?" not in pair for pair in votes):
                    groups[request, "all six clear"] += 1
                print(case["id"], branch, request, "critic", *votes[0], "defender", *votes[1],
                      "→", *outcomes)
    print("Short and Echo are alternative counts. Only Linked governed the next step.")
    for request in ("READERS", "FIRST", "PASS", "?"):
        print(request, "branches", groups[request, "branches"],
              "controls differ", groups[request, "controls differ"],
              "controls agree but Linked differs · stop", groups[request, "stop"],
              "continue", groups[request, "continue"], "all six clear", groups[request, "all six clear"])


def pool(h):
    """Compare the highlighted finding and recommendation on the same lookup roster."""
    arms = ["selected", "repeat", "status"]
    base = dict(kind="reading", by=["lookup"], arm="arm", arms=arms)
    seen = h.watch_patterns(**base, measure="seen")
    parent = h.watch_patterns(**base, measure="parent")
    print("Commons Pool", h.revision, "violation", seen.summary()["cases"],
          "disposition", parent.summary()["cases"])
    print("Disposition coverage", parent.coverage()["coverage"])
    counts = Counter()
    for record in h.rows():
        if record["kind"] != "lookup":
            continue
        key = dict(lookup=record["facts"]["lookup"])
        a, b = seen.case(key), parent.case(key)
        statuses = a["status"], b["status"]
        counts[statuses] += 1
        if "changed" in statuses:
            print(key["lookup"], "violation", [a["slots"][s][0]["value"] for s in arms],
                  "disposition", [b["slots"][s][0]["value"] for s in arms])
    print("Violation and disposition together", dict(sorted(counts.items())))


if __name__ == "__main__":
    from review import load, QUESTION
    recall(*load(), QUESTION)
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "java-formal-verification"))
    import pool_status
    pool(pool_status.inventory(pool_status.RECEIPTS.read_bytes(), pool_status.PIN))
