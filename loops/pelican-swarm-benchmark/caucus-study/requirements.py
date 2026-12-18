"""Check the six Caucus boundaries and ask which depend on retries. No model calls."""
from collections import Counter
from itertools import product
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

import barriers
from quick import ARMS, SOURCE, describe, load

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "engine/python"))
from itl_inference import Ledger, require


def question(index, rows, scope, needs):
    groups, paths = {}, {}
    for story, case in index["stories"].items():
        i = int(story[-4:]) - 1
        grades, _, drafts, repeat = describe(rows, case, i)
        for arm in ARMS:
            keys = [f"a{arm}{s}1-{i}" for s in ("casekeep", "casetake")]
            if needs == "all":
                edit = drafts[arm][1]["edit"]
                keys.extend(grades[edit] + repeat[edit])
            group = {"studio": "all", "crew": story, "path": story + "/" + arm}[scope]
            groups.setdefault(group, []).extend("post/" + k for k in keys)
            paths[story, arm] = group
    return dict(kind="post", modes=["external"], groups=groups), paths


def count(paths, ready):
    per_crew = Counter(story for (story, arm), group in paths.items() if group in ready)
    return sum(per_crew.values()), sum(n == len(ARMS) for n in per_crew.values())


def check(h, index, rows):
    """Also accepts the full inventory from review.load()."""
    print("Rule · paths and paired crews with inputs · same counts requiring first attempts")
    for scope, needs in product(barriers.SCOPES, barriers.NEEDS):
        q, paths = question(index, rows, scope, needs)
        w = h.watch_requirements(**q)
        expected = barriers.evaluate(index, rows, scope, needs)
        gaps = {g: set(w.case(g)["unknown"]) for g in q["groups"]}
        require(not w.summary()["excluded"] and not w.summary()["absent"], "unexpected slot")
        for r in expected["paths"]:
            group = paths[r["story"], r["arm"]]
            require(gaps[group] == {"post/" + k for k in r["missing"]}, "different gaps")
        ready = set(w.answer()["ready"])
        totals = count(paths, ready)
        require(totals == (expected["eligible"], expected["both"]), "different coverage")
        first = h.requirements(**q, field="attempts", value=1)
        retried = {k for ids in q["groups"].values() for k in ids
                   if rows[k.removeprefix("post/")][1]["status"].endswith("+ok")}
        require(set(first["excluded"]) == retried, "different retries")
        print(scope, needs, *totals, "·", *count(paths, set(first["ready"])))
    print("These are input checks. Changing retries could also change later replies.")


def compact(rows):
    """Project only post availability and attempts in table order, without prompt ancestry."""
    h = Ledger()
    for k, (line, row) in rows.items():
        if "prior" in row:
            continue
        state = row["status"].split("+")[-1]
        h.add("post/" + k, "post", f"caucus.csv:{line}#{SOURCE}", facts={"attempts": int(row["attempts"])},
              mode="external" if state == "ok" else "gap", gaps={} if state == "ok" else {"reply": state})
    return h


def incremental(h, index, rows):
    """Reorder one observation in the compact projection. This is an offline replay."""
    groups = {}
    for scope, needs in product(barriers.SCOPES, barriers.NEEDS):
        q, _ = question(index, rows, scope, needs)
        groups.update({scope + "/" + needs + "/" + g: ids for g, ids in q["groups"].items()})
    q = dict(kind="post", modes=["external"], groups=groups)
    ledger = Ledger()
    watch = ledger.watch_requirements(**q)
    held = "post/aclosedcasekeep1-28"
    elapsed = []
    for row in h.rows():
        if row["id"] == held:
            continue
        ledger.add(**row)
        start = perf_counter_ns()
        watch.summary()
        elapsed.append(perf_counter_ns() - start)
    earlier = watch.answer()
    require(earlier == ledger.requirements(**q) and earlier["absent"] == [held], "wrong pending slot")
    ledger.add(**h[held])
    restored = watch.answer()
    require(restored == ledger.requirements(**q) and restored["ready"] == h.requirements(**q)["ready"],
            "different restored groups")
    new = sorted(set(restored["ready"]) - set(earlier["ready"]))
    require(earlier["absent"] == [held] and len(new) == 4, "different restored scope")
    print("Withheld then restored", held, "· newly ready", *new)
    print(len(elapsed), "summary updates after append across", len(groups), "groups · µs median", round(median(elapsed) / 1000, 2),
          "p95", round(sorted(elapsed)[len(elapsed) * 95 // 100] / 1000, 2))


if __name__ == "__main__":
    index, rows = load()
    h = compact(rows)
    print("Post status projection", h.revision)
    check(h, index, rows)
    incremental(h, index, rows)
