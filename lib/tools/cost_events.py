"""Opt-in test cost history. A request, an inventory and a timing have different identities."""
import hashlib
import json
import os
from pathlib import Path
import sys
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "engine/python"))
from itl_events import Events, event, identity

SOURCE = "test-costs"
TIMING = "test-costs/timing"


def destination(root):
    cli = Path(os.environ["ITL_EVENT_CLI"])
    if not cli.is_absolute():
        raise ValueError("ITL_EVENT_CLI must be absolute")
    return Events(root, cli)


def request(history):
    """Even an identical refresh is a new request. Only a successful replacement has an inventory."""
    token = uuid.uuid4().hex
    inputs = [os.environ.get(k) for k in ("ITL_EVENT_INVOCATION", "ITL_EVENT_INPUT")]
    history.append([event(SOURCE, token, "CostEstimateRequested", {}, inputs=dict.fromkeys(i for i in inputs if i))])
    return token


def timings(history, samples):
    """The same verified immutable attempts can arrive by collection or estimation."""
    batch, refs = [], []
    for record, source in samples:
        native = record["identity"]
        data = {k: native[k] for k in ("attempt", "tree", "language", "profile", "file", "name")}
        data.update(seconds=record["value"], scope=record["scope"], outcome=record["outcome"])
        batch.append(event(TIMING, source, "TestTimingObserved", data))
        refs.append(identity(TIMING, source))
        if len(batch) == 512:
            history.append(batch)
            batch.clear()
    if batch:
        history.append(batch)
    return refs


def completed(history, token, samples, doc, content):
    """Record the exact output and the immutable samples considered during this calculation."""
    refs = timings(history, samples)
    data = dict(inventorySha256=hashlib.sha256(content).hexdigest())
    for language in ("rust", "python"):
        counts = doc["summary"][language].values()
        data[language] = {key: sum(row[key] for row in counts)
                          for key in ("unit", "tool", "proof", "estimated", "retier pending")}
    inputs = [identity(SOURCE, token), *refs]
    history.append([event(SOURCE, token + "/inventory", "CostsEstimated", data, inputs=inputs)])


def observations(rows):
    return [r for r in rows if r["version"] == 1 and (
        (r["source"] == SOURCE and r["kind"] in ("CostEstimateRequested", "CostsEstimated"))
        or (r["source"] == TIMING and r["kind"] == "TestTimingObserved"))]


def describe(rows):
    for row in rows:
        data = row["data"]
        print(row["id"], row["kind"])
        if row["kind"] == "TestTimingObserved":
            print(" ", json.dumps(data["file"] + "::" + data["name"]), data["scope"],
                  data["seconds"], "seconds", data["outcome"], "attempt", json.dumps(data["attempt"]))
        elif row["kind"] == "CostsEstimated":
            print("  request", row["inputs"][0], "·", len(row["inputs"]) - 1, "timing inputs · no tests run")
            print("  inventory SHA-256", data["inventorySha256"])
            for language in ("rust", "python"):
                print(" ", language, json.dumps(data[language]))
        elif row["inputs"]:
            print("  from", *row["inputs"])
