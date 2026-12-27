"""Exercise only disposable script histories. Print counts and resource measurements, never payloads."""
from __future__ import annotations

import argparse
import json
import resource
from time import perf_counter

from factory.base.refs import encoded, key
from factory.script_dark_example import START, TOOL
from factory.services import script_sample as sample
from factory.services.script_dark import PATHS, digest, require
from factory.services.script_dark_fixture import fixture
from factory.services.script_dark_render import frozen_sample as decisions

CANDIDATE = key(["invented candidate", "script comparison", 1])


def threshold(n, prospective, dates):
    """Exercise only the pair reducer. The producer and Git joins have their own disposable example."""
    counts = dict(changed=0, unchanged=0, lateInputs=0, retries=0, recovered=0, sameCode=0)
    state = dict(totals=counts, trees={}, groups={}, after=False, windows=0, gaps=[], open={},
                 scans=0, verified=0, end=dict(records=0))
    # Return to the first input after the cut. It must never acquire prospective credit.
    history = [(i % n, f"2026-12-{1 + i * dates // (n + 1):02d}") for i in range(n + 1)]
    cutoff = key(history[:n - prospective])
    for number, (i, day) in enumerate(history):
        if key(history[:number]) == cutoff:
            state["after"] = True
        group = key(["paths-modes-blobs", i, "classifier", "renderer"])
        files = {path:str(i).encode() for path in PATHS}
        fact = {p:digest(value) for p, value in files.items()}
        require(sample._pair(state, key([number, day]), group, files, dict(files), fact), "pair-control")
        counts["sameCode"] += 1
        counts["changed" if i % 2 else "unchanged"] += 1
        if number == 1:
            counts.update(lateInputs=1, retries=1, recovered=1)
        state["windows"] += 1
        state["verified"] += 1
        state["scans"] += 1
    return sample._report(state)


def controls():
    answer = []
    for n, after, enough in ((99,30,False), (100,29,False), (100,30,True)):
        one = threshold(n, after, 1)
        require(one == threshold(n, after, 12) and one["synthetic"]["passes"] == enough
                and not one["authorized"] and one["realInputs"] == 0, "threshold-control")
        answer.append(one["synthetic"])
    return dict(pairControls=answer, equalAcrossDates=True, authorized=False, realInputs=0)


def _read(f, packets, producer, cut):
    selection = sample.Selection(f.lab.repository, CANDIDATE, cut, producer)
    started = perf_counter()
    current = sample.Sample(selection)
    for index, packet in enumerate(packets):
        if index:
            current = sample.Sample.reopen(selection, *current.checkpoint())
        current.append(f, *packet)
    report = current.report(packets[-1][1])
    elapsed = perf_counter() - started
    replay = sample.Sample(selection)
    for packet in json.loads(json.dumps(packets)):
        replay.append(f, *packet)
    require(current.checkpoint() == replay.checkpoint() and report["complete"], "rebuild-disagrees")
    return dict(comparison=report, lastRead=current.work(), coldReplay=replay.work(),
                encodedPacketBytes=sum(len(encoded(p)) for p, _ in packets), readMs=round(elapsed * 1000, 2))


def resumed():
    with fixture() as f:
        f.land({**START, "verification/test-costs/example.json":"{}\n"})
        f.attempt()
        wait = f.freeze()
        f.land({"guide.md":"Read verification/tool.py.\n"})
        f.costs_ready()
        f.attempt(lose=True)
        published = f.freeze(wait[0]["end"])
        f.attempt()
        f.land({TOOL:"print(2)\n"})
        f.attempt()
        f.land({TOOL:START[TOOL]})
        f.attempt()
        last = f.freeze(published[0]["end"])
        before = f.sentinel()
        answer = _read(f, [wait, published, last], "q193", published[1])
        require(before == f.sentinel() and before[1:3] == (7,2), "ordinary-state-changed")
        return answer


def producer():
    from factory.services.script_observations import frozen_sample

    with frozen_sample() as (f, packet, pin):
        return _read(f, [(packet, pin)], "q211", pin)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--producer", action="store_true", help="read the disposable writer's frozen evidence")
    args = parser.parse_args()
    started = perf_counter()
    result = producer() if args.producer else resumed()
    result.update(controls(), decisions=decisions())
    print(json.dumps(dict(result, wallMs=round((perf_counter() - started) * 1000, 2),
                          readerPeakKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss), sort_keys=True))
