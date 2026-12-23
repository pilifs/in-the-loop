#!/usr/bin/env python3
"""Enroll, poll and independently reconcile GitHub merges. All upstream access is read-only."""
from __future__ import annotations

import argparse
import collections
import contextlib
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import project_pr
from merge_provider import GitHub, Unavailable, digest, instant, save, utc
from writer_ledger import Ledger

ROOT = Path(__file__).resolve().parents[2]
# Every enrollment keeps this record, and enrolling a repository again compares it. So `dispatch` stays as it was
# written, although that command is gone (llm-dlc/retired.md): a person writes a brief for a merge worth verifying.
POLICY = {"sources": "jobs/README.md#setup-a-running-case-asks-for", "spend": "llm-dlc/project-proof.md",
          "dispatch": "brief_queue.py prove", "collectorConsumers": []}


def key(repo):
    return f"github:{repo}"


class Journal:
    def __init__(self, database, writable=False):
        self.ledger = Ledger(database) if writable else None
        self.db = self.ledger.db if writable else sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)
        if not writable:
            self.db.execute("BEGIN")

    def events(self, repo=None):
        query = "SELECT payload FROM events"
        args = ()
        if repo is not None:
            query += " WHERE json_extract(payload,'$.repository')=?"
            args = (key(repo),)
        return [json.loads(row[0]) for row in self.db.execute(query + " ORDER BY seq", args)]

    def fact(self, repo, kind, aggregate, cause, **fields):
        with self.ledger.transaction():
            return self.ledger.fact(key(repo), kind, aggregate, cause, fields)

    def close(self):
        self.db.close()


def enrollment(events):
    if not events or events[0]["kind"] != "MergeEnrollment":
        raise ValueError("enroll or restore this numeric repository first")
    return events[0]


def enroll(journal, provider, name, start, mode, cadence, overlap):
    project_pr.identity(f"https://github.com/{name}/pull/1")
    repo = provider.repo(name)
    ident = repo["id"]
    if type(ident) is not int or ident <= 0 or cadence < 1 or overlap < 0:
        raise ValueError("invalid numeric repository, cadence or overlap")
    config = {"provider": "github", "numericId": ident, "originalName": repo["name"], "baseBranches": "all",
              "start": utc(instant(start)), "cadenceSeconds": cadence, "overlapSeconds": overlap,
              "mode": mode, "policy": POLICY}
    existing = journal.events(ident)
    if existing:
        old = enrollment(existing)
        if {**config, "originalName": old["config"]["originalName"]} != old["config"]:
            raise ValueError("this numeric repository already has a different enrollment")
        return old
    return journal.fact(ident, "MergeEnrollment", key(ident), digest(config), config=config, at=provider.started,
                        source=provider.refs[-1])


def groups(events):
    history = collections.defaultdict(list)
    for event in events:
        if event["kind"] == "MergeObserved":
            history[event["number"]].append(event)
    return history


def successful(events, op):
    return [e for e in events if e["kind"] == "MergeReadFinished" and e["operation"] == op and e["complete"]]


def read_gate(journal, at):
    until = max((e["retryAt"] for e in journal.events() if e.get("retryAt")), default=None)
    if until and at < until:
        raise Unavailable("github", "provider backoff in effect", until)


def observe(journal, repo, pr, pin, blocker, source, run, history, at):
    n = pr["number"]
    facts = {"locator": pr["url"], "baseBranch": pr["baseRefName"], "head": pr["headRefOid"],
             "landing": (pr["mergeCommit"] or {}).get("oid"), "mergedAt": utc(instant(pr["mergedAt"])),
             "upstreamUpdatedAt": utc(instant(pr["updatedAt"])), "title": pr["title"], "pin": pin, "blocker": blocker}
    prior = history[n][-1] if history[n] else None
    if prior and prior["facts"] == facts:
        return prior["id"]
    if prior and (at < prior["at"] or facts["upstreamUpdatedAt"] < prior["facts"]["upstreamUpdatedAt"]):
        raise Unavailable(pr["url"], "older detail cannot supersede the retained observation")
    previous = prior["id"] if prior else None
    event = journal.fact(repo, "MergeObserved", f"{key(repo)}:{n}", digest([previous, facts]), number=n,
                         supersedes=previous, facts=facts, source=source, read=run, at=at)
    history[n].append(event)
    return event["id"]


def poll(journal, provider, ident, run, history, since, size, check_all_pages):
    repo = provider.repo(ident)
    if repo["id"] != ident:
        raise Unavailable(str(ident), "numeric repository identity changed")
    previous, page, pages, observed, closed = None, 1, [], {}, 0
    inversions = []
    listed = set()
    while True:
        batch = provider.closed(ident, page, size)
        listing = provider.refs[-1]
        pages.append(listing)
        rows = batch["rows"]
        if len(rows) > size or (batch["next"] is not None and (len(rows) != size or batch["next"] != page + 1)):
            raise Unavailable(listing["key"], "truncated closed-PR page")
        wanted = {}
        for row in rows:
            updated = utc(instant(row["updated"]))
            if row["repository"] != ident:
                raise Unavailable(listing["key"], "closed PR belongs to another repository")
            if row["number"] in listed:
                raise Unavailable(listing["key"], "duplicate closed PR during pagination")
            listed.add(row["number"])
            if previous and updated > previous:
                inversions.append({"source": listing["key"], "number": row["number"], "precedingUpdatedAt": previous, "updatedAt": updated})
            previous = updated
            if updated < since:
                continue
            closed += 1
            if row["merged"] is not None or row["number"] in history:
                wanted[row["number"]] = row
        for offset in range(0, len(wanted), 25):
            numbers = list(wanted)[offset:offset + 25]
            details = provider.details(repo, numbers)
            detail_source = provider.refs[-1]
            if [p["number"] if p else None for p in details["rows"]] != numbers:
                raise Unavailable(detail_source["key"], "detail identity missing or different from listing")
            current = {**repo, "name": details["name"]}
            for p in details["rows"]:
                n = p["number"]
                if (p["merged"] is not True or p["state"] != "MERGED" or p["mergedAt"] != wanted[n]["merged"]
                        or p["updatedAt"] != wanted[n]["updated"]
                        or project_pr.canonical(p["url"]) != f"https://github.com/{current['name'].lower()}/pull/{n}"):
                    raise Unavailable(detail_source["key"], f"closed listing and reread disagree on PR {n}")
                begin = len(provider.refs)
                try:
                    result = provider.resolved(current, p)
                    pin = {k: result[k] for k in ("before", "after", "method")}
                    blocker = None
                except project_pr.Problem as exc:
                    pin = None
                    blocker = {"stage": "pin", "reason": str(exc), "retry": "reread the original PR and complete landed aggregate"}
                refs = [listing, detail_source, *provider.refs[begin:]]
                observed[n] = observe(journal, ident, p, pin, blocker, refs, run, history, detail_source["at"])
        if batch["next"] is None:
            if len(rows) == size and (check_all_pages or inversions or previous >= since):
                terminal = provider.closed(ident, page + 1, size)
                pages.append(provider.refs[-1])
                if terminal["rows"] or terminal["next"]:
                    raise Unavailable(listing["key"], "closed listing omitted a next-page link")
            break
        if previous and previous < since and not (inversions or check_all_pages):
            break
        page += 1
    return {"since": since, "watermark": provider.started, "name": repo["name"], "pages": pages, "closedRows": closed,
            "orderingInversions": inversions, "terminalPageReached": batch["next"] is None,
            "observations": {str(n): v for n, v in sorted(observed.items())}}


def within(history, start, end):
    return {n: rows[-1] for n, rows in sorted(history.items()) if start <= rows[-1]["facts"]["mergedAt"] < end}


def population(rows):
    return digest([[n, row["id"]] for n, row in rows.items()])


def reconciliation(journal, provider, ident, events, history, start, end):
    if start >= end or end > provider.started:
        raise ValueError("the requested half-open interval must have ended by the start of this read")
    repo = provider.repo(ident)
    if repo["id"] != ident:
        raise Unavailable(str(ident), "numeric repository identity changed")
    found = provider.inventory(repo, start, end)
    local = within(history, start, end)
    missing, extra = sorted(found.keys() - local.keys()), sorted(local.keys() - found.keys())
    different = sorted(n for n in found.keys() & local.keys() if found[n] != local[n]["facts"]["mergedAt"])
    polls = successful(events, "poll")
    # Consecutive successful update passes may together span a historical interval.
    covered = start
    covering = []
    for event in polls:
        if event["since"] <= covered < event["watermark"]:
            covered = event["watermark"]
            covering.append(event["id"])
    complete = not (missing or extra or different) and covered >= end
    return {"start": start, "end": end, "complete": complete, "independent": {str(n): t for n,t in sorted(found.items())},
            "sources": provider.refs.copy(), "polls": covering, "missing": missing, "extra": extra, "changedMergeTime": different,
            "populationDigest": population(local), "confirmed": len(found) if complete else None,
            "reason": None if complete else ("closed-PR enumeration does not cover the interval" if covered < end
                                             else "independent merge identities or timestamps differ")}


def run_read(journal, provider, ident, operation, *, start=None, end=None, since=None, size=50, interrupt=None):
    events = journal.events(ident)
    config = enrollment(events)["config"]
    at = utc(instant(provider.started))
    if not 1 <= size <= 100:
        raise ValueError("page size must be between 1 and 100")
    params = {"operation": operation, "start": start, "end": end, "since": since, "pageSize": size, "at": at}
    run = digest([key(ident), params])
    prior = next((e for e in events if e["kind"] == "MergeReadFinished" and e["cause"] == run), None)
    if prior:
        return prior
    polls = successful(events, "poll")
    watermark = polls[-1]["watermark"] if polls else config["start"]
    if operation == "poll":
        if at < watermark:
            raise ValueError("a historical poll cannot move the update watermark backwards")
        lower = utc(instant(watermark) - dt.timedelta(seconds=config["overlapSeconds"]))
        lower = min(lower, utc(instant(since))) if since else lower
    elif not start or not end or start >= end or end > at:
        raise ValueError("reconcile a closed half-open interval in UTC")
    action = next((e["id"] for e in reversed(events) if e["kind"] == "MergeOperatorAction"), None)
    if not any(e["kind"] == "MergeReadStarted" and e["cause"] == run for e in events):
        journal.fact(ident, "MergeReadStarted", key(ident), run, **params, afterAction=action)
    history = groups(events)
    try:
        read_gate(journal, at)
        if operation == "poll":
            check_all = bool(polls and polls[-1].get("orderingInversions"))
            body = poll(journal, provider, ident, run, history, lower, size, check_all)
        else:
            body = reconciliation(journal, provider, ident, events, history, start, end)
    except Unavailable as exc:
        body = {"complete": False, "source": exc.source, "reason": exc.reason, "retryAt": exc.retry_at,
                "sources": provider.refs.copy()}
    except (ValueError, KeyError, TypeError) as exc:
        body = {"complete": False, "source": provider.refs[-1]["key"] if provider.refs else "github",
                "reason": f"incomplete provider evidence ({type(exc).__name__})", "sources": provider.refs.copy()}
    if interrupt:
        interrupt("before-cursor")
    if provider.not_before:
        body["retryAt"] = provider.not_before
    finished = max([at, *(ref["at"] for ref in provider.refs)])
    result = journal.fact(ident, "MergeReadFinished", key(ident), run, **{**params, "complete": True, **body}, finishedAt=finished)
    if interrupt:
        interrupt("after-cursor")
    return result


def operator(journal, ident, action, at, reason, start=None, end=None):
    events = journal.events(ident)
    enrollment(events)
    if not reason.strip():
        raise ValueError("record an operator reason")
    if action == "reserve" and (not start or not end or start >= end):
        raise ValueError("reserve a nonempty half-open interval")
    actions = [e for e in events if e["kind"] == "MergeOperatorAction"]
    fields = {"action": action, "reason": reason, "start": start, "end": end}
    if actions and all(actions[-1].get(k) == v for k, v in fields.items()):
        return actions[-1]
    reads = [e for e in events if e["kind"] == "MergeReadFinished"]
    links = {op: next((e["id"] for e in reversed(reads) if e["operation"] == op), None)
             for op in ("poll", "reconcile")}
    return journal.fact(ident, "MergeOperatorAction", key(ident), digest([events[-1]["id"], at, fields]),
                        at=at, after=events[-1]["id"], reads=links, **fields)


def due(events):
    config = enrollment(events)["config"]
    attempts = [e for e in events if e["kind"] == "MergeReadFinished" and e["operation"] == "poll"]
    if not attempts:
        return events[0]["at"]
    attempt = attempts[-1]
    regular = utc(instant(attempt.get("finishedAt", attempt["at"])) + dt.timedelta(seconds=config["cadenceSeconds"]))
    return max(regular, attempt.get("retryAt") or regular)


def poll_due(journal, provider_factory=GitHub):
    results = []
    enrollments = [e for e in journal.events() if e["kind"] == "MergeEnrollment"]
    for entry in enrollments:
        ident = entry["config"]["numericId"]
        provider = provider_factory()
        if due(journal.events(ident)) <= provider.started:
            read = run_read(journal, provider, ident, "poll")
            results.append({"repo": ident, "read": read["id"], "complete": read["complete"]})
    return {"polls": results, "complete": all(r["complete"] for r in results)}


def view(events, start, end, as_of, catalog=None):
    if start >= end:
        raise ValueError("use a nonempty half-open interval")
    def visible_at(e):
        if e["kind"] == "MergeObserved":
            return max([e["at"], *(ref["at"] for ref in e["source"])])
        return e.get("finishedAt", e["at"])
    events = [e for e in events if visible_at(e) <= as_of]
    first = enrollment(events)
    cfg = first["config"]
    history = groups(events)
    polls = successful(events, "poll")
    watermark = polls[-1]["watermark"] if polls else None
    latest = {}
    for e in events:
        if e["kind"] == "MergeReadFinished" and e["operation"] == "reconcile":
            latest[e["start"], e["end"]] = e
    coverage = []
    for (lo, hi), e in sorted(latest.items()):
        fresh = e.get("populationDigest") == population(within(history, lo, hi))
        coverage.append({"start": lo, "end": hi, "read": e["id"], "complete": bool(e["complete"] and fresh),
                         "reason": e.get("reason") if not e["complete"] else (None if fresh else "observation superseded since reconciliation"),
                         **{k: e[k] for k in ("missing","extra","changedMergeTime","source","retryAt") if k in e},
                         "confirmed": e.get("confirmed") if fresh else None})
    sequence = {e["id"]: i for i, e in enumerate(events)}
    def through(lo, hi):
        edges = sorted({lo, hi} | {w[k] for w in coverage for k in ("start","end") if lo < w[k] < hi})
        for left, right in zip(edges, edges[1:]):
            overlapping = [w for w in coverage if w["start"] <= left and right <= w["end"]]
            if not overlapping or not max(overlapping, key=lambda w: sequence[w["read"]])["complete"]:
                return left
        return hi
    frontier = through(cfg["start"], max([cfg["start"], *(w["end"] for w in coverage)]))
    actions = [e for e in events if e["kind"] == "MergeOperatorAction"]
    mode = next((e["action"] for e in reversed(actions) if e["action"] in ("pause-admission", "resume")), "pause-admission")
    mode_action = next((e for e in reversed(actions) if e["action"] in ("mode-shadow", "mode-execution")), None)
    effective_mode = mode_action["action"].removeprefix("mode-") if mode_action else cfg["mode"]
    selected = within(history, start, end)
    rows = []
    for n, event in selected.items():
        f = event["facts"]
        refs = (catalog or {}).get("entries", {}).get(str(n), {})
        pair = [f["pin"]["before"], f["pin"]["after"]] if f["pin"] else None
        reviews = [{**r, "pairMatches": r["pair"] == pair} for r in refs.get("reviews", [])]
        reserved = [a["id"] for a in actions if a["action"] == "reserve" and a["start"] <= f["mergedAt"] < a["end"]]
        disposition = ("reserved" if reserved else "shadow" if effective_mode == "shadow" else
                       "paused" if mode == "pause-admission" else "pin-blocked" if not pair else
                       "awaiting-reconciliation" if not cfg["start"] <= f["mergedAt"] < frontier else "ready-for-assessment")
        rows.append({"identity": event["aggregate"], "number": n, **f, "receipt": event["id"], "supersedes": event["supersedes"],
                     "originalLocator": history[n][0]["facts"]["locator"], "discoveredAt": history[n][0]["at"],
                     "observedAt": visible_at(event), "source": event["source"], "comparison": pair, "reviews": reviews,
                     "exposure": refs.get("exposure", {"status": "unassessed"}), "reservations": reserved,
                     "consumerDisposition": disposition})
    exact = next((w for w in coverage if (w["start"], w["end"]) == (start, end)), None)
    if exact and exact["complete"] and through(start, end) < end:
        exact = {**exact, "complete": False, "confirmed": None, "reason": "a later subinterval check is open"}
    pending_reads = {e["cause"]: e for e in events if e["kind"] == "MergeReadStarted"}
    for e in events:
        if e["kind"] == "MergeReadFinished":
            pending_reads.pop(e["cause"], None)
            if e["complete"]:
                for old, attempt in list(pending_reads.items()):
                    if attempt["operation"] != e["operation"] or attempt["at"] > e["at"]:
                        continue
                    if e["operation"] == "reconcile":
                        covered = e["start"] <= attempt["start"] and e["end"] >= attempt["end"]
                    else:
                        prior = [p["watermark"] for p in polls if p["at"] < attempt["at"]]
                        lower = utc(instant(max(prior, default=cfg["start"])) - dt.timedelta(seconds=cfg["overlapSeconds"]))
                        covered = e["since"] <= min(lower, attempt["since"] or lower)
                    if covered:
                        pending_reads.pop(old)
    finished = [e for e in events if e["kind"] == "MergeReadFinished"]
    last_read = max((e.get("finishedAt", e["at"]) for e in finished if e["complete"]), default=None)
    def age(stamp):
        return max(0, int((instant(as_of) - instant(stamp)).total_seconds())) if stamp else None
    unresolved = [r["number"] for r in rows if not r["pin"]]
    return {"schema": "merge-discovery-roster/v1", "enrollment": cfg, "enrollmentReceipt": first["id"],
            "currentName": polls[-1]["name"] if polls else cfg["originalName"], "interval": [start, end], "asOf": as_of,
            "admission": mode, **({"effectiveMode": effective_mode} if mode_action else {}), "actions": actions, "coverage": coverage, "intervalCoverage": exact,
            "lastCompleteFrontier": frontier, "updateWatermark": watermark, "nextPollAt": due(events), "lastSuccessfulRead": last_read,
            "lastSuccessfulReadAgeSeconds": age(last_read), "frontierLagSeconds": age(frontier), "updateLagSeconds": age(watermark),
            "openReads": list(pending_reads), "lastAttempt": {k: finished[-1].get(k) for k in ("id","operation","at","complete","source","reason","retryAt")} if finished else None,
            "population": len(rows), "ids": list(selected), "branches": dict(collections.Counter(r["baseBranch"] for r in rows)),
            "unresolvedPins": unresolved, "pinnedRate": (len(rows)-len(unresolved))/len(rows) if rows else None,
            "rosterDigest": population(selected), "catalogDigest": digest(catalog) if catalog else None, "rows": rows}


def markdown(doc):
    interval = ", ".join(doc["interval"])
    coverage = doc["intervalCoverage"] or {}
    lines = [f"# {doc['currentName']} merged pull requests", "", f"UTC interval [{interval}). As of {doc['asOf']}.",
             f"Observed {doc['population']}. Independently confirmed {coverage.get('confirmed') if coverage.get('complete') else 'unavailable'}.",
             f"Update watermark {doc['updateWatermark']}. Complete frontier {doc['lastCompleteFrontier']}.",
             (f"Enrollment mode {doc['effectiveMode']}. " if "effectiveMode" in doc else "") + f"Admission {doc['admission']}. Update lag {doc['updateLagSeconds']} seconds. Open pins {doc['unresolvedPins']}.",
             f"Roster digest `{doc['rosterDigest']}`. Pin rate {doc['pinnedRate'] if doc['pinnedRate'] is not None else 'unavailable'}.",
             "", "| PR | Branch | Merge time | Comparison or first blocker | Reviews |", "| --- | --- | --- | --- | --- |"]
    for r in doc["rows"]:
        pin = " → ".join(x[:12] for x in r["comparison"]) if r["pin"] else r["blocker"]["reason"]
        reviews = ", ".join(f"[{x['cohort']}]({x['url']})" + ("" if x["pairMatches"] else " (pair mismatch)") for x in r["reviews"]) or "—"
        lines.append(f"| [#{r['number']}]({r['locator']}) | {r['baseBranch']} | {r['mergedAt']} | {pin} | {reviews} |")
    if "history" in doc:
        lines += ["", "Discovery cut `" + doc["history"]["cut"] + "`", ""]
        for r in doc["rows"]:
            lines.append(f"* #{r['number']} · {r['consumerDisposition']} · `{r['event']}`")
            for b in r.get("briefs", []):
                lines.append(f"  * Declared input to {b['name']} revision {b['revision']} · `{b['event']}`")
            for selection in r.get("selections", []):
                lines.append(f"  * Selected for {selection['position']} · `{selection['event']}`")
                for m in selection["members"]:
                    lines.append(f"    * {m['parent']} round {m['round']} · {m['slot']} · {m['disposition']} · `{m['event']}`")
    if coverage.get("reason"):
        lines += ["", f"Open window. {coverage['reason']}. Missing {coverage.get('missing')}. Extra {coverage.get('extra')}."]
        if coverage.get("source"):
            lines.append(f"Failed source `{coverage['source']}`.")
    return "\n".join(lines) + "\n"


def implementation(revision):
    if not revision:
        revision = subprocess.check_output(["jj","log","--ignore-working-copy","--no-graph","-r","@-","-T","commit_id"],
                                           cwd=ROOT,text=True).strip()
    project_pr.sha(revision, "collector revision")
    files = {}
    for name in ("merge_discovery.py", "merge_provider.py", "project_pr.py", "writer_ledger.py"):
        path = "llm-dlc/tools/" + name
        blob = subprocess.check_output(["git","show",revision + ":" + path],cwd=ROOT)
        if (ROOT/path).read_bytes() != blob:
            raise ValueError(f"the running {path} differs from the selected collector revision")
        files[path] = hashlib.sha256(blob).hexdigest()
    return revision, files


def export(events, doc, out, revision, catalog, code_files):
    documents = {}
    for number, records in groups(events).items():
        documents[f"merges/{number}.json"] = records
    documents["journal.json"] = {"order": [e["id"] for e in events],
                                 "operations": [e for e in events if e["kind"] != "MergeObserved"]}
    documents["roster.json"] = doc
    if catalog:
        documents["catalog.json"] = catalog
    contents = {k: (json.dumps(v, ensure_ascii=True, sort_keys=True, separators=(",", ":")) + "\n").encode()
                for k, v in documents.items()}
    contents["roster.md"] = markdown(doc).encode()
    manifest = {"schema": "merge-discovery-export/v1", "repository": events[0]["repository"], "revision": revision,
                "implementation": code_files,
                "enrollment": events[0]["id"], "rosterDigest": doc["rosterDigest"], "interval": doc["interval"],
                "lastCompleteFrontier": doc["lastCompleteFrontier"], "updateWatermark": doc["updateWatermark"],
                "files": {k: hashlib.sha256(v).hexdigest() for k, v in contents.items()}}
    manifest["snapshotDigest"] = digest(manifest)
    # Publish the manifest last. An interrupted export is either incomplete or idempotently repairable.
    if (out / "manifest.json").exists() and json.loads((out / "manifest.json").read_text()) != manifest:
        raise ValueError("export into a new directory for a different snapshot")
    for name, data in contents.items():
        dest = out / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists() and dest.read_bytes() != data:
            raise ValueError(f"different bytes already exist at {name}")
        if not dest.exists():
            project_pr.atomic_text(dest, data.decode())
    save(out / "manifest.json", manifest)
    return manifest


def restore(journal, directory, expected):
    receipt, _ = restore_with_catalog(journal, directory, expected)
    return receipt


def restore_with_catalog(journal, directory, expected):
    """Restore from the verified bytes and return the catalog from the same manifest, if any."""
    directory = directory.resolve()
    manifest = json.loads((directory / "manifest.json").read_text())
    if manifest.pop("snapshotDigest") != expected or digest(manifest) != expected or manifest["schema"] != "merge-discovery-export/v1":
        raise ValueError("snapshot digest or version differs")
    records, catalog = [], None
    if not {"roster.json", "roster.md", "journal.json"} <= manifest["files"].keys():
        raise ValueError("snapshot is missing a required member")
    for name, sha in manifest["files"].items():
        if name not in ("journal.json", "roster.json", "roster.md", "catalog.json") and not name.startswith("merges/"):
            raise ValueError("unexpected snapshot member")
        path = (directory / name).resolve()
        if not path.is_relative_to(directory):
            raise ValueError("snapshot member digest or path differs")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != sha:
            raise ValueError("snapshot member digest or path differs")
        if name.startswith("merges/"):
            records.extend(json.loads(raw))
        elif name == "journal.json":
            info = json.loads(raw)
        elif name == "catalog.json":
            catalog = json.loads(raw)
    by_id = {e["id"]: e for e in [*info["operations"], *records]}
    order = info["order"]
    if len(order) != len(set(order)) or set(order) != set(by_id):
        raise ValueError("snapshot journal and independent records disagree")
    events = [by_id[i] for i in order]
    first = enrollment(events)
    ident = first["config"]["numericId"]
    if first["id"] != manifest["enrollment"] or key(ident) != manifest["repository"]:
        raise ValueError("snapshot enrollment differs")
    current = journal.events(ident)
    if current != events[:len(current)]:
        raise ValueError("snapshot diverges from the local observation journal")
    with journal.ledger.transaction():
        for e in events[len(current):]:
            if e["repository"] != key(ident) or e["id"] != digest([e["repository"], e["kind"], e["aggregate"], e["cause"]]):
                raise ValueError("snapshot contains a foreign observation")
            journal.ledger.insert_event(e, [])
    return {"restored": len(events) - len(current), "repository": ident, "snapshotDigest": expected}, catalog


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, default=Path(os.environ.get("XDG_STATE_HOME", Path.home()/".local/state")) / "in-the-loop/merge-discovery")
    subs = parser.add_subparsers(dest="command", required=True)
    for name in ("enroll","poll","poll-due","reconcile","pause-admission","resume","set-mode","reserve","status","export","restore"):
        cmd = subs.add_parser(name)
        if name in ("enroll","poll","reconcile"):
            group = cmd.add_mutually_exclusive_group()
            group.add_argument("--record", type=Path)
            group.add_argument("--replay", type=Path)
        if name == "enroll":
            cmd.add_argument("name")
            cmd.add_argument("--start", required=True)
            cmd.add_argument("--mode", choices=["shadow","execution"], default="shadow")
            cmd.add_argument("--cadence", type=int, default=900)
            cmd.add_argument("--overlap", type=int, default=300)
        elif name not in ("restore","poll-due"):
            cmd.add_argument("repo", type=int)
        if name == "poll":
            cmd.add_argument("--since")
            cmd.add_argument("--page-size", type=int, default=50)
        if name in ("reconcile","reserve","status","export"):
            for flag in ("--start","--end"):
                cmd.add_argument(flag, required=name in ("reconcile","reserve","export"))
        if name in ("status","export"):
            cmd.add_argument("--as-of")
            cmd.add_argument("--catalog", type=Path)
        if name == "set-mode":
            cmd.add_argument("mode", choices=("shadow", "execution"))
        if name in ("pause-admission","resume","reserve","set-mode"):
            cmd.add_argument("--reason", required=True)
        if name == "status":
            cmd.add_argument("--format", choices=("json","md"), default="json")
            cmd.add_argument("--history", type=Path, help="read only this private ITL snapshot")
            cmd.add_argument("--itl", help="ITL reader for --history (default: itl on PATH)")
            cmd.add_argument("--cut", help="a specific DiscoveryObserved event ID")
            cmd.add_argument("--at", help="ITL revision within --history, including downstream decisions")
        if name == "export":
            cmd.add_argument("--out", required=True, type=Path)
            cmd.add_argument("--revision", help="exact Git revision of the running collector (default: working-copy parent)")
        if name == "restore":
            cmd.add_argument("directory", type=Path)
            cmd.add_argument("--digest", required=True)
    a = parser.parse_args(argv)
    try:
        for field in ("start","end","since","as_of"):
            if getattr(a, field, None):
                setattr(a, field, utc(instant(getattr(a, field))))
        if a.command == "status":
            if a.itl is not None and not a.history:
                parser.error("--itl requires --history")
            if a.itl == "":
                parser.error("--itl must not be empty")
            if a.at is not None and not a.history:
                parser.error("--at requires --history")
            if a.cut is not None and not a.history:
                parser.error("--cut requires --history")
            if a.history:
                if a.catalog:
                    parser.error("historical discovery does not consult a review catalog")
                import discovery_events
                history = discovery_events.Events(executable="itl" if a.itl is None else a.itl)
                rows = history.read(offline=a.history, at=a.at, **discovery_events.roster_events(a.repo))
                doc = discovery_events.status(rows, a.repo, a.start, a.end, a.as_of or utc(), a.cut)
                print(markdown(doc) if a.format == "md" else json.dumps(doc, indent=2))
                return 0
        write = a.command not in ("status","export")
        scans = []
        with contextlib.ExitStack() as stack:
            if write:
                a.state.mkdir(parents=True, exist_ok=True)
                lock = stack.enter_context((a.state / "discovery.lock").open("a+"))
                fcntl.flock(lock, fcntl.LOCK_EX)
            journal = Journal(a.state / "events.sqlite", write)
            stack.callback(journal.close)
            if a.command in ("enroll","poll","reconcile"):
                provider = GitHub(a.record, a.replay)
                if a.command == "enroll":
                    read_gate(journal, provider.started)
                    answer = enroll(journal, provider, a.name, a.start, a.mode, a.cadence, a.overlap)
                else:
                    answer = run_read(journal, provider, a.repo, a.command, start=getattr(a,"start",None),
                                      end=getattr(a,"end",None), since=getattr(a,"since",None), size=getattr(a,"page_size",50))
            elif a.command == "poll-due":
                answer = poll_due(journal)
            elif a.command == "set-mode":
                answer = operator(journal, a.repo, "mode-" + a.mode, utc(), a.reason)
            elif a.command in ("pause-admission","resume","reserve"):
                answer = operator(journal, a.repo, a.command, utc(), a.reason, getattr(a,"start",None), getattr(a,"end",None))
            elif a.command == "restore":
                answer = restore(journal, a.directory, a.digest)
            else:
                events = journal.events(a.repo)
                cfg = enrollment(events)["config"]
                at = a.as_of or utc()
                catalog = json.loads(a.catalog.read_text()) if a.catalog else None
                if catalog and (catalog["repositoryId"] != a.repo or catalog["provider"] != "github"):
                    raise ValueError("review catalog belongs to a different enrollment")
                doc = view(events, a.start or cfg["start"], a.end or at, at, catalog)
                if a.command == "status":
                    if a.format == "md":
                        print(markdown(doc), end="")
                        return 0
                    answer = doc
                else:
                    revision, files = implementation(a.revision)
                    answer = export(events, doc, a.out, revision, catalog, files)
            if write and os.environ.get("ITL_EVENT_CLI"):
                if a.command == "poll-due":
                    repos = [r["repo"] for r in answer["polls"]]
                elif a.command == "enroll":
                    repos = [answer["config"]["numericId"]]
                elif a.command == "restore":
                    repos = [answer["repository"]]
                else:
                    repos = [a.repo]
                scans = [journal.events(repo) for repo in repos]
        for events in scans:
            try:
                import discovery_events
                discovery_events.record(events, a.command)
            except Exception as exc:
                print(f"discovery saved but ITL recording failed ({type(exc).__name__}). "
                      "Recover with export and factory_events.py import-discovery.", file=sys.stderr)
        print(json.dumps(answer, indent=2))
        return 0 if answer.get("complete", True) else 2
    except (ValueError, KeyError, OSError, sqlite3.Error, subprocess.CalledProcessError, Unavailable) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    with contextlib.suppress(ImportError):  # a copy without the recorder works all the same
        sys.path.append(str(ROOT / "engine/python"))
        import factory_launch
        factory_launch.join(ROOT)
    sys.exit(main())
