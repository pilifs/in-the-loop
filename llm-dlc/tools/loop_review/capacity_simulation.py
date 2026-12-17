"""Check admission replay against generated schedules with known reservations and release order."""
from collections import Counter
from datetime import datetime, timedelta, timezone
import random
import sys

from . import capacity, digest, encode, files, reservations


def _sample(rng):
    # The oracle uses integer quarters of a CPU, half GiB and centiseconds.
    # Admission charges last through release, including time spent after finish.
    workers, cpu, memory = rng.randint(4, 16), rng.randint(6, 18) * 4, rng.randint(10, 28) * 2
    reserve_cpu, reserve_memory = rng.randint(1, 3) * 4, rng.randint(1, 4) * 2
    # Sometimes change one ceiling in isolation. Other proposals combine limits.
    limits = dict(workers=workers, cpus=cpu, memoryBytes=memory)
    for k in rng.sample(list(limits), rng.randint(1, 3)):
        limits[k] = rng.randint({"workers": 1, "cpus": 4, "memoryBytes": 2}[k], limits[k])
    policy = dict(workers=limits["workers"], cpus=limits["cpus"] / 4, memoryGiB=limits["memoryBytes"] / 2,
                  allow=["test"])
    origin = datetime(2026, 12, 1, tzinfo=timezone.utc)

    def clock(t):
        return (origin + timedelta(seconds=t // 100)).isoformat()

    active, facts, claims, clocks, oracle = {}, [], {}, {}, {}
    now = 0
    for number, name in enumerate(rng.sample(range(80), 80), 1):
        now += rng.choice([0, 0, 0, 12, 100, 140])
        early = rng.random() < .18
        cores = rng.choice([1, 2, 4, 4, 6, 8, 8, 12])
        planned = rng.randint(1, 8)
        reserved = max(planned, 10) if rng.random() < .15 else planned
        tested_cpu = cores + (reserve_cpu if early else 0)
        tested_memory = reserved + (reserve_memory if early else 0)
        while True:
            active = {k: a for k, a in active.items() if a["release"] > now}
            n = len(active) + 1 + int(early)
            c = sum(a["cores"] for a in active.values()) + tested_cpu
            m = sum(a["reserved"] for a in active.values()) + tested_memory
            if n <= workers and c <= cpu and m <= memory:
                break
            now = min(a["release"] for a in active.values())
        start = now + rng.choice([0, 0, 5, 50, 125])
        finish = start + rng.randint(3, 900)
        release = finish + rng.randint(1, 200)
        if rng.random() >= .12:
            key = f"job-{name:03d}"
            oracle[key] = dict(workers=n, cpus=c, memoryBytes=m)
            facts.append(dict(id=key, admittedAt=clock(now), startedAt=clock(start), finishedAt=clock(finish),
                              purpose=rng.choice(["test", "resolve"]), status=rng.choice(["passed", "passed", "failed"]),
                              runnerCommit="c" * 40, runnerDigest="d" * 64))
            worker = dict(group="a" * 64, workers=workers, cpus=cpu / 4, memoryBudgetBytes=memory << 29,
                          jobCpus=cores / 4, jobMemoryBytes=planned << 29, isolation="none")
            clocks[key] = dict(worker=worker, attemptNumber=1)
            assignment = capacity.slots.assignment("0" * 32, number, active, early)
            floor = 2 << 30
            probes = []
            requests = [(cores, reserved)]
            if early:
                requests.append((tested_cpu, tested_memory))
            for q, h in requests:
                available = floor + (h << 29) + rng.choice([0, 1 << 20, 8 << 30])
                probes.append(dict(cpus=q / 4, memoryBytes=h << 29, availableBytes=available))
            observation = capacity.gate.observation(active, floor, probes)
            claims[key] = dict(worker=dict(worker, assignment=assignment, capacity=observation), attemptNumber=1)
        # A missing receipt does not release resources or remove its entry from later observations.
        active[number] = dict(release=release, cores=cores, reserved=reserved,
                              assignment=dict(sequence=number), cpus=cores / 4, memory=reserved << 29)
    history = dict(schema=files.HISTORY, revision="a" * 40, sourceGaps=0, jobs=sorted(facts, key=lambda f: f["id"]))
    exceeded = {k: {gate for gate, cost in demand.items() if cost > limits[gate]} for k, demand in oracle.items()}
    return history, policy, exceeded, claims, clocks


def _check(history, policy, expected, claims, clocks):
    def replay(inputs):
        study = reservations.simulated(history, inputs, policy["allow"])
        return study.view(**{k: policy[k] for k in ("workers", "cpus", "memoryGiB")}, audit=True)

    exact = replay(claims)
    partial = replay(clocks)
    total = partial["summary"]
    blocked = {k for k, gates in expected.items() if gates}
    passes = {f["id"] for f in history["jobs"] if f["status"] == "passed"}
    outside = {f["id"] for f in history["jobs"] if f["purpose"] not in policy["allow"]}
    identified = {r["id"] for r in partial["rows"] if r["exceeded"]}
    checks = {
        "baseline": not (total["violations"] or exact["summary"]["violations"]),
        "claim gates": {r["id"]: set(r["exceeded"]) for r in exact["rows"]} == expected,
        "claim totals": (exact["summary"]["preserved"] == len(expected) - len(blocked)
                         and exact["summary"]["unexpected"] == len(blocked & outside)
                         and exact["summary"]["passes"] == len(blocked & passes)),
        "clock gates": all(set(r["exceeded"]) <= expected[r["id"]] and
                           not (r["outcome"] == "preserved" and r["id"] in blocked) for r in partial["rows"]),
        "conflict bound": total["minimum"] <= len(blocked),
        "passing bound": total["minimumPasses"] <= len(blocked & passes),
        "scope bound": total["unexpected"] + total["extraUnexpected"] <= len(blocked & outside),
    }
    for tie in partial["ties"]:
        extra = blocked.intersection(tie["members"]) - identified
        if (tie["extra"] > len(extra) or tie["passes"] > len(extra & passes)
                or tie["unexpected"] > len(extra & outside)):
            return "tied group", None
    for name, matched in checks.items():
        if not matched:
            return name, None
    return None, dict(generated=80, retained=len(expected), conflicts=len(blocked), identified=len(identified),
                      minimum=total["minimum"], ties=len(partial["ties"]),
                      passes=len(blocked & passes), minimumPasses=total["minimumPasses"],
                      unexpected=len(blocked & outside), minimumUnexpected=total["unexpected"] + total["extraUnexpected"])


def experiment(seed, runs):
    if runs <= 0:
        raise ValueError("supply a positive number of schedules")
    rng, counts = random.Random(seed), Counter()
    for n in range(1, runs + 1):
        failure, sample = _check(*_sample(rng))
        if failure:
            raise ValueError(f"{failure} failed at schedule {n}. Reproduce with --capacity --seed {seed} --runs {n}")
        counts.update(sample)
    return dict(schema="factory-capacity-simulation/v1", seed=seed, runs=runs, counts=dict(counts),
                rulesSha256=files.source_digest(capacity.gate), slotsSha256=files.source_digest(capacity.slots),
                occupancySha256=files.source_digest(capacity.workers), readerSha256=files.source_digest(capacity),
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
        print(f"All claim decisions matched · {c['conflicts']:,} conflicts · {c['passes']:,} simulated passes · "
              f"{c['unexpected']:,} outside scope")
        print(f"Clocks identified {c['identified']:,} and established at least {c['minimum']:,} with "
              f"{c['ties']:,} tied groups, including at least {c['minimumPasses']:,} passes and "
              f"{c['minimumUnexpected']:,} outside scope. All bounds held in this sample.")
        print("Simulation SHA-256", pin)
    return 0
