"""The machine budget that agent sessions and verification jobs share.

One file in the runner's state directory holds the limits and what each running session has reserved
(jobs/assembly_capacity.py). A launch reserves before it starts and the runner counts its jobs against the same
limits. A host without limits reserves nothing.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import time

import run_common
import run_record

# Each agent session reserves `sessionCPUs`, `sessionGiB` and `sessionSpoolGiB`. An early setup starts only while fewer
# than `sessions` agents are at work, one of them kept for the brief whose turn it is (early_dispatch.py). Setup leaves
# `proofReserveCPUs` and `proofReserveGiB` free for jobs. `memoryFloorGiB` of physical memory always stays free.
LIMITS = {"sessions": 3, "cpus": 8, "memoryGiB": 48, "memoryFloorGiB": 8, "downloads": 5, "spoolGiB": 24,
          "sessionCPUs": 2, "sessionGiB": 8, "sessionSpoolGiB": 1, "proofReserveCPUs": 1, "proofReserveGiB": 2}
POSITIVE = ("sessions", "cpus", "memoryGiB", "sessionCPUs", "sessionGiB")

# The states of a job (jobs/lifecycle.py) that still move by themselves, so the phase that submitted it waits.
OUTSTANDING = ("waiting", "deferred", "queued", "running", "finished")
# The states that neither move by themselves nor are a return.
STUCK = ("uncommitted", "invalid", "unschedulable", "blocked", "held")


def configured(stored: dict | None, changes: dict) -> dict:
    """The limits with CHANGES applied. Only known limits, and only whole numbers that leave room for a session."""
    limits = {**LIMITS, **{k: v for k, v in (stored or {}).items() if k in LIMITS}}
    for name, value in changes.items():
        if name not in LIMITS:
            raise ValueError(f"unknown machine limit {name}: choose from {', '.join(LIMITS)}")
        try:
            limits[name] = int(value)
        except (TypeError, ValueError):
            raise ValueError(f"{name} is a whole number") from None
    if min(limits.values()) < 0 or min(limits[name] for name in POSITIVE) < 1:
        raise ValueError(f"no limit may be negative, and {', '.join(POSITIVE)} must be at least 1")
    return limits


def stamp_epoch(stamp):
    """Seconds since the epoch for a time as the tools write it (ISO 8601, `Z` or an offset), or None."""
    if not stamp:
        return None
    try:
        when = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except ValueError:
        return None
    return (when if when.tzinfo else when.replace(tzinfo=timezone.utc)).timestamp()


def jobs_of(mine, since, outstanding=OUTSTANDING):
    """From the view's rows of a run's own jobs: which are outstanding, and which returned after SINCE (epoch
    seconds: when the run's last leg ended), by the end of their last attempt. A superseded job is neither
    outstanding nor stuck, so a replaced failure never holds a phase up for good."""
    active = [j for j in mine if not j.get("supersededBy")]
    out = [j["id"] for j in active if j.get("state") in outstanding]
    back = [j["id"] for j in mine if j.get("state") not in outstanding and since is not None and any(
        (stamp_epoch(a.get("finishedAt")) or 0) > since for a in j.get("attempts") or [])]
    # A job that will not start as things are, and has never run: nothing came back for the run to read, and nothing will.
    stuck = [f"{j['id']} ({j.get('state')})" for j in active if j.get("state") in STUCK and not j.get("attempts")]
    rows = [reason for job in active for reason in job.get("operationalReasons", [])]
    return {"outstanding": out, "returnedSince": back, "stuck": stuck, "all": len(mine),
            **({"observations": rows} if rows else {})}


def _pipeline():
    """The runner's modules, which live beside the tools and are loaded only when a budget is used."""
    modules = str(Path(__file__).resolve().parents[2] / "jobs")
    if modules not in sys.path:
        sys.path.append(modules)
    import pipeline
    return pipeline


def collector_observations(root):
    """Outstanding hook failures can outlive their phase. Read the collector's small record directly."""
    if not (root / "jobs/pipeline.py").is_file():
        return []
    pipeline = _pipeline()
    path = pipeline.load_config()["runner"]["state_dir"] / "last-collect.json"
    try:
        record = json.loads(path.read_bytes())
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        return [{"job": "collector", "reason": "observation-unavailable", "level": "action",
                 "source": "collector", "observedAt": None}]
    incidents = pipeline.job_attention.hooks(record, [], [], None)
    return [{"job": job, "reason": "collection-hook", "level": "action", "source": "collector",
             "hook": key, "occurrence": value["openedAt"], "observedAt": value["openedAt"]}
            for key, value in incidents.items() if not value.get("clearedAt") for job in value["jobs"] or ["collector"]]


class QueueReadError(ValueError):
    """Reading the verification job queue or a workspace head failed transiently."""


class HostBudget:
    """The budget of the checkout at ROOT, and what the queue asks the runner about a run's jobs."""

    def __init__(self, root):
        self.root = Path(root)
        self.pipeline = _pipeline()
        import assembly_capacity
        self.capacity = assembly_capacity
        config = self.pipeline.load_config()
        self.state = config["runner"]["state_dir"]
        if self.state.is_relative_to(self.pipeline.ROOT):
            self.state = self.root / self.state.relative_to(self.pipeline.ROOT)
        self.store = self.pipeline.readiness.Store(config["runner"]["readiness_dir"])

    def limits(self) -> dict | None:
        """The limits in force, or None on a host that has none."""
        stored = self.capacity.read(self.state).get("policy")
        return configured(stored, {}) if stored else None

    def configure(self, limits):
        self.capacity.configure(self.state, limits)

    def reserve(self, run, phase, *, leave_for_domain=False):
        """Reserve one session for RUN, or say why it has to wait. Asking again for the same run is no second charge."""
        limits = self.limits()
        if limits is None:
            return None
        request = self.capacity.demand(limits["sessionCPUs"], limits["sessionGiB"] * 2**30,
                                       spool=limits["sessionSpoolGiB"] * 2**30)
        return self.capacity.reserve(self.state, run, request, phase != "domain", leave_for_domain=leave_for_domain)

    def release(self, run):
        self.capacity.release(self.state, run)

    def observed_view(self):
        """The exact queue view from the last jobs() decision, including readiness and resolver identities."""
        if not getattr(self, "_view", None):
            raise QueueReadError("no verification queue observation")
        return self._view[1]

    def jobs(self, run, ended=None):
        """The jobs a phase's run submitted (their `proof-producer` label is the run): those still outstanding, and
        those whose attempt ended after ENDED, the time the run's last leg ended, which the run has not read. The
        view is read once for a pass and again whenever it is older than the leg's end."""
        since = stamp_epoch(ended)
        cached = getattr(self, "_view", None)
        if cached is None or cached[0] <= (since or 0) + 1 or time.time() - cached[0] > 20:
            taken = time.time()
            try:
                ran = subprocess.run([sys.executable, str(self.root / "jobs/pipeline.py"), "view"], cwd=self.root,
                                     capture_output=True, text=True)
            except OSError as exc:
                raise QueueReadError(f"the job queue could not be read (python3 jobs/pipeline.py view): {exc}") from None
            try:
                view = json.loads(ran.stdout)
            except ValueError:
                raise QueueReadError(f"the job queue could not be read (python3 jobs/pipeline.py view): {ran.stderr.strip()[-300:]}") from None
            # "None of its jobs is outstanding" must be the queue's answer, not the look of a queue that was not read:
            # a view that says its queue is unavailable, or that lacks the line the run's workspace is on (where a
            # phase commits its jobs), answers nothing about the run. Never cache an unavailable view.
            snapshot = view.get("snapshot") or {}
            said = str((snapshot.get("views") or {}).get("queue") or "")
            if said.startswith("unavailable") or "jobs" not in view:
                raise QueueReadError(f"the job queue could not be read (python3 jobs/pipeline.py view): {said or 'no jobs in the view'}")
            cached = self._view = (taken, view)
        snapshot = cached[1].get("snapshot") or {}
        said = str((snapshot.get("views") or {}).get("queue") or "")
        if said.startswith("unavailable") or "jobs" not in cached[1]:
            raise QueueReadError(f"the job queue could not be read (python3 jobs/pipeline.py view): {said or 'no jobs in the view'}")
        if (head := self.workspace_head(run)) and head not in (snapshot.get("queueHeads") or []):
            raise QueueReadError(f"the view of the job queue does not hold the line of {run}'s workspace ({head[:12]}): its jobs "
                                 f"cannot be told from none")
        mine = [j for j in cached[1].get("jobs") or [] if (j.get("labels") or {}).get("proof-producer") == [run]]
        result = jobs_of(mine, since)
        running = {row["id"]: row["attempts"] for row in mine if row.get("attempts") and not row.get("supersededBy")}
        if running:
            result["attempts"] = running
        return result

    def workspace_head(self, run):
        """The commit the run's workspace stands on, where its jobs are committed; None when the run names no
        workspace or the workspace is gone (a landed run's). Raises when jj cannot say."""
        workspace = run_record.Run(self.root, run).read().get("workspace")
        if not workspace or not (self.root / ".jj").exists():
            return None
        try:
            known = subprocess.run(["jj", "--ignore-working-copy", "workspace", "list", "-T", 'name ++ "\n"'], cwd=self.root,
                                   capture_output=True, text=True)
        except OSError as exc:
            raise QueueReadError(f"jj could not list the workspaces: {exc}") from None
        if known.returncode != 0:
            raise QueueReadError(f"jj could not list the workspaces: {known.stderr.strip()[-200:]}")
        if workspace not in known.stdout.split():
            return None
        try:
            asked = subprocess.run(["jj", "--ignore-working-copy", "log", "--no-graph", "-r", f"{workspace}@-", "-T", 'commit_id ++ "\n"'],
                                   cwd=self.root, capture_output=True, text=True)
        except OSError as exc:
            raise QueueReadError(f"jj could not say where the workspace {workspace} stands: {exc}") from None
        if asked.returncode != 0 or not asked.stdout.split():
            raise QueueReadError(f"jj could not say where the workspace {workspace} stands: {asked.stderr.strip()[-200:]}")
        head = asked.stdout.split()[0]
        if head == run_common.JJ_ROOT_COMMIT:
            raise QueueReadError(f"jj resolved workspace {workspace} to the empty root commit")
        return head
