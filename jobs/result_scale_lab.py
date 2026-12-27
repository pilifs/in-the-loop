"""Measure the offline reader with separate invented specifications and receipts. No real data."""
from __future__ import annotations

import argparse
from datetime import date, timedelta
import json
from pathlib import Path
import resource
import time
from unittest.mock import patch

from jobs import result_inventory as inventory, result_inventory_lab as lab
from jobs import pipeline, records

SMALL = (140, 3 * inventory.MIB, inventory.MIB)
TARGET = (4860, 103_947_202, 4 * inventory.MIB - 1)
OBSOLETE = "verification/results/2025/12/01/index.json"


def _check(condition, why):
    if not condition:
        raise ValueError(why)


def _job(number):
    # Every 35th job is flat. All the other jobs span exactly 34 days.
    position = number % 35
    day = date(2026, 1, 1) + timedelta(days=position)
    name = f"{day:%Y%m%d}-120000-card-{number:04d}"
    folder = day.strftime("%Y/%m/%d/") if position else ""
    finish = f"2026-02-10T15:{number % 3:02d}:00Z"
    return name, folder, finish


def _documents(number, size):
    name, folder, finish = _job(number)
    path = f"verification/jobs/{folder}{name}.json"
    spec = dict(schema="verification-job/v1", id=name, title="Café " + name,
                description="Invented inventory example. No job runs.",
                capabilities=["example"], resources=dict(cpus=1, memory="1M", duration="1s"),
                steps=[dict(name="sample", run="true")])
    result = dict(schema="verification-result/v1", id=name, title=spec["title"], status="passed",
                  summary="Résumé ✓", attention=[], job=dict(spec=spec, path=path, sha256=records.spec_digest(spec)),
                  sourceCommit=lab.SOURCE, startedAt="2026-02-10T14:00:00Z", finishedAt=finish,
                  runner=dict(host="fixture"), limits={}, estimate=dict(cpus=1), wallSeconds=21,
                  usage=dict(wallSeconds=1.5, peakMemoryBytes=number), environment=dict(cpuModel=""),
                  steps=[dict(index=1, name="sample", run="true", status="passed")], outputs=[])
    raw = pipeline.json_bytes(result)
    pad = size - len(raw)
    _check(pad >= 0, "sample smaller than its receipt")
    # The realistic byte volume is in a field the index never needs.
    raw = raw.replace(b'"cpuModel": ""', b'"cpuModel": "' + b"x" * pad + b'"', 1)
    _check(len(raw) == size, "wrong sample size")
    yield path, pipeline.json_bytes(spec)
    yield f"verification/results/{folder}{name}/result.json", raw


class _Corpus:
    def __init__(self, root, dimensions):
        self.root, self.dimensions = root, dimensions

    def items(self):
        count, total, large = self.dimensions
        each, extra = divmod(total - large, count - 1)
        for n in range(count):
            size = large if n == count - 1 else each + (n < extra)
            for name, content in _documents(n, size):
                path = self.root / name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_bytes(content)
                yield name, content


def _check_rows(files, count):
    """An oracle independent of the collector, layout resolver and index builder."""
    groups = {}
    for n in range(count):
        name, folder, finish = _job(n)
        groups.setdefault(folder, []).append((finish, name, n))
    _check(len(groups) == 35 and len(files) == 35, "wrong shard count")
    for folder, jobs in groups.items():
        doc = json.loads(files["verification/results/" + folder + "index.json"])
        if folder:
            _check(doc["shard"] == folder[:-1], "wrong shard")
        else:
            _check(doc["shards"] == sorted(f[:-1] for f in groups if f), "wrong root membership")
        jobs.sort(key=lambda r: r[1])
        jobs.sort(key=lambda r: r[0], reverse=True)
        for row, (finish, name, number) in zip(doc["results"], jobs, strict=True):
            _check(row["id"] == name and row["result"] == folder + name + "/result.json"
                   and row["finishedAt"] == finish and row["status"] == "passed"
                   and row["summary"] == "Résumé ✓" and row["title"] == "Café " + name
                   and row["sourceCommit"] == lab.SOURCE and row["wallSeconds"] == 1.5
                   and row["peakMemoryBytes"] == number, "row membership, order or field mismatch")


def _bytes(root):
    return sum((directory / name).stat().st_size for directory, _, files in root.walk() for name in files)


def measure(dimensions):
    count, total, large = dimensions
    began = time.monotonic()
    with lab.history() as history:
        top = history.root.parent
        fixture = top / "collector"
        original = history.advance(_Corpus(fixture, dimensions))
        obsolete = history.advance({OBSOLETE: b'{"results": []}'}, inherit=True)
        scratch = _bytes(top)
        start = time.monotonic()
        view = inventory.project(history.root, *original)
        elapsed = time.monotonic() - start
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        child = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        _check(view["state"] == "complete", view.get("reason", "incomplete projection"))
        _check((view["receipts"], view["receiptBytes"]) == (count, total), "wrong input count")
        files = view["documents"]
        _check_rows(files, count)
        checked = time.monotonic()
        # Read the separate, identical files only after measuring the private projection.
        with patch.object(pipeline, "ROOT", fixture):
            computed = pipeline.result_indexes()
        _check(files.keys() == computed.keys() and all(files[p] == pipeline.json_bytes(d)
               for p, d in computed.items()), "collector and projection differ")
        compared = time.monotonic()
        del computed
        for pin in (obsolete, original):
            again = inventory.project(history.root, *pin)
            _check(again["state"] == "complete" and again["documents"] == files, "changed projection")
        _check(again["scope"] == view["scope"], "reopened a different selection")
        _check(_bytes(top) == scratch, "projection changed scratch files")
        return dict(receipts=count, largest=large, receiptBytes=total, documents=len(files),
                    indexBytes=view["indexBytes"], retainedBytes=view["retainedBytes"],
                    pages=view["receiptPages"], seconds=round(elapsed, 3), maxRssKiB=peak,
                    maxChildRssKiB=child, fixtureBytes=scratch, scratchGrowth=0,
                    setupSeconds=round(start - began, 3), collectorSeconds=round(compared - checked, 3),
                    repeatSeconds=round(time.monotonic() - compared, 3),
                    labMaxRssKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", action="store_true", help="use 4,860 invented receipts instead of 140")
    print(json.dumps(measure(TARGET if parser.parse_args().target else SMALL)))
