"""Bind one separately executed test to a proposed request without amending the review."""
import re

from . import engine, projection, rules

SCHEMA = "loop-test-observation/v1"
ID = re.compile(r"\d{8}-\d{6}-loop-test-[a-f0-9]{20}")


def check_step(worker, clock, index, *, allow_interruption=False):
    """Check an isolated worker step against its time record, including older clocks without stop fields."""
    code, stop, overran = worker["exit"], worker["stoppedFor"], worker["overran"]
    if (worker["network"] != "none" or type(clock["index"]) is not int or clock["index"] != index
            or not engine.number(clock["wall"]) or type(overran) is not bool
            or clock.get("overranTimeout", overran) is not overran
            or stop not in (None, "stalled", "ceiling") or clock.get("stoppedFor", stop) != stop
            or code is not None and type(code) is not int
            or not allow_interruption and (code is None or stop is not None)):
        raise ValueError("invalid worker exit, isolation or step clock")


def check_budget(fact):
    """A separate attempt always pins its job timeout, even on an older worker."""
    if not engine.number(fact["explicit"]) or fact["explicit"] != fact["timeout"]:
        raise ValueError("worker did not pin the requested budget")
    for step in projection.checked_steps(fact):
        if step.get("journal") is not None:
            rules.validate_recording(step)
        if "preview" in step:
            raise ValueError("unexpected stall preview on an explicit budget")
    gap, _, violations, _ = engine.baseline(fact)
    if gap or violations:
        raise ValueError("worker clocks do not reproduce the explicit budget")


def check(packet, receipt, row):
    fact, test, worker = packet["fact"], packet["test"], packet["worker"]
    old = row["evidence"]
    expected = dict(jobs=[row["id"]], loopReviews=[receipt["reportSha256"]],
                    loopHistories=[receipt["historySha256"]], loopRequests=[row["candidateRequest"]])
    if (packet["schema"] != SCHEMA or packet["links"] != expected or not row["open"]
            or row["outcome"] != "intended" or row["purpose"] != "test" or fact["purpose"] != "test"
            or receipt["summary"]["violations"] or not re.fullmatch("[0-9a-f]{40}", packet["revision"])):
        raise ValueError("branch belongs to a different review or request")
    if (not ID.fullmatch(fact["id"]) or fact["sourceCommit"] != old["sourceCommit"] or not fact["sourceCommit"] or not fact["collectedAt"]
            or not fact["attempt"] or not fact["attempt"].startswith(fact["id"] + ".")
            or fact["attempt"] == old["attempt"] or fact["id"] == row["id"]
            or fact["estimate"] != old["estimate"] or fact["timeout"] != row["after"]["timeout"]
            or len(fact["steps"]) != 1 or len(row["steps"]) != 1
            or fact["steps"][0]["timeout"] != row["steps"][0]["after"]):
        raise ValueError("receipt does not establish a separate attempt at the proposed threshold")
    check_step(worker, fact["steps"][0], 1, allow_interruption=fact["status"] != "passed")
    check_budget(fact)
    if (any(type(test[k]) is not int or test[k] < 0 for k in ("executed", "skipped", "errors", "failed", "minimum"))
            or test["minimum"] < 1 or type(test["unmet"]) is not bool):
        raise ValueError("invalid test counts")
    if fact["status"] == "passed" and (worker["status"] != "passed" or test["unmet"]
            or test["executed"] < test["minimum"] or test["failed"] or test["errors"]
            or worker["exit"] != 0 or worker["fulfillment"] != "fulfilled"):
        raise ValueError("branch pass unsupported by the worker evidence")


def describe(packet, *, source):
    f, test, worker = packet["fact"], packet["test"], packet["worker"]
    step, = f["steps"]
    origin = "checked against Git" if source else "local import, source unchecked"
    print(f"Fresh branch · {f['id']} · {f['status']} · {origin}")
    print(f"  {test['executed']} tests executed · {test['skipped']} skipped · {worker['fulfillment']} · "
          f"step {step['wall']}s · stall threshold {step['timeout']}s · elapsed {f['wall']}s")
    print("  Step log ·", packet["logPath"])
    print("  Historical outcome remains open. Worker result at", packet["revision"])
