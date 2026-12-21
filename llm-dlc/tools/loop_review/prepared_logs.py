"""Check isolated step logs and reconcile any JUnit counts with the task summaries."""
import json
import re

from . import digest, encode


def _summary(raw):
    """Only the task's one complete summary per step. Ignore other build diagnostics."""
    records = []
    for line in raw.splitlines():
        if not line.lstrip().startswith(b"{"):
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and {"tests", "revision", "step"} <= row.keys():
            records.append(row)
    if len(records) != 1:
        raise ValueError("expected one test summary in the complete step log")
    return records[0]


def _counts(job, spec, step, raw):
    import evidence

    summary = _summary(raw)
    promise = spec["promises"]["tests"]
    minimum = promise["min"]
    tests, = step["evidence"]
    if (set(promise) != {"min", "reports"} or not promise["reports"] or type(minimum) is not int or minimum < 1
            or tests["source"] != "junit-xml" or tests["type"] != "tests" or tests["unreadable"] != []
            or encode(tests["promised"]) != encode(dict(min=minimum))):
        raise ValueError("branch requires a positive test minimum and readable JUnit reports")
    counts = {k: tests[k] for k in ("reports", "executed", "failed", "errors", "skipped")}
    if (any(type(n) is not int or n < 0 for n in counts.values()) or not counts["reports"]
            or counts["errors"] + counts["failed"] > counts["executed"]):
        raise ValueError("invalid JUnit counts")
    expected = dict(reports=counts["reports"], tests=counts["executed"] + counts["skipped"],
                    skipped=counts["skipped"], failures=counts["failed"], errors=counts["errors"])
    case, revision = summary["case"], summary["revision"]
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,159}", case) or job.get("case", case) != case
            or not re.fullmatch("[a-f0-9]{40}", revision) or summary["step"] != spec["name"]
            or encode({k: summary[k] for k in expected}) != encode(expected)):
        raise ValueError("task summary differs from the step or its JUnit evidence")
    pins = re.findall(r"(?:^|\s)CASE_" + re.escape(spec["name"].upper()) + r"=(\S+)", spec["run"])
    if pins and pins != [revision]:
        raise ValueError("task summary differs from the requested revision")
    unmet = evidence.kept(promise, tests)
    code = step["exitCode"]
    if (type(code) is not int or type(summary["buildExit"]) is not int or encode(step["expectExit"]) != b"[0]"
            or tests["unmet"] != unmet or step.get("unmet", []) != unmet
            or step["status"] != ("failed" if code or unmet else "passed")
            or not code and summary["buildExit"] != 0):
        raise ValueError("test status disagrees with the task or its promised counts")
    return dict(counts, case=case, revision=revision, minimum=minimum)


def collect(git, job, result, refs, *, comparison=False):
    """Use branch.recorded's reconciled result and index. Read only blobs in its own result folder."""
    import layout

    sources = {r["format"]: r for r in refs if r["disposition"] == "imported"}
    if (not result or not result.get("collected", {}).get("at")
            or not {"itl-job-result/v2", "verification-results-index/v1"} <= sources.keys()):
        raise ValueError("branch needs a collected result and matching index")
    receipt = sources["itl-job-result/v2"]["locator"]
    if (layout.result_id_of(receipt) != (job["id"], "result.json") or result["id"] != job["id"]
            or not job["steps"] or result["status"] not in ("passed", "failed")):
        raise ValueError("expected a complete collected test result")
    prepared, = result["readiness"]
    steps = []
    for i, (spec, step) in enumerate(zip(job["steps"], result["steps"], strict=True), 1):
        if (type(step["index"]) is not int or step["index"] != i or type(step["exitCode"]) is not int
                or step["name"] != spec["name"] or step["run"] != spec["run"]
                or step["cwd"] != spec.get("cwd", ".") or step.get("phase") != ("other" if comparison else "test")
                or step["status"] not in ("passed", "failed") or step["stoppedFor"] is not None
                or type(step["overranTimeout"]) is not bool or step["cancelled"] is not False or step["timedOut"] is not False):
            raise ValueError("branch test step missing, stopped or different")
        network = step["network"]
        door = network.get("door", {})
        if (network["mode"] != "none" or network["enforced"] is not True or door.get("state") != "closed"
                or door["enforced"] is not True or door["probe"]["door"] != "closed"
                or prepared["door"]["state"] != "closed" or door["address"] != prepared["door"]["address"]):
            raise ValueError("expected enforced network isolation and a closed repository door")
        log = step["log"]
        if log["truncated"] is not False or not re.fullmatch(fr"logs/{i}-[a-z0-9-]+\.log", log["path"]):
            raise ValueError("expected the full log for this step")
        path = receipt.removesuffix("result.json") + log["path"]
        raw = git.read_many([path]).get(path)
        if raw is None or type(log["bytes"]) is not int or len(raw) != log["bytes"] or digest(raw) != log["sha256"]:
            raise ValueError("branch step log digest mismatch")
        if comparison and (step["exitCode"] != 0 or step["status"] != "passed"):
            raise ValueError("the public JVM comparison did not finish successfully")
        counts = {} if comparison else _counts(job, spec, step, raw)
        steps.append(dict(counts, name=step["name"], status=step["status"],
                          exit=step["exitCode"], network="none", door="closed", logPath=path,
                          logSha256=log["sha256"], overran=step["overranTimeout"], stoppedFor=step["stoppedFor"]))
    if (result["status"] == "passed") != all(s["status"] == "passed" for s in steps):
        raise ValueError("job status differs from test steps")
    return steps
