"""Compare the worker reader with a generated schedule before and after dropping evidence."""
from collections import Counter
from datetime import datetime, timedelta, timezone
import random
import sys

from . import admission, digest, encode, files, workers


def _sample(rng):
    # The oracle tracks sub-second releases independently of the reader. Pools
    # have room for early work. Losing a receipt never frees an occupied slot.
    origin = datetime(2026, 12, 1, tzinfo=timezone.utc)

    def clock(t):
        return (origin + timedelta(seconds=int(t))).isoformat()

    capacity = rng.randint(3, 16)
    limit = rng.randint(1, capacity)
    facts, old, new, active, blocked = [], {}, {}, {}, set()
    now = 0
    for number in range(1, 81):
        now += rng.choice([0, 0, 0, .12, 1, 1.4])
        early = rng.random() < .18
        while True:
            active = {k: end for k, end in active.items() if end > now}
            if len(active) + 1 + int(early) <= capacity:
                break
            now = min(active.values())
        key = f"job-{number:03d}"
        conflict = len(active) + 1 + int(early) > limit
        record = workers.slots.assignment("0" * 32, number, active, early)
        start = now + rng.choice([0, .05, .5, 1.25])
        finish = start + rng.uniform(.03, 9)
        active[number] = finish + rng.uniform(.03, 2)
        if rng.random() < .12:
            continue
        if conflict:
            blocked.add(key)
        worker = dict(group="a" * 64, workers=capacity, cpus=4, memoryBudgetBytes=20000, isolation="none")
        old[key] = dict(worker=worker, attemptNumber=1)
        new[key] = dict(worker=dict(worker, assignment=record), attemptNumber=1)
        facts.append(dict(id=key, admittedAt=clock(now), startedAt=clock(start), finishedAt=clock(finish),
                          purpose=rng.choice(["test", "resolve"]), runnerCommit="c" * 40,
                          runnerDigest="d" * 64, status=rng.choice(["passed", "failed"])))
    history = dict(schema=files.HISTORY, jobs=facts, revision="a" * 40, sourceGaps=0)
    return history, limit, blocked, new, old


def experiment(seed, runs):
    if runs <= 0:
        raise ValueError("supply a positive number of schedules")
    rng, counts = random.Random(seed), Counter()
    for n in range(1, runs + 1):
        history, limit, expected, claims, clocks = _sample(rng)

        def replay(inputs):
            data = dict(history=history, inputs=inputs, schema=admission.HISTORY)
            report = workers.review(data, "simulation", limit, ["test"])
            changed = {r["id"] for r in report["rows"] if r["outcome"] in ("intended", "unexpected")}
            return report, changed

        exact, identified = replay(claims)
        partial, lower = replay(clocks)
        total = partial["summary"]
        tests = {r["id"] for r in history["jobs"] if r["purpose"] == "test"}
        passes = {r["id"] for r in history["jobs"] if r["status"] == "passed"}
        checks = {
            "baseline": not (total["violations"] or exact["summary"]["violations"]),
            "claim decisions": identified == expected,
            "individual clock conflicts": lower <= expected,
            "conflict minimum": total["minimum"] <= len(expected),
            "passing minimum": total["minimumPasses"] <= len(expected & passes),
            "scope minimum": total["extraUnexpected"] + total["unexpected"] <= len(expected - tests),
            "group membership": all(len(expected.intersection(t["members"])) >= t["extra"] for t in partial["ties"]),
        }
        for name, matched in checks.items():
            if not matched:
                raise ValueError(f"simulation failed on {name} at schedule {n}. Reproduce with --seed {seed} --runs {n}")
        counts.update(generated=80, retained=len(claims), conflicts=len(expected),
                      identified=len(lower), minimum=total["minimum"], ties=len(partial["ties"]))
    return dict(schema="factory-worker-simulation/v1", seed=seed, runs=runs, counts=dict(counts),
                rulesSha256=files.source_digest(workers.slots), readerSha256=files.source_digest(workers),
                simulationSha256=files.source_digest(sys.modules[__name__]))


def run(args, offline):
    sys.addaudithook(offline)
    report = experiment(args.seed, args.runs)
    pin = digest(encode(report))
    if args.expect and args.expect != pin:
        raise ValueError("simulation report differs from the supplied pin")
    if args.json:
        print(encode(report).decode())
    else:
        c = report["counts"]
        print(f"Seed {args.seed} · {args.runs:,} simulated schedules · {c['generated']:,} starts · "
              f"{c['retained']:,} retained receipts")
        print(f"All claim decisions matched · {c['conflicts']:,} conflicts")
        print(f"Clocks alone identified {c['identified']:,} and established at least {c['minimum']:,} "
              f"including {c['ties']:,} tied groups. All bounds held in this sample.")
        print("Simulation SHA-256", pin)
    return 0
