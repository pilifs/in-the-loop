"""Queue, linked briefs and landing history from a private watcher cut."""

from collections import Counter, defaultdict
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import tempfile

from viewer_export import readers, wire
from factory.landing import landing_timing
from factory.briefs import queue_history
from factory.briefs import queue_state


ROUNDS = "llm-dlc/loops/rounds"
KINDS = "llm-dlc/loops/brief-kinds.json"


def _object(raw):
    try:
        value = json.loads(raw)
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


@dataclass(frozen=True, slots=True)
class JournalEvent:
    sequence: int
    row: dict
    locator: str
    sha256: str


def journal(git, *, allow_absent=False):
    """Return ordered occurrences with the digest of each original line.

    One bad or unreadable input can change all later positions. Only imports
    predating the journal can opt into an entirely absent inventory.
    """
    events, problems = _read_journal(git, None, allow_absent=allow_absent)
    if problems:
        first = problems[0]
        where = f" at {first['path']}" if "path" in first else ""
        raise ValueError(f"incomplete queue journal{where} ({first['why']})")
    return events


def _journal(git, audit=None):
    """The viewer can inventory partial evidence and report replay differences."""
    events, problems = _read_journal(git, audit)
    return [event.row for event in events], problems


def _read_journal(git, audit, *, allow_absent=False):
    listed = [p for p in git.list_paths(queue_state.JOURNAL, queue_state.JOURNAL_DIR)
              if p == queue_state.JOURNAL or p.endswith(".json")]
    if not listed and allow_absent:
        return [], []
    paths = sorted(set(listed), key=lambda p: (p != queue_state.JOURNAL, p))
    events, problems = [], []
    if len(paths) != len(listed):
        problems.append({"why": "duplicate journal path"})
    blobs = git.read_many(paths)
    for path in paths:
        flat = path == queue_state.JOURNAL
        raw = blobs.get(path)
        if raw is None:
            if audit is not None:
                audit.input("queue", path, None, "missing", origin="journal",
                            format="frozen-jsonl" if flat else "journal-event")
            problems.append({"path": path, "why": "missing journal bytes"})
            continue
        if flat and audit is not None:
            audit.input("queue", path, raw, origin="journal", format="frozen-jsonl")
        lines = enumerate(raw.splitlines(keepends=True), 1) if flat else [(1, raw)]
        for number, line in lines:
            if flat and not line.strip():
                continue
            locator = f"{path}:{number}" if flat else path
            rows = queue_state.parsed_rows([line])
            sha = hashlib.sha256(line).hexdigest()
            valid = bool(rows and isinstance(rows[0].get("action"), str) and rows[0]["action"])
            if not flat:
                name = queue_state.JOURNAL_NAME.fullmatch(path.removeprefix(queue_state.JOURNAL_DIR + "/"))
                valid = valid and name and name[4] == sha[:12]
            if audit is not None:
                audit.input("queue", locator, line, "imported" if valid else "invalid",
                            origin="journal", format="frozen-event" if flat else "journal-event",
                            period=str(rows[0]["time"])[:7] if rows and rows[0].get("time") else None)
            if valid:
                events.append(JournalEvent(len(events) + 1, rows[0], locator, sha))
            else:
                problems.append({"path": locator, "why": "malformed journal or digest mismatch"})
    if not events and not problems:
        if audit is not None:
            audit.input("queue", queue_state.JOURNAL, None, "missing", origin="journal")
        problems.append({"why": "no journal evidence"})
    return events, problems


def _assembly(git, audit, snapshot, replay):
    """queue_history's separate-project exception, with its HEAD reads bound to the journal pin."""
    by_name = {entry["name"]: entry for entry in queue_state.everywhere(snapshot)}
    remaining = []
    for diff in replay["differences"]:
        entry = by_name.get(diff.get("name"), {})
        phase = "generate" if entry.get("brief") else "domain"
        producer = entry.get("runs", {}).get(phase)
        generation = entry.get("generation")
        if (diff.get("journal") == "queued" and diff.get("snapshot") == "done"
                and producer and generation and entry.get("project")
                and {phase + "-land", "checkpoint"} <= set(entry["done"])):
            directory = Path(entry["project"]) / "assembly" / generation
            if not directory.is_absolute() and ".." not in directory.parts:
                paths = [p for p in git.list_paths(str(directory))
                         if p.startswith(str(directory) + "/") and p.endswith(".json")]
                witnesses = []
                for path, raw in git.read_many(paths).items():
                    fact = _object(raw)
                    match = fact and (fact.get("action"), fact.get("stage"), fact.get("generation"),
                                      fact.get("producer")) == ("finish", phase, generation, producer)
                    audit.input("queue", path, raw, "imported" if match else "superseded" if fact else "invalid",
                                origin="journal", format="assembly", key=entry["name"])
                    if match:
                        witnesses.append(f"{git.sha}:{path}")
                if witnesses:
                    gap = {key: diff[key] for key in ("name", "journal", "snapshot")}
                    replay["separateProjectRecords"].append({**gap, "evidence": sorted(witnesses)})
                    continue
        remaining.append(diff)
    replay["differences"] = remaining


def _rounds(git, audit, snapshot):
    paths = [p for p in git.list_paths(ROUNDS)
             if re.fullmatch(r".+/[^/]+/[^/]+/(declaration|members/[^/]+|results/[^/]+)\.json", p)]
    records, by_family, issues = {}, defaultdict(list), []
    for path, raw in git.read_many(paths).items():
        doc = _object(raw)
        family, number = path.split("/")[3:5]
        if not doc or (doc.get("parent"), str(doc.get("round"))) != (family, number):
            issues.append({"path": path, "why": "invalid round identity"})
            audit.input("family", path, raw, "invalid", format="round")
            continue
        records[path] = doc
        by_family[family].append(audit.input("family", path, raw, format=doc.get("schema", "round"), key=family))
    for path, doc in records.items():
        declaration = "/".join(path.split("/")[:5] + ["declaration.json"])
        if not doc.get("planSha256") or doc.get("planSha256") != records.get(declaration, {}).get("planSha256"):
            issues.append({"path": path, "why": "missing or different round plan"})
    for entry in queue_state.everywhere(snapshot or {}):
        member = entry.get("member")
        if not member:
            continue
        record = records.get(member.get("record"))
        if not record or any(record.get(k) != member.get(k)
                             for k in ("parent", "round", "position", "slot", "planSha256")):
            issues.append({"name": entry["name"], "why": "round membership differs or absent at public pin"})
        elif record.get("entry") not in (entry["name"], entry.get("generatedBy")) and not record.get("refused"):
            issues.append({"name": entry["name"], "why": "different entry in round membership"})
    return by_family, issues


def _queue(git, journal_git, audit, root, *, history=None):
    snapshot = None
    raw = (root / queue_state.QUEUE).read_bytes() if root and (root / queue_state.QUEUE).is_file() else None
    if raw is not None and readers.valid_queue(_object(raw)):
        try:
            snapshot = queue_state.read(root)
        except (queue_state.Problem, KeyError, TypeError, ValueError):
            pass
    source = audit.input("queue", queue_state.QUEUE, raw,
                         "imported" if snapshot else "invalid" if raw is not None else "missing",
                         origin="watcher", format="queue")
    events, problems = _journal(journal_git, audit)
    # Passing root here would silently consult the checkout's HEAD during historical replay.
    try:
        replay = queue_history.replay(events, snapshot)
    except (queue_state.Problem, KeyError, TypeError, ValueError):
        replay = {"historicalExceptions": [], "separateProjectRecords": [],
                  "differences": [{"why": "journal shape prevents authoritative replay"}]}
    if snapshot:
        _assembly(journal_git, audit, snapshot, replay)
    replay["differences"].extend(problems)
    families, round_issues = _rounds(git, audit, snapshot)
    audit.detail("queue", dict(replay, lines=len(events), journalSha=journal_git.sha, roundDifferences=round_issues,
                               entries=len(snapshot["entries"]) if snapshot else None,
                               deadLetters=len(snapshot.get("deadLetter", [])) if snapshot else None))
    if not snapshot:
        return [], {}, None
    if history is None:
        from brief_lifecycle import History
        history = History(root)
    history.reindex(events)
    bundle = readers.read_queue_bundle(git, root, history=history)
    if not bundle["available"]:
        raise ValueError("frozen queue changed after validation")
    if replay["differences"]:
        audit.partial("queue", "queue replay differs from the validated snapshot")
    if round_issues:
        audit.partial("family", "round evidence differs at the public pin")
    kinds = git.read_many([KINDS]).get(KINDS)
    kind_id = audit.input("queue", KINDS, kinds, "imported" if kinds else "missing", format="brief-kinds")
    if not kinds:
        audit.partial("queue", "public kinds missing")
    audit.row("queue", *bundle["queue"], [source, kind_id])
    for name, data in bundle["families"]:
        audit.row("family", name, data, [source, *families[name]])
    for name, data in bundle["cases"]:
        path = data.get("brief")
        if path and (not re.fullmatch(r"[^\x00-\x1f]+\.md", path)
                     or Path(path).is_absolute() or ".." in Path(path).parts):
            raise ValueError("unsafe case brief path")
        ref = audit.input("case", "phase records/" + name, wire.canonical_bytes(data["lifecycle"]),
                          format="brief lifecycle/v1", origin="watcher", key=name)
        audit.row("case", name, data, [source, ref])
    for kind in ("queue", "case", "family"):
        audit.complete(kind)
    return bundle["cases"], bundle["sessions"], source


def _briefs(git, audit, cases, source):
    refs = {name: data["brief"] for name, data in cases if data.get("brief")}
    rows, coverage, _ = readers.read_briefs(git, cases)
    files = {p for p in git.list_paths("llm-dlc/loops") if re.fullmatch(r"llm-dlc/loops/[^/]+-brief\.md", p)}
    blobs = git.read_many(sorted(set(refs.values()) | files))
    for name, data in rows:
        path = data["path"]
        src = audit.input("brief", path, blobs[path], format="markdown", key=name)
        audit.row("brief", name, data, [src, source] if name in refs else [src])
        files.discard(path)
    for path in sorted(files):
        audit.input("brief", path, blobs[path], "superseded", format="markdown", reason="explicit case path wins")
    missing = {name: path for name, path in refs.items() if path not in blobs}
    no_path = sorted(name for name, _ in cases if name not in refs)
    for name, path in missing.items():
        audit.input("brief", path, None, "missing", format="markdown", key=name)
    audit.detail("briefs", dict(referenced=len(refs) if source else None, linked=len(refs) - len(missing) if source else None,
                                missing=missing, noPath=no_path, discovered=len(rows) - len(refs) + len(missing),
                                sharedPaths=len(refs) - len(set(refs.values()))))
    if source and coverage == "complete":
        audit.complete("brief")
    elif rows or missing:
        audit.partial("brief", "case inventory unavailable" if not source else "case brief absent from public pin")


def _fold(path, raw, lines):
    # The normal frozen file already ends at its last LF. Do not let read() accept an
    # unterminated but parseable JSON object or an orphan continuation as an attempt.
    if raw == b"".join(lines):
        return landing_timing.read(path.parent)
    with tempfile.TemporaryDirectory(dir=readers._cache_tmp_base()) as temp:
        (Path(temp) / landing_timing.FILE).write_bytes(b"".join(lines))
        return landing_timing.read(temp)


def _landings(audit, root):
    inputs, outcomes, attempts = Counter(), Counter(), {}
    paths = sorted(root.glob("llm-dlc/loop-summaries/single-*/landings.jsonl")) if root else []
    if not paths:
        audit.input("landing", "llm-dlc/loop-summaries/single-*/landings.jsonl", None, "missing",
                    origin="watcher", format="jsonl")
    else:
        audit.complete("landing")
    for path in paths:
        rel = path.relative_to(root).as_posix()
        sources, runs, accepted = defaultdict(list), {}, []
        raw = path.read_bytes()
        for number, line in enumerate(raw.splitlines(keepends=True), start=1):
            item = _object(line)
            reason = None
            if not line.endswith(b"\n"):
                reason = "incomplete tail"
            elif not item or item.get("schema") != landing_timing.SCHEMA or not landing_timing.whole(item):
                reason = "invalid landing line"
            elif not isinstance(item.get("run"), str) or not item["run"] or not item["attempt"]:
                reason = "missing run or attempt"
            elif not isinstance(item.get("phase") or {}, dict) or not isinstance(item.get("outcome") or "", str):
                reason = "invalid phase or outcome"
            elif item.get("continues") and item["attempt"] not in runs:
                reason = "missing first landing line"
            elif item["attempt"] in runs and (not item.get("continues") or item["run"] != runs[item["attempt"]]):
                raise wire.CollisionError(f"ambiguous landing in {rel} line {number}")
            source = audit.input("landing", f"{rel}:{number}", line, "invalid" if reason else "imported",
                                 origin="watcher", format=landing_timing.SCHEMA, reason=reason,
                                 period=str(item["opened"])[:7] if item and item.get("opened") else None)
            if reason:
                audit.partial("landing", f"{rel}:{number}: {reason}")
                continue
            accepted.append(line)
            inputs[item.get("outcome") or "unknown"] += 1
            runs[item["attempt"]] = item["run"]
            sources[item["attempt"]].append(source)
        for row in _fold(path, raw, accepted):
            key = wire.derive_record_key("landing", row)
            payload = {k: row.get(k) for k in ("run", "opened", "closed", "outcome")}
            payload["stage"] = (row.get("phase") or {}).get("stage")
            audit.row("landing", key, wire.redact_payload(payload)[0], sources[row["attempt"]])
            attempts[key] = {k: row.get(k) for k in ("outcome", "continued", "closed")}
            outcomes[row.get("outcome") or "unknown"] += 1
    audit.detail("landings", dict(lines=sum(inputs.values()) if paths else None, inputOutcomes=inputs,
                                  foldedOutcomes=outcomes, attempts=attempts,
                                  continuations=sum(v["continued"] for v in attempts.values()) if paths else None))


def _after_public_pin(git, journal_git, cases, source, landings):
    # Compare journal membership by tree, timestamps only for mutable observations.
    cutoff = git.commit_at()

    def after(value):
        return wire.is_iso_datetime(value) and wire.format_protocol_ts(value) > cutoff

    changed = set()
    if journal_git.sha != git.sha:
        changed = set(journal_git.list_paths(queue_state.JOURNAL_DIR)) - set(git.list_paths(queue_state.JOURNAL_DIR))
    return dict(commitAt=cutoff, journalAdditions=sorted(p for p in changed if p.endswith(".json")),
                casesAddedOrEnded=sorted(name for name, d in cases if after(d["added"]) or after(d["ended"]))
                if source else None,
                landingsClosed=sorted(key for key, d in landings["attempts"].items() if after(d["closed"]))
                if landings["lines"] is not None else None)


def collect(git, audit, watcher_root, journal_git=None):
    journal_git = journal_git or git
    cases, sessions, source = _queue(git, journal_git, audit, watcher_root)
    _briefs(git, audit, cases, source)
    _landings(audit, watcher_root)
    if watcher_root:
        audit.detail("afterPublicPin", _after_public_pin(git, journal_git, cases, source, audit.details["landings"]))
    return sessions
