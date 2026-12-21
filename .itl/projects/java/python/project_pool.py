"""Check the public Commons Pool projection against the trial schedule and attempt receipts."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "loops/java-formal-verification"))
import pool_status
from itl_inference import require


def project():
    return pool_status.inventory(pool_status.RECEIPTS.read_bytes(), pool_status.PIN)


def check(h, spec):
    # Build the population from the planned protocol before looking at any results.
    planned = [f"{wave}-{i}-ask" for wave, tasks in enumerate(pool_status.trial.schedule(status=True))
               for i in range(len(tasks))]
    require(len(planned) == 36 and spec["roster"] == planned, "changed Pool schedule")
    require(spec["question"]["arms"] == list(pool_status.trial.ARMS), "changed reading order")
    # Use the actual attempt receipts as a second calculation, independent of reading rows.
    attempts = {r["id"]: r["facts"] for r in h.rows() if r["kind"] == "attempt" and "stage" in r["facts"]}
    expected = {("selected", arm, field): {} for arm in ("repeat", "status") for field in ("parent", "seen")}
    changed_text = set()
    for lookup in planned:
        first, repeat, status = [attempts.get(lookup.removesuffix("ask") + arm) for arm in pool_status.trial.ARMS]
        for (_, arm, field), cases in expected.items():
            other = repeat if arm == "repeat" else status
            if not first or not other or not first["answer"] or not other["answer"]:
                cases[lookup] = "unresolved"
            else:
                cases[lookup] = "changed" if first["answer"][field] != other["answer"][field] else "same"
        if first and repeat and status:
            require(first["prepared"] == repeat["prepared"], f"different repeat input at {lookup}")
            different = first["prepared"] != status["prepared"]
            require(different == status["attached"], f"attachment mismatch at {lookup}")
            if different:
                changed_text.add(lookup)

    def changed(arm, field):
        return {k for k, v in expected["selected", arm, field].items() if v == "changed"}

    parent, seen = changed("status", "parent"), changed("status", "seen")
    require(len(parent) == 6 and seen == {"1-3-ask"} and not parent & seen, "changed Pool responses")
    require(len(changed_text) == 8 and changed_text == parent | seen | {"5-4-ask"}, "wrong text changes")
    require(changed("repeat", "parent") == {"2-4-ask"} <= parent, "missing repeat disagreement")
    require(all(list(cases.values()).count("unresolved") == 14 for cases in expected.values()),
            "unexpected missing readings")
    print("Commons Pool · 36 planned lookups, 8 changed prepared inputs, 14 unresolved")
    for name, keys in (("Recommendation changed", parent), ("Reported violation changed", seen)):
        print(name, *sorted(keys))
    return expected
