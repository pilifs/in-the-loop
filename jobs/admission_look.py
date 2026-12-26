"""What one pass of the runner over its queue looks at, and the same decision made from that alone.

The loop in pipeline.py decides. It tells a `Pass` what it read, and the pass is kept when one of its answers is new
(factory/base/decided.py). `answers` decides again from what was kept. While the two agree, nothing is missing in it.
"""
from __future__ import annotations

from datetime import datetime, timezone
import re

import assembly_capacity
from factory.base import decided
import runner_capacity
import scheduling
import worker_slots

DECISION = "jobs/start"
SETTINGS = ("workers", "cpus", "memory", "memory_floor", "job_memory_max", "fetch_slots", "disk_mode", "disk_floor", "disk_recover")
SAID = ("state", "why", "earlyReason", "resourceWait")
FIGURE = re.compile(r"\d[\d.,:]*")


class Pass:
    def __init__(self, runner, folder, queue, early, urgent, **read):
        self.runner, self.folder, self.jobs, self.started = runner, folder, {}, []
        self.known = None    # what the loop asked about prerequisites
        self.basis = None
        with decided.recording(folder, DECISION, "queue"):
            # A worker moves a job out of running into finished or broken under this same lock.
            # Copy only the fields it changes here. Saving and reporting a gap happen after release.
            with runner.lock:
                began = datetime.now(timezone.utc)
                # An attempt says only the second of its end, so a pass names those that ended since the last one that was saved. They
                # stay on the list until that second is over.
                if (saved := getattr(runner, "saved_ends", None)) and saved[0] < began.replace(microsecond=0):
                    del runner.ended[:saved[1]]
                    runner.saved_ends = None
                running, ended, broken = self._running(), runner.ended.copy(), runner.broken.copy()
            self.ends = began, len(ended)
            order, last = [job["id"] for job, _, _ in queue], getattr(runner, "answered", {})
            present = set(order)
            self.basis = {"order": order, "early": sorted(early), "urgent": sorted(urgent), **read,
                          "running": running, "settings": {k: runner.runner.get(k) for k in SETTINGS}, "level": runner.code["formatLevel"],
                          # Why a job in one of the commits isn't in the order: it had ended, or this runner had set it aside since it read them.
                          "began": began.isoformat(timespec="milliseconds"), "since": runner.since, "ended": ended, "broken": sorted(broken),
                          "aside": {job: last[job][0] if job in last else None for job in getattr(runner, "found", ()) if job not in present},
                          "scanClaims": sorted(job for job in getattr(runner, "scan_claims", ()) if job in runner.specs),
                          **({"stagingHolds": sorted(runner.staging_holds)} if getattr(runner, "staging_holds", None) else {}),
                          "stagedAway": {job: row.get("status") for job, row in getattr(runner, "staged_away", {}).items()},
                          "rehearsal": runner.release_job and runner.release_job["id"]}

    def _running(self):
        return [[job, e["cpus"], e["memory"]] for job, e in list(self.runner.running.items())]

    def _heard(self):
        """Of the jobs at work: which ones still were when the loop asked about prerequisites, and which had written a result already.
        A job stays at work until its files are safe."""
        if self.known is None:
            return None
        found, running = self.known.statuses.found, sorted(self.known.running)
        return {"running": running, "results": {job: found[job] for job in {*running, *(row[0] for row in self.basis["running"])} if found.get(job)}}

    def at_work(self):
        if self.basis is not None:
            with decided.recording(self.folder, DECISION, "queue"):
                return self._running()
            self.basis = None  # a partial snapshot cannot be replayed

    def read(self, job, **what):
        """What the loop has just read of a job. None and False say nothing and are left out."""
        self.jobs.setdefault(job, {}).update({k: v for k, v in what.items() if v is not None and v is not False})

    def save(self, decisions):
        """Keep the pass if the answer for a job is new. Free memory moves all the time, so a figure in a reason makes none new."""
        if self.basis is None:
            return
        with decided.recording(self.folder, DECISION, "queue"):
            said = {job: {k: d[k] for k in SAID if d.get(k) is not None} for job, d in decisions.items()}
            shapes = {job: (d["state"], FIGURE.sub("#", d.get("why") or "")) for job, d in said.items()}
            last = getattr(self.runner, "answered", {})
            if self.started or any(last.get(job) != shape for job, shape in shapes.items()):
                basis = {**self.basis, "jobs": self.jobs, "left": getattr(self.runner, "held", {}), "heard": self._heard()}
                if decided.save(self.folder, DECISION, "queue", basis, {"started": self.started, "jobs": said}, code=self.runner.code["digest"]):
                    self.runner.saved_ends = self.ends
                    self.runner.answered = {job: shape for job, shape in {**last, **shapes}.items() if job not in self.started}


def answers(basis) -> dict:
    """The jobs that start in a pass, and the state of each one that doesn't, from what was kept of it."""
    started, states, running, foreground = [], {}, list(basis["running"]), False
    handover = basis.get("handover") or {}
    wanted = handover.get("wanted")
    for place, job in enumerate(basis["order"]):
        read = basis["jobs"].get(job)
        if read is None or read.get("closed"):
            continue
        if read["level"] > basis["level"]:
            states[job], wanted = "held", wanted or read.get("landedReads")
            continue
        plan, early = read.get("plan") or {}, job in basis["early"]
        needs = read.get("needs", [])
        states[job] = scheduling.decide({}, read.get("problems", []), plan.get("cannotRun", []), needs)[0]
        if states[job] in ("queued", "waiting") and any(need["state"] == "unread" for need in needs):
            states[job] = "unread"
        if states[job] != "queued":
            continue
        states[job] = "waiting" if read.get("storage") else "deferred"
        if (read.get("storage") or basis.get("drain") or read.get("unpermitted") or handover.get("steady") and wanted
                or early and foreground):
            continue
        if "memory" not in read:    # never in the runner's own row, but itl can ask about a job that the runner passed over
            states[job] = "unread"
            continue
        running = read.get("running", running)
        full, disk = _full(read, plan, basis["settings"], running, early), read.get("disk") or {}
        if not full and "storageFault" in read:
            states[job] = "waiting"
        elif early and (full or not disk or disk["held"]) or not full and read.get("changed"):
            pass
        elif full or disk.get("held") and basis["settings"]["disk_mode"] == "enforce":
            if read.get("shared") or read.get("budget"):    # a smaller job behind this one may still start
                foreground = True
            elif not running and not basis["watch"]:
                del states[job]       # a runner that doesn't wait says so and ends
                break
            else:
                states.update({later: "deferred" for later in basis["order"][place + 1:]})
                break
        else:
            del states[job]
            if not read.get("taken"):
                started.append(job)
                running = [*running, [job, plan["cpus"], read["memory"]]]
    return {"started": started, "jobs": states}


def _full(read, plan, settings, running, early):
    """Whether the runner or the shared budget has no room for a job, by the checks of `Runner.fits` and `early_fits`."""
    seen, request, probes = read.get("budget"), read.get("request"), read.get("probes") or [{}]
    used, reserved = sum(r[1] for r in running), sum(r[2] for r in running)

    def fits(cpus, memory, probe):
        return (worker_slots.room(len(running), settings["workers"])
                and not runner_capacity.exceeded(used + cpus, reserved + memory, settings["cpus"], settings["memory"])
                and not runner_capacity.below_floor(probe.get("availableBytes"), settings["memory_floor"], memory))
    if not fits(plan["cpus"], read["memory"], probes[0]):
        return True
    if not early:
        return bool(seen and assembly_capacity.judge(seen, request))
    if (not worker_slots.room(len(running), settings["workers"], early=True) or read.get("fetches") and settings["fetch_slots"] < 2
            or not seen or assembly_capacity.judge_early(seen, request, read.get("fetches"))):
        return True
    spare = assembly_capacity.headroom(seen)
    return not fits(request["cpus"] + spare["cpus"], request["memory"] + spare["memory"], probes[-1])
