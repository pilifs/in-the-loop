"""Recompute two public reference challenges, independently of any future catalog extension.

Run only with a trusted source checkout. Java imports the checkout's historical reader.
Pelican reads data only. Withholding is local to the calculation. No source files change.
"""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
from unittest.mock import patch

BASELINE = "970785e0e054bdafb9366d28efcc34f7bc2bc0d7"
COHORT = "156d075a0a5fd1aabdfeb8e7c5448d5a5a76fbb6febc3145f6fc6520213d55de"
OPENINGS = "55c8fe3df6b9edb684a2775d8e3c1065ca7cfc7fa713303e74e5c57c21819bda"
VOTES = "07aeb06264b582907f5821df4832577f435b09fa571e6c545b02e4d2da2d7f7a"
VIEWS = ("budget", "attempt")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def checked(path, expected):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == expected, f"Different reference data at {path.name}")
    return raw


def java(root):
    src = root / "loops/java-formal-verification"
    cohort = json.loads(checked(src / "cohort.json", COHORT))
    sys.path.insert(0, str(src))
    import protection  # Explicit, trusted source check. Never run as a catalog hook.

    def read():
        data = protection.report(root=root)
        require(data["source"] == cohort["commit"] and data["scope"] == "all", "Wrong scope")
        require(len(data["requested"]) == len(data["questions"]) == 13, "Wrong cohort")
        return data["questions"]

    def covered(rows, view):
        return {k for k, row in rows.items() if row[view]["state"] == "covered"}

    base = read()
    b, a = (covered(base, view) for view in VIEWS)
    require((len(b), len(a), len(b & a), len(set(base) - b - a)) == (6, 6, 2, 3),
            "Inspect the historical evidence and reader before proceeding")
    for row in base.values():
        for view in VIEWS:
            require(row[view]["state"] == ("covered" if row[view]["jobs"] else "excluded"),
                    "Reference review is already incomplete")
    jobs = sorted({job for row in base.values() for v in VIEWS for job in row[v]["jobs"]})
    require(len(jobs) == 17, "Collect jobs from both readers")
    original = protection.review_order.receipt
    cases, profile = [], Counter()
    for job in jobs:
        def without(directory, attempt):
            if attempt["job"] == job:
                return None
            return original(directory, attempt)

        with patch.object(protection.review_order, "receipt", side_effect=without):
            changed = read()
        require(set(changed) == set(base), "Question roster changed")
        losses = {}
        for v in VIEWS:
            losses[v] = []
            for name in sorted(base):
                prior, current = base[name][v], changed[name][v]
                if job in prior["jobs"]:
                    require(current["state"] == "incomplete" and current["reason"],
                            f"Expected an explicit gap at {name}")
                    losses[v].append({"id": name, "reason": current["reason"]})
                else:
                    require(prior == current, f"Unexpected change at {name}")
        affected = sorted({x["id"] for rows in losses.values() for x in rows})
        shape = (len(losses["budget"]), len(losses["attempt"]), len(affected))
        profile[shape] += 1
        cases.append(dict(withheld=job, losses=losses, affected=affected))
    require(read() == base, "Original reader did not recover")
    require(profile == {(1, 0, 1): 8, (0, 1, 1): 6, (1, 2, 2): 2, (2, 0, 2): 1},
            "Unexpected loss profile")
    return dict(cohort=COHORT, source=cohort["commit"], questions=base, trials=cases,
                shared=sorted(b & a), budget_only=sorted(b - a), attempt_only=sorted(a - b),
                neither=sorted(set(base) - b - a),
                profile=[dict(budget=i, attempt=j, distinct=k, jobs=n)
                         for (i, j, k), n in sorted(profile.items())])


def pelican(root):
    raw = checked(root / ".itl/projects/pelican/fixtures/reserve.jsonl", OPENINGS)
    csv_raw = checked(root / "loops/pelican-swarm-benchmark/reserve-study/reserve.csv", VOTES)
    stream = io.StringIO(csv_raw.decode("ascii"))
    next(stream)  # Reserve version, followed by the CSV header.
    codes = {n: r["code"] for n, r in enumerate(csv.DictReader(stream), 3)}
    rows = [json.loads(line) for line in raw.splitlines()[1:]]
    require(len(rows) == len({r["id"] for r in rows}) == 162, "Wrong opening population")

    def outcome(votes):
        return "critic" if votes.count("KEEP") >= 2 else "defender"

    seen, cases, counts = set(), [], Counter()
    for row in rows:
        facts = row["facts"]
        lines = facts["vote_lines"]
        require(len(lines) == 3 and row["source"] == "reserve.csv#" + VOTES, "Wrong sources")
        votes = [codes[n] for n in lines]
        require(set(votes) <= {"KEEP", "TAKE"}, "This binary challenge needs complete votes")
        require(outcome(votes) == facts["slot"], "Published opening disagrees with the tally")
        for i, line in enumerate(lines):
            require(line not in seen, "A shared vote line needs a different trial design")
            seen.add(line)
            visible = votes[:i] + votes[i + 1:]
            # Use only the visible votes and the declared alternatives in the calculation.
            possible = sorted({outcome(visible + [v]) for v in ("KEEP", "TAKE")})
            state = "determined" if len(possible) == 1 else "unresolved"
            counts[facts["arm"], state] += 1
            cases.append(dict(opening=row["id"], withheld=line,
                              visible_lines=lines[:i] + lines[i + 1:],
                              record="incomplete", possible=possible, state=state))
    arms = {a: {s: counts[a, s] for s in ("determined", "unresolved")}
            for a in ("plain", "repeat", "swap")}
    require([(v["determined"], v["unresolved"]) for v in arms.values()] ==
            [(120, 42), (108, 54), (118, 44)], "Unexpected Reserve results")
    return dict(openings=OPENINGS, votes=VOTES, by_arm=arms, trials=cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help="Trusted source tree with public inputs")
    parser.add_argument("--only", choices=("java", "pelican", "both"), default="both")
    parser.add_argument("--json", action="store_true", help="Include full case membership")
    args = parser.parse_args()
    root = args.checkout.resolve()
    result = {"reference_commit": BASELINE}
    if args.only in ("java", "both"):
        result["java"] = java(root)
    if args.only in ("pelican", "both"):
        result["pelican"] = pelican(root)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
        return
    if "java" in result:
        print("Java | 13 questions | six covered per reader | two shared | 17 trials")
        for item in result["java"]["profile"]:
            print("  {jobs} receipts each cost {budget} budget, {attempt} attempt, "
                  "{distinct} distinct questions".format(**item))
    if "pelican" in result:
        print("Pelican | 162 openings | 486 trials | every complete tally loses one input")
        for arm, values in result["pelican"]["by_arm"].items():
            print(" ", arm, values)
        print("  Winner determined in 346 trials and unresolved in 140")


if __name__ == "__main__":
    main()
