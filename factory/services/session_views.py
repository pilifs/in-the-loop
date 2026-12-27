"""Replaceable, in-memory projections of an explicitly selected offline history."""
from collections import defaultdict
from copy import deepcopy
from hashlib import sha256
import json
from typing import NamedTuple

import metrics
import trace_publisher
from viewer_invalidations import session_changes
from factory.services.session_history import INVALID, Incomplete, digest, encode, require


def _entries(raw):
    # Never let skipping a malformed line change a cut point or undercount a day.
    require(raw.endswith(b"\n"), "unavailable")
    entries = [json.loads(line) for line in raw.decode().split("\n")[:-1]]
    require(all(isinstance(e, dict) and isinstance(e.get("type"), str) for e in entries))
    return entries


class Inputs(NamedTuple):
    name: str
    grant: dict
    page: dict
    links: list
    helpers: list
    source: str
    client: str


def _inputs(history):
    """Group approved historical links once. Denied versions supply no labels or URLs."""
    by_id = defaultdict(list)
    for name, grant in history._grants.items():
        record = history._records[name]
        if record["commits"] and record["kind"] != "helper":
            links = [(rev, history._changes.get(rev, rev)) for rev in record["commits"]]
            by_id[grant["id"]].append((links, grant))
    for sid, name in sorted(history._selected.items()):
        grant, page = history._grants[name], history._pages[name]
        links = by_id[sid]
        # A prior summary may survive a note edit, never a new rendition,
        # approval, location, policy, dependency or repository.
        def evidence(g):
            return {k: v for k, v in g.items() if k != "metadata"}

        helpers = [(n, history._grants[n]) for n in history._helpers.get(sid, ())]
        source = digest(encode([history.pin.repo, name, evidence(grant), helpers, page["policy"],
                                [(revs, evidence(g)) for revs, g in links]]))
        yield sid, Inputs(name, grant, page, links, helpers, source, history._records[name]["client"])


def _stamp(inputs, pricing, models):
    rates = {model: pricing["models"].get(model) for model in models}
    return digest(encode([inputs, pricing.get("as_of"), rates]))


def _manifest(sid, inputs, raw, entries, title):
    grant, page = inputs.grant, inputs.page
    commits, logs, seen = [], {}, set()
    position, lines, checksum = 0, 0, sha256()
    for revisions, old in sorted(inputs.links, key=lambda link: link[1]["bytes"]):
        sha, size = old["sha256"], old["bytes"]
        # Only an exact complete-record prefix can locate an earlier commit.
        # A correction can preserve the link while changing the line mapping.
        if 0 < size <= len(raw) and raw[size-1] == 10:
            checksum.update(memoryview(raw)[position:size])
            lines += raw.count(b"\n", position, size)
            position = size
            if checksum.hexdigest() == sha:
                logs[sha] = dict(bytes=size, lines=lines)
        for rev, group in revisions:
            require(rev not in seen)
            seen.add(rev)
            commits.append(dict(commit_id=rev, change_id=group, log_sha256=sha))
    commits.sort(key=lambda c: (logs.get(c["log_sha256"], {}).get("lines", 0), c["commit_id"]))
    log = dict(sha256=grant["sha256"], bytes=len(raw), lines=len(entries),
               gzip_bytes=page["gzipBytes"], url=grant["url"])
    logs[log["sha256"]] = log
    stamps = [entry["timestamp"] for entry in entries if entry.get("timestamp")]
    return dict(session_id=sid, title=title, client={"tool": inputs.client}, status=page["status"],
                redaction_policy=page["policy"], started=stamps[0] if stamps else None,
                ended=stamps[-1] if stamps else None, log=log, logs=logs, commits=commits)


def _usage(calls):
    groups = defaultdict(list)
    for call in calls:
        key = call["start"][:10], call["model"] or "unknown", call["effort"] or "unknown"
        require(all(isinstance(k, str) and "|" not in k for k in key))
        groups[key].append(call)
    return [dict(date=d, model=m, effort=e, **metrics.tally(rows))
            for (d, m, e), rows in sorted(groups.items())]


def _allowed(permit, sid, kind, text):
    try:
        answer = permit(sid, kind, text.encode() if isinstance(text, str) else text)
    except Exception:
        raise Incomplete("unavailable") from None
    require(type(answer) is bool)
    return answer


def history_summary(services, manifest, entries, note, allowed):
    """Render an offline page using only approved inputs and the normal turn formatter."""
    parts = ["# " + manifest["title"]]
    if note:
        parts.append("## Notes\n\n" + note)
    for commit in manifest["commits"]:
        parts.append("Commit `" + commit["commit_id"] + "`")
    if url := manifest["log"].get("url"):
        parts.append(f"[Session log]({url})")
    n = 0
    for turn in services.traces.turns_of(entries):
        text = trace_publisher._turn_md(services, n + 1, turn, "")
        if text is not None:
            n += text.startswith("### ")
            parts.append(text)
    page = "\n\n".join(parts) + "\n"
    if allowed("summary", page):
        return page, "current"
    page = "\n\n".join(part if allowed("part", part) else trace_publisher.NOT_SHOWN for part in parts) + "\n"
    if allowed("summary", page):
        return page, "abridged"
    return None, "omitted"


def _build(history, sid, inputs, permit):
    from factory.older import sync

    page, source = inputs.page, inputs.source
    raw = history._load(inputs.name)
    entries = _entries(raw)

    def allowed(kind, text):
        return _allowed(permit, sid, kind, text)

    title = page["title"] if allowed("part", page["title"]) else trace_publisher.NOT_SHOWN
    manifest = _manifest(sid, inputs, raw, entries, title)
    children = [(str(i), _entries(history._load(key))) for i, (key, _) in enumerate(inputs.helpers)]
    # The metrics route needs no prompts, command snippets or error excerpts.
    whole = metrics.session(manifest, entries, children, history._pricing, lambda text: "")
    usage = _usage(whole["calls"])
    manifest["models"] = sorted({row["model"] for row in usage})
    summary, state = history_summary(sync.services(), manifest, entries, page["note"], allowed)
    prior = page.get("prior")
    if (summary is None and prior and prior["source"] == source and
            allowed("prior", prior["summary"]) and allowed("summary", prior["summary"])):
        summary, state = prior["summary"], "prior"
    return dict(manifest=manifest, metrics=metrics.bounded(whole), usage=usage,
                summary=summary, page=state, source=source)


def _allowed_row(permit, sid, row):
    if not _allowed(permit, sid, "part", row["manifest"]["title"]):
        return False
    if row["summary"] is not None:
        if row["page"] == "prior" and not _allowed(permit, sid, "prior", row["summary"]):
            return False
        if not _allowed(permit, sid, "summary", row["summary"]):
            return False
    return _allowed(permit, sid, "session", encode(row))


class Views:
    """Pass a prior instance for incremental refresh. A failed refresh returns no partial replacement."""

    def __init__(self, history, permit, previous=None):
        self._history, self._permit = history, permit
        self.pin = history.pin
        history.check()
        if previous is not None and previous.pin.repo != self.pin.repo:
            previous = None
        try:
            self._refresh(previous)
        except INVALID:
            raise Incomplete("unknown") from None
        self.check()

    def _refresh(self, previous):
        source, permit = self._history, self._permit
        inputs = dict(_inputs(source))
        prior = previous._rows if previous else {}
        before = previous._stamps if previous else {}
        pricing = source._pricing
        # A brand new row has no reusable stamp. Price only models actually present.
        proposed = {sid: _stamp(item, pricing, prior[sid]["manifest"]["models"]) if sid in prior else ""
                    for sid, item in inputs.items()}
        dirty, removed = session_changes(before, proposed)
        rows, stamps = {}, {}
        scanned = 0
        for sid, item in inputs.items():
            if sid not in dirty and _allowed_row(permit, sid, prior[sid]):
                rows[sid], stamps[sid] = prior[sid], before[sid]
                continue
            dirty.add(sid)
            row = rows[sid] = _build(source, sid, item, permit)
            scanned += item.grant["bytes"] + sum(g["bytes"] for _, g in item.helpers)
            stamps[sid] = _stamp(item, pricing, row["manifest"]["models"])
        self._rows, self._stamps = rows, stamps
        self.pending = frozenset(source._fallback)
        coverage = source.coverage()
        self.partial = bool(self.pending or coverage["states"].get("pending") or coverage["pendingHelpers"])
        self.work = dict(rebuilt=len(dirty), reused=len(rows)-len(dirty), removed=len(removed), bytes=scanned)
        self._totals = metrics.rollup([(r["manifest"], r["metrics"]) for r in rows.values()], pricing)
        self._usage = _usage_totals(rows)
        require(len(rows) == coverage["visible"], "missing")

    def check(self):
        self._history.check()
        for sid, row in self._rows.items():
            require(_allowed_row(self._permit, sid, row), "held")
        self._history.check()

    def read(self):
        """Detached documents. No authority to reuse a past result on a later read."""
        answer = deepcopy(dict(sessions=self._rows, aggregate=self._totals, usage=self._usage,
                               coverage=self._history.coverage()))
        self.check()
        return answer

    def sessions(self, ids=None):
        """Explicit subsets must be fully accounted for, even in an incremental read."""
        chosen = self._rows.keys() if ids is None else set(ids)
        require(chosen <= self._rows.keys(), "missing")
        result = {sid: deepcopy(self._rows[sid]) for sid in sorted(chosen)}
        self.check()
        return result

    def versions(self):
        self.check()
        return {sid: digest(encode([stamp, self._rows[sid]["manifest"], sid in self.pending]))
                for sid, stamp in self._stamps.items()}

    def verify(self):
        """Check the disposable cache against a full rebuild, including prior-page choices."""
        require(self.read() == Views(self._history, self._permit).read(), "stale")
        self.check()
        return self._history.coverage()

    def trace(self, revision):
        answer = self._history.trace(revision)
        self.check()
        return answer

    def briefs(self):
        source = self._history
        result = {sid: source._pages[name]["brief"] for sid, name in source._selected.items()
                  if source._pages[name]["brief"]}
        self.check()
        return result

    def entries(self, sid):
        """For local cost and time readers only. Reopen the exact approved release."""
        source = self._history
        self.check()
        require(sid in self._rows, "missing")
        raw = source._load(source._selected[sid])
        require(_allowed(self._permit, sid, "analysis", raw), "held")
        self.check()
        return _entries(raw)


def _usage_totals(rows):
    groups = defaultdict(list)
    for row in rows.values():
        for day in row["usage"]:
            groups[day["date"], day["model"], day["effort"]].append(day)
    return [dict(date=d, model=m, effort=e, **metrics.tally(items))
            for (d, m, e), items in sorted(groups.items())]
