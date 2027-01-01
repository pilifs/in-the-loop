#!/usr/bin/env python3
"""The jobs pipeline: committed jobs, run asynchronously under resource limits.

An agent that needs a proof, a model check, a build, a test run or a dependency resolution does not run it in its
session. It describes the work as a job (verification/jobs/ID.json) and commits the job with the change, marked
"verification pending". A runner picks committed jobs up as resources permit, runs each one in a clean export of the
commit that holds it, and records what happened in verification/results/ID/. See jobs/README.md, and
verification/README.md for the verification workload.

This file is the one implementation of admission, claiming, execution, collection and reporting. It was
verification/pipeline.py until 2026-11-27, and that path is still an entry point: it runs this file. The records
are where they always were (verification/jobs, verification/results, the state in verification/.state).

Commands:
  submit    write a job file, from flags or a JSON file (--example ID fills in a demo example's job)
  status    the queue: pending (and whether they fit here), running, finished but not collected, collected
  run       run pending jobs under the configured budget, taking the jobs committed meanwhile as well, until
            none is left; --watch keeps it going after that
  nudge     ask an active runner to rescan the queue and record announcements for a commit
  drain     stop the admission of new jobs for the repository; running ones finish (admit: the inverse)
  wait      block until a job has finished and waits to be collected, or no runner is left
  collect   move finished results into verification/results/, apply their outputs to the working copy
  report    a digest of collected results for a batch read, as Markdown or JSON
  resubmit  a new job from an old one, with other resources (after a timeout or out-of-memory, say)
  validate  check every job and result file against its schema

Configuration: verification/pipeline.toml, then the machine's file (~/.config/in-the-loop/pipeline.local.toml, or
$VERIFY_MACHINE_CONFIG; read by every checkout and workspace on the machine), then verification/pipeline.local.toml
(not committed, this checkout's own), then the file named by $VERIFY_CONFIG, then command-line flags.
"""

import argparse
from collections import Counter
from contextlib import contextmanager, nullcontext, suppress
import copy
import datetime as dt
import difflib
import fcntl
import functools
import gzip
import hashlib
import importlib.util
import json
import math
import os
import platform
import re
import shlex
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import tomllib
from pathlib import Path


def scope_id(job_id):
    """A job id as a systemd scope name: the first 30 characters and a hash of the whole id, since ids that share their
    first 40 characters (a pair of jobs submitted together) would otherwise name the same scope, and a step would stop
    the other's as a leftover of its own name."""
    return f"{job_id[:30]}-{hashlib.sha256(job_id.encode()).hexdigest()[:8]}"

CODE = Path(__file__).resolve().parents[1]    # the checkout this code is in
ROOT = Path(os.environ.get("VERIFY_REPO") or CODE)   # the repository it works for (a test's throwaway one, say)
_CAPTURE = []


def originals():
    """verification/capture.py, which hands the runner's and the collector's originals to the private archive before
    they are shortened, replaced or deleted (llm-dlc/specification.md, "Original outputs"), or None where it is not
    installed beside this file. It never fails a job or a collect."""
    if not _CAPTURE:
        path = CODE / "verification" / "capture.py"
        module = None
        if path.exists():
            spec = importlib.util.spec_from_file_location("verification_capture", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        _CAPTURE.append(module)
    return _CAPTURE[0]
HERE = "verification"
JOBS = f"{HERE}/jobs"
RESULTS = f"{HERE}/results"
FINDINGS_PAGE = f"{HERE}/findings.md"  # written by people and agents, never by a collect (cmd_commit_paths)
# Where a job and its result are, by id: flat as every job until now, or under the day it was submitted
# (layout.py). Every path of a job or a result below comes from there.
_layout = importlib.util.spec_from_file_location("verification_layout", CODE / HERE / "layout.py")
layout = importlib.util.module_from_spec(_layout)
_layout.loader.exec_module(layout)
# The shared record readers (jobs/records.py): the result indexes are computed there, for `collect` to write and
# for the audit (jobs/audit.py) to compare the committed ones with.
_records = importlib.util.spec_from_file_location("jobs_records", Path(__file__).resolve().parent / "records.py")
records = importlib.util.module_from_spec(_records)
_records.loader.exec_module(records)
# Every execution of a job is an attempt with folders of its own (jobs/attempts.py): nothing is cleared for a rerun.
attempts = records.load("jobs_attempts", Path(__file__).resolve().parent / "attempts.py")
# What a step did besides exiting (which tests executed), and a command run where the network is shown to be off.
evidence = records.load("jobs_evidence", Path(__file__).resolve().parent / "evidence.py")
sandbox = records.load("jobs_sandbox", Path(__file__).resolve().parent / "sandbox.py")
# What became of a job, each question apart: what its processes did, what it delivered, what it cost.
lifecycle = records.load("jobs_lifecycle", Path(__file__).resolve().parent / "lifecycle.py")
job_attention = records.load("jobs_attention", Path(__file__).resolve().parent / "job_attention.py")
runner_time = records.load("jobs_runner_time", Path(__file__).resolve().parent / "runner_time.py")
timeout_policy = records.load("jobs_timeout_policy", Path(__file__).resolve().parent / "timeout_policy.py")
# Whether a committed job may start, and why not: one decision, for the runner and for every view.
scheduling = records.load("jobs_scheduling", Path(__file__).resolve().parent / "scheduling.py")
worker_slots = records.load("jobs_worker_slots", Path(__file__).resolve().parent / "worker_slots.py")
runner_capacity = records.load("jobs_runner_capacity", Path(__file__).resolve().parent / "runner_capacity.py")
# A manifest's rows as ordinary jobs, and the map from rows to jobs.
batch = records.load("jobs_batch", Path(__file__).resolve().parent / "batch.py")
from factory.base import decided, own_code
from factory.base import layout as folders    # where each folder goes. `layout` here is where a job and its result are
from factory.base.person import at_terminal as person_at_terminal
import storage
import storage_cli
import storage_review
import storage_capacity
import claim_owner
import staged_workspaces
import source_grants
import step_tools
import admission_history
import admission_look
import brief_source
import workload_services
import held_back

try:
    import project_inputs    # the Java project's reader of registered inputs
except ModuleNotFoundError as missing:    # a runner without that project goes on, and a job that names such inputs waits
    if missing.name != "project_inputs":
        raise
    project_inputs = None

assembly_capacity = records.load("assembly_capacity", Path(__file__).resolve().parent / "assembly_capacity.py")
# Which early setups the brief queue permits now: a job of any other one waits.
setup_permits = records.load("jobs_setup_permits", Path(__file__).resolve().parent / "setup_permits.py")
# What is free where the runner writes, and what a job's folders hold while it runs (the free-disk floor, VF-099).
disk = records.load("jobs_disk", Path(__file__).resolve().parent / "disk.py")
# When a job was written, announced, first seen by a runner and admitted, each by the clock of the command that did it.
job_times = records.load("jobs_job_times", Path(__file__).resolve().parent / "job_times.py")


def job_spool(job):
    values = job.get("labels", {}).get("proof-spool-mib", ["1024"])
    if not isinstance(values, list) or len(values) != 1 or not str(values[0]).isdigit():
        raise ValueError("expected one spool allowance in MiB")
    return int(values[0]) * 2**20
# What a task needs prepared before it can run offline: operations, bundles, receipts.
readiness = records.load("jobs_readiness", Path(__file__).resolve().parent / "readiness.py")
PRIORITIES = f"{HERE}/priorities.json"
SCHEMAS = ROOT / HERE / "schema"
JOB_SCHEMA = "verification-job/v1"
JOB_SCHEMA_V2 = "itl-job/v2"
RESULT_SCHEMA = "verification-result/v1"
RESULT_SCHEMA_V2 = "itl-job-result/v2"   # the first format's result, with what the second format's jobs add
PURPOSES = ("resolve", "build", "test", "verify", "maintenance")
NETWORKS = ("host", "none", "fetch")
ID_PATTERN = re.compile(r"^\d{8}-\d{6}-[a-z0-9][a-z0-9-]{0,60}$")

DEFAULTS = {
    "runner": {
        "backend": "local",
        "machine_name": "",           # the name results record for this machine; empty: its hostname
        "isolation": "auto",          # systemd: a scope per step with hard caps; none: timeouts only; auto: systemd if it works
        "workers": 2,                 # jobs at once
        "cpus": 6,                    # CPUs shared out among running jobs
        "memory": "5G",               # memory shared out among running jobs, by their limits
        "job_memory_max": "4G",       # no job's limit above this; a job that needs more waits for a bigger machine
        "max_timeout": "6h",          # the hard ceiling: no step runs longer, working or not
        # Past its timeout a step is stopped only once it has stalled: under 1% of a CPU and no new output for this
        # long. A step still working is left to finish, up to max_timeout, and its result says it overran.
        "stall_window": "10m",
        "build_memory": "3G",         # for building jvmcontract when a job needs it and it is not cached
        # What the machine keeps free. No job starts that would take available memory under it, and when the machine
        # falls under it anyway (an agent's build, a session growing), the runner stops its newest job, so the kernel
        # never has to choose: a job goes before a terminal, an agent or a watcher. 0: no floor.
        "memory_floor": "8G",
        # Every process of a job starts with this oom_score_adj (-1000 to 1000), so that if the machine runs out all
        # the same, the kernel's OOM killer takes a job's process before anything else's (those keep 0). An agent's
        # inline tests and probes take 500 (lib/tools/test_costs.py): after the jobs, before the agents.
        "job_oom_score_adj": 1000,
        # The free disk the machine keeps, at admission only (VF-097 item 1 and VF-099, 2026-12-03): a job would be
        # held when the free space where the runner writes, less what the running jobs have reserved and not yet
        # taken, less the job's own reservation, is under disk_floor; once one was held, admission stays held until
        # free less reserved is back at disk_recover, so that a wave does not flap at the floor. disk_mode says what
        # is done about it: "report" admits the job all the same and logs that it would have been deferred (the
        # trial VF-099 asks for before anything is enforced), "enforce" defers it, "off" measures nothing. 64G and
        # 96G are VF-099's calibration points for the proof VM. No running job is ever stopped for disk.
        "disk_floor": "64G",
        "disk_recover": "96G",
        "disk_mode": "report",
        "disk_sample_seconds": 15,    # how often a running job's folders are measured, on a thread of its own
        "data_root": "",
        "storage_journal": "~/.local/state/in-the-loop/proof-storage",
        "storage_purge": False,
        "disk_inode_floor": 0,
        "disk_inode_recover": 0,
        "disk_job_inodes": 0,
        "disk_os_floor": None,
        "disk_os_recover": None,
        "disk_os_inode_floor": 0,
        "disk_os_inode_recover": 0,
        "disk_os_job_bytes": 0,
        "disk_os_job_inodes": 0,
        "state_dir": f"{HERE}/.state",
        "keep_workdirs": "failed",    # always | failed | never
        "log_max_bytes": "2M",        # longer logs are kept in full locally and as head and tail in the result
        "poll_seconds": 30,
        # The runner's own code: `landed` hands over to the code of its checkout when that has changed (a run landed)
        # and nothing is running; `off` keeps the code it started with until it ends.
        "handover": "landed",
        "link": [],                   # paths outside git linked into every export (none by default)
        # Fetching. A job whose step is declared `network: fetch` is a resolution job, whose fetcher asks only a
        # mirror on the machine and the outside sources named here. fetch_slots is how many fetch runs that may ask
        # a repository outside the machine go on at once, on the whole machine: the resolver takes one for as long
        # as such a run lasts (jobs/readiness.py, fetch_slot), whichever runner, checkout or store it works for.
        # The scheduler does not count them: a resolution job spends most of its life offline.
        "fetch_allow": [],            # URL prefixes; empty: this runner fetches nothing
        "fetch_slots": 10,
        # How a resolution asks a repository outside the machine (jobs/readiness.py, FETCH_RULE): bounded per-host
        # concurrency across the machine (up to fetch_cdn_per_host for known CDNs with fetch_cdn_gap, and
        # fetch_per_host with fetch_gap for other hosts, with per-host overrides and dynamic 429/503 backoff); a
        # resolution that asks for more than fetch_warn_files files or fetch_warn_bytes says so and is not stopped.
        "fetch_gap": 0.2,
        "fetch_per_host": 1,
        "fetch_cdn_per_host": 6,
        "fetch_cdn_gap": 0.0,
        "fetch_cdn_hosts": list(readiness.CDN_HOSTS),
        "fetch_host_limits": {},
        "fetch_host_gaps": {},
        "fetch_absent_ttl": 86400,
        "fetch_warn_files": 1000,
        "fetch_warn_bytes": "1G",
        "fetch_local": ["127.0.0.1", "localhost", "::1"],   # hosts that are this machine itself: no turn in the queue, not counted
        # A request to an outside source that no allowed folder covers (the user, 2026-11-29): "warn" lets an https
        # one go ahead, warns in the receipt and proposes the source (`sources`); "refuse" withholds it, as before.
        # An operation's own `fetch.unlisted` says the same for it alone (readiness.FETCH_RULE).
        "fetch_unlisted": "warn",
        "readiness_dir": "~/.cache/in-the-loop/readiness",   # bundles and receipts (jobs/readiness.py), for every checkout
        "after_collect": None,        # commands run at the repo root after outputs are applied. None: what the job types here name
    },
    # disk: what a job that names none (`resources.disk`) is taken to write at its peak, for the free-disk floor.
    "defaults": {"cpus": 1, "memory": "2G", "duration": "10m", "disk": "2G"},
}

DISK_MODES = ("off", "report", "enforce")
DISK_ADMISSIONS = "disk-admissions.jsonl"    # in the state: one line for each admission the floor reported or deferred
DISK_ADMISSION_SCHEMA = "itl-disk-admission/v1"
DRAIN_SCHEMA = "itl-job-drain/v1"
DRAIN_SHARED = "verification-drain.json"     # in the store every workspace of the repository shares, beside the runner's lock
DRAIN_LOCAL = "drain.json"                   # in the state, where there is no such store (a plain git checkout)

STATUS_ORDER = ["error", "out-of-memory", "timeout", "failed", "cancelled", "passed"]
STOPPED = "the runner was stopped"      # why a step was not started: its job is cancelled, and runs again

MAX_SIGNALS = 100   # the verdict lines a step's record carries; every one is counted


# The two job formats, read through these: verification-job/v1, which every job until 2026-11-27 is and which is
# run exactly as it was, and itl-job/v2 (jobs/schema/job.schema.json).


def is_v2(job) -> bool:
    return job.get("schema") == JOB_SCHEMA_V2


# ------------------------------------------------------------------------------------------- the job format's level
# The runner at work is the watcher's, on the line before a run's. A job that used a field the run's line had added
# (`resources.disk`) was no job of its format to that runner, which said so once in its own log and nowhere a
# submitter reads: `view` on the run's line said `queued` and gave no reason, and a wait on the job never ended
# (VF-097 items 17 and 20). So the format has a level, each field says which level it came with, a job states the
# level it needs, a runner records the code it runs, and the view names a mismatch.
JOB_FORMAT = "jobs/schema/job-format.json"


def job_format(root=None):
    """The level of the job format a checkout's code reads, with the fields each later level introduced. A
    checkout that states none (a line of before 2026-12-03) reads level 1."""
    try:
        said = json.loads((Path(root or CODE) / JOB_FORMAT).read_text())
        return {"level": int(said["level"]), "introduced": {str(k): int(v) for k, v in (said.get("introduced") or {}).items()}, "stated": True,
                **({"readers": said["readers"]} if "readers" in said else {}),
                "operation": {str(k): int(v) for k, v in (said.get("operation") or {}).items()}}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    # A line of before 2026-12-03 states none, and is told by what its schema knows: the line that added
    # `resources.disk` (level 2) landed a day before the levels did, and its runner reads such a job.
    try:
        schema = json.loads((Path(root or CODE) / "jobs/schema/job.schema.json").read_text())
        knows_disk = "disk" in schema["properties"]["resources"]["properties"]
    except (OSError, ValueError, KeyError, TypeError):
        knows_disk = False
    return {"level": 2 if knows_disk else 1, "introduced": {}, "stated": False}


def field_used(node, parts):
    if not parts:
        return node is not None
    if isinstance(node, list):
        return any(field_used(item, parts) for item in node)
    return isinstance(node, dict) and parts[0] in node and field_used(node[parts[0]], parts[1:])


def repository_test_summary(step):
    """A direct repository test command with a test-count promise consumes the level-4 log format."""
    if not isinstance(step, dict):
        return False
    promise = (step.get("promises") or {}).get("tests")
    if not isinstance(promise, dict) or promise.get("reports") or promise.get("reader"):
        return False
    try:
        argv = shlex.split(step.get("run", ""))
    except ValueError:
        return False
    if argv and Path(argv[0]).name in ("python", "python3"):
        argv = argv[1:]
        while argv and argv[0] in ("-I", "-B", "-u"):
            argv = argv[1:]
    if not argv or step.get("cwd", ".") != ".":
        return False
    script = argv[0].removeprefix("./")
    folder, _, name = script.rpartition("/")
    return folder in ("lib/tools", "build/checks") and (name == "tests_leave_nothing.py" or name == "test_costs.py" and argv[1:2] == ["run"])


def format_needed(job, table=None):
    """The level of the job format a job needs, and the fields that make it so: the highest level of a field it
    uses, or the level it states where that is higher (a job of a newer line, whose fields this code cannot name)."""
    table = table or job_format()
    level, fields = 1, []
    for path, since in sorted(table["introduced"].items()):
        if field_used(job, path.split(".")):
            level = max(level, since)
            if path != "format":
                fields.append(path)
    reader_level = (table.get("readers") or {}).get("repository-test-runner")
    if reader_level and any(repository_test_summary(step) for step in job.get("steps") or []):
        level = max(level, reader_level)
        fields.append("repository-test-runner")
    stated = job.get("format")
    return (stated if isinstance(stated, int) and not isinstance(stated, bool) and stated > level else level), fields


def operation_level(operation, table=None):
    """The level of the job format a readiness operation needs of the runner that runs a job on it: the highest
    level of a word it uses (`operation` in the table). A list on the way stands for each of its items."""
    def has(node, parts):
        if not parts:
            return node not in (None, [], {})
        if isinstance(node, list):
            return any(has(item, parts) for item in node)
        return isinstance(node, dict) and has(node.get(parts[0]), parts[1:])
    return max([1, *(since for path, since in ((table or job_format()).get("operation") or {}).items() if has(operation, path.split(".")))])


def readiness_features(job, root=None, source=None):
    """The minimum format level for each runner capability named by the readiness operations."""
    features = {}
    for need in job.get("needs") or []:
        key = need.get("readiness") if isinstance(need, dict) else None
        if isinstance(key, str) and re.fullmatch(r"[0-9a-fA-F]+", key):
            try:
                path = Path(readiness.FOLDER) / f"{key}.json"
                data = show(source, str(path)) if source else (Path(root or ROOT) / path).read_bytes()
                operation = json.loads(data) if data else {}
                for path, level in job_format().get("operation", {}).items():
                    if operation_level(operation, {"operation": {path: level}}) > 1:
                        features[path] = level
            except (OSError, ValueError):
                pass
    return features


def readiness_level(job, root=None):
    return max(readiness_features(job, root).values(), default=1)


def requested_readers(job):
    return sorted({reader for step in job.get("steps", []) if isinstance(step, dict)
                   and isinstance(reader := ((step.get("promises") or {}).get("tests") or {}).get("reader"), str)})


def stamp_format(job, keep=True, operations=None):
    """Write into a job the level it needs, or take the word out of one that needs the first: a job that uses no
    later field is then read by every runner, of whatever line. A level the job states above what its words explain
    stays (a manifest's or a newer line's own word for what it needs of the runner), unless KEEP is false. OPERATIONS
    has, by key, those that may have no file here: of a new request, or as the commit that the job names has them."""
    stated = job.pop("format", None)
    level, _ = format_needed(job)
    # What its readiness asks of the runner: the runner makes the view and the door the steps run behind, so an
    # operation with a word of a later level is a job of that level, whatever the job's own words are.
    level = max(level, readiness_level(job), *map(operation_level, filter(None, map((operations or {}).get, asks_for(job)))))
    if keep and isinstance(stated, int) and not isinstance(stated, bool) and stated > level:
        level = stated
    # The word itself came with a level: a job that needs less is known by its words alone (`resources.disk`), and
    # stays a job every runner of that earlier line reads.
    if level >= job_format()["introduced"].get("format", 2):
        job["format"] = level
    return job


# The export reader also requalifies private model selections before exposing them to a job.
RUNNER_TOOLS = ("writer_staging.py", "writer_reviews.py", "review_preparation.py", "project_lean.py", "checker_source.py")


CODE_PARTS = (("jobs", "*.py"), ("jobs/workloads", "*.py"), ("jobs/schema", "*.json"), ("verification", "pipeline.py"), ("verification", "layout.py"),
              ("verification", "capture.py"), ("verification/schema", "*.json"), *(("llm-dlc/tools", name) for name in RUNNER_TOOLS), ("factory/rules", "*.py"), *own_code.SHARED)


def code_files(root=None):
    """The files a runner's behaviour is made of: the pipeline's own modules, its workloads and the schemas."""
    return own_code.files(root or CODE, CODE_PARTS)


def code_digest(root=None, files=None):
    """One digest of the code a checkout's runner would run (names and bytes), or None where it cannot be read. FILES:
    another long-lived command's code in that checkout, digested the same way (the brief queue's `next` hands over
    by it after a landing, llm-dlc/tools/brief_queue.py)."""
    root = Path(root or CODE)
    h = hashlib.sha256()
    try:
        for path in (code_files(root) if files is None else files):
            data = path.read_bytes()
            h.update(f"{path.relative_to(root).as_posix()}\0{len(data)}\0".encode() + data)
    except OSError:
        return None
    return h.hexdigest()


def code_identity(root=None):
    """The code a runner runs, for its record: the digest of its files, the commit its checkout is at, and the level
    of the job format it reads."""
    root = Path(root or CODE)
    commit = None
    try:
        commit = default_rev() if root.resolve() == ROOT.resolve() else None
    except Exception:  # noqa: BLE001  (a checkout that is no repository still has a digest)
        commit = None
    return {"digest": code_digest(root), "commit": commit, "formatLevel": job_format(root)["level"], "root": str(root)}


def runner_record(state, pid):
    """What the runner at work on a state directory recorded of itself (STATE/runner.json), or None: no runner, a
    record of an earlier runner, or a runner of a line that records none."""
    try:
        said = json.loads((Path(state) / "runner.json").read_text())
    except (OSError, ValueError):
        return None
    return said if pid and isinstance(said, dict) and said.get("pid") == pid else None


def starting_checkout():
    """The checkout a runner would be started from when none is at work: the default workspace of a jj repository,
    where the watcher of a run keeps the queue, else this one."""
    if (ROOT / ".jj").exists() and shutil.which("jj"):
        proc = run_quiet(["jj", "--ignore-working-copy", "workspace", "root", "--name", "default"], cwd=ROOT)
        if proc.returncode == 0 and proc.stdout.strip() and Path(proc.stdout.strip()).is_dir():
            return Path(proc.stdout.strip())
    return ROOT


def _summarize_scheduling_notice(said, expected_pid):
    """Typed summary of a parsed scheduling.json document without diagnostics or paths."""
    if not isinstance(said, dict):
        return {"status": "error", "expectedPid": expected_pid, "error": "TypeError"}
    obs = {"status": "read", "expectedPid": expected_pid, "pid": said.get("pid")}
    jobs = said.get("jobs", {})
    if not isinstance(jobs, dict):
        return {"status": "error", "expectedPid": expected_pid, "pid": said.get("pid"), "error": "TypeError"}
    saved = {}
    for job_id, entry in jobs.items():
        if not isinstance(job_id, str) or not isinstance(entry, dict):
            continue
        item = {}
        if "state" in entry:
            item["state"] = entry["state"]
        for key in ("spec", "sourceCommit", "runner"):
            if key in entry:
                item[key] = entry[key]
        saved[job_id] = item
    obs["jobs"] = saved
    return obs


def _read_scheduling_notice(state_dir, expected_pid):
    """Read STATE/scheduling.json once for the job view and its shadow observation."""
    if not expected_pid or state_dir is None:
        return {}, {"status": "no-runner"}
    try:
        said = json.loads((Path(state_dir) / "scheduling.json").read_text())
    except FileNotFoundError:
        return {}, {"status": "absent", "expectedPid": expected_pid}
    except (OSError, ValueError) as exc:
        return {}, {"status": "error", "expectedPid": expected_pid, "error": type(exc).__name__}
    try:
        obs = _summarize_scheduling_notice(said, expected_pid)
    except (Exception, SystemExit) as exc:  # The observation must never interrupt the view.
        obs = {"status": "unavailable", "expectedPid": expected_pid, "error": type(exc).__name__}
    # Preserve the original document, including a malformed publication that
    # the job view would reject. Only the shadow reads the summary.
    return said, obs


def format_read(pid, mine, away, away_record):
    """Which level of the job format the code reads that runs this repository's jobs, and whose code that is: the
    runner at work here, the runner at work in another workspace, or the checkout one would be started from."""
    def at_work(record, root, whose):
        # A runner that records no code (a line of before 2026-12-03, or one in the moment of its start) reads what
        # its checkout's code reads. `landedLevel` is what that checkout's code reads now, and `handsOver` whether the
        # runner will take it up by itself: a job above the runner's level and within the landed one only waits.
        there = job_format(root)
        on_disk = there["level"]
        # With no record, the runner is older than a checkout that states its levels: it reads no level that came
        # with the statement or after it.
        level = (record or {}).get("code", {}).get("formatLevel") or (min(on_disk, 2) if there["stated"] else on_disk)
        return {"level": level, "of": whose + ("" if record else ", which records no code version (a line of before 2026-12-03)"), "recorded": bool(record),
                "code": (record or {}).get("code"), "landedLevel": on_disk, "handsOver": bool(record) and record.get("handover", "landed") == "landed"}
    if pid:
        return at_work(mine, None, f"the runner at work here (pid {pid})")
    if away:
        return at_work(away_record, away["root"], f"the runner at work in {away['root']} (pid {away['pid']})")
    start = starting_checkout()
    mine_ = start.resolve() == CODE.resolve() or start.resolve() == ROOT.resolve()
    level = job_format(None if mine_ else start)["level"]
    return {"level": level, "of": "this checkout, which a runner would be started from" if mine_ else
            f"the checkout a runner would be started from ({start}), no runner being at work", "recorded": True, "code": None, "landedLevel": level, "handsOver": False}


def job_revision(job):
    """The commit a job names to run at, or None: it then runs at the last commit that touched its file."""
    names = job.get("source") if is_v2(job) else job
    return (names.get("revision") if isinstance(names, dict) else None) or None


def commit_id(name):
    """The full ID of the commit that a name means here and now, or None. Git's answer to `^main` is no ID."""
    with suppress(RuntimeError, ValueError):
        if re.fullmatch("[0-9a-f]{40,64}", commit := resolve(name)):
            return commit
    return None


def fix_commit(job, look=commit_id):
    """Write into a job the ID of the commit that it names. A branch moves on, and HEAD is another commit in another workspace. The answer is
    why there is no such commit, or None."""
    named = job_revision(job)
    if not isinstance(named, str):      # it names none, or `validate` says what is wrong with it
        return None
    if not (commit := look(named)):
        needed = " and ".join(f"{readiness.FOLDER}/{key}.json" for key in requests_of(job))
        return f"{named!r} is not a commit of this repository. Name one that {f'has {needed}' if needed else 'is'}, or none"
    (job["source"] if is_v2(job) else job)["revision"] = commit
    return None


# What the runner alone tells a job's steps: which sources the machine may fetch from and how it asks them, the
# stand-ins a person approved, the queue its requests take turns by, and where its readiness store is. A job that
# set one of them for itself would decide what the machine asks of others, which is its owner's to decide.
RUNNERS_OWN = ("ITL_FETCH_", "ITL_READINESS_STORE")


def job_variables(job) -> dict:
    """The variables a job's file names, as written."""
    return ((job.get("environment") or {}).get("variables") if is_v2(job) else job.get("env")) or {}


def job_env(job) -> dict:
    """The variables a job gives its own steps: what its file names, without the ones that are the runner's to
    set (`RUNNERS_OWN`: `job_problems` says so of a job that names one, and it is never applied)."""
    return {k: v for k, v in job_variables(job).items() if not str(k).startswith(RUNNERS_OWN)}


def job_outputs(job) -> list[dict]:
    """A job's declared outputs, each with its path and whether the job is unfulfilled without it. One of the
    first format is never required: a missing one was a line of attention there, and stays one."""
    declared = []
    for spec in job.get("outputs") or []:
        if isinstance(spec, dict):
            declared.append({"path": spec["path"], "required": spec.get("required", True), **({"consumer": spec["consumer"]} if spec.get("consumer") else {})})
        else:
            declared.append({"path": spec, "required": is_v2(job)})
    return declared


def job_capabilities(job) -> list:
    """What the job exercises, for grouping and calibration: `capabilities`, or the second format's label of that name."""
    return list(((job.get("labels") or {}).get("capability") if is_v2(job) else job.get("capabilities")) or [])


def step_network(job, step) -> str:
    """`host`, `none` or `fetch` for one step: its own, else the job's, else the host's as every job had it."""
    if not is_v2(job):
        return "host"
    return step.get("network") or (job.get("environment") or {}).get("network") or "host"


def submitting_run(cgroup: str = "/proc/self/cgroup") -> str | None:
    """The run the calling session works in, as `single-NAME`: a loop runs its agent in the systemd scope
    `feature-loop-single-NAME`, and everything the agent starts inherits it. An environment marker
    cannot establish membership. None outside a run."""
    try:
        m = re.search(r"/feature-loop-([^/\s]+)\.scope(?:/|$)", Path(cgroup).read_text(), re.M)
    except OSError:
        return None
    return m[1] if m else None


# Workloads: what a kind of work means (jobs/workloads/NAME.py). The pipeline owns the rest.

FIRST_FORMAT_WORKLOAD = "verification"   # every job of verification-job/v1 is the verification workload's
_WORKLOADS = {}


def workload(name):
    """The adapter of that name, or None when this checkout has none or it can't be loaded: its job is then not run here, and every
    other one goes on. Asked once in a process."""
    if name not in _WORKLOADS:
        path = workload_files().get(name)
        adapter = None
        if path:
            try:
                adapter = records.load(f"jobs_workload_{name}", path)
                adapter.services = SERVICES
            except Exception as e:  # noqa: BLE001
                if name == "generic":       # the others fall back on it, so nothing works without it
                    raise
                adapter = None
                print(f"{path.relative_to(CODE)} can't be loaded, and its jobs wait: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
        _WORKLOADS[name] = adapter
    return _WORKLOADS[name]


def load_workloads():
    """Load every job type before a runner starts its first job. A landing changes the files under a runner that is at work, and
    its own code must never meet a newer adapter."""
    for name in workload_names():
        workload(name)


# A project can keep its own job type in its folder, where other modules lie too. So the runner is told each of those names.
PROJECT_WORKLOADS = ("verification",)


def workload_files():
    """The file of each job type by its name: the runner's own, and those of a project at the place that the table of folders gives them."""
    files = {path.stem: path for path in (Path(__file__).resolve().parent / "workloads").glob("*.py") if re.fullmatch(r"[a-z][a-z0-9_]*", path.stem)}
    there = {name: CODE / workload_place(name) for name in PROJECT_WORKLOADS}
    return files | {name: path for name, path in there.items() if path.is_file()}


def workload_place(name):
    """Where the adapter of that name belongs, for the sentence that says it's missing."""
    own = f"jobs/workloads/{name}.py"
    return folders.planned(own) if name in PROJECT_WORKLOADS else own


def workload_names():
    return sorted(workload_files())


# What every adapter gets of this module, and for one job `Runner.services_for`. Each name is looked up when it is used.
SERVICES = workload_services.Services(
    scan_log=lambda log, patterns: scan_log(log, patterns),
    signal_verdicts=lambda steps: signal_verdicts(steps),
    first_line=lambda command: first_line(command),
    find_command=lambda name: shutil.which(name, path=sandbox.runner_path()),
    read_git=lambda *args: git(*args, check=False),
    root=lambda: ROOT,
    generic=lambda: workload("generic"),
    readiness_receipt=lambda store, key: readiness.Store(store or DEFAULTS["runner"]["readiness_dir"]).receipt(key))


def workload_name(job) -> str:
    """Which workload a job is: the one it names, `generic` for one of the second format that names none, and
    the verification workload for every job of the first format, which had no other."""
    if job.get("schema") == JOB_SCHEMA_V2:
        return job.get("workload") or "generic"
    return FIRST_FORMAT_WORKLOAD


def workload_of(job):
    return workload(workload_name(job))


def example_job_parts(example_id, task=None):
    """The parts of a job that runs a numbered example (`submit --example`): the verification workload's."""
    adapter = workload(FIRST_FORMAT_WORKLOAD)
    if adapter is None:
        sys.exit(f"example {example_id}: this checkout lacks {workload_place(FIRST_FORMAT_WORKLOAD)}, which knows what a numbered "
                 "example runs")
    return adapter.example_job_parts(example_id, task)


# Small helpers


def now():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


def iso(t):
    return t.isoformat() if t else None


def parse_bytes(value):
    """'512M', '2G', '1.5GiB' or a number of bytes."""
    if isinstance(value, (int, float)):
        return int(value)
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([KMGT]?)(?:i?B)?\s*", str(value), re.I)
    if not m:
        raise ValueError(f"not a size: {value!r} (use 512M, 2G, ...)")
    unit = m[2].upper()
    return int(float(m[1]) * 1024 ** ("KMGT".index(unit) + 1)) if unit else int(float(m[1]))


parse_seconds = timeout_policy.parse_seconds


def fmt_bytes(n):
    if n is None:
        return "?"
    for unit in ["B", "KiB", "MiB", "GiB", "TiB"]:
        if n < 1024 or unit == "TiB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def fmt_seconds(s):
    if s is None:
        return "?"
    s = float(s)
    if s < 60:
        return f"{s:.1f}s"
    if s < 3600:
        return f"{int(s // 60)}m{int(s % 60):02d}s"
    return f"{int(s // 3600)}h{int(s % 3600 // 60):02d}m"


def slug(text, limit=40):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return (s[:limit].rstrip("-") or "job")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def run_quiet(cmd, **kw):
    return subprocess.run(cmd, text=True, capture_output=True, **kw)


def schema_ref(path, name, v2=False):
    """What a job or a result at `path` gives as its "$schema": the schema file, relative to the file's own folder,
    which is three levels deeper in a day's shard than in the flat layout. The second format's are in jobs/schema."""
    return os.path.relpath(ROOT / ("jobs" if v2 else HERE) / "schema" / name, Path(path).parent)


def replace_file(path, data, mode=None, *, new_only=False):
    """Write the file whole or not at all, and never through a link: the temporary file beside it is always a new one. With NEW_ONLY a
    file that is there by then stays as it is."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.urandom(6).hex()}.tmp")
    new = tmp.open("xb")    # fails if anything has this name, and leaves that alone
    try:
        with new:
            new.write(data)
        if mode is not None:
            tmp.chmod(mode)
        if new_only:
            try:
                os.link(tmp, path)    # unlike a replacement, this never takes the place of anything
            except FileExistsError:
                pass
            tmp.unlink()
        else:
            tmp.replace(path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def json_bytes(document):
    return (json.dumps(document, indent=2, ensure_ascii=False) + "\n").encode()


def write_json(path, document):
    replace_file(path, json_bytes(document))


# Configuration


def merge(base, extra):
    out = dict(base)
    for key, value in extra.items():
        out[key] = merge(out[key], value) if isinstance(value, dict) and isinstance(out.get(key), dict) else value
    return out


def machine_config():
    """The machine's own runner settings, which every checkout and jj workspace of the repository on it reads: a
    side workspace has no gitignored verification/pipeline.local.toml of its own, and without this judged a job
    against the committed defaults, which suit a laptop (4 GB a job). $VERIFY_MACHINE_CONFIG names another file, or
    none when empty (the tests)."""
    named = os.environ.get("VERIFY_MACHINE_CONFIG")
    if named is not None:
        return Path(named) if named else None
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "in-the-loop" / "pipeline.local.toml"


GRANTS = "fetch-sources.json"      # beside the machine's settings: the sources a person allowed one by one


def fetch_grants_file():
    """Where this machine keeps the sources a person allowed with `pipeline.py sources allow`: beside its settings
    file, so that every checkout and workspace on it reads the same. None when the machine has no settings file."""
    machine = machine_config()
    return machine.with_name(GRANTS) if machine is not None else None


def fetch_sources(path=None):
    """Read grants and replacements from one machine snapshot, including during a replacement."""
    path = fetch_grants_file() if path is None else path
    try:
        doc = json.loads(path.read_text())
        allowed = [g for g in doc.get("allowed", []) if isinstance(g, dict) and isinstance(g.get("url"), str)]
        replaced = [r for r in doc.get("replaced") or [] if isinstance(r, dict)
                    and isinstance(r.get("dead"), str) and isinstance(r.get("standIn"), str)]
        return allowed, replaced
    except (AttributeError, OSError, ValueError, TypeError):
        return [], []


def fetch_grants(path=None):
    return fetch_sources(path)[0]


def fetch_replacements(path=None):
    return fetch_sources(path)[1]


def replace_source(path, dead, stand_in, reason, at):
    """Write a v1 stand-in. Person commands save the whole decision with its history."""
    return source_grants.local_entry(path, {"dead": dead, "standIn": stand_in, "at": iso(at), "reason": reason,
                                            "by": source_grants.PERSON})


def source_problem(url):
    """Why a URL cannot be a source a runner fetches from, or None. A source is a folder on a named host (or of
    this machine's files): everything under it may be fetched, and nothing beside it."""
    from urllib.parse import urlsplit
    try:
        parts = urlsplit(url)
        parts.port  # noqa: B018  Reading it raises for a bad port.
    except ValueError as e:
        return f"it is not a URL ({e})"
    if parts.scheme not in ("https", "http", "file"):
        return "its scheme is not https, http or file"
    if parts.scheme != "file" and not parts.hostname:
        return "it names no host"
    if parts.username is not None or parts.password is not None:
        return "it carries a user or a password"
    if parts.query or parts.fragment:
        return "it carries a query or a fragment, and a source is a folder"
    if ".." in parts.path.split("/"):
        return "its path has a `..`"
    return None


def grant_source(path, url, reason, at):
    """Write a v1 grant. Person commands save the whole decision with its history."""
    grant = source_grants.local_entry(path, {"url": url, "at": iso(at), "reason": reason, "by": source_grants.PERSON})
    return grant


TRIM_MODES = ("published", "protected", "local-bundle")


def repository_copy_mode():
    """Only the operator can enable unattended trimming. Ignore tracked config and job settings."""
    path = machine_config()
    try:
        mode = tomllib.loads(path.read_text()).get("runner", {}).get("repository_copies") if path else None
    except (OSError, ValueError, AttributeError):
        return "off"
    return mode if mode in (*TRIM_MODES, "report") else "off"


class RepositoryCleanup:
    """Only a watching runner schedules maintenance. It never waits for a file walk."""
    def __init__(self):
        self.process = None
        self.next_check = self.due = 0
        self.mode = "off"

    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()

    def poll(self, runner, changing):
        if changing:
            self.stop()
            return
        stamp = time.monotonic()
        if stamp < self.next_check:
            return
        self.next_check = stamp + 10
        mode = repository_copy_mode()
        if self.mode != mode:
            self.stop()
            self.mode = mode
            self.due = 0
        if self.process and self.process.poll() is not None:
            if self.process.returncode > 0:
                print(f"repository cleanup exited {self.process.returncode}, will retry", file=sys.stderr)
            self.process = None
        if mode == "off" or self.process or stamp < self.due or not runner.code.get("digest"):
            return
        self.due = stamp + 60
        self.process = subprocess.Popen([sys.executable, str(CODE / "jobs/repository_cleanup.py"),
                                         "watch", str(os.getpid()), runner.code["digest"], str(runner.state), mode],
                                        cwd=ROOT, stdin=subprocess.DEVNULL)


def load_config(args=None):
    config = DEFAULTS
    files = [ROOT / HERE / "pipeline.toml", machine_config(), ROOT / HERE / "pipeline.local.toml"]
    if os.environ.get("VERIFY_CONFIG"):
        files.append(Path(os.environ["VERIFY_CONFIG"]))
    read = []
    for f in files:
        if f is not None and f.exists():
            config = merge(config, tomllib.loads(f.read_text()))
            read.append(str(f))
    runner = dict(config["runner"])
    for flag in ["workers", "cpus", "memory", "job_memory_max", "memory_floor", "disk_floor", "disk_recover", "disk_mode", "isolation",
                 "max_timeout", "state_dir"]:
        value = getattr(args, flag, None) if args else None
        if value is not None:
            runner[flag] = value
    runner["memory"] = parse_bytes(runner["memory"])
    runner["job_memory_max"] = parse_bytes(runner["job_memory_max"])
    runner["build_memory"] = parse_bytes(runner["build_memory"])
    runner["memory_floor"] = parse_bytes(str(runner["memory_floor"]))
    runner["disk_floor"] = parse_bytes(str(runner["disk_floor"]))
    # The recovery target is never under the floor: a target under it would release admission while still short.
    runner["disk_recover"] = max(parse_bytes(str(runner["disk_recover"])), runner["disk_floor"])
    for key, default in (("disk_os_floor", runner["disk_floor"]), ("disk_os_recover", runner["disk_recover"]),
                         ("disk_os_job_bytes", 0)):
        value = runner.get(key)
        runner[key] = default if value is None else parse_bytes(str(value))
    runner["disk_os_recover"] = max(runner["disk_os_floor"], runner["disk_os_recover"])
    for key in ("disk_inode_floor", "disk_inode_recover", "disk_job_inodes", "disk_os_inode_floor",
                "disk_os_inode_recover", "disk_os_job_inodes"):
        if not isinstance(runner[key], int) or runner[key] < 0:
            sys.exit(f"{key} requires a nonnegative inode count")
    runner["disk_sample_seconds"] = float(runner["disk_sample_seconds"])
    if runner["disk_mode"] not in DISK_MODES:
        sys.exit(f"disk_mode is {runner['disk_mode']!r}: one of {', '.join(DISK_MODES)}")
    runner["job_oom_score_adj"] = max(-1000, min(1000, int(runner["job_oom_score_adj"])))
    runner["log_max_bytes"] = parse_bytes(runner["log_max_bytes"])
    runner["max_timeout"] = parse_seconds(runner["max_timeout"])
    runner["stall_window"] = parse_seconds(runner["stall_window"])
    runner["cpus"] = float(runner["cpus"])
    runner["workers"] = int(runner["workers"])
    runner["machine_name"] = str(runner.get("machine_name") or "").strip() or socket.gethostname()
    runner["fetch_slots"] = int(runner["fetch_slots"])
    runner["fetch_gap"] = float(runner["fetch_gap"])
    runner["fetch_per_host"] = max(1, int(runner["fetch_per_host"]))
    runner["fetch_cdn_per_host"] = max(1, int(runner["fetch_cdn_per_host"]))
    runner["fetch_cdn_gap"] = max(0.0, float(runner["fetch_cdn_gap"]))
    runner["fetch_cdn_hosts"] = [str(host).lower() for host in runner["fetch_cdn_hosts"]]
    runner["fetch_host_limits"] = {str(h).lower(): max(1, int(v)) for h, v in (runner.get("fetch_host_limits") or {}).items()}
    runner["fetch_host_gaps"] = {str(h).lower(): max(0.0, float(v)) for h, v in (runner.get("fetch_host_gaps") or {}).items()}
    runner["fetch_absent_ttl"] = max(0.0, float(runner["fetch_absent_ttl"]))
    runner["fetch_warn_files"] = int(runner["fetch_warn_files"])
    runner["fetch_warn_bytes"] = parse_bytes(str(runner["fetch_warn_bytes"]))
    runner["fetch_local"] = [str(host) for host in runner["fetch_local"]]
    if runner["fetch_unlisted"] not in readiness.UNLISTED_MODES:
        sys.exit(f"fetch_unlisted is {runner['fetch_unlisted']!r}: one of {', '.join(readiness.UNLISTED_MODES)}")
    # From the settings, and from the grants a person made one by one (`sources allow`), which are the machine's too.
    runner["fetch_allow"] = [str(prefix) for prefix in runner["fetch_allow"]]
    grants, replaced = fetch_sources()
    runner["fetch_allow"] += [g["url"] for g in grants if g["url"] not in runner["fetch_allow"]]
    # The stand-ins a person approved for repositories that are gone (`sources replace`): asked in their place.
    runner["fetch_replace"] = {r["dead"]: r["standIn"] for r in replaced}
    runner["readiness_dir"] = Path(os.environ.get("VERIFY_READINESS_DIR") or runner["readiness_dir"]).expanduser()
    state = Path(runner["state_dir"])
    runner["state_dir"] = state if state.is_absolute() else ROOT / state
    if runner["backend"] != "local":
        sys.exit(f"backend {runner['backend']!r}: only 'local' exists so far (verification/README.md, Backends)")
    return {"runner": runner, "defaults": config["defaults"], "files": read}


def systemd_works():
    probe = run_quiet(["systemd-run", "--user", "--scope", "--quiet", "--collect", "-p", "MemoryMax=64M",
                       "-p", "MemorySwapMax=0", "true"]) if shutil.which("systemd-run") else None
    return bool(probe) and probe.returncode == 0


def isolation_of(runner):
    mode = runner["isolation"]
    if mode == "auto":
        mode = "systemd" if systemd_works() else "none"
    if mode not in ("systemd", "none"):
        sys.exit(f"isolation {mode!r}: use systemd, none or auto")
    return mode


# Git and jj


def conflicted(source: str, root: Path | None = None) -> bool:
    """Whether a git commit is jj's representation of a conflicted change: its tree holds JJ-CONFLICT-README at the
    top, beside the .jjconflict-* copies of each side."""
    r = subprocess.run(["git", "cat-file", "-e", f"{source}:JJ-CONFLICT-README"], cwd=root or ROOT, capture_output=True)
    return r.returncode == 0


def unpack(source: str, into: Path) -> None:
    """Lay the tree of commit SOURCE in a folder, straight from `git archive` into `tar`. The runner never holds the
    archive: this repository's is 3.8 GB, and eight jobs that started together took 45 GB (2026-12-24)."""
    with tempfile.TemporaryFile() as said:
        with subprocess.Popen(["git", "archive", "--format=tar", source], cwd=ROOT, stdout=subprocess.PIPE, stderr=said) as archive:
            tar = subprocess.run(["tar", "-x", "-C", str(into)], stdin=archive.stdout)
        if tar.returncode and archive.returncode in (0, -signal.SIGPIPE):      # git was only cut off by the end of tar
            tar.check_returncode()
        if archive.returncode:
            said.seek(0)
            raise RuntimeError(f"git archive {source}: {said.read().decode(errors='replace').strip()}")


def git(*args, check=True, binary=False):
    proc = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=not binary)
    if check and proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {proc.stderr.strip() if not binary else proc.stderr.decode().strip()}")
    return proc


JJ_ROOT_COMMIT = "0" * 40


def default_rev():
    """The latest commit: jj's @- in a jj repo (@ is the change being edited, and not committed), else HEAD."""
    if (ROOT / ".jj").exists() and shutil.which("jj"):
        proc = run_quiet(["jj", "log", "--no-graph", "--ignore-working-copy", "-r", "@- ~ root()", "-T", 'commit_id ++ "\\n"'],
                         cwd=ROOT)
        ids = [rev for rev in proc.stdout.split() if rev != JJ_ROOT_COMMIT]
        if proc.returncode == 0 and len(ids) == 1:
            return ids[0]
    return git("rev-parse", "HEAD").stdout.strip()


def queue_revs(*, strict=False):
    """The commits whose jobs make up the queue: the latest commit here (default_rev), then jj's @- in every other
    workspace of the repository, so a job committed on a branch that another workspace works on (one stream of a
    feature loop run in parallel, say) runs too, at its own commit. Outside jj, just HEAD."""
    revs = [default_rev()]
    if (ROOT / ".jj").exists() and shutil.which("jj"):
        proc = run_quiet(["jj", "log", "--no-graph", "--ignore-working-copy", "-r", "parents(working_copies()) ~ root()",
                          "-T", 'commit_id ++ "\\n"'], cwd=ROOT)
        if strict and proc.returncode:
            raise RuntimeError("queue heads unavailable")
        if proc.returncode == 0:
            revs += [rev for rev in proc.stdout.split() if rev != JJ_ROOT_COMMIT and rev not in revs]
    return revs


# Keep only the visible heads in memory. Commits with the same results
# tree can share its membership, never the choice of which commit to cite.
_RECORDED = {}
_RESULT_TREE = {}

_CHANGE_OF = {}     # a head's commit -> its jj change, for whoever cites where a result is

_SHA40 = re.compile(r"^[0-9a-f]{40}$")
_RECORDED_CACHE_LIMIT = 256


def _recorded_cache_path() -> Path | None:
    store = repo_store()
    if store is not None:
        return store / "recorded-trees-cache.json"
    state = ROOT / "verification" / ".state"
    return (state / "recorded-trees-cache.json") if state.is_dir() else None


def _load_recorded_cache(path: Path | None) -> dict[str, list[str]]:
    if path is None or not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text())
        if isinstance(raw, dict):
            return {k: v for k, v in raw.items() if _SHA40.fullmatch(k) and isinstance(v, list)
                    and all(isinstance(job, str) for job in v)}
    except (OSError, ValueError):
        pass
    return {}


def _save_recorded_cache(path: Path | None, entries: dict[str, list[str]]) -> None:
    if path is None:
        return
    # Independent readers may refresh the same cache concurrently, even
    # within one process. Only clean up the file this save created.
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, prefix=f".{path.name}.",
                                         suffix=".tmp", delete=False) as stream:
            tmp = Path(stream.name)
            stream.write(json.dumps(entries, separators=(",", ":")))
        os.replace(tmp, path)
        tmp = None
    except OSError:
        pass  # A cache miss on the next read is harmless.
    finally:
        if tmp is not None:
            with suppress(OSError):
                tmp.unlink(missing_ok=True)


def _result_trees(heads):
    """Resolve new heads in one call. An unavailable tree still gets a direct listing."""
    ask = [h for h in heads if h not in _RECORDED and _SHA40.fullmatch(h)]
    if not ask:
        return
    try:
        proc = subprocess.run(["git", "cat-file", "--batch-check=%(objecttype) %(objectname)"], cwd=ROOT,
                              input="".join(f"{h}:{RESULTS}\n" for h in ask), text=True, capture_output=True)
    except OSError:
        return
    lines = proc.stdout.splitlines()
    if proc.returncode or len(lines) != len(ask):
        return
    for head, line in zip(ask, lines):
        kind, _, tree = line.partition(" ")
        if kind == "tree" and _SHA40.fullmatch(tree):
            _RESULT_TREE[head] = tree


def result_heads(*, strict=False):
    """Exact order and jj names used to identify the first head retaining a receipt."""
    if (ROOT / ".jj").exists() and shutil.which("jj"):
        proc = run_quiet(["jj", "log", "--no-graph", "--ignore-working-copy", "-r", "visible_heads() ~ root()", "-T",
                          'commit_id ++ " " ++ change_id.short() ++ "\n"'], cwd=ROOT)
    else:
        proc = run_quiet(["git", "for-each-ref", "--format=%(objectname)", "refs/heads"], cwd=ROOT)
    if strict and proc.returncode:
        raise RuntimeError("result heads unavailable")
    lines = sorted(proc.stdout.splitlines()) if proc.returncode == 0 else []
    if (ROOT / ".git").exists():
        # A kept collection is still completed work after the last workspace leaves it.
        # Only the live line can vouch for a canonical receipt.
        lines.extend(git("for-each-ref", "--format=%(objectname)", "refs/itl/writer/v1/retained/").stdout.splitlines())
    if line_tip := canonical_result_tip():
        lines.insert(0, line_tip)
    heads = {}
    for line in lines:
        head, _, change = line.strip().partition(" ")
        if head and head != JJ_ROOT_COMMIT:
            heads[head] = change
    return heads


def recorded_on_heads(*, pinned=None, read_cache=False):
    """The jobs whose result some head of the repository records, by job id, with that head's commit: jj's visible
    heads, or git's branches outside jj. A result is collected into this working copy and committed there, but the
    working copy can be moved off that commit before it is anyone's parent (on 2026-11-17 a `jj new` in a workspace
    two sessions shared left the commit recording a passed job as a side head, and the runner, seeing no result
    here, ran the job a second time). Such a job is done, and its result is one merge away."""
    # An observer supplies immutable heads. A read failure leaves its coverage unknown.
    heads = result_heads() if pinned is None else pinned
    found = {}
    for index in (_RECORDED, _RESULT_TREE, _CHANGE_OF):
        for old in index.keys() - heads.keys():
            del index[old]
    _CHANGE_OF.update((head, change) for head, change in heads.items() if change)
    _result_trees(heads)

    # An observer of a reduced set skips the large disk cache. Only the original all-heads
    # reference may reuse it when comparing. Neither pinned reader publishes a new cache.
    use_disk = pinned is None or read_cache
    cache_path = _recorded_cache_path() if use_disk else None
    disk = None if use_disk else {}
    active = {}
    for head in heads:
        tree = _RESULT_TREE.get(head)
        if tree in active:
            _RECORDED[head] = active[tree]
            continue  # the first head already owns every job in this tree
        if head not in _RECORDED:
            if tree and disk is None:
                disk = _load_recorded_cache(cache_path)
            if tree and tree in disk:
                _RECORDED[head] = set(disk[tree])
            else:
                listed = git("ls-tree", "-r", "--name-only", head, "--", f"{RESULTS}/", check=False)
                if listed.returncode:
                    if pinned is not None:
                        raise RuntimeError("result listing unavailable")
                    continue  # a transient read failure is not an immutable empty tree
                _RECORDED[head] = layout.recorded(listed.stdout.splitlines())
        if tree:
            active[tree] = _RECORDED[head]
        for job_id in _RECORDED[head]:
            found.setdefault(job_id, head)

    if disk is not None and pinned is None:
        # New saves put visible trees first, canonical first among them.
        # Keep the remaining trees in that saved order across evictions.
        # A hit alone never rewrites the file just to change the order.
        keep = list(dict.fromkeys([*active, *disk]))[:_RECORDED_CACHE_LIMIT]
        if disk.keys() != set(keep):
            _save_recorded_cache(cache_path, {t: disk[t] if t in disk else sorted(active[t]) for t in keep})
    return found


def canonical_result_tip():
    if not (ROOT / ".git").exists():
        return None
    for ref in ("refs/itl/writer/v1/line", "refs/remotes/origin/develop"):
        r = git("rev-parse", "-q", "--verify", ref, check=False)
        if r.returncode == 0:
            return r.stdout.strip()
    return None


def corroborate_result(job, head, canonical):
    """A scratch result prevents duplicate execution. Canonical custody requires the same job and receipt bytes."""
    paths = list(dict.fromkeys(layout.result_rel(job, shape) + "/result.json" for shape in ("sharded", "flat")))
    for path in paths:
        raw = show(head, path)
        if raw is None:
            continue
        try:
            doc = json.loads(raw)
            if doc.get("id") != job:
                raise ValueError("job identity differs")
        except (ValueError, AttributeError):
            return {"where": "other-head", "commit": head, "problem": "receipt does not identify this job",
                    "admission": "pending-collection"}
        digest = hashlib.sha256(raw).hexdigest()
        admitted = bool(canonical and any(show(canonical, name) == raw for name in paths))
        result = {**result_view(doc, "other-head", path.rsplit("/", 1)[0]), "commit": head, "receiptSha256": digest,
                  "admission": "canonical" if admitted else "pending-collection"}
        if admitted:
            result["canonicalCommit"] = canonical
        elif (ROOT / ".git").exists():
            names = git("for-each-ref", "--format=%(objectname)", "refs/itl/writer/v1/candidates/" + head + "/", check=False)
            if names.returncode == 0 and names.stdout.split():
                record = git("show", "-s", "--format=%B", names.stdout.split()[0], check=False)
                try:
                    result["submission"] = json.loads(record.stdout)["submission"]
                except (ValueError, KeyError):
                    pass
        return result
    return {"where": "other-head", "commit": head, "admission": "pending-collection", "problem": "receipt is unavailable"}


class Statuses:
    """The status of any job's result, looked up when asked and once: staged on this machine, collected into this
    working copy, or recorded on another head. None for a job with no result anywhere."""

    def __init__(self, state_dir):
        self.state, self.found, self.heads = Path(state_dir), {}, None

    def get(self, job_id, default=None):
        if job_id not in self.found:
            self.found[job_id] = self.read(job_id)
        return self.found[job_id] or default

    def read(self, job_id):
        folder = layout.find_result(ROOT, job_id)
        for path in (self.state / "results" / job_id / "result.json", folder / "result.json" if folder else None):
            if path is None:
                continue      # no result in this working copy: another head may record one (this returned None here
                              # until 2026-12-03, so a resolver whose result the watcher's line held read as not finished)
            try:
                return json.loads(path.read_text()).get("status")
            except (OSError, ValueError):
                continue
        if self.heads is None:
            self.heads = recorded_on_heads()
        if job_id in self.heads:
            for rel in (layout.result_rel(job_id), layout.result_rel(job_id, "shards")):
                data = show(self.heads[job_id], f"{rel}/result.json")
                if data:
                    try:
                        return json.loads(data).get("status")
                    except ValueError:
                        return None
        return None


def resolve(rev):
    return git("rev-parse", "--verify", f"{rev}^{{commit}}").stdout.strip()


def show(commit, path):
    """The file's bytes at the commit, or None if it is not there."""
    proc = git("show", f"{commit}:{path}", check=False, binary=True)
    return proc.stdout if proc.returncode == 0 else None


def show_many(commit, paths, blobs=None):
    """The bytes of several files at the commit, by path, from one git process (None for a file that is not there).
    A queue of a few hundred job files is read in a fraction of a second this way, where a `git show` each took
    seconds: the runner reads the queue again while it runs. BLOBS: each file's Git object, where a listing gave it.
    For 4,250 files that takes 0.1 s, and looking each up by its path took 1.6."""
    if not paths:
        return {}
    proc = subprocess.run(["git", "cat-file", "--batch"], cwd=ROOT, capture_output=True,
                          input="".join(f"{blobs[p] if blobs else f'{commit}:{p}'}\n" for p in paths).encode())
    out, at, found = proc.stdout, 0, {}
    for path in paths:
        end = out.find(b"\n", at)
        header = out[at:end].split() if end >= 0 else []
        if len(header) == 3 and header[1] == b"blob":
            size = int(header[2])
            found[path] = out[end + 1:end + 1 + size]
            at = end + 1 + size + 1
        else:  # "NAME missing", or output that stopped short
            found[path] = None
            at = end + 1 if end >= 0 else len(out)
    return found


RETIRED_LINE = "it is a job of the assembly line, which was removed in December 2026 (llm-dlc/retired.md): nothing would take its result"


def project_problems(job, source):
    if "proof-line" in (job.get("labels") or {}):
        return [RETIRED_LINE]

    def list_files(rev, paths):
        raw = git("--literal-pathspecs", "ls-tree", "-rz", "--full-tree", rev, "--", *paths, binary=True).stdout
        for item in raw.split(b"\0"):
            if item:
                header, name = item.split(b"\t", 1)
                if header.split()[0] not in (b"100644", b"100755"):
                    raise ValueError(f"project input is not a regular file: {os.fsdecode(name)}")
                yield os.fsdecode(name)
    if job.get("resultInputs"):
        import result_inputs
        if errors := result_inputs.admission(ROOT, job["resultInputs"]):
            return errors
    if project_inputs is None:
        return ["it names registered project inputs, and this checkout lacks jobs/project_inputs.py, which reads them"] if job.get("projectWork") else []
    return project_inputs.admission(job, source, show_many, list_files)


def _batch_last_commits(rev, paths):
    """Batch the common write-once case. The directory's simplified history can
    choose a different merge parent from a single path's history. Inspect all
    branches including merge resolutions, deferring repeats to git log -1 -- PATH.
    """
    wanted = set(paths)
    if len(wanted) < 2:
        return {}
    history = git("log", "--full-history", "--diff-merges=combined", "--no-renames", "--name-only",
                  "-z", "--format=@%H%x00%B%x00", rev, "--", JOBS + "/", check=False, binary=True)
    if history.returncode:
        return {}
    found, seen = {}, set()
    fields = iter(history.stdout.split(b"\0"))
    for field in fields:
        if field.startswith(b"@"):
            sha = field[1:].decode("ascii")
            subject = next(fields, b"").partition(b"\n")[0].decode(errors="replace")
            continue
        path = field.removeprefix(b"\n").decode(errors="surrogateescape")
        if path in wanted:
            if path in seen:
                found.pop(path, None)
            else:
                found[path] = (sha, subject)
                seen.add(path)
    return found


job_id_of = functools.cache(layout.job_id_of)    # asked of every job file at every workspace's commit


def _job_listing(rev):
    return dict(reversed(line.split(" ", 1)) for line in
                git("ls-tree", "-r", "--format=%(objectname) %(path)", rev, "--", JOBS + "/").stdout.splitlines())


def committed_jobs(rev, needs_source=None, diagnostics=None, held=None, *, report=None, specs=None, order=None):
    """Every job file in the commit's tree, as (job, path, source commit). The source commit is the job's own
    revision if it names one, else the last commit that touched the file. With links.afterBriefs it waits for the
    first tree containing that commit and the completed domain landings.
    `needs_source(job id)` may say which jobs it is wanted for (a job that has run needs none); the others come
    with None. HELD: job files, by the id their path gives, that the caller has from another commit already and
    that are left out here, unread (queued_jobs). ORDER supplies only the facts needed for indexed, collected jobs
    in the briefing. SPECS lets a shadow batch reuse full parsed JSON for the remaining paths. Type checks, source
    resolution and brief binding still run for this commit."""
    reader = specs if specs is not None else report
    listing = reader.listing(rev, _job_listing, held, job_id_of) if reader is not None else _job_listing(rev)
    paths = sorted(p for p in listing if (job_id := job_id_of(p)) and not (held and job_id in held))
    if not paths:
        return []
    known = {}
    if order is not None:
        facts, indexed = order
        for path in paths:
            job_id = job_id_of(path)
            if indexed(job_id) and (prior := facts.lookup(job_id, listing[path])) is not None:
                known[path] = prior
    remaining = [path for path in paths if path not in known] if known else paths
    if specs is None:
        blobs = show_many(rev, remaining, listing) if remaining else {}
    else:
        cached, blobs = specs.read(rev, remaining, listing, show_many)
        known.update(cached)
    parsed = []
    need_log = []
    jj_workspace = (ROOT / ".jj").exists()
    for path in paths:
        def not_a_job(problem, p=path):
            if diagnostics is None:
                print(f"warn  {p}: {problem} at {rev[:12]}", file=sys.stderr)
            else:  # for a view: the file is in the queue and is not a job, and a reader is told which and where
                diagnostics.append({"path": p, "revision": rev, "id": job_id_of(p), "problem": problem})
        job = known.get(path)
        if job is None:
            try:
                job = json.loads(blobs[path])
            except (TypeError, ValueError) as e:
                not_a_job(f"not JSON: {e}")
                continue
        if not isinstance(job, dict):     # JSON, but no job. One such file is one row, never the whole queue's end.
            not_a_job(f"not a job: a JSON {type(job).__name__} where an object is expected")
            continue
        # The view and the runner sort, count and look up by what a file says before anything validates it: one value of another type ended both.
        if wrong := wrong_type(job) or not job.get("id") and "id is missing":
            not_a_job(f"not a job: its {wrong}")
            continue
        wanted = needs_source is None or needs_source(job.get("id") or Path(path).stem)
        # Only a fresh read has the bytes to verify an order fact. Never put
        # a shortened job into the batch's cache of complete specifications.
        if path in blobs:
            if specs is not None:
                specs.put(listing[path], job, len(blobs[path]))
            if order is not None and not wanted and indexed(job_id_of(path)) and not setup_permits.tagged(job):
                facts.remember(job_id_of(path), listing[path], job, blobs[path])
        parsed.append((job, path, wanted, not_a_job))
        if wanted:
            need_log.append(path)
    last = report.last_commits(rev) if report is not None else {}
    need_log = [path for path in need_log if path not in last]
    # Most extra heads add just a few jobs. In the interactive report, use
    # the normal per-path lookup below instead of walking all queue history.
    batched = {} if report is not None and len(need_log) <= 8 else _batch_last_commits(rev, need_log)
    if report is not None and batched:
        report.check_commits(commit for commit, _ in batched.values())
    last.update(batched)
    jobs = []
    for job, path, wanted, not_a_job in parsed:
        if not wanted:
            jobs.append((job, path, None))
            continue
        if path not in last:
            change = git("log", "-1", "--format=%H%n%B", rev, "--", path).stdout
            commit, _, message = change.partition("\n")
            last[path] = commit, message.partition("\n")[0]
        commit, subject = last[path]
        # Until 2026-12-04 `sync.py commit --only` briefly placed the files outside --only in an ancestor of @, under
        # this message. They were still uncommitted work, even when some other workspace polled the queue during that
        # split. It no longer does (sync.py, beside); a checkout whose tools are older still may.
        if jj_workspace and subject == "wip: another session's files":
            continue
        try:
            revision = job_revision(job) or commit
            source = report.resolve(revision, resolve) if report is not None else resolve(revision)
        except RuntimeError:      # a revision git does not know: this job cannot run, and the others can
            not_a_job(f"its revision {job_revision(job)!r} is not a commit of this repository")
            continue
        jobs.append((job, path, source))
    brief_source.bind(jobs, git, rev)
    return jobs


def queued_jobs(revs, needs_source=None, diagnostics=None, *, for_now=False, origins=None, last=None, specs=None, order=None):
    """committed_jobs over several commits, each job once, as the first commit that has it holds it. A job file one
    commit gave is not read at the commits after it: until 2026-12-04 every commit's whole queue was read and each
    waiting job's source looked up again at every one of them, and with the 31 workspaces a wave of the Proof Workflow
    had left (each one's `@-` is a commit of the queue, queue_revs) one `view` of 2,995 jobs took 87 seconds, 84 of
    them in 4,687 git processes. The watcher's look at the queue reads the view before it can start a runner."""
    options = {}
    if for_now or specs is not None:
        revs = list(revs)
    if specs is not None:
        specs.begin_scan(ROOT, JOBS, revs)
        options["specs"] = specs
    if for_now:
        import job_report
        # A batch already shares tree listings. The report still tracks source commits.
        options["report"] = job_report.Reads(ROOT, JOBS, revs, last, list_trees=specs is None)
        if order is not None:
            options["order"] = order
    seen, held, jobs = set(), set(), []
    for rev in revs:
        for job, path, source in committed_jobs(rev, needs_source, diagnostics, held, **options):
            job_id = job.get("id") or Path(path).stem
            if job_id not in seen:
                seen.add(job_id)
                held.add(job_id_of(path))
                if origins is not None:
                    origins[job_id] = rev
                jobs.append((job, path, source))
    return jobs


def invalid_files(diagnostics, seen):
    """What to say of the files of the queue that are no jobs: each once, from the first commit that has it, however many workspaces do. Nothing
    where another commit gave a job under that id (SEEN), which is the one that runs."""
    first = {}
    for item in diagnostics:
        if item["id"] not in seen:
            first.setdefault(item["id"], item)
    return list(first.values())


def load_priorities(rev=None, *, strict=False):
    """The queue's priorities: {job id: {"priority": int, "reason": str}}, at the commit (as the jobs are read), or
    in the working copy when rev is None. They are kept apart from the job files, which are committed with the change
    they verify and not edited after, so a job can be moved up or down the queue later, with the reason recorded."""
    data = show(rev, PRIORITIES) if rev else ((ROOT / PRIORITIES).read_bytes() if (ROOT / PRIORITIES).exists() else None)
    if data is None:
        return {}
    try:
        document = json.loads(data)
    except ValueError as e:
        if strict:
            raise
        print(f"warn  {PRIORITIES}: not JSON{f' at {rev[:12]}' if rev else ''}: {e}", file=sys.stderr)
        return {}
    return {k: v for k, v in (document.get("jobs") or {}).items()
            if isinstance(v, dict) and ((isinstance(v.get("priority"), int) and not isinstance(v.get("priority"), bool))
                                        or v.get("held") is True)}
# Schemas


# The Python types of a JSON value, by the schemas' name for it, and what to call it.
JSON_TYPES = {"string": ((str,), "a text"), "integer": ((int,), "a whole number"), "number": ((int, float), "a number"),
              "boolean": ((bool,), "true or false"), "array": ((list,), "a list"), "object": ((dict,), "an object")}


def _types_of(schema):
    """The types alone of a schema: for each form a value may take, its type and that of its fields, of others and of its items."""
    if "oneOf" in schema:
        return [form for one in schema["oneOf"] for form in _types_of(one)]
    rest = schema.get("additionalProperties")
    return [(schema.get("type") or ("string" if "enum" in schema or "const" in schema else None),
             {name: _types_of(field) for name, field in schema.get("properties", {}).items()},
             _types_of(rest) if isinstance(rest, dict) else None, _types_of(schema["items"]) if "items" in schema else None)]


@functools.cache
def _job_types():
    """Those of both job formats in one, so a file of any format has them. A field neither names has no type here."""
    first, second = (json.loads((CODE / folder / "job.schema.json").read_text())["properties"] for folder in (f"{HERE}/schema", "jobs/schema"))
    return _types_of({"type": "object", "properties": {**first, **second}})


def wrong_type(value, forms=None):
    """The first place in a job file with a value of another type than the schemas say, in words, or None. The rest is validate's, which only
    asks about a job that could start. This is asked of every file of the queue at each look, so it is no more than the types."""
    forms = _job_types() if forms is None else forms
    for kind, fields, rest, items in forms:
        if kind is None or type(value) in JSON_TYPES[kind][0] or kind == "integer" and type(value) is float and value.is_integer():
            break
    else:
        return f" is {json.dumps(value)[:80]} where {' or '.join(JSON_TYPES[form[0]][1] for form in forms)} is expected"
    if type(value) is dict:
        inner = value.items()
    elif type(value) is list and items:
        inner, fields, rest = enumerate(value), {}, items
    else:
        return None
    for name, each in inner:
        known = fields.get(name, rest)
        if known and (wrong := wrong_type(each, known)):
            return f"{name}{wrong}" if wrong.startswith(" ") else f"{name}/{wrong}"
    return None


def validate(document, schema_name):
    """Problems with the document, as strings. Uses jsonschema when it is installed; the checks below always run."""
    problems = []
    second = document.get("schema") in (JOB_SCHEMA_V2, RESULT_SCHEMA_V2)
    try:
        import jsonschema
        schema = json.loads(((CODE / "jobs" / "schema" if second else SCHEMAS) / schema_name).read_text())
        for error in jsonschema.Draft202012Validator(schema).iter_errors(document):
            where = "/".join(str(p) for p in error.absolute_path) or "(top)"
            problems.append(f"{where}: {error.message}")
    except ImportError:
        pass
    if schema_name == "job.schema.json":
        problems += job_problems(document)
    return problems


def job_problems(job):
    problems = []
    if brief_source.requested(job) and (problem := brief_source.problem(job)):
        problems.append(problem)
    try:
        if setup_permits.tagged(job) and not setup_permits.owner(job):
            problems.append("invalid early setup identity")
        elif setup_permits.tagged(job) and job.get("batch") and job["batch"].get("work") != batch.work_identity(job):
            problems.append("the setup specification changed after its immutable work identity was registered")
        job_spool(job)  # refuses an allowance that is no number
    except (KeyError, TypeError, ValueError) as exc:
        problems.append(str(exc))
    for key in ["id", "title", "description", "purpose" if is_v2(job) else "capabilities", "resources", "steps"]:
        if key not in job:
            problems.append(f"missing {key}")
    if is_v2(job):
        if job.get("purpose") not in PURPOSES:
            problems.append(f"purpose {job.get('purpose')!r} is not one of {', '.join(PURPOSES)}")
        if not re.fullmatch(r"[a-z][a-z0-9_]*", job.get("workload") or "generic"):
            problems.append(f"workload {job.get('workload')!r} is not a name")
        for i, step in enumerate(job.get("steps") or []):
            if step_network(job, step) not in NETWORKS:
                problems.append(f"steps/{i}: network {step_network(job, step)!r} is not one of {', '.join(NETWORKS)}")
            if step_network(job, step) != "none" and any("readiness" in need for need in job.get("needs") or []):
                problems.append(f"steps/{i}: a job that needs a readiness runs on the prepared inputs alone, every step with no network "
                                f"(`environment.network: none`); this step's is {step_network(job, step)}")
            if step_network(job, step) == "fetch" and job.get("purpose") != "resolve":
                problems.append(f"steps/{i}: only a resolve job has a fetch step: a {job.get('purpose')} job's "
                                "prerequisites are resolved by a job of their own")
    for name in sorted(str(n) for n in job_variables(job) if str(n).startswith(RUNNERS_OWN)):
        problems.append(f"environment: {name} is the runner's to set (what this machine may fetch from, how it asks, and where its "
                        "readiness store is), never a job's")
    if "id" in job and not ID_PATTERN.match(str(job["id"])):
        problems.append(f"id {job['id']!r} is not YYYYMMDD-HHMMSS-slug")
    resources = job.get("resources") or {}
    for key in ["memory", "memoryLimit", "disk"]:
        if key in resources:
            try:
                parse_bytes(resources[key])
            except ValueError as e:
                problems.append(f"resources.{key}: {e}")
    for key in ["duration", "timeout"]:
        if key in resources:
            try:
                parse_seconds(resources[key])
            except ValueError as e:
                problems.append(f"resources.{key}: {e}")
    if not job.get("steps"):
        problems.append("no steps")
    for i, step in enumerate(job.get("steps") or []):
        if not str(step.get("run", "")).strip():
            problems.append(f"steps/{i}: nothing to run")
    return sorted(set(problems))


# Resources


_OFFLINE = []


def offline():
    """What this machine can enforce for a step that is to have no network (jobs/sandbox.py), asked once."""
    if not _OFFLINE:
        _OFFLINE.append(sandbox.probe())
    return _OFFLINE[0]


def fetches(job) -> bool:
    """Whether a step of the job is declared to fetch (a resolution job's)."""
    return any(step_network(job, s) == "fetch" for s in job.get("steps") or [])


def rehearsal_hold(job):
    if workload_name(job) == "release_rehearsal":
        return f"operator selection required: python3 jobs/pipeline.py run --release-rehearsal {job['id']}"
    # The earlier jobs asked an isolated export to open the host checkout.
    if job.get("case") == "event-driven-commits" and workload_name(job) == "generic":
        if (adapter := workload("release_rehearsal")) is None:
            return "without jobs/workloads/release_rehearsal.py nothing says whether this is a legacy rehearsal"
        if any(isinstance(s, dict) and adapter.COMMAND.fullmatch(str(s.get("run"))) for s in job.get("steps") or []):
            return "legacy rehearsal requires a replacement with the release_rehearsal workload"


def admit_rehearsal(args, isolation):
    """Pin the single rehearsal that the operator selected, in the integration checkout, before it is claimed."""
    if not person_at_terminal():
        raise SystemExit("run --release-rehearsal needs the operator's terminal")
    if args.ids or args.watch or args.rev or args.min_priority is not None or args.state_dir:
        raise SystemExit("--release-rehearsal takes one job on the integration line with no other selections")
    if isolation != "systemd":
        raise SystemExit("release rehearsal requires systemd resource limits")
    ident = args.release_rehearsal
    if not re.fullmatch(r"\d{8}-\d{6}-[a-z0-9][a-z0-9-]{0,60}", ident):
        raise SystemExit("expected one rehearsal job ID")
    if (adapter := workload("release_rehearsal")) is None:
        raise SystemExit("this checkout has no jobs/workloads/release_rehearsal.py")
    tip = default_rev()
    root = run_quiet(["jj", "--ignore-working-copy", "workspace", "root", "--name", "default"], cwd=CODE)
    if (root.returncode or not root.stdout.strip() or Path(root.stdout.strip()).resolve() != CODE
            or ROOT.resolve() != CODE or resolve("refs/itl/writer/v1/line") != tip):
        raise SystemExit("start the rehearsal from the refreshed integration checkout")
    files = [data for kind in ("flat", "shards") if (data := show(tip, layout.job_rel(ident, kind)))]
    if len(files) != 1:
        raise SystemExit("the selected rehearsal needs one committed specification on the integration line")
    job = json.loads(files[0])
    if job.get("id") != ident or validate(job, "job.schema.json"):
        raise SystemExit("invalid rehearsal job")
    try:
        base, head = adapter.selection(job)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    if base == head or any(git("merge-base", "--is-ancestor", a, b, check=False).returncode
                           for a, b in ((base, head), (head, tip))):
        raise SystemExit("the rehearsal needs an ordered range on the integration line")
    print(f"Rehearsing {base} through {head} on disposable destinations", flush=True)
    args.rev, args.ids = tip, [ident]
    return job


def storage_service_step(job, step):
    """The generated producer commands. Their consumer subprocesses get the isolated input view."""
    if job.get("purpose") != "resolve" or step.get("cwd", ".") != ".":
        return False
    labels = job.get("labels", {})
    keys = labels.get("readiness", [])
    if workload_name(job) == "resolution" and len(keys) == 1 and re.fullmatch("[0-9a-f]{64}", keys[0]):
        base = readiness.FOLDER + "/"
        return step["run"] == f"python3 jobs/readiness.py resolve {base}{keys[0]}.json --receipt {base}receipts/{keys[0]}.json"
    if labels.get("setup") and step.get("name") == "pin" and ".." not in step["run"]:
        return bool(re.fullmatch(r"python3 jobs/setup\.py pin (verification/[A-Za-z0-9_./-]+)/request\.json "
                                 r"--run --out \1/pins\.json --inputs [0-9a-f]{64}", step["run"]))
    if labels.get("setup") and step.get("name") == "match" and ".." not in step["run"]:
        matched = re.fullmatch(r"python3 jobs/setup\.py released (verification/[A-Za-z0-9_./-]+)/request\.json "
                               r"--case ([A-Za-z0-9._-]+) --run --out \1/released-\2\.json --inputs [0-9a-f]{64}",
                               step["run"])
        return bool(matched and (not job.get("case") or job.get("case") == matched.group(2)))
    return False


def setup_submission(job):
    """Ordinary single-job submissions and retries keep the same scope as setup batches."""
    try:
        if permit := setup_permits.current():
            if not is_v2(job):
                sys.exit("early setup jobs must declare a purpose")
            setup_permits.attach(job, permit)
            job["submitted"] = setup_permits.bind_submission(job["submitted"], permit["run"], "setup")
    except ValueError as exc:
        sys.exit(str(exc))


def download_at_start(job):
    """Resolution jobs acquire a download slot only on an outside fetch miss, never across offline builds."""
    return int(fetches(job) and workload_name(job) != "resolution")


def plan(job, config):
    """What the runner reserves for the job, and why it can never run here if it cannot."""
    runner, defaults = config["runner"], config["defaults"]
    resources = job.get("resources", {})
    cpus = float(resources.get("cpus", defaults["cpus"]))
    estimate = parse_bytes(resources.get("memory", defaults["memory"]))
    limit = parse_bytes(resources["memoryLimit"]) if "memoryLimit" in resources else \
        min(max(int(estimate * 1.5), estimate), runner["job_memory_max"])
    duration = parse_seconds(resources.get("duration", defaults["duration"]))
    explicit = parse_seconds(resources["timeout"]) if "timeout" in resources else None
    timeout = runner_time.budget(timeout_policy, job.get("purpose") or "legacy", duration, explicit, runner["max_timeout"])
    # What the job is taken to write at its peak (its work directory, its logs, what a resolution stages): its own
    # word, else the default. It is a reservation for the free-disk floor, not a cap: nothing stops a job at it.
    reserved = parse_bytes(resources.get("disk", defaults.get("disk", DEFAULTS["defaults"]["disk"])))
    reasons = []
    if estimate > runner["job_memory_max"] or limit > runner["job_memory_max"]:
        reasons.append(f"needs {fmt_bytes(max(estimate, limit))}, and this runner allows {fmt_bytes(runner['job_memory_max'])} per job")
    if limit > runner["memory"]:
        reasons.append(f"needs {fmt_bytes(limit)}, more than the runner's whole budget of {fmt_bytes(runner['memory'])}")
    if cpus > runner["cpus"]:
        reasons.append(f"needs {cpus:g} CPUs, and the runner has {runner['cpus']:g}")
    # A resolution job's fetcher authorises each address itself, and a mirror on this machine needs no permission
    # (jobs/readiness.py, authorise): it can run where no outside source is allowed. Any other job with a fetch step
    # has the host's network, and runs only where the machine allows fetching at all.
    if fetches(job) and not runner["fetch_allow"] and workload_name(job) != "resolution":
        reasons.append("a step of it fetches, and this runner is authorised to fetch from nowhere (its fetch_allow is empty)")
    if workload_of(job) is None:
        reasons.append(f"its workload {workload_name(job)!r} has no adapter in this checkout ({workload_place(workload_name(job))})")
    if any(step_network(job, s) == "none" for s in job.get("steps") or []) and not offline()["enforced"]:
        reasons.append(f"a step of it is to run with no network, and this machine cannot take the network away ({offline().get('why')})")
    return {"cpus": cpus, "memoryEstimate": estimate, "memoryLimit": limit, "durationEstimate": duration,
            "timeout": timeout, "diskReservation": reserved, "cannotRun": reasons}


def mem_available():
    # A test stands in for the machine with a file holding a number of bytes (verification/test_pipeline.py).
    if os.environ.get("VERIFY_MEMAVAILABLE_FILE"):
        try:
            return int(Path(os.environ["VERIFY_MEMAVAILABLE_FILE"]).read_text().split()[0])
        except (OSError, ValueError, IndexError):
            pass
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024
    return None


def disk_free(runner):
    """The free space where this runner writes: its state directory (every attempt's export and logs, the staged
    results) and its readiness store (the bundles, a resolution's staging and views). They are often one
    filesystem, which is then asked once; where they are two, the smaller figure decides. None when neither can
    be asked."""
    seen, least = set(), None
    for folder in (runner["state_dir"], runner["readiness_dir"], *([Path(runner["data_root"]).expanduser()] if runner.get("data_root") else [])):
        device = disk.device(folder)
        if device in seen:
            continue
        seen.add(device)
        there = disk.free(folder)
        if there is not None and (least is None or there < least):
            least = there
    return least


def readiness_roots(runner, access="ordinary"):
    """Routed operations and historical jobs can coexist on the same runner."""
    yield Path(runner["readiness_dir"]).expanduser()
    if router := storage.Router.from_runner(runner):
        router.verify()
        yield router.confined(f"inputs/{storage.name(access)}/readiness")


def job_disk_folders(runner, job, attempt_folder):
    """The folders whose size is a job's disk use while it runs: its attempt's (the export its steps run in, the
    logs, the views laid for it), and for a resolution job what its resolver writes in the readiness store for the
    keys it resolves (jobs/readiness.py: STORE/work/KEY16-* and STORE/staging/KEY16-*, whose last part nobody
    knows before the resolver makes it, so they are looked for at each sample)."""
    folders = [Path(attempt_folder)]
    if workload_name(job) == "resolution":
        stores = list(readiness_roots(runner))
        if runner.get("data_root"):
            stores.append(Path(runner["data_root"]).expanduser())
        for store in stores:
            for key in (job.get("labels") or {}).get("readiness") or []:
                for part in ("work", "staging"):
                    folders += sorted((store / part).glob(f"{str(key)[:16]}-*"))
    return folders


# Stopping admission: one mark for the repository, which every runner of it reads (VF-097 item 1, 2026-12-03).


def drain_file(state_dir) -> Path:
    """Where the mark that stops admission is: in the store every workspace of the repository shares, beside the
    runner's lock, so that it holds for the one runner of the repository whichever workspace it was started in;
    in the state directory where there is no such store (a plain git checkout)."""
    store = repo_store()
    return store / DRAIN_SHARED if store is not None else Path(state_dir) / DRAIN_LOCAL


def permits_file(state_dir) -> Path:
    """Where the brief queue writes which early setups are permitted (jobs/setup_permits.py): beside the drain mark."""
    return setup_permits.file(repo_store(), state_dir)


def permits_now(state_dir) -> dict | None:
    return setup_permits.read(permits_file(state_dir))


def drain_mark(state_dir) -> dict | None:
    """The mark as `drain` wrote it (since when, by whom, why), or None when admission is not stopped. A mark that
    is there and cannot be read stops admission all the same: someone asked for a stop, and starting jobs because
    the request is illegible would be the wrong way to fail."""
    path = drain_file(state_dir)
    try:
        said = json.loads(path.read_text())
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        said = None
    if not isinstance(said, dict):
        said = {"reason": "the mark cannot be read"}
    return {"schema": DRAIN_SCHEMA, "at": said.get("at"), "by": said.get("by") or {}, "reason": said.get("reason"),
            "root": said.get("root"), "file": str(path)}


def drain_why(mark) -> str:
    """What a job that would start is told while admission is stopped."""
    return (f"admission is stopped: draining since {mark.get('at') or 'a time its mark does not give'}"
            + (f" ({mark['reason']})" if mark.get("reason") else "") + "; `python3 jobs/pipeline.py admit` resumes it")


# The environment a job ran in


_ENVIRONMENT = {}   # by workload: the tools are probed once for each


def first_line(cmd):
    try:
        proc = run_quiet(cmd, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    text = (proc.stdout or proc.stderr).strip()
    return text.splitlines()[0] if proc.returncode == 0 and text else None


def environment(host, adapter=None):
    """The machine a job ran on, recorded under `host`: the runner's machine_name, else the hostname. The tools are
    the pipeline's own (what isolates and stops a step) and those of the job's workload: a build job's record does
    not list checkers, and a machine with none installed is not asked for them."""
    adapter = adapter or workload("generic")
    if adapter.NAME not in _ENVIRONMENT:
        cpu = next((l.split(":", 1)[1].strip() for l in Path("/proc/cpuinfo").read_text().splitlines()
                    if l.lower().startswith(("model name", "cpu part"))), None) if Path("/proc/cpuinfo").exists() else None
        total = next((int(l.split()[1]) * 1024 for l in Path("/proc/meminfo").read_text().splitlines()
                      if l.startswith("MemTotal:")), None)
        _ENVIRONMENT[adapter.NAME] = {
            "host": host,
            "os": platform.platform(),
            "machine": platform.machine(),
            "cpuModel": cpu,
            "cpuCount": os.cpu_count(),
            "memoryTotalBytes": total,
            "python": platform.python_version(),
            "tools": {
                **adapter.tools(),
                "systemd": first_line(["systemd-run", "--version"]),
                # GNU or uutils (Ubuntu 26.04's default): jobs see the difference, as in timeout's exit after -s KILL.
                "coreutils": first_line(["timeout", "--version"]),
                "git": first_line(["git", "--version"]),
            },
        }
    return _ENVIRONMENT[adapter.NAME]


# Logs


def scan_log(log_path, patterns):
    """The lines of a log that match a workload's patterns, (tool, kind, compiled pattern): the first MAX_SIGNALS
    of them with their line numbers, how often each kind appeared, and how many lines the log has."""
    signals, counts, lines = [], {}, 0
    with open(log_path, errors="replace") as f:
        for lines, line in enumerate(f, 1):
            line = line.rstrip("\n")
            for tool, kind, pattern in patterns:
                m = pattern.search(line)
                if m:
                    key = f"{tool}:{kind}"
                    counts[key] = counts.get(key, 0) + 1
                    if len(signals) < MAX_SIGNALS:
                        signals.append({"tool": tool, "kind": kind, "line": lines, "text": line[:300],
                                        "groups": [g for g in m.groups() if g is not None]})
    return signals, counts, lines


def signal_verdicts(steps, skip=()):
    """Each kind of signal the steps' logs gave with its count, for a summary line."""
    return [f"{key}×{n}" for s in steps for key, n in sorted((s.get("signalCounts") or {}).items()) if key not in skip]


def tail(log_path, n=40):
    with open(log_path, "rb") as f:
        f.seek(0, 2)
        size = f.tell()
        f.seek(max(0, size - 64 * 1024))
        data = f.read().decode(errors="replace")
    return [l[:300] for l in data.splitlines()[-n:]]


def keep_log(full, dest, max_bytes, host):
    """Copies the log into the result: whole if it is short, else its head and tail around a note of what is left out."""
    data = full.read_bytes()
    dest.parent.mkdir(parents=True, exist_ok=True)
    info = {"bytes": len(data), "lines": data.count(b"\n"), "sha256": sha256(data), "truncated": False}
    if len(data) <= max_bytes:
        dest.write_bytes(data)
    else:
        head, rest = data[: max_bytes // 4], data[-(max_bytes * 3 // 4):]
        head = head[: head.rfind(b"\n") + 1] or head
        rest = rest[rest.find(b"\n") + 1:] or rest
        left = len(data) - len(head) - len(rest)
        note = (f"\n[... {left} bytes ({data.count(b'\n') - head.count(b'\n') - rest.count(b'\n')} lines) left out; "
                f"the whole log is {len(data)} bytes, sha256 {info['sha256']}, kept on {host} at "
                f"{full} ...]\n\n").encode()
        dest.write_bytes(head + note + rest)
        info["truncated"] = True
        info["fullLog"] = str(full)
    return info


# Running a step

WRAPPER = r"""#!/usr/bin/env bash
# Runs one step in the work directory and, when the step is in a scope of its own, writes the scope's memory and CPU
# counters before the scope goes away: memory.peak is lost once the last process in it exits. It first raises its own
# oom_score_adj, which everything the step starts inherits: the kernel kills a job before anything else on the machine.
# Raising needs no privilege; a value under the current one is refused, and the step runs as it is.
if [ -n "${VERIFY_STEP_OOM_SCORE_ADJ:-}" ]; then
  echo "$VERIFY_STEP_OOM_SCORE_ADJ" > /proc/self/oom_score_adj 2>/dev/null || true
fi
cd "$VERIFY_STEP_CWD" || exit 125
bash -c "$VERIFY_STEP_RUN"
rc=$?
if [ -n "${VERIFY_STEP_STATS:-}" ]; then
  cg=/sys/fs/cgroup$(sed -n 's/^0:://p' /proc/self/cgroup)
  {
    for f in memory.peak memory.events cpu.stat; do
      [ -r "$cg/$f" ] && sed "s/^/$f /" "$cg/$f"
    done
  } > "$VERIFY_STEP_STATS" 2>/dev/null
fi
exit $rc
"""


def read_stats(path):
    stats = {}
    try:
        for line in Path(path).read_text().splitlines():
            parts = line.split()
            if len(parts) == 2 and parts[0] == "memory.peak":
                stats["memory.peak"] = int(parts[1])
            elif len(parts) == 3:
                stats[f"{parts[0]}.{parts[1]}"] = int(parts[2])
    except (OSError, ValueError):
        pass
    return stats


def cgroup_of(pid):
    try:
        for line in Path(f"/proc/{pid}/cgroup").read_text().splitlines():
            if line.startswith("0::"):
                return Path("/sys/fs/cgroup" + line[3:])
    except OSError:
        pass
    return None


def session_cpu_seconds(sid):
    """CPU time of the live processes in session `sid` (a step without a cgroup), from /proc. Finished children whose
    parent reaped them count through the parent's cutime and cstime."""
    total, tick = 0, os.sysconf("SC_CLK_TCK")
    for stat in Path("/proc").glob("[0-9]*/stat"):
        try:
            fields = stat.read_text().rsplit(")", 1)[1].split()
        except (OSError, IndexError):
            continue
        if int(fields[3]) == sid:          # field 6 of stat, after pid and comm: the session id
            total += sum(int(x) for x in fields[11:15])   # utime, stime, cutime, cstime
    return total / tick


StepProgress = timeout_policy.StepProgress


def step_timeout(limit, spec):
    """Give the rule exactly the arguments available in a time review."""
    if not spec.get("timeout"):
        return timeout_policy.step_limit(limit, {})
    seconds = parse_seconds(spec["timeout"])
    # A nonempty duration such as "0s" sets a zero ceiling. The rule would
    # interpret a numeric zero as an absent override. Nothing can lower it.
    if seconds == 0:
        return min(seconds, limit)
    return timeout_policy.step_limit(limit, {"timeout": seconds})


class Step:
    """One step, run to its end or until it is stopped: past its timeout once it has stalled (no CPU, no output for
    the stall window), and at the hard ceiling whatever it is doing. The timeout is where a hang starts to be looked
    for, not a deadline: a long run that is still working is information, about the change and about the machine."""

    def __init__(self, unit, isolation, cpus, memory_limit, stall_window=600, ceiling=float("inf"), oom_score_adj=None,
                 prefix=None):
        self.unit, self.isolation, self.cpus, self.memory_limit = unit, isolation, cpus, memory_limit
        self.stall_window, self.ceiling, self.oom_score_adj = stall_window, ceiling, oom_score_adj
        self.prefix = list(prefix or [])   # what the step's command is run under: a sandbox with no network, say
        self.pid = None
        self.cancelled = False
        self.urgent = False      # cancelled for the machine's memory: killed at once, with no 15 s to wind down

    def command(self, wrapper):
        if self.isolation == "systemd":
            return ["systemd-run", "--user", "--scope", "--quiet", "--collect", f"--unit={self.unit}",
                    "-p", f"MemoryMax={self.memory_limit}", "-p", "MemorySwapMax=0", "-p", "OOMPolicy=continue",
                    "-p", f"CPUQuota={int(round(self.cpus * 100))}%", "--", *self.prefix, "bash", str(wrapper)]
        return [*self.prefix, "bash", str(wrapper)]

    def stop(self, sig=signal.SIGTERM):
        if self.isolation == "systemd":
            run_quiet(["systemctl", "--user", "kill", f"--signal={sig.name}", f"{self.unit}.scope"])
            if sig == signal.SIGKILL:
                run_quiet(["systemctl", "--user", "stop", f"{self.unit}.scope"])
        elif self.pid:
            try:
                os.killpg(self.pid, sig)
            except ProcessLookupError:
                pass

    def cpu_seconds(self, cgroup, pid):
        """The step's CPU time so far: its cgroup's when it has one, else its session's processes'."""
        if cgroup:
            try:
                for line in (cgroup / "cpu.stat").read_text().splitlines():
                    if line.startswith("usage_usec "):
                        return int(line.split()[1]) / 1e6
            except (OSError, ValueError):
                return None
        try:
            return session_cpu_seconds(pid)
        except OSError:
            return None

    def run(self, run, cwd, env, log_path, stats_path, wrapper, timeout):
        if self.isolation == "systemd":
            run_quiet(["systemctl", "--user", "stop", f"{self.unit}.scope"])  # a leftover of the same name
        env = dict(env, VERIFY_STEP_CWD=str(cwd), VERIFY_STEP_RUN=run,
                   VERIFY_STEP_STATS=str(stats_path) if self.isolation == "systemd" else "",
                   VERIFY_STEP_OOM_SCORE_ADJ="" if self.oom_score_adj is None else str(self.oom_score_adj))
        started = time.monotonic()
        polled = {}
        timed_out, terminating, kill_at = False, False, float("inf")
        stopped_for = None
        policy = StepProgress(timeout, self.ceiling, self.stall_window)
        with open(log_path, "wb") as log:
            proc = subprocess.Popen(self.command(wrapper), stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                    env=env, start_new_session=True)
            self.pid = proc.pid
            cgroup = None
            status, rusage = None, None

            def sample():
                return self.cpu_seconds(cgroup, proc.pid), log_path.stat().st_size if log_path.exists() else 0

            while status is None:
                pid, status_, rusage_ = os.wait4(proc.pid, os.WNOHANG)
                if pid:
                    status, rusage = status_, rusage_
                    break
                if self.isolation == "systemd":
                    # Until systemd-run has moved itself into the scope, the pid is still in the runner's cgroup.
                    found = cgroup or cgroup_of(proc.pid)
                    cgroup = found if found and found.name == f"{self.unit}.scope" else None
                    if cgroup:
                        try:
                            polled["memory.peak"] = int((cgroup / "memory.peak").read_text())
                        except (OSError, ValueError):
                            pass
                now_ = time.monotonic()
                elapsed = now_ - started
                stop = None
                if not terminating and self.cancelled:
                    stop = "cancelled"
                elif not terminating:
                    stop = policy.stop(elapsed, sample)
                if stop and self.urgent:
                    timed_out, terminating, stopped_for = False, True, stop
                    self.stop(signal.SIGKILL)
                    kill_at = float("inf")
                elif stop:
                    timed_out, terminating, stopped_for = stop != "cancelled", True, stop
                    self.stop(signal.SIGTERM)
                    kill_at = time.monotonic() + 15
                elif terminating and time.monotonic() > kill_at:
                    self.stop(signal.SIGKILL)
                    kill_at = float("inf")
                time.sleep(0.2)
            proc.returncode = os.waitstatus_to_exitcode(status)
        wall = time.monotonic() - started
        # Whatever the step left running (a Gradle daemon, say) goes with it.
        if self.isolation == "systemd":
            run_quiet(["systemctl", "--user", "stop", f"{self.unit}.scope"])
        else:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        stats = dict(polled, **read_stats(stats_path))
        code = proc.returncode
        return {
            "exitCode": code if code >= 0 else None,
            "signal": signal.Signals(-code).name if code < 0 else None,
            "timedOut": timed_out,
            "stoppedFor": stopped_for if stopped_for != "cancelled" else None,
            "overranTimeout": policy.overran,
            "timeoutJournal": policy.journal(),
            "timeoutSeconds": timeout,
            "cancelled": self.cancelled,
            "wallSeconds": round(wall, 3),
            "cpuSeconds": round(stats["cpu.stat.usage_usec"] / 1e6, 3) if "cpu.stat.usage_usec" in stats
            else round(rusage.ru_utime + rusage.ru_stime, 3),
            "cpuThrottledSeconds": round(stats["cpu.stat.throttled_usec"] / 1e6, 3) if "cpu.stat.throttled_usec" in stats else None,
            "peakMemoryBytes": stats.get("memory.peak") or (rusage.ru_maxrss * 1024 if rusage else None),
            "peakMemoryMeasure": "cgroup memory.peak" if "memory.peak" in stats else "largest process's peak RSS",
            "oomKills": stats.get("memory.events.oom_kill", 0),
            # Times the step's own limit ran out (memory.events oom). A kill with none of these came from the machine
            # running out, not from the step's limit.
            "limitOoms": stats.get("memory.events.oom", 0),
            "memoryHighEvents": stats.get("memory.events.max", 0),
        }


# Running a job


class Runner:
    def __init__(self, config, isolation):
        self.config, self.runner = config, config["runner"]
        self.isolation = isolation
        self.state = self.runner["state_dir"]
        for d in ["claims", "results", "attempts", "tools"]:
            (self.state / d).mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.running = {}      # id -> {"plan", "thread", "steps": [Step]}
        self.instance, self.sequence = uuid.uuid4().hex, 0
        self.finished = []     # ids finished in this run
        self.ended = []        # and their attempts
        self.since = None      # when it began its work, to the millisecond. No other runner of this repository has the same
        self.scan = None       # job states at the last scan, updated as workers finish
        self.release_job = None
        self.release_passed = False
        self.threads = []      # the workers that have not ended: one outlives its job's place in `running` by its release
        self.worker_done = threading.Event()
        self.next_memory_check = 0.0
        self.broken = set()    # ids whose run the pipeline itself failed around: released, and not taken again by this runner
        self.stopping = False
        self.told_elsewhere = set()
        self.staging_missing = {}
        self.staging_holds = {}
        self.shared_lock = None
        self.told_broken = {}  # what was said of a file of the queue that is no job, by the id its path gives
        # The free-disk floor (disk_look): since when admission is held for disk and by which job, what was said of
        # each job, and how many admissions were reported or deferred, for `status`.
        self.disk_held, self.disk_told, self.disk_counts = None, {}, {"reported": 0, "deferred": 0}
        self.drain_seen = (None, None)    # the drain mark as last read, and what its file was then (draining)
        self.permits_seen = (None, None)  # the setup permits, likewise (permits)
        self.wrapper = self.state / "step-wrapper.sh"
        self.wrapper.write_text(WRAPPER)

    # Claims keep two runners on the same state directory from taking the same job.
    def claim(self, job_id, resources=None, *, assignment=None):
        if getattr(self, "shared_lock", None) is not None:
            # An inaccessible workspace can then be bounded by what could have run there.
            try:
                staged_workspaces.reserve(Path(self.shared_lock.name).parent, ROOT, job_id)
            except (ValueError, OSError) as exc:
                self.shared_lock.staging_ready = False
                print(f"note  {job_id}: cannot reserve space in the staging index: {exc}. Admission held", flush=True)
                return False
        claim = dict(pid=os.getpid(), host=socket.gethostname(), at=iso(now()), generation=uuid.uuid4().hex,
                     processIdentity=claim_owner.identity(os.getpid()))
        if resources:
            claim["resources"] = resources
        if assignment:
            claim["assignment"] = assignment
        return assembly_capacity.publish_claim(self.state, job_id, claim, create=True)

    def release(self, job_id):
        with assembly_capacity.locked(self.state):
            (self.state / "claims" / job_id).unlink(missing_ok=True)

    def clear_stale_claims(self):
        # A surviving resolution process may still be updating its download slot.
        with assembly_capacity.locked(self.state):
            for path in (self.state / "claim-staging").glob("pending-*"):
                path.unlink(missing_ok=True)
            self._release_dead_owners()

    def _release_dead_owners(self):
        self.uncertain_claims = False
        for path in (self.state / "claims").iterdir():
            try:
                claim = json.loads(path.read_text())
                owner = claim_owner.claim(claim)
                if owner.alive is False:
                    path.unlink(missing_ok=True)
                    print(f"note  {path.name}: claimed by a runner that is gone (pid {claim['pid']}, {owner.reason}); released")
                elif owner.alive is None:
                    self.uncertain_claims = True
            except (ValueError, OSError):
                self.uncertain_claims = True

    def done_ids(self):
        # A job the runner was stopped in the middle of counts as not run, and runs again.
        local = staged_workspaces.scan(self.state)
        done = {name for name, row in (local or {}).items() if row is not None}
        done |= set(layout.results(ROOT))
        # A result committed on a head this working copy isn't on: done all the same, and said once, since it is
        # missing here until that commit is merged.
        for job_id, head in sorted(recorded_on_heads().items()):
            if job_id not in done and job_id not in self.told_elsewhere:
                self.told_elsewhere.add(job_id)
                print(f"note  {job_id}: its result is recorded in commit {head[:12]}, which this working copy is not "
                      f"on; not run again. Merge that commit to have the result here", flush=True)
            done.add(job_id)
        # A result staged in another workspace of this repository and not collected there yet: done as well. Its
        # collect is made there, and running the job here would give it a second result.
        there = workspace_elsewhere()
        self.staged_away = (there or {}).get("finished") or {}
        for job_id, row in sorted(self.staged_away.items()):
            if job_id not in done and job_id not in self.told_elsewhere:
                self.told_elsewhere.add(job_id)
                print(f"note  {job_id}: its result is staged in the workspace {row.get('root') or 'of another runner'} and not collected "
                      f"there yet; not run again. A collect in that workspace brings it", flush=True)
            done.add(job_id)
        self.staging_missing = staged_workspaces.unresolved(there, done, local, ROOT)
        return done

    def pending(self, revs, wanted=None, min_priority=None):
        """The jobs to run from these commits (queue_revs), in priority order; the priorities are the first commit's."""
        if getattr(self, "uncertain_claims", False):
            with assembly_capacity.locked(self.state):
                self._release_dead_owners()
        if getattr(self, "shared_lock", None) is not None and not self.shared_lock.staging_ready:
            keep_staged_pointers(self.shared_lock, self.state)
        done, claimed = self.done_ids(), {p.name for p in (self.state / "claims").iterdir()}
        self.scan_claims = claimed    # Already read for this scan. A finishing worker can release one before the pass is recorded.
        priorities = load_priorities(revs[0])
        settled = lambda job_id: job_id in done or job_id in claimed or job_id in self.running or job_id in self.broken
        broken = []
        found = queued_jobs(revs, lambda job_id: not settled(job_id), broken)
        self.specs = {job.get("id") or Path(path).stem: job for job, path, _ in found}    # every job's file as this scan read it
        held = staged_workspaces.holds(getattr(self, "staging_missing", {}), self.specs)
        if getattr(self, "shared_lock", None) is not None and not self.shared_lock.staging_ready:
            held = dict.fromkeys(self.specs, self.shared_lock.name)
        for root in sorted(set(held.values()) - set(getattr(self, "staging_holds", {}).values())):
            print(f"note  {staging_reason(root)}", flush=True)
        self.staging_holds = held
        done.update(held)
        for item in invalid_files(broken, self.specs):
            if self.told_broken.get(item["id"]) != item["problem"]:     # said once, not at every scan
                self.told_broken[item["id"]] = item["problem"]
                print(f"{item['id']}: invalid, not run: {item['path']} at {item['revision'][:12]}: {item['problem']}", flush=True)
        out, self.held = scheduling.selected(found, settled, priorities, rehearsal_hold, wanted, min_priority, self.release_job)
        for job_id in (job_id for job_id in self.held if wanted and job_id in wanted):
            print(f"{job_id}: held: {self.held[job_id]}", flush=True)
        # A named run explicitly asks for the original job, even after a replacement passed.
        self.scan = None if wanted else self.known(staged_away=self.staged_away)
        if self.scan:
            out = [t for t in out if not self.scan.closed_by(t[0].get("id") or Path(t[1]).stem)]
        out.sort(key=scheduling.queue_order(priorities))
        self.found = [job["id"] for job, _, _ in out]
        return out

    def reservation(self, job, job_plan, source):
        return workload_of(job).reservation(self.services_for(job), job, job_plan, source)

    def services_for(self, job, work=None, result=None, entry=None):
        """What the job's workload may ask of this runner (workload_services.py): with ENTRY for a job that has started."""
        started = {} if entry is None else {
            "run_first": lambda name, command, env, timeout: self.run_first(job, work, result, entry, name, command, env, timeout),
            "allow_reading": lambda path: entry.get("alone") and entry.setdefault("readonly", []).append(path)}
        if workload_name(job) == "resolution" and work is not None:
            started["fetch_access"] = lambda: self.fetch_access(job, work)
        return workload_services.JobServices(self.state, self.runner["build_memory"], **started)

    def run_first(self, job, work, result, entry, name, command, env, timeout):
        """A command that a job's workload needs before the steps, such as the build of a tool: in a scope of its own, under the
        runner's limits, stopped with the job, and recorded as step 0."""
        log = entry["attempt"].run_dir / "logs" / f"0-{slug(name, 30)}.log"
        step = Step(f"vjob-{scope_id(result['id'])}-build", self.isolation, max(entry["cpus"], 1),
                    max(entry["memory"], self.runner["build_memory"]), self.runner["stall_window"],
                    self.runner["max_timeout"], self.runner["job_oom_score_adj"])
        entry["steps"].append(step)
        outcome = step.run(command, work, env, log, log.with_suffix(".stats"), self.wrapper, timeout)
        record = self.step_record({"name": name, "run": command, "cwd": "."}, 0, outcome, log, workload_of(job))
        record["status"] = "passed" if outcome["exitCode"] == 0 else ("out-of-memory" if outcome["oomKills"] else "failed")
        result["steps"].append(record)
        return record

    def fetch_access(self, job, work) -> dict:
        """The runner's authorisation to fetch, as a resolution job's steps read it: the store's place, the sources that the
        settings allow, and how they are asked. `services_for` gives it to no other kind of job."""
        settings, env = self.runner, {}
        env["ITL_READINESS_STORE"] = str(settings["readiness_dir"])
        if settings.get("data_root"):
            env["ITL_RESOLUTION_WORK"] = str(work.parent / "resolution")
            env["ITL_STORAGE_ACCESS"] = storage.ORDINARY
        claim_path = self.state / "claims" / job["id"]
        if claim_path.is_file():
            claim = json.loads(claim_path.read_bytes())
            if claim.get("generation") and "resources" in claim:
                env.update(ITL_DOWNLOAD_STATE=str(self.state), ITL_DOWNLOAD_CLAIM=claim["generation"])
        early = (getattr(self, "running", {}).get(job["id"]) or {}).get("earlySetup", False)
        env["ITL_FETCH_ALLOW"] = json.dumps(settings["fetch_allow"])
        # How it asks: per-host concurrency, per-host gaps, miss-cache TTL, and warning thresholds (readiness.FETCH_RULE).
        default_rule = readiness.FETCH_RULE
        env["ITL_FETCH_RULE"] = json.dumps({
            "gap": settings["fetch_gap"],
            "perHost": settings.get("fetch_per_host", default_rule["perHost"]),
            "cdnPerHost": settings.get("fetch_cdn_per_host", default_rule["cdnPerHost"]),
            "cdnGap": settings.get("fetch_cdn_gap", default_rule["cdnGap"]),
            "cdnHosts": settings.get("fetch_cdn_hosts", default_rule["cdnHosts"]),
            "hostLimits": settings.get("fetch_host_limits", default_rule["hostLimits"]),
            "hostGaps": settings.get("fetch_host_gaps", default_rule["hostGaps"]),
            "absentTtl": settings.get("fetch_absent_ttl", default_rule["absentTtl"]),
            "warnFiles": settings["fetch_warn_files"],
            "warnBytes": settings["fetch_warn_bytes"],
            "local": settings["fetch_local"],
            "slots": settings["fetch_slots"] - int(early),
            "unlisted": settings["fetch_unlisted"],
        })
        # The stand-ins a person approved for repositories that are gone (`pipeline.py sources replace`), by the address
        # an operation names: the resolver and the door ask them in the repository's place (readiness.replacements).
        if settings.get("fetch_replace"):
            env["ITL_FETCH_REPLACE"] = json.dumps(settings["fetch_replace"])
        folder = decision_folder(self.state)
        with decided.recording(folder, "sources/lists", job["id"]):
            lists, digest = readiness.lists_in_force(settings["fetch_allow"], json.loads(env["ITL_FETCH_RULE"]),
                                                     settings.get("fetch_replace") or {})
            decided.save(folder, "sources/lists", digest, lists, {"job": job["id"]})
        if os.environ.get("ITL_FETCH_QUEUE"):      # another queue than the machine's own (a test's)
            env["ITL_FETCH_QUEUE"] = os.environ["ITL_FETCH_QUEUE"]
        return env

    def launch_rehearsal(self, job, source, work, attempt):
        """The command and the environment of the operator's rehearsal. They hold the installed tool and the two selected commits,
        and nothing that the job brings."""
        adapter = workload_of(job)
        if job != self.release_job or self.isolation != "systemd":
            raise ValueError("release rehearsal differs from the operator's selection")
        base, head = adapter.selection(job)
        if not re.fullmatch("[0-9a-f]{40}", source):
            raise ValueError("the rehearsal needs an exact source commit")
        script = CODE / adapter.SCRIPT
        if script.resolve() != script or script.read_bytes() != show(source, adapter.SCRIPT):
            raise ValueError("installed rehearsal tool differs from the job source")
        target = work / adapter.OUTPUT
        if target.resolve() != target or target.exists() or target.is_symlink():
            raise ValueError("rehearsal needs a fresh output file in the empty attempt")
        target.parent.mkdir(parents=True, exist_ok=True)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("VERIFY_", "PYTHON"))
               and k not in ("BASH_ENV", "ENV", "CDPATH")}
        if "storage" in attempt.record:
            scratch = attempt.bulk / "tmp" / "rehearsal"
            scratch.mkdir(mode=0o700, parents=True)
            env.update(TMPDIR=str(scratch), XDG_CACHE_HOME=str(scratch))
        env.update(VERIFY_RUNNER_ROOT=str(CODE), VERIFY_SOURCE_COMMIT=source,
                   VERIFY_CPUS=str(plan(job, self.config)["cpus"]))
        return shlex.join(adapter.command(sys.executable, script, base, head, target)), env

    def known(self, *, staged_away=None):
        """What is known of every job right now, for the prerequisites of the ones that wait."""
        return scheduling.Known(getattr(self, "specs", {}), Statuses(self.state), self.running, staged_away=staged_away)

    def early_observations(self, decisions):
        """Current counts, grouped by setup run. A concurrent wait is not a causal estimate."""
        seen = {}
        def counts(permit):
            return seen.setdefault(permit["run"], {"running": 0, "deferred": 0, "reasonCounts": {}, "foregroundWaiting": 0})
        waiting = sum(bool(d.get("resourceWait")) for d in decisions.values())
        for ident, decision in decisions.items():
            if decision.get("state") != "deferred" or decision.get("resourceWait"):
                continue
            job = getattr(self, "specs", {}).get(ident, {})
            if permit := setup_permits.owner(job):
                row = counts(permit)
                row["deferred"] += 1
                reasons = row["reasonCounts"]
                key = decision.get("earlyReason", "other")
                reasons[key] = reasons.get(key, 0) + 1
        for active in list(self.running.values()):
            if active.get("earlySetup") and (permit := setup_permits.owner(active["job"])):
                row = counts(permit)
                row["running"] += 1
                row["foregroundWaiting"] = waiting
        return seen

    def say(self, decisions):
        """Publish what this runner decided about each job it has not started (STATE/scheduling.json), for the
        views: a state and a reason, as only a runner at work knows them (no room, a priority it was told to
        leave). Written when it changes; gone when the runner ends."""
        document = {"pid": os.getpid(), "jobs": {**{i: {"state": "held" if str(why).startswith("held in verification/priorities.json:") else "deferred", "why": why}
                                                    for i, why in getattr(self, "held", {}).items()},
                                                 **decisions}}
        if observed := self.early_observations(document["jobs"]):
            document["earlySetup"] = observed
        if self.runner.get("disk_mode", "off") != "off":   # what the free-disk floor did since this runner started, for `status`
            document["disk"] = {"mode": self.runner["disk_mode"], **self.disk_counts, "heldSince": (self.disk_held or {}).get("since")}
        if document != getattr(self, "said", None):
            self.said = document
            write_json(self.state / "scheduling.json", {"schema": "itl-job-scheduling/v1", "at": iso(now()), **document})
        # The first time each state of a job is said, with its reason: where the time between a runner's first sight
        # of a job and its admission went (jobs/job_times.py).
        for job_id, decision in decisions.items():
            self.moment(job_id, "decided", state=decision.get("state"), why=decision.get("why"))

    def moment(self, job_id, event, **fields):
        """One moment of a job by this runner's clock, each asked once of the record (the set is this runner's own)."""
        if not hasattr(self, "timed"):
            self.timed = job_times.Seen()
        job_moment(self.state, job_id, event, self.timed, pid=os.getpid(), **fields)

    def fits(self, cpus, memory, *, probes=None):
        used_cpus = sum(r["cpus"] for r in self.running.values())
        used_memory = sum(r["memory"] for r in self.running.values())
        if not worker_slots.room(len(self.running), self.runner["workers"]):
            return "all workers busy"
        conflicts = runner_capacity.exceeded(used_cpus + cpus, used_memory + memory,
                                             self.runner["cpus"], self.runner["memory"])
        if "cpus" in conflicts:
            return f"{used_cpus:g} of {self.runner['cpus']:g} CPUs in use"
        if "memoryBytes" in conflicts:
            return f"{fmt_bytes(used_memory)} of {fmt_bytes(self.runner['memory'])} reserved"
        available = mem_available()
        floor = self.runner["memory_floor"]
        if probes is not None:
            probes.append(dict(cpus=cpus, memoryBytes=memory, availableBytes=available))
        if runner_capacity.below_floor(available, floor, memory):
            return (f"only {fmt_bytes(available)} available on the machine" +
                    (f", which keeps {fmt_bytes(floor)} free" if floor else ""))
        return None

    # The machine's disk, at admission only (VF-097 item 1, VF-099): nothing running is ever stopped for it.

    def disk_outstanding(self) -> int:
        """What the running jobs have reserved and not yet taken: each one's reservation less what its folders
        held at their last sample (never under 0: a job over its reservation owes nothing back). The free space
        the machine reports already lacks what they have written; this is what they are still expected to write.
        Read from the samples each job's own thread takes, so that admission never walks a work directory."""
        owed = 0
        for entry in self.running.values():
            peak = entry.get("diskPeak")
            owed += max(0, (entry.get("disk") or {}).get("reservation", 0) - (peak.last if peak is not None else 0))
        return owed

    def early_fits(self, data, request, fetch, *, probes=None, seen=None):
        """Leave a slot and the policy's proof envelope under both machine budgets."""
        if not worker_slots.room(len(self.running), self.runner["workers"], early=True):
            return "early setup leaves the last worker for foreground work"
        if fetch and self.runner["fetch_slots"] < 2:
            return "early setup leaves the last fetch slot for foreground work"
        if why := assembly_capacity.early_reason(self.state, data, request, fetch=fetch, seen=seen):
            return why
        spare = assembly_capacity.headroom(data)
        if why := self.fits(request["cpus"] + spare["cpus"], request["memory"] + spare["memory"], probes=probes):
            return f"early setup leaves foreground capacity: {why}"

    def disk_look(self, job_id, reservation, *, spare=None):
        """What the free-disk floor says of a job that would start now: the figures, and `held` with the reason when
        it holds the job back. None when nothing is measured (disk_mode is off, or the free space cannot be
        asked). A job is held when the free space, less what the running jobs still have reserved, less its own
        reservation, would be under the floor. Once one was held, every job is until free less reserved is back
        at the recovery target: without that, a wave of jobs is let in one at a time as each megabyte comes back,
        and sits at the floor. What is done with the answer is the caller's: in report mode the job starts all
        the same."""
        r = self.runner
        if r["disk_mode"] == "off" and spare is None:
            return None
        if volume := storage.Router.from_runner(r):
            return storage_capacity.admission(volume, r, reservation, self.running, self.state,
                                              ROOT.stat().st_dev, spare=spare)
        free = disk_free(r)
        if free is None:
            return None
        owed, running = self.disk_outstanding(), len(self.running)
        room = free - owed
        if spare is not None:
            reason = "early setup leaves disk space for foreground work"
            if room - reservation - spare < r["disk_floor"] or self.disk_held and room < r["disk_recover"]:
                return {"held": True, "why": reason}
            return {"held": False, "freeBytes": free}
        if self.disk_held and room >= r["disk_recover"]:
            self.disk_held = None
        short = room - reservation < r["disk_floor"]
        look = {"freeBytes": free, "outstandingBytes": owed, "reservationBytes": reservation, "floorBytes": r["disk_floor"],
                "recoverBytes": r["disk_recover"], "running": running, "heldSince": None, "held": False}
        if not self.disk_held and not short:
            return look
        if not self.disk_held:
            self.disk_held = {"since": iso(now()), "job": job_id}
        figures = f"{fmt_bytes(free)} free, {fmt_bytes(owed)} reserved by {running} running job(s), its own {fmt_bytes(reservation)}"
        said = (f"{figures}, under the {fmt_bytes(r['disk_floor'])} floor" if short else
                f"{figures}: over the {fmt_bytes(r['disk_floor'])} floor, but admission is held for disk since {self.disk_held['since']} "
                f"(by {self.disk_held['job']})")
        return {**look, "held": True, "heldSince": self.disk_held["since"], "said": said,
                "why": f"disk: {said}; admission resumes once {fmt_bytes(r['disk_recover'])} is free again less what is reserved (the recovery target)"}

    DISK_COUNTED = {"would-defer": "reported", "deferred": "deferred"}    # the two counts `status` gives

    def disk_log(self, job_id, look, decision):
        """One line for an admission the floor reported or deferred, once for each job and decision: on the
        runner's output for whoever watches it, and in STATE/disk-admissions.jsonl for whoever calibrates the floor
        from a wave (VF-099 asks for a trial in report-only mode before anything is enforced)."""
        if self.disk_told.get(job_id) == decision:
            return
        self.disk_told[job_id] = decision
        if decision in self.DISK_COUNTED:
            self.disk_counts[self.DISK_COUNTED[decision]] += 1
        print(f"{job_id}: disk: " + (f"would have been deferred (report only): {look['said']}" if decision == "would-defer" else
                                     f"deferred: {look['said']}" if decision == "deferred" else
                                     f"admitted: it was deferred for disk, and the room is back ({fmt_bytes(look['freeBytes'])} free, "
                                     f"{fmt_bytes(look['outstandingBytes'])} reserved by {look['running']} running job(s))"), flush=True)
        line = {"schema": DISK_ADMISSION_SCHEMA, "at": iso(now()), "job": job_id, "mode": self.runner["disk_mode"],
                **{k: look.get(k) for k in ("freeBytes", "outstandingBytes", "reservationBytes", "floorBytes", "recoverBytes", "running", "heldSince")},
                "decision": decision, "pid": os.getpid()}
        if "devices" in look:
            line["devices"] = look["devices"]
        try:
            with open(self.state / DISK_ADMISSIONS, "a") as f:
                f.write(json.dumps(line) + "\n")
        except OSError as e:   # a report that cannot be written (the disk is full) never keeps a job from its turn
            print(f"note  {DISK_ADMISSIONS}: not written ({e})", flush=True)

    def draining(self):
        """The drain mark, or None: read when its file changed, so that a pass of the runner costs one stat."""
        path = drain_file(self.state)
        try:
            st = path.stat()
            stamp = (st.st_mtime_ns, st.st_size, st.st_ino)
        except OSError:
            stamp = None
        if stamp != self.drain_seen[0]:
            self.drain_seen = (stamp, drain_mark(self.state) if stamp else None)
        return self.drain_seen[1]

    def permits(self):
        """The setup permits (jobs/setup_permits.py), or None: read when their file changed, as the drain mark is."""
        path = permits_file(self.state)
        try:
            st = path.stat()
            stamp = (st.st_mtime_ns, st.st_size, st.st_ino)
        except OSError:
            stamp = None
        if stamp != self.permits_seen[0]:
            self.permits_seen = (stamp, permits_now(self.state) if stamp else None)
        return self.permits_seen[1]

    @contextmanager
    def permit_claim(self, job, snapshot):
        """Keep a change of the permits from racing the last check and claim of an early setup's job."""
        if not setup_permits.tagged(job):
            yield True
            return
        with setup_permits.locked(permits_file(self.state)):
            yield self.permits() == snapshot

    # The machine's memory comes first: a job goes before an agent, a watcher or a terminal.

    def begin_pass(self):
        # Clear before looking at the queue. Earlier releases are already
        # visible, and a worker finishing during this pass wakes the next.
        self.worker_done.clear()
        if not self.runner["memory_floor"]:
            return
        current = time.monotonic()
        if current < self.next_memory_check:
            return
        self.next_memory_check = current + 1
        if self.running:
            available = mem_available()
            if available is not None and available < self.runner["memory_floor"]:
                self.relieve(available)

    def wait_for_worker(self):
        # Completion can make room for the next job. Leave the floor on
        # its own clock: a wake at 0.99 s leaves 0.01 s until the check.
        delay = 1
        if self.runner["memory_floor"] and self.running:
            delay = max(0, self.next_memory_check - time.monotonic())
        if not self.stopping:
            self.worker_done.wait(delay)

    def relieve(self, available):
        """The machine has fallen under the memory floor: stop the job started last, at once. One at a time: the next
        goes only once this one is gone and the machine is still short. Returns the id stopped, or None."""
        with self.lock:
            if not self.running or any(e.get("memoryStop") for e in self.running.values()):
                return None
            job_id, entry = max(self.running.items(), key=lambda kv: kv[1].get("started", 0))
            entry["memoryStop"] = {"at": iso(now()), "availableBytes": available, "floorBytes": self.runner["memory_floor"],
                                   "running": len(self.running)}
            for step in entry["steps"]:
                step.urgent = True
                step.cancelled = True
        print(f"{job_id}: stopped for the machine's memory: {fmt_bytes(available)} available, under the "
              f"{fmt_bytes(self.runner['memory_floor'])} floor; the newest of {len(self.running)} running job(s)", flush=True)
        return job_id

    def memory_stopped(self, job_id, result, stop):
        """The first time, the job is cancelled and runs again when there is room. The second time it is a result,
        out-of-memory, for its submitter to regroup: the machine cannot hold it beside the rest as it was asked."""
        try:  # the count goes on across runners: the last result of a job stopped this way says how often it was
            before = json.loads((self.state / "results" / job_id / "result.json").read_text())
        except (OSError, ValueError):
            before = {}
        n = ((before.get("memoryStop") or {}).get("count", 0) if before.get("status") == "cancelled" else 0) + 1
        stop = dict(stop, count=n)
        result["memoryStop"] = stop
        why = (f"the runner stopped it because the machine had {fmt_bytes(stop['availableBytes'])} available, under its "
               f"{fmt_bytes(stop['floorBytes'])} floor, with {stop['running']} job(s) running; not at the job's own limit")
        if n == 1:
            result["status"] = "cancelled"
            result["attention"].append(f"{why}. It runs again when there is room")
        else:
            result["status"] = "out-of-memory"
            result["attention"].append(f"{why}, {n} times now. Regroup: resubmit it with a higher --memory "
                                       f"estimate (so fewer jobs run beside it), run fewer workers, or split it")

    def start(self, job, path, source, job_plan, memory, disk_look=None, *, early=False, probes=None):
        job_id = job["id"]
        resources = assembly_capacity.demand(job_plan["cpus"], memory, download=download_at_start(job), spool=job_spool(job))
        if early:
            resources["earlySetup"] = True  # late download admission consults the claim
        # Fits, claiming and insertion share the runner lock. This is the same
        # set that passed the slot gate, even when a worker is about to finish.
        assignment = worker_slots.assignment(self.instance, self.sequence + 1,
                                             (e["assignment"]["sequence"] for e in self.running.values()), early)
        capacity = runner_capacity.observation(self.running, self.runner["memory_floor"], probes) if probes else None
        if not self.claim(job_id, resources, assignment=assignment):
            return False
        self.sequence += 1
        self.moment(job_id, "admitted", source=source)
        entry = {"plan": job_plan, "cpus": job_plan["cpus"], "memory": memory, "steps": [], "job": job,
                 "started": time.monotonic(), "earlySetup": early, "assignment": assignment,
                 # Its reservation for the free-disk floor, and whether the floor would have held it back (report mode).
                 "disk": {"reservation": job_plan.get("diskReservation", 0), "wouldDefer": bool(disk_look and disk_look["held"]),
                          "freeAtStart": disk_look["freeBytes"] if disk_look else None}}
        if capacity:
            entry["capacity"] = capacity
        self.running[job_id] = entry
        thread = threading.Thread(target=self.execute, args=(job, path, source, job_plan, entry), daemon=True)
        entry["thread"] = thread
        self.threads = [t for t in self.threads if t.is_alive()] + [thread]
        thread.start()
        return True

    def execute(self, job, path, source, job_plan, entry):
        """Run a job, and never leave it claimed and counted as running: whatever the run of it raises outside the
        steps' own guard (a full disk while its result is written, a field of its file nobody foresaw), the job is
        released, its room is given back, and the runner says what was raised. It is not taken again by this
        runner; the next one runs it again, which is right for a full disk and loud for a fault of the pipeline's."""
        try:
            self._execute(job, path, source, job_plan, entry)
        except Exception as e:  # noqa: BLE001
            job_id = job["id"]
            failure = attempts.diagnostic(e, entry.get("stage", "initializing attempt"), CODE)
            if attempt := entry.get("attempt"):
                try:
                    attempt.save(pipelineError=failure)
                except OSError:
                    pass  # The attempt's store itself may be the failing operation.
            print(f"{job_id}: NOT FINISHED: the pipeline failed at {failure['stage']} ({failure['exception']}); "
                  f"it is released, and this runner leaves it for the next", flush=True)
            with self.lock:
                self.running.pop(job_id, None)
                self.broken.add(job_id)
            if entry.get("diskPeak") is not None:   # its thread would sample the folders for as long as the runner lives
                entry["diskPeak"].stop()
            self.release(job_id)
        finally:
            self.worker_done.set()

    def _execute(self, job, path, source, job_plan, entry):
        job_id = job["id"]
        started = now()
        capture = originals()
        capturing = bool(capture and capture.available(ROOT))
        # The attempt has its number, its record and its folders before it writes anything, whether or not the
        # archive answers: its number is the archive's when that can be asked, else its own record's. A run
        # directory of before attempts had their own (STATE/runs/ID) is left as it is, for `recover` and `prune`.
        floor = max(attempts.next_number(self.state, job_id), legacy_attempt(self.state, job_id) + 1)
        number = capture.begin(ROOT, self.state, job_id, floor) if capturing else None
        attempt = attempts.begin(self.state, job_id, source, self.runner["machine_name"], at_least=number or floor)
        needed, fields = format_needed(job)
        preparation = readiness_features(job, source=source)
        roles = {"source": source, "requiredLevel": max([needed, *preparation.values()]),
                 "capabilities": sorted(set(fields) | set(preparation) | set(requested_readers(job))),
                 "preparation": {"state": "started"}, "interpretation": {"state": "not reached"}}
        if code := getattr(self, "code", None):
            roles["preparation"]["code"] = {k: code.get(k) for k in ("commit", "digest", "formatLevel")}
        attempt.save(spec=job, path=path, runnerRoles=roles, runnerSince=self.since)    # times here are whole seconds, and since isn't
        entry["attempt"] = attempt
        router = storage.Router.from_runner(self.runner)
        if router:
            router.reconcile_leases(lambda aid: attempts.find(self.state, aid))
            allocated = router.allocate("work", job_id, job["title"], job.get("case"), allocation=attempt.id,
                                        reserved=job_plan.get("diskReservation", 0), inodes=self.runner["disk_job_inodes"])
            lease = router.lease(attempt.id, job_id, attempt.id)
            attempt.save(storage={**allocated, "access": storage.ORDINARY})
            entry["storageLease"] = lease
            (attempt.bulk / "tmp").mkdir()
            (attempt.run_dir / "logs").mkdir(parents=True)
            entry["alone"] = attempt.bulk
        run_dir, work = attempt.run_dir, attempt.work_dir
        # What the job's folders hold, sampled on a thread of its own from here to the job's end: the peak a
        # reservation is compared with afterwards, and what admission subtracts from the reservation meanwhile.
        peak, measured = None, entry.setdefault("disk", {"reservation": job_plan.get("diskReservation", 0), "wouldDefer": False, "freeAtStart": None})
        if self.runner["disk_mode"] != "off":
            if measured.get("freeAtStart") is None:
                measured["freeAtStart"] = disk_free(self.runner)
            peak = entry["diskPeak"] = disk.Peak(lambda: job_disk_folders(self.runner, job, attempt.folder) + ([attempt.bulk] if router else []),
                                                 self.runner["disk_sample_seconds"], by_device=bool(router)).start()
        clock = time.monotonic()
        result = {
            "$schema": "../../schema/result.schema.json",
            "schema": RESULT_SCHEMA_V2 if is_v2(job) else RESULT_SCHEMA,
            "id": job_id,
            "title": job.get("title"),
            "status": None,
            "summary": None,
            "attention": [],
            "job": {"path": path, "sha256": sha256(json.dumps(job, sort_keys=True).encode()), "spec": job},
            "sourceCommit": source,
            "runnerRoles": roles,
            "startedAt": iso(started),
            "finishedAt": None,
            "wallSeconds": None,
            "runner": {"backend": self.runner["backend"], "isolation": self.isolation, "host": self.runner["machine_name"],
                       "pid": os.getpid(), "workers": self.runner["workers"], "cpus": self.runner["cpus"],
                       "memoryBudgetBytes": self.runner["memory"], "maxTimeoutSeconds": self.runner["max_timeout"],
                       "stallWindowSeconds": self.runner["stall_window"],
                       **({"assignment": entry["assignment"]} if "assignment" in entry else {}),
                       **({"capacity": entry["capacity"]} if "capacity" in entry else {}),
                       **({"code": {k: self.code[k] for k in ("digest", "commit", "formatLevel")}} if getattr(self, "code", None) else {})},
            "limits": {"cpus": job_plan["cpus"], "memoryLimitBytes": job_plan["memoryLimit"],
                       "timeoutSeconds": job_plan["timeout"]},
            "estimate": {"cpus": job_plan["cpus"], "memoryBytes": job_plan["memoryEstimate"],
                         "durationSeconds": job_plan["durationEstimate"],
                         "notes": (job.get("resources") or {}).get("notes")},
            "usage": None,
            "environment": environment(self.runner["machine_name"], workload_of(job)),
            "steps": [],
            "outputs": [],
            "collected": None,
            "attempt": {"id": attempt.id, "number": attempt.number, "folder": str(attempt.folder),
                        "previous": [a.id for a in attempts.of(self.state, job_id) if a.id != attempt.id]},
        }
        try:
            entry["stage"] = "prepare source"
            self.prepare(job, source, work, result, entry)
            roles["preparation"]["state"] = "completed" if result["status"] is None else "stopped"
            if result.get("readiness"):
                roles["preparation"]["inputs"] = [{k: r.get(k) for k in ("key", "bundleDigest", "resolvedBy")}
                                                  for r in result["readiness"]]
            attempt.save(runnerRoles=roles)
            # The export, the links, and what the workload built for the job: a scope of its own (lifecycle.timing).
            result["preparationSeconds"] = round(time.monotonic() - clock, 1)
            if result["status"] is None:
                entry["stage"] = "execute steps"
                self.run_steps(job, work, run_dir, result, entry)
                entry["stage"] = "collect outputs"
                self.collect_outputs(job, work, source, run_dir, result)
        except Exception as e:  # anything the pipeline itself got wrong is an error, never a verdict
            stage = entry["stage"]
            failure = attempts.diagnostic(e, stage, CODE)
            if roles["preparation"]["state"] == "started":
                roles["preparation"]["state"] = "failed"
            if roles["interpretation"]["state"] == "started":
                roles["interpretation"]["state"] = "failed"
            result["status"] = self.raised(e)[0]
            result["pipelineError"] = {**failure, "record": "pipeline-error.json", "attempt": attempt.id}
            write_json(run_dir / "pipeline-error.json", result["pipelineError"])
            result["attention"].append(f"the pipeline stopped at {stage} ({failure['exception']}). See pipeline-error.json")
        attempt.save(runnerRoles=roles, **({"pipelineError": result["pipelineError"]} if result.get("pipelineError") else {}))
        entry["stage"] = "finish attempt"
        if entry.get("memoryStop"):
            self.memory_stopped(job_id, result, entry["memoryStop"])
        finished = now()
        result["finishedAt"] = iso(finished)
        result["wallSeconds"] = round((finished - started).total_seconds(), 1)
        self.finish(job, result, job_plan)
        # Sealed whole, before anything below cuts a log or removes the work directory; the result names what was.
        errors = []
        sealed = capture.sealed_run(ROOT, self.state, job, attempt.number, source, run_dir, work, result,
                                    attempt_id=attempt.id, errors=errors) if capturing else None
        if sealed:
            result["originals"] = sealed
            attempt.captured("sealed", sealed["occurrences"], number=sealed["attempt"])
        elif capturing:  # kept, and said: `recover` seals it when the archive answers again
            attempt.captured("failed", error=errors[-1] if errors else "see capture.log")
        else:
            attempt.captured("off")
        # The attempt's run folder keeps the whole logs on this machine; the result gets them whole if short, else cut.
        out = self.state / "results" / job_id
        if out.exists():
            shutil.rmtree(out)
        out.mkdir(parents=True)
        if result.get("pipelineError"):
            shutil.copy2(run_dir / "pipeline-error.json", out / "pipeline-error.json")
        for s in result["steps"]:
            if s.get("log"):
                s["log"].update(keep_log(run_dir / s["log"]["path"], out / s["log"]["path"], self.runner["log_max_bytes"],
                                            self.runner["machine_name"]))
        if (run_dir / "outputs").exists():
            shutil.copytree(run_dir / "outputs", out / "outputs")
        if (run_dir / "changes.diff").exists():
            shutil.copy2(run_dir / "changes.diff", out / "changes.diff")
        # A work directory goes when the job ends only by a rule that makes it nobody's last copy: a passed job's
        # is not an original, and another's goes with `keep_workdirs = "never"` once what it held beyond the commit
        # is sealed (or nothing captures here). Any other stays in the attempt's folder, for `prune`.
        keep = self.runner["keep_workdirs"]
        seen = peak.stop() if peak is not None else None    # the last sample: what the folders hold at the job's end, before any release
        if not work.exists():
            pass
        elif router:
            # Producer review and collection decide when this export can move to recycle.
            review = storage_review.handoff(router, attempt, job, capture, ROOT) if capture else {"state": "capture inventory unavailable"}
            result["storage"] = {"allocation": attempt.id, "generation": allocated["generation"], "access": storage.ORDINARY,
                                 "review": review}
        elif result["status"] == "passed" and keep != "always":
            attempt.release("work", "the job passed, and a passed job's work directory is not an original")
        elif keep == "never" and (not capturing or (sealed and "workdir" in sealed["occurrences"])):
            attempt.release("work", "keep_workdirs is never" + (", and what it held beyond the commit is sealed" if sealed else
                                                                ", and nothing captures originals here"))
        else:
            result["workdir"] = str(work)
        if seen is not None:
            # Beside the reservation it was admitted with: what it took at its peak and at its end, and what its
            # attempt's folder still holds on this machine now that the work directory was released or kept.
            result["disk"] = {"reservationBytes": measured["reservation"], "freeAtStartBytes": measured.get("freeAtStart"),
                              "peakBytes": seen["peakBytes"], "endBytes": seen["endBytes"], "retainedBytes": disk.used(attempt.folder, *([attempt.bulk] if router else [])),
                              "samples": seen["samples"], "sampleSeconds": seen["seconds"], "wouldDefer": bool(measured.get("wouldDefer")),
                              "covers": ["attempt"] + (["readiness-store"] if workload_name(job) == "resolution" else [])}
            if "devices" in seen:
                result["disk"]["devices"] = seen["devices"]
        if router:
            with router.writer() as db:
                db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", ("collect/" + attempt.id, str(disk.used(out))))
                router.event(db, "reserve collection", attempt.id)
        write_json(out / "result.json", result)
        shutil.copy2(out / "result.json", attempt.folder / "result.json")  # the attempt's own, whatever is staged next
        attempt.finished(result["status"])
        if router:
            router.finish(lease)
            for reader in entry.get("inputLeases", []):
                router.finish(reader)
        if capturing:
            capture.sealed_result(ROOT, self.state, job, attempt.number, source, out / "result.json")
        with self.lock:
            self.running.pop(job_id, None)
            self.finished.append(job_id)
            self.ended.append(attempt.id)
            if self.scan:
                self.scan.statuses.found[job_id] = result["status"]
            if job == self.release_job:
                self.release_passed = result["status"] == "passed"
        self.release(job_id)
        print(f"{job_id}: {result['summary']}", flush=True)

        # Outside the scheduler lock and after releasing claims and input leases.
        if os.environ.get("ITL_EVENT_CLI") and not os.environ.get("ITL_EVENT_INVOCATION"):
            try:
                import attempt_observer
                import job_events
                attempt_observer.finished(attempt, job_events.destination(ROOT))
            except Exception:
                print("ITL runner history gap", file=sys.stderr)

    def raised(self, e) -> tuple[str, str]:
        """What a job is when the pipeline failed around its preparation or its steps: an error, unless the runner
        was being stopped. Then whatever was raised is the stop's doing as far as anyone can tell (an export or a
        build of its own cut short), the job was not finished, and it is cancelled so that it runs again. Recorded
        as an error it would never run again, and everything that needs it would be blocked."""
        if self.stopping:
            return "cancelled", f"{STOPPED} while the pipeline prepared or ran the job ({type(e).__name__}: {e}): it runs again"
        return "error", f"the pipeline failed: {type(e).__name__}: {e}"

    def prepare(self, job, source, work, result, entry):
        work.mkdir(parents=True)  # the attempt's own: nothing was here
        entry["attempt"].save(prepared=True)
        if conflicted(source):
            # jj writes a conflicted commit to git as its conflict layout: the README and a whole-tree copy of the
            # base and of each side. A job exported from one ran on that, three or four trees at once (VF-060).
            result["status"] = "error"
            result["attention"].append(f"its source revision {source[:12]} is a conflicted jj commit, so its tree is jj's "
                                       f"conflict layout, not the sources: resolve the conflict and submit the job again")
            return
        if workload_name(job) == "release_rehearsal":
            # Start with an empty output tree. No submitted code or links enter the host step.
            entry["rehearsal"] = self.launch_rehearsal(job, source, work, entry["attempt"])
            return
        unpack(source, work)
        if job.get("resultInputs"):
            import result_inputs
            entry["stage"] = "prepare collected result inputs"
            result_inputs.export(ROOT, source, work, job["resultInputs"])
            # A later preparation step can still fail. Only this point
            # confirms that every pinned result reached the private export.
            result["runnerRoles"]["preparation"]["resultInputsExported"] = True
        for link in self.runner["link"]:
            src, dst = ROOT / link, work / link
            if src.exists() and not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.symlink_to(src)
        adapter = workload_of(job)
        missing = step_tools.missing(job, entry, adapter, sandbox)
        if missing:
            result["status"] = "error"
            result["attention"].append("missing on this machine: " + ", ".join(missing))
            return
        entry["stage"] = "prepare readiness"
        if not self.lay_readiness(job, result, entry):
            return
        entry["stage"] = "prepare workload"
        adapter.prepare(self.services_for(job, work, result, entry), job, source, work, result)

    def lay_readiness(self, job, result, entry) -> bool:
        """For each readiness prerequisite: the bundle is read in full against its receipt (one that changed since
        is handed to nobody), and laid over the operation's base as a view of this attempt's own, which the steps
        find by the variable the operation names. Whether every one could be laid."""
        router = storage.Router.from_runner(self.runner)
        store = readiness.Store(self.runner["readiness_dir"], router)
        result["readinessStore"] = str(store.root)
        laid = []
        for need in job.get("needs") or []:
            if "readiness" not in need:
                continue
            key = need["readiness"]
            if router and (not store.receipt(key) or not store.bundle(key).is_dir()):
                store.restore_ready(key, ROOT)
            wrong = store.verify(key)
            if wrong:
                result["status"] = "error"
                result["attention"].append(f"readiness {key[:12]} could not be handed over: {wrong[0]}")
                return False
            receipt = store.receipt(key)
            if receipt.get("storageRef"):
                if not router or receipt["storageRef"]["access"] != storage.ORDINARY:
                    raise storage.Held("no accessible input")
                entry.setdefault("inputLeases", []).append(router.lease(key, job["id"], entry["attempt"].id))
                entry.setdefault("viewAliases", []).extend(storage.mount_views(readiness.reads_of(receipt["operation"])))
            moved = readiness.drift(receipt)
            if moved:
                result["status"] = "error"
                result["attention"].append(f"readiness {key[:12]} could not be handed over: {moved}; resolve it again")
                return False
            operation, bundle = receipt["operation"], store.bundle(key)
            if router:
                router.declared_read(operation["base"]["path"], storage.ORDINARY)
                for read in readiness.reads_of(operation):
                    router.declared_read(read["path"], storage.ORDINARY, digest=read.get("sha256"))
            try:      # what the task reads beside its base, against the digests the operation names, as the resolution read it
                reads = readiness.check_reads(operation)
            except readiness.Withheld as e:
                result["status"] = "error"
                result["attention"].append(f"readiness {key[:12]} could not be handed over: {e.why}")
                return False
            view = entry["attempt"].bulk / "readiness" / key[:16]
            fetched = {f["path"]: bundle / f["path"] for f in receipt["bundle"]["files"]}
            readiness.overlay(Path(operation["base"]["path"]).expanduser(), readiness.left_out(operation), fetched, view,
                              walk=(operation.get("view") or {}).get("walk") or [])
            laid.append({"key": key, "view": str(view), "env": (operation.get("view") or {}).get("env", "ITL_READINESS_VIEW"),
                         "tools": readiness.equip(view, operation, fetched),
                         "bundleDigest": receipt["bundle"]["digest"], "receiptAt": receipt.get("at"), "level": receipt.get("level"),
                         "reads": reads,
                         "resolvedBy": receipt.get("resolvedBy"),
                         **({"downloadWaitSeconds": receipt["fetch"]["downloadWaitSeconds"]} if "downloadWaitSeconds" in (receipt.get("fetch") or {}) else {})})
            if operation["describes"].get("revisionInputs"):
                tree = next((row.get("tree") for row in receipt["offline"]["outputs"] if row.get("tree")), None)
                if not tree or not tree.get("kept"):
                    raise storage.Held("resolution did not retain the rebuilt inputs")
                path = storage.host_path(tree["kept"])
                if router:
                    router.declared_read(tree["kept"], storage.ORDINARY, digest=tree["sha256"])
                if readiness.read_digest(path)[0] != tree["sha256"]:
                    raise storage.Held("rebuilt tree differs from the offline receipt")
                entry.setdefault("readonly", []).append(str(path))
                laid[-1]["tools"].update(ITL_REBUILT_TREE=str(path), ITL_REBUILT_DIGEST=tree["sha256"])
            retained_tree = next((row.get("tree") for row in (receipt.get("offline") or {}).get("outputs") or []
                                  if isinstance(row, dict) and row.get("path") == "artifacts" and isinstance(row.get("tree"), dict) and row["tree"].get("kept")), None)
            if retained_tree:
                retained_path = storage.host_path(retained_tree["kept"])
                if retained_path.is_dir():
                    if router:
                        router.declared_read(retained_tree["kept"], storage.ORDINARY, digest=retained_tree["sha256"])
                    if readiness.read_digest(retained_path)[0] != retained_tree["sha256"]:
                        raise storage.Held("retained artifacts tree differs from the offline receipt")
                    entry.setdefault("readonly", []).append(str(retained_path))
                    laid[-1]["tools"].update(ITL_RETAINED_JARS=str(retained_path), ITL_RETAINED_JARS_DIGEST=retained_tree["sha256"])
            at = readiness.door_of(operation)
            if at:
                # The operation's task was proved behind a door, closed: this job's steps get the same one, at the
                # same address, answering from the view and the bundle's verified files and from nowhere else.
                config = view.parent / f"{key[:16]}.door.json"
                under = (operation.get("layout") or {}).get("maven", "m2").strip("/")
                config.write_text(json.dumps(readiness.door_config(view, operation, bundle / under)) + "\n")
                doors = entry.setdefault("doors", [])
                if doors and doors[0]["port"] != at["port"]:
                    result["status"] = "error"
                    result["attention"].append(f"readiness {key[:12]} has its door on port {at['port']}, and another this job needs has it on "
                                               f"{doors[0]['port']}: a step has one door")
                    return False
                doors.append({"port": at["port"], "config": str(config), "operation": operation})
                laid[-1]["door"] = {"address": at["url"], "tools": at["tools"], "state": "closed"}
            # What a step with no network may read and not write: the prepared inputs, the bundle laid over them, and
            # the tools the operation declares its task reads. Such a job's steps see nothing else under the home.
            entry.setdefault("readonly", []).extend([str(Path(operation["base"]["path"]).expanduser()), str(bundle),
                                                     *(str(Path(r["path"]).expanduser()) for r in readiness.reads_of(operation))])
            entry["alone"] = entry["attempt"].bulk
        if laid:
            result["readiness"] = laid
        return True

    def step_env(self, job, result, work):
        limit_mb = result["limits"]["memoryLimitBytes"] // (1024 * 1024)
        env = dict(os.environ)
        env["PATH"] = sandbox.runner_path()
        workload_of(job).step_env(self.services_for(job, work), job, result, work, env)   # what the job's kind of work needs in every step
        env.update({"VERIFY_JOB_ID": job["id"], "VERIFY_CPUS": f"{result['limits']['cpus']:g}",
                    "VERIFY_MEMORY_LIMIT_MB": str(limit_mb), "VERIFY_WORKDIR": str(work),
                    "VERIFY_SOURCE_COMMIT": result["sourceCommit"],
                    "VERIFY_ATTEMPT_ID": (result.get("attempt") or {}).get("id", ""),
                    # The repository the runner works for, outside the export: a step that asks the queue reads
                    # it there.
                    "VERIFY_RUNNER_ROOT": str(ROOT)})
        # The export is a plain tree inside this repository's own (under .state/work): git run in a job must not take
        # this repository for the job's. Inside it, `git apply` takes a git-format patch's paths from its top level
        # and skips every file, exiting 0, so an example's patch went unapplied in every job of build.py at a commit
        # before its own guard.
        env["GIT_CEILING_DIRECTORIES"] = str(Path(work).resolve().parent)
        for laid in result.get("readiness") or []:   # where each prepared bundle is, as its operation names it
            env[laid["env"]] = laid["view"]
            env["ITL_READINESS_VIEW"] = laid["view"]
            env["ITL_READINESS_KEY"] = laid["key"]   # which operation's bundle this is: a step can hold what it reads to what that operation describes
            env.update(laid.get("tools") or {})   # the view's Maven-layout folder, and the init script for a Gradle build
        env.update({k: str(v) for k, v in job_env(job).items()})
        return env

    def run_steps(self, job, work, run_dir, result, entry):
        env = self.step_env(job, result, work)
        if entry.get("storageLease"):
            env["TMPDIR"] = str(entry["attempt"].bulk / "tmp")
        env["VERIFY_SOURCE_TREE"] = git("rev-parse", result["sourceCommit"] + "^{tree}").stdout.strip()
        failed = False
        for i, spec in enumerate(job["steps"], 1):
            entry["stage"] = f"execute step {i}"
            name = spec.get("name") or f"step {i}"
            log = run_dir / "logs" / f"{i}-{slug(name, 30)}.log"
            if (failed and job.get("stopOnFailure", True)) or self.stopping or entry.get("memoryStop"):
                why = ("the runner stopped the job for the machine's memory" if entry.get("memoryStop") else
                       "an earlier step failed" if failed and job.get("stopOnFailure", True) else STOPPED)
                result["steps"].append({"index": i, "name": name, "run": spec["run"], "cwd": spec.get("cwd", "."),
                                        "status": "skipped", "why": why})
                continue
            timeout = step_timeout(result["limits"]["timeoutSeconds"], spec)
            network, offline = step_network(job, spec), None
            if network == "none":
                # Shown, not assumed: the probe runs in the sandbox the step gets, and the result keeps what it saw.
                offline = sandbox.probe()
                if not offline["enforced"]:
                    # The runner's inability, not the job's failure, so an error. A runner that knows it cannot
                    # enforce this does not start such a job at all (plan): this is the sandbox failing since.
                    raise RuntimeError(f"step {i} ({name}) is to run with no network, and that cannot be enforced "
                                       f"here ({offline.get('why')}): it was not run")
            box, step_env = None, env
            run = spec["run"]
            cwd = work / spec.get("cwd", ".")
            service = entry.get("storageLease") and storage_service_step(job, spec)
            if workload_name(job) == "release_rehearsal":
                run, step_env = entry["rehearsal"]
                service, cwd = True, CODE
            elif service:
                # A producer is the runner's installed service, never code supplied in the job's export.
                # Do not give a submitted environment (including Python or shell startup hooks) this authority.
                _, script, *arguments = shlex.split(run)
                for argument in arguments:
                    if argument.startswith("verification/") and not (work / argument).resolve().is_relative_to(work.resolve()):
                        raise ValueError("producer input or output leaves the job export")
                run = shlex.join([sys.executable, "-I", str(CODE / script), *arguments])
                step_env = {**os.environ, **{k: v for k, v in env.items() if k.startswith("VERIFY_") and k not in job_env(job)},
                            "VERIFY_REPO": str(work), "ITL_STORAGE_VOLUME": str(Path(self.runner["data_root"]).expanduser()),
                            "ITL_STORAGE_JOURNAL": str(Path(self.runner["storage_journal"]).expanduser()),
                            "ITL_STORAGE_ACCESS": storage.ORDINARY,
                            "VERIFY_JOB_ID": job["id"], "VERIFY_SOURCE_COMMIT": result["sourceCommit"],
                            "VERIFY_ATTEMPT_ID": entry["attempt"].id, "TMPDIR": str(entry["attempt"].bulk / "tmp")}
                workload_of(job).step_env(self.services_for(job, work), job, result, work, step_env)

            if entry.get("alone") and not service and (network == "none" or entry.get("storageLease")):
                # A job on prepared inputs (it needs a readiness): an empty home and /tmp of this step's own, its work
                # to write in, and the view, the base, the bundle and the declared tools to read (jobs/sandbox.py).
                # The runner's own wrapper runs inside it, and writes the step's counters beside its log.
                doors = entry.get("doors") or []
                box, tmp = sandbox.alone(entry["alone"] / "box" / str(i), [work, log.parent],
                                         [self.wrapper, entry["alone"] / "readiness", *entry.get("readonly", []), *([readiness.HERE] if doors else [])],
                                         hidden=[Path(self.runner[k]).expanduser() for k in ("data_root", "storage_journal")] if self.runner.get("data_root") else [],
                                         network_isolated=network == "none", empty_effective_home=not result.get("readiness"))
                if not box:
                    raise RuntimeError("the job cannot enter its assigned filesystem view")
                if aliases := entry.get("viewAliases"):
                    box = box[:-1] + [v for _, src, dst in aliases for v in ("--ro-bind", src, dst)] + ["--"]
                step_env = {**sandbox.clean(env, Path("/tmp")), **{k: str(v) for k, v in job_env(job).items()}}   # what the job itself sets stays
                sandbox.search_tool(box, step_env)
                if tools := entry.get("stepTools"):
                    tools.install(box, step_env, job_env(job))
                if offline is not None:
                    offline["alone"] = {"home": "empty, of this step", "tmp": "empty, of this step"}
                if doors:
                    # A closed door beside the step, in its own namespace, and in its home what points the tools at it.
                    for at in doors:
                        readiness.furnish(entry["alone"] / "box" / str(i) / "home", at["operation"])
                    box, names, probed = readiness.own_names(box, entry["alone"] / "box" / f"{i}-names", [at["operation"] for at in doors])
                    box = box + readiness.door_enter(doors[0]["port"], *names, *(x for at in doors for x in ("--closed", at["config"])))

                    def behind(cmd, box=box, step_env=step_env):
                        try:
                            subprocess.run([*box, *cmd], cwd=work, env=step_env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
                        except (OSError, subprocess.TimeoutExpired):
                            pass
                    # Shown, as the offline condition is: a probe in the step's own sandbox asks the door what it is.
                    if offline is None:
                        raise RuntimeError("a consumer using a prepared repository door requires network isolation")
                    offline["door"] = readiness.door_seen(behind, f"http://127.0.0.1:{doors[0]['port']}/", tmp, "closed", probed)
                    if not offline["door"]["enforced"]:
                        raise RuntimeError(f"step {i} ({name}) is to run behind a closed door, and the door could not be shown to be the one "
                                           f"thing that answers there ({json.dumps(offline['door']['probe'])[:300]}): it was not run")
            elif network == "none":
                box = sandbox.prefix(binds=[("ro", path, path) for path in entry.get("readonly", [])])
            step = Step(f"vjob-{scope_id(job['id'])}-{i}", self.isolation, result["limits"]["cpus"],
                        result["limits"]["memoryLimitBytes"], self.runner["stall_window"], self.runner["max_timeout"],
                        self.runner["job_oom_score_adj"], prefix=box)
            entry["steps"].append(step)
            if entry.get("memoryStop"):  # stopped between the check above and now
                step.urgent = step.cancelled = True
            # The process writes diagnostics in its own writable work tree, including behind a closed door.
            # After its children stop, keep that directory with this attempt's private logs.
            diagnostics = work / (".test-evidence-" + uuid.uuid4().hex)
            step_env["ITL_TEST_RUNS"] = str(diagnostics)
            promise = (spec.get("promises") or {}).get("tests")
            since = None
            if promise and evidence.by_reports(promise):
                # Reports written since the step began, and no older: an earlier step's, or ones committed with the
                # source, are not tests this step ran.
                since = dt.datetime.fromisoformat(result["startedAt"]).timestamp() if promise.get("aggregate") else evidence.started(log)
            outcome = step.run(run, cwd, step_env, log, log.with_suffix(".stats"),
                               self.wrapper, timeout)
            if diagnostics.exists():
                if diagnostics.is_symlink() or not diagnostics.is_dir() or any(
                        p.is_symlink() or not (p.is_dir() or p.is_file()) for p in diagnostics.rglob("*")):
                    raise ValueError("test diagnostics must be regular files in the step's private directory")
                shutil.move(str(diagnostics), log.parent / f"{i}-test-evidence")
            if entry.get("alone") and not service and (network == "none" or entry.get("storageLease")):
                shutil.rmtree(entry["alone"] / "box" / str(i), ignore_errors=True)   # the step's home and /tmp: nothing of them is a result
            entry["stage"] = f"interpret step {i}"
            roles = result.get("runnerRoles")
            if roles:
                first = roles["interpretation"]["state"] == "not reached"
                roles["interpretation"] = {"state": "started"}
                if code := roles["preparation"].get("code"):
                    roles["interpretation"]["code"] = code
                if first:
                    entry["attempt"].save(runnerRoles=roles)
            record = self.step_record(spec, i, outcome, log, workload_of(job))
            expected = spec.get("expectExit", 0)
            expected = expected if isinstance(expected, list) else [expected]
            record["expectExit"] = expected
            if outcome["cancelled"]:
                record["status"] = "cancelled"
            elif outcome["timedOut"]:
                record["status"] = "timeout"
            elif outcome["exitCode"] in expected:
                record["status"] = "passed"
            elif outcome["oomKills"]:
                record["status"] = "out-of-memory"
            else:
                record["status"] = "failed"
            if is_v2(job):
                record["phase"] = spec.get("phase") or "other"
                record["network"] = offline or {"mode": network, "enforced": False,
                                                **({"why": "the host's network, as the runner's machine gives it"} if network == "host" else {})}
            if promise is not None and record["status"] in ("passed", "failed"):
                # The exit code went as expected; what the step promised besides is read from its reports or its log.
                tests = evidence.tests(promise, work, log, since=since)
                record["evidence"] = [tests]
                if tests["unmet"]:
                    record["status"] = "failed"
                    record["unmet"] = tests["unmet"]
            result["steps"].append(record)
            if roles:
                roles["interpretation"]["state"] = "completed"
            failed = failed or record["status"] != "passed"

    def step_record(self, spec, index, outcome, log, adapter):
        signals, counts, lines = adapter.scan(log)
        return {"index": index, "name": spec.get("name") or f"step {index}", "run": spec["run"],
                "cwd": spec.get("cwd", "."), "status": None, **outcome,
                "log": {"path": f"logs/{log.name}", "lines": lines}, "signalCounts": counts, "signals": signals,
                "tail": tail(log)}

    def collect_outputs(self, job, work, source, run_dir, result):
        """The files the job produced or changed among its declared outputs, kept with a diff against the commit,
        and what became of each declared output: `declared` says for every one whether it is there and changed
        (added, modified), there as the commit has it (unchanged), deleted, or missing, and for a missing one
        whether the steps got as far as could have made it."""
        diffs, declared = [], []
        # A job that ran every step to its exit and has no such file is missing it; one that was stopped, or
        # skipped a step, never got to where it would have been written.
        reached = not any(s["status"] in ("skipped", "cancelled", "timeout", "out-of-memory") for s in result["steps"])
        # With what its workload knows it may write beside what it declared, where that is there (a resolution's long
        # lists of entries): kept like a declared output, and never a missing one.
        wrote = getattr(workload_of(job), "also_wrote", lambda job, work: [])(job, work)
        for output in job_outputs(job) + [o for o in wrote if o["path"] not in {d["path"] for d in job_outputs(job)}]:
            spec = output["path"]
            base = work / spec
            files = [base] if base.is_file() else sorted(p for p in base.rglob("*") if p.is_file()) if base.is_dir() else []
            committed = set(git("ls-tree", "-r", "--name-only", source, "--", spec).stdout.split())
            changes = {"added": 0, "modified": 0, "deleted": 0, "unchanged": 0}
            for f in files:
                rel = f.relative_to(work).as_posix()
                committed.discard(rel)
                new, old = f.read_bytes(), show(source, rel)
                if new == old:
                    changes["unchanged"] += 1
                    continue
                dest = run_dir / "outputs" / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(new)
                result["outputs"].append({"path": rel, "change": "added" if old is None else "modified",
                                          "bytes": len(new), "sha256": sha256(new),
                                          "sourceSha256": sha256(old) if old is not None else None})
                changes["added" if old is None else "modified"] += 1
                diffs.append(text_diff(rel, old, new))
            for rel in sorted(committed):
                if not (work / rel).exists():
                    result["outputs"].append({"path": rel, "change": "deleted", "bytes": 0, "sha256": None,
                                              "sourceSha256": sha256(show(source, rel) or b"")})
                    changes["deleted"] += 1
            if not files and not committed and not changes["deleted"]:
                # Nothing there, and nothing committed there: a folder a step made and wrote nothing into is not an output.
                state = "missing" if reached else "never-reached"
                result["attention"].append(f"declared output {spec} was not produced" + (": the folder is there and holds no file" if base.is_dir() else ""))
            else:
                state = next((k for k in ("added", "modified", "deleted") if changes[k]), "unchanged")
                if sum(1 for k in ("added", "modified", "deleted") if changes[k]) > 1:
                    state = "changed"
            declared.append({**output, "state": state, "files": {k: n for k, n in changes.items() if n},
                             "producer": (result.get("attempt") or {}).get("id")})
        if declared:
            result["declared"] = declared
        if diffs:
            (run_dir / "changes.diff").write_text("".join(diffs))
            result["changesDiff"] = "changes.diff"

    def finish(self, job, result, job_plan):
        try:    # the job's moments before this attempt began, by the clocks of the commands that had them
            waited = job_times.block(job_times.by_job(times_file(self.state)).get(job["id"]), result.get("startedAt"))
        except Exception:  # noqa: BLE001
            waited = None
        self.finish_result(job, result, job_plan, queue=waited)

    @staticmethod
    def finish_result(job, result, job_plan, *, queue=None):
        """Derive usage, warnings and outcome from explicit inputs, including any queue observation."""
        adapter = workload_of(job)
        steps = [s for s in result["steps"] if s.get("index", 0) > 0]
        if result["status"] is None:
            statuses = [s["status"] for s in steps if s["status"] != "skipped"]
            if any(s["status"] == "skipped" and s.get("why") == STOPPED for s in steps):
                # The runner was stopped before the job had run every step: before its first, or between two. What
                # ran is not the job's result (one step that passed is not a passed job, and no step is no error):
                # it is cancelled, and runs again.
                result["status"] = "cancelled"
            else:
                result["status"] = min(statuses or ["error"], key=STATUS_ORDER.index)
        if "declared" not in result and job_outputs(job):   # it never got to its steps: nor to any output
            result["declared"] = [{**o, "state": "never-reached", "files": {}, "producer": None} for o in job_outputs(job)]
        # What it delivered is a question of its own. A job whose every process went as expected and which did
        # not deliver what it declared is not a passed job: `execution` keeps saying what the processes did.
        delivered = lifecycle.fulfillment(job, result)
        if result["status"] == "passed" and delivered["state"] == "unfulfilled":
            result["status"] = "failed"
        measured = [s for s in steps if s.get("wallSeconds") is not None]
        peak = max((s["peakMemoryBytes"] or 0 for s in measured), default=None) if measured else None
        wall = sum(s["wallSeconds"] for s in measured)
        cpu = sum(s["cpuSeconds"] or 0 for s in measured)
        result["usage"] = {"peakMemoryBytes": peak, "wallSeconds": round(wall, 1), "cpuSeconds": round(cpu, 1),
                           "memoryOfEstimate": round(peak / job_plan["memoryEstimate"], 2) if peak else None,
                           "durationOfEstimate": round(wall / job_plan["durationEstimate"], 2) if wall and job_plan["durationEstimate"] else None}
        attention = result["attention"]
        for s in steps:
            where = f"step {s['index']} ({s['name']})"
            threshold = s.get("timeoutSeconds")
            if threshold is None:
                threshold = result.get("limits", {}).get("timeoutSeconds")
            if s["status"] == "failed" and s.get("unmet") and s.get("exitCode") in (s.get("expectExit") or [0]):
                attention.append(f"{where} exited as expected and did not keep what it promised: {'; '.join(s['unmet'])}")
            elif s["status"] == "failed":
                attention.append(f"{where} exited {s['exitCode'] if s['exitCode'] is not None else s['signal']}, expected {', '.join(map(str, s['expectExit']))}")
                attention.extend(f"{where} did not keep its promise: {reason}" for reason in s.get("unmet", []))
            elif s["status"] == "timeout" and s.get("stoppedFor") == "ceiling":
                attention.append(f"{where} was still working at the runner's {fmt_seconds(result['runner'].get('maxTimeoutSeconds') or s['wallSeconds'])} "
                                 f"ceiling and was stopped there, with no verdict")
            elif s["status"] == "timeout" and s.get("stoppedFor") == "stalled":
                attention.append(f"{where} stalled past its {fmt_seconds(threshold)} timeout "
                                 f"(no CPU and no output for {fmt_seconds(result['runner'].get('stallWindowSeconds') or 0)}) and was stopped")
            elif s["status"] == "timeout":
                attention.append(f"{where} hit its {fmt_seconds(result['limits']['timeoutSeconds'])} timeout")
            if s["status"] not in ("timeout", "cancelled") and s.get("overranTimeout"):
                attention.append(f"{where} ran past its {fmt_seconds(threshold)} timeout "
                                 f"while still working and was left to finish, in {fmt_seconds(s['wallSeconds'])}: the estimate is far off")
            elif s["status"] == "out-of-memory" and s.get("oomKills") and not s.get("limitOoms", 1):
                attention.append(f"{where} was killed by the kernel when the machine ran out of memory, under its own "
                                 f"{fmt_bytes(result['limits']['memoryLimitBytes'])} limit: a job goes first. Rerun it when "
                                 f"there is room, or with fewer workers; resubmitting with more memory does not help")
            elif s["status"] == "out-of-memory":
                attention.append(f"{where} was killed at its {fmt_bytes(result['limits']['memoryLimitBytes'])} memory limit")
            counts = s.get("signalCounts", {})
            if (s.get("cpuThrottledSeconds") or 0) > 0.5 * max(s.get("wallSeconds") or 0, 1):
                attention.append(f"{where} was held back by its {result['limits']['cpus']:g}-CPU quota. "
                                 f"The cgroup recorded {fmt_seconds(s['cpuThrottledSeconds'])} of throttling "
                                 f"across CPUs in {fmt_seconds(s['wallSeconds'])} elapsed. Potential time savings are unknown.")
            if s["status"] == "passed" and s.get("oomKills"):
                attention.append(f"{where} passed, but the kernel killed {s['oomKills']} process(es) in it at the memory limit")
            if s["status"] == "passed":
                for key, what in adapter.SUSPICIOUS:
                    if counts.get(key):
                        attention.append(f"{where} passed, but {what} ({counts[key]}×)")
        usage = result["usage"]
        if usage["memoryOfEstimate"] and usage["memoryOfEstimate"] > 1.5:
            attention.append(f"peak memory {fmt_bytes(peak)} is {usage['memoryOfEstimate']}× the estimate")
        if runner_time.warning(timeout_policy, job.get("purpose") or "legacy", usage["durationOfEstimate"]):
            attention.append(f"took {fmt_seconds(wall)}, {usage['durationOfEstimate']}× the estimate")
        for unmet in delivered["unmet"]:
            if unmet["kind"] == "output":
                attention.append(unmet["why"] + ": the job is not fulfilled without it")
        result["attention"] = list(dict.fromkeys(attention))
        result.update(lifecycle.facets(job, result, queue=queue))
        concluded = adapter.conclusion(job, result)
        if concluded is not None:
            result["conclusion"] = concluded
            # What a workload warns of without failing the job is for whoever triages the result.
            result["attention"] = list(dict.fromkeys([*result["attention"], *(concluded.get("warnings") or [])]))
        verdicts = adapter.verdicts(steps)
        # What a step's exit does not already say: a promise not kept, a required output that is not there.
        undelivered = [u for u in delivered["unmet"] if u["kind"] in ("promise", "output")]
        counts = {}
        for s in steps:
            counts[s["status"]] = counts.get(s["status"], 0) + 1
        result["summary"] = (f"{result['status']}: " + ", ".join(f"{n} {k}" for k, n in counts.items()) +
                             (f" step(s) in {fmt_seconds(wall)}, peak {fmt_bytes(peak)} (estimated {fmt_seconds(job_plan['durationEstimate'])}, "
                              f"{fmt_bytes(job_plan['memoryEstimate'])})" if measured else "") +
                             (f"; {len(result['outputs'])} output file(s) changed" if result["outputs"] else "") +
                             (f"; not fulfilled: {undelivered[0]['why']}" + (f" (and {len(undelivered) - 1} more)" if len(undelivered) > 1 else "")
                              if undelivered else "") +
                             (f"; signals: {'; '.join(dict.fromkeys(verdicts))}" if verdicts else ""))[:600]

    def stop_all(self):
        self.stopping = True
        for entry in list(self.running.values()):
            for step in entry["steps"]:
                step.cancelled = True


# jj's default snapshot.max-new-file-size: a new file larger than this is left out of every commit (VF-020), so
# collect keeps a changes.diff over it gzipped, or, when even that is too large, as a summary of what it changes.
DIFF_MAX_BYTES = 1 << 20


def diff_stat(diff):
    """Each file a unified diff changes, with its added and removed lines, like `git diff --stat`."""
    files, current = [], None
    for line in diff.splitlines():
        if line.startswith("+++ "):
            current = [line[4:].removeprefix("b/"), 0, 0]
            files.append(current)
        elif line.startswith(("Binary file ", "File ")):
            files.append([line, None, None])
            current = None
        elif current and line.startswith("+"):
            current[1] += 1
        elif current and line.startswith("-") and not line.startswith("--- "):
            current[2] += 1
    return "".join(f"{f[0]} | +{f[1]} -{f[2]}\n" if f[1] is not None else f"{f[0]}\n" for f in files)


def keep_diff(src, dest, result):
    """Copies a run's changes.diff into its collected result, so that a commit can hold it: as it is when it fits
    under DIFF_MAX_BYTES, else gzipped, else as diff_stat()'s summary. result.json names the file kept."""
    data = src.read_bytes()
    if len(data) <= DIFF_MAX_BYTES:
        shutil.copy2(src, dest / "changes.diff")
        result["changesDiff"] = "changes.diff"
        return None
    packed = gzip.compress(data, mtime=0)
    if len(packed) <= DIFF_MAX_BYTES:
        kept, how = "changes.diff.gz", "gzipped"
        (dest / kept).write_bytes(packed)
    else:
        kept, how = "changes.stat", "summarized"
        text = data.decode(errors="replace")
        (dest / kept).write_text(f"changes.diff, {len(data):,} bytes ({len(packed):,} gzipped), is over the "
                                 f"{DIFF_MAX_BYTES:,} a commit takes: the files it changes, with lines added and "
                                 f"removed. The outputs themselves are in the working copy, or under outputs/ if "
                                 f"not applied.\n\n" + diff_stat(text))
    result["changesDiff"] = kept
    return {"bytes": len(data), "kept": kept, "how": how}


def text_diff(path, old, new):
    try:
        a = old.decode().splitlines(keepends=True) if old is not None else []
        b = new.decode().splitlines(keepends=True)
    except UnicodeDecodeError:
        return f"Binary file {path} changed\n"
    if len(a) + len(b) > 20000:
        return f"File {path} changed: {len(a)} -> {len(b)} lines, too long to diff here\n"
    lines = list(difflib.unified_diff(a, b, f"a/{path}" if old is not None else "/dev/null", f"b/{path}"))
    return "".join(l if l.endswith("\n") else l + "\n\\ No newline at end of file\n" for l in lines)


# Commands


NUDGE = "nudge"  # in the state directory: its time says when the queue last changed, as far as anyone said


def times_file(state) -> Path:
    """Where the jobs' times are kept (jobs/job_times.py): the store every workspace of the repository shares when
    the state is the workspace's own (a job is written in a run's workspace and admitted by the runner of the
    default one), else the state directory itself (a plain git checkout, a test's throwaway state)."""
    state = Path(state)
    try:
        own = state.resolve() == (ROOT / HERE / ".state").resolve()
    except OSError:
        own = False
    return job_times.file(repo_store() if own else None, state)


def decision_folder(state) -> Path:
    """Use the runner's own state if the shared directory for observations is unavailable."""
    try:
        return times_file(state).parent
    except (Exception, SystemExit):
        return Path(state)


def job_moment(state_dir, job_id, event, known=None, /, **fields) -> None:
    """Record one moment of a job (written, announced, seen, decided, admitted) by this command's clock. An account
    and never a gate: whatever goes wrong with the record, the command goes on. FIELDS are the moment's own words
    (a decision's `state` and `why` among them)."""
    try:
        job_times.record(times_file(state_dir), job_id, event, iso(now()), known, **fields)
    except Exception:  # noqa: BLE001
        pass


def announced_jobs(rev=None) -> list[str]:
    """An ordinary commit's added and modified jobs, or the IDs a merge brings to its first parent."""
    try:
        # A range is a two-tree comparison. It would have no parent header.
        commit = default_rev() if rev is None else commit_id(rev)
        if not commit:
            return []
        said = git("diff-tree", "--root", "--diff-merges=first-parent", "--format=%P", "--name-only", "-r",
                   "--diff-filter=AM", "--end-of-options", commit, "--", JOBS + "/")
        header, _, paths = said.stdout.partition("\n")
        parents = header.split()
        jobs = {job for path in paths.splitlines() if (job := job_id_of(path))}
        if jobs and len(parents) > 1:
            # A new path can be the other layout of a job already on the line.
            jobs.difference_update(map(job_id_of, _job_listing(parents[0])))
        return sorted(jobs)
    except Exception:  # noqa: BLE001
        return []


def nudge_time(state):
    try:
        return (state / NUDGE).stat().st_mtime_ns
    except OSError:
        return 0


def runner_process(state, pid):
    if not claim_owner.valid_pid(pid):
        return False
    record = runner_record(state, pid)
    if record:
        owner = claim_owner.check(pid, record.get("host"), record.get("startedAt"), record.get("processIdentity", ...))
        if owner.alive is not None:
            return owner.alive
    # Older locks do not always have a runner record. A status command is not a runner.
    try:
        words = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
        return any(arg.rsplit(b"/", 1)[-1] == b"pipeline.py" and nxt == b"run" for arg, nxt in zip(words, words[1:]))
    except OSError:
        return False


def runner_pid(state):
    """The pid of the runner at work on this state directory, or None. Read from what the runner wrote into its lock
    file, not by trying the lock: a lock taken to look would turn away a runner starting at that moment."""
    try:
        pid = int((state / "runner.lock").read_text().strip() or 0)
        if runner_process(state, pid):
            return pid
    except (OSError, ValueError):
        pass
    return None


def uncollected(state):
    """The jobs that have finished and wait for `collect` (a cancelled one runs again, so it does not)."""
    results = state / "results"
    out = []
    for p in sorted(results.iterdir()) if results.exists() else []:
        try:
            if json.loads((p / "result.json").read_text()).get("status") != "cancelled":
                out.append(p.name)
        except (OSError, ValueError):
            pass  # not written yet
    return out


def cmd_nudge(args):
    """Ask an active runner to rescan. A direct commit names its revision. A keeper can nudge independently."""
    state = load_config(args)["runner"]["state_dir"]
    if args.where:
        print(state / NUDGE)
        return 0
    state.mkdir(parents=True, exist_ok=True)
    (state / NUDGE).write_text(iso(now()) + "\n")
    pid = runner_pid(state)
    other = None if pid else runner_elsewhere()
    # When the announcement was made, for each job of the commit it is about, and whether a runner was there to
    # hear it (jobs/job_times.py): with none at work the job waits for whoever starts one, and that wait is a job's own.
    known = job_times.Seen()
    for job_id in announced_jobs(args.rev):
        job_moment(state, job_id, "announced", known, runner=pid, elsewhere=(other or {}).get("pid"), root=str(ROOT))
    # With no runner at work a nudge starts nothing. Until 2026-12-04 it said that "a verification loop waiting for
    # work looks at the queue now": that loop was retired on 2026-11-27 (llm-dlc/retired.md), and since then the
    # runner is started by the watcher of a run at its next look at the queue, or by hand.
    print(f"the runner (pid {pid}) reads the queue again now" if pid else
          f"no runner is at work here; the runner of {other['root']} (pid {other['pid']}) finds the change when it next reads the queue" if other else
          "no runner is at work, and this announcement starts none: the watcher of a run starts the runner at its next look at the "
          "queue (`single_run.py wait`), and with no watcher `python3 jobs/pipeline.py run` does")
    return 0


def asked_by(args) -> dict:
    """Who runs a command that changes what the runner does, for its mark: the process, the machine's user, and the
    session and the run it works in when it is an agent's (as `submitted_by` reads them for a job)."""
    try:
        import pwd
        user = pwd.getpwuid(os.getuid()).pw_name
    except (ImportError, KeyError, OSError):
        user = os.environ.get("USER")
    by = {"pid": os.getpid(), "host": socket.gethostname(), "user": user}
    if session := os.environ.get("ANTIGRAVITY_CONVERSATION_ID") or os.environ.get("CODEX_THREAD_ID") or os.environ.get("CLAUDE_CODE_SESSION_ID"):
        by["session"] = session
    if run := submitting_run(os.environ.get("VERIFY_CGROUP_FILE") or "/proc/self/cgroup"):
        by["run"] = run
    if getattr(args, "by", None):
        by["who"] = args.by
    return by


def admission_report(state) -> dict:
    """What a drain or an admit finds: the runner at work (here or in another workspace) and the jobs it has claimed."""
    pid = runner_pid(state)
    other = None if pid else runner_elsewhere()
    try:
        running = sorted(path.name for path in (state / "claims").iterdir()) if pid else list((other or {}).get("running") or [])
    except OSError:
        running = []
    return {"runner": {"pid": pid, "atWork": bool(pid), "elsewhere": other}, "running": running}


@contextmanager
def editing_drain(state):
    """All workspaces lock the same stable neighbor across the read and the change."""
    path = drain_file(state)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield path


def cmd_drain(args):
    """Stop the admission of new jobs for this repository, and let the running ones finish (VF-097 item 1: until
    2026-12-03 the pipeline had no pause, hold or drain, and stopping an agent left the jobs it had committed, so
    the one lever on a wave that filled the disk was to keep a runner from starting). It writes one mark, which
    every runner of the repository reads at each pass, in whichever workspace it runs: a job that would start is
    deferred with the mark's reason, nothing running is cancelled, and results are collected as always. `admit`
    removes the mark. Asked twice, it leaves the first mark as it is: since when admission is stopped stays true.
    Any agent may run it, and the mark records who."""
    state = load_config(args)["runner"]["state_dir"]
    with editing_drain(state) as path:
        before = mark = drain_mark(state)
        if before is None:
            document = {"schema": DRAIN_SCHEMA, "at": iso(now()), "by": asked_by(args), "reason": args.reason, "root": str(ROOT)}
            # Preserve escaped filesystem bytes in arguments and checkout paths.
            replace_file(path, (json.dumps(document, indent=2) + "\n").encode())
            mark = drain_mark(state)
    found = admission_report(state)
    if args.json:
        print(json.dumps({"schema": DRAIN_SCHEMA, "draining": True, "changed": before is None, "mark": mark, **found}, indent=2))
        return 0
    pid, other, running = found["runner"]["pid"], found["runner"]["elsewhere"], found["running"]
    print((f"admission is stopped for this repository since {mark['at']}" if before is None else
           f"admission was stopped already, since {mark['at']}" + (f" ({mark['reason']})" if mark.get("reason") else "") + ": the mark is left as it is")
          + f" ({path})")
    print((f"the runner (pid {pid}) starts nothing more" if pid else
           f"the runner of {other['root']} (pid {other['pid']}) starts nothing more" if other else
           "no runner is at work: the next one starts nothing until `admit`")
          + (f"; {len(running)} running job(s) go on to their end: {' '.join(running)}" if running else "; nothing is running"))
    print("resume with: python3 jobs/pipeline.py admit")
    return 0


def cmd_admit(args):
    """The inverse of `drain`: remove the mark, so that the runner admits jobs again, and nudge it. Says what it
    found; with no mark there, that nothing was stopped."""
    state = load_config(args)["runner"]["state_dir"]
    before = None
    with editing_drain(state) as path, suppress(FileNotFoundError):
        seen = path.lstat()
        mark = drain_mark(state)
        # Older checkouts can still replace the mark without taking this lock.
        current = path.lstat()
        if mark is None or not os.path.samestat(seen, current) or seen.st_ctime_ns != current.st_ctime_ns:
            sys.exit("the drain mark changed while being read. Check the current stop before admitting jobs.")
        path.unlink()
        before = mark
    if before is not None:
        try:        # the runner reads the mark at each pass; the nudge has it read the queue as well, for what was committed meanwhile
            state.mkdir(parents=True, exist_ok=True)
            (state / NUDGE).write_text(iso(now()) + "\n")
        except OSError:
            pass
    found = admission_report(state)
    if args.json:
        print(json.dumps({"schema": DRAIN_SCHEMA, "draining": False, "changed": before is not None, "mark": before, **found}, indent=2))
        return 0
    pid, other = found["runner"]["pid"], found["runner"]["elsewhere"]
    print((f"admission resumed: it was stopped since {before['at']}" + (f" ({before['reason']})" if before.get("reason") else "")
           if before is not None else "admission was not stopped: nothing to resume")
          + (f"; the runner (pid {pid}) admits jobs again now" if pid else
             f"; the runner of {other['root']} (pid {other['pid']}) admits jobs again at its next pass" if other else
             "; no runner is at work"))
    return 0


def cmd_wait(args):
    """Block until there is something to do about a run under way: a job has finished and waits to be collected
    (exit 0, naming them), or no runner is at work and nothing waits (exit 0). Exit 3 when neither happened in
    --timeout seconds: the caller waits again. With it, whoever manages a run collects each result as it comes,
    where waiting for the runner to end holds a short job's result back behind the longest one."""
    if getattr(args, "collected", None):
        return wait_for_collection(args)
    if args.batch:
        return wait_for_batch(args)
    state = load_config(args)["runner"]["state_dir"]
    start = time.monotonic()
    while True:
        local = staged_workspaces.scan(state, optional=True)
        ready = sorted(k for k, row in (local or {}).items() if row is not None)
        pid = runner_pid(state)
        # A result can be read before the runner releases its claim. Count each job once.
        claims = len({p.name for p in (state / "claims").iterdir()}.difference(ready)) if (state / "claims").exists() else 0
        there = workspace_elsewhere()
        other = {k: there[k] for k in ("pid", "root", "running")} if not pid and there and there["pid"] else None
        missing = staged_workspaces.unresolved(there, set(ready), local, ROOT)
        at_work = f"the runner (pid {pid}) is at work, {claims} job(s) running" if pid else "no runner is at work" + (
            f" here (the runner of {other['root']}, pid {other['pid']}, is: what it finishes is collected there)" if other else "")
        # As data for whoever waits by program: the outcome is one word, and the exit code goes with it.
        said = lambda outcome: print(json.dumps({"schema": "itl-job-wait/v1", "outcome": outcome, "finished": ready,
                                                 **({"stagingUnreadable": missing} if missing else {}),
                                                 "runner": {"pid": pid, "atWork": bool(pid), "elsewhere": other}, "running": claims}))
        if ready:
            said("finished") if args.json else print(f"finished, not collected: {' '.join(ready)}\n{at_work}")
            return 0
        # A runner started a moment ago may not have written its pid yet.
        if not pid and time.monotonic() - start >= min(5, args.timeout):
            if missing:
                said("unknown") if args.json else print(staging_reason(staged_workspaces.locations(missing)))
                return 4
            said("no-runner") if args.json else print(f"{at_work}, and nothing waits to be collected")
            return 0
        if time.monotonic() - start >= args.timeout:
            said("timeout") if args.json else print(f"nothing has finished yet: {at_work}; wait again")
            return 3
        time.sleep(1)


def repo_store(root: Path = None) -> Path | None:
    """jj's store of this repository, which all of its workspaces share (.jj/repo in the default workspace, and a file
    naming it, relative to .jj, in each other one); None outside jj. VERIFY_REPO_STORE names it for a test, which has
    no jj repository."""
    named = os.environ.get("VERIFY_REPO_STORE")
    if named and root is None:
        return Path(named) if Path(named).is_dir() else None
    j = (root or ROOT) / ".jj" / "repo"
    try:
        if j.is_dir():
            return j.resolve()
        if j.is_file():
            store = (j.parent / j.read_text().strip()).resolve()
            return store if store.is_dir() else None
    except OSError:
        pass
    return None


COLLECT_THROUGH = "verification-collect-through"  # shared, advisory wake for cross-workspace waits
STAGED_ELSEWHERE = staged_workspaces.ROOTS


def staged_results(root):
    """The default state's receipts, including an explicit unknown for an unreadable one."""
    return staged_workspaces.scan(staged_workspaces.state_for(root))


def carried_workspaces(store):
    """The legacy root list and the index agree after a completed handover."""
    last = staged_workspaces.named(store)
    return [Path(root) for root in staged_workspaces.entries(store) if not last or root != last[1]]


def staging_reason(where):
    return (f"cannot read staged results from {where}. Holding possible duplicates until access returns. "
            "Only a person can give up a retained workspace with pipeline.py forget-staged")


def keep_staged_pointers(lock, state):
    lock.staging_ready = False
    try:
        staged_workspaces.handover(Path(lock.name).parent, ROOT, state, lock)
        lock.staging_ready = True
    except (OSError, ValueError) as error:
        # Keep the previous lock text and both pointer files on read errors. Retry at the next scan.
        print(f"note  staging index unavailable at {Path(lock.name).parent}: {error}. Admission held", flush=True)


def take_repo_lock(state: Path):
    """The runner's lock across every workspace of this repository (VF-051). Each workspace has its own .state and so
    its own runner.lock; on 2026-11-21 a run's agent started a second runner in its workspace, which started the jobs
    the watcher's runner was running, under the same scope names, so systemd stopped the first ones. Returns the open
    lock (kept for the runner's life), or exits naming the workspace whose runner holds it."""
    store = repo_store()
    if store is None:
        return None
    lock = open(store / "verification-runner.lock", "a+")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lock.seek(0)
        holder = lock.read().strip() or "another workspace"
        sys.exit(f"another workspace's runner is at work in this repository ({holder}): run the queue from there, "
                 f"or stop that runner first; a runner per repository, since two run the same jobs")
    keep_staged_pointers(lock, state)
    return lock


def workspace_elsewhere():
    """Use one snapshot for the runner and the view. An unread pointer file cannot certify an empty queue."""
    store = repo_store()
    if store is None:
        return None
    try:
        last, book, finished, unknown, missing = staged_workspaces.inspect(store, ROOT)
    except (OSError, ValueError) as exc:
        location = str(getattr(exc, "filename", None) or f"{store} ({exc})")
        return {"pid": None, "root": location, "running": [], "finished": {},
                "unreadable": {"workspaces": [location], "jobs": {}}}
    pid, root, running = None, None, []
    if last and last[1] != str(ROOT):
        candidate, root = last
        state = Path(book[root]["state"])
        if runner_process(state, candidate):
            pid = candidate
            try:
                running = sorted(path.name for path in (state / "claims").iterdir())
            except OSError:
                running = None
    if not root and not (finished or unknown or missing):
        return None
    root = root or next((v["root"] for v in finished.values()), None) or next(iter(unknown.values()), None) or missing[0]
    return {"pid": pid, "root": root, "running": running, "finished": finished,
            **({"unreadable": {"jobs": unknown, "workspaces": missing}} if unknown or missing else {})}


def cmd_forget_staged(args):
    """A person retires one unreachable workspace pointer, retaining an account of the decision."""
    if not person_at_terminal():
        print("Only a person at their terminal may give up a staging workspace.", file=sys.stderr)
        return 1
    store = repo_store()
    if store is None:
        sys.exit("no shared repository store")
    try:
        staged_workspaces.retire(store, args.workspace, args.reason, iso(now()))
    except (OSError, ValueError) as exc:
        sys.exit(f"cannot give up the workspace: {exc}")
    print("Staging pointer retired. The next runner scan rechecks admission. No results were deleted.")
    return 0


def runner_elsewhere():
    """The runner at work in another workspace of this repository (its pid, its workspace, the jobs it has claimed),
    or None when none is."""
    there = workspace_elsewhere()
    return {k: there[k] for k in ("pid", "root", "running")} if there and there["pid"] else None


def readiness_answer(config, known, heard=None, *, readonly=False):
    """What a readiness prerequisite's key says to a job that needs it, for the scheduler and the view: the
    receipt in this runner's store, unless a resolution job for the key is on its way. HEARD gets each question to the
    store and its answer: a receipt is written over when its build is made again, so nobody can look that up later."""
    store = readiness.Store(config["runner"]["readiness_dir"], storage.Router.from_runner(config["runner"]))
    if readonly:
        store.readonly_checks = True
    heard = [] if heard is None else heard

    def answer(key):
        if store.router and (why := store.router.wait_reason()):
            heard.append([key, "drive", "waiting"])
            return {"state": "waiting", "why": why}

        def local():
            try:
                receipt = store.receipt(key) if store.router else None
                if receipt and receipt.get("storageRef") and receipt.get("state") == "ready" and not store.verify_once(key):
                    return {"state": "satisfied", "why": "verified generation is local; archive transfer may still be pending"}
            except (storage.Held, OSError) as exc:
                return {"state": "waiting", "why": str(exc)}

        def ask(question, look):
            found = look()
            heard.append([key, question, found and found["state"]])
            return found
        return scheduling.build(key, known, lambda: ask("local", local), lambda: ask("receipt", lambda: store.check(key, ROOT)))
    return answer


def request_operation(key, commits=(), here=True):
    """A readiness request's operation: in the working copy, or at the commit of a job that asks for it (it is
    committed with that job, which may have been in another workspace). Without HERE only the commits count. Another
    operation in its file is not the request. None when it is in neither."""
    name = f"{readiness.FOLDER}/{key}.json"
    for read in (*([(ROOT / name).read_text] if here else []), *(functools.partial(show, commit or "", name) for commit in commits)):
        with suppress(Exception):  # any way of not finding it there is the same answer
            operation = json.loads(read())
            if readiness.key(operation) == key:
                return operation
    return None


def asks_for(job):
    """The keys of the requests that a job asks for."""
    return [need["readiness"] for need in job.get("needs") or [] if isinstance(need, dict) and isinstance(need.get("readiness"), str)]


def requests_of(job):
    """The keys of the requests that the commit a job runs at has to hold: what it asks for, and what a resolution job resolves."""
    resolves = (job.get("labels") or {}).get("readiness") if workload_name(job) == "resolution" else None
    return [*asks_for(job), *(key for key in resolves or [] if isinstance(key, str))]


def requests_here(job):
    """Those that are committed with the job. What it resolves at a commit that it names is read only there."""
    return asks_for(job) if job_revision(job) else requests_of(job)


def requests_there(job):
    """A job's requests as the commit that it names has them, by key, and None for one that it lacks. Nothing for a job that names no commit.
    Its level and the look for what is missing go by the same read."""
    commit = job_revision(job)
    return {key: request_operation(key, [commit], here=False) for key in requests_of(job)} if commit else {}


def misplaced_requests(job, there):
    """Why a job would run at a commit without its requests: the files here don't fit (readiness.misplaced), or the commit
    that the job names lacks one (THERE, from requests_there)."""
    wrong = [why for key in requests_here(job) if (why := readiness.misplaced(ROOT / readiness.FOLDER / f"{key}.json"))]
    return [*wrong, *(f"commit {job_revision(job)} lacks the request {readiness.FOLDER}/{key}.json, which would be read there. Name a commit that has it, or none"
                      for key, operation in there.items() if not operation)]


def lost_requests(job, old, path):
    """The requests that are committed with a job and have no file here, by key: as the commit of the OLD job in PATH
    has them, or the one that it named. One that both lack is left out, as if `submit` were given its key alone."""
    lost = [key for key in requests_here(job) if not (ROOT / readiness.FOLDER / f"{key}.json").exists()]
    commits = [git("log", "-1", "--format=%H", default_rev(), "--", path.relative_to(ROOT).as_posix()).stdout.strip(), job_revision(old)] if lost else []
    return {key: operation for key in lost if (operation := request_operation(key, commits))}


def write_requests(operations):
    """Give each operation, by its key, the file that is committed with the job. One that is there stays as it was first described."""
    for key, operation in operations.items():
        there = ROOT / readiness.FOLDER / f"{key}.json"
        if not there.exists():
            write_json(there, operation)


def sources_not_allowed(config, key, operation):
    """The sources a resolution of this request would fetch from and this runner may not: what its operation names
    (readiness.not_allowed), and what an earlier resolution of it was sent to and refused (a redirect)."""
    allow, local = config["runner"]["fetch_allow"], config["runner"]["fetch_local"]     # the settings' own word for "this machine"
    mode = readiness.unlisted_mode(operation) if (operation or {}).get("fetch", {}).get("unlisted") else config["runner"]["fetch_unlisted"]
    lacking = readiness.not_allowed(operation, allow, local, config["runner"].get("fetch_replace") or {}, mode=mode) if operation else []
    access = ((operation or {}).get("storage") or {}).get("access", "ordinary")
    receipt = readiness.Store(config["runner"]["readiness_dir"], storage.Router.from_runner(config["runner"]), access).receipt(key) or {}
    if receipt.get("outcome") == "unauthorized-source" and receipt.get("asked") and receipt["asked"] not in [a["url"] for a in lacking]:
        try:
            readiness.authorise(receipt["asked"], allow, local=local, mode=mode)
        except readiness.Withheld:
            lacking.append({"url": receipt["asked"], "for": "a file its last resolution was sent to (a redirect, or a file outside its repositories)"})
    return lacking


def proposed_sources(config=None):
    """The sources this machine's resolutions fetched from outside its list and no one has allowed since: each
    folder a receipt in the readiness store names under `fetch.unlisted` (the user, 2026-11-29: an agent uses its
    judgment, the fetch is warned, and the source is proposed), with how many requests, which resolutions, when,
    and the first address. A person answers with `sources allow FOLDER`; until then each stays proposed."""
    config = config or load_config(None)
    allow, local = config["runner"]["fetch_allow"], config["runner"]["fetch_local"]
    files = [path for store in readiness_roots(config["runner"]) for path in sorted((store / "receipts").glob("*.json"))]
    found = {}
    # A resolution's receipts in the machine's store, and a pin job's pins in the checkout (a mirror it cloned).
    for path in [*files, *sorted((ROOT / "verification/setups").glob("*/pins.json"))]:
        try:
            receipt = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        for used in [*((receipt.get("fetch") or {}).get("unlisted") or []), *(receipt.get("unlisted") or [])]:
            try:
                if readiness.authorise(used.get("first") or used["folder"], allow, local=local, mode="warn") != "unlisted":
                    continue                                    # allowed since, or this machine's own
            except (readiness.Withheld, KeyError, TypeError):
                continue
            row = found.setdefault(used["folder"], {"folder": used["folder"], "first": used.get("first"), "requests": 0, "resolutions": [], "last": None})
            row["requests"] += int(used.get("requests") or 0)
            row["resolutions"].append(str(receipt.get("key") or path.stem)[:12])
            row["last"] = max(filter(None, [row["last"], receipt.get("at")]), default=None)
    return sorted(found.values(), key=lambda r: r["folder"])


def answer_source(args):
    """Validate the whole request before changing the machine or the repository."""
    replace = args.action == "replace"
    if replace and len(args.urls) != 2:
        sys.exit("sources replace: name the repository that is gone and the one that stands in for it: sources replace DEAD STAND-IN")
    if args.record_only and (replace or args.urls or args.reason):
        sys.exit("use sources allow --record-only alone to record earlier decisions")
    if not args.urls and not args.record_only:
        sys.exit("sources allow: name the source, a folder URL such as https://repo.example.org/maven2/")
    if not person_at_terminal():
        action = "approves a stand-in for a repository" if replace else "allows a source"
        print(f"refused: a person {action}, from their own terminal. Ask them to run this command.", file=sys.stderr)
        return 1
    target = fetch_grants_file()
    if target is None:
        sys.exit("this machine has no settings file to keep a grant beside ($VERIFY_MACHINE_CONFIG is empty)")
    urls = [url if url.endswith("/") else url + "/" for url in args.urls]
    for url in urls:
        if wrong := source_problem(url):
            sys.exit(f"{url} cannot be a source: {wrong}")
    if replace and urls[0] == urls[1]:
        sys.exit("a repository does not stand in for itself")
    runner = load_config(args)["runner"]
    fields = {"by": source_grants.PERSON, "at": iso(now()), "reason": args.reason}
    if replace:
        dead, stand_in = urls
        request = [dict(fields, dead=dead, standIn=stand_in)]
        try:
            readiness.authorise(stand_in, runner["fetch_allow"], local=runner["fetch_local"])
        except readiness.Withheld:
            request.append(dict(fields, url=stand_in, reason="approved with the stand-in" + (f": {args.reason}" if args.reason else "")))
    else:
        request = [dict(fields, url=url) for url in dict.fromkeys(urls) if url not in runner["fetch_allow"]]
    try:
        changed, pending = source_grants.prepare(ROOT, target, request, runner["fetch_local"])
    except (OSError, ValueError, source_grants.Problem, EOFError, KeyboardInterrupt) as error:
        print(f"source decision did not finish ({error or 'interrupted'}). Check local and pending entries with "
              "`python3 jobs/pipeline.py sources`.", file=sys.stderr)
        return 1
    if args.record_only:
        if not pending:
            print("no public records to commit")
    elif replace:
        if not any("dead" in row for row in changed):
            print(f"{stand_in} already stands in for {dead}")
    else:
        added = {row["url"] for row in changed}
        for url in dict.fromkeys(urls):
            if url not in added:
                print(f"{url} is allowed already")
    for entry in changed:
        action = f"allowed {entry['url']}" if "url" in entry else f"{entry['standIn']} stands in for {entry['dead']}"
        print(f"{action}: recorded in {target}.")
    if replace:
        print(f"A resolution asks {stand_in} in place of {dead}. Its receipt records which repository served each file.")
    if changed:
        print("The watcher admits a waiting request at its next look. A withheld request needs `resolve KEY --again`.")
    try:
        source_grants.flush(ROOT, target, pending)
    except (source_grants.Problem, KeyboardInterrupt) as error:
        print(f"the local decision stands. Check the following public records.\n{error or 'interrupted'}\n"
              f"Repeat this person command or use `{source_grants.RETRY}`.", file=sys.stderr)
        return 1
    return 0


def cmd_sources(args):
    """Only the two person commands can change permissions or commit pending records."""
    if args.action:
        return answer_source(args)
    if args.urls or args.record_only:
        sys.exit("sources: to allow a source, `sources allow URL`; to approve a stand-in, `sources replace DEAD STAND-IN`")
    config = load_config(args)
    granted = {g["url"]: g for g in fetch_grants()}
    view = view_of(args)
    replaced = fetch_replacements()
    pending = source_grants.outstanding(fetch_grants_file())
    allowed = [{"url": url, **({"granted": granted[url]} if url in granted else {"from": "the runner's settings (fetch_allow)"})}
               for url in config["runner"]["fetch_allow"]]
    if args.json:
        print(json.dumps({"schema": source_grants.LOCAL, "pending": pending, "allowed": allowed, "replaced": replaced, "asked": view["sources"]["asked"],
                          "unlisted": config["runner"]["fetch_unlisted"], "proposed": proposed_sources(config),
                          "settings": config["files"], "grants": str(fetch_grants_file()) if fetch_grants_file() else None}, indent=2))
        return 0
    for item in pending:
        print(f"source record pending: {item['record']}. {item['next']}")
    print("outside this machine, its runner may fetch from:" if allowed else
          "this machine's runner may fetch from no outside source (fetch_allow is empty)")
    for row in allowed:
        said = f"allowed {row['granted'].get('at')}" + (f": {row['granted']['reason']}" if row["granted"].get("reason") else "") \
            if "granted" in row else row["from"]
        print(f"  {row['url']}  ({said})")
    print("a mirror on this machine itself (a folder, a repository on its loopback) needs no permission")
    for row in replaced:
        print(f"in place of {row['dead']} it asks {row['standIn']}  (approved {row.get('at')}" + (f": {row['reason']}" if row.get("reason") else "") + ")")
    print("a source outside the list: " + ("fetched when it is https, warned in its receipt and proposed below (fetch_unlisted = warn)"
                                          if config["runner"]["fetch_unlisted"] == "warn" else "refused (fetch_unlisted = refuse)"))
    proposed = proposed_sources(config)
    if proposed:
        print("fetched from outside the list, and proposed for it (`sources allow FOLDER` adds one; a person's answer):")
        for row in proposed:
            print(f"  {row['folder']}  ({row['requests']} request(s) by {len(row['resolutions'])} resolution(s), last {row['last']}; first {row['first']})")
    if not view["sources"]["asked"]:
        print("no waiting job asks for another source")
        return 0
    print("asked for, and not allowed:")
    for ask in view["sources"]["asked"]:
        whose = "; ".join(f"readiness {r['key'][:12]}" + (f" ({r['title']})" if r.get("title") else "") for r in ask["readiness"])
        print(f"  {ask['url']}  {ask['for']} of {whose}, for {', '.join(ask['wantedBy'])}")
    print("To allow one, a person runs, from their own terminal: python3 jobs/pipeline.py sources allow URL [--reason WHY]\n"
          "(a source is a folder: everything under it may be fetched; for a single file, allow the folder it is in)\n"
          "For a repository that is gone: python3 jobs/pipeline.py sources replace DEAD STAND-IN [--reason WHY]")
    return 0


def cmd_resolve(args):
    """Admit a resolution job for each readiness request that nothing answers: no ready receipt, no failed one, no
    job on its way. One job a key, however many jobs ask for it. With keys (or their first characters) and
    --again, resolve those once more, a failed one after its cause was put right. The jobs are written, not
    committed: whoever keeps the queue commits them (the watcher), and that is the admission. Each row written names
    the job's file and the operation's (`operation`), and the admission commits both: a job that asks may have been
    committed in another workspace, and its operation only there, so the operation is written here from that commit,
    and a resolution job committed without it runs on a tree that has no operation to resolve (it did, 2026-11-29:
    `FileNotFoundError` in its first step)."""
    view, config = view_of(args), load_config(args)
    priorities = load_priorities(view["snapshot"]["revision"]) if (view.get("snapshot") or {}).get("revision") else {}
    keeper = getattr(args, "keeper", None)
    if keeper:
        if (args.again or not args.keys or getattr(args, "source", None)
                or any(not re.fullmatch("[a-f0-9]{64}", k) for k in args.keys)
                or view.get("idle") is None or view.get("drain")):
            raise ValueError("keeper resolution requires exact keys and a live queue")
        suppliers = {r["key"]: sorted(r["wantedBy"]) for r in view["readiness"]
                     if r.get("unanswered") and r["key"] in args.keys}
        if keeper != sha256(json.dumps(suppliers, sort_keys=True).encode()):
            raise ValueError("requesters changed before resolution")
    wanted = lambda r: (not args.keys or any(r["key"].startswith(k) for k in args.keys)) and (r["unanswered"] or (args.again and args.keys))
    written, skipped = [], []
    at = now()
    uncommitted_resolvers = {}       # key -> the file of a resolution job in the working copy that no commit of the queue holds
    for row in view["jobs"]:
        if row["state"] == "uncommitted" and row.get("path"):
            try:
                labels = json.loads((ROOT / row["path"]).read_text()).get("labels") or {}
            except (OSError, ValueError, AttributeError):
                continue
            for k in labels.get("readiness") or []:
                uncommitted_resolvers.setdefault(k, row["path"])
    for request in view["readiness"]:
        if not wanted(request):
            continue
        key = request["key"]
        path = ROOT / readiness.FOLDER / f"{key}.json"
        here = readiness.key_in(path)
        # The job that asks may have been committed in another workspace, and its operation with it: it is then read
        # at that job's commit (a row's `source`) or at the queue's head, and written here, so that the commit which
        # admits the resolution job carries what it resolves.
        requesters = [j for j in reversed(view["jobs"]) if j["id"] in request["wantedBy"]]
        is_held = lambda j: bool(scheduling.hold_of(j, priorities) or j.get("priorityHeld")
                                 or (j.get("heldFor") or {}).get("kind") == "priority-hold")
        all_consumers = [j for j in requesters if not j.get("supersededBy") and j["state"] != "superseded"]
        consumers = [j for j in all_consumers if not is_held(j)]
        # The resolution belongs to the first eligible requester. Preserve the
        # existing order when none of them is an early setup.
        marked = any(setup_permits.tagged(j) for j in consumers)
        permits = view.get("setupPermits")
        if marked:
            consumers.sort(key=lambda j: (bool(setup_permits.held(permits, j)), setup_permits.lane(permits, j) == "early"))
        if keeper:
            consumers = [j for j in consumers if not setup_permits.held(permits, j)]
        forced = getattr(args, "source", None)
        asking = [resolve(forced)] if forced else list(dict.fromkeys(
            j["source"] for j in consumers if isinstance(j.get("source"), str)))
        held_only = not consumers and (bool(all_consumers) or (bool(requesters) and all(is_held(j) for j in requesters)))
        if not consumers and (not forced or held_only):
            skipped.append({"key": key, "why": "all consumers are held in verification/priorities.json" if held_only
                            else "no active consumer requests this operation"})
            continue
        # Whoever admits the job commits this file with it, so another operation in it is not passed over here.
        if here not in (None, key):
            skipped.append({"key": key, "why": f"{path.relative_to(ROOT)} is not the operation of that key (its own is {here[:12]})"})
            continue
        operation = request_operation(key, [*asking, *view["snapshot"]["queueHeads"]])
        if operation is None:
            skipped.append({"key": key, "why": f"{path.relative_to(ROOT)} cannot be read here, nor at the commit of a job that asks: "
                                               "the request's operation is committed with the job that asks"})
            continue
        # One resolution of a key at a time: a job written and not yet committed counts (a second `resolve` before
        # the commit wrote a second job), and `--again` does not write beside one that is on its way.
        on_its_way = request["resolvers"][-1:] if request["state"] == "waiting" and request["resolvers"] else []
        if on_its_way:
            skipped.append({"key": key, "why": f"resolution job {on_its_way[0]} for it has not finished: its receipt answers the request"})
            continue
        if key in uncommitted_resolvers:
            skipped.append({"key": key, "why": f"a resolution job for it is written and not committed yet ({uncommitted_resolvers[key]}): "
                                               "the commit of that file is its admission"})
            continue
        lacking = sources_not_allowed(config, key, operation)
        if lacking:
            skipped.append({"key": key, "sources": [a["url"] for a in lacking],
                            "why": "it asks for a source this machine has not been allowed to fetch from (" +
                                   "; ".join(f"{a['url']}, {a['for']}" for a in lacking) + "): allowing one is the user's decision "
                                   "(`python3 jobs/pipeline.py sources allow URL`, from their own terminal), and the job that asks waits until then"})
            continue
        title = f"Resolve readiness {key[:12]}: {operation.get('title') or 'an operation'}"[:200]
        # The operation can call a script committed beside its consumer. The admitting watcher's checkout
        # can be older. Use the consumer's immutable tree after verifying it contains this exact operation.
        source = None
        for revision in asking:
            with suppress(Exception):  # damaged at that commit, or not there: the next one
                candidate = json.loads(show(revision, str(path.relative_to(ROOT))))
                if readiness.key(candidate) == key:
                    source, operation = revision, candidate
                    break
        if asking and not source:
            skipped.append({"key": key, "why": "the selected source does not contain this operation"})
            continue
        # Several requesters can share a tree. Only the selected requester's --use-result pins belong to this task.
        given = next((j.get("resultInputs") for j in consumers if j.get("source") == source), None)
        job = ordered({
            "schema": JOB_SCHEMA_V2, "id": new_id(f"resolve {key[:12]} {operation.get('title') or ''}", at), "title": title,
            **({"source": {"revision": source}} if source else {}), **({"resultInputs": given} if given else {}),
            "description": f"Makes the operation in {readiness.FOLDER}/{key}.json ready on this runner (jobs/readiness.py): it runs the "
                           f"operation's own task offline, fetches what that run asks for from the sources the runner authorises, and publishes "
                           f"a bundle and a receipt once the task has run through with no network. Asked for by: {', '.join(request['wantedBy'])}.",
            "purpose": "resolve", "workload": "resolution", "labels": {"readiness": [key], "download-admission": ["on-miss"]},
            **({"case": str(operation["consumer"])} if operation.get("consumer") else {}),
            "links": {"jobs": request["wantedBy"], "paths": [f"{readiness.FOLDER}/{key}.json"]},
            "expected": "readiness is established: the task ran through offline and its outputs are as the operation declares",
            "submitted": submitted_by(args, at), "priority": 10, "requires": list(operation.get("requires") or []),
            "resources": operation.get("resources") or {"cpus": 2, "memory": "2G", "duration": "20m"},
            "environment": {"network": "fetch"},
            "steps": [{"name": "resolve", "phase": "resolve",
                       "run": f"python3 jobs/readiness.py resolve {readiness.FOLDER}/{key}.json --receipt {readiness.FOLDER}/receipts/{key}.json"}],
            "outputs": [{"path": f"{readiness.FOLDER}/receipts/{key}.json", "required": False, "consumer": "the record of the resolution"}]})
        if marked:
            # A setup without a permit cannot own the only resolver for an active
            # requester. Keep the original owners if everyone is waiting.
            consumers = [j for j in consumers if not setup_permits.held(permits, j)] or consumers
        normal_only = marked and not setup_permits.tagged(consumers[0])
        for consumer in consumers if marked else ():
            # The view carries labels from the consumer's immutable queue file.
            if setup_permits.tagged(consumer) and not normal_only and (permit := setup_permits.owner(consumer)):
                setup_permits.attach(job, permit)
                break
        if marked and not normal_only and not setup_permits.tagged(job):
            skipped.append({"key": key, "why": "early setup consumer has invalid identity"})
            continue
        if keeper and not job["labels"].get("proof-producer"):
            # The consumer owns the answer. submitted.by and submitted.run
            # continue to describe the actual submitter, including automation.
            consumer = next((r for r in consumers if r.get("source") == source), consumers[0])
            labels = consumer.get("labels") or {}
            owner = labels.get("proof-producer") or []
            if not owner and (run := (consumer.get("submitted") or {}).get("run")):
                owner = [run.removeprefix("single-")]
            if len(owner) == 1:
                job["labels"]["proof-producer"] = owner
        stamp_format(job)
        wrong = validate(job, "job.schema.json")
        if wrong:
            skipped.append({"key": key, "why": "the resolution job would not be valid: " + "; ".join(wrong[:3])})
            continue
        target = layout.new_job(ROOT, job["id"])
        published = ordered({"$schema": schema_ref(target, "job.schema.json", True), **job})
        attempt = None if args.dry_run else begin_submission(published)
        with nullcontext() if args.dry_run else submission_lock():
            if layout.find_job(ROOT, job["id"]):
                skipped.append({"key": key, "why": f"job {job['id']} already exists. A name is made of the second and the title: resolve it again in the next second"})
                continue
            if not args.dry_run:
                if here is None:
                    write_json(path, operation)
                write_json(target, published)
        if not args.dry_run:
            job_moment(config["runner"]["state_dir"], job["id"], "written", by="resolve")
            observe_submission(published, "write", attempt=attempt)
        written.append({"key": key, "job": job["id"], "path": target.relative_to(ROOT).as_posix(),
                        "operation": path.relative_to(ROOT).as_posix(), "wantedBy": request["wantedBy"]})
        if keeper and not args.dry_run:
            written[-1]["inventory"] = {p.relative_to(ROOT).as_posix(): sha256(p.read_bytes()) for p in (path, target)}
        uncommitted_resolvers[key] = written[-1]["path"]
    if args.json:
        print(json.dumps({"schema": "itl-job-resolve/v1", "dryRun": args.dry_run, "written": written, "skipped": skipped}, indent=2))
        return 0
    verb = "would write" if args.dry_run else "wrote"
    for row in written:
        print(f"{verb} {row['path']}: resolves readiness {row['key'][:12]} for {', '.join(row['wantedBy'])}")
    for row in skipped:
        print(f"readiness {row['key'][:12]}: no job written: {row['why']}")
    if not written and not skipped:
        print("no readiness request is unanswered")
    elif written and not args.dry_run:
        print(f"Commit {JOBS} and " + " ".join(sorted({row['operation'] for row in written})) + " to admit " +
              ("it" if len(written) == 1 else "them") + ": the resolution job runs on the tree of its commit, which has to hold its operation.")
    return 0


def code_committed(root=None):
    """Whether the code a runner's checkout holds is its last commit's. None where git cannot say (no repository of git's there)."""
    return own_code.committed(root or CODE, CODE_PARTS)


def handed_over(runner, landed):
    """Replace this runner with the code of its checkout, as landed: the same pid, the same arguments. Called with
    nothing running. It does not return when it hands over; it returns why not otherwise, and the runner goes on as
    it is: a handover that cannot be made never ends a runner. The code must be the checkout's last commit's (an edit
    under way in the working copy is not a landing), must still be what was seen, and must start."""
    try:
        committed = code_committed()
        if committed is None:
            return "git does not say whether it is the checkout's last commit"
        if not committed:
            return "it is not the checkout's last commit (files of the pipeline are changed or new in the working copy)"
        entry = Path(sys.argv[0]).resolve()
        starts = subprocess.run([sys.executable, str(entry), "format", "--json"], capture_output=True, text=True, timeout=120, cwd=ROOT)
        try:
            theirs = json.loads(starts.stdout) if starts.returncode == 0 else None
        except ValueError:
            theirs = None
        if not isinstance(theirs, dict) or not theirs.get("formatLevel"):
            said = (starts.stderr or starts.stdout).strip().splitlines()
            return "it does not start" + (f": {said[-1][:200]}" if said else "")
        if code_digest() != landed:
            return "it changed again while it was looked at"
        if runner.stopping or runner.running:
            return "this runner was asked to stop, or took a job, meanwhile"
        with open(runner.state / "runner-handovers.jsonl", "a") as log:
            log.write(json.dumps({"at": iso(now()), "pid": os.getpid(), "from": {k: runner.code[k] for k in ("digest", "commit", "formatLevel")},
                                  "to": {"digest": landed, "commit": theirs.get("commit"), "formatLevel": theirs.get("formatLevel")}}) + "\n")
        print(f"handing over to the landed code: {(runner.code['digest'] or '?')[:12]} (job format level {runner.code['formatLevel']}) -> "
              f"{landed[:12]} (level {theirs.get('formatLevel')}); nothing is running", flush=True)
        (runner.state / "scheduling.json").unlink(missing_ok=True)
        sys.stdout.flush()
        # The pid stays, and so does the lock's word for who is at work; the locks themselves go with the old image
        # and the new one takes them.
        os.execv(sys.executable, [sys.executable, str(entry), *sys.argv[1:]])
    except (OSError, subprocess.SubprocessError) as e:
        return f"{type(e).__name__}: {e}"


def cmd_run(args):
    config = load_config(args)
    isolation = isolation_of(config["runner"])
    load_workloads()
    selected = None
    if getattr(args, "release_rehearsal", None) is not None:
        selected = admit_rehearsal(args, isolation)
        # A one-shot operator run must report its own result even if the checkout
        # advanced while it ran. Never replace it with a second runner.
        config["runner"]["handover"] = "off"
    runner = Runner(config, isolation)
    runner.release_job = selected
    lock = open(runner.state / "runner.lock", "a+")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit(f"another runner is using {runner.state}")
    runner.shared_lock = take_repo_lock(runner.state)  # held until the runner exits
    # Whose code this runner is: the views compare it with what a job needs and with what has landed since, and
    # each result repeats it. (A runner used to say nothing of the line it was started on.) Written before the pid
    # is: a view never finds a runner at work with no record of its own.
    runner.code = code_identity()
    (runner.state / "last-admission.json").unlink(missing_ok=True)
    began = dt.datetime.now(dt.timezone.utc)
    runner.since = began.isoformat(timespec="milliseconds")
    write_json(runner.state / "runner.json", {"schema": "itl-job-runner/v1", "pid": os.getpid(), "host": socket.gethostname(),
                                              "processIdentity": claim_owner.identity(os.getpid()),
                                              "startedAt": iso(began.replace(microsecond=0)),
                                              "root": str(ROOT), "code": runner.code, "handover": config["runner"].get("handover", "landed")})
    lock.truncate(0)
    lock.write(f"{os.getpid()}\n")  # for runner_pid: who is at work here
    lock.flush()
    runner.clear_stale_claims()
    try:  # what an earlier runner left unsealed (it was killed, or its capture failed) is sealed now, where it is
        for row in recover(runner.state):
            print(f"note  {row['what']} {row['id']}: nothing had sealed it; " + ("sealed now" if row["sealed"] else
                  f"still only on this machine ({row.get('error') or 'see capture.log'}): `pipeline.py recover` tries again"), flush=True)
    except Exception as e:  # never keeps a runner from starting
        print(f"note  recover: {type(e).__name__}: {e}", file=sys.stderr, flush=True)

    def interrupted(signum, _frame):
        print(f"stopping on {signal.Signals(signum).name}: running steps are cancelled, their jobs recorded", flush=True)
        runner.stop_all()
    signal.signal(signal.SIGINT, interrupted)
    signal.signal(signal.SIGTERM, interrupted)

    r = config["runner"]
    print(f"runner: {r['workers']} worker(s), {r['cpus']:g} CPUs, {fmt_bytes(r['memory'])} "
          f"(at most {fmt_bytes(r['job_memory_max'])} a job), isolation {isolation}, keeping {fmt_bytes(r['memory_floor'])} "
          f"of the machine free, jobs at oom_score_adj {r['job_oom_score_adj']}, state {runner.state}", flush=True)
    print(f"code: {(runner.code['digest'] or 'unreadable')[:12]}" + (f" at {runner.code['commit'][:12]}" if runner.code.get("commit") else "")
          + f", job format level {runner.code['formatLevel']}" + ("; it hands over to its checkout's code when that changes and nothing is running"
                                                                    if r.get("handover", "landed") == "landed" else "; no handover (handover is off)"), flush=True)
    print("disk: " + ("not measured (disk_mode is off)" if r["disk_mode"] == "off" else
                      f"a floor of {fmt_bytes(r['disk_floor'])} free at admission, held until {fmt_bytes(r['disk_recover'])} is free again, "
                      + ("enforced" if r["disk_mode"] == "enforce" else "report only: a job it would defer starts all the same, and is logged")
                      + f"; {fmt_bytes(disk_free(r))} free now"), flush=True)
    wanted = set(args.ids) if args.ids else None
    told = set()
    drained = None      # the drain mark this runner last said something about
    cleanup = RepositoryCleanup() if (args.watch and not selected and ROOT == CODE and r.get("data_root")
                                      and r["keep_workdirs"] != "always") else None
    # The queue is read at the start, at once after a nudge, and every poll_seconds for a change nobody announced:
    # a job committed while another runs starts beside it, within the budget, and does not wait for this run to end.
    last_scan, queue, blocked, nudged, last_look = None, [], None, nudge_time(runner.state), False
    landed, since, refused = None, None, None       # the code on disk when it is not this runner's, since when it is that, and one not handed over to
    wants_landed = False                            # a job in the queue needs a level the landed code reads and this runner's does not
    refusals, observed, observing = {}, set(), True
    while not runner.stopping:
        runner.begin_pass()
        if last_scan is None or nudge_time(runner.state) != nudged or time.monotonic() - last_scan > r["poll_seconds"]:
            nudged = nudge_time(runner.state)
            revs = [resolve(args.rev)] if args.rev else queue_revs()
            with runner.lock:
                queue = runner.pending(revs, wanted, args.min_priority)
            observing = True  # retry a failed journal append at most once per scan
            # A capacity stop can leave part of the new scan unevaluated.
            # Retain only unchanged, unclaimed work until its next decision.
            refusals = {j["id"]: refusals[j["id"]] for j, _, src in queue
                        if admission_history.matches(refusals.get(j.get("id")), j, src)}
            for job, path, _ in queue:  # the first look of a runner that found each job: until then nobody could start it
                runner.moment(job.get("id") or Path(path).stem, "seen")
            last_scan = time.monotonic()
            wants_landed = False     # asked again of the queue as it is read now
            # The code of this runner's checkout, read again with the queue: when a run has landed it is no longer
            # the code this process loaded. Seen the same at two scans (a landing writes its files one by one), it is
            # what this runner hands over to, between admissions, as the uploader does.
            on_disk = code_digest() if r.get("handover", "landed") == "landed" else None
            if on_disk and on_disk != runner.code["digest"] and on_disk != refused:
                landed, since = (on_disk, since if landed == on_disk else time.monotonic())
            else:
                landed, since = None, None
        # Steady: the same files for a whole poll interval (a landing writes its files one by one, and two looks at
        # the queue can be a moment apart). Idle: no job, and no worker still releasing one.
        steady = bool(landed) and time.monotonic() - since >= max(1, r["poll_seconds"])
        if cleanup:
            try:
                cleanup.poll(runner, on_disk != runner.code["digest"] if r.get("handover", "landed") == "landed" else False)
            except OSError as exc:
                print(f"repository cleanup unavailable: {exc}", file=sys.stderr)
        if steady and not runner.running and not runner.stopping and not any(t.is_alive() for t in runner.threads):
            why_not = handed_over(runner, landed)        # does not return when it hands over
            print(f"not handing over to the code on disk ({landed[:12]}): {why_not}; this runner goes on as it is", flush=True)
            try:
                with open(runner.state / "runner-handovers.jsonl", "a") as log:
                    log.write(json.dumps({"at": iso(now()), "pid": os.getpid(), "refused": why_not, "code": landed}) + "\n")
            except OSError:
                pass
            refused, landed, since = landed, None, None
        # A drain stops admission and nothing else: what runs goes on to its end and is collected as always.
        drain = runner.draining()
        if (drain or {}).get("at") != (drained or {}).get("at") or bool(drain) != bool(drained):
            print(f"{drain_why(drain)}. Running jobs finish; nothing new starts" if drain else "admission resumed: the drain was lifted", flush=True)
            drained = drain
        decisions, known, stuck = {}, None, []
        permits = runner.permits()
        ordered_queue, background, urgent = setup_permits.order(permits, queue, storage_service_step)
        foreground_waiting = None
        seen = admission_look.Pass(runner, decision_folder(runner.state), ordered_queue, background, urgent, revs=revs, ids=args.ids,
                                   minPriority=args.min_priority, permits=permits, drain=drain, watch=bool(args.watch),
                                   handover={"landed": landed, "steady": steady, "wanted": wants_landed} if landed else None)
        for position, (job, path, source) in enumerate(ordered_queue):
            job_id = job["id"]
            refusals.pop(job_id, None)
            # A completion can wake this pass without triggering a queue scan.
            # Leave closed jobs out before looking up their prerequisites.
            if runner.scan and job_id in runner.scan.superseders:
                with runner.lock:
                    if closed := runner.scan.closed_by(job_id):
                        seen.read(job_id, closed=closed)
                        queue.remove((job, path, source))
                        continue
            needed, fields = format_needed(job)
            seen.read(job_id, source=source, level=needed)
            if needed > runner.code["formatLevel"]:
                # A job of a newer line than this runner's code: not invalid, and not this runner's to run. It is
                # held, with the reason, until a runner whose code reads its format looks at the queue.
                features = list(dict.fromkeys([*fields, *readiness_features(job), *requested_readers(job)]))
                why = (f"it needs job format level {needed} and this runner's code reads level {runner.code['formatLevel']}: it starts once this runner "
                       "runs a line that reads it (it hands over after that line lands)"
                       + (f". Required behavior: {', '.join(features)}" if features else ""))
                if (job_id, "held") not in told:
                    print(f"{job_id}: held: {why}", flush=True)
                    told.add((job_id, "held"))
                refusals[job_id] = admission_history.decision(job, source, runner.code["digest"], "held", why)
                queue.remove((job, path, source))
                if not wants_landed:
                    wants_landed = bool(landed and needed <= job_format()["level"])
                    seen.read(job_id, landedReads=wants_landed)
                continue
            problems = validate(job, "job.schema.json") or project_problems(job, source)
            if problems and any("Additional properties are not allowed" in problem for problem in problems):
                problems.append("a word this runner's job format does not know: where the job was written on a newer line it needs a runner of that "
                                "line, and `resubmit --drop FIELD` asks for it again without the word")
            job_plan = None if problems else plan(job, config)
            if job.get("needs") and known is None:
                known = seen.known = runner.known()
            builds = []
            needs = scheduling.prerequisites(job, known, readiness_answer(config, known, builds)) if job.get("needs") and not problems else []
            state, why = scheduling.decide(job, problems, job_plan["cannotRun"] if job_plan else [], needs)
            seen.read(job_id, problems=problems or None, needs=needs or None, builds=builds or None,
                      plan=job_plan and {k: job_plan.get(k) for k in ("cpus", "memoryLimit", "diskReservation", "cannotRun")})
            if state in ("invalid", "unschedulable", "blocked"):
                # Not started, with nothing of it run and no attempt consumed. Said once, and asked again at the
                # next scan: a prerequisite that is resubmitted releases what it blocked.
                if (job_id, state) not in told:
                    word = "invalid, not run" if state == "invalid" else state
                    print(f"{job_id}: {word}: {why}", flush=True)
                    told.add((job_id, state))
                if state == "invalid":
                    refusals[job_id] = admission_history.decision(job, source, runner.code["digest"], state, why)
                else:
                    decisions[job_id] = {"state": state, "why": why}
                queue.remove((job, path, source))
                continue
            if state == "waiting":
                if (job_id, why) not in told:
                    print(f"{job_id}: waiting: {why}", flush=True)
                    told.add((job_id, why))
                decisions[job_id] = {"state": state, "why": why}
                stuck.append(job_id)
                continue   # it holds nobody up: the jobs after it are looked at
            if (router := storage.Router.from_runner(r)) and (reason := router.wait_reason()):
                seen.read(job_id, storage=reason)
                decisions[job_id] = {"state": "waiting", "why": reason}
                stuck.append(job_id)
                continue
            if drain:
                # It would start, and admission is stopped (`drain`): held where it is, with the reason, until `admit`.
                decisions[job_id] = {"state": "deferred", "why": drain_why(drain)}
                stuck.append(job_id)
                continue
            if job_id not in urgent and (unpermitted := setup_permits.held(permits, job)):
                # The queue withdrew its early setup, or never permitted it. It holds nobody up.
                seen.read(job_id, unpermitted=setup_permits.owner(job) or "no permit named")
                if (job_id, unpermitted) not in told:
                    print(f"{job_id}: deferred: {unpermitted}", flush=True)
                    told.add((job_id, unpermitted))
                decisions[job_id] = {"state": "deferred", "why": unpermitted, "earlyReason": "permit"}
                stuck.append(job_id)
                continue
            if landed and steady and wants_landed:
                # A job waits for the landed code, so nothing new is admitted on the old: what runs ends, then the
                # handover. With no such job the runner goes on admitting and hands over when it is next idle.
                decisions[job_id] = {"state": "deferred", "why": f"the runner hands over to the landed code ({(runner.code['digest'] or '?')[:12]} -> "
                                                                 f"{landed[:12]}) once its {len(runner.running)} running job(s) have ended"}
                continue
            early = job_id in background
            if early and foreground_waiting:
                decisions[job_id] = {"state": "deferred", "why": f"foreground job {foreground_waiting} awaits capacity",
                                     "earlyReason": "foreground"}
                stuck.append(job_id)
                continue
            with runner.lock, assembly_capacity.locked(runner.state):
                # The worker that freed this slot could have passed a replacement
                # since pending() read the queue. Check under the same lock as start.
                if runner.scan and (closed := runner.scan.closed_by(job_id)):
                    seen.read(job_id, closed=closed)
                    queue.remove((job, path, source))
                    continue
                memory = runner.reservation(job, job_plan, source)
                probes = []
                seen.read(job_id, memory=memory, running=seen.at_work(), probes=probes)
                why = runner.fits(job_plan["cpus"], memory, probes=probes)
                if why is None:
                    request = assembly_capacity.demand(job_plan["cpus"], memory, download=download_at_start(job), spool=job_spool(job))
                    budget = assembly_capacity.read(runner.state)
                    shared = {"policy": budget.get("policy")} if budget else None
                    fetch = early and fetches(job)
                    seen.read(job_id, request=request, budget=shared, fetches=fetch)
                    why = (runner.early_fits(budget, request, fetch, probes=probes, seen=shared) if early else
                           assembly_capacity.reason(runner.state, budget, request, seen=shared))
                # The free-disk floor, asked last and only of a job that would start now: in report mode it is logged
                # and started all the same; enforced, it waits as a job does that has no room in memory.
                try:
                    spare = parse_bytes(config["defaults"].get("disk", DEFAULTS["defaults"]["disk"])) if early else None
                    look = runner.disk_look(job_id, job_plan["diskReservation"], spare=spare) if why is None else None
                    seen.read(job_id, disk=look)
                except (storage.Held, OSError) as exc:
                    seen.read(job_id, storageFault=str(exc))
                    decisions[job_id] = {"state": "waiting", "why": "proof storage: " + str(exc)}
                    stuck.append(job_id)
                    continue
                if early and (why or not look or look["held"]):
                    decisions[job_id] = {"state": "deferred", "earlyReason": "capacity" if why else "disk",
                                         "why": why or (look or {}).get("why") or "early setup awaits disk measurement"}
                    stuck.append(job_id)
                    continue
                if look and look["held"] and r["disk_mode"] == "enforce":
                    why = look["why"]
                    runner.disk_log(job_id, look, "deferred")
                if why and assembly_capacity.read(runner.state):
                    seen.read(job_id, shared=True)
                    foreground_waiting = foreground_waiting or job_id
                    decisions[job_id] = {"state": "deferred", "why": why, "resourceWait": True}
                    stuck.append(job_id)
                    continue
                if why and not runner.running and not args.watch:
                    # Nothing of ours holds the room it waits for: only the rest of the machine does.
                    if job_id not in told:
                        print(f"{job_id}: not started: {why}; rerun when there is room, or use --watch to wait", flush=True)
                        told.add(job_id)
                    queue.clear()
                    break
                if why and why != blocked and not runner.running:
                    print(f"{job_id}: waiting: {why}", flush=True)
                blocked = why
                started = False
                if why is None:
                    with runner.permit_claim(job, permits) as current:
                        if not current or (setup_permits.tagged(job) and
                                           (runner.draining() or nudge_time(runner.state) != nudged)):
                            seen.read(job_id, changed="permits" if not current else "queue")
                            decisions[job_id] = {"state": "deferred", "why": "queue changed before the setup job's claim",
                                                 "earlyReason": "refresh"}
                            stuck.append(job_id)
                            continue
                        started = runner.start(job, path, source, job_plan, memory, look, early=early, probes=probes)
                        seen.read(job_id, taken=not started)
                if started:
                    seen.started.append(job_id)
                    last_look = False
                    if look and look["held"]:
                        runner.disk_log(job_id, look, "would-defer")
                    elif look and runner.disk_told.get(job_id) == "deferred":
                        runner.disk_log(job_id, look, "admitted-after-recovery")
                    print(f"{job_id}: started at {source[:12]} ({job_plan['cpus']:g} CPU, limit {fmt_bytes(job_plan['memoryLimit'])}, "
                          f"timeout {fmt_seconds(job_plan['timeout'])})", flush=True)
                    queue.remove((job, path, source))
                elif why:
                    # In priority order: a later job does not overtake one that is waiting for room.
                    decisions[job_id] = {"state": "deferred", "why": why, "resourceWait": True}
                    for later, _, _ in ordered_queue[position + 1:]:
                        decisions.setdefault(later["id"], {
                            "state": "deferred", "why": f"behind {job_id} in the queue's order, which waits for room",
                            **({"earlyReason": "foreground"} if later["id"] in background else {}),
                        })
                    break
        runner.say({**decisions, **refusals})
        seen.save({**decisions, **refusals})
        if observing:
            observing = admission_history.observe(ROOT, refusals, observed)
        if queue and not runner.running and not args.watch and len(stuck) == len(queue):
            # Every job left waits for a prerequisite, and nothing here is running that could be one: this runner
            # has no more to do for them. (With --watch it stays, for a prerequisite that is collected or resolved.)
            if last_look:
                for job_id in stuck:
                    print(f"{job_id}: left waiting: {decisions[job_id]['why']}", flush=True)
                break
            last_scan, last_look = None, True
            continue
        if not runner.running and not queue and not args.watch:
            if last_look:
                break
            last_scan, last_look = None, True  # one more look: a job may have come in since the last one
            continue
        runner.wait_for_worker()
    if cleanup:
        cleanup.stop()
    # Another completion can wake us while the last worker is releasing
    # its claim, after it has left running. Finish that release too.
    for thread in runner.threads:
        thread.join()
    # A one-shot runner can exit before a side workspace's first wait poll.
    # A later runner generation supersedes this record even when it exits abnormally.
    last = {name: item for name, item in refusals.items()
            if item["reason"] in admission_history.INPUT_ERRORS}
    if last:
        write_json(runner.state / "last-admission.json", dict(runner=runner.code["digest"], jobs=last))
    (runner.state / "scheduling.json").unlink(missing_ok=True)   # nobody is deciding any more
    lock.truncate(0)
    lock.flush()
    (runner.state / "runner.json").unlink(missing_ok=True)
    finished = runner.finished
    print(f"finished {len(finished)} job(s)" + (f": {', '.join(finished)}" if finished else "") +
          ("; collect them with: python3 jobs/pipeline.py collect" if finished else ""))
    if selected and not runner.release_passed:
        print(f"No passing rehearsal from this invocation. Inspect python3 jobs/pipeline.py status {selected['id']}", file=sys.stderr)
        return 1
    return 0


def collected_index():
    """The index entry of every collected result in the working copy, by job id (verification/results/index.json
    and each day's): what a view of many jobs needs without opening 1,900 receipts."""
    base, entries = ROOT / RESULTS, {}
    try:
        root = json.loads((base / "index.json").read_text())
    except (OSError, ValueError):
        return entries
    for document in [root] + [base / day / "index.json" for day in root.get("shards", [])]:
        try:
            for entry in (document if isinstance(document, dict) else json.loads(document.read_text())).get("results", []):
                entries[entry["id"]] = entry
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return entries


def result_view(result, where, path=None):
    """What a view says of one result: where it is, and its questions apart, computed here for a result that did
    not keep them."""
    job = (result.get("job") or {}).get("spec") or {}
    blocks = {k: result[k] for k in ("execution", "fulfillment", "timing") if k in result}
    if len(blocks) < 3:
        blocks = lifecycle.facets(job, result, derived=True)
    originals_of = result.get("originals") or {}
    return {"where": where, **({"path": path} if path else {}), "status": result.get("status"), "summary": result.get("summary"),
            **{k: result[k] for k in ("runnerRoles", "pipelineError") if k in result},
            **({"runnerCode": result["runner"]["code"]} if (result.get("runner") or {}).get("code") else {}),
            "attention": result.get("attention") or [], "sourceCommit": result.get("sourceCommit"),
            "startedAt": result.get("startedAt"), "finishedAt": result.get("finishedAt"), "host": (result.get("runner") or {}).get("host"),
            **blocks, **({"downloadWaitSeconds": sum(row.get("downloadWaitSeconds", 0) for row in result["readiness"])}
                        if any("downloadWaitSeconds" in row for row in result.get("readiness", [])) else {}),
            "conclusion": result.get("conclusion"), "declared": result.get("declared"),
            "attempt": {k: (result.get("attempt") or {}).get(k) for k in ("id", "number", "previous")} if result.get("attempt") else None,
            # The occurrences sealed in the private archive, by id: where the originals are, and nothing of them.
            "capture": {"state": "sealed", "attempt": originals_of.get("attempt"), "occurrences": originals_of.get("occurrences")}
            if originals_of else {"state": "none recorded"},
            "collection": result.get("collected")}


def live_claims(directory, *, retain_unreadable=False):
    """Read the claim listing before the spool. A runner can finish between those reads."""
    claims = {}
    if directory.exists():
        for path in directory.iterdir():
            try:
                value = json.loads(path.read_text() or "{}")
                claims[path.name] = value if isinstance(value, dict) else {}
            except FileNotFoundError:
                # A released claim disappears after its result becomes visible.
                # Still report a missing state directory or a broken link.
                if not directory.is_dir() or path.is_symlink():
                    raise
            except ValueError:
                claims[path.name] = {}
            except OSError:
                if not retain_unreadable:
                    raise
                claims[path.name] = {}
    return claims


def collected_detail(job_id, folder, *, with_steps=False):
    """Read a named result once so its summary and any requested steps describe the same attempt."""
    receipt = json.loads((folder / "result.json").read_text())
    if not isinstance(receipt, dict) or receipt.get("id") != job_id:
        raise ValueError(f"expected a receipt for {job_id}")
    steps = receipt.get("steps", [])
    if with_steps and (not isinstance(steps, list) or any(not isinstance(step, dict) or not step.get("name") for step in steps)):
        raise ValueError("invalid receipt steps")
    result = result_view(receipt, "collected", folder.relative_to(ROOT).as_posix())
    return {"result": result, **({"steps": steps} if with_steps else {})}


def lifecycle_view(config, revs, full=(), *, with_steps=False, for_now=False, observer=None):
    """The one view of every job: its admission, its scheduling state with the reason, its claim, its attempts,
    its result and what was collected of it (`itl-job-lifecycle/v1`). `status`, `wait` and the keepers render or
    read this; nothing else decides what state a job is in. `full`: job ids whose collected receipt is opened
    (every other collected job is given from the index). Only include steps for explicitly named jobs when asked.
    The private for_now projection only returns the fields used by factory now, including all open job details.
    An observer supplies pinned heads and a clock. Only the local projection adds decision codes."""
    annotate = observer is not None and not observer.briefing
    state = config["runner"]["state_dir"]
    rev = revs[0]
    diagnostics, available = [], {"queue": "available", "live": "available", "collected": "available", "otherHeads": "available"}
    claims, staged, has_attempts = {}, {}, set()
    local = {}
    try:
        claims = live_claims(state / "claims", retain_unreadable=True)
        local = staged_workspaces.scan(state, full=True, optional=True)
        staged = {key: result for key, result in (local or {}).items() if result is not None}
        # Briefings need the live attempt metadata. The local projection reads retained attempts separately.
        read_attempts = attempts.of
        if observer is None and (state / "attempts").exists():
            has_attempts = {path.name for path in (state / "attempts").iterdir()}
        elif observer is not None and observer.briefing:
            has_attempts, read_attempts = observer.attempts
    except OSError as e:
        available["live"] = f"unavailable: {e}"
    finished = {i for i, r in staged.items() if r.get("status") != "cancelled"}
    collected = layout.results(ROOT)
    index = collected_index()
    try:
        heads = recorded_on_heads() if observer is None else recorded_on_heads(pinned=observer.sides, read_cache=observer.reference)
    except Exception as e:
        heads, available["otherHeads"] = {}, f"unavailable: {e}"
    elsewhere = {i: head for i, head in heads.items() if i not in collected and i not in finished}
    waiting = lambda job_id: job_id not in collected and job_id not in finished and job_id not in claims and job_id not in elsewhere
    try:
        options = {"origins": observer.origins, "last": observer.last} if observer is not None else {}
        if for_now and observer is not None and getattr(observer, "order", None) is not None:
            options["order"] = observer.order, lambda job: job in collected and job not in full and index.get(job) is not None
        queue = queued_jobs(revs, waiting, diagnostics, for_now=for_now, **options)
    except (RuntimeError, OSError) as e:
        # The queue could not be read. That is not an empty queue: whoever asks is told it is unknown.
        queue, available["queue"] = [], f"unavailable: {e}"
    if observer is not None and any(value != "available" for value in available.values()):
        raise RuntimeError("incomplete queue observation")
    pid = runner_pid(state)
    there = workspace_elsewhere()
    runner_away = {k: there[k] for k in ("pid", "root", "running")} if there and there["pid"] and not pid else None
    away = set((runner_away or {}).get("running") or ())
    staged_away = (there or {}).get("finished") or {}
    decided, disk_said, early_setup = {}, None, {}
    said_local, local_notice = _read_scheduling_notice(state, pid)
    if pid and said_local.get("pid") == pid:
        decided = said_local.get("jobs", {})
        disk_said = said_local.get("disk")
        early_setup = said_local.get("earlySetup", {})
    # The runner at work in another workspace is the one that runs this workspace's jobs: what it decided about a job
    # it has not started (not a job of its format, held, no room) is read from its state, where it publishes it. A
    # job it would not read was `queued` with no reason here, and nothing said why it never started (VF-097 item 17).
    away_state = Path(runner_away["root"]) / "verification" / ".state" if runner_away and runner_away.get("root") else None
    decided_away = {}
    said_away, away_notice = _read_scheduling_notice(away_state, runner_away["pid"] if runner_away else None)
    if away_state is not None and said_away.get("pid") == runner_away["pid"]:
        decided_away = said_away.get("jobs", {})
        if not early_setup:
            early_setup = said_away.get("earlySetup", {})
    mine = runner_record(state, pid)
    reads = format_read(pid, mine, runner_away, runner_record(away_state, runner_away["pid"]) if away_state is not None else None)
    previous = {}
    if (not pid and not runner_away and there and there.get("root")
            and (Path(there["root"]) / "verification/.state/last-admission.json").is_file()):
        # Local validation suffices in the runner's own checkout. A newer worker
        # must also surface the last refusal from the checkout that would run it.
        owner = Path(there["root"])
        if owner.resolve() == starting_checkout().resolve():
            previous = admission_history.last(owner / "verification/.state", lambda: code_digest(owner))
    drain = drain_mark(state)
    permits = permits_now(state)
    priorities = (load_priorities(rev, strict=True) if observer is not None else
                  load_priorities(rev) if available["queue"] == "available" else {})
    specs = {job.get("id") or Path(path).stem: job for job, path, _ in queue}
    missing = staged_workspaces.unresolved(there, {*collected, *finished, *heads, *staged_away}, local, ROOT)
    if missing:
        available["staging"] = "unavailable: " + staged_workspaces.locations(missing)
    staging_holds = staged_workspaces.holds(missing, specs)
    statuses = Statuses(state)
    if for_now and available["otherHeads"] == "available":
        # Use the same result locations for prerequisites as for the queue above.
        statuses.heads = heads
    known = scheduling.Known(specs, statuses, set(claims) | away, staged_away=staged_away)
    ordered_queue, _, urgent = setup_permits.order(permits, sorted(queue, key=scheduling.queue_order(priorities)), storage_service_step)
    capture = None if for_now else originals()
    try:    # when each job was written, announced, first seen by a runner and admitted, as recorded (jobs/job_times.py)
        timed, asked_at = job_times.by_job(times_file(state)), iso(observer.at if observer is not None else now())
    except Exception:  # noqa: BLE001
        timed, asked_at = {}, None
    rows, seen = [], set()
    volume = storage.Router.from_runner(config["runner"])
    storage_wait = volume.wait_reason() if volume else None
    for job, path, source in ordered_queue:
        job_id = job.get("id") or Path(path).stem
        seen.add(job_id)
        if for_now and job_id in collected and job_id not in full and index.get(job_id) is not None:
            # A collected pass can clear a still-open failure through a chain of
            # successors. Keep that graph in queue order, without opening attempts.
            rows.append({"id": job_id, "state": "collected", "supersedes": job.get("supersedes"),
                         "result": {"status": index[job_id].get("status")}})
            continue
        row = {**submission_fields(job_id, job), "title": job.get("title"),
               "format": job.get("schema"), "path": path,
               "purpose": job.get("purpose"), "workload": workload_name(job), "case": job.get("case"), "batch": job.get("batch"),
               "labels": job.get("labels") if is_v2(job) else {"capability": job_capabilities(job)},
               "submitted": job.get("submitted") or {}, "supersedes": job.get("supersedes"),
               "supersededBy": sorted(known.superseders.get(job_id, [])), "source": source, "state": None, "why": None,
               "priority": scheduling.priority_of(job, priorities), "priorityReason": (priorities.get(job_id) or {}).get("reason"),
               **({"priorityHeld": True} if scheduling.hold_of(job, priorities) else {}),
               "needs": [], "plan": None, "claim": None, "attempts": [], "result": None,
               **({"resultInputs": job["resultInputs"]} if job.get("resultInputs") else {})}
        if job_id in timed:
            # Before its start: `submittedAt` is the job file's own word (a batch's manifest's `created`), these are
            # the moments as they happened. `waitingSeconds` only while it has not been admitted.
            row["times"] = job_times.shown(timed[job_id], asked_at)
        if job_id in has_attempts:
            row["attempts"] = [{"id": a.id, "number": a.number, "state": a.state(), "status": a.record.get("status"),
                                "startedAt": a.record.get("startedAt"), "finishedAt": a.record.get("finishedAt"),
                                "host": a.record.get("host"), "capture": (a.record.get("capture") or {}).get("state"),
                                "occurrences": (a.record.get("capture") or {}).get("occurrences"),
                                **({k: a.record[k] for k in ("runnerRoles", "pipelineError") if k in a.record}
                                   if job_id in full else {})}
                               for a in read_attempts(state, job_id)]
        reason_code = None
        if job_id in elsewhere:
            change = _CHANGE_OF.get(elsewhere[job_id])    # jj rewrites a working-copy commit when it is described: the change stays
            row.update(state="recorded-elsewhere", why=f"retained result in {elsewhere[job_id][:12]}{f' (jj change {change})' if change else ''}. "
                                                       "Read its admission receipt or await canonical collection. Execution is complete",
                       result={"where": "other-head", "commit": elsewhere[job_id], "change": change})
            if job_id in full:
                row["result"].update(corroborate_result(job_id, elsewhere[job_id], canonical_result_tip()))
        elif job_id in collected:
            entry = index.get(job_id)
            if job_id in full or entry is None:
                try:
                    row.update(collected_detail(job_id, collected[job_id], with_steps=with_steps and job_id in full))
                except (OSError, ValueError) as e:
                    row["result"] = {"where": "collected", "status": None, "problem": f"its receipt cannot be read: {e}"}
            else:
                row["result"] = {"where": "collected", "path": f"{RESULTS}/{Path(entry['result']).parent.as_posix()}", "status": entry.get("status"),
                                 "summary": entry.get("summary"), "attention": entry.get("attention") or [],
                                 "sourceCommit": entry.get("sourceCommit"), "finishedAt": entry.get("finishedAt"), "host": entry.get("host")}
            row["state"] = "collected"
        elif job_id in finished:
            row.update(state="finished", result=result_view(staged[job_id], "staged"))
        elif job_id in claims:
            claim = claims[job_id]
            owner = claim_owner.claim(claim)
            row["claim"] = claim_view(claim, owner)
            if owner.alive is None:
                reason_code = "claim-uncertain"
                row.update(state="running", why=row["claim"]["why"])
            elif owner.alive or pid:
                row["state"] = "running"
            elif job_id in staging_holds:
                reason_code = "staging-unreadable"
                row.update(state="held", why=staging_reason(staging_holds[job_id]), stagingWorkspace=staging_holds[job_id])
            else:
                # The runner that claimed it is gone (killed, a reboot) and none is at work: it is not running, and
                # saying so for ever would keep every keeper waiting. The next runner clears the claim and runs it.
                reason_code = "claim-lost"
                row.update(state="queued", why=f"claimed by a runner that is gone (pid {claim.get('pid')}, {claim.get('at')}, {owner.reason}), with nothing "
                                               "recorded of how it ended: the next runner clears the claim and runs it again")
        elif job_id in away:
            # Claimed by the one runner of this repository, which is at work in another workspace. Its attempt and its
            # staged result are in that workspace's state; here the job is known to be running, and by whom.
            reason_code = "remote-claim"
            row.update(state="running", why=f"claimed by the runner of {runner_away['root']} (pid {runner_away['pid']}): its attempt is in that "
                                            f"workspace's state, and its result comes with the collect made there",
                       claim={"where": "another-workspace", "root": runner_away["root"], "pid": runner_away["pid"], "at": None, "host": None, "alive": True})
        elif job_id in staged_away:
            # It ran there and waits for that workspace's collect: not queued, though nothing of it is on this side yet.
            where = staged_away[job_id].get("root") or there["root"]
            reason_code = "remote-finished"
            row.update(state="finished", why=f"its result is staged in the workspace {where}, whose runner ran it, and comes "
                                             f"with the collect made there",
                       result={"where": "staged-elsewhere", "root": where, **staged_away[job_id]})
        elif later := known.closed_by(job_id):
            row.update(state="superseded", closedBy=later, why=f"{later} asked again for its work and passed")
        elif job_id in staging_holds:
            reason_code = "staging-unreadable"
            row.update(state="held", why=staging_reason(staging_holds[job_id]), stagingWorkspace=staging_holds[job_id])
        elif brief_source.requested(job) and not source:
            if not brief_source.problem(job) and (priority_hold := scheduling.hold_of(job, priorities)):
                reason_code = "priority-hold"
                row.update(state="held", why=f"held in verification/priorities.json: {priority_hold}",
                           heldFor={"kind": "priority-hold", "reason": priority_hold})
            else:
                row.update(state="invalid" if brief_source.problem(job) else "waiting", why=brief_source.waiting(job))
                reason_code = "invalid-brief" if row["state"] == "invalid" else "brief-wait"
        else:
            problems = validate({k: v for k, v in job.items()}, "job.schema.json") or project_problems(job, source)
            try:
                p = None if problems else plan(job, config)
            except ValueError as e:
                p, problems = None, [str(e)]
            builds = []
            needs = []
            if job.get("needs") and not problems:
                check = readiness_answer(config, known, builds, readonly=True) if observer is not None else readiness_answer(config, known, builds)
                needs = scheduling.prerequisites(job, known, check)
            verdict, why = scheduling.decide(job, problems, p["cannotRun"] if p else [], needs)
            if builds:
                row["builds"] = builds
            for published in (decided, decided_away):
                notice = published.get(job_id, {})
                if "spec" in notice and (not admission_history.matches(notice, job, source)
                                         or notice.get("runner") != (reads.get("code") or {}).get("digest")):
                    del published[job_id]
            needed, fields = format_needed(job)
            row["formatNeeded"] = needed
            # A runner that published a decision about the job read it, whatever a record says of its level: only
            # its own refusal (`invalid`) or its own `held` leaves the question of the format open.
            read_it = verdict == "queued" and any(said and said.get("state") not in ("invalid", "held") for said in (decided.get(job_id), decided_away.get(job_id)))
            if verdict in ("queued", "waiting", "blocked") and (priority_hold := scheduling.hold_of(job, priorities)):
                reason_code = "priority-hold"
                verdict, why = "held", f"held in verification/priorities.json: {priority_hold}"
                row["heldFor"] = {"kind": "priority-hold", "reason": priority_hold}
            elif verdict in ("queued", "waiting") and needed > reads["level"] and not read_it:
                fields = list(dict.fromkeys([*fields, *readiness_features(job), *requested_readers(job)]))
                names = f"it needs job format level {needed}" + (f" ({', '.join(fields)})" if fields else "") + f", and {reads['of']} reads level {reads['level']}"
                if reads["handsOver"] and needed <= reads["landedLevel"]:
                    # The line has landed where the runner is, and the runner takes it up by itself: nothing is asked
                    # of anyone, so this is a wait like any other for room.
                    reason_code = "format-handover"
                    verdict = "deferred"
                    why = f"{names}: its checkout's code now reads level {reads['landedLevel']}, and it hands over to that code once nothing is running"
                else:
                    # Its format is of a newer line than the code that runs this repository's jobs: nothing in the queue
                    # is at fault and no wait will see it start. Said with what it needs, whose code it is, and what ends it.
                    reason_code = "job-format"
                    verdict = "held"
                    ends = ("the runner at work hands over to the landed code once this line has landed there" if reads["handsOver"] else
                            "a runner is started from a line that reads it" if not (pid or runner_away) else
                            "the runner at work does not hand over (a line of before 2026-12-03, or `handover = \"off\"`): whoever keeps the queue restarts it "
                            "once its checkout has a line that reads the level")
                    why = (f"{names}: it starts once a runner on a line that reads it looks at the queue ({ends})"
                           + ("; to run it now, ask for it again without the word (`resubmit ID --drop FIELD`)" if fields else ""))
                    row["heldFor"] = {"kind": "job-format", "needs": needed, "fields": fields, "runnerReads": reads["level"]}
            elif verdict == "queued" and (hold := rehearsal_hold(job)):
                reason_code = "operator-rehearsal"
                verdict, why = "held", hold
                row["heldFor"] = {"kind": "operator-rehearsal"}
            elif job_id in decided and (verdict == "queued" or (
                    verdict == "waiting" and decided[job_id].get("state") in ("held", "invalid"))):
                reason_code = "runner-notice"
                verdict, why = decided[job_id].get("state", verdict), decided[job_id].get("why")
            elif job_id in decided_away and (verdict == "queued" or (
                    verdict == "waiting" and decided_away[job_id].get("state") in ("held", "invalid"))):
                reason_code = "remote-notice"
                said = decided_away[job_id]
                verdict, why = said.get("state", verdict), f"{said.get('why')} (said by the runner of {runner_away['root']}, pid {runner_away['pid']})"
            elif (verdict in ("queued", "waiting") and job.get("projectWork") and job_id in previous
                  and admission_history.matches(previous[job_id], job, source)):
                reason_code = "last-refusal"
                prior = previous[job_id]
                verdict, why = "held", f"last runner refused these registered inputs: {prior['why']}"
                row["lastAdmission"] = prior
            elif verdict == "queued" and drain:
                # No runner here says so (one at work defers it, above), and it will not start all the same: the reason is the drain's.
                reason_code = "drain"
                why = drain_why(drain)
            elif verdict == "queued" and job_id not in urgent and (unpermitted := setup_permits.held(permits, job)):
                reason_code = "setup-permit"
                why = unpermitted   # likewise: no runner would start it without its permit
            elif verdict == "queued" and runner_away:
                reason_code = "remote-runner"
                why = f"the runner of {runner_away['root']} (pid {runner_away['pid']}) is at work and has not claimed it: it starts it when it next reads the queue and has room"
            if storage_wait and verdict in ("queued", "deferred", "waiting"):
                reason_code = "storage"
                verdict, why = "waiting", storage_wait
            row.update(state=verdict, why=why, needs=needs,
                       plan={k: p[k] for k in ("cpus", "memoryEstimate", "memoryLimit", "durationEstimate", "timeout")} if p else None)
            if p and p["cannotRun"]:
                row["plan"]["cannotRun"] = p["cannotRun"]
            if job_id in staged:   # stopped before it ended: it runs again, and the attempt is in its history
                row["cancelled"] = result_view(staged[job_id], "staged")
        if annotate:
            row.update(origin=observer.origins[job_id], reason_code=reason_code or row["state"],
                       after_briefs=brief_source.requested(job),
                       lane="urgent" if job_id in urgent else setup_permits.lane(permits, job))
        rows.append(row)
    for job_id in sorted(finished - seen):
        rows.append({"id": job_id, "title": staged[job_id].get("title"), "path": None, "state": "finished",
                     "why": f"its job file is no longer in {rev[:12]}", "result": result_view(staged[job_id], "staged"), "attempts": []})
    for job_id in sorted(set(claims) - seen - finished):
        claim = claims[job_id]            # at work on a job whose file is in no commit of the queue: still work, and the queue is not clear
        owner = claim_owner.claim(claim)
        if owner.alive is not False:
            detail = claim_view(claim, owner)
            rows.append({"id": job_id, "title": None, "path": None, "state": "running", "attempts": [], "result": None,
                         "why": detail.get("why") or f"claimed by a runner at work (pid {claim.get('pid')}), and its job file is not in {rev[:12]}",
                         "claim": detail})
    for item in invalid_files(diagnostics, seen):
        rows.append({"id": item["id"], "title": None, "path": item["path"], "revision": item["revision"], "state": "invalid",
                     "why": f"{item['path']} at {item['revision'][:12]}: {item['problem']}", "attempts": [], "result": None})
    in_queue = seen | {item["id"] for item in diagnostics}
    uncommitted = [i for i in sorted(layout.jobs(ROOT)) if i not in in_queue] if available["queue"] == "available" else []
    for job_id in uncommitted:
        path = layout.find_job(ROOT, job_id)
        try:
            title = json.loads(path.read_text()).get("title")
        except (OSError, ValueError, AttributeError):
            title = None
        rows.append({"id": job_id, "title": title, "path": path.relative_to(ROOT).as_posix() if path else None, "state": "uncommitted",
                     "why": "its file is in the working copy and in no commit of the queue: commit it to queue it", "attempts": [], "result": None})
    # The readiness requests: each key some job that has not started asks for, with who asks and who resolves it.
    by_id = {row["id"]: row for row in rows}
    active_requester = lambda job_id: not scheduling.hold_of({"id": job_id}, priorities) and by_id.get(job_id, {}).get("state") != "superseded"
    requests = {}
    for row in rows:
        for need in row.get("needs") or []:
            if "readiness" in need:
                entry = requests.setdefault(need["readiness"], {"key": need["readiness"], "state": need["state"], "why": need["why"],
                                                                "operation": f"{readiness.FOLDER}/{need['readiness']}.json",
                                                                "wantedBy": [], "resolvers": need.get("resolvers") or []})
                entry["wantedBy"].append(row["id"])
    for entry in requests.values():
        # Unanswered: nothing is ready, nothing is on its way, and nothing has failed. Someone has to admit a resolution.
        entry["unanswered"] = entry["state"] == "waiting" and not entry["resolvers"] and any(active_requester(i) for i in entry["wantedBy"])
    # A request whose operation asks for a source this machine has not been allowed to fetch from: no resolution is
    # admitted for it, and the jobs that wait say what is asked for. Allowing a source is a person's (`sources`).
    asked, commit_of = {}, {row["id"]: row.get("source") for row in rows}       # a row's source: the commit its job was written at
    for entry in requests.values():
        active = [i for i in entry["wantedBy"] if active_requester(i)]
        if entry["state"] == "satisfied" or not active:
            continue
        operation = request_operation(entry["key"], [*(commit_of.get(i) for i in active), *revs])
        lacking = sources_not_allowed(config, entry["key"], operation)
        if not lacking:
            continue
        entry["sourcesNotAllowed"] = lacking
        for ask in lacking:
            row = asked.setdefault(ask["url"], {"url": ask["url"], "for": ask["for"], "readiness": [], "wantedBy": []})
            row["readiness"].append({"key": entry["key"], "title": (operation or {}).get("title")})
            row["wantedBy"] += [i for i in active if i not in row["wantedBy"]]
    for row in rows:
        for need in row.get("needs") or []:
            entry = requests.get(need.get("readiness")) or {}
            if row["state"] == "waiting" and entry.get("unanswered") and entry.get("sourcesNotAllowed"):
                if annotate:
                    row["reason_code"] = "source-permission"
                row["why"] = (f"readiness {entry['key'][:12]} asks for a source this machine has not been allowed to fetch from: "
                              f"{', '.join(a['url'] for a in entry['sourcesNotAllowed'])}. Allowing one is the user's decision: "
                              "`python3 jobs/pipeline.py sources` lists what is asked for, and no resolution is admitted until then")
    # A job that waits for one that cannot start here is not going to start either: it is blocked, and its reason
    # goes back to the first cause. Until nothing changes, for a chain of them.
    changed = True
    while changed:
        changed = False
        for row in rows:
            if row["state"] != "waiting":
                continue
            for need in row.get("needs") or []:
                # The job it waits for, or the last job that resolves the readiness it waits for.
                other = by_id.get(need.get("by") or next(iter(reversed(need.get("resolvers") or [])), None))
                if need["state"] == "waiting" and other and other["state"] in ("unschedulable", "blocked", "invalid", "uncommitted"):
                    if annotate:
                        row["reason_code"] = "dependency-blocked"
                    row.update(state="blocked", why=f"{other['id']} cannot run here ({other['state']}: {other['why']})")
                    changed = True
                    break
                if need["state"] == "waiting" and other and other["state"] == "held":
                    if annotate:
                        row["reason_code"] = "dependency-held"
                    row.update(state="held", why=f"it waits for {other['id']}, which is held: {other['why']}", heldFor={"kind": "prerequisite", "job": other["id"]})
                    changed = True
                    break
    # Every row carries the reason for its state as `reason`, the words `status` prints on the job's line, and for a
    # job that is running here or finished and not collected, which only `status` said (`where_running`, `where_staged`).
    # A reader who asked a blocked row for its `reason` got None: the row said it under `why` alone (2026-12-03).
    for row in rows:
        if row.get("why") is None:
            row["why"] = unsaid_reason(row)
        row["reason"] = row.get("why")
        if annotate and "reason_code" not in row:
            code = "missing-job" if row["state"] in ("running", "finished") else row["state"]
            row.update(reason_code=code, origin=row.get("revision"), lane=None, after_briefs=False)
    counts = {}
    for row in rows:
        counts[row["state"]] = counts.get(row["state"], 0) + 1
    try:
        last_collect = json.loads((state / "last-collect.json").read_text())
    except (OSError, ValueError):
        last_collect = None
    job_attention.annotate(rows, last_collect)
    runner = {"pid": pid, "atWork": bool(pid), "elsewhere": runner_away, "code": (mine or {}).get("code"), "reads": reads,
              "thisCheckout": {"formatLevel": job_format()["level"], "digest": code_digest()},
              "stale": bool(mine) and bool(mine.get("code", {}).get("digest")) and mine["code"]["digest"] != code_digest()}
    sources = {"allowed": list(config["runner"]["fetch_allow"]), "asked": sorted(asked.values(), key=lambda a: a["url"])}
    if for_now:
        report = {"snapshot": {"views": available}, "runner": runner, "drain": drain, "sources": sources,
                  "jobs": [row for row in rows if row["state"] != "collected"]}
        if not annotate:
            return report
    requested = None
    if (finished or observer is not None and staged_away) and (store := repo_store()):
        try:
            requested = (store / COLLECT_THROUGH).stat().st_mtime
        except OSError:
            pass
    if for_now:
        report.update(permits=permits, collectionRequestedAt=requested, collectedNotCommitted=collected_not_committed(state),
                      stagedForRelease=sorted(i for i in staged if (state / "results" / i / AWAITING_ADMISSION).is_file()))
        return report
    idle = None
    if not missing and all(v == "available" for k, v in available.items() if k in ("queue", "live")):
        # Nothing running, nothing that could start, nothing to collect. Unknown when the queue or the state could not be read.
        idle = not any(counts.get(s) for s in ("queued", "deferred", "waiting", "running", "finished"))
    return {
        "schema": lifecycle.SCHEMA, "generatedAt": iso(now()),
        "snapshot": {"revision": rev, "queueHeads": revs, "host": config["runner"]["machine_name"], "stateDir": str(state),
                     "views": {**available, "archive": "available" if capture and capture.available(ROOT) else "off"},
                     # What this view cannot see, said: another machine's runner, another checkout's state directory.
                     "notSeen": ["jobs running on another machine", "another workspace's staged results and attempts (the jobs its runner "
                                 "has claimed are seen: runner.elsewhere)"]},
        # `elsewhere`: the runner of another workspace of this repository, when this one has none (a repository has one).
        # `code`: what the runner at work here recorded of its own code; `reads`: the level of the job format the code
        # reads that runs this repository's jobs, and whose code that is; `thisCheckout`: this checkout's own, which is
        # what a job submitted here is written with. A runner whose code is not its checkout's hands over when idle.
        "runner": {**runner, "notices": {"local": local_notice, "away": away_notice}},
        # Admission stopped for the whole repository (`drain`; `admit` resumes it), or null: running jobs finish, none starts.
        "drain": drain,
        # The early setups the brief queue permits now, as it wrote them (jobs/setup_permits.py), or null: a queued job
        # of any other early setup does not start.
        "setupPermits": permits,
        **({"earlySetup": early_setup} if early_setup else {}),
        "storageWait": storage_wait,    # why no job can start as long as the proof storage isn't usable, or null
        **({"stagingUnreadable": missing} if missing else {}),
        # The free-disk floor as this checkout's settings give it, what is free now, and what the runner at work did
        # about it since it started (null counts when none is at work here).
        "disk": disk_view(config, disk_said),
        "idle": idle,
        "totals": {"unit": "jobs", "of": len(rows), "byState": {s: counts[s] for s in lifecycle.STATES if s in counts},
                   # Preparation apart from what was asked: a resolve job answers no question of a case's.
                   "byPurpose": {p: {s: sum(1 for r in rows if (r.get("purpose") or "verify") == p and r["state"] == s)
                                     for s in lifecycle.STATES if any((r.get("purpose") or "verify") == p and r["state"] == s for r in rows)}
                                 for p in sorted({r.get("purpose") or "verify" for r in rows})},
                   "drillDown": "jobs[].state and jobs[].purpose (a job of the first format is a verify job); `view --state STATE` lists the rows"},
        "priorities": {"uncommittedChanges": available["queue"] == "available" and load_priorities() != priorities},
        # The last collect on this machine: what it collected, and how each hook after it ended. A hook that
        # failed stays here until the next collect, whatever became of the jobs.
        "lastCollect": last_collect and {k: last_collect.get(k) for k in ("at", "collected", "hooks")},
        # Results a collect wrote into this working copy that the latest commit does not hold: owed a commit, and a
        # reading, by whoever keeps the queue (`collect` names them again and gives the message).
        "collectedNotCommitted": collected_not_committed(state),
        # Also wake the keeper after a crash between admission and release.
        **({"collectionRequestedAt": requested} if requested is not None else {}),
        "stagedForRelease": sorted(i for i in staged if (state / "results" / i / AWAITING_ADMISSION).is_file()),
        "readiness": sorted(requests.values(), key=lambda e: e["key"]),
        # What this machine's runner may fetch from, and what a waiting request asks for beside it.
        "sources": sources,
        "jobs": rows,
    }


def disk_view(config, said):
    """The free-disk floor for a view: the mode and the two figures of this checkout's settings, what is free now
    where the runner writes, and from the runner at work how many admissions it reported or deferred since it
    started and since when it holds admission (`said`: the `disk` of its scheduling.json, None with no runner)."""
    r = config["runner"]
    if r["disk_mode"] == "off":
        return {"mode": "off"}
    said = said if isinstance(said, dict) else {}
    return {"mode": r["disk_mode"], "freeBytes": disk_free(r), "floorBytes": r["disk_floor"], "recoverBytes": r["disk_recover"],
            "reported": said.get("reported"), "deferred": said.get("deferred"), "heldSince": said.get("heldSince"),
            "admissions": str(Path(r["state_dir"]) / DISK_ADMISSIONS)}


def view_of(args, *, with_steps=False, for_now=False):
    config = load_config(args)
    try:
        revs = [resolve(args.rev)] if getattr(args, "rev", None) else queue_revs()
        if not revs or not all(revs):
            raise RuntimeError("no commit to read the queue from")
        resolve(revs[0])
    except (RuntimeError, OSError) as e:
        # Not even the queue's commit could be named. What is said is that, and nothing that could pass for a queue.
        return {"schema": lifecycle.SCHEMA, "generatedAt": iso(now()),
                "snapshot": {"revision": None, "queueHeads": [], "host": config["runner"]["machine_name"],
                             "stateDir": str(config["runner"]["state_dir"]),
                             "views": {"queue": f"unavailable: {e}", "live": "not read", "collected": "not read", "otherHeads": "not read",
                                       "archive": "not read"}},
                "runner": {"pid": runner_pid(config["runner"]["state_dir"]), "atWork": bool(runner_pid(config["runner"]["state_dir"])),
                           "elsewhere": runner_elsewhere()},
                "drain": drain_mark(config["runner"]["state_dir"]), "disk": disk_view(config, None),
                "idle": None, "totals": {"unit": "jobs", "of": 0, "byState": {}}, "priorities": {"uncommittedChanges": False},
                "lastCollect": None, "readiness": [], "jobs": []}
    with storage.one_look():
        return lifecycle_view(config, revs, full=set(getattr(args, "ids", None) or []), with_steps=with_steps, for_now=for_now)


ID_MADE = re.compile(r"^(\d{4})(\d{2})(\d{2})-\d{6}-")


def submission_fields(job_id, spec):
    """A resubmission keeps its original id. Both views show the actual date beside it."""
    return {"id": job_id, "submittedAt": (spec.get("submitted") or {}).get("at")}


def submitted_note(job_id, submitted):
    """When a job was submitted, to read beside its id: `submitted 2026-12-02 19:33Z`, and when the id was made on
    another day, that day too. An id is stable: a job made again from a request that was written earlier keeps the
    id the request gives it, so the time an id begins with is when the request was first written, not when this
    job was submitted (the pin job `20261201-170000-...` was submitted at 19:33Z on 2026-12-02, and read as a job
    of the day before). Empty when the job records no submission."""
    at = (submitted or {}).get("at")
    try:
        when = dt.datetime.fromisoformat(str(at).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return ""
    zone = "" if when.tzinfo is None else "Z"
    if when.tzinfo is not None:
        when = when.astimezone(dt.timezone.utc)
    note = f"submitted {when:%Y-%m-%d %H:%M}{zone}"
    made = ID_MADE.match(job_id or "")
    if made and "-".join(made.groups()) != f"{when:%Y-%m-%d}":
        note += f", under an id of {'-'.join(made.groups())}"
    return note


def claim_view(claim, owner):
    pid = claim.get("pid")
    result = {"at": claim.get("at"), "pid": pid if claim_owner.valid_pid(pid) else None,
              "host": claim.get("host"), "alive": owner.alive}
    if owner.alive is None:
        result["why"] = "claim retained because ownership is uncertain: " + owner.reason
    return result


def where_running(claim: dict) -> str:
    """Where a claimed job runs, as `status` says it on the job's line."""
    return claim.get("why") or (f"in the runner of {claim['root']}, pid {claim.get('pid')}" if claim.get("where") else
            f"since {claim.get('at')}, pid {claim.get('pid')}")


def where_staged(result: dict) -> str:
    """Where a finished job's result waits when that is another workspace, as `status` says it after the result's status."""
    return f", staged in {result['root']}: its collect brings it" if result.get("where") == "staged-elsewhere" else ""


def unsaid_reason(row: dict) -> str | None:
    """The reason for a row's state where the view's own decision gave none: a job running under this workspace's
    runner, and one that finished and is not collected. None for a collected result, whose state needs none."""
    if row.get("state") == "running" and row.get("claim"):
        return f"running {where_running(row['claim'])}"
    if row.get("state") == "finished" and row.get("result"):
        return f"finished ({row['result'].get('status')}) and not collected{where_staged(row['result']) or ': a collect records its result'}"
    return None


def legacy_rows(view, *, as_json=False):
    """`status --json` as it was before the view: lines of text by heading. Kept for whoever still reads it; a row
    of a job that will not start as things are carries "; cannot run here:", as an unrunnable one always did."""
    rows = {"pending": [], "running": [], "finished, not collected": [], "recorded on another head": [], "collected": [], "superseded": []}
    rev = view["snapshot"]["revision"] or "?"
    for job in view["jobs"]:
        line = f"{job['id']}  {job.get('title') or ''}"
        note = submitted_note(job["id"], job.get("submitted"))
        if "under an id of" in note:  # the id's own time is of another day: the line says when the job was submitted
            line += f"  ({note})"
        state = job["state"]
        if state == "uncommitted" or (state == "invalid" and "revision" in job):
            continue
        if state == "recorded-elsewhere":
            rows["recorded on another head"].append(f"{line}  (retained result in {job['result']['commit'][:12]}. "
                                                    "The receipt view identifies canonical admission or pending collection)")
        elif state == "collected":
            rows["collected"].append(f"{line}  [{job['result'].get('status')}]")
        elif state == "finished" and job.get("path") is None:
            rows["finished, not collected"].append(f"{job['id']}  (job file no longer in {rev[:12]})")
        elif state == "finished":
            rows["finished, not collected"].append(f"{line}  [{job['result']['status']}{where_staged(job['result'])}]")
        elif state == "running":
            rows["running"].append(f"{line}  ({where_running(job['claim'])})")
        elif state == "superseded":
            rows["superseded"].append(f"{line}  ({job['why']})")
        else:
            p = job.get("plan")
            fit = {"unschedulable": "; cannot run here: ", "invalid": "; cannot run here: not a valid job: ",
                   "blocked": "; cannot run here: blocked: ", "waiting": "; waiting: ", "deferred": "; deferred: ", "held": "; held: ",
                   "queued": "; " if job.get("why") else None}.get(state)
            level, why = job.get("priority"), job.get("priorityReason")
            mark = "[held]  " if (job.get("heldFor") or {}).get("kind") == "priority-hold" else (
                f"[priority {level}{': ' + why if why else ''}]  " if level else "")
            asked = (f"  ({p['cpus']:g} CPU, {fmt_bytes(p['memoryEstimate'])}, ~{fmt_seconds(p['durationEstimate'])}"
                     f" at {(job.get('source') or '?')[:12]})") if p else ""
            # The original JSON response embeds these lines as strings. Only human output changes wording.
            times = job.get("times") or {}
            describe = job_times.legacy_pending if as_json else job_times.said
            waited = f"; {describe(times)}" if times.get("waitingSeconds", 0) >= 60 else ""
            rows["pending"].append(f"{mark}{line}{asked}{fit + job['why'] if fit else ''}{waited}")
    return {**rows, "not committed": [job["id"] for job in view["jobs"] if job["state"] == "uncommitted"]}


def transfer_cases():
    """The cases of the host's transfer scheduler that need judgment (llm-dlc/tools/transfers.py attention): an
    integrity failure, a credential a store refuses, a transfer still failing at its ceiling, a spool near its
    reserve, a published log served as other bytes. No agent runs the scheduler (the user, 2026-12-02): what it
    cannot settle itself is shown here, where the watcher of a run looks. [] when there is none or when the tool is
    not in this checkout. When it cannot be asked, that is itself a case (`unknown`): no answer used to read as none."""
    tool = ROOT / "llm-dlc" / "tools" / "transfers.py"
    if not tool.exists():
        return []
    unasked = lambda why: [{"id": "attention:unasked", "kind": "unknown", "subject": "llm-dlc/tools/transfers.py attention", "since": None,
                            "detail": f"it could not be asked ({why}): whether a transfer needs judgment is not known",
                            "settle": ["python3 llm-dlc/tools/transfers.py attention   # run by hand, it says why"]}]
    try:
        r = subprocess.run([sys.executable, str(tool), "attention", "--json"], capture_output=True, text=True, timeout=60)
        if r.returncode:
            return unasked(f"exit {r.returncode}: {r.stderr.strip()[-200:]}")
        cases = json.loads(r.stdout)
        return cases if isinstance(cases, list) else unasked("its answer is not a list of cases")
    except Exception as e:  # noqa: BLE001  no answer is not "no case"; the queue is still printed
        return unasked(f"{type(e).__name__}: {str(e)[:200]}")


def remote_collection_window(view, row, *, now=None):
    """At most the ordinary batching window. The remote watcher can flush earlier."""
    return batch.collection_window_end({"jobs": [dict(row, result=dict(row["result"], where="staged"))],
                                        "collectionRequestedAt": view.get("collectionRequestedAt")}, now=now)


def collection_states(view, ids):
    """Report runner completion separately from admission. A local file or a scratch head is insufficient."""
    found = {r["id"]: r for r in view["jobs"]}
    files = {}
    for ident in ids:
        row = found.get(ident)
        if row and row["state"] == "collected" and (folder := layout.find_result(ROOT, ident)):
            files[ident] = folder / "result.json"
    admitted = admitted_receipts(files) if files else {}
    deadline = batch.collection_window_end(view)
    statuses = []
    for ident in ids:
        row = found.get(ident) or {"id": ident, "state": "unknown", "why": "no such job in the queue view"}
        result = row.get("result") or {}
        state = row["state"]
        reason = row.get("why") or state
        end = None
        if result.get("problem"):
            state, reason = "unknown", "receipt could not be checked"
        elif state == "collected" and ident in admitted:
            receipt = json.loads(admitted[ident])
            if receipt.get("id") != ident or receipt.get("status") != result.get("status") or not result.get("status"):
                state, reason = "unknown", "admitted receipt does not identify this result"
            else:
                reason = "receipt matches the admitted tree"
        elif state == "recorded-elsewhere" and result.get("admission") == "canonical" and result.get("status"):
            state, reason = "collected", "receipt is on the canonical line"
        elif state in ("collected", "recorded-elsewhere"):
            state, reason = "pending-admission", "receipt has no matching admission yet"
        elif state == "finished":
            reason = "runner finished, awaiting collector"
            end = deadline
            if result.get("where") == batch.STAGED_ELSEWHERE:
                reason = "runner finished in another workspace, awaiting its collector"
                end = remote_collection_window(view, row)
            if end is not None:
                reason += ", batching window ends by " + iso(end)
            else:
                reason += ", no known batching delay"
        elif state in ("queued", "waiting", "deferred") and view.get("drain"):
            state, reason = "held", "queue is draining"
        statuses.append(dict(id=ident, state=state, status=result.get("status"), why=reason,
                             windowEndsBy=iso(end)))
    return statuses


def request_collection():
    """An advisory wake only. No permission to collect or to acknowledge a result."""
    if store := repo_store():
        try:
            (store / COLLECT_THROUGH).touch()
            return True
        except OSError:
            pass
    return False


def wait_rows_known(view, ids):
    """A staging outage alone does not invalidate an observation of independent work."""
    if view["idle"] is not None:
        return True
    if not view.get("stagingUnreadable"):
        return False
    sources = view["snapshot"]["views"]
    if any(sources.get(key) != "available" for key in ("queue", "live")):
        return False
    known = {r["id"] for r in view["jobs"] if not r.get("stagingWorkspace")}
    return all(job in known for job in ids)


def wait_for_collection(args):
    if not math.isfinite(args.timeout) or args.timeout < 0:
        raise SystemExit("collection wait needs a finite non-negative timeout")
    args.ids = list(dict.fromkeys(args.collected))
    start = time.monotonic()
    requested = set()
    while True:
        try:
            view = view_of(args)
            rows = collection_states(view, args.ids)
            states = {r["state"] for r in rows}
            if not wait_rows_known(view, args.ids) or "unknown" in states:
                outcome = "unknown"
            elif states == {"collected"}:
                outcome = "collected"
            elif states.intersection(("blocked", "unschedulable", "invalid", "uncommitted", "held", "superseded")):
                outcome = "held"
            else:
                waiting = {r["id"] for r in rows if r["state"] == "finished"}
                if waiting - requested and request_collection():
                    requested.update(waiting)
                remaining = args.timeout - (time.monotonic() - start)
                if remaining > 0:
                    time.sleep(min(5, remaining))
                    continue
                outcome = "timeout"
        except (RuntimeError, ValueError, OSError, subprocess.SubprocessError):
            rows = [dict(id=i, state="unknown", status=None, why="collection view unavailable",
                         windowEndsBy=None) for i in args.ids]
            outcome = "unknown"
        if args.json:
            print(json.dumps(dict(schema="itl-job-collection-wait/v1", outcome=outcome, jobs=rows,
                                  requested=sorted(requested))))
        else:
            print("collection", outcome)
            for row in rows:
                print(row["id"], row["status"] or row["state"], "·", row["why"])
        return {"collected": 0, "timeout": 3, "unknown": 4, "held": 5}[outcome]


def cmd_status(args):
    view = view_of(args)
    if ids := vars(args).get("ids"):
        found = {r["id"]: r for r in view["jobs"]}
        selected = [found.get(i, {"id": i, "state": "unknown", "why": "no job in this queue view"}) for i in ids]
        try:
            collection = collection_states(view, ids)
        except (RuntimeError, ValueError, OSError, subprocess.SubprocessError):
            collection = [dict(state="unknown", why="collection view unavailable") for _ in ids]
        for row, status in zip(selected, collection):
            if row["state"] in ("finished", "collected", "recorded-elsewhere"):
                row["collection"] = status
        if args.json:
            print(json.dumps({"jobs": selected}, indent=2))
        else:
            for row in selected:
                result = row.get("result") or {}
                latest = next(iter(reversed(row.get("attempts", []))), {})
                print(f"{row['id']}  {row['state']}  {result.get('status') or row.get('why') or ''}")
                if row.get("collection"):
                    print("  " + row["collection"]["why"])
                for observation in row.get("operationalReasons", []):
                    print(f"  {observation['level']}: {observation['reason']} ({observation['source']})")
                if details := attempts.describe(result.get("runnerRoles") or latest.get("runnerRoles")):
                    print("  " + details)
                elif code := result.get("runnerCode"):
                    print(f"  job source {result['sourceCommit'][:12]}, recorded runner {(code.get('commit') or 'unknown')[:12]} (format {code['formatLevel']}). This receipt predates per-role recording.")
                if failure := result.get("pipelineError"):
                    print(f"  {failure['stage']}: {failure['exception']} ({result.get('path') or result_rel(row['id'])}/{failure['record']})")
                elif failure := latest.get("pipelineError"):
                    print(f"  {failure['stage']}: {failure['exception']} in attempt {latest['id']} (status --json includes its traceback)")
        return int(any(r["state"] == "unknown" for r in selected))
    rows = legacy_rows(view, as_json=args.json)
    not_committed = rows.pop("not committed")
    unknown = [f"{name}: {said}" for name, said in view["snapshot"]["views"].items() if said.startswith("unavailable")]
    transfers = transfer_cases()
    drain, floor = view.get("drain"), view.get("disk") or {"mode": "off"}
    if args.json:
        print(json.dumps({**rows, "not committed": not_committed, **({"unknown": unknown} if unknown else {}),
                          "operationalReasons": [reason for job in view["jobs"] for reason in job.get("operationalReasons", [])],
                          **({"transfers": transfers} if transfers else {}), **({"draining": drain} if drain else {})}, indent=2))
        return 0
    if unknown:
        print("NOT READ, so what follows is not the whole queue: " + "; ".join(unknown))
    if drain:
        by = drain.get("by") or {}
        print(f"draining since {drain.get('at') or '?'}" + (f" ({drain['reason']})" if drain.get("reason") else "")
              + (f", asked by {by.get('who') or by.get('user')}" if by.get("who") or by.get("user") else "")
              + ": running jobs finish and no new job starts; `python3 jobs/pipeline.py admit` resumes admission")
    runs = view.get("runner") or {}
    if runs.get("reads") and (runs["reads"]["level"] != (runs.get("thisCheckout") or {}).get("formatLevel") or runs.get("stale")):
        print(f"job format: {runs['reads']['of']} reads level {runs['reads']['level']}; this checkout writes level {runs['thisCheckout']['formatLevel']}"
              + ("; the runner's code is not its checkout's any more: it hands over when nothing is running" if runs.get("stale") else "")
              + ". A job that needs a higher level than the runner reads is held, and says so below")
    if floor["mode"] != "off":
        counted = floor["deferred"] if floor["mode"] == "enforce" else floor["reported"]
        print(f"disk: {fmt_bytes(floor['freeBytes'])} free, floor {fmt_bytes(floor['floorBytes'])}, recovery target {fmt_bytes(floor['recoverBytes'])}, "
              f"mode {floor['mode']}; " + ("no runner is at work here to count admissions" if counted is None else
                                           f"{counted} admission(s) " + ("deferred" if floor["mode"] == "enforce" else "that would have been deferred")
                                           + " since the runner started")
              + (f"; admission is held for disk since {floor['heldSince']}" if floor.get("heldSince") and floor["mode"] == "enforce" else ""))
    heavy = readiness.oversized(ROOT)
    if heavy:
        # A receipt its resolution wrote with every entry of a long archive listed (before 2026-12-04, or by a runner
        # of such a line): no commit takes it, and landed over, jj records it as a change to the receipt (VF-103).
        print(f"{len(heavy)} readiness receipt(s) here are over {readiness.RECEIPT_MAX_BYTES >> 20} MiB, which no commit should take "
              "(one that lists every entry of a long archive): " + ", ".join(f"{h.name[:12]} ({h.stat().st_size:,} bytes)" for h in heavy)
              + ". `python3 jobs/readiness.py slim` says what it would do with each, and `slim --apply` brings it to the form that names "
                "its lists by digest, the original kept whole in the store first: do it before a line that holds the receipt lands here")
    if transfers:
        print(f"{len(transfers)} transfer case(s) need judgment (`python3 llm-dlc/tools/transfers.py attention` says what would settle each): "
              + "; ".join(f"{c['kind']}: {c['subject']}" for c in transfers[:5]) + (" ..." if len(transfers) > 5 else ""))
    try:
        proposed = proposed_sources()
    except Exception:  # noqa: BLE001  (a status that cannot read the store still prints the queue)
        proposed = []
    if proposed:
        print(f"{len(proposed)} source(s) fetched from outside the list wait for a person's answer: " +
              ", ".join(r["folder"] for r in proposed) + " (`pipeline.py sources`)")
    for name, lines in rows.items():
        if name in ("collected", "superseded") and not args.all:
            print(f"{name}: {len(lines)}" + ("  (--all lists them)" if lines else ""))
            continue
        print(f"{name}: {len(lines)}")
        for l in lines:
            print("  " + l)
    for job in view["jobs"]:
        if job["state"] == "invalid" and "revision" in job:
            print(f"not a job: {job['why']}")
    if not_committed:
        print(f"not committed, so not runnable yet: {', '.join(not_committed)}")
    if view["priorities"]["uncommittedChanges"]:
        print(f"{PRIORITIES} has uncommitted changes: the runner reads it from {view['snapshot']['revision'][:12]}, so commit them first")
    hooks = [h for h in (view.get("lastCollect") or {}).get("hooks") or [] if h.get("exitCode")]
    for job in view["jobs"]:
        for observation in job.get("operationalReasons", []):
            if observation["level"] == "action" and observation["reason"] in ("collection-hook", "observation-unavailable"):
                print(f"needs attention: {job['id']} {observation['reason']} ({observation['source']})")
    for hook in hooks:
        print(f"the last collect's hook failed, and nothing has run it since: {hook['command']}: exit {hook['exitCode']}")
    if view.get("collectedNotCommitted"):
        print(f"collected, and in no commit yet: {', '.join(view['collectedNotCommitted'])} (`collect` names them again with the "
              "message for their commit)")
    for ask in (view.get("sources") or {}).get("asked") or []:
        print(f"a source is asked for that this machine may not fetch from, and the user decides (`pipeline.py sources`): {ask['url']}, "
              f"{ask['for']}, for {', '.join(ask['wantedBy'])}")
    return 0


def batch_view(args, name):
    """What became of every row of a batch: its map, with each job's state from the one view."""
    document = batch.read_map(ROOT, name)
    if document is None:
        sys.exit(f"no batch {name!r} here ({batch.FOLDER}/{name}.json); the batches: {', '.join(batch.maps(ROOT)) or 'none'}")
    view = view_of(args)
    seen = batch.view(document, {job["id"]: job for job in view["jobs"]}, drain_why(view["drain"]) if view.get("drain") else None)
    seen["snapshot"], seen["idle"], seen["runner"] = view["snapshot"], view["idle"], view["runner"]
    if view.get("stagingUnreadable"):
        seen["rowsKnown"] = wait_rows_known(view, (row["job"] for row in seen["rows"]))
    return seen


def cmd_batch(args):
    """A batch, row by row (`itl-job-batch-view/v1` with --json): each row's current job, its state and reason, its
    result, and the jobs the row had before. Without a name, the batches there are."""
    if not args.name:
        for name, document in batch.maps(ROOT).items():
            print(f"{name}  {len(document['rows'])} row(s)  {document.get('title') or ''}")
        return 0
    seen = batch_view(args, args.name)
    if args.json:
        print(json.dumps(seen, indent=2, ensure_ascii=False))
        return 0 if seen["idle"] is not None else 4
    totals = seen["totals"]
    print(f"batch {seen['batch']}: {totals['of']} row(s); " + ", ".join(f"{n} {s}" for s, n in totals["byState"].items()) +
          ("; results: " + ", ".join(f"{n} {s}" for s, n in totals["byStatus"].items()) if totals["byStatus"] else "") +
          ("" if seen["settled"] else f"; {len(seen['unsettled'])} row(s) not settled" + (f", {len(seen['held'])} of them held" if seen["held"] else "")))
    for row in seen["rows"]:
        before = f"  (after {', '.join(h['job'] + ' ' + (h['status'] or h['state']) for h in row['history'][:-1])})" if len(row["history"]) > 1 else ""
        print(f"  {row['row']:<12} {row['state']:<14} {row['status'] or '-':<14} {row['job']}{before}" + (f"  {row['why']}" if row["why"] else "")
              + (f"  (held: {row['held']})" if row.get("held") and row["held"] != row["why"] else "")
              + (f"  (download capacity wait {row['downloadWaitSeconds']:.3f}s)" if "downloadWaitSeconds" in row else "")
              + (f"  (not collected yet: its outputs are in no commit; the collect of {row['awaitsCollect']} brings them)" if row.get("awaitsCollect") else ""))
    return 0


def wait_for_batch(args):
    """Block until every row of the batch is settled: it has a result this working copy can read, or it will not
    start as things are (blocked, unschedulable, invalid). Exit 0 then; 3 when --timeout came first; 4 when the
    queue could not be read; and 5, `held`, as soon as every row that is left is held: it will not start until
    someone acts outside the queue (a runner of a newer line, a drain lifted), and each says what it waits for. A
    wait over held rows used to stay open to its timeout: two of them kept a finished run's cycle open for hours."""
    start = time.monotonic()
    requested = None
    while True:
        seen = batch_view(args, args.batch)
        known = seen.get("rowsKnown", seen["idle"] is not None)
        # Only a real waiter that can progress by collecting needs an early flush.
        # Use one shared timestamp. No paths or content from a sibling are trusted.
        awaits = tuple(sorted(r["job"] for r in seen["rows"] if r.get("awaitsCollect")))
        if (awaits and awaits != requested and known
                and all(r["state"] in batch.SETTLED or r.get("held") for r in seen["rows"])
                and request_collection()):
            requested = awaits
        outcome = "unknown" if not known else "settled" if seen["settled"] else "held" if seen["allHeld"] else \
            "timeout" if time.monotonic() - start >= args.timeout else None
        if outcome:
            if args.json:
                print(json.dumps({"schema": "itl-job-batch-wait/v1", "outcome": outcome, "batch": seen["batch"], "totals": seen["totals"],
                                  "unsettled": seen["unsettled"], "held": seen["held"], "runner": seen["runner"],
                                  "rows": [{k: row.get(k) for k in ("row", "job", "state", "status", "why", "held", "awaitsCollect")} for row in seen["rows"]]}))
            else:
                totals = seen["totals"]
                print(f"batch {seen['batch']}: {outcome}: " + ", ".join(f"{n} {s}" for s, n in totals["byState"].items()) +
                      (f"; not settled: {' '.join(seen['unsettled'][:20])}" if seen["unsettled"] else ""))
                for row in seen["rows"] if outcome in ("held", "settled") else []:
                    if row["row"] in seen["held"]:
                        print(f"  {row['row']}: {row['job']} is held: {row['held']}")
                    elif row["state"] in ("blocked", "unschedulable", "invalid"):       # the rest of what will not start, with its reason
                        print(f"  {row['row']}: {row['job']} will not start ({row['state']}): {row['why']}")
                for row in seen["rows"] if outcome == "timeout" else []:
                    if row.get("awaitsCollect"):
                        print(f"  {row['row']}: {row['job']} has finished and is not collected yet (staged in {row['awaitsCollect']})")
            return {"settled": 0, "timeout": 3, "unknown": 4, "held": 5}[outcome]
        time.sleep(min(5, max(1, args.timeout / 20)))


def cmd_view(args):
    """The lifecycle view as JSON (`itl-job-lifecycle/v1`): every job with its state and the reason, its attempts
    and its result. Ids open their collected receipts in full; --state, --case and --batch keep the rows asked for
    (the totals stay the whole queue's). Exit 4 when the queue or this machine's state could not be read: what is
    printed then is not the queue, and says so."""
    view = view_of(args)
    keep = lambda job: ((not args.ids or job["id"] in args.ids) and (not args.state or job["state"] in args.state)
                        and (not args.case or job.get("case") in args.case)
                        and (not args.batch or (job.get("batch") or {}).get("id") in args.batch))
    shown = [job for job in view["jobs"] if keep(job)]
    if args.ids or args.state or args.case or args.batch:
        view["shown"] = {"of": len(view["jobs"]), "rows": len(shown)}
    view["jobs"] = shown
    print(json.dumps(view, indent=2, ensure_ascii=False))
    return 0 if view["idle"] is not None else 4


def cmd_prioritize(args):
    """Set, hold, clear or list the queue's priorities in verification/priorities.json (committed, read by the runner at
    the same commit as the jobs). A priority or hold set here overrides the job's own."""
    path = ROOT / PRIORITIES
    document = json.loads(path.read_text()) if path.exists() else {}
    jobs = document.setdefault("jobs", {})
    if not args.ids:
        for job_id, entry in sorted(jobs.items(), key=lambda kv: (kv[1].get("held") is True, -kv[1].get("priority", 0), kv[0])):
            mark = "HELD" if entry.get("held") is True else f"{entry['priority']:>4}"
            print(f"{mark}  {job_id}  {entry.get('reason', '')}")
        return 0
    if args.clear and (getattr(args, "hold", False) or args.priority is not None):
        sys.exit("use either --clear or --priority/--hold")
    known = {j.get("id") for j, _, _ in committed_jobs(default_rev(), lambda _: False)} | set(layout.jobs(ROOT))
    unknown = [i for i in args.ids if i not in known]
    if unknown and not args.clear:
        sys.exit(f"no such job: {', '.join(unknown)}")
    for job_id in args.ids:
        if args.clear:
            jobs.pop(job_id, None)
        elif getattr(args, "hold", False):
            if not args.reason:
                sys.exit("give --reason TEXT with --hold")
            jobs[job_id] = {"priority": -1 if args.priority is None else args.priority, "held": True, "reason": args.reason, "at": iso(now())}
        else:
            if args.priority is None or not args.reason:
                sys.exit("give --priority N and --reason TEXT, --hold and --reason TEXT, or --clear")
            jobs[job_id] = {"priority": args.priority, "reason": args.reason, "at": iso(now())}
    document["jobs"] = dict(sorted(jobs.items()))
    write_json(path, {"description": "The verification queue's priorities, by job id; higher runs first, and a "
                      "priority here overrides the job's own. Set with: python3 jobs/pipeline.py prioritize",
                      "jobs": document["jobs"]})
    action = "cleared" if args.clear else "held" if getattr(args, "hold", False) else "set"
    print(f"{action} {len(args.ids)} job(s) in {PRIORITIES}; commit it so the runner sees it")
    return 0


def collects_own():
    """The places in this folder that the job tools write and no person or agent writes by hand: the results and
    their indexes, the jobs (a resubmitted one is the collector's own), the priorities, the batches' maps, the
    readiness records and the test observations."""
    return (RESULTS, JOBS, PRIORITIES, batch.FOLDER, readiness.FOLDER, f"{HERE}/test-costs")


def cmd_commit_paths(args):
    """What a commit of collected results holds, one path a line, for `sync.py commit --only`: the places in this
    folder that the job tools write (collects_own), what the hooks regenerated after those results were collected (collect_hooks), and the outputs
    applied for each result that is not committed yet, wherever they are. Anything else changed in the working
    copy is another session's, and a commit of these paths alone leaves it where it is.

    Until 2026-12-04 this named the folder whole, and whatever a session had written anywhere in it went into the
    queue keeper's commit of results: an advisor's note in the findings page did, that day. The page was then left
    out while it had a change; the rest of the folder (its README, a case's or a setup's files a session is at
    work on, a run's own scripts) was still named. Now nothing hand-written is. The findings page is named with
    --findings, by the session that wrote in it."""
    own = collects_own()
    paths, pending = [*own], []
    proc = run_quiet(["jj", "diff", "--name-only", HERE], cwd=ROOT) if (ROOT / ".jj").exists() and shutil.which("jj") \
        else run_quiet(["git", "status", "--porcelain", "--untracked-files=all", HERE], cwd=ROOT)
    names = [line.split()[-1] for line in proc.stdout.splitlines() if line.strip()]
    if getattr(args, "findings", False):
        paths.append(FINDINGS_PAGE)
    elif FINDINGS_PAGE in names:
        print(f"{FINDINGS_PAGE} has a change and is left out: no collect writes it. If the change is yours, name it "
              f"too (`commit-paths --findings`)", file=sys.stderr)
    changed = {Path(n).parent for n in names if (layout.result_id_of(n) or ("", ""))[1] == "result.json"}
    for folder in sorted(changed):
        try:
            applied = (json.loads((ROOT / folder / "result.json").read_text()).get("collected") or {}).get("applied") or []
        except (OSError, ValueError):
            continue
        pending += applied
        paths += [a for a in applied if a not in paths and not any(a == p or a.startswith(p + "/") for p in own)]
    if pending:     # a collect that applied nothing ran no hook
        hooks = collect_hooks(load_config(args), pending)
        paths += [p for p in hook_outputs(hooks) if p not in paths]
        for command in unclaimed(hooks):
            print(f"no job type of this checkout says what {command!r} writes after a collect, so nothing of it is named here", file=sys.stderr)
    print("\n".join(paths))
    return 0


def legacy_attempt(state_dir: Path, job_id: str) -> int:
    """The attempt that a run directory of before 2026-11-27 (STATE/runs/ID, shared by every run of a job) was
    sealed as, by the marker its sealing left; 0 when it has none."""
    try:
        return int(json.loads((Path(state_dir) / "runs" / job_id / ".captured").read_text()).get("attempt") or 0)
    except (OSError, ValueError, TypeError):
        return 0


def open_archive():
    """The archive's journal on this machine (llm-dlc/tools/artifacts.py), or None where nothing captures."""
    capture = originals()
    arts = capture.tool(ROOT) if capture else None
    try:
        return arts.Archive() if arts else None
    except Exception:
        return None


def collected_receipt(job_id: str) -> dict | None:
    folder = layout.find_result(ROOT, job_id)
    try:
        return json.loads((folder / "result.json").read_text()) if folder else None
    except (OSError, ValueError):
        return None


def staged_attempt(state_dir: Path, job_id: str):
    """The attempt whose result is staged and not collected: its id, or its number for a runner of before attempts
    had ids, or None when nothing is staged."""
    try:
        staged = json.loads((Path(state_dir) / "results" / job_id / "result.json").read_text())
    except (OSError, ValueError):
        return None
    return (staged.get("attempt") or {}).get("id") or (staged.get("originals") or {}).get("attempt") or "unnumbered"


NEVER_CAPTURED = "outputs-never-captured"   # the rule a prune names when it releases such an attempt


class Settled:
    """What `prune` asks of the repository about a job whose attempt has an outputs original that was never there
    to capture: whether the job's result is committed, and which later job supersedes it. Asked only when such an
    attempt comes up, and each question once: an ordinary prune starts no git process for it."""

    def __init__(self):
        self._rev, self._known, self._committed = None, None, {}

    def committed(self, job_id) -> str | None:
        """The latest commit (its first 12 characters) when its tree holds the job's result.json, else None: a
        result that a collect wrote into the working copy and no commit holds yet is not committed."""
        if job_id not in self._committed:
            at = None
            try:
                if self._rev is None:
                    self._rev = default_rev()
                folder = layout.find_result(ROOT, job_id)
                rel = (folder / "result.json").relative_to(ROOT).as_posix() if folder else None
                listed = git("ls-tree", "-r", "--name-only", self._rev, "--", rel, check=False) if rel else None
                if listed is not None and listed.returncode == 0 and rel in listed.stdout.split("\n"):
                    at = self._rev[:12]
            except (RuntimeError, OSError, ValueError):
                at = None           # what cannot be asked is not known to be committed
            self._committed[job_id] = at
        return self._committed[job_id]

    def superseder(self, job_id) -> str | None:
        """A committed job that supersedes this one, directly or through another (the first of them), else None.
        The jobs are the queue's: those of the latest commit here and of every other workspace's (queue_revs)."""
        if self._known is None:
            try:
                specs = {job.get("id") or Path(path).stem: job for job, path, _ in queued_jobs(queue_revs(), lambda _job_id: False, [])}
            except (RuntimeError, OSError, ValueError):
                specs = {}
            self._known = scheduling.Known(specs, {})
        line = self._known.line(job_id)
        return line[1] if len(line) > 1 else None


def verified(states: dict, occurrences: dict, job_id: str, number: int | None, never_captured=None) -> str | None:
    """Why these sealed originals do not let their source go, or None when every one is this job's, this attempt's
    and read back from the store. `never_captured()` answers for an outputs original the archive recorded as
    `missing_input` (the declared outputs never appeared, so there was nothing to seal and nothing will ever be
    verified): None when the attempt may go all the same, else why it stays. Without it such an original pins the
    attempt, as it did for every caller until 2026-12-03 (VF-097 item 2)."""
    for name, occurrence in sorted(occurrences.items()):
        known = states.get(occurrence)
        if known is None:
            return f"the archive here does not know its {name} original ({occurrence})"
        if known["job"] != job_id or (known["attempt"] is not None and number is not None and known["attempt"] != number):
            return f"its {name} original ({occurrence}) is recorded for another job or attempt"
        if known["state"] == "missing_input" and name == "outputs" and never_captured is not None:
            refused = never_captured()
            if refused:
                return refused
            continue    # nothing of it was ever there: the other originals decide
        if known["state"] != "remote_verified":
            return f"its {name} original is {known['state'] if known['state'] != 'locally_sealed' else 'sealed here'}, not yet verified in the store"
    return None


def attempt_refusal(attempt, receipt, staged, states, unarchived=False, settled=None, rule=None) -> str | None:
    """Why an attempt's work directory stays, or None when `prune` may remove it: the job's result is collected,
    the collected receipt is of this attempt or of a later one, the original sealed from *this* attempt's work
    directory is verified in the store with the attempt's other originals, and the folder is still what was
    sealed. The latest original of the job's work directory being verified says nothing of a later attempt whose
    capture failed, which is what was asked until 2026-11-27.

    One original need not be verified (VF-097 item 2, 2026-12-03): the outputs of a job that never wrote them. The
    archive records such an original as `missing_input`, which no transfer ever changes, so the attempt stayed for
    ever: seven failures of about 2.1 GB each were deleted by hand on 2026-12-01. With `settled` (`Settled`), it
    goes when the job's result is committed and a later job supersedes it, every other rule here holding as
    before; `rule` (a list) then takes the words for that, and the refusal says which of the two is missing."""
    record = attempt.record
    if attempt.state() == "running":
        return "its runner is at work"
    if receipt is None:
        return "its job's result is not collected"
    if staged is not None and staged in (attempt.id, attempt.number):
        return "its result is staged and not collected yet"
    of_receipt = receipt.get("attempt") or {}
    number = of_receipt.get("number") or (receipt.get("originals") or {}).get("attempt")
    if of_receipt.get("id") != attempt.id and (number is None or attempt.number >= number):
        return "the collected receipt is of another attempt, and not of a later one"
    capture = record.get("capture") or {}
    if record.get("status") == "passed":
        return None  # not an original: the logs, the outputs and the diff are what a passed job's attempt keeps
    if capture.get("state") == "off":
        return None if unarchived else "nothing captured originals when it ran: `prune --unarchived` removes it all the same"
    if capture.get("state") not in ("sealed", "recovered"):
        return f"its originals are not sealed ({capture.get('state') or 'no record'}): `recover` seals them"
    occurrences = capture.get("occurrences") or {}
    if "workdir" not in occurrences:
        return "no original of its work directory was sealed"
    if of_receipt.get("id") == attempt.id and ((receipt.get("originals") or {}).get("occurrences") or {}).get("workdir") not in (None, occurrences["workdir"]):
        return "the collected receipt names another original of the work directory"
    released = []

    def never_captured():
        at, later = settled.committed(attempt.job), settled.superseder(attempt.job)
        if at and later:
            released.append(f"{NEVER_CAPTURED}: result committed at {at}, superseded by {later}")
            return None
        lacking = ([] if at else ["its job's result is in no commit yet"]) + ([] if later else ["no later job supersedes it"])
        return f"its outputs original is missing_input (the outputs were never there to capture), and {' and '.join(lacking)}: kept"

    refused = verified(states, occurrences, attempt.job, attempt.number, never_captured if settled is not None else None)
    if refused:
        return refused
    was = (capture.get("fingerprints") or {}).get("work")
    now_ = attempts.fingerprint(attempt.work_dir)
    if not was or not now_ or was["sha256"] != now_["sha256"]:
        return "its work directory is not what was sealed: it changed since"
    if rule is not None:
        rule.extend(released)
    return None


def legacy_refusal(state_dir: Path, job_id: str, receipt, staged, states) -> str | None:
    """The same for a work directory of before attempts had folders (STATE/work/ID, reused by every run of its job):
    the bytes on disk are tied to the collected receipt's attempt by the marker its sealing left in the job's run
    directory, which a later run would have cleared."""
    if (state_dir / "claims" / job_id).exists():
        return "a runner holds its job"
    if receipt is None:
        return "its job's result is not collected"
    if staged is not None:
        return "a result of its job is staged and not collected yet"
    originals_ = receipt.get("originals") or {}
    occurrence = (originals_.get("occurrences") or {}).get("workdir")
    if not occurrence:
        return "the collected receipt names no original of the work directory"
    if legacy_attempt(state_dir, job_id) != originals_.get("attempt"):
        return "nothing ties the folder to the attempt the receipt names (its run directory's seal is of another attempt, or gone)"
    return verified(states, {"workdir": occurrence}, job_id, originals_.get("attempt"))


def prune_workdirs(state_dir: Path, archive=None, dry_run: bool = False, unarchived: bool = False, kept: list | None = None,
                   settled=None, rules: dict | None = None) -> list[tuple[str, int]]:
    """Remove the work directories kept for jobs that did not pass once they are of no more use here. One goes only
    when the job's result is collected and the original sealed from that very attempt's work directory is verified
    in the store, so that `artifacts.py fetch` restores it (`attempt_refusal`, `legacy_refusal`). (attempt or job
    id, bytes) for each, removed unless DRY_RUN; `kept` takes (id, why) for each that stays. Without an archive
    nothing sealed is known to be verified, and only what was never an original goes. A failed setup batch kept
    ~2 GB a job (about 80 GB for one 49-job batch on 2026-11-27).

    `rules` takes, by attempt id, the rule an attempt went by when it is not the ordinary one: an outputs original
    that was never there to capture, for a job whose result is committed and which a later job supersedes
    (`attempt_refusal`). `settled` answers those two questions; by default the repository does (`Settled`)."""
    state_dir = Path(state_dir)
    archive = archive if archive is not None else open_archive()
    settled = settled if settled is not None else Settled()
    gone, receipts = [], {}

    def receipt_of(job_id):
        if job_id not in receipts:
            receipts[job_id] = collected_receipt(job_id)
        return receipts[job_id]

    def states_of(occurrences):
        try:
            return archive.occurrence_states(list(occurrences)) if archive is not None and occurrences else {}
        except Exception:
            return {}

    for attempt in attempts.every(state_dir):
        if attempt.record.get("storage"):
            if kept is not None:
                kept.append((attempt.id, "registered storage: review and release through the storage plan"))
            continue
        if not attempt.work_dir.is_dir():
            continue
        receipt = receipt_of(attempt.job)
        occurrences = ((attempt.record.get("capture") or {}).get("occurrences") or {}).values()
        rule = []
        why = attempt_refusal(attempt, receipt, staged_attempt(state_dir, attempt.job), states_of(occurrences), unarchived, settled, rule)
        if why:
            if kept is not None:
                kept.append((attempt.id, why))
            continue
        size = (attempts.fingerprint(attempt.work_dir) or {}).get("bytes", 0)
        if rule and rules is not None:
            rules[attempt.id] = rule[0]
        if not dry_run:
            attempt.release("work", "pruned: its job's result is collected, and "
                            + (f"its outputs were never there to capture ({rule[0]}); its other originals are verified in the store" if rule else
                               "its originals are verified in the store" if attempt.record.get("status") != "passed"
                               and (attempt.record.get("capture") or {}).get("state") != "off" else "it holds no original"))
        gone.append((attempt.id, size))
    work = state_dir / "work"
    for folder in sorted(p for p in work.iterdir() if p.is_dir()) if work.is_dir() else []:
        job_id = folder.name
        receipt = receipt_of(job_id)
        occurrence = (((receipt or {}).get("originals") or {}).get("occurrences") or {}).get("workdir")
        why = legacy_refusal(state_dir, job_id, receipt, staged_attempt(state_dir, job_id), states_of([occurrence] if occurrence else []))
        if why:
            if kept is not None:
                kept.append((job_id, why))
            continue
        size = sum(f.stat().st_size for f in folder.rglob("*") if f.is_file() and not f.is_symlink())
        if not dry_run:
            shutil.rmtree(folder, ignore_errors=True)
        gone.append((job_id, size))
    return gone


def cmd_prune(args):
    config = load_config(args)
    kept, rules = [], {}
    gone = prune_workdirs(config["runner"]["state_dir"], dry_run=args.dry_run, unarchived=args.unarchived, kept=kept, rules=rules)
    total = sum(n for _, n in gone)
    if args.json:
        print(json.dumps({"schema": "itl-job-prune/v1", "dryRun": args.dry_run, "bytes": total,
                          # why: the rule a removal went by when it is not the ordinary one (null: collected, and verified in the store)
                          "removed": [{"id": name, "bytes": n, "why": rules.get(name)} for name, n in gone],
                          "kept": [{"id": name, "why": why} for name, why in kept]}, indent=2))
        return 0
    for name, n in gone:
        print(f"{'would remove' if args.dry_run else 'removed'} {name}: {n / 2**30:.1f} GiB" + (f"  ({rules[name]})" if name in rules else ""))
    if args.why:
        for name, why in kept:
            print(f"kept {name}: {why}")
    print(f"{len(gone)} kept work director{'y' if len(gone) == 1 else 'ies'}, {total / 2**30:.1f} GiB"
          + (" (dry run)" if args.dry_run else " freed")
          + (f"; {len(kept)} stay" + ("" if args.why else " (--why says why each)") if kept else "")
          + (f"; {len(rules)} of them by the rule for outputs that were never there to capture" if rules else "")
          + ("" if gone else ": none is both collected and verified in the store yet"))
    return 0


def recover(state_dir: Path, dry_run: bool = False) -> list[dict]:
    """Seal what an attempt left that nothing sealed: an attempt whose runner died, one whose capture failed, a run
    directory of before attempts had folders, a staged result that a collect set aside. Each is sealed where it is
    and stays there (`prune` releases it later, by its own rule). One row for each thing looked at that needed it:
    what, and whether it is sealed now. Does nothing where nothing captures originals."""
    capture, state_dir = originals(), Path(state_dir)
    if not capture or not capture.available(ROOT):
        return []
    done = []
    for attempt in attempts.every(state_dir):
        state, held = attempt.state(), (attempt.record.get("capture") or {}).get("state")
        if state not in ("interrupted", "finished") or held not in ("pending", "failed"):
            continue
        row = {"what": "attempt", "id": attempt.id, "job": attempt.job, "state": state, "sealed": False}
        done.append(row)
        if dry_run:
            continue
        try:
            result = json.loads((attempt.folder / "result.json").read_text())
        except (OSError, ValueError):
            result = None
        errors = []
        sealed = capture.sealed_run(
            ROOT, state_dir, attempt.record.get("spec") or {"id": attempt.job}, attempt.number, attempt.record.get("source"),
            attempt.run_dir, attempt.work_dir if attempt.work_dir.is_dir() else None, result, attempt_id=attempt.id, errors=errors,
            status="complete" if state == "finished" else "partial",
            why="sealed by recover: " + ("its capture failed when it ran" if state == "finished" else
                                         "the attempt did not finish, and its runner sealed nothing"))
        if state == "interrupted" and attempt.record.get("state") == "running":
            attempt.save(state="interrupted", interruptedSeenAt=attempts.now())
        if sealed:
            attempt.captured("recovered", sealed["occurrences"], number=sealed["attempt"])
            row.update(sealed=True, occurrences=sealed["occurrences"])
        else:
            attempt.captured("failed", error=errors[-1] if errors else "see capture.log")
            row["error"] = errors[-1] if errors else None
    runs = state_dir / "runs"
    for run_dir in sorted(p for p in runs.iterdir() if p.is_dir()) if runs.is_dir() else []:
        job_id = run_dir.name
        if (state_dir / "claims" / job_id).exists() or (run_dir / ".captured").exists() or not any(run_dir.iterdir()):
            continue
        row = {"what": "run directory", "id": job_id, "job": job_id, "sealed": False}
        done.append(row)
        if dry_run:
            continue
        source = (collected_receipt(job_id) or {}).get("sourceCommit")
        work, errors = state_dir / "work" / job_id, []
        made = capture.rescue_legacy(ROOT, state_dir, job_id, source, run_dir, work if work.is_dir() else None, errors)
        row.update(sealed=made is not None, occurrences=made or {}, **({"error": errors[-1]} if errors else {}))
    aside = state_dir / "uncaptured"
    for folder in sorted(p for p in aside.iterdir() if p.is_dir()) if aside.is_dir() else []:
        if (folder / ".captured").exists():
            continue
        job_id = folder.name.rsplit("-", 1)[0]
        row = {"what": "result set aside", "id": folder.name, "job": job_id, "sealed": False}
        done.append(row)
        if dry_run:
            continue
        errors = []
        occurrence = capture.set_aside(ROOT, state_dir, folder, job_id, errors)
        row.update(sealed=occurrence is not None, occurrences={"result": occurrence} if occurrence else {},
                   **({"error": errors[-1]} if errors else {}))
    return done


def recover_kept_outputs(state_dir: Path, dry_run: bool = False) -> list[dict]:
    """Seal the outputs that receipts say were kept and that this working copy holds while no commit does (their
    paths are ignored, or they are over the commit's limit: VF-080). One row a job."""
    capture = originals()
    if not capture or not capture.available(ROOT):
        return []
    audit = records.load("jobs_audit", Path(__file__).resolve().parent / "audit.py")
    check = audit.Audit(ROOT, default_rev())
    check.read_specs()
    check.read_receipts()
    check.check_artifacts()
    jobs, done = {}, []
    for gap in check.gaps:
        if gap["kind"] == "artifact-not-committed" and gap["what"] == "kept output" and not gap.get("occurrence") \
                and (ROOT / gap["path"]).is_file():
            jobs.setdefault(gap["id"], []).append(gap["path"])
    for job_id, paths in sorted(jobs.items()):
        folder = layout.find_result(ROOT, job_id)
        marker = Path(state_dir) / "recovered-outputs" / job_id
        if folder is None or marker.exists():
            continue
        row = {"what": "kept outputs", "id": job_id, "job": job_id, "files": len(paths), "sealed": False}
        done.append(row)
        if dry_run:
            continue
        receipt, errors = check.receipts[job_id][1], []
        occurrence = capture.kept_outputs(ROOT, state_dir, job_id, folder, receipt.get("sourceCommit"),
                                          (receipt.get("originals") or {}).get("attempt"), errors)
        if occurrence:
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.write_text(json.dumps({"occurrence": occurrence, "files": len(paths), "at": iso(now())}) + "\n")
        row.update(sealed=bool(occurrence), occurrences={"outputs": occurrence} if occurrence else {},
                   **({"error": errors[-1]} if errors else {}))
    return done


def cmd_recover(args):
    config = load_config(args)
    state = config["runner"]["state_dir"]
    capture = originals()
    if not capture or not capture.available(ROOT):
        print("nothing captures originals here (no archive tool, or ITL_ORIGINALS_OFF): nothing to recover into")
        return 0
    done = recover(state, args.dry_run) + (recover_kept_outputs(state, args.dry_run) if args.kept_outputs else [])
    if args.json:
        print(json.dumps({"schema": "itl-job-recovery/v1", "dryRun": args.dry_run, "recovered": done}, indent=2))
        return 0 if args.dry_run or all(r["sealed"] for r in done) else 1
    for row in done:
        said = "would seal" if args.dry_run else "sealed" if row["sealed"] else "NOT sealed"
        print(f"{said}: {row['what']} {row['id']}" + (f" ({row['files']} file(s))" if row.get("files") else "")
              + (f": {row['error']}" if row.get("error") else ""))
    left = [r for r in done if not r["sealed"]] if not args.dry_run else []
    print(f"{len(done)} thing(s) that nothing had sealed" + (" (dry run)" if args.dry_run else
          f"; {len(done) - len(left)} sealed now" + (f", {len(left)} still only on this machine (the state directory's capture.log says why)" if left else "")))
    return 1 if left else 0


def cmd_collect(args):
    config = load_config(args)
    state = config["runner"]["state_dir"]
    receipts = []
    with batch.immutable.checkout_lock(repo_store() or state), batch.immutable.publication_lock(state):
        if getattr(args, "keeper", False) and (not args.keep_staged or not args.ids or args.reindex):
            raise ValueError("keeper collection requires an exact nonempty selection with --keep-staged")
        if getattr(args, "take_out", False):
            held_back.take_out(sys.modules[__name__], config, everything=True)
            print("{}" if args.json else "Results that no commit has are out of the checkout. The next collect writes them again.")
            return 0
        apart = held_back.jobs(ROOT, state, args.ids or uncollected(state)) if getattr(args, "release_staged", False) else held_back.take_out(sys.modules[__name__], config)
        if getattr(args, "keeper", False):
            keeper_scope(state, set(args.ids))
        status = collect_locked(args, config, receipts, apart)
    # Pin the receipts under the collection locks. Verify supplemental
    # evidence and contact the journal only after releasing both locks.
    if receipts:
        try:
            import job_events
            rows = list(job_events.collection_events(ROOT, receipts))
            if rows:
                job_events.append_collection(job_events.destination(ROOT), rows)
        except Exception as exc:
            print(f"results collected, ITL observation gap ({type(exc).__name__})", file=sys.stderr)
    return status


def uncommitted_results():
    """The files below the results' folder that no commit has as they are. A new file that is gone again is none of them: jj lists it in
    Git's index without its contents, and Git calls it deleted until jj looks again. What somebody staged has its contents there."""
    dirty = git("--no-optional-locks", "status", "--porcelain=v1", "-z", "--no-renames",
                "--untracked-files=all", "--", RESULTS).stdout.split("\0")
    nowhere = {entry[3:] for entry in dirty if entry.startswith(" D ") and not os.path.lexists(ROOT / entry[3:])}
    if nowhere:
        nowhere.difference_update(git("ls-tree", "-r", "-z", "--name-only", "HEAD", "--", RESULTS).stdout.split("\0"))
    return [entry[3:] for entry in dirty if entry and entry[3:] not in nowhere]


def uncommitted_indexes():
    return [path for path in uncommitted_results() if path.endswith("/index.json") and not layout.result_id_of(path)]


def keeper_scope(spool, selected):
    """The shared index cannot safely publish another collector's pending receipt."""
    owed = set(collected_not_committed(spool))
    if owed - selected:
        raise ValueError("another collection has pending receipts outside the selection")
    generated = []
    for path in uncommitted_results():
        found = layout.result_id_of(path)
        if found and found[0] in selected:
            continue
        if found and found[1] == "result.json":
            raise ValueError("unrelated uncommitted receipt would enter the shared result index")
        if not found and path.endswith("/index.json"):
            generated.append(path)
    if generated:
        # An interrupted keeper may already have generated these exact bytes.
        expected = result_indexes() if owed else {}
        for path in generated:
            if path not in expected or (ROOT / path).read_text() != json.dumps(expected[path], indent=2, ensure_ascii=False) + "\n":
                raise ValueError("an uncommitted result index needs inspection before collection")


def keeper_inventory(report, spool):
    """Freeze the receipt, outputs and generated files of exactly this collection.

    Never expand a shared folder from commit-paths. The keeper validates these
    hashes again when transferring the scope to its immutable writer snapshot.
    """
    paths = set()
    for row in report["collected"] + report["uncommitted"]:
        job = row["id"]
        dest = layout.find_result(ROOT, job)
        src = spool / "results" / job
        receipt = dest / "result.json"
        result = json.loads(receipt.read_bytes())
        if result.get("id") != job:
            raise ValueError("collected job identity changed")
        paths.update((receipt, dest.parent / "index.json", ROOT / RESULTS / "index.json"))
        stage = src / "result.json"
        if stage.is_file() and result["collected"].get("staged") != sha256(stage.read_bytes()):
            raise ValueError("collected and staged receipts disagree")
        if result.get("pipelineError"):
            paths.add(dest / "pipeline-error.json")
        if result.get("changesDiff"):
            paths.add(dest / result["changesDiff"])
        logs = src / "logs" if stage.is_file() else dest / "logs"
        paths.update(dest / "logs" / p.relative_to(logs) for p in logs.rglob("*") if p.is_file())
        outputs = {o["path"]: o for o in result.get("outputs", [])}
        for name in row["applied"]:
            if sha256((ROOT / name).read_bytes()) != outputs[name]["sha256"]:
                raise ValueError("an applied output changed during collection")
            paths.add(ROOT / name)
        for name in result["collected"].get("kept", []) + result["collected"].get("conflicts", []):
            if outputs[name].get("change") != "deleted":
                paths.add(dest / "outputs" / name)
    commands = {r["command"] for r in report["hooks"] if r["exitCode"] == 0}
    paths.update(ROOT / p for p in hook_outputs(commands) if (ROOT / p).is_file())
    names = {p.relative_to(ROOT).as_posix(): p for p in sorted(paths)}
    # An applied output the repository ignores and does not track (a setup's
    # `out/` reports) stays on disk for its reader. No commit can hold it, so
    # the writer's snapshot would never match an inventory that names it.
    local = ignored_untracked(names)
    return {name: sha256(p.read_bytes()) for name, p in names.items() if name not in local}


def ignored_untracked(names):
    """The given paths that Git ignores and does not track, as the working copy's snapshot leaves them out."""
    if not names:
        return set()
    r = subprocess.run(["git", "check-ignore", "-z", "--stdin"], cwd=ROOT, input="\0".join(names).encode(),
                       capture_output=True)
    if r.returncode not in (0, 1):
        raise ValueError("git check-ignore failed: " + r.stderr.decode(errors="replace").strip()[-300:])
    return set(filter(None, r.stdout.decode().split("\0")))


COSTS_HOOK = "python3 lib/tools/test_costs.py estimate"    # the runner's own, after a collect of test timings


def collect_hook(command):
    """What the job type that knows this command of `after_collect` says of it (its COLLECT_HOOKS), or None where none here does."""
    for name in workload_names():
        if (adapter := workload(name)) and command in adapter.COLLECT_HOOKS:
            return adapter.COLLECT_HOOKS[command]
    return None


def unclaimed(commands):
    """The commands whose files nobody here can name: a hook of a job type that this checkout lacks, or one of the machine's own."""
    return [command for command in commands if command != COSTS_HOOK and collect_hook(command) is None]


def hook_outputs(commands):
    for command in commands:
        yield from ("lib/tests/costs.json",) if command == COSTS_HOOK else (collect_hook(command) or {}).get("writes", ())


def collect_hooks(config, applied):
    hooks, named = [], config["runner"]["after_collect"]
    if named is None:
        named = [command for name in workload_names() if (adapter := workload(name)) for command in adapter.COLLECT_HOOKS]
    for command in dict.fromkeys(named):
        elsewhere = (collect_hook(command) or {}).get("notFor", ())
        if not applied or not all(path.startswith(elsewhere) for path in applied):
            hooks.append(command)
    if any(path.startswith("verification/test-costs/observations/") for path in applied):
        hooks.append(COSTS_HOOK)
    return hooks


def regenerate(config, applied, say=lambda text: None):
    """Run what makes files again from the outputs APPLIED, and return how each command ended."""
    rows = []
    for command in collect_hooks(config, applied):
        proc = subprocess.run(command, shell=True, cwd=ROOT, text=True, capture_output=True)
        rows.append({"command": command, "exitCode": proc.returncode,
                     **({"output": (proc.stdout + proc.stderr)[-2000:]} if proc.returncode else {})})
        say(f"after collect: {command}: exit {proc.returncode}")
        if proc.returncode:
            say((proc.stdout + proc.stderr)[-2000:])
        elif unclaimed([command]):
            # The keeper commits what it can name. What this one wrote stays in the checkout, so say it, also beside --json.
            rows[-1]["outputs"] = "unknown"
            print(f"no job type of this checkout says what {command!r} writes: no commit of these results names it", file=sys.stderr)
    return rows


def collect_locked(args, config, receipts, apart=frozenset()):
    """APART are the jobs that a held result keeps back (held_back.py): their staged copies stay as they are."""
    if getattr(args, "reindex", False):
        write_index()
        repaired = batch.rebuild_views(ROOT, sys.modules[__name__])
        if (ROOT / "verification/test-costs/observations").is_dir() and (ROOT / "lib/tools/test_costs.py").is_file():
            subprocess.run([sys.executable, str(ROOT / "lib/tools/test_costs.py"), "estimate"], cwd=ROOT, check=True,
                           stdout=subprocess.DEVNULL)
        print(json.dumps({"rebuilt": "result indexes", "batchMaps": repaired}))
        return 0
    state = config["runner"]["state_dir"] / "results"
    ids = sorted(p.name for p in state.iterdir() if (p / "result.json").exists()) if state.exists() else []
    if args.ids:
        ids = [i for i in ids if i in set(args.ids)]
    else:  # a cancelled job runs again; collect it only by name
        ids = [i for i in ids if json.loads((state / i / "result.json").read_text()).get("status") != "cancelled"]
    say = (lambda *a, **k: None) if args.json else print   # with --json the report is the one thing printed
    if getattr(args, "release_staged", False):
        return release_admitted(args, ids, state, config, say, apart)
    if apart.intersection(ids):
        ids = [i for i in ids if i not in apart]
        say(f"what a person has to look at first is left out ({held_back.numbers(ROOT)})")
    keep_requested = bool(getattr(args, "keep_staged", False))
    report = {"schema": "itl-job-collect/v1", "at": iso(now()), "collected": [], "already": [], "uncommitted": [], "hooks": [], "commit": None}
    if keep_requested:
        report["stagedKept"] = []
    # What an earlier collect wrote into the working copy and no commit holds yet: this collect says it again, so
    # that whoever commits after it (the keeper) commits, reads and triages those results too.
    owed = collected_not_committed(config["runner"]["state_dir"], forget=True)
    if not ids and not owed:
        print(json.dumps(report, indent=2)) if args.json else print("nothing to collect")
        return 0
    applied_any, lines, fresh = False, [], []
    matched_local = set()
    outcomes = {}
    tally = {"applied": 0, "none": 0, "kept": 0, "conflicts": 0}
    for job_id in ids:
        src = state / job_id
        keep_staged = keep_requested or (src / AWAITING_ADMISSION).is_file()
        if keep_staged:
            (src / AWAITING_ADMISSION).touch()
            report.setdefault("stagedKept", [])
        result = json.loads((src / "result.json").read_text())
        dest = layout.new_result(ROOT, job_id)  # beside its job: flat for a flat job, in the day's shard for a sharded one
        capture = originals()
        staged_digest = sha256((src / "result.json").read_bytes())
        if already_collected(dest, staged_digest):
            # An earlier collect wrote this very result and was stopped before it released the staged one (after
            # its files were written, or after they were committed). The tree keeps what it has, to the byte, so
            # nothing is published a second time; only the release is left to do.
            kept_result = json.loads((dest / "result.json").read_text())
            if capture and not (src / COLLECTED_MARK).exists():  # stopped between writing the result and sealing it
                capture.after_collect(ROOT, config["runner"]["state_dir"], job_id, dest, kept_result)
            note_collected(config["runner"]["state_dir"], job_id)    # in the tree, by a collect stopped before it could say so
            if keep_staged:
                (src / COLLECTED_MARK).write_text(iso(now()) + "\n")
                report["stagedKept"].append(job_id)
                report["already"].append({"id": job_id, "status": kept_result["status"], "released": False})
                say(f"{job_id}: {kept_result['status']}: was collected before; keeping staged copy until committed")
            else:
                released = release_staged(capture, config, job_id, src, dest, kept_result, result)
                report["already"].append({"id": job_id, "status": kept_result["status"], "released": bool(released)})
                if released:
                    say(f"{job_id}: {kept_result['status']}: was collected before; its staged result is released now")
                else:
                    say(f"{job_id}: {kept_result['status']}: was collected before; its staged result is set aside, not sealed")
            continue
        run_dir = recorded_run_dir(config["runner"]["state_dir"], result)
        sealed = capture.before_collect(ROOT, config["runner"]["state_dir"], job_id, src, dest, result, run_dir) if capture else True
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True)
        if (src / "logs").is_dir():
            shutil.copytree(src / "logs", dest / "logs")
        if result.get("pipelineError"):
            write_json(dest / "pipeline-error.json", result["pipelineError"])
        diff_kept = keep_diff(src / "changes.diff", dest, result) if (src / "changes.diff").exists() else None
        applied, conflicts, kept, before = [], [], [], {}
        apply = result["status"] == "passed"
        for out in result["outputs"]:
            rel = out["path"]
            if out["change"] == "deleted":
                kept.append(rel)
                continue
            new = (src / "outputs" / rel).read_bytes()
            current_path = ROOT / rel
            current = current_path.read_bytes() if current_path.exists() else None
            before[rel] = None if current is None else sha256(current)
            source = show(result["sourceCommit"], rel)
            if not apply:
                kept.append(rel)
            elif current == new:
                # If the checkout receipt disappears, matching bytes alone cannot tell us who put them there.
                if current != source:
                    matched_local.add(job_id)
                applied.append(rel)
            elif current == source and not current_path.is_symlink():
                # A retry must see either the source or the whole output, never a partial local edit.
                replace_file(current_path, new, mode=current_path.stat().st_mode & 0o777 if current is not None else None)
                applied.append(rel)
            else:
                conflicts.append(rel)
            if rel in kept or rel in conflicts:
                keep = dest / "outputs" / rel
                keep.parent.mkdir(parents=True, exist_ok=True)
                keep.write_bytes(new)
        result["collected"] = {"at": iso(now()), "applied": applied, "conflicts": conflicts, "kept": kept, "before": before,
                               "why": None if apply else f"not applied: the job {result['status']}",
                               # The staged result this was collected from: a collect run again on the same
                               # bytes finds its work done (already_collected).
                               "staged": staged_digest}
        if diff_kept:
            result["collected"]["changesDiff"] = diff_kept
        if conflicts:
            result["attention"].append(f"{len(conflicts)} output(s) changed in the working copy since the job's commit and were "
                                       "not applied (kept under outputs/): rerun the job on the newer commit")
        if "$schema" in result:
            result["$schema"] = schema_ref(dest / "result.json", "result.schema.json", result.get("schema") == RESULT_SCHEMA_V2)
        write_json(dest / "result.json", result)
        if config["runner"]["disk_mode"] != "off":
            # Where the job's disk use ends (VF-099: measured through collection): what its result takes in the
            # checkout, and what its attempt still holds on this machine. Written once more with the two figures,
            # before anything seals the collected result; a collect stopped in between leaves a result without them.
            try:
                result["collected"]["disk"] = {"resultBytes": disk.used(dest),
                                               "retainedBytes": retained_after_prune(config, result)}
                write_json(dest / "result.json", result)
            except Exception as e:  # noqa: BLE001  a measurement never fails a collect
                result["collected"].pop("disk", None)
                print(f"({job_id}: its disk use was not measured: {e})", file=sys.stderr)
        note_collected(config["runner"]["state_dir"], job_id)    # in the tree from here on, and owed a commit
        if capture:
            capture.after_collect(ROOT, config["runner"]["state_dir"], job_id, dest, result)
        (src / COLLECTED_MARK).write_text(iso(now()) + "\n")  # written and sealed: only the release is left
        if keep_staged:
            report["stagedKept"].append(job_id)
        elif not held_back.jobs(ROOT, config["runner"]["state_dir"], [job_id]):    # held since this collect began: its staged copy stays
            release_staged(None, config, job_id, src, dest, result, result, sealed)
        fresh.append(job_id)
        outcomes[job_id] = collect_outcome(job_id, result)
        applied_any = applied_any or bool(applied)
        tally["applied"] += bool(applied)
        tally["none"] += not result["outputs"]
        tally["kept"] += bool(result["outputs"]) and not apply
        tally["conflicts"] += bool(conflicts)
        lines.append(f"{job_id}: {result['summary']}" + (f" Applied {len(applied)} output(s)." if applied else "") +
                     (f" {len(conflicts)} output(s) not applied: changed since the job's commit." if conflicts else ""))
        report["collected"].append({"id": job_id, "status": result["status"], "applied": applied, "conflicts": conflicts, "kept": kept,
                                    "fulfillment": (result.get("fulfillment") or {}).get("state"),
                                    "conclusion": (result.get("conclusion") or {}).get("verdict"), "attention": result["attention"]})
        say(f"{job_id}: {result['status']}: applied {len(applied)}, conflicts {len(conflicts)}, kept {len(kept)}")
    write_index()
    earlier = []
    for job_id in collected_not_committed(config["runner"]["state_dir"]):
        if keep_requested and args.ids and job_id not in args.ids:
            continue
        if job_id in outcomes:
            continue
        try:
            kept_result = json.loads((layout.find_result(ROOT, job_id) / "result.json").read_text())
        except (OSError, ValueError, TypeError):
            continue
        if not isinstance(kept_result, dict):
            continue
        was = kept_result.get("collected") or {}
        earlier.append(job_id)
        outcomes[job_id] = collect_outcome(job_id, kept_result)
        applied_any = applied_any or bool(was.get("applied"))       # what regenerates from them may never have run
        report["uncommitted"].append({"id": job_id, "status": kept_result.get("status"), "applied": was.get("applied") or [],
                                      "conflicts": was.get("conflicts") or [], "attention": kept_result.get("attention") or []})
        say(f"{job_id}: {kept_result.get('status')}: collected before, and in no commit yet")
    if applied_any:
        # What regenerates from the outputs applied. Its outcome is its own: the results are collected whatever it
        # exits with, and a hook that failed is said, kept (STATE/last-collect.json) and shown by `status` and
        # `view` until a later collect runs it again.
        report["hooks"] = regenerate(config, [path for r in report["collected"] + report["uncommitted"] for path in r.get("applied", [])], say)
    if fresh or earlier:
        told = ([collect_totals(tally, len(fresh)) + " " + " ".join(lines)] if fresh else []) + \
               ([f"{len(earlier)} result(s) were written into the working copy by an earlier collect that no commit followed, and are "
                 f"recorded with this one: {', '.join(earlier)}."] if earlier else [])
        report["commit"] = {"summary": collect_subject(outcomes), "body": " ".join(told)}
        say("\nFor the commit message (python3 llm-dlc/tools/sync.py commit -m ... -m ...):")
        say(f"  {report['commit']['summary']}")
        say("  " + report["commit"]["body"])
    else:
        say("\nNo result is new: every one here was collected before, by a collect that was stopped before it "
            "released them. What it wrote is in the working copy as it left it.")
    if fresh or report["hooks"]:
        destination = config["runner"]["state_dir"] / "last-collect.json"
        prior = json.loads(destination.read_text()) if destination.is_file() else {}
        ids = [row["id"] for row in report["collected"]]
        write_json(destination, {"at": report["at"], "collected": ids, "hooks": report["hooks"],
                                 "generated": held_back.generated(sys.modules[__name__], report, prior, owed),
                                 "matchedLocal": sorted(matched_local | set(prior.get("matchedLocal", ())).intersection(owed)),
                                 "hookIncidents": job_attention.hooks(prior, ids, report["hooks"], report["at"])})
    try:  # earlier failures' kept work directories whose originals have since been read back from the store
        # Not where the runner is told to keep every one (keep_workdirs = "always"): that is said for a reason, and
        # a collect is not the one to undo it. `pipeline.py prune` is a person's own word, and still removes them.
        never = {}
        pruned = [] if config["runner"]["keep_workdirs"] == "always" else prune_workdirs(config["runner"]["state_dir"], rules=never)
    except Exception as e:  # never fails a collect
        pruned = []
        print(f"(kept work directories not pruned: {e})", file=sys.stderr)
    if pruned:
        say(f"\nremoved {len(pruned)} kept work director{'y' if len(pruned) == 1 else 'ies'} of failed jobs, "
            f"{sum(n for _, n in pruned) / 2**30:.1f} GiB: collected, and their originals remote_verified"
            + (f" ({len(never)} of them with outputs that were never there to capture: result committed, and superseded)" if never else ""))
    if args.json:
        report["pruned"] = {"workDirectories": len(pruned), "bytes": sum(n for _, n in pruned)}
        if keep_requested:
            report["inventory"] = keeper_inventory(report, config["runner"]["state_dir"])
        print(json.dumps(report, indent=2, ensure_ascii=False))
    if os.environ.get("ITL_EVENT_CLI"):
        try:
            import job_events
            receipts.extend(job_events.pin_collection(ROOT, report, layout))
        except Exception as exc:
            print(f"results collected, ITL observation gap ({type(exc).__name__})", file=sys.stderr)
    return 0


def retained_after_prune(config, result) -> int | None:
    """What the collected attempt's folder holds on this machine once this collect is done: what it holds now,
    less its work directory when the prune that ends the collect removes it. The collected result is written and
    sealed before that prune and is not rewritten after it, so the prune's own rule is asked here, just before
    (`attempt_refusal`, with this result as the receipt the prune will find): an original the store verifies in
    the moment between the two is the one case where the figure is too high. None when the attempt's folder is
    not on this machine (a result staged by another one)."""
    state_dir = config["runner"]["state_dir"]
    named = (result.get("attempt") or {}).get("folder")
    if not named or not Path(named).is_dir():
        return None
    held = disk.used(named)
    attempt = attempts.find(state_dir, (result.get("attempt") or {}).get("id") or "")
    if attempt and attempt.record.get("storage"):
        return disk.used(attempt.folder, attempt.bulk)
    if attempt is None or not attempt.work_dir.is_dir() or config["runner"]["keep_workdirs"] == "always":
        return held
    occurrences = list(((attempt.record.get("capture") or {}).get("occurrences") or {}).values())
    archive = open_archive() if occurrences else None
    try:
        states = archive.occurrence_states(occurrences) if archive is not None else {}
    except Exception:  # noqa: BLE001
        states = {}
    finally:
        if archive is not None and hasattr(archive, "close"):
            archive.close()
    return held - disk.used(attempt.work_dir) if attempt_refusal(attempt, result, None, states) is None else held


COLLECTED_MARK = ".collected"  # in a staged result: its collected form is written and sealed, and it only waits to go
AWAITING_ADMISSION = ".awaiting-admission"
NOT_COMMITTED = "collected-not-committed.json"   # in the state: the results a collect wrote into the tree, until a commit holds them


def note_collected(state_dir, job_id):
    """Note that a collect wrote this job's result into the working copy. A collect ends there, and the commit is
    someone else's (the keeper's, a session's): when that someone is stopped first, the next collect finds nothing
    staged and says nothing, and the results would lie in the working copy with nobody told (finding C3 of the review
    of 2026-11-28). The note is what the next collect, the view and the keeper read."""
    path = Path(state_dir) / NOT_COMMITTED
    try:
        noted = [i for i in json.loads(path.read_text()) if isinstance(i, str)]
    except (OSError, ValueError, TypeError):
        noted = []
    if job_id not in noted:
        replace_file(path, (json.dumps([*noted, job_id]) + "\n").encode())


def collected_not_committed(state_dir, forget=False):
    """The results a collect here wrote into the working copy that the latest commit does not hold, by job id, in
    the order they were collected. `forget`: also drop from the note what is committed by now or is gone."""
    path = Path(state_dir) / NOT_COMMITTED
    try:
        noted = [i for i in json.loads(path.read_text()) if isinstance(i, str)]
    except (OSError, ValueError, TypeError):
        return []
    files = {}
    for job_id in noted:
        folder = layout.find_result(ROOT, job_id)
        if folder and (folder / "result.json").exists():
            files[job_id] = folder / "result.json"
    committed = admitted_receipts(files)
    owed = [job for job in files if job not in committed]
    if forget and owed != noted:
        if owed:
            replace_file(path, (json.dumps(owed) + "\n").encode())
        else:
            path.unlink(missing_ok=True)
    return owed


def admitted_receipts(files):
    """Read one authority snapshot. A private HEAD and a path occupied by other bytes prove nothing."""
    if not files:
        return {}
    ref = git("rev-parse", "--verify", "-q", "refs/itl/writer/v1/line", check=False)
    if ref.returncode and (ref.returncode != 1 or
                           git("rev-parse", "--verify", "-q", "refs/itl/writer/v1/base", check=False).returncode != 1):
        raise RuntimeError("cannot resolve the writer line for result admission")
    tip = ref.stdout.strip() or default_rev()
    names = {job: path.relative_to(ROOT).as_posix() for job, path in files.items()}
    admitted = show_many(tip, names.values())
    return {job: admitted[names[job]] for job, path in files.items()
            if path.is_file() and admitted[names[job]] == path.read_bytes()}


def release_admitted(args, ids, state, config, say, apart=frozenset()):
    files, rows = {}, []
    for job in ids:
        src = state / job
        dest = layout.find_result(ROOT, job)
        if (src / COLLECTED_MARK).is_file() and dest and (dest / "result.json").is_file():
            files[job] = dest / "result.json"
    committed = admitted_receipts(files)
    capture = originals()
    failed = False
    for job in ids:
        src = state / job
        if not args.ids and not (src / COLLECTED_MARK).is_file():
            continue
        if job in apart:    # held after its commit had landed. Its copy goes once a person has let it go
            rows.append({"id": job, "released": False, "why": "kept staged for now"})
            continue
        raw = (src / "result.json").read_bytes()
        staged = json.loads(raw)
        if job in committed and staged.get("id") == job:
            kept = json.loads(committed[job])
            if kept.get("id") == job and (kept.get("collected") or {}).get("staged") == sha256(raw):
                released = release_staged(capture, config, job, src, files[job].parent, kept, staged)
                rows.append({"id": job, "released": bool(released)})
                say(f"{job}: staged result {'released' if released else 'set aside, not sealed'}")
                failed |= not released
                continue
        rows.append({"id": job, "released": False, "why": "matching collected receipt is not admitted"})
        say(f"{job}: kept staged until the matching receipt is admitted")
        failed = True
    if args.json:
        print(json.dumps({"schema": "itl-job-collect/v1", "at": iso(now()), "released": rows}, indent=2))
    return int(failed)


def already_collected(dest: Path, staged_digest: str) -> bool:
    """Whether the result folder in the tree is the collected form of exactly this staged result."""
    try:
        kept = json.loads((dest / "result.json").read_text())
    except (OSError, ValueError):
        return False
    return ((kept.get("collected") or {}).get("staged")) == staged_digest


def recorded_run_dir(state, result):
    info = result.get("attempt") or {}
    if result.get("storage") and info.get("id"):
        attempt = attempts.find(state, info["id"])
        return attempt.run_dir if attempt else None
    return Path(info["folder"]) / "run" if info.get("folder") else None


def release_staged(capture, config, job_id, src, dest, collected, staged, sealed=None) -> bool:
    """The last step of a collect: the staged result goes once it is sealed, and is set aside when it could not
    be. With `capture`, it is sealed here first (a collect that was stopped before this step). Whether it went.

    No commit holds an applied output that Git ignores, so the one in the checkout is all its reader has. If it is gone, because results
    were taken out (held_back.py) before somebody landed them, it is put back while the staged copy still has it."""
    gone = [name for name in (collected.get("collected") or {}).get("applied") or [] if not os.path.lexists(ROOT / name)]
    digests = {out["path"]: out.get("sha256") for out in collected.get("outputs") or []}
    for name in ignored_untracked(gone):
        data = (src / "outputs" / name).read_bytes()
        if sha256(data) != digests.get(name):
            raise ValueError(f"{job_id}: the staged copy of an output is damaged, and the checkout has none. The staged copy stays")
        replace_file(ROOT / name, data, new_only=True)
    state_dir = config["runner"]["state_dir"]
    if sealed is None:
        run_dir = recorded_run_dir(state_dir, staged)
        sealed = True
        if capture and not staged.get("originals"):  # nothing sealed it when it ran: what before_collect would do
            sealed = capture.before_collect(ROOT, state_dir, job_id, src, state_dir / "none", staged, run_dir)
    if sealed:
        if staged.get("storage") and (router := storage.Router.from_runner(config["runner"])):
            router.collected(job_id, staged["attempt"]["id"])
        shutil.rmtree(src)
        return True
    aside = state_dir / "uncaptured" / f"{job_id}-{now().strftime('%Y%m%dT%H%M%SZ')}"
    aside.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(src, aside)
    return False


def collect_outcome(job_id, result):
    """Keep only public labels and job status. A process can pass without delivering
    a required output, and a passed job can refute a claim."""
    if not isinstance(result, dict) or result.get("id") != job_id:
        return "unknown", None, None
    status = result.get("status")
    if status not in STATUS_ORDER and status != "incomplete":
        status = "unknown"
    job = result.get("job")
    spec = job.get("spec") if isinstance(job, dict) else None
    group = spec.get("batch") if isinstance(spec, dict) and spec.get("id") == job_id else None
    name = group.get("id") if isinstance(group, dict) else None
    if not isinstance(name, str) or not batch.NAME.fullmatch(name):
        return status, None, None
    row, attempt = group.get("row"), result.get("attempt")
    if (spec.get("supersedes") or not isinstance(attempt, dict) or attempt.get("number") != 1
            or not isinstance(row, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,39}", row)):
        row = None
    return status, name, row


def collect_subject(outcomes):
    """Describe exactly the jobs owed a commit. Only name a range of unique,
    contiguous numbered rows of one batch, never an inferred run or verdict."""
    if not outcomes:
        return "Job results"
    counts = Counter(status for status, _, _ in outcomes.values())
    order = ("passed", "failed", "timeout", "out-of-memory", "error", "cancelled", "incomplete", "unknown")
    totals = ", ".join(f"{counts[s]} {s}" for s in order if counts[s])
    batches = {name for _, name, _ in outcomes.values()}
    name = batches.pop() if len(batches) == 1 else None
    generic = f"Job results · {totals}"
    if not name:
        return generic
    fallback = f"{name} · {totals}"
    if len(fallback) > 100:
        return generic
    rows = {row: status for status, _, row in outcomes.values()}
    if None in rows or len(rows) != len(outcomes):
        return fallback
    first, last = min(rows), max(rows)
    label = first
    if len(rows) > 1:
        if (not re.fullmatch(r"[a-zA-Z][0-9]{1,6}", first)
                or any(len(row) != len(first) or row[0] != first[0] or not (row[1:].isascii() and row[1:].isdigit()) for row in rows)
                or int(last[1:]) - int(first[1:]) + 1 != len(rows)):
            return fallback
        label = f"{first.upper()}–{last.upper()}"
    elif re.fullmatch(r"[a-zA-Z][0-9]{1,6}", first):
        label = first.upper()
    if counts["passed"] + counts["failed"] == len(rows):
        passed = counts["passed"]
        failures = sorted(row.upper() for row in rows if rows[row] == "failed")
        if passed and len(failures) <= 2:
            totals = f"{passed} job{'s' if passed != 1 else ''} passed"
            if failures:
                totals += f", {' and '.join(failures)} failed"
    subject = f"{name} {label} · {totals}"
    return subject if len(subject) <= 100 else fallback


def collect_totals(tally, jobs):
    """The counts a collect's commit message states, from the lists each result's `collected` records, so that no
    one adds up the per-job lines by hand (kqpykqpp's message said 18 jobs had outputs applied where 19 had)."""
    parts = [f"Outputs applied for {tally['applied']} of the {jobs} job(s)"]
    if tally["none"]:
        parts.append(f"{tally['none']} declared or produced none")
    if tally["kept"]:
        parts.append(f"{tally['kept']} kept under outputs/, not applied (the job didn't pass)")
    if tally["conflicts"]:
        parts.append(f"{tally['conflicts']} with outputs not applied because they changed since the job's commit")
    return "; ".join(parts) + "."


def result_indexes():
    receipts = {job_id: ((p / "result.json").relative_to(ROOT).as_posix(), json.loads((p / "result.json").read_text()))
                for job_id, p in layout.results(ROOT).items()}
    return records.index_documents(receipts) if receipts or (ROOT / RESULTS).exists() else {}


def write_index():
    """One line a result, newest first: results/index.json for the results kept flat, and an index.json in each
    day's folder for the ones kept there, which the first names under "shards". So the complete index stops growing
    when new results go by day, and a day's index is rewritten only on that day's collects. The lines are computed
    from the receipts alone (jobs/records.py), which is how the audit tells a stale index."""
    for path, document in result_indexes().items():
        write_json(ROOT / path, document)


def result_rel(job_id):
    """A result's folder as a repository path, wherever it is kept; the flat path for one that is not here."""
    found = layout.find_result(ROOT, job_id)
    return found.relative_to(ROOT).as_posix() if found else layout.result_rel(job_id)


def load_results(args):
    results = []
    projections = []
    for ident, p in layout.results(ROOT).items():
        try:
            r = json.loads((p / "result.json").read_text())
            if r.get("id") != ident:
                raise ValueError("receipt identity mismatch")
        except (OSError, ValueError, AttributeError):
            r = {"id": ident, "status": "unknown", "problem": "observation-unavailable", "title": ident,
                 "summary": "The collected receipt could not be read.", "attention": [], "sourceCommit": "",
                 "finishedAt": None, "job": {"spec": {}}, "steps": [], "outputs": []}
        projection = job_attention.from_receipt(r)
        projection["result"] = {k: r[k] for k in ("status", "finishedAt", "attention", "collected", "problem") if k in r}
        projections.append(projection)
        if args.ids and r["id"] not in args.ids:
            continue
        if args.status and r["status"] not in args.status:
            continue
        if args.since and (r["finishedAt"] or "") < args.since:
            continue
        if args.capability and not set(args.capability) & set(job_capabilities(r["job"]["spec"])):
            continue
        results.append(r)
    last = load_config()["runner"]["state_dir"] / "last-collect.json"
    try:
        last_collect = json.loads(last.read_bytes())
    except (OSError, ValueError):
        last_collect = None
    job_attention.annotate(projections, last_collect)
    reasons = {r["id"]: r["operationalReasons"] for r in projections}
    for r in results:
        r["operationalReasons"] = reasons[r["id"]]
    results.sort(key=lambda r: (STATUS_ORDER.index(r["status"]) if r["status"] in STATUS_ORDER else 0, r["finishedAt"] or ""))
    return results


def machine_label(r):
    """Which machine ran a result, for a reader: its host, architecture, WSL when it was, and CPUs. Estimates and
    timings are only comparable within one machine (until 2026-11-06 every result came from one 8-core WSL laptop)."""
    e = r.get("environment") or {}
    host = (r.get("runner") or {}).get("host") or e.get("host") or "?"
    wsl = " WSL2" if "microsoft" in (e.get("os") or "").lower() else ""
    cpus = f", {e['cpuCount']} CPUs" if e.get("cpuCount") else ""
    return f"{host} ({e.get('machine') or '?'}{wsl}{cpus})"


def calibration_by_host(results):
    """calibration() for each machine on its own: a ratio pooled over a laptop and a server says little of either."""
    hosts = {}
    for r in results:
        hosts.setdefault(machine_label(r), []).append(r)
    return {host: calibration(rs) for host, rs in sorted(hosts.items())}


def calibration(results):
    groups = {}
    for r in results:
        u = r.get("usage") or {}
        for cap in job_capabilities(r["job"]["spec"]) or ["(none)"]:
            g = groups.setdefault(cap, {"jobs": 0, "duration": [], "memory": []})
            g["jobs"] += 1
            if u.get("durationOfEstimate"):
                g["duration"].append(u["durationOfEstimate"])
            if u.get("memoryOfEstimate"):
                g["memory"].append(u["memoryOfEstimate"])
    median = lambda xs: sorted(xs)[len(xs) // 2] if xs else None
    return {cap: {"jobs": g["jobs"], "medianDurationOfEstimate": median(g["duration"]),
                  "medianMemoryOfEstimate": median(g["memory"])} for cap, g in sorted(groups.items())}


def cmd_report(args):
    results = load_results(args)
    missing = set(args.ids or []) - {r["id"] for r in results}
    pending = []
    if missing:
        observed = {j["id"]: j for j in view_of(args)["jobs"]}
        for ident in sorted(missing):
            row = observed.get(ident, {"id": ident, "state": "unknown"})
            if row["state"] == "collected" and not (row.get("result") or {}).get("problem"):
                continue  # a collected receipt excluded by a report filter
            pending.append({"id": ident, "state": row["state"], "operationalReasons":
                            row.get("operationalReasons") or job_attention.reasons(row)})
    def runner_note(result):
        if text := attempts.describe(result.get("runnerRoles")):
            return text
        code = (result.get("runner") or {}).get("code")
        if args.ids and code:
            return (f"job source {result['sourceCommit'][:12]}, recorded runner {(code.get('commit') or 'unknown')[:12]} "
                    f"(format {code.get('formatLevel', '?')}). This receipt predates per-role recording.")
        return None

    def counted(result):
        return [f"{s['name']} counted {e['executed']} executed and {e['skipped']} skipped test cases in {e['files']} files."
                for s in result["steps"] for e in s.get("evidence", []) if "files" in e]

    if args.format == "json":
        print(json.dumps({"schema": "verification-report/v1", "withoutLocalReceipt": pending, "results": [{
            **submission_fields(r["id"], r["job"]["spec"]),
            "title": r.get("title"), "status": r["status"], "summary": r["summary"],
            "machine": machine_label(r), "attention": r["attention"], "operationalReasons": r["operationalReasons"],
            "capabilities": job_capabilities(r["job"]["spec"]),
            "links": r["job"]["spec"].get("links", {}), "description": r["job"]["spec"].get("description"),
            "expected": r["job"]["spec"].get("expected"), "sourceCommit": r["sourceCommit"],
            "finishedAt": r["finishedAt"], "usage": r.get("usage"), "estimate": r.get("estimate"),
            **{k: r[k] for k in ("runnerRoles", "pipelineError") if k in r},
            **({"runnerCode": r["runner"]["code"]} if (r.get("runner") or {}).get("code") else {}),
            # From the moment the job was written to its start, span by span; None for a result that did not measure it.
            "startedAt": r.get("startedAt"), "queue": (r.get("timing") or {}).get("queue"),
            "steps": [{"name": s["name"], "status": s["status"], "exitCode": s.get("exitCode"),
                       **({"evidence": s["evidence"]} if s.get("evidence") else {}),
                       "wallSeconds": s.get("wallSeconds"), "peakMemoryBytes": s.get("peakMemoryBytes"),
                       "signalCounts": s.get("signalCounts"), "tail": (s.get("tail") or [])[-args.tail:],
                       "log": f"{result_rel(r['id'])}/{s['log']['path']}" if s.get("log") else None} for s in r["steps"]],
            "outputs": r["outputs"], "collected": r.get("collected"),
            "result": f"{result_rel(r['id'])}/result.json"} for r in results],
            "calibration": calibration(results), "calibrationByHost": calibration_by_host(results)}, indent=2, ensure_ascii=False))
        return 0
    counts = {}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    print(f"# Verification results: {len(results)} job(s)" + (" (" + ", ".join(f"{n} {s}" for s, n in counts.items()) + ")" if results else ""))
    if pending:
        print("\n## Without a local receipt\n")
        for row in pending:
            print(f"- `{row['id']}` {row['state']}: " + ", ".join(r["reason"] for r in row["operationalReasons"]))
    needs = [r for r in results if any(x["level"] == "action" for x in r["operationalReasons"])]
    need_ids = {r["id"] for r in needs}
    clean = [r for r in results if r["id"] not in need_ids]
    if needs:
        print("\n## Needs attention\n")
        for r in needs:
            spec = r["job"]["spec"]
            print(f"### {r['id']}: {r.get('title')}\n")
            print(f"- **{r['status']}** at `{r['sourceCommit'][:12]}`, capabilities {', '.join(job_capabilities(spec))}, on {machine_label(r)}")
            if note := submitted_note(r["id"], spec.get("submitted")):
                print(f"- {note}")
            if note := job_times.said((r.get("timing") or {}).get("queue")):
                print(f"- {note}")
            print(f"- {r['summary']}")
            print("- Reasons: " + ", ".join(x["reason"] for x in r["operationalReasons"] if x["level"] == "action"))
            if details := runner_note(r):
                print(f"- {details}")
            for count in counted(r):
                print(f"- {count}")
            if failure := r.get("pipelineError"):
                print(f"- {failure['stage']}: {failure['exception']}. [Attempt traceback]({result_rel(r['id'])}/{failure['record']})")
            for a in r["attention"]:
                print(f"- attention: {a}")
            if spec.get("expected"):
                print(f"- expected: {spec['expected']}")
            for s in r["steps"]:
                if s["status"] not in ("passed", "skipped"):
                    print(f"- step {s['index']} `{s['name']}` {s['status']}; last lines of `{result_rel(r['id'])}/{s['log']['path']}`:")
                    print("\n```\n" + "\n".join((s.get("tail") or [])[-args.tail:]) + "\n```")
            print(f"- result: `{result_rel(r['id'])}/result.json`\n")
    for heading, group in (("Passed", [r for r in clean if r["status"] == "passed"]),
                           ("Cleared incidents", [r for r in clean if r["status"] != "passed"])):
        if not group:
            continue
        print(f"\n## {heading}\n")
        for r in group:
            note = submitted_note(r["id"], r["job"]["spec"].get("submitted"))
            waited = (r.get("timing") or {}).get("queue") or {}
            if (waited.get("writtenToStart") or {}).get("seconds") and waited["writtenToStart"]["seconds"] >= 60:
                note = ", ".join(filter(None, [note, job_times.said(waited)]))   # a wait of a minute or more is said
            print(f"- `{r['id']}` {r.get('title')}: {r['summary']} (on {machine_label(r)}){', ' + note if note else ''}")
            print("  " + ", ".join(x["reason"] for x in r["operationalReasons"]))
            for note in r["attention"]:
                print("  " + note)
            if details := runner_note(r):
                print(f"  {details}")
            for count in counted(r):
                print(f"  {count}")
    for host, cal in calibration_by_host(results).items():
        print(f"\n## Estimates against use on {host} (median ratio of used to estimated)\n")
        print("| capability | jobs | duration | memory |\n|---|---|---|---|")
        for cap, c in cal.items():
            print(f"| {cap} | {c['jobs']} | {c['medianDurationOfEstimate'] or '?'} | {c['medianMemoryOfEstimate'] or '?'} |")
    return 0


def new_id(title, at=None):
    at = at or now()
    return f"{at.astimezone(dt.timezone.utc):%Y%m%d-%H%M%S}-{slug(title)}"


# The order a job file's keys are written in, by format: what a reader wants first comes first.
KEY_ORDER = {
    False: ["$schema", "schema", "id", "title", "description", "kind", "capabilities", "links", "expected", "submitted",
            "revision", "priority", "requires", "resources", "env", "steps", "stopOnFailure", "outputs", "supersedes"],
    True: ["$schema", "schema", "id", "title", "description", "purpose", "workload", "labels", "links", "expected", "case",
           "batch", "submitted", "source", "needs", "priority", "requires", "resources", "environment", "steps",
           "stopOnFailure", "outputs", "supersedes"],
}
# What only a job of the second format can say (submit's flags, by argparse's names for them).
SECOND_FORMAT_FLAGS = ("workload", "label", "case", "needs", "needs_readiness", "network", "optional_output", "phase", "tests",
                       "test_reports", "expect_failing")


def ordered(job):
    order = KEY_ORDER[is_v2(job)]
    return {k: job[k] for k in order if k in job} | {k: v for k, v in job.items() if k not in order}


def submission_turn(scope, marker):
    """A work cycle claimed by the launcher. Never use this for authorization."""
    if not scope or not marker:
        return None
    match = re.fullmatch(r"([0-9a-f]{64}):([1-9][0-9]{0,8}):([1-9][0-9]{0,8})", marker)
    if match and sha256(scope.encode() + b"\0" + os.fsencode(ROOT.resolve())) == match[1]:
        return {"leg": int(match[2]), "cycle": int(match[3])}
    return None


def submitted_by(args, at, before=None):
    """Who submits, and from where: the time, the session, and the run the session works in (its loop's scope).
    The run is not the source revision, and not who collects the result: a job carries it from the start, so
    that nobody has to infer it later from times (VF-077)."""
    # A template or superseded job may name a different submitter. Keep unrelated
    # fields for schema validation, but never fill gaps with that earlier identity.
    submitted = {**(before or {}), "at": iso(at)}
    for field in ("by", "session", "run", "phase", "turn"):
        submitted.pop(field, None)
    # The session that submits: Codex marks its commands with its thread, and one started from a Claude Code session
    # may still carry that session's id beside it, so its own comes first.
    if session := getattr(args, "session", None) or os.environ.get("ANTIGRAVITY_CONVERSATION_ID") or os.environ.get("CODEX_THREAD_ID") or os.environ.get("CLAUDE_CODE_SESSION_ID"):
        submitted["session"] = session
    if getattr(args, "by", None):
        submitted["by"] = args.by
    scope = submitting_run(os.environ.get("VERIFY_CGROUP_FILE") or "/proc/self/cgroup")
    if run := getattr(args, "run_name", None) or scope:
        submitted["run"] = run
        if run == scope and (turn := submission_turn(scope, os.environ.get("ITL_JOB_TURN"))):
            submitted["turn"] = turn
    if getattr(args, "run_phase", None):
        submitted["phase"] = args.run_phase
    return submitted


def submission_lock():
    """One command at a time writes new jobs into this checkout. `new_id` gives two jobs with one title in one second the
    same name, so whoever writes under such a name looks under this lock whether a job has it already."""
    return batch.immutable.publication_lock(ROOT / "verification/.state/submission")


def register_storage_needs(runner, job):
    router = storage.Router.from_runner(runner)
    if router:
        try:
            router.queued(job)
        except (storage.Held, OSError) as exc:
            print(f"storage waiting for {job['id']}: {exc}", file=sys.stderr)


def begin_submission(job, *, resubmit=False):
    if os.environ.get("ITL_EVENT_CLI") and os.environ.get("ITL_EVENT_ATTEMPTS") == "1":
        try:
            import job_events
            return job_events.prepare(ROOT, job=job, resubmit=resubmit)
        except Exception:
            print("ITL submission attempt gap. Observer unavailable.", file=sys.stderr)
    return None


def observe_submission(job, disposition, *, stored=None, followed=None, attempt=None):
    if os.environ.get("ITL_EVENT_CLI"):
        try:
            import job_events
            work = batch.work_identity(job) if job["schema"] == JOB_SCHEMA_V2 else None
            job_events.direct(ROOT, job, disposition, work, stored=stored, followed=followed, attempt=attempt)
        except (ImportError, OSError, ValueError, TypeError, KeyError, AttributeError, batch.Problem) as exc:
            if attempt is not None:
                print("job recorded locally, ITL observation gap. Outcome unconfirmed.", file=sys.stderr)
            else:
                print(f"job recorded locally, ITL observation gap: {exc}", file=sys.stderr)


def cmd_submit_manifest(args):
    """A batch: every row of the manifest as an ordinary job, and the map from rows to jobs (jobs/batch.py)."""
    try:
        raw = Path(args.manifest).read_bytes()
        manifest = json.loads(raw)
    except (OSError, ValueError) as e:
        sys.exit(f"{args.manifest}: not a manifest: {e}")
    try:
        said = batch.submit(manifest, sys.modules[__name__], dry_run=args.dry_run)
    except batch.Problem as e:
        sys.exit(f"not a valid batch, and nothing of it was written ({len(e.problems)} problem(s)):\n  " + "\n  ".join(e.problems))
    if not args.dry_run:
        # A batch's jobs carry their manifest's `created` as `submitted.at`, so that the same manifest gives the same
        # ids: when this command wrote each of them is recorded apart (jobs/job_times.py), once.
        state, known = load_config()["runner"]["state_dir"], job_times.Seen()
        for row in said["rows"]:
            if row["did"] in ("written", "superseded"):
                settings = load_config()["runner"]
                if settings.get("data_root") and (file := layout.find_job(ROOT, row["job"])):
                    register_storage_needs(settings, json.loads(file.read_bytes()))
                job_moment(state, row["job"], "written", known, by="submit --manifest", batch=said["batch"])
    if args.json:
        print(json.dumps({"schema": "itl-job-batch-submit/v1", "dryRun": args.dry_run, **said}, indent=2))
        return 0
    did = {}
    for row in said["rows"]:
        did[row["did"]] = did.get(row["did"], 0) + 1
    words = {"written": "written", "there": "already there with the same work, left as they are",
             "superseded": "new jobs for rows whose work changed, each naming the job it supersedes"}
    print(f"batch {said['batch']}: {len(said['rows'])} row(s), {len(set(said['jobs']))} job(s)" + (" (dry run: nothing written)" if args.dry_run else ""))
    for key in ("written", "there", "superseded"):
        if did.get(key):
            if args.dry_run and key != "there":
                print(f"  would write {did[key]} " + ("replacement job(s)" if key == "superseded" else "new job(s)"))
            else:
                print(f"  {did[key]} {words[key]}")
    for commit, count in Counter(row["source"] for row in said["rows"] if "source" in row).items():
        print(f"  {count} row(s) at commit {commit}")
    if said["withdrawn"]:
        print(f"  {len(said['withdrawn'])} row(s) the manifest no longer has keep their jobs: {', '.join(said['withdrawn'])}")
    if not args.dry_run:
        print(f"the rows' jobs are in {said['map']}. Commit {JOBS} and {batch.FOLDER} together, with (verification pending) "
              f"at the end of the summary line; watch it with: python3 jobs/pipeline.py wait --batch {said['batch']}")
    return 0


# Words in a command's place that are the shell's own, or keywords: nothing to look for on PATH.
SHELL_WORDS = frozenset("""! { } [ [[ ]] : . alias bg bind break builtin case cd command continue declare do done echo elif
else esac eval exec exit export false fc fg fi for function getopts hash if in jobs kill let local logout popd printf
pushd pwd read readonly return select set shift shopt source suspend test then time times trap true type typeset ulimit
umask unalias unset until wait while""".split())
QUOTED = re.compile(r"'[^']*'|\"(?:\\.|[^\"\\])*\"")
COMMENT = re.compile(r"(?m)(?:^|\s)#.*$")
COMMAND_PLACE = re.compile(r"(?:^|[;&|(\n]|\$\(|`)\s*(?:[A-Za-z_]\w*=\S*\s+)*([\w.+-]+)")


def unfound_commands(steps: list, path: str | None = None) -> list[tuple[int, str]]:
    """The commands a job's steps call that are on no folder of PATH, each with its step's number: a job's step
    runs with this machine's PATH, and a command an agent has in its own shell (2026-12-06: `rg`, which a step of
    the library run called and failed 127 on) may be on none of its folders. Only what stands in a command's place is
    looked for (the first word, after `;`, `&&`, `||`, `|`, `(`, `$(`), outside quotes and comments; a path, a
    variable and the shell's own words are left alone. It is a warning: a step may install what it calls."""
    found, out = set(), []
    for n, step in enumerate(steps, 1):
        text = COMMENT.sub("", QUOTED.sub("''", step.get("run") or ""))
        for word in COMMAND_PLACE.findall(text):
            if word in SHELL_WORDS or word in found or word.isdigit():
                continue
            found.add(word)
            if shutil.which(word, path=sandbox.runner_path() if path is None else path) is None:
                out.append((n, word))
    return out


def existing_submission(job_id):
    """Look under the publication lock. A reader's preference for flat copies cannot authorize a write."""
    found = []
    for form in ("flat", "shards"):
        path = ROOT / layout.job_rel(job_id, form)
        try:
            mode = path.lstat().st_mode
        except FileNotFoundError:
            continue
        except OSError as exc:
            sys.exit(f"cannot check {path.relative_to(ROOT)}: {exc}")
        if not stat.S_ISREG(mode):
            sys.exit(f"{path.relative_to(ROOT)} is not a regular job file")
        found.append(path)
    if not found:
        return None, None
    if len(found) > 1:
        paths = " and ".join(str(p.relative_to(ROOT)) for p in found)
        sys.exit(f"job {job_id} exists in both layouts: {paths}")
    path, = found
    try:
        old = json.loads(path.read_text())
    except (OSError, ValueError, RecursionError) as exc:
        sys.exit(f"cannot read {path.relative_to(ROOT)}: {exc}")
    if not isinstance(old, dict) or old.get("id") != job_id:
        sys.exit(f"{path.relative_to(ROOT)} does not identify job {job_id}")
    return path, old


def cmd_submit(args):
    if args.manifest:
        return cmd_submit_manifest(args)
    if args.from_file:
        job = json.loads(Path(args.from_file).read_text())
    else:
        job = {}
    # The second format is asked for by naming a purpose, which only it has, or by starting from a job of it.
    v2 = bool(args.purpose) or job.get("schema") == JOB_SCHEMA_V2
    if not v2:
        asked = ["--" + flag.replace("_", "-") for flag in SECOND_FORMAT_FLAGS if getattr(args, flag) not in (None, [], False)]
        if asked:
            sys.exit(f"{', '.join(asked)}: only a job of the second format says that; give it a --purpose "
                     f"({', '.join(PURPOSES)})")
    title = args.title or job.get("title")
    if not title:
        sys.exit("a job needs --title")
    at = now()
    capabilities = job_capabilities(job) + (args.capability or [])
    outputs = list(job.get("outputs") or [])
    job["schema"] = JOB_SCHEMA_V2 if v2 else JOB_SCHEMA
    supplied_id = job.get("id")
    job["id"] = supplied_id or new_id(title, at)
    job["title"] = title
    if args.description:
        job["description"] = args.description
    labels = job.setdefault("labels", {}) if v2 else {}
    if args.kind and v2:
        labels.setdefault("kind", []).append(args.kind)
    elif args.kind:
        job["kind"] = args.kind
    links = job.setdefault("links", {})
    for link in args.link or []:
        key, _, value = link.partition(":")
        if not value:
            sys.exit(f"--link {link!r}: use KIND:VALUE, such as example:104 or path:lib/src/tla.rs")
        links.setdefault(key + "s" if not key.endswith("s") else key, []).append(value)
    job["submitted"] = submitted_by(args, at, job.get("submitted"))
    if getattr(args, "use_result", None):
        import result_inputs
        try:
            job.setdefault("resultInputs", []).extend(result_inputs.pins(ROOT, args.use_result))
        except ValueError as exc:
            sys.exit(str(exc))
    if args.revision and v2:
        job["source"] = {"revision": args.revision}
    elif args.revision:
        job["revision"] = args.revision
    if getattr(args, "after_brief", None):
        links["afterBriefs"] = args.after_brief
    if args.priority is not None:
        job["priority"] = args.priority
    resources = job.setdefault("resources", {})
    for flag, key in [("cpus", "cpus"), ("memory", "memory"), ("duration", "duration"), ("memory_limit", "memoryLimit"),
                      ("timeout", "timeout"), ("disk", "disk"), ("estimate_notes", "notes")]:
        value = getattr(args, flag)
        if value is not None:
            resources[key] = float(value) if key == "cpus" else value
    steps = job.setdefault("steps", [])
    requires = job.setdefault("requires", [])
    expected = [job["expected"]] if job.get("expected") else []
    if args.task and len(args.example or []) != 1:
        sys.exit("--task goes with exactly one --example")
    added = []   # the steps this command line adds: its --cwd, --phase and promises are theirs
    for example_id in args.example or []:
        parts = example_job_parts(example_id, args.task)
        steps.append(parts["step"])
        outputs.append(parts["output"])
        requires.extend(parts["requires"])
        capabilities.append(parts["capability"])
        links.setdefault("examples", []).append(example_id)
        expected.append(parts["expected"])
        if v2:
            job.setdefault("workload", FIRST_FORMAT_WORKLOAD)   # a numbered example is that workload's
        else:
            job.setdefault("kind", "example")
    for name, run in args.step or []:
        added.append({"name": name, "run": run, "cwd": args.cwd or "."})
    for run in args.run or []:
        added.append({"name": " ".join(run.split())[:60], "run": run, "cwd": args.cwd or "."})
    steps.extend(added)
    if args.expect_exit is not None:
        for s in steps:
            s["expectExit"] = args.expect_exit
    outputs.extend(args.output or [])
    requires.extend(args.requires or [])
    job["requires"] = list(dict.fromkeys(requires))
    operations = {}
    if v2:
        job["purpose"] = args.purpose or job.get("purpose")
        if args.workload:
            job["workload"] = args.workload
        for label in args.label or []:
            key, _, value = label.partition(":")
            if not key or not value:
                sys.exit(f"--label {label!r}: use KEY:VALUE, such as project:spring-boot or tool:gradle")
            labels.setdefault(key, []).append(value)
        if capabilities:
            labels["capability"] = capabilities
        job["labels"] = {k: list(dict.fromkeys(v)) for k, v in labels.items() if v}
        if args.case:
            job["case"] = args.case
        needs = (job.get("needs") or []) + [{"job": n} for n in args.needs or []]
        for name in args.needs_readiness or []:
            # The request: the operation goes into the repository under its key, beside the job that asks for it.
            try:
                operation = json.loads(Path(name).read_text())
            except (OSError, ValueError) as e:
                sys.exit(f"--needs-readiness {name}: not an operation: {e}")
            wrong = readiness.problems(operation) if isinstance(operation, dict) else ["expected a JSON object"]
            if wrong:
                sys.exit(f"--needs-readiness {name}: not an operation:\n  " + "\n  ".join(wrong))
            key = readiness.key(operation)
            # Keep the first description of a shared operation. A later flag or the assembled job can still fail.
            operations.setdefault(key, operation)
            needs.append({"readiness": key})
        if needs:
            job["needs"] = [n for i, n in enumerate(needs) if n not in needs[:i]]
        if args.network:
            job.setdefault("environment", {})["network"] = args.network
        elif any("readiness" in need for need in needs):
            job.setdefault("environment", {})["network"] = "none"     # prepared inputs alone: it is what the readiness is for
        outputs += [{"path": path, "required": False} for path in args.optional_output or []]
        seen = {}
        for output in outputs:   # each path once: what was said of it last holds
            seen[output["path"] if isinstance(output, dict) else output] = output
        job["outputs"] = list(seen.values())
        promise = None
        if args.tests is not None or args.test_reports or args.expect_failing or args.test_reader:
            promise = {"min": args.tests if args.tests is not None else 1,
                       **({"reader": args.test_reader} if args.test_reader else {}),
                       **({"reports": args.test_reports} if args.test_reports else {}),
                       **({"failing": args.expect_failing} if args.expect_failing else {})}
        if (promise or args.phase) and not added:
            sys.exit("--phase, --tests, --test-reports and --expect-failing describe the steps given with --step or "
                     "--run on the same command line, and there are none")
        for s in added:
            if args.phase:
                s["phase"] = args.phase
            if promise:
                s["promises"] = {"tests": promise}
        for key in ("labels", "needs", "requires", "outputs"):
            if not job.get(key):
                job.pop(key, None)
    else:
        job["outputs"] = list(dict.fromkeys(outputs))
        job["capabilities"] = list(dict.fromkeys(capabilities))
        job.setdefault("kind", "other")
    job["links"] = {k: list(dict.fromkeys(v)) for k, v in job["links"].items()}
    if v2 and not job["links"]:
        del job["links"]
    if args.expected:
        expected = [args.expected]
    if expected:
        job["expected"] = "; ".join(expected)
    if args.stop_on_failure is not None:
        job["stopOnFailure"] = args.stop_on_failure == "yes"
    setup_submission(job)
    # Everything below is about this one commit: the level, the job's name and the look at its requests.
    if unknown := fix_commit(job):
        sys.exit(f"nothing was submitted:\n  {unknown}")
    # The level of the job format it needs, where that is above the first. A new request gets its file only below.
    there = requests_there(job)
    stamp_format(job, operations={**operations, **there})
    if not supplied_id:
        work = (batch.work_identity(job) if v2 else sha256(json.dumps(
            {k: v for k, v in job.items() if k not in ("id", "submitted", "$schema")}, sort_keys=True).encode()))
        job["id"] += "-" + work[:12]
    job.pop("$schema", None)
    problems = validate(job, "job.schema.json")
    if problems:
        sys.exit("not a valid job:\n  " + "\n  ".join(problems))
    if misplaced := misplaced_requests(job, there):
        sys.exit("nothing was submitted:\n  " + "\n  ".join(misplaced))
    # The requested layout describes the attempt. A concurrent writer can still take this ID in either layout.
    path = ROOT / layout.job_rel(job["id"], layout.writes())
    job = ordered({"$schema": schema_ref(path, "job.schema.json", v2), **job})
    immutable_id = not supplied_id
    if not args.dry_run:
        # Planning can probe the host. Do that before taking the shared publication lock.
        config = load_config()
        p = plan(job, config)
    attempt = None if args.dry_run else begin_submission(job)
    # Check for conflicts before publishing any operations. Keep the job last so a visible request has its inputs.
    with nullcontext() if args.dry_run else submission_lock():
        existing, old = existing_submission(job["id"])
        if existing:
            path = existing
            job["$schema"] = schema_ref(path, "job.schema.json", v2)
        if existing and not immutable_id and not args.force:
            sys.exit(f"{path.relative_to(ROOT)} exists")
        if existing and immutable_id:
            comparable = lambda j: {k: v for k, v in j.items() if k not in ("submitted", "$schema", "format")}
            if comparable(old) != comparable(job):
                sys.exit(f"another job's immutable specification already occupies {path.relative_to(ROOT)}")
        if args.dry_run:
            print(json.dumps(job, indent=2, ensure_ascii=False))
            return 0
        write_requests(operations)
        if immutable_id:
            if not existing:
                batch.immutable.publish(path, (json.dumps(job, indent=2, ensure_ascii=False) + "\n").encode())
        else:
            write_json(path, job)
    if existing and immutable_id:
        observe_submission(job, "reuse", stored=old, attempt=attempt)
        print(f"already submitted {job['id']}")
        return 0
    register_storage_needs(config["runner"], job)
    job_moment(config["runner"]["state_dir"], job["id"], "written", by="submit")
    observe_submission(job, "write", attempt=attempt)
    print(f"wrote {path.relative_to(ROOT)}: {len(job['steps'])} step(s), {p['cpus']:g} CPU, {fmt_bytes(p['memoryEstimate'])}, "
          f"~{fmt_seconds(p['durationEstimate'])} (limit {fmt_bytes(p['memoryLimit'])}, timeout {fmt_seconds(p['timeout'])})"
          + (f". It runs at commit {job_revision(job)}" if args.revision else ""))
    for n, word in unfound_commands(job["steps"]):
        print(f"warn  step {n} calls `{word}`, which is on no folder of this machine's PATH: "
              "install it in the runner tool environment or provide it in the step", file=sys.stderr)
    if p["cannotRun"]:
        local = [f for f in config["files"] if not f.endswith("/pipeline.toml")]
        print("note: the local runner cannot run it: " + "; ".join(p["cannotRun"]) + ". It waits for a bigger runner. "
              + (f"(This runner's settings: {', '.join(local)}.)" if local else
                 "(Judged by the committed defaults alone, which suit a laptop: no machine file "
                 f"({machine_config() or 'none'}) and no verification/pipeline.local.toml was found, so the runner here "
                 "may well allow more.)"))
    print("Commit it with the change, marked verification pending (verification/README.md)." if not v2 else
          "Commit it with the change, with (verification pending) at the end of the summary line (jobs/README.md).")
    return 0


def cmd_resubmit(args):
    old_path = layout.find_job(ROOT, args.id)
    if old_path is None:
        sys.exit(f"{layout.job_rel(args.id)} not found (nor in its day's shard)")
    old = json.loads(old_path.read_text())
    if "proof-line" in (old.get("labels") or {}):
        sys.exit(f"{args.id}: {RETIRED_LINE}. Submit the work as a new job if it is still wanted")
    job = copy.deepcopy(old)
    at = now()
    job["id"] = new_id(job["title"], at)
    job["supersedes"] = args.id
    job["submitted"] = submitted_by(args, at, job.get("submitted"))
    setup_submission(job)
    # A batch source pin belongs to the row's work identity, even for ordinary build jobs.
    if getattr(args, "refresh_source", False) or ("batch" not in job and workload_name(job) != "resolution"):
        job.pop("source" if is_v2(job) else "revision", None)
    kept = job_revision(job)
    if args.revision and is_v2(job):
        job["source"] = {"revision": args.revision}
    elif args.revision:
        job["revision"] = args.revision
    elif isinstance(kept, str) and not (commit := commit_id(kept) or "").startswith(kept.lower()):
        # `submit` stored a name as it was typed until December 2026. What an older job meant by it is for the submitter to say.
        sys.exit(f"nothing was submitted: {args.id} names its commit as {kept!r}, " +
                 (f"which is {commit} now and can have been another one then" if commit else "which is not a commit of this repository") + ". " +
                 ("Write the ID of the commit into the row's manifest and use submit --manifest." if "batch" in job else
                  "Say which one with --revision, or use --refresh-source for the commit that adds the new job."))
    if unknown := fix_commit(job):
        sys.exit(f"nothing was submitted:\n  {unknown}")
    if "batch" in job:
        batch.keep_text(job, job_revision(old), [job["batch"]["work"]])
    resources = job.setdefault("resources", {})
    for flag, key in [("cpus", "cpus"), ("memory", "memory"), ("duration", "duration"), ("memory_limit", "memoryLimit"),
                      ("timeout", "timeout"), ("disk", "disk"), ("estimate_notes", "notes")]:
        value = getattr(args, flag)
        if value is not None:
            resources[key] = float(value) if key == "cpus" else value
    # A word taken out: one the runner at work does not know (`resources.disk` on a line before 2026-12-03), so that
    # the same work can run now. What a job *is* cannot be dropped: that would be another job, to submit as one.
    # A level the old job stated beyond what its words explain is its submitter's own, and stays; one that only
    # stamped its words is worked out again from the words that are left.
    explained = stamp_format(json.loads(json.dumps(job)), keep=False).get("format", 1)
    stated_beyond = isinstance(job.get("format"), int) and job["format"] > explained and "format" not in (args.drop or [])
    for path in args.drop or []:
        parts = path.split(".")
        if (parts[0] in (*batch.WORK_KEYS, "id", "schema", "title", "description", "supersedes", "submitted", "batch", "labels")
                or (brief_source.requested(job) and path in ("links", "links.afterBriefs"))):
            sys.exit(f"--drop {path}: `{parts[0]}` is part of what the job is or of who asked for it, and a job without it is another job: submit that one")
        node = job
        for part in parts[:-1]:
            node = node.get(part) if isinstance(node, dict) else None
        if not isinstance(node, dict) or parts[-1] not in node:
            sys.exit(f"--drop {path}: {args.id} has no such word")
        del node[parts[-1]]
    # The old job's commit had its requests. `resolve` no longer looks there, so the new one has to bring them along.
    lost, there = lost_requests(job, old, old_path), requests_there(job)
    stamp_format(job, keep=stated_beyond or not args.drop, operations={**lost, **there})
    if "batch" in job:
        try:
            batch.check_retry(ROOT, old, job)
        except (batch.Problem, ValueError, TypeError, KeyError) as exc:
            sys.exit(f"Cannot retry {args.id} ({exc}). Change the batch manifest and use submit --manifest for different work.")
    problems = validate(job, "job.schema.json")
    if problems:
        sys.exit("not a valid job:\n  " + "\n  ".join(problems))
    if misplaced := misplaced_requests(job, there):
        sys.exit("nothing was submitted:\n  " + "\n  ".join(misplaced))
    path = layout.new_job(ROOT, job["id"])
    if "$schema" in job:
        job["$schema"] = schema_ref(path, "job.schema.json", is_v2(job))
    attempt = begin_submission(job, resubmit=True)
    followed = False

    def publish():
        with submission_lock():
            if layout.find_job(ROOT, job["id"]):
                sys.exit(f"Job {job['id']} already exists, and nothing was written. A name is made of the second and the title: "
                         f"resubmit {args.id} again in the next second.")
            write_requests(lost)
            batch.immutable.publish(path, json_bytes(job))

    if "batch" in job:
        try:
            followed = batch.follow(ROOT, sys.modules[__name__], old, job["id"],
                                    "resubmitted: the same work, with other resources or at another time", publish=publish)
        except (batch.Problem, ValueError, KeyError, TypeError) as exc:
            sys.exit(f"Cannot resubmit {args.id}: {exc}")
    else:
        publish()
    job_moment(load_config()["runner"]["state_dir"], job["id"], "written", by="resubmit")
    observe_submission(job, "resubmit", followed=followed if "batch" in job else None, attempt=attempt)
    print(f"wrote {path.relative_to(ROOT)}, superseding {args.id}. Commit it to queue it." +
          (f" Row {old['batch']['row']} of batch {old['batch']['id']} is this job now ({batch.FOLDER}/{old['batch']['id']}.json: commit it too)."
           if followed else "")
          + (f" It runs at commit {job_revision(job)}." if args.revision else "")
          + (f" It needs job format level {job['format']}." if job.get("format") else "")
          + "".join(f" {readiness.FOLDER}/{key}.json was missing and is written again: commit it too." for key in lost))
    if not followed and (old.get("batch") or {}).get("id"):
        # The batch's map in this working copy does not name the old job as the row's (it is not here, or another
        # job is the row's by now): said, since a wait on the batch reads the map. It follows a superseding job all the same.
        print(f"note  row {old['batch'].get('row')} of batch {old['batch']['id']} was not moved to this job: the batch's map here "
              f"({batch.FOLDER}/{old['batch']['id']}.json) does not name {args.id} as that row's job", file=sys.stderr)
    return 0


def cmd_format(args):
    """The level of the job format this checkout's code reads, and the digest of that code: what a runner started
    here would record of itself. A runner asks it of the code it is about to hand over to."""
    said = {"schema": "itl-job-format/v1", **code_identity(), "introduced": job_format()["introduced"]}
    if args.json:
        print(json.dumps(said))
    else:
        print(f"job format level {said['formatLevel']}; code {str(said['digest'])[:12]}" + (f" at {said['commit'][:12]}" if said.get("commit") else "")
              + "".join(f"\n  level {level}: {field}" for field, level in sorted(said["introduced"].items(), key=lambda kv: kv[1])))
    return 0


def cmd_validate(args):
    bad = 0
    for problem in layout.conflicts(ROOT):  # one id recorded twice, differently
        print(problem)
        bad += 1
    for path in layout.jobs(ROOT).values():
        job = json.loads(path.read_text())
        problems = validate(job, "job.schema.json")
        if job.get("id") != path.stem:
            problems.append(f"id {job.get('id')!r} does not match the file name")
        for p in problems:
            print(f"{path.relative_to(ROOT)}: {p}")
        bad += bool(problems)
    for path in (folder / "result.json" for folder in layout.results(ROOT).values()):
        problems = validate(json.loads(path.read_text()), "result.schema.json")
        for p in problems:
            print(f"{path.relative_to(ROOT)}: {p}")
        bad += bool(problems)
    print(f"{bad} file(s) with problems")
    return 1 if bad else 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="pipeline.py", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)

    storage_cli.register(sub, lambda: sys.modules[__name__])

    def budget(p):
        p.add_argument("--workers", type=int, help="jobs at once")
        p.add_argument("--cpus", help="CPUs shared out among running jobs")
        p.add_argument("--memory", help="memory shared out among running jobs, such as 5G")
        p.add_argument("--job-memory-max", help="the most any one job may have, such as 4G")
        p.add_argument("--memory-floor", help="what the machine keeps free: no job starts that would go under it, and "
                       "under it the newest job is stopped, such as 8G (0: none)")
        p.add_argument("--disk-floor", help="the free disk the machine keeps at admission, such as 64G")
        p.add_argument("--disk-recover", help="once a job was held for disk, admission stays held until this much is free again, such as 96G")
        p.add_argument("--disk-mode", choices=DISK_MODES, help="what the disk floor does: report (log what it would defer, start it all "
                       "the same), enforce (defer it), off (measure nothing)")
        p.add_argument("--isolation", choices=["auto", "systemd", "none"])
        p.add_argument("--max-timeout", help="no job runs longer, such as 6h")
        p.add_argument("--state-dir", help="where runs, logs and work directories live (default verification/.state)")

    p = sub.add_parser("run", help="run pending jobs")
    budget(p)
    p.add_argument("--release-rehearsal", metavar="JOB", help="operator terminal only: run one installed release rehearsal on stand-ins")
    p.add_argument("--rev", help="the commit whose jobs to run (default: jj's @- here and in every other workspace, else HEAD)")
    p.add_argument("--watch", action="store_true", help="keep going for later jobs and poll the machine's repository_copies "
                   "setting for finished export cleanup (off by default, report, published, protected or local-bundle)")
    p.add_argument("--min-priority", type=int, help="only jobs at this priority or above (verification/priorities.json, else the job's own)")
    p.add_argument("ids", nargs="*", help="only these jobs")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("prioritize", help="move jobs up or down the queue or hold them (verification/priorities.json); no ids lists it")
    p.add_argument("ids", nargs="*")
    p.add_argument("--priority", type=int, help="higher runs first; the default for every job is 0")
    p.add_argument("--hold", action="store_true", help="hold these jobs so no runner starts them and no readiness is resolved; requires --reason")
    p.add_argument("--reason", help="why: what waits on these jobs, or why they are held or can wait")
    p.add_argument("--clear", action="store_true", help="drop these jobs' entries, back to their own priority")
    p.set_defaults(func=cmd_prioritize)

    p = sub.add_parser("forget-staged", help="person only: retire an inaccessible workspace's staging pointer. "
                       "Its work could run again. No result is deleted")
    p.add_argument("workspace", metavar="ABSOLUTE_PATH", help="the exact workspace named by the view")
    p.add_argument("--reason", required=True, help="why it is safe to stop waiting for that workspace")
    p.set_defaults(func=cmd_forget_staged)

    p = sub.add_parser("nudge", help="ask an active runner to rescan the queue")
    p.add_argument("--state-dir")
    p.add_argument("--rev", help="Git commit to record announcements for (default: the latest here). Does not limit the rescan")
    p.add_argument("--where", action="store_true", help="print the file a nudge touches, and touch nothing")
    p.set_defaults(func=cmd_nudge)

    p = sub.add_parser("drain", help="stop the admission of new jobs for this repository and let the running ones finish "
                                     "(nothing is cancelled); `admit` resumes it")
    p.add_argument("--state-dir")
    p.add_argument("--reason", help="why admission is stopped: kept in the mark, and given to every job it holds back")
    p.add_argument("--by", help="who asks: an agent or a person (the mark records the process, the user and the session too)")
    p.add_argument("--json", action="store_true", help="say it as data (itl-job-drain/v1): the mark, the runner, the jobs still running")
    p.set_defaults(func=cmd_drain)

    p = sub.add_parser("admit", help="resume the admission that `drain` stopped, and nudge the runner")
    p.add_argument("--state-dir")
    p.add_argument("--json", action="store_true", help="say it as data (itl-job-drain/v1)")
    p.set_defaults(func=cmd_admit)

    p = sub.add_parser("wait", help="block until a job has finished and waits to be collected, or no runner is at work")
    p.add_argument("--state-dir")
    p.add_argument("--timeout", type=float, default=540, help="seconds (default 540); exit 3 when nothing happened")
    p.add_argument("--json", action="store_true", help="say it as data (itl-job-wait/v1): finished, no-runner, timeout or unknown (exit 4)")
    wait_mode = p.add_mutually_exclusive_group()
    wait_mode.add_argument("--collected", nargs="+", metavar="ID",
                           help="wait for matching admitted receipts for all exact IDs (0), timeout (3), unknown (4), held (5)")
    wait_mode.add_argument("--batch", metavar="NAME", help="wait for this batch instead: until every row has a result or will not start as "
                   "things are (exit 0), --timeout (exit 3), the queue cannot be read (exit 4), or every row left is held and says what it "
                   "waits for (exit 5: a runner of a newer line, a drain); with --json, itl-job-batch-wait/v1")
    p.add_argument("--rev", help="with --batch or --collected: the commit whose queue to read")
    p.set_defaults(func=cmd_wait)

    p = sub.add_parser("resolve", help="write a resolution job for each readiness request nothing answers (the watcher admits it by committing)")
    p.add_argument("--keeper", metavar="DIGEST", help="require the keeper's exact unanswered keys and requesters")
    p.add_argument("keys", nargs="*", help="only these keys (or their first characters)")
    p.add_argument("--source", metavar="REV", help="use this commit if it contains the exact operation")
    p.add_argument("--again", action="store_true", help="with keys: resolve them once more, whatever their receipt says")
    p.add_argument("--state-dir")
    p.add_argument("--rev")
    p.add_argument("--by")
    p.add_argument("--session")
    p.add_argument("--run-phase", choices=["generation", "setup", "domain", "watcher"])
    p.add_argument("--dry-run", action="store_true", help="show which resolution jobs would be written without creating them")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_resolve)

    p = sub.add_parser("sources", help="what this machine's runner may fetch from, and what a waiting job asks for beside it; "
                       "`sources allow URL` and `sources replace DEAD STAND-IN` are a person's answers, from their own terminal")
    p.add_argument("action", nargs="?", choices=["allow", "replace"], help="allow: record that a person allows a source (a folder URL); "
                   "replace: record that a person approves a stand-in for a repository that is gone (asked in its place)")
    p.add_argument("urls", nargs="*")
    p.add_argument("--reason", help="with allow or replace: why, public on develop after confirmation. Omit names and private paths")
    p.add_argument("--record-only", action="store_true", help="with allow alone, for a person: record earlier or pending decisions without changing permissions")
    p.add_argument("--state-dir")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_sources)
    p = sub.add_parser("batch", help="a batch row by row: each row's job, state, reason and result; no name lists the batches")
    p.add_argument("name", nargs="?")
    p.add_argument("--state-dir")
    p.add_argument("--rev")
    p.add_argument("--json", action="store_true", help="as data (itl-job-batch-view/v1)")
    p.set_defaults(func=cmd_batch)

    p = sub.add_parser("status", help="the queue")
    p.add_argument("ids", nargs="*", help="open these jobs' attempt and role identities")
    budget(p)
    p.add_argument("--rev")
    p.add_argument("--all", action="store_true", help="list collected jobs too")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("view", help="every job with its state, the reason, its attempts and its result, as JSON (itl-job-lifecycle/v1)")
    budget(p)
    p.add_argument("--rev")
    p.add_argument("--state", action="append", choices=lifecycle.STATES, help="only the jobs in this state; repeatable")
    p.add_argument("--case", action="append", help="only this case's jobs; repeatable")
    p.add_argument("--batch", action="append", help="only this batch's jobs; repeatable")
    p.add_argument("ids", nargs="*", help="only these jobs, with their collected receipts opened in full")
    p.set_defaults(func=cmd_view)

    p = sub.add_parser("collect", help="move finished results into verification/results and apply their outputs")
    p.add_argument("--keeper", action="store_true", help="require explicit job IDs and an uncontested result index")
    p.add_argument("--reindex", action="store_true", help="rebuild result indexes and journaled batch maps from durable records")
    p.add_argument("--state-dir")
    staging = p.add_mutually_exclusive_group()
    staging.add_argument("--keep-staged", action="store_true", help="retain staged results until a follow-up --release-staged confirms commit admission")
    staging.add_argument("--take-out", action="store_true", help="take results that no commit has out of the checkout. Their staged copies stay")
    staging.add_argument("--release-staged", action="store_true", help="release already-collected staged results after their commit has been admitted")
    p.add_argument("--json", action="store_true", help="say it as data (itl-job-collect/v1): each result collected, each hook's exit, "
                   "and the commit message, in place of the lines")
    p.add_argument("ids", nargs="*")
    p.set_defaults(func=cmd_collect)

    p = sub.add_parser("prune", help="remove failed jobs' kept work directories that are collected and whose originals "
                                     "are remote_verified (collect does this too)")
    p.add_argument("--state-dir")
    p.add_argument("--dry-run", action="store_true", help="name them and their sizes, remove nothing")
    p.add_argument("--why", action="store_true", help="say why each work directory that stays does")
    p.add_argument("--json", action="store_true", help="what was removed and what stays with its reason, as JSON")
    p.add_argument("--unarchived", action="store_true", help="also remove collected attempts' work directories that "
                   "ran while nothing captured originals (they are in no archive)")
    p.set_defaults(func=cmd_prune)

    p = sub.add_parser("recover", help="seal into the archive what an attempt left that nothing sealed: a killed runner's "
                                       "attempt, a capture that failed, a result set aside (the runner does this when it starts)")
    p.add_argument("--state-dir")
    p.add_argument("--dry-run", action="store_true", help="name them, seal nothing")
    p.add_argument("--kept-outputs", action="store_true", help="also seal the outputs receipts say were kept and that this "
                   "working copy holds while no commit does (VF-080)")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_recover)

    p = sub.add_parser("commit-paths", help="the paths a commit of collected results holds, for sync.py commit --only")
    p.add_argument("--findings", action="store_true",
                   help="also the findings page, when the session that commits wrote in it (no collect does)")
    p.set_defaults(func=cmd_commit_paths)

    p = sub.add_parser("report", help="a digest of collected results")
    p.add_argument("--format", choices=["md", "json"], default="md")
    p.add_argument("--status", action="append", help="only results with this status (repeatable)")
    p.add_argument("--capability", action="append", help="only jobs linked to this capability (repeatable)")
    p.add_argument("--since", help="only results finished at or after this ISO time")
    p.add_argument("--tail", type=int, default=20, help="log lines to show for a step that did not pass")
    p.add_argument("ids", nargs="*")
    p.set_defaults(func=cmd_report)

    def resources(p):
        p.add_argument("--cpus", help="CPUs the job needs (default 1)")
        p.add_argument("--memory", help="rough peak memory, such as 2G (default 2G)")
        p.add_argument("--duration", help="rough wall time, such as 10m (default 10m)")
        p.add_argument("--memory-limit", help="hard cap (default 1.5x the estimate, within the runner's per-job maximum)")
        p.add_argument("--disk", help="rough peak disk the job writes, such as 4G (default 2G): its reservation for the runner's "
                       "free-disk floor, not a cap")
        p.add_argument("--timeout", help="start checking for a stall (default 4x the duration, at least 5m)")
        p.add_argument("--estimate-notes", help="what the estimate rests on")

    p = sub.add_parser("submit", help="write a job file")
    p.add_argument("--title", help="one line: what is verified")
    p.add_argument("--description", help="what the job checks, why, and what the change was")
    p.add_argument("--kind", choices=["example", "library", "model", "real-world", "other"])
    p.add_argument("--capability", action="append", help="a capability the job exercises: an approach id (B8 B9 B10 B11 D1) or "
                   "a jvmcontract command (jvmcontract:prove, jvmcontract:tlc, ...); repeatable")
    p.add_argument("--link", action="append", help="KIND:VALUE, such as example:104, path:lib/src/tla.rs, commit:abc123; repeatable")
    p.add_argument("--expected", help="what a pass looks like, in words")
    p.add_argument("--example", action="append", help="run this demo example through build.py (fills in step, outputs, requirements)")
    p.add_argument("--task", help="with one --example of a real-world example with a target sidecar: the task to run "
                   "(build.py ID --task T, from the same plan build.py --plan ID --task T prints)")
    p.add_argument("--step", nargs=2, action="append", metavar=("NAME", "COMMAND"), help="a bash step; repeatable")
    p.add_argument("--run", action="append", metavar="COMMAND", help="a bash step named after its command; repeatable")
    p.add_argument("--cwd", help="the steps' directory, relative to the repo root")
    p.add_argument("--expect-exit", type=int, help="the exit code that counts as a pass (default 0)")
    p.add_argument("--output", action="append", help="a file or directory the job writes that should come back; repeatable")
    p.add_argument("--use-result", action="append", metavar="JOB",
                   help="pin this canonical receipt and export its result tree to the job, repeatable")
    p.add_argument("--requires", action="append", help="java javac jbmc tlc cargo jvmcontract gradle maven, or any command; repeatable")
    p.add_argument("--priority", type=int, help="higher runs first (default 0)")
    p.add_argument("--revision", help="run at this commit instead of the one that commits the job file. The job keeps the commit that "
                   "a name such as a branch means now. It must have the job's readiness requests")
    p.add_argument("--after-brief", action="append", metavar="NAME",
                   help="take the first committed source including this job and all named domain landings (repeatable)")
    p.add_argument("--session", help="the submitting session's id (defaults to the current client session, if known)")
    p.add_argument("--by", help="who submitted it: an agent or a person")
    p.add_argument("--stop-on-failure", choices=["yes", "no"], help="skip later steps after a failure (default yes)")
    p.add_argument("--from-file", help="start from this JSON file and record the current submitter")
    p.add_argument("--manifest", metavar="FILE", help="a batch (itl-job-batch/v1, jobs/batch.py): one ordinary job for each row, with ids "
                   "the manifest alone decides, so that submitting it again writes nothing twice; the other flags do not apply")
    p.add_argument("--json", action="store_true", help="with --manifest: what was done with each row, as data")
    second = p.add_argument_group("a job of the second format (itl-job/v2, jobs/schema/job.schema.json)",
                                  "Asked for by --purpose. Anything a job can say that has no flag here is said in a file (--from-file).")
    second.add_argument("--purpose", choices=PURPOSES, help="what kind of work it is; says how its result is read")
    second.add_argument("--workload", help="the adapter that knows what the steps mean (jobs/workloads/NAME.py; default generic)")
    second.add_argument("--label", action="append", metavar="KEY:VALUE", help="what it is about, for grouping: project:NAME, tool:NAME, ...; repeatable")
    second.add_argument("--case", help="the case it belongs to, as its batch or brief names it")
    second.add_argument("--needs", action="append", metavar="JOB", help="a job that must have a fulfilled result first; repeatable")
    second.add_argument("--needs-readiness", action="append", metavar="OPERATION.json", help="a readiness operation (jobs/readiness.py) that must "
                        "have a ready receipt on the runner first: the job waits, a resolution job prepares it once for every job "
                        "that asks for the same operation, and the steps find the prepared inputs by the variable the operation names; repeatable")
    second.add_argument("--network", choices=NETWORKS, help="every step's network: host (default), none (enforced, with a probe as evidence), fetch")
    second.add_argument("--optional-output", action="append", metavar="PATH", help="an output that may be absent (one given with --output is required); repeatable")
    second.add_argument("--phase", choices=lifecycle.PHASES, help="what the time of this command line's steps is counted as")
    second.add_argument("--tests", type=int, metavar="MIN", help="this command line's steps promise tests: at least MIN must have executed")
    second.add_argument("--test-reader", choices=["repository-test-runner"], help="require this test-summary reader on the runner")
    second.add_argument("--test-reports", action="append", metavar="GLOB", help="where those steps' JUnit XML reports are; repeatable (default: the step's log is read)")
    second.add_argument("--expect-failing", action="append", metavar="TEST", help="a test expected to fail by assertion; repeatable (give --expect-exit and --test-reports with it)")
    second.add_argument("--run-phase", choices=["generation", "setup", "domain", "watcher"], help="the phase of the submitting run, when the submitter knows it")
    p.add_argument("--dry-run", action="store_true", help="print the job instead of writing it")
    p.add_argument("--force", action="store_true", help="replace one existing job with an explicit ID in place. "
                   "Generated IDs remain immutable")
    resources(p)
    p.set_defaults(func=cmd_submit)

    p = sub.add_parser("resubmit", help="a new job from an old one, with other resources")
    p.add_argument("id")
    source = p.add_mutually_exclusive_group()
    source.add_argument("--revision", help="run at this commit. The job keeps the one that a name such as a branch means now. It must have "
                        "the job's readiness requests, and for a batch retry it must be the registered commit")
    source.add_argument("--refresh-source", action="store_true", help="release a standalone resolution's source pin and use the new submission commit")
    p.add_argument("--drop", action="append", metavar="FIELD", help="take a word out of the new job, by its path (resources.disk): one the runner at "
                   "work does not know; repeatable. What the job is (its steps, its outputs, its needs) cannot be dropped")
    resources(p)
    p.set_defaults(func=cmd_resubmit)

    p = sub.add_parser("format", help="the level of the job format this checkout's code reads, and the digest of that code")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_format)

    p = sub.add_parser("validate", help="check job and result files")
    p.set_defaults(func=cmd_validate)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    if sys.argv[1:2] == ["run"]:  # the runner works for everybody, so it and its jobs are nobody's session
        os.environ["ITL_HOOKS"] = "off"
    with suppress(ImportError):  # a copy without the recorder works all the same
        sys.path.append(str(CODE / "engine/python"))
        import factory_launch
        factory_launch.join(ROOT)
    sys.exit(main())
