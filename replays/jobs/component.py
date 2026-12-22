"""What became of a job: what its processes did and whether it delivered, as its result recorded it."""
import json
from pathlib import Path

import lifecycle
import records

WATCH = [lifecycle]


def history():
    collected = records.Snapshot(Path(__file__).parents[2], "HEAD")
    for data in collected.read([path for path, *_ in collected.receipts().values()]).values():
        result = json.loads(data)
        if "execution" in result:  # kept in a result since 2026-11-27
            recorded = [result.pop("execution"), result.pop("fulfillment")]
            result.pop("timing", None)
            yield result["id"], result, recorded


def answer(result):
    spec = (result.get("job") or {}).get("spec") or {}
    return [lifecycle.execution(result), lifecycle.fulfillment(spec, result)]
