"""Measure writer metrics publication locally. Print aggregates only.

Read one SQLite snapshot. Optionally sample transitions in memory first. No
delivery is claimed, acknowledged or rescheduled. Times in the ledger are
creation of *work*, not completion. Neither a Git timestamp nor absence of
an outstanding lease is a publication clock.
"""
from __future__ import annotations

import argparse
from bisect import bisect_left, bisect_right
from collections import Counter
from dataclasses import dataclass
import json
import math
from pathlib import Path
import re
import sqlite3
from statistics import median
import subprocess
import time

from commit_writer import full_sha
from viewer_export import coverage_policy
from viewer_export.readers import GitPinned
from writer_ledger import Ledger
from writer_projections import METRICS_WINDOW, layout, metric_sessions


def distribution(values):
    data = sorted(v for v in values if v is not None and v >= 0)
    return {
        "count": len(data),
        "median": median(data) if data else None,
        "p95": data[math.ceil(.95 * len(data)) - 1] if data else None,
        "max": data[-1] if data else None,
    }


@dataclass(frozen=True)
class Landing:
    revision: str
    indexed: float
    paths: tuple[str, ...]


@dataclass(frozen=True)
class Request:
    rank: int
    created: float
    event: str


def opportunities(landings, requests, now, *, quiet=None, bound=METRICS_WINDOW, views=()):
    """Ideal eligibility clock, no contention. The input is the latest
    indexed canonical tree at expiry, including work scheduled late. Use
    every intervening edit even when the same path changed twice.
    """
    times = [row.indexed for row in landings]
    ordered = sorted(requests, key=lambda r: r.created)
    full = batches = cursor = pos = late = waiting = 0
    widths, ages, sizes = [], [], []
    published = sorted(source for source, _, _ in views)
    matched = Counter()
    split = missing = 0
    while pos < len(ordered):
        if ordered[pos].rank <= cursor:
            late += 1
            pos += 1
            continue
        start = pos
        limit = due = ordered[start].created + bound
        if quiet is not None:
            due = min(limit, ordered[start].created + quiet)
        batch = []
        batch_late = 0
        while pos < len(ordered) and ordered[pos].created <= due:
            if ordered[pos].rank <= cursor:
                batch_late += 1
            else:
                batch.append(ordered[pos])
            # The legacy policy debounced every pending delivery. Only at consumption
            # does metric_scope() recognize a delayed, already covered input.
            if quiet is not None:
                due = min(limit, ordered[pos].created + quiet)
            pos += 1
        if due > now:
            for row in ordered[start:]:
                if row.rank <= cursor:
                    late += 1
                else:
                    waiting += 1
            break
        late += batch_late
        end = bisect_right(times, due)
        paths = {p for landing in landings[cursor:end] for p in landing.paths}
        sessions = metric_sessions(paths)
        if sessions is None:
            full += 1
        else:
            widths.append(len(sessions))
        sizes.append(len(batch))
        ages.extend(due - row.created for row in batch)
        # The first covering input in ancestry order can cover multiple simulated batches.
        # Keep the opposite case (one batch spanning several actual inputs) separate.
        owners = {bisect_left(published, row.rank) for row in batch}
        if len(published) in owners:
            missing += 1
            owners.remove(len(published))
        split += len(owners) > 1
        matched.update(owners)
        batches += 1
        cursor = end
    return {
        "opportunities": batches, "full": full, "incrementalSessionCounts": distribution(widths),
        "requestsAtDeadline": distribution(sizes), "requestAgeSeconds": distribution(ages),
        "alreadyCoveredOnArrival": late, "stillWaiting": waiting,
        "coverageComparison": {
            "viewsCoveringMultipleBatches": sum(n > 1 for n in matched.values()),
            "extraBatchesInThoseViews": sum(n - 1 for n in matched.values()),
            "batchesSpanningMultipleViews": split,
            "batchesWithUncoveredRequests": missing,
            "viewsOutsideCompletedBatches": len(views) - len(matched),
        },
    }


class Sampling:
    """Bounded foreground observation. Missed transitions stay unknown.
    Use first sightings rather than inventing a completion time from due.
    """
    def __init__(self):
        self.samples = 0
        self.max_gap = 0
        self.sightings = {}
        self.leases = {}
        self.blocked = {}
        self.waits = {"transfer": [], "stale": []}
        self.attempts = []
        self.retries = Counter()
        self.previous = {}
        self.seq = 0

    def poll(self, db, now):
        if self.samples:
            self.max_gap = max(self.max_gap, now - self.last)
        self.last = now
        rows = db.execute("""
            SELECT seq,id,kind FROM events WHERE seq>? AND
            (kind='DevelopCheckpointPublished' OR
             (kind='ViewPublished' AND json_extract(payload,'$.aggregate')='projection/metrics'))
            ORDER BY seq""", (self.seq,))
        for seq, event, kind in rows:
            self.seq = seq
            if self.samples:
                self.sightings[event] = now
        active = {}
        for event, state, tries, reason in db.execute("""
            SELECT event,state,tries,json_extract(detail,'$.reason')
            FROM deliveries WHERE consumer='metrics' AND state!='done'"""):
            active[event] = (state, tries)
            if not self.samples or self.previous.get(event) == (state, tries):
                continue
            if state == "leased":
                self.leases[event] = now
                if event in self.blocked:
                    category, start, attempt = self.blocked.pop(event)
                    if tries == attempt + 1:
                        self.waits[category].append(now - start)
            if state == "retry":
                category = "other"
                if "waiting for private-transfer" in (reason or ""):
                    category = "transfer"
                elif "stale" in (reason or ""):
                    category = "stale"
                self.retries[category] += 1
                if category in self.waits:
                    self.blocked[event] = (category, now, tries)
            if state != "leased":
                self.leases.pop(event, None)
        for event in self.previous.keys() - active.keys():
            if event in self.leases:
                self.attempts.append(now - self.leases.pop(event))
            self.blocked.pop(event, None)
        self.samples += 1
        self.previous = active


def _ledger_file(path):
    # Ledger constructs its own mode=ro URI. Reject URI metacharacters before opening.
    path = Path(path).resolve(strict=True)
    if not path.is_file() or any(c in str(path) for c in "?#%"):
        raise ValueError("require a regular ledger file")
    return path


def observe(path, seconds, interval):
    path = _ledger_file(path)
    sampled = Sampling()
    end = time.monotonic() + seconds
    while seconds > 0:
        with Ledger(path, readonly=True) as ledger:
            ledger.db.execute("BEGIN")
            sampled.poll(ledger.db, time.time())
        left = end - time.monotonic()
        if left <= 0:
            break
        time.sleep(min(left, interval))
    return sampled


def snapshot(db):
    """Keep the transaction short. No file contents, logs or private delivery
    details are needed. Read only confirmed checkpoint facts.
    """
    db.execute("BEGIN")
    events = list(db.execute("""
        SELECT e.id,e.kind,json_object(
            'id',e.id,'before',json_extract(e.payload,'$.before'),'after',json_extract(e.payload,'$.after'),
            'changedPaths',json_extract(e.payload,'$.evidence.changedPaths'),
            'submission',json_extract(e.payload,'$.submission'),'cause',json_extract(e.payload,'$.cause'),
            'revision',json_extract(e.payload,'$.revision'),'input',json_extract(e.payload,'$.input'),
            'requested',json_extract(e.payload,'$.requested')
        ),d.created,d.state,d.tries
        FROM events e LEFT JOIN deliveries d
          ON e.id=d.event AND d.consumer=CASE e.kind WHEN 'CommitLanded' THEN 'projections' ELSE 'metrics' END
        WHERE e.kind IN ('CommitLanded','SubmissionSatisfied') OR
          (e.kind='ProjectionRequested' AND json_extract(e.payload,'$.handler')='metrics') OR
          (e.kind='ViewPublished' AND json_extract(e.payload,'$.aggregate')='projection/metrics') OR
          (e.kind='DevelopCheckpointPublished' AND json_extract(e.payload,'$.aggregate')='remote/origin/develop')
        ORDER BY e.seq"""))
    stale = db.execute("SELECT count(*) FROM attempts WHERE state='stale'").fetchone()[0]
    current = db.execute("""SELECT json_extract(payload,'$.input') FROM views
        WHERE aggregate='projection/metrics'""").fetchone()
    return events, stale, current[0] if current else None


class LocalGit(GitPinned):
    """Do not fetch missing objects or apply external diff filters."""
    def _env(self):
        return {**super()._env(), "GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": ""}

    @staticmethod
    def _parse_numstat(body):
        added = removed = binary = 0
        for row in body.strip().splitlines():
            a, d, _ = row.split(b"\t", 2)
            if a == b"-":
                binary += 1
            else:
                added += int(a)
                removed += int(d)
        return added, removed, binary

    def volume(self, base):
        raw = self._git_bytes("show", "--no-ext-diff", "--no-textconv", "--no-renames",
                              "--format=%ct %P", "--numstat", self.sha)
        header, _, body = raw.partition(b"\n")
        when, parent = header.decode().split()
        if parent != base:
            raise ValueError("unexpected render parent")
        return int(when), *self._parse_numstat(body)

    def volumes(self, renders):
        unique = list(dict.fromkeys(full_sha(revision) for _, revision in renders))
        stats = {}
        for i in range(0, len(unique), 100):
            chunk = unique[i:i + 100]
            raw = self._git_bytes("show", "--no-ext-diff", "--no-textconv", "--no-renames",
                                  "--format=%x00%H %ct %P", "--numstat", "--end-of-options",
                                  *(f"{sha}^{{commit}}" for sha in chunk))
            chunks = raw.split(b"\0")[1:]
            if len(chunks) != len(chunk):
                raise ValueError("incomplete git show volume response")
            for block in chunks:
                header, _, body = block.partition(b"\n")
                parts = header.decode().split()
                if len(parts) != 3:
                    raise ValueError("unexpected render parent")
                sha, when, parent = parts
                stats[sha] = (parent, int(when), *self._parse_numstat(body))
        out = []
        for source, revision in renders:
            sha = full_sha(revision)
            if sha not in stats:
                raise ValueError("missing render commit")
            parent, when, added, removed, binary = stats[sha]
            if parent != source:
                raise ValueError("unexpected render parent")
            out.append((when, added, removed, binary))
        return out

    def gaps(self, changed):
        """Same-tree pairs for affected sessions. Never open a log."""
        pending = set()
        for i in range(0, len(changed), 32):
            names = {sid: f"llm-dlc/traces/{sid}/" for sid in changed[i:i + 32]}
            blobs = self.read_many([p + name for p in names.values() for name in ("manifest.json", "metrics.json")])
            for sid, prefix in names.items():
                pair = [blobs.get(prefix + key) for key in ("manifest.json", "metrics.json")]
                if any(b is not None for b in pair) and coverage_policy.metrics_gap(sid, *(json.loads(b or "null") for b in pair)):
                    pending.add(sid)
        return pending


def git_measures(repo, renders, pins, line):
    dates = []
    added = removed = binary = 0
    if renders:
        for at, a, d, b in LocalGit(repo, full_sha(renders[0][1])).volumes(renders):
            dates.append(at)
            added += a
            removed += d
            binary += b
    changed = re.compile(r"llm-dlc/traces/([A-Za-z0-9_-]+)/(?:manifest|metrics)\.json")
    cursor = incomplete = checked = 0
    pending = set()
    cost = []
    for rank, revision, _ in pins:
        start = time.perf_counter()
        ids = sorted({m[1] for row in line[cursor:rank] for p in row.paths if (m := changed.fullmatch(p))})
        pending.difference_update(ids)
        if ids:
            pending.update(LocalGit(repo, full_sha(revision)).gaps(ids))
        checked += len(ids)
        incomplete += bool(pending)
        cost.append(time.perf_counter() - start)
        cursor = rank
    return {
        "linesAdded": added, "linesRemoved": removed, "binaryChanges": binary,
        "occupiedUtcBucketsByCommitTime": {str(m): len({at // (m * 60) for at in dates}) for m in (15, 30, 60)},
        "changedSessionPairsChecked": checked, "checkpointsWithPairGaps": incomplete,
        "pairRecheckSeconds": distribution(cost),
    }


def index(events):
    """Canonical journal order is admission ancestry, unlike order of
    delivery or commit time. Never guess a parent between disconnected rows.
    """
    line, requests, publications, checkpoints = [], [], [], []
    positions, causes, receipts = {}, {}, {}
    queue, details = Counter(), Counter()
    for event, kind, raw, created, state, tries in events:
        row = json.loads(raw)
        if kind == "CommitLanded":
            if not positions:
                positions[row["before"]] = 0
            if positions.get(row["before"]) != len(line) or row["after"] in positions:
                raise ValueError("disconnected admission journal")
            if created is None or line and created < line[-1].indexed:
                raise ValueError("missing or reversed indexing clock")
            paths = tuple(row["changedPaths"])
            line.append(Landing(row["after"], created, paths))
            positions[row["after"]] = len(line)
            causes[event] = row["after"]
            if metric_sessions(paths) == []:
                details["jobWithoutSessionTrigger"] += any(layout.job_id_of(p) for p in paths)
                details["receiptWithoutSessionTrigger"] += any(
                    (result := layout.result_id_of(p)) and result[1] == "result.json" for p in paths)
        if kind in ("CommitLanded", "SubmissionSatisfied"):
            receipts[row["submission"]] = (row["before"], row["after"])
        elif kind == "ProjectionRequested":
            if (causes.get(row["cause"]) != row["revision"] or created is None
                    or created < line[positions[row["revision"]] - 1].indexed):
                raise ValueError("unbound metrics request")
            requests.append(Request(positions[row["revision"]], created, event))
            if state not in {"pending", "leased", "retry", "blocked", "waiting", "done"}:
                raise ValueError("unknown delivery state")
            queue[state] += 1
            details["repeatClaims"] += max(0, tries - 1)
        elif kind == "ViewPublished":
            publications.append(row)
        elif kind == "DevelopCheckpointPublished":
            checkpoints.append(row)
    views, pins = [], []
    issued = {line[r.rank - 1].revision for r in requests}
    high = 0
    for row in publications:
        base, output = row["input"], row["revision"]
        if (receipts.get(row["cause"]) != (base, output) or row["requested"] not in issued
                or base not in positions or output not in positions or positions[row["requested"]] > positions[base]):
            # Admission can precede reconciliation of its descriptor.
            details["unlinkedPublications"] += 1
            continue
        rank = positions[base]
        details["lateOlderPublications"] += rank < high
        high = max(high, rank)
        views.append((rank, positions[output], row["id"]))
    for row in checkpoints:
        if row["after"] not in positions:
            details["outsideJournalCheckpoints"] += 1
            continue
        if pins and positions[row["after"]] < pins[-1][0]:
            raise ValueError("checkpoint history regressed")
        pins.append((positions[row["after"]], row["after"], row["id"]))
    return line, requests, views, pins, queue, details


def evidence(line, requests, views, pins, sampled, now):
    """High-water by source ancestry. A later fact for an older input is
    diagnostic evidence, never grounds for moving coverage backwards.
    """
    ordered = sorted(requests, key=lambda r: r.rank)
    ranks = [r.rank for r in ordered]
    pin_ranks = [p[0] for p in pins]
    cursor = 0
    indexed_age, checkpoint_age, pinned_delay = [], [], []
    for source, out, event in sorted(views, key=lambda v: (v[0], v[1] == v[0], v[1], v[2])):
        end = bisect_right(ranks, source)
        pi = bisect_right(pin_ranks, out - 1)
        for req in ordered[cursor:end]:
            if out > source:
                indexed_age.append(line[out - 1].indexed - req.created)
        if pi < len(pins) and event in sampled.sightings and pins[pi][2] in sampled.sightings:
            pinned_delay.append(sampled.sightings[pins[pi][2]] - sampled.sightings[event])
        cursor = end
    ahead = 0
    covered = 0
    by_output = iter(sorted(views, key=lambda v: v[1]))
    current = next(by_output, None)
    pinned = 0
    for pin, _, pin_event in pins:
        while current and current[1] <= pin:
            covered = max(covered, current[0])
            current = next(by_output, None)
        # A no-op may have covered a checkpoint before a later render of
        # that same source. Keep the earliest pin independent of render age.
        end = bisect_right(ranks, covered)
        if (when := sampled.sightings.get(pin_event)) is not None:
            checkpoint_age.extend(when - req.created for req in ordered[pinned:end])
        pinned = end
        ahead += bisect_right(ranks, pin) > end
    return {
        "uncovered": len(requests) - cursor,
        "oldestUncoveredSeconds": max((now - r.created for r in ordered[cursor:]), default=None),
        "fromIndexToRequestSeconds": distribution(r.created - line[r.rank - 1].indexed for r in requests),
        "fromRequestToIndexedRenderSeconds": distribution(indexed_age),
        "confirmedPins": len(pins), "pinsAheadOfMetrics": ahead,
        "sampledRequestToPinSeconds": distribution(checkpoint_age),
        "sampledViewToPinSeconds": distribution(pinned_delay),
    }


def report(path, repo=None, *, observations=None, now=None):
    sampled = observations or Sampling()
    with Ledger(_ledger_file(path), readonly=True) as ledger:
        events, stale, current_input = snapshot(ledger.db)
    now = time.time() if now is None else now
    line, requests, views, pins, queue, details = index(events)
    if (line and now < line[-1].indexed) or any(now < r.created for r in requests):
        raise ValueError("ledger clock is ahead of the observer")
    renders = [(line[i - 1].revision, line[j - 1].revision) for i, j, _ in views if j > i]
    if views:
        details["storedViewDiffersFromHighWater"] = current_input != line[max(v[0] for v in views) - 1].revision
    baseline = opportunities(line, requests, now, quiet=45, bound=120, views=views)
    return {
        "schema": "itl-writer-metrics-report/v1",
        "observed": {
            "landings": len(line), "requests": len(requests), "deliveries": dict(queue),
            "metricsCommits": len(renders), "noOps": len(views) - len(renders),
            "publishedFiles": sum(len(line[j - 1].paths) for i, j, _ in views if j > i),
            "staleAttemptsAllProducers": stale, "diagnostics": dict(details),
            **evidence(line, requests, views, pins, sampled, now),
        },
        "git": git_measures(repo, renders, pins, line) if repo is not None else None,
        "sampling": {
            "samples": sampled.samples, "maxGapSeconds": sampled.max_gap or None,
            "transferRetryToReclaimSeconds": distribution(sampled.waits["transfer"]),
            "staleRetryToReclaimSeconds": distribution(sampled.waits["stale"]),
            "leaseToSettlementSeconds": distribution(sampled.attempts),
            "observedRetries": dict(sampled.retries),
        },
        "simulation": {
            "quiet45Bound120": baseline, "oldestPlus1800": opportunities(line, requests, now, views=views),
            "baselineOpportunitiesMinusLinkedViews": baseline["opportunities"] - len(views),
            "assumptions": [
                "Latest indexed input at each deadline, ready transfers, immediate successful rendering.",
                "Coverage includes late requests. A render opportunity may be a no-op.",
                "Use repeat claims, sampled wait times, stale attempts and checkpoint gaps to investigate differences.",
                "Output bytes and avoided retries under other schedules are unknown.",
            ],
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", required=True, type=Path, help="writer events.sqlite")
    parser.add_argument("--repo", type=Path, help="also measure diffs and affected session pairs in local Git")
    parser.add_argument("--observe", type=int, default=0, metavar="SECONDS", help="sample before reporting")
    parser.add_argument("--interval", type=int, default=5, metavar="SECONDS")
    args = parser.parse_args(argv)
    if args.observe < 0 or args.interval < 1:
        parser.error("invalid observation interval")
    try:
        samples = observe(args.ledger, args.observe, args.interval)
        result = report(args.ledger, args.repo, observations=samples)
    except (ValueError, OSError, TypeError, AttributeError, KeyError, sqlite3.Error, subprocess.SubprocessError):
        parser.error("cannot establish a consistent sample. Check ledger, journal and local Git object availability")
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
