"""Would one vote per seat on each distinct text change the advice decision?

Hold the objection fixed within each story. Pool fresh readings of the
same manuscript by reader seat through the second edit on both paths,
including the unchanged start. Allow either vote for a seat that split
or gave an unclear answer. Count its vote once wherever that text occurs.
Seats may disagree. A majority still requires two YES votes. The bounds
are exact for this rule and assign no probabilities to admissible votes.
"""
from collections import Counter, defaultdict
from pathlib import Path
import sys


def majority_range(readings):
    if len(readings) != 3 or not all(readings):
        raise ValueError("expected three reader seats with observations")
    return tuple(int(sum(f(v) for v in readings) >= 2) for f in (min, max))


def contrast(left, right):
    if left is None or right is None:
        return "unclear"
    if left == right:
        return "tie"
    return "choice" if right else "sealed"


def pelican(h, data):
    print("Pelican", h.revision)
    # The private verifier checked equality of initial grading inputs.
    # Corrective retries can change the final prompt, so report them too.
    by = ["story", "identity", "reader"]
    groups = h.repeats(kind="petition-grade", by=by, measure="yes")
    if groups["unknown"]:
        raise ValueError("missing grade key")
    seats = defaultdict(dict)
    conflicts, examples, affected = Counter(), {}, set()
    for group in groups["groups"]:
        key = group["case"]
        story, identity, seat = (key[k] for k in by)
        votes = {}
        for row in group["records"]:
            facts = h[row["id"]]["facts"]
            if facts["round"] > 2:
                continue
            if not facts["clean"]:
                affected.add(story)
            votes[row["id"]] = row["value"]
        if not votes:
            continue
        choices = set(votes.values())
        status = ("unclear" if None in choices else "split" if len(choices)>1 else
                  "stable" if len(votes)>1 else "single")
        conflicts[status] += 1
        if status == "split":
            examples.setdefault("repeated seat changed", (story, seat, votes))
        seats[story, identity][seat] = {False, True} if None in choices else choices
    print("Fresh readings through round two · by story, text and reader", dict(conflicts))
    print("Stories with a grading retry through round two", sorted(affected))

    ranges, observed = defaultdict(list), defaultdict(Counter)
    for c in data["cases"]:
        if "petition" not in c:
            continue
        t, story = c["petition"], c["id"]
        books = [t[a][1] for a in ("sealed", "choice")]
        names = ["petition/second/"+b["edit"] for b in books]
        rows = [h[name]["facts"] for name in names]
        ids = [r["identity"] for r in rows]
        votes = [[h["grade/"+k]["facts"].get("yes") for k in b["grades"]] for b in books]
        actual = contrast(*(r.get("majority") for r in rows))
        a, b = (majority_range(list(seats[story, i].values())) for i in ids)
        delta = (0, 0) if ids[0]==ids[1] else (b[0]-a[1], b[1]-a[0])
        if t["opened"]:
            labels = ["OPEN", "prior "+rows[0]["prior"]]
            if story not in affected:
                labels.append("OPEN without grading retries")
            for n, pair in enumerate(zip(*votes, strict=True), 1):
                observed["reader slot "+str(n)][contrast(*pair)] += 1
            if ids[0]==ids[1]:
                labels.append("OPEN identical edits")
            if actual in ("sealed","choice"):
                outcome = ("same manuscript" if ids[0]==ids[1] else "can reverse" if delta==(-1, 1)
                           else "can tie" if 0 in delta else "persists")
                examples.setdefault(actual+" only · "+outcome, (story, names, votes, delta))
        else:
            labels = ["no disclosure"]
        for label in labels:
            ranges[label].append(delta)
            observed[label][actual] += 1
    print("Round two · observed directions, then possible net Choice minus Sealed YES")
    for label, counts in observed.items():
        limits = tuple(map(sum, zip(*ranges[label]))) if label in ranges else ()
        print(label, sum(counts.values()), dict(counts), *limits)
    for label, example in examples.items():
        print(label, *example)


def pool():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"java-formal-verification"))
    import pool_status
    h = pool_status.inventory(pool_status.RECEIPTS.read_bytes(), pool_status.PIN)
    print("Commons Pool", h.revision)
    for measure in ("parent", "seen"):
        result = h.repeats(kind="attempt", by=["model","prepared"],
                           where=dict(stage="decide"), measure=measure)
        print(measure, result["cases"], "pairs", result["pairs"])
        for group in result["groups"]:
            if group["status"]=="changed":
                for record in group["records"]:
                    f = h[record["id"]]["facts"]
                    print(record["id"], f["item"], f["route"], f["parent"], f["seen"])
    slots = h.watch_patterns(kind="reading", by=["lookup"], arm="arm",
                             arms=list(pool_status.trial.ARMS), measure="parent")
    print("Planned lookups including absent decisions", slots.summary()["cases"])


if __name__ == "__main__":
    from review import load
    pelican(*load())
    pool()
