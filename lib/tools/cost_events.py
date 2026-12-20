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
FANOUT = 4096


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


def _inputs(history, refs):
    # A long-lived installation can consider more tests than the IDs that
    # fit in one 1 MiB payload. Each level names the original ordered inputs.
    # 4,096 IDs take less than 150 KiB, so 32 such rows fit one 8 MiB append.
    while len(refs) > FANOUT:
        parents, batch = [], []
        for start in range(0, len(refs), FANOUT):
            children = refs[start:start + FANOUT]
            key = "inputs/" + hashlib.sha256("".join(children).encode("ascii")).hexdigest()
            batch.append(event(SOURCE, key, "TimingInputs", {}, inputs=children))
            parents.append(identity(SOURCE, key))
            if len(batch) == 32:
                history.append(batch)
                batch.clear()
        if batch:
            history.append(batch)
        refs = parents
    return refs


def completed(history, token, samples, doc, content):
    """Record the exact output and the immutable samples considered during this calculation."""
    refs = timings(history, samples)
    data = dict(inventorySha256=hashlib.sha256(content).hexdigest())
    if len(refs) > FANOUT:
        data["timingCount"] = len(refs)
    for language in ("rust", "python"):
        counts = doc["summary"][language].values()
        data[language] = {key: sum(row[key] for row in counts)
                          for key in ("unit", "tool", "proof", "estimated", "retier pending")}
    inputs = [identity(SOURCE, token), *_inputs(history, refs)]
    history.append([event(SOURCE, token + "/inventory", "CostsEstimated", data, inputs=inputs)])


def observations(rows):
    return [r for r in rows if r["version"] == 1 and (
        (r["source"] == SOURCE and r["kind"] in ("CostEstimateRequested", "CostsEstimated", "TimingInputs"))
        or (r["source"] == TIMING and r["kind"] == "TestTimingObserved"))]


def describe(rows):
    for row in rows:
        data = row["data"]
        print(row["id"], row["kind"])
        if row["kind"] == "TestTimingObserved":
            print(" ", json.dumps(data["file"] + "::" + data["name"]), data["scope"],
                  data["seconds"], "seconds", data["outcome"], "attempt", json.dumps(data["attempt"]))
        elif row["kind"] == "TimingInputs":
            print(" ", len(row["inputs"]), "references")
        elif row["kind"] == "CostsEstimated":
            count = data.get("timingCount", len(row["inputs"]) - 1)
            print("  request", row["inputs"][0], "·", count, "timing inputs · no tests run")
            print("  inventory SHA-256", data["inventorySha256"])
            for language in ("rust", "python"):
                print(" ", language, json.dumps(data[language]))
        elif row["inputs"]:
            print("  from", *row["inputs"])
