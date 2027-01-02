"""The machine budget that agent sessions and verification jobs share.

One file in the runner's state directory holds the limits and what each running session has reserved
(jobs/assembly_capacity.py). A launch reserves before it starts and the runner counts its jobs against the same
limits. A host without limits reserves nothing.
"""
from __future__ import annotations

from datetime import datetime, timezone
import importlib
import json
from pathlib import Path
import sys
import time

import run_common
from factory.briefs import run_record

# Each agent session reserves `sessionCPUs`, `sessionGiB` and `sessionSpoolGiB`. An early setup starts only while fewer
# than `sessions` agents are at work, one of them kept for the brief whose turn it is (early_dispatch.py). Setup leaves
# `proofReserveCPUs` and `proofReserveGiB` free for jobs. `memoryFloorGiB` of physical memory always stays free.
LIMITS = {"sessions": 3, "cpus": 8, "memoryGiB": 48, "memoryFloorGiB": 8, "downloads": 5, "spoolGiB": 24,
          "sessionCPUs": 2, "sessionGiB": 8, "sessionSpoolGiB": 1, "proofReserveCPUs": 1, "proofReserveGiB": 2}
POSITIVE = ("sessions", "cpus", "memoryGiB", "sessionCPUs", "sessionGiB")

# The states of a job (jobs/lifecycle.py) that still move by themselves, so the phase that submitted it waits.
OUTSTANDING = run_common.OUTSTANDING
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


def jobs_of(mine, since, outstanding=OUTSTANDING, resting=frozenset()):
    """From the view's rows of a run's own jobs: which are outstanding, and which returned after SINCE (epoch
    seconds: when the run's last leg ended), by the end of their last attempt. A superseded job is neither
    outstanding nor stuck, so a replaced failure never holds a phase up for good. RESTING ones have returned, and nobody collects
    them now (held_back.py)."""
    active = [j for j in mine if not j.get("supersededBy")]
    moves = lambda j: j.get("state") in outstanding and j["id"] not in resting
    out = [j["id"] for j in active if moves(j)]
    said = {j["id"]: {"state": j["state"], "why": j.get("why")} for j in active if moves(j)}
    back = [j["id"] for j in mine if not moves(j) and since is not None and any(
        (stamp_epoch(a.get("finishedAt")) or 0) > since for a in j.get("attempts") or [])]
    # A job that will not start as things are, and has never run: nothing came back for the run to read, and nothing will.
    stuck = [f"{j['id']} ({j.get('state')})" for j in active if j.get("state") in STUCK and not j.get("attempts")]
    rows = [reason for job in active for reason in job.get("operationalReasons", [])]
    return {"outstanding": out, "returnedSince": back, "stuck": stuck, "all": len(mine),
            **({"outstandingWhy": said} if said else {}), **({"observations": rows} if rows else {})}


def outstanding_work(jobs, most=3):
    """What the outstanding jobs of a `jobs_of` answer wait for, by name. The queue's own reason names a missing
    receipt. Finished jobs come first, since they need only a collect."""
    said = jobs.get("outstandingWhy") or {}
    outstanding = jobs["outstanding"]
    count = len(outstanding)
    # Leave negative limits and other slice arguments to ids[:most] below.
    keep = most if isinstance(most, int) and most >= 0 else count
    done, rest = [], []
    finished = 0
    for ident in outstanding:
        if (said.get(ident) or {}).get("state") == "finished":
            finished += 1
            preview = done
        else:
            preview = rest
        if len(preview) < keep:
            preview.append(ident)

    def named(ids, total):
        lines = []
        for ident in ids[:most]:
            row = said.get(ident) or {}
            why = " ".join(str(row.get("why") or row.get("state") or "outstanding").split())
            lines.append(f"{ident}: {why if len(why) <= 120 else why[:117] + '...'}")
        return "; ".join(lines) + (f"; and {total - most} more" if total > most else "")

    waiting = count - finished
    parts = [f"{count} outstanding job{'s' if count > 1 else ''}"]
    if finished:
        parts.append(f"{finished} only to collect (python3 jobs/pipeline.py collect): {named(done, finished)}")
    if waiting:
        parts.append(f"{waiting} not finished: {named(rest, waiting)}")
    return ". ".join(parts)


def _module(name):
    """One of the runner's modules, which live beside the tools and are loaded only when a budget is used."""
    modules = str(Path(__file__).resolve().parents[3] / "jobs")
    if modules not in sys.path:
        sys.path.append(modules)
    return importlib.import_module(name)


def _pipeline():
    return _module("pipeline")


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

    def reserve(self, run, phase, *, early=False, leave_for_domain=False, seen=None):
        """Reserve one session for RUN, or say why it has to wait. Asking again for the same run is no second charge."""
        limits = self.limits()
        if limits is None:
            return None
        request = self.capacity.demand(limits["sessionCPUs"], limits["sessionGiB"] * 2**30,
                                       spool=limits["sessionSpoolGiB"] * 2**30)
        return self.capacity.reserve(self.state, run, request, phase != "domain", early=early, leave_for_domain=leave_for_domain, seen=seen)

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
        self._view = None  # Only a successful decision exposes evidence or permits reuse.
        if cached is None or cached[0] <= (since or 0) + 1 or time.time() - cached[0] > 20:
            taken = time.time()
            try:
                view = run_common.view(self.root)
            except (OSError, UnicodeError) as exc:
                raise QueueReadError(f"the job queue could not be read (python3 jobs/pipeline.py view): {exc}") from None
            # The runner can return JSON even when it could not read its state (exit 4).
            snapshot = view and view.get("snapshot")
            views = snapshot.get("views") if isinstance(snapshot, dict) else None
            if (not isinstance(views, dict) or views.get("queue") != "available"
                    or views.get("live") != "available" or not isinstance(snapshot.get("queueHeads"), list)):
                raise QueueReadError("the job queue or runner state could not be read (python3 jobs/pipeline.py view)")
            cached = (taken, view)
        # A worker can commit between the view and this check, including on a second parent of a merge.
        # Don't reuse an incomplete view on retry.
        view = cached[1]
        for head in self.workspace_heads(run):
            if head not in view["snapshot"]["queueHeads"]:
                raise QueueReadError(f"the view of the job queue does not hold the line of {run}'s workspace ({head[:12]}): "
                                     "its jobs cannot be told from none")
        try:
            mine = [j for j in view["jobs"] if (j.get("labels") or {}).get("proof-producer") == [run]]
            result = jobs_of(mine, since, resting=_module("held_back").resting(self.root, view))
            running = {row["id"]: row["attempts"] for row in mine if row.get("attempts") and not row.get("supersededBy")}
        except (TypeError, KeyError, AttributeError) as exc:
            raise QueueReadError(f"invalid job in the verification queue view: {exc}") from None
        if running:
            result["attempts"] = running
        self._view = cached
        return result

    def workspace_heads(self, run):
        """All committed parents in one jj observation. A run without a workspace or a landed one may have none."""
        try:
            workspace = run_record.Run(self.root, run).read(strict=True).get("workspace")
        except run_common.Problem as exc:
            raise QueueReadError(str(exc)) from None
        if not workspace or not (self.root / ".jj").exists():
            return []
        try:
            known = run_common.jj(self.root, "workspace", "list", "-T",
                                  r'name ++ "\0" ++ target.parents().map(|p| p.commit_id()).join(" ") ++ "\0"',
                                  snapshot=False)
        except OSError as exc:
            raise QueueReadError(f"jj could not list the workspaces: {exc}") from None
        fields = known.stdout.split("\0")
        if known.returncode or len(fields) < 3 or len(fields) % 2 == 0 or fields[-1]:
            raise QueueReadError(f"jj could not list the workspaces: {known.stderr.strip()[-200:]}")
        for name, parents in zip(fields[::2], fields[1::2]):
            if name != workspace:
                continue
            heads = parents.split()
            if not heads:
                raise QueueReadError(f"jj could not say where the workspace {workspace} stands")
            if run_common.JJ_ROOT_COMMIT in heads:
                raise QueueReadError(f"jj resolved workspace {workspace} to the empty root commit")
            return heads
        return []
