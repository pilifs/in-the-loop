"""Check what a capacity counterproposal leaves hidden when earlier reservations are unavailable."""
from collections import Counter
import random
import sys

from . import admission, capacity, capacity_fork, capacity_simulation, digest, encode, files, occupancy, reservations


def trial(sample):
    history, policy, expected, claims, clocks = sample

    def review(inputs):
        data = dict(history=history, inputs=inputs, schema=admission.HISTORY)
        return reservations.Review(data, "simulation", policy["allow"])

    limits = {field: policy[field] for _, field, _ in capacity_fork.FIELDS}
    complete, partial = review(claims), review(clocks)
    original = complete.view(**limits)
    if original["summary"]["violations"] or any(set(r["exceeded"]) != expected[r["id"]] for r in original["rows"]):
        raise ValueError("original claim gates disagree with the generated assignments")
    counts = Counter()
    full = complete.protect([limits])["trials"][0]["covered"]
    if full["raised"]:
        counts["fullAdjusted"] += 1
        if full["unknownOutside"]:
            raise ValueError("full adjustment failed to preserve an outside job")
        # On this generator's grid even one smaller increment on a
        # raised dimension must expose an actual out-of-scope admission.
        revised = full["ceilings"]
        for field, step in (("workers", 1), ("cpus", .25), ("memoryGiB", .5)):
            if limits[field] < revised[field]:
                smaller = dict(revised, **{field: revised[field] - step})
                if not complete.view(**smaller)["summary"]["unexpected"]:
                    raise ValueError("raised a ceiling beyond the observed need")
                counts["tightened"] += 1
    elif original["summary"]["unexpected"]:
        raise ValueError("missed a conflict outside scope")
    candidate = partial.protect([limits])["trials"][0]["covered"]
    if candidate["raised"]:
        counts["clockAdjusted"] += 1
        actual = complete.view(**candidate["ceilings"])
        if candidate["summary"]["minimum"] > actual["summary"]["changed"]:
            raise ValueError("clock minimum overstates the actual conflicts")
        if candidate["unknownOutside"]:
            counts["unresolved"] += 1
        hidden = actual["summary"]["unexpected"]
        if hidden:
            if not candidate["unknownOutside"]:
                raise ValueError("credited preservation despite a hidden conflict")
            counts["affected"] += 1
            counts["hidden"] += hidden
    return counts


def experiment(seed, runs):
    if runs <= 0:
        raise ValueError("supply a positive number of schedules")
    rng, totals = random.Random(seed), Counter()
    for n in range(1, runs + 1):
        try:
            totals.update(trial(capacity_simulation._sample(rng)))
        except ValueError as exc:
            raise ValueError(f"{exc} at schedule {n}. Use --capacity-forks --seed {seed} --runs {n}") from exc
    modules = [capacity.gate, capacity.slots, capacity.workers, capacity, capacity_simulation, capacity_fork,
               occupancy, reservations, sys.modules[__name__]]
    fields = ("fullAdjusted", "tightened", "clockAdjusted", "unresolved", "affected", "hidden")
    return dict(schema="factory-capacity-calibration/v1", seed=seed, runs=runs,
                counts={k: totals[k] for k in fields},
                sources={m.__name__: files.source_digest(m) for m in modules})


def run(args, offline):
    sys.addaudithook(offline)
    result = experiment(args.seed, args.runs)
    pin = digest(encode(result))
    if args.expect is not None and args.expect != pin:
        raise ValueError("capacity fork simulation differs from the supplied pin")
    if args.json:
        print(encode(result).decode())
    else:
        c = result["counts"]
        print(f"Seed {args.seed} · {args.runs:,} generated schedules · changes intended only on tests")
        print(f"Reservations · {c['fullAdjusted']:,} adjustments preserved every retained non-test admission · "
              f"{c['tightened']:,} tighter alternatives each conflicted")
        print(f"Clocks · {c['clockAdjusted']:,} adjustments · {c['unresolved']:,} lacked preservation evidence")
        print(f"With reservations restored, {c['affected']:,} clock adjustments had a conflict outside scope "
              f"({c['hidden']:,} admissions). None passed the preservation check.")
        print("Simulation only. These rates do not estimate the factory's risk.")
        print("Simulation SHA-256", pin)
    return 0
