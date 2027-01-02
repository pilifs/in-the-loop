"""One explicit disposable script comparison. Prints counts, never file or event contents."""
from __future__ import annotations

import argparse
import json

from factory.services import script_dark as evidence
from factory.services.script_dark_fixture import fixture
from factory.services.script_dark_render import compare, frozen_sample

TOOL = "verification/tool.py"
START = {"jobs/script_inventory.py":"# inert fixture marker\n", TOOL:"print(1)\n"}


def exercise(full=False):
    packets, times = [], []
    with fixture() as f:
        series = evidence.Series()

        def take():
            packet = f.freeze(series.end)
            packets.append(packet)
            series.extend(*packet)

        if full:
            f.land({TOOL:"print(0)\n"})
            f.attempt()  # the marker is not yet present
            f.land({**START, "verification/test-costs/example.json":"{}\n"})
            f.attempt()  # wait for the costs prerequisite
            take()
            f.land({"guide.md":"Run verification/tool.py.\n"})
            f.costs_ready()
            f.attempt(lose=True)
            take()
            f.attempt()  # settle the earlier result
            f.land({TOOL:"print(2)\n"})
            f.attempt()  # unchanged outputs
            f.land({TOOL:START[TOOL]})
            f.attempt()  # same relevant input as the first complete pair
            f.land({"another.md":"Read verification/tool.py.\n"}, caller=True)
        else:
            f.land(START)
            f.attempt()
        take()
        before = f.sentinel()
        report = compare(f,series,timings=times)
        cold = evidence.Series()
        for packet in json.loads(json.dumps(packets)):
            cold.extend(*packet)
        evidence.require(compare(f,cold) == report and before == f.sentinel(), "nonrepeatable-comparison")
        evidence.require(before[1:3] == (7,2),"qualification-changed")
        return dict(report, windows=len(packets), end=packets[-1][1], coldAgrees=True,
                    comparisonMs=[round(ms,2) for ms in times])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full-fixture",action="store_true",help="include the retry, later inputs and caller-only cut")
    args = parser.parse_args()
    result = exercise(args.full_fixture)
    print(json.dumps({"comparison":result,"decisionSample":frozen_sample()},sort_keys=True))
    if not result["complete"]:
        raise SystemExit(1)
