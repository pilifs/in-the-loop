"""Would the split between orders matter for the crew's next decision?"""
from collections import Counter
from itertools import combinations
from pathlib import Path
import sys


def agreement_counts(watch, second):
    result = watch.joint_agreements(second)
    print(result["question"]["measure"], "and", second, result["cases"],
          "excluded observations", result["excluded"], "unknown", result["unknown"])
    for row in result["joint"]:
        print(" ", row["pattern"], row["other"], row["cases"], row["example"])
    return result["joint"]


def pelican(h, data, question, grades):
    print("Pelican", h.revision, "in", *question["arms"], "order")
    agreement_counts(h.watch_patterns(**question), "prepared")
    clean = h.watch_patterns(**question, where={"clean": True})
    joint = agreement_counts(clean, "order")
    # Of the three possible partitions of a 2-2 split, only the first groups
    # replies by option order. The others pair one response of each order.
    counts = Counter()
    for row in joint:
        if row["other"] != [1, 1, 2, 2]:
            raise ValueError("expected two reminders in each order")
        counts[tuple(row["pattern"])] += row["cases"]
    print("Two against two · within orders, across by repetition, across diagonally",
          counts[1, 1, 2, 2], counts[1, 2, 1, 2], counts[1, 2, 2, 1])
    print("All six comparisons", clean.pairwise(combinations(question["arms"], 2))["pairs"])
    print("Anonymous manuscripts in", *grades["arms"], "order")
    agreement_counts(h.watch_patterns(**grades), "prepared")

    echo = dict(first="repeat", reverse="again")
    other = dict(first="reverse", reverse="first")
    speakers = ("critic", "defender")
    effects, examples, gates = Counter(), {}, Counter()
    pivotal = set()
    for c in data["cases"]:
        if "exchange" not in c:
            continue
        for r in c["exchange"]["rounds"]:
            n = r["n"]
            used = r["used"]
            values = {s: {v:h["vote/"+k]["facts"]["code"] for v,k in r["votes"][s].items()}
                      for s in speakers}
            actual = [values[s][used[s]] for s in speakers]
            # A local change of dispatch only. No answers are substituted
            # in the transcript and no later round is predicted.
            optional = 2 <= n <= 3
            if optional:
                if r["again"] != ("MORE" in actual):
                    raise ValueError("dispatch differs from assigned votes")
                switches = tuple(("MORE" in [values[s][change[used[s]]] for s in speakers]) != r["again"]
                                 for change in (echo, other))
                gates[switches] += 1
                examples.setdefault(("gate", *switches), (c["id"], n, values, used))
            for s, peer in (speakers, speakers[::-1]):
                case = clean.case(dict(story=c["id"], round=n, speaker=s))
                if not case or case["status"] != "changed":
                    continue
                a,b,u,v = (values[s][view] for view in question["arms"])
                if a != b or u != v:
                    continue
                outcome = ("required" if n == 1 else "cap" if not optional else
                           "peer MORE" if values[peer][used[peer]] == "MORE" else
                           "continued" if r["again"] else "stopped")
                grade = h["grade/"+r["grades"][r["pick"]]]["facts"]["code"]
                if optional and values[peer][used[peer]] != "MORE":
                    pivotal.add((c["id"], n))
                effects[a, u, outcome, grade] += 1
                examples.setdefault((a, u, outcome, grade), (c["id"], n, s, used, actual, r["last"]))
    if sum(effects.values()) != counts[1, 1, 2, 2]:
        raise ValueError("order splits and round inventory disagree")
    print(sum(gates.values()), "optional decisions including retries · switch on repeat, switch on reversal")
    for switches, count in gates.items():
        print(switches, count, examples["gate", *switches])
    print("Decisions a single stable order split could change", len(pivotal),
          "in", len({story for story, n in pivotal}), "stories")
    print("Stable order splits · original order, reversed, gate, outside grade")
    print("Required and capped rounds cannot change dispatch. Peer MORE masks a one-voter switch.")
    for group, count in effects.items():
        print(group, count, examples[group])


def pool():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "java-formal-verification"))
    import pool_status
    h = pool_status.inventory(pool_status.RECEIPTS.read_bytes(), pool_status.PIN)
    print("Commons Pool", h.revision, "in selected, repeat, status order")
    w = h.watch_patterns(kind="reading", by=["lookup"], arm="arm",
                         arms=["selected","repeat","status"], measure="parent")
    agreement_counts(w, "seen")
    agreement_counts(w, "attached")


if __name__ == "__main__":
    from review import load, QUESTION
    from exchange_review import GRADES
    pelican(*load(), QUESTION, GRADES)
    pool()
