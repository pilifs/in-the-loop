"""Sample the watcher after anchoring. Never issue a writer command or open its DB writable."""
import json
import os
from pathlib import Path

from factory.briefs import queue_state
from factory.landing import writer_ledger
from viewer_export import ledger_reader as ledger, wire, disclosure
from viewer_export.records_engine import _default_traces_state_root, _default_originals_home
from .files import load, put, stage
from .traces import publications


def stable(path, *, lines=False):
    """Retry atomic replacement, shortening or in-place writes. Never freeze a partial line."""
    def identity(s):
        return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)

    for _ in range(4):
        try:
            with path.open("rb") as f:
                before = os.fstat(f.fileno())
                raw = f.read(before.st_size)
                if identity(before) != identity(os.fstat(f.fileno())):
                    continue
            if identity(before) == identity(path.stat()) and len(raw) == before.st_size:
                boundary = raw.rfind(b"\n") + 1 if lines else len(raw)
                data = raw[:boundary]
                return data, dict(observed=wire.utc_now_ms(), bytes=boundary,
                                  ignoredTail=len(raw) - boundary, sha256=wire.sha256_hex(data))
        except FileNotFoundError:
            continue
    raise ValueError(f"missing or unstable input {path.name}, retry capture")


def authority(repo, anchor=None):
    auth = ledger.read_authority_snapshot(repo)
    # A new cut needs an exact reconciled frontier. For an existing cut a later
    # append can still be indexing, provided the ledger covers the saved journal.
    if auth.reconciliation_lag and not (
            anchor and auth.ledger_cursor_oid and auth.journal_oid
            and ledger.is_ancestor(repo, anchor["journal"], auth.ledger_cursor_oid)
            and ledger.is_ancestor(repo, auth.ledger_cursor_oid, auth.journal_oid)):
        raise ValueError("writer index has not caught up to the requested journal, retry later")
    if (auth.mode != "active" or not auth.latest_event_id or
            not auth.repository or not auth.journal_oid or not auth.line_sha or not auth.ledger_path):
        raise ValueError("an active, reconciled writer and event cursor are required")
    tip, _ = ledger.read_descriptor(repo, auth.journal_oid)
    if tip.get("after") != auth.line_sha or tip.get("repository") != auth.repository:
        raise ValueError("writer moved during the read, retake the cut")
    return auth


def checkpoint(auth, repo, state, requested):
    event = ledger.confirmed_checkpoint(auth)
    if not event or event.get("repository") != auth.repository:
        raise ValueError("no confirmed public checkpoint")
    sha = wire.validate_sha40(event["after"])
    if sha != requested or not ledger.is_ancestor(repo, sha, auth.line_sha):
        raise ValueError(f"select the current confirmed public checkpoint {sha} on the writer line")
    raw, mark = stable(state / "checkpoints" / f"{sha}.json")
    receipt = json.loads(raw)
    if (mark["sha256"] != event.get("receiptSha256") or receipt.get("after") != sha
            or receipt.get("before") != event.get("before") or receipt.get("remote") != "origin"
            or receipt.get("bookmark") != "develop" or receipt.get("schema") != "itl-checkpoint/v1"):
        raise ValueError("public checkpoint receipt mismatch")
    return mark


def check_anchor(repo, cut):
    if not cut["resume"]:
        return
    anchor = cut["resume"]
    auth = authority(repo, anchor)
    _, event = ledger.read_ledger_batch(auth.ledger_path, after_seq=anchor["eventSeq"], limit=1)
    reason = ledger.verify_history_continuity(
        repo, auth, stored_baseline=anchor, stored_seq=anchor["eventSeq"],
        stored_event_id=anchor["eventId"], anchor_event=event)
    if reason or not ledger.is_ancestor(repo, cut["line"], auth.line_sha):
        raise ValueError(reason or "writer line diverged, retake capture")


def dependencies(auth):
    with writer_ledger.Ledger(auth.ledger_path, readonly=True) as db:
        return [dict(row) for row in db.db.execute(
            """SELECT e.seq, e.id, e.kind, d.consumer, d.state FROM events e
               JOIN deliveries d ON d.event=e.id WHERE e.seq<=? AND d.state!='done'
               ORDER BY e.seq,d.consumer""", (auth.latest_seq,))]


def roots(state, originals):
    """An absent, replaced or unrelated archive cannot demonstrate an absence of fences."""
    import artifacts
    from factory.older import sync
    if (state != sync.STATE.resolve() or originals != artifacts.home().resolve()
            or originals != _default_originals_home().resolve()):
        raise ValueError("host inputs must match the configured factory and exporter roots")
    if not state.is_dir() or not originals.is_dir():
        raise ValueError("missing publication state or archive")
    return [[s.st_dev, s.st_ino] for s in (state.stat(), originals.stat())]


def publication_stamp(state, originals):
    def stamp(path):
        try:
            st = path.stat()
            return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns
        except FileNotFoundError:
            return None
    return stamp(state / "facts/publications.jsonl"), stamp(originals / "publication-fences")


def recheck(git, folder):
    cut = load(folder / "cut.json")
    disclosure.assert_current(git.repo_root, cut.get("disclosure"))
    if "disclosure" in cut:
        disclosure.checked_anchor(git.repo_root, cut["resume"])
        if "state" in cut:
            state, originals = Path(cut["state"]), Path(cut["originals"])
            if (roots(state, originals) != cut["rootIdentity"]
                    or wire.logical_hash(publication_stamp(state, originals)) != cut["traceStamp"]):
                raise ValueError("trace resolution changed, select a fresh public cut")
        return
    if cut["resume"]:
        check_anchor(git.repo_root, cut)
        state, originals = Path(cut["state"]), Path(cut["originals"])
        if roots(state, originals) != cut.get("rootIdentity"):
            raise ValueError("publication state or archive replaced, retake capture")
        before = publication_stamp(state, originals)
        now = publications(git, state, originals)
        if before != publication_stamp(state, originals):
            raise ValueError("publication inputs moved during the check, retry verification")
        if roots(state, originals) != cut["rootIdentity"]:
            raise ValueError("host inputs moved during publication check")
        if now != load(folder / "publications.json"):
            raise ValueError("archive publication or withdrawal changed, withhold seed and retake the cut")
        check_anchor(git.repo_root, cut)


def freeze_history(git, watcher, tmp, cut):
    """Keep only per-run diagnostic fields, never whole watch files or session bindings."""
    import brief_lifecycle
    from viewer_export.readers import GitPinned, journal_events, valid_queue

    entries = json.loads((tmp / "watcher" / queue_state.QUEUE).read_bytes())
    if not valid_queue(entries):
        raise ValueError("watcher queue unavailable or intake pending, retry capture")
    queue_state.expand_reviews(entries)
    events, _ = brief_lifecycle.by_entry(journal_events(GitPinned(git.repo_root, cut["line"])))
    names = {run for e in queue_state.everywhere(entries)
             for phase, run in brief_lifecycle.runs(e, events.get(e.get("name"), []))}
    inputs = {}
    for run in sorted(names):
        for path in brief_lifecycle.paths(watcher, run):
            if path.is_symlink() or not path.is_file():
                continue
            raw, mark = stable(path, lines=path.name.endswith(".jsonl"))
            cut["watermarks"][str(path.relative_to(watcher))] = mark
            try:
                inputs.setdefault(run, {})[path.name] = brief_lifecycle.selected(raw, path.name, run)
            except (AttributeError, TypeError, ValueError):
                mark["disposition"] = "invalid"
    put(tmp / "watcher/lifecycle.json", inputs)


def capture(git, root, epoch, watcher=None, state=None, originals=None):
    folder = root / "capture"
    inputs = dict(sha=git.sha, epoch=wire.validate_epoch(epoch), schema=wire.SCHEMA,
                  watcher=str(watcher) if watcher else None)
    if view := disclosure.selection(git.repo_root, git.sha):
        # Runtime inputs come exclusively from the public representation.
        cut = disclosure.capture(git.repo_root, epoch=epoch, view=view)
        if watcher:
            state = (state or _default_traces_state_root()).resolve()
            originals = (originals or _default_originals_home()).resolve()
            cut.update(watcher=str(watcher), state=str(state), originals=str(originals),
                       rootIdentity=roots(state, originals),
                       traceStamp=wire.logical_hash(publication_stamp(state, originals)))
        elif state or originals:
            raise ValueError("host roots require --watcher-root")
        return stage(folder, dict(inputs, disclosure=view), lambda tmp: put(tmp / "cut.json", cut))
    if watcher:
        state = (state or _default_traces_state_root()).resolve()
        originals = (originals or _default_originals_home()).resolve()
        inputs.update(state=str(state), originals=str(originals))
        if watcher != queue_state.watcher_root(git.repo_root).resolve():
            raise ValueError("select the default integration workspace as watcher root")
        inputs["rootIdentity"] = roots(state, originals)
    elif state or originals:
        raise ValueError("host roots require --watcher-root")

    def freeze(tmp):
        cut = dict(inputs, source=dict(sha=git.sha, at=wire.utc_now_ms()), resume=None,
                   line=git.sha, gaps=[], watermarks={})
        if not watcher:
            cut["gaps"] = ["confirmed public checkpoint receipt and writer cursor",
                           "watcher queue, runtime attribution and private assembly state",
                           "landing attempts and continuations", "publication receipts and withdrawal fences"]
            put(tmp / "cut.json", cut)
            return
        auth = authority(git.repo_root)
        cut["resume"] = dict(repository=auth.repository, baseline=auth.baseline_oid,
                             journal=auth.journal_oid, eventSeq=auth.latest_seq, eventId=auth.latest_event_id)
        cut["line"] = auth.line_sha
        marks = cut["watermarks"]
        marks["checkpoint"] = checkpoint(auth, git.repo_root, state, git.sha)
        cut["dependencies"] = dependencies(auth)
        queue = watcher / queue_state.QUEUE
        paths = [queue, *sorted(queue.parent.glob("single-*/landings.jsonl"))]
        if len(paths) == 1:
            cut["gaps"].append("watcher landing history")
        for path in paths:
            if path.resolve() != path:
                raise ValueError("symlink in watcher inputs")
            rel = path.relative_to(watcher)
            data, marks[str(rel)] = stable(path, lines=path != queue)
            put(tmp / "watcher" / rel, data)
        # Check that a queue edit has not crossed a journal transition. A later event is fine.
        if stable(queue)[1]["sha256"] != marks[queue_state.QUEUE]["sha256"]:
            raise ValueError("watcher queue moved during sampling, retake capture")
        # Runtime sampling may overlap ordinary new writer events. Use the reconciled
        # line at the end of that read for journal replay, preserving the earlier cursor.
        end = authority(git.repo_root, cut["resume"])
        if not ledger.is_ancestor(git.repo_root, auth.journal_oid, end.journal_oid):
            raise ValueError("journal diverged while sampling queue, retake capture")
        cut["line"] = end.line_sha
        cut["sampleJournal"] = end.journal_oid
        freeze_history(git, watcher, tmp, cut)
        facts = state / "facts/publications.jsonl"
        if facts.is_file():
            _, marks["publicationFacts"] = stable(facts, lines=True)
            if marks["publicationFacts"]["ignoredTail"]:
                raise ValueError("incomplete publication decision, retry capture")
        pub = publications(git, state, originals)
        put(tmp / "publications.json", pub)
        marks["archiveResolutions"] = dict(observed=wire.utc_now_ms(), sha256=wire.logical_hash(pub))
        put(tmp / "cut.json", cut)
        recheck(git, tmp)

    return stage(folder, inputs, freeze)
