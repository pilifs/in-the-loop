"""From the repository root, compare source-sensitive policies on saved Pool readings."""
from collections import Counter
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "loops/java-formal-verification"))
import pool_status


def compare(h):
    """Post hoc policy, selecting an observed answer per slot from the frozen trial."""
    policies = Counter()
    cases = {}
    for row in h.rows():
        if row["kind"] != "lookup":
            continue
        f = row["facts"]
        key = f["lookup"].removesuffix("ask")
        diagnostic = h[f["item"]]["facts"]["route"] == "first-level diagnostic"
        arms = dict(selected="selected", repeat="repeat", status="status",
                    selective="status" if diagnostic and f.get("route") == "replay" else "selected")
        cases[key] = {}
        for policy, arm in arms.items():
            slot = h["reading/" + key + arm]
            if slot["gaps"]:
                policies[policy, "unresolved"] += 1
                continue
            facts = h[key + arm + "/comparison"]["facts"]
            parent, focus = facts["matches_parent"], facts["matches_focus"]
            cases[key][policy] = (parent, focus)
            for label, n in dict(resolved=1, extra=slot["facts"]["attached"],
                                 parent=parent, focus=focus, both=parent and focus).items():
                policies[policy, label] += n
    for policy in ("selected", "repeat", "status", "selective"):
        print(policy, {k: n for (p, k), n in policies.items() if p == policy})
    for k, case in cases.items():
        if len(set(case.values())) > 1:
            print(k + "ask", *(p + "=" + "".join("Y" if x else "N" for x in v) for p, v in case.items()))


if __name__ == "__main__":
    history = pool_status.inventory(pool_status.RECEIPTS.read_bytes(), pool_status.PIN)
    print("Inventory", history.revision, "in parent/focus order")
    compare(history)
