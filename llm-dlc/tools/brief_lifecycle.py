"""Read-only public brief history. The same projection is used locally, on a cut and at export.

Only phase records and the per-run turn ledger are read. Neither session totals nor
elapsed time between legs can establish what a leg spent or how long it waited.
"""
from collections import defaultdict
from datetime import datetime
import json
import math
from pathlib import Path
import re

from factory.briefs.queue_state import PHASES, STEPS

FOLDER = Path("llm-dlc/loop-summaries")
RUN = re.compile(r"[a-z0-9][a-z0-9-]{0,47}")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})")
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,79}")
JOB = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,159}")
SOURCES = ("watch.json", "turns.jsonl")
PREPARATION_STATES = ("reserved", "running", "waiting", "stopped", "ready", "blocked", "stale", "consumed", "cancelled")
PREPARATION_TIMES = ("started", "readyAt", "foregroundAt", "consumedAt", "blockedAt", "invalidatedAt", "cancelledAt")
# The last row, `reopen`, `setup-continued` and `case-job-checkpoint` stand only in old logs (llm-dlc/retired.md).
STAGES = {"add", "done", "remove", "release", "reopen", "archive-dead-letter", "dead-letter",
          "reported", "setup-continued", "setup-reused", "case-job-checkpoint", "review-pending",
          "review-waived", "review-skipped", "review-warning", "final-pending", "final-skipped", "final-warning",
          "delegate", "await-round", "settled"}


def _label(value, pattern=LABEL):
    return value if isinstance(value, str) and pattern.fullmatch(value) else None


def _date(value):
    if isinstance(value, str) and DATE.fullmatch(value):
        try:
            if datetime.fromisoformat(value).tzinfo and len(value) <= 40:
                return value
        except ValueError:
            pass
    return None


def _nonnegative(value):
    if type(value) in (int, float) and 0 <= value < 2**53 and math.isfinite(value):
        return value
    return None


def _settings(doc, phase):
    if phase in ("domain", "final"):
        keys = ("client", "model", "effort")
    else:
        keys = (phase + "Client", phase, phase + "Effort")
    return [_label(doc.get(k)) for k in keys]


def selected(raw, source, run):
    """Allowlist for private captures as well as the interactive reader."""
    if source == "watch.json":
        doc = json.loads(raw)
        if doc.get("name", run) != run:
            raise ValueError("foreign run")
        def safe(row):
            return dict(client=_label(row.get("client")), model=_label(row.get("model")),
                        effort=_label(row.get("effort")), started=_date(row.get("started")),
                        ended=_date(row.get("ended")),
                        status=row.get("status") if type(row.get("status")) is int else None)
        return {**safe(doc), "legs": [safe(x) for x in doc.get("legs") or []]}
    rows = []
    for line in raw[:raw.rfind(b"\n")+1].splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get("schema") != "turn-cost/v1":
            continue
        if row.get("run") not in (None, run, "single-" + run):
            raise ValueError("foreign turn")
        split = row.get("split") or {}
        seconds = split.get("jobWaitSeconds") if split.get("schema") == "turn-split/v1" else None
        rows.append(dict(key=_label(row.get("key")), at=_date(row.get("at")),
                         usd=_nonnegative(row.get("turnUsd")), wait=_nonnegative(seconds)))
    return rows


def paths(root, run):
    if not _label(run, RUN):
        return []
    folder = Path(root) / FOLDER / ("single-" + run)
    if folder.is_symlink() or folder.parent.is_symlink():
        return []
    return [folder / file for file in SOURCES]


def _read_run(root, run):
    result = {}
    for path in paths(root, run):
        if path.is_symlink() or not path.is_file():
            continue
        try:
            result[path.name] = selected(path.read_bytes(), path.name, run)
        except (OSError, TypeError, ValueError, AttributeError):
            # Unparseable evidence conveys no facts. Never fill it with a session total.
            continue
    return result


def by_entry(rows):
    events, manual = defaultdict(list), defaultdict(list)
    for row in rows:
        if row.get("action") == "manual-watcher-handover":
            manual[row.get("run")].append(row)
        elif row.get("name"):
            events[row["name"]].append(row)
    return events, manual


def _preparations(entry):
    """Only direct prior attempts belong to this entry. Never traverse retained snapshots recursively."""
    current = entry.get("preparation")
    if not isinstance(current, dict):
        return []
    prior = current.get("prior")
    attempts = [*prior, current] if isinstance(prior, list) else [current]
    return [p for p in attempts if isinstance(p, dict) and p.get("state") in PREPARATION_STATES]


def runs(entry, events):
    """The same setup can later become the ordinary setup. Bind each run only once."""
    result = {("setup", name): {} for p in _preparations(entry) if (name := _label(p.get("run"), RUN))}
    early_runs = set(result)
    for event in events:
        info = event.get("ranWith")
        if not isinstance(info, dict):
            info = {}
        phase, name = info.get("phase"), event.get("run")
        if event.get("action") == "start" and _label(name, RUN):
            if not phase and ("setup", name) in early_runs:
                phase = "setup"
            if not phase:
                # Older journals omit ranWith. Prefer an explicit association over a suffix.
                phase = next((p for p, r in (entry.get("runs") or {}).items() if r == name),
                             next((p for p in ("setup", "generate") if name.endswith("-" + p)), "domain"))
            if phase in PHASES:
                result[phase, name] = info
        for key in ("before", "after"):
            view = event.get(key)
            if isinstance(view, dict) and isinstance(view.get("runs"), dict):
                for phase, name in view["runs"].items():
                    if phase in PHASES and _label(name, RUN):
                        result.setdefault((phase, name), {})
    for phase, name in (entry.get("runs") or {}).items():
        if phase in PHASES and _label(name, RUN):
            if not result.get((phase, name)):
                result[phase, name] = (entry.get("ranWith") or {}).get(phase) or {}
    return result


def _turns(legs, rows):
    matched = defaultdict(list)
    seen = {}
    uncertain = False
    for row in rows:
        key = row.get("key")
        if not isinstance(key, str) or not key:
            uncertain = True
            continue
        if key in seen:
            if row != seen[key]:
                return {}, True
            continue
        seen[key] = row
        if len(legs) == 1:
            matched[0].append(row)
            continue
        at = _date(row.get("at"))
        candidates = []
        if at:
            # Turn timestamps have second precision. A boundary shared by
            # two legs is ambiguous and is never assigned to both.
            stamp = int(datetime.fromisoformat(at).timestamp())
            for i, leg in enumerate(legs):
                start, end = _date(leg.get("started")), _date(leg.get("ended"))
                if start and (end or i == len(legs)-1) and int(datetime.fromisoformat(start).timestamp()) <= stamp:
                    if not end or stamp <= int(datetime.fromisoformat(end).timestamp()):
                        candidates.append(i)
        if len(candidates) == 1:
            matched[candidates[0]].append(row)
        else:
            uncertain = True
    return matched, uncertain


def _executions(entry, phase, run, record, data, times, prep=None):
    watch = data.get("watch.json", {})
    if prep and not (watch or data.get("turns.jsonl")) and prep["state"] in ("reserved", "blocked", "cancelled", "stale"):
        # Reservation timestamps alone cannot establish a launched leg.
        return
    legs = watch.get("legs") or [{}]
    turns, uncertain = _turns(legs, data.get("turns.jsonl", []))
    current = (entry.get("runs") or {}).get(phase) == run
    land_step = "domain-land" if phase in ("review", "final") else f"{phase}-land"
    landed = bool((entry.get("landed") or {}).get(run)) or current and land_step in entry.get("done", [])
    wait = entry.get("waiting") or {}
    early = prep and prep["state"] in ("running", "waiting")
    for i, leg in enumerate(legs):
        last = i == len(legs)-1
        started, ended = _date(leg.get("started")), _date(leg.get("ended"))
        source = "watch" if started or ended else "unknown"
        if not watch.get("legs"):
            started, ended = _date(watch.get("started")), _date(watch.get("ended"))
            if started or ended:
                source = "watch"
            elif not prep:
                # Reservation, readiness and foreground handoff times cannot date execution.
                started, ended = times.get((run, "start")), times.get((run, "land"))
                if started or ended:
                    source = "journal"
        reported = _settings(leg, "domain")
        if not any(reported) and last:
            reported = _settings(watch, "domain")
        if not any(reported) and i == 0:
            reported = _settings(record.get("settings") or {}, phase)
        configured = _settings((prep or entry).get("settings") or {}, phase) if current or prep else [None]*3
        client, model, effort = reported if any(reported) else configured
        settings = "recorded" if any(reported) else "configured" if any(configured) else "unknown"
        waiting = last and (wait.get("run") == run and wait.get("legs") in (None, i+1)
                            or bool(early and prep["state"] == "waiting"))
        jobs = set()
        if last and prep and isinstance(prep.get("jobs"), list):
            jobs.update(job for value in prep["jobs"] if (job := _label(value, JOB)))
        if last and (waiting or current and entry.get("state") == phase):
            for obs in entry.get("jobObservations") or []:
                if obs.get("source") == "proving-session" or obs.get("job") == run:
                    continue
                job = _label(obs.get("job"), JOB)
                if job and obs.get("run", run) == run:
                    jobs.add(job)
                    waiting |= obs.get("level") == "wait"
        costs = turns.get(i, [])
        known = [t["usd"] for t in costs if t.get("usd") is not None]
        measured = [t["wait"] for t in costs if t.get("wait") is not None]
        complete = not uncertain and len(known) == len(costs)
        code = leg.get("status")
        status = ("failed" if type(code) is int and code != 0 else "landed" if last and landed else
                  "waiting" if waiting else "finished" if code == 0 else "stopped" if ended else
                  "open" if started and (early or current and not prep) else "unknown")
        yield dict(phase=phase, run=run, leg=i+1 if watch.get("legs") else None,
                   started=started, ended=ended, status=status, timeSource=source,
                   client=client, model=model, effort=effort, settingsSource=settings,
                   jobs=sorted(jobs), waiting=True if waiting else None,
                   waitingMs=round(1000 * sum(measured)) if measured and not uncertain and len(measured) == len(costs) else None,
                   usd=round(sum(known), 6) if known else None,
                   costSource="unknown" if not known else "turns" if complete else "partial")


def project(entry, events, manual, read):
    intake = entry.get("intake") or {}
    submitted = _date(intake.get("received"))
    stages, times = [], {}
    def stage(step, when, source):
        stages.append(dict(step=step, at=_date(when), source=source))

    if submitted:
        stage("submitted", submitted, "queue")
    bindings = runs(entry, events)
    observed = set()
    interventions = set()
    for row in events:
        action, at = row.get("action"), _date(row.get("time"))
        if action in STAGES:
            stage(action, at, "journal")
            observed.add(action)
        if action == "start":
            times.setdefault((row.get("run"), "start"), at)
        if action != "transition":
            continue
        for i, op in enumerate(row.get("operations") or []):
            if (op.get("actor") == "watcher" and op.get("event") in ("hold", "resume", "return", "remove")
                    and row.get("id")):
                interventions.add((row["id"], i))
        after, before = row.get("after") or {}, row.get("before") or {}
        for step in after.get("done") or []:
            if step not in STEPS or step in (before.get("done") or []):
                continue
            stage(step, at, "journal")
            observed.add(step)
            phase, _, edge = step.partition("-")
            run = (after.get("runs") or {}).get(phase)
            if run and edge:
                times[run, edge] = at
    for step in ["add", *(entry.get("done") or []), *(["done"] if entry.get("state") == "done" else [])]:
        if step not in observed and (step in STEPS or step in ("add", "done")):
            stage(step, entry.get({"add": "added", "done": "ended"}.get(step)), "queue")
    attempts = _preparations(entry)
    by_run = {_label(p.get("run"), RUN): p for p in attempts}
    executions = []
    for (phase, run), record in bindings.items():
        interventions.update(m["id"] for m in manual.get(run, []) if isinstance(m.get("id"), str))
        prep = by_run.get(run) if phase == "setup" else None
        executions.extend(_executions(entry, phase, run, record, read(run), times, prep))
    complete = bool(events and all(s["at"] for s in stages)
                    and all(e["leg"] and e["started"] and e["ended"] for e in executions))
    project = re.match(r"^verification/projects/([\w.-]+/[\w.-]+)/", str(entry.get("project") or ""), re.ASCII)
    proof = bool(entry.get("project") or entry.get("brief") or entry.get("generatedBy")
                 or entry.get("kind") == "pull-requests")
    review = (entry.get("reviewNote") or {}).get("status")
    state = entry.get("state")
    archived = (entry.get("deadLetter") or {}).get("archive")
    outcome = "archived" if archived else "blocked" if entry.get("deadLetter") else state if state in ("done", "removed") else None
    result = dict(v=1, submitted=submitted,
                  admission=intake.get("mode") if intake.get("mode") in ("manual", "auto") else None,
                  project=project[1] if project and project[1][0].isalnum() and len(project[1]) <= 160 else None,
                  workflow="proof" if proof else "brief", outcome=outcome,
                  review=review if review in ("ok", "skipped", "waived", "pending", "warning", "failed") else None,
                  watcherInterventions=len(interventions) if interventions else None,
                  history="complete" if complete else "partial" if events or bindings else "unknown",
                  stages=stages, executions=executions)
    if attempts:
        # Keep settings, generation, location, notes, and rejection reasons off the wire.
        result["preparations"] = [
            dict(state=p["state"], run=_label(p.get("run"), RUN), draining=p.get("draining") is True,
                 **{key: _date(p.get(key)) for key in PREPARATION_TIMES})
            for p in attempts
        ]
    # Leave room for the case and transport envelope. Never truncate source identities.
    while len(json.dumps(result)) > 300_000:
        result["history"] = "partial"
        if len(stages) > 128:
            del stages[:len(stages)//2]
        elif len(result.get("preparations", [])) > 128:
            del result["preparations"][:len(result["preparations"])//2]
        elif executions:
            del executions[:max(1, len(executions)//2)]
        else:
            break
    return result


def lifecycle(root, entry, rows):
    events, manual = by_entry(rows)
    return project(entry, events.get(entry["name"], []), manual, lambda run: _read_run(root, run))


class History:
    """Exporter-local index. Only a changed run needs to reopen watcher evidence."""

    def __init__(self, root, rows=()):
        self.root = Path(root)
        self.cache = {}
        self.owners = defaultdict(set)
        self.reindex(rows)
        frozen = self.root / "lifecycle.json"
        self.frozen = (json.loads(frozen.read_bytes()) if (self.root.parent / "cut.json").is_file()
                       and frozen.is_file() and not frozen.is_symlink() else None)

    def fork(self):
        # Discard a failed or dry cycle's new evidence stamps with the cycle.
        import copy
        clone = copy.copy(self)
        clone.cache = dict(self.cache)
        clone.owners = defaultdict(set, {k: set(v) for k, v in self.owners.items()})
        return clone

    def reindex(self, rows):
        self.events, self.manual = by_entry(rows)
        self.owners.clear()

    def stamp(self, run):
        stamps = []
        for path in paths(self.root, run):
            try:
                st = path.lstat()
                stamps.append((st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns))
            except OSError:
                stamps.append(None)
        return stamps

    def changed(self):
        return {name for run, names in self.owners.items()
                if self.cache[run][0] != self.stamp(run) for name in names}

    def case(self, entry):
        name = entry["name"]

        def evidence(run):
            if self.frozen is not None:
                return self.frozen.get(run, {})
            stamp = self.stamp(run)
            if run not in self.cache or self.cache[run][0] != stamp:
                self.cache[run] = (stamp, _read_run(self.root, run))
            self.owners[run].add(name)
            return self.cache[run][1]

        return project(entry, self.events.get(name, []), self.manual, evidence)
