"""Opt-in test cost history. A request, an inventory and a timing have different identities."""
import hashlib
from itertools import islice
import json
import os
from pathlib import Path
import sys
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "engine/python"))
from itl_events import Events, event, identity  # noqa: F401  Others read it through this module.
from factory_launch import destination, observe

SOURCE = "test-costs"
TIMING = "test-costs/timing"
FANOUT = 4096


def run_request(root, *, tier, changed, only):
    """A request precedes waiting for the run lock. It cannot establish execution."""
    history = destination(root)
    token = uuid.uuid4().hex
    selection = dict(tier=tier, changed=changed, language=only)
    observe(history, [event("test-runs", token, "TestRunRequested", selection)],
            invocation=os.environ.get("ITL_EVENT_INVOCATION"))
    return history, token


def run_result(request, document):
    """A terminal summary of the recorded test evidence, without case names, logs or arguments."""
    history, token = request
    suites = document["suites"]
    result = dict(run=document["id"], outcome=document["result"], scope=document["scope"],
                  targets=len(suites), retries=sum(row["number"] > 1 for row in document["attempts"]),
                  treeVerified=document.get("treeVerified"),
                  evidenceSha256=hashlib.sha256(json.dumps(document, sort_keys=True, separators=(",", ":"),
                                                           allow_nan=False).encode()).hexdigest())
    for field in ("executed", "skipped", "failed", "errors"):
        counts = [s.get(field) for s in suites]
        result[field] = sum(counts) if all(type(n) is int and n >= 0 for n in counts) else None
    observe(history, [event("test-runs", token + "/result", "TestRunFinished", result,
                            inputs=[identity("test-runs", token)])],
            invocation=os.environ.get("ITL_EVENT_INVOCATION"))


def request(history):
    """Even an identical refresh is a new request. Only a successful replacement has an inventory."""
    token = uuid.uuid4().hex
    observe(history, [event(SOURCE, token, "CostEstimateRequested", {})],
            invocation=os.environ.get("ITL_EVENT_INVOCATION"))
    return token


def _missing(history, candidates):
    """Only an exact replay may skip the writer's occurrence check."""
    while group := list(islice(candidates, FANOUT)):
        try:
            saved = history.lookup([ref for ref, _ in group])
        except ValueError:
            # A large lookup can exceed the read limit. The regular append
            # also handles interrupted writes and diagnoses any conflict.
            saved = {}
        for ref, row in group:
            prior = saved.get(ref)
            if prior is not None and "stdout" not in prior:
                # Identity omits duration, scope and outcome. Also, plain
                # Python equality treats True, 1 and 1.0 as the same value.
                stored = {key: prior[key] for key in row}
                if json.dumps(stored, sort_keys=True) == json.dumps(row, sort_keys=True):
                    continue
            yield row


def timings(history, samples, *, reuse=False):
    """The same verified immutable attempts can arrive by collection or estimation."""
    refs = []

    def candidates():
        for record, source in samples:
            native = record["identity"]
            data = {k: native[k] for k in ("attempt", "tree", "language", "profile", "file", "name")}
            data.update(seconds=record["value"], scope=record["scope"], outcome=record["outcome"])
            ref = identity(TIMING, source)
            refs.append(ref)
            yield ref, event(TIMING, source, "TestTimingObserved", data)

    rows = candidates()
    history.append_batches(_missing(history, rows) if reuse else (row for _, row in rows))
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
    refs = timings(history, samples, reuse=True)
    data = dict(inventorySha256=hashlib.sha256(content).hexdigest())
    if len(refs) > FANOUT:
        data["timingCount"] = len(refs)
    for language in ("rust", "python"):
        counts = doc["summary"][language].values()
        data[language] = {key: sum(row.get(key, 0) for row in counts)
                          for key in ("unit", "tool", "proof", "timing", "estimated", "retier pending")}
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
