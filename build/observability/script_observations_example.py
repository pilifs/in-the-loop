"""One bounded producer and a cold comparison, in disposable state only."""
from __future__ import annotations

import argparse
import json

from factory.base.refs import key
from factory.services import script_dark as dark, script_dark_render as reader
from factory.services.script_observations import _sample

CASES = {
    "clean": (["waiting", "done", "done"], None),
    "pending": ([], "attempt-coverage"),
    "inapplicable": (["inapplicable"], None),
    "parity": (["done"], None),
    "admitted": (["admitted", "done"], "admission-coverage"),
    "published": (["lost", "done"], "multiple-publications"),
    "stale": (["stale", "done"], "partial-attempt"),
    "edition": (["done"], "edition-changed"),
    "loss": ([], "observation-lost"),
    "bound": ([], "storage-bound"),
    "fault": ([], "capture-error"),
    "retry-fault": (["done"], "capture-error"),
    "unexpected": ([], "publication-coverage"),
}


def exercise(case):
    expected, gap = CASES[case]
    with _sample(case) as (view, evidence, pin, stats):
        dark.require(key(evidence) == pin and stats["qualificationUnchanged"], "wrong-producer")
        interval, rows = evidence["interval"], evidence["observations"]
        series = dark.Series()
        series.extend(interval, key(interval))
        report = reader.compare(view, series)
        observed = report["observations"]
        dark.require([r["state"] for r in rows] == expected, "attempt-order")
        dark.require(not report["realInputs"] and not report["prospectiveInputs"]
                     and not report["authorized"], "fixture-credit")
        if gap:
            dark.require(gap in evidence["gaps"] and not report["complete"], "unreported-gap")
        else:
            dark.require(not evidence["gaps"] and report["complete"], "unexpected-gap")
        if case == "clean":
            dark.require((observed["positive"], observed["negative"], observed["matched"],
                          observed["changed"], observed["unchanged"], observed["callerOnly"]) == (2, 3, 2, 1, 1, 1),
                         "missing-control")
            requests = {r["id"]: r["revision"] for r in interval["ledger"] if r["kind"] == "ProjectionRequested"}
            dark.require(requests[rows[1]["request"]] != rows[1]["input"], "request-was-input")
        if case in ("admitted", "published"):
            dark.require([row["settlement"] for row in rows] == ["released", "done"]
                         and rows[0]["input"] != rows[1]["input"], "missing-real-retry")
        if case in ("inapplicable", "pending"):
            dark.require(observed[case] == 1 and not observed["matched"], "unearned-comparison")
        return dict(source="fixture", pin=pin, attempts=[dict(state=r["state"], ordinal=r["ordinal"],
                                                           settlement=r["settlement"]) for r in rows],
                    publications=sum(r["kind"] == "ViewPublished" for r in interval["ledger"]),
                    gaps=evidence["gaps"], coldComplete=report["complete"], matched=observed["matched"],
                    callerOnly=observed["callerOnly"], realInputs=0, prospectiveInputs=0, authorized=False,
                    **{k: v for k, v in stats.items() if k != "repository"})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=CASES, default="clean")
    print(json.dumps(exercise(parser.parse_args().case), sort_keys=True))
