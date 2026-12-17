"""Connect a collected handover test to a separately computed response. No command from Git is run."""
import json
import re

from . import ROOT, digest, encode
from .session_replay import SHA

SCHEMA = "factory-session-worker/v1"
COMMIT = re.compile("[0-9a-f]{40}")
JOB = re.compile(r"[0-9]{8}-[0-9]{6}-[a-z0-9][a-z0-9-]{0,60}")
REQUEST = re.compile(
    r"python3 -B -S llm-dlc/tools/loop\.py check-sessions "
    r"(llm-dlc/tools/loop_review/examples/[a-z0-9-]+\.json) --expect ([a-f0-9]{64}) --json"
    r" && python3 -B -S llm-dlc/tools/test_loop_review\.py ([A-Za-z0-9_]+\.test_[A-Za-z0-9_]+) -v")
CODE = {"engine": "llm-dlc/tools/loop_review/session_replay.py", "rule": "llm-dlc/tools/handover_policy.py"}


def collect(case, key, revision):
    from . import branch, observation, session_capture, session_case, worker_version
    from .capture import LocalTree

    class WorkerTree(LocalTree):
        def read_many(self, paths):
            rows = super().read_many(paths)
            if len(rows) != len(paths) or rows.keys() != set(paths):
                raise ValueError("missing session worker inputs")
            return rows

    def tree(pin):
        if not COMMIT.fullmatch(pin):
            raise ValueError("expected an exact source or collector commit")
        git = WorkerTree(ROOT, pin)
        if git.sha != pin:
            raise ValueError("worker evidence must name commits directly")
        return git

    if not JOB.fullmatch(key):
        raise ValueError("expected a worker job ID")
    git = tree(revision)
    job, result, refs = branch.recorded(git, key)
    if (not result or job["schema"] != "itl-job/v2" or job["purpose"] != "test"
            or job.get("workload", "generic") != "generic" or len(job["steps"]) != 1
            or job["environment"]["network"] != "none" or job.get("outputs")):
        raise ValueError("expected a collected single-step offline test")
    spec, = job["steps"]
    match = REQUEST.fullmatch(spec["run"])
    if (not match or match[2] != digest(encode(case)) or spec.get("cwd", ".") != "."
            or spec.get("network", "none") != "none" or encode(spec["promises"]) != encode({"tests": {"min": 1}})):
        raise ValueError("expected a pinned session case and a companion test")
    refs, fact, log_path, raw, tests = branch.test_step(git, job, result, refs)
    step, = result["steps"]
    clock, = fact["steps"]
    observation.check_step(dict(network=step["network"]["mode"], exit=step["exitCode"],
                                stoppedFor=step["stoppedFor"], overran=step["overranTimeout"]), clock, 1)
    if (step["run"] != spec["run"] or step["status"] != "passed"
            or step["exitCode"] != 0 or result["status"] != "passed"
            or result["fulfillment"]["state"] != "fulfilled" or not fact["collectedAt"]
            or tests["unmet"] or tests["source"] != "log: unittest" or tests["failed"] or tests["errors"]):
        raise ValueError("a successful check and executed companion test are required")

    source = tree(fact["sourceCommit"])
    job_path = result["job"]["path"]
    paths = [job_path, match[1], *CODE.values()]
    required = [*paths, "llm-dlc/tools/loop.py", "llm-dlc/tools/test_loop_review.py"]
    if source.regular_paths(required) != set(required):
        raise ValueError("missing worker inputs at its reported source")
    blobs = source.read_many(paths)
    if encode(json.loads(blobs[job_path])) != encode(job) or blobs[match[1]] != encode(case) + b"\n":
        raise ValueError("worker request or case differs from the submitted source")
    if fact["runnerDigest"] not in worker_version.read(git, fact["runnerCommit"])["digests"]:
        raise ValueError("runner digest not established by its reported tree")

    # The worker read a later checkout than the one that supplied the case.
    # Require the same inputs through the declared position in BOTH commits.
    origin = case["revision"]
    history = session_capture.project(tree(origin), origin, case["through"])
    if encode(session_capture.project(source, origin, case["through"])) != encode(history):
        raise ValueError("source and original journal prefixes differ")
    response, _, companion = raw.partition(b"\n")
    test = match[3]
    passed = f"{test.split('.')[1]} (__main__.{test}) ... ok".encode()
    if not response or companion.splitlines()[:1] != [passed]:
        raise ValueError("missing response or requested test in the worker log")

    def adapter():
        path = "llm-dlc/tools/loop_review/session_case.py"
        if source.regular_paths([path]) != {path}:
            raise ValueError("missing worker session context adapter")
        return digest(source.read_many([path])[path])

    code = {name: digest(blobs[path]) for name, path in CODE.items()}
    packet = dict(schema=SCHEMA, job=key, attempt=fact["attempt"], source=source.sha, collector=git.sha,
                  runner=fact["runnerCommit"], runnerSha256=fact["runnerDigest"],
                  jobSha256=fact["specSha256"], indexSha256=refs["verification-results-index/v1"]["sha256"],
                  receiptSha256=refs["itl-job-result/v2"]["sha256"], logPath=log_path, logSha256=step["log"]["sha256"],
                  commandSha256=digest(spec["run"].encode()), caseSha256=match[2], responseSha256=digest(response),
                  code=session_case.bind_code(history, case["through"], code, adapter),
                  test=match[3], executed=tests["executed"], skipped=tests["skipped"], network="none")
    return packet, history


def verify(packet, result, expected=None):
    pin = digest(encode(packet))
    if expected is not None and pin != expected:
        raise ValueError("worker observation differs from the supplied pin")
    if set(packet) != {"schema", "job", "attempt", "source", "collector", "runner", "runnerSha256",
                       "jobSha256", "indexSha256", "receiptSha256", "logPath", "logSha256", "commandSha256",
                       "caseSha256", "responseSha256", "code", "test", "executed", "skipped", "network"}:
        raise ValueError("unexpected fields in worker observation")
    key = packet["job"]
    if (packet["schema"] != SCHEMA or not JOB.fullmatch(key)
            or not re.fullmatch(re.escape(key) + r"\.[0-9]+\.[0-9a-f]+", packet["attempt"])
            or not all(COMMIT.fullmatch(packet[k]) for k in ("source", "collector", "runner"))
            or not all(SHA.fullmatch(packet[k + "Sha256"]) for k in ("job", "command", "index", "receipt", "log", "runner"))
            or not re.fullmatch(r"verification/results/(?:[0-9]{4}/[0-9]{2}/[0-9]{2}/)?" + re.escape(key)
                                + r"/logs/[a-z0-9-]+\.log", packet["logPath"])
            or not re.fullmatch(r"[A-Za-z0-9_]+\.test_[A-Za-z0-9_]+", packet["test"])
            or type(packet["executed"]) is not int or packet["executed"] != 1
            or type(packet["skipped"]) is not int or packet["skipped"] or packet["network"] != "none"):
        raise ValueError("invalid worker identity or companion test evidence")
    if (not result["matched"] or packet["caseSha256"] != result["caseSha256"]
            or packet["code"] != result["testedCode"] or digest(encode(result)) != packet["responseSha256"]):
        raise ValueError("local replay did not reproduce the worker's exact case, code and response")
    return pin
