"""Did the veto account for the difference, or did the proposals already differ?

Read three recorded majorities in comparison order. A is the second
Adopt proposal. P is the second Vote proposal, including rejections.
V is the version the Vote crew advanced. Count changes A to P and P to V
separately. No later vote or worker reaction is inferred.
"""
from collections import Counter, defaultdict
from pathlib import Path
import sys


def position(a, b, c):
    """Where does an ordered comparison disagree? These need not be time steps."""
    if None in (a, b, c):
        return "unresolved"
    if a == b:
        return "all agree" if b == c else "second only"
    if b == c:
        return "first only"
    return "offset" if a == c else "all different"


def ballot(h, keys):
    votes = [h["grade/"+k]["facts"] for k in keys]
    if len(votes) != 3 or len({v["identity"] for v in votes}) != 1:
        raise ValueError("expected three grades of the same manuscript")
    values = [v.get("yes") for v in votes]
    majority = next((x for x in (True, False) if values.count(x) >= 2), None)
    return votes[0]["identity"], majority


def pelican(h, data, question):
    print("Pelican", h.revision)
    rows, examples = defaultdict(Counter), {}
    kept, copies, patterns = Counter(), Counter(), Counter()
    for case in data["cases"]:
        if "accord" not in case:
            continue
        t, story = case["accord"], case["id"]
        left, right = t["adopt"][1], t["vote"][1]
        votes = tuple(h["post/"+right[k]]["facts"]["code"] for k in ("left","right","chair"))
        if right["kept"] != (votes.count("KEEP") >= 2):
            raise ValueError("unexpected Vote disposition")
        panels = {t["base"]: t["grades"], t["vote"][0]["edit"]: t["vote"][0]["grades"],
                  left["edit"]: left["grades"], right["edit"]: right["grades"]}
        keys = [left["edit"], right["edit"], right["last"]]
        (a, p, v), readings = zip(*(ballot(h, panels[k]) for k in keys))
        for arm, expected in (("adopt",(a,readings[0])), ("vote",(v,readings[2]))):
            f = h[f"accord/second/{arm}/{story}"]["facts"]
            if (f["identity"], f.get("majority")) != expected:
                raise ValueError("advanced version or majority differs")
        step = position(*readings)
        group = tuple(r["kept"] for r in t["vote"][:2])
        rows[group][step] += 1
        letters = "".join({True:"Y", False:"N", None:"?"}[x] for x in readings)
        patterns[letters] += 1
        witness = (story, keys, (a, p, v), letters, votes)
        if a == p and readings[0] != readings[1] and None not in readings[:2]:
            examples.setdefault("different grades on identical proposals", witness)
        examples.setdefault(step+" "+letters, witness)
        if right["kept"]:
            verdict = ("unresolved" if None in readings[1:] else "tie" if readings[1]==readings[2]
                       else "incumbent only" if readings[2] else "rejected proposal only")
            kept[verdict] += 1
            if p == v:
                copies[verdict] += 1
                examples.setdefault("veto of identical text · "+verdict, witness)

    print("Round two · A = Adopt proposal, P = Vote proposal, V = Vote result")
    print("First comparison A to P · second P to V · offset means A and V agree while P differs")
    for group, counts in sorted(rows.items()):
        print("Vetoes in rounds one and two", group, sum(counts.values()), dict(counts))
    print("All", dict(sum(rows.values(), Counter())))
    print("A P V majorities", dict(sorted(patterns.items())))
    complete = {k:n for k,n in patterns.items() if "?" not in k}
    a, p, v = (sum(n for k,n in complete.items() if k[i]=="Y") for i in range(3))
    print("Complete triples", sum(complete.values()), "· YES totals", a, p, v)
    print("Net Vote minus Adopt", v-a, "· proposals", p-a, "· second vetoes", v-p)
    print("Round two vetoes · majority YES on incumbent versus rejected proposal", dict(kept))
    print("Of these, identical texts", dict(copies))
    print("Examples · A P V manuscripts, text identities and YES majorities · critic, defender, mediator")
    for label, example in sorted(examples.items()):
        print(label, *example)

    watch = h.watch_patterns(**dict(question, where=dict(step="terminal")))
    print("Endpoints · original majorities and fresh readings in Adopt, Vote order")
    for cell in watch.sensitivity(["repeat"])["cells"]:
        print(cell["cases"], *cell["values"], cell["example"]["story"])


def pool():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"java-formal-verification"))
    import pool_status
    h = pool_status.inventory(pool_status.RECEIPTS.read_bytes(), pool_status.PIN)
    print("Commons Pool", h.revision)
    watch = h.watch_patterns(kind="reading", by=["lookup"], arm="arm",
                             arms=["selected","repeat","status"], measure="parent")
    print("Selected to identical repeat · repeat to status arm · comparison order only")
    counts = Counter()
    for cell in watch.sensitivity(["seen"])["cells"]:
        disposition, finding = cell["values"]
        pattern = position(*disposition), position(*finding)
        counts[pattern] += cell["cases"]
        print(cell["cases"], pattern, disposition, finding, cell["example"]["lookup"])
    print("Recommendation and highlighted violation", dict(counts))


if __name__ == "__main__":
    from review import load, QUESTION
    pelican(*load(), QUESTION)
    pool()
