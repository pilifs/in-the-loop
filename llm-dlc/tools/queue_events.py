"""Mirror durable queue audit records from accepted writer trees. Never open a working queue."""
from datetime import datetime
import json
import os
import re
import subprocess

from factory_events import digest, event, identity, key
import git_objects
from local_tree import blobs
from factory.briefs import queue_history
from factory.briefs import queue_state as state


SOURCE = "queue-lifecycle"
PREFIX = state.JOURNAL_DIR + "/"
PAGE = 256
LIMIT = 1 << 20


class _Local:
    """Supply the pinned blob verifier with bounded, local-only Git reads."""

    def __init__(self, root):
        self.root = root

    def _git_bytes(self, *args, input_bytes):
        env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE")}
        env.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_OPTIONAL_LOCKS="0")
        return subprocess.run([*git_objects.git_command(self.root), "--no-replace-objects", *args],
                              input=input_bytes, env=env, capture_output=True, check=True, timeout=5).stdout


def _read(tree, page):
    """One inventory across all commits in the page. Never dereference a symlink."""
    commits = list(dict.fromkeys(p["after"] for p, _ in page))
    names = [*commits, *(p["after"] + ":" + path for p, path in page)]
    inventory = tree._git_bytes("cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize) %(objectmode)",
                                input_bytes="".join(n + "\n" for n in names).encode()).splitlines()
    if len(inventory) != len(names):
        raise ValueError("incomplete queue inventory")
    valid = {c for c, meta in zip(commits, inventory) if meta.split()[:2] == [c.encode(), b"commit"]}
    selected, batch, total = [], {}, 0
    for (p, _), header in zip(page, inventory[len(commits):], strict=True):
        match = re.fullmatch(rb"([0-9a-f]{40}) blob ([0-9]+) 100(?:644|755)", header)
        if p["after"] not in valid or not match or int(match[2]) > LIMIT:
            selected.append(None)
            continue
        oid, length = match[1], int(match[2])
        if batch and total + length > 8 * LIMIT:
            contents = blobs(tree, batch)
            yield from (contents.get(ref) for ref in selected)
            selected, batch, total = [], {}, 0
        selected.append(oid)
        batch[oid] = length
        total += length
    contents = blobs(tree, batch) if batch else {}
    yield from (contents.get(ref) for ref in selected)


def _distinct(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate audit key")
    return obj


def landed_documents(root, revision, *paths):
    """Return bytes and parsed JSON for a small set of required files at one queue landing."""
    if (not isinstance(revision, str) or not re.fullmatch("[a-f0-9]{40}", revision) or not 1 <= len(paths) <= 8
            or any(not isinstance(p, str) or not re.fullmatch(r"[a-zA-Z0-9_./-]+", p)
                   or set(p.split("/")) & {"", ".", ".."} for p in paths)):
        raise ValueError("invalid queue landing selection")
    result = []
    for data in _read(_Local(root), [({"after": revision}, path) for path in paths]):
        if data is None:
            raise ValueError("missing or unsupported landing evidence")
        doc = json.loads(data, object_pairs_hook=_distinct)
        if not isinstance(doc, dict):
            raise ValueError("expected a landing document")
        result.append((data, doc))
    return result


def _state(section, name):
    if name is None:
        return "held" if section else "open"
    if section is None:
        return None
    if section["state"] not in queue_history.RECORDED_STATES or section["placement"] not in ("entries", "deadLetter"):
        raise ValueError("invalid queue state")
    return "dead-letter" if section["placement"] == "deadLetter" else section["state"]


def _item(p, path, raw, prior, seen, notes):
    pin = digest(raw)
    shard = state.JOURNAL_NAME.fullmatch(path[len(PREFIX):])
    if pin[:12] != shard[4] or datetime.strptime(shard[2], "%Y%m%dT%H%M%S").date().isoformat() != shard[1]:  # noqa: DTZ007  Only its day is read.
        raise ValueError("journal bytes or day differ from filename")
    row = json.loads(raw, object_pairs_hook=_distinct)
    action = row["action"]
    if action not in ("transition", "preparation") and action not in queue_history.OBSERVATIONS:
        return None
    name = row.get("name")
    if name is not None and (not isinstance(name, str) or not name):
        raise ValueError("invalid queue name")
    data = dict(subject=key(name) if name else None, revision=p["after"], journalSha256=pin)
    occurred = datetime.fromisoformat(row["time"]).isoformat()
    if action == "transition":
        # Three historical transitions consumed a review step without a
        # review launch. Replay requires the exact preceding accepted note.
        context = []
        if pair := queue_history.PAIRS.get(row["id"]):
            if path != pair["transition"]["path"] or pin != pair["transition"]["sha256"]:
                raise ValueError("unexpected legacy transition")
            context.append(notes[pair["note"]["path"]])
        # Replay copies the recorded inputs, using the same rules as queue
        # history. Isolate any caller's pending transition buffer as well.
        with state.collecting():
            checked = queue_history.replay([*context, row])
        if checked["differences"] or checked["compared"] != {"transition": 1}:
            raise ValueError("invalid queue transition")
        if name in prior and prior[name] != key(row["before"]):
            raise ValueError("discontinuous queue transition")
        changes = []
        for op in row["operations"]:
            if (op["input"].get("name") != name or op["result"].get("name") != name
                    or (op["event"] in ("hold", "resume")) != (name is None)):
                raise ValueError("transition has a different subject")
            change = dict(event=op["event"], actor=op["actor"])
            if op["args"].get("phase") in state.PHASES:
                change["phase"] = op["args"]["phase"]
            if op["args"].get("step") in queue_history.RECORDED_STEPS:
                change["step"] = op["args"]["step"]
            if op.get("supersededBy"):
                change["superseded"] = True
            changes.append(change)
        data.update(before=_state(row["before"], name), after=_state(row["after"], name), operations=changes)
        if name and row["after"].get("generation"):
            data["generation"] = key(row["after"]["generation"])
        occurrence = key(p["repository"], action, row["id"])
        kind = "QueueTransitionRecorded"
        if occurrence in seen:
            raise ValueError("duplicate transition identity")
        seen.add(occurrence)
        prior[name] = key(row["after"])
    else:
        if action == "preparation":
            # Informational only. A preparation can be ready while its
            # brief remains queued for the domain turn.
            from factory.briefs import early_dispatch
            from factory.briefs import early_setup
            generation = row["generation"]
            if (not name or not isinstance(row["by"], str) or not row["by"].strip()
                    or not re.fullmatch("[0-9a-f]{32}", generation)
                    or row["run"] != early_dispatch._run_name(name, generation)
                    or row["state"] not in early_setup.OPEN | early_setup.TERMINAL):
                raise ValueError("invalid preparation observation")
            data.update(state=row["state"], generation=key(generation))
        elif not queue_history.observation(row):
            raise ValueError("invalid queue observation")
        data.update(action=action)
        occurrence = key(p["repository"], action, path)
        kind = "QueueObservationRecorded"
    return event(SOURCE, occurrence, kind, data, inputs=[identity("writer/" + p["repository"], p["id"])],
                 occurred=occurred)


def _pin(rows):
    """Exclude only the receiving journal's outer metadata."""
    return key({name: [row[k] for k in ("kind", "version", "inputs", "occurred", "data")]
                for name, row in rows.items()})


def observe(authority, records, history, *, recorded=None, cache=None):
    """After writer import, check only immutable queue shards named in accepted changes."""
    answer = dict(added=0, checked=0, skipped=0, gaps=[])

    def gap(p, reason):
        answer["skipped"] += 1
        answer["gaps"].append(dict(event=p["id"], reason=reason))

    selected = {}
    for record in records:
        if record["kind"] != "CommitLanded":
            continue
        p = record["payload"]
        # The request's declared scope may include files that never changed.
        # Only the admitted writer's exact changed paths identify new shards.
        evidence = p.get("evidence")
        paths = evidence.get("changedPaths") if isinstance(evidence, dict) else None
        if not isinstance(paths, list):
            gap(p, "missing committed path inventory")
            continue
        for path in paths:
            if not isinstance(path, str) or not path.startswith(PREFIX):
                continue
            if (not state.JOURNAL_NAME.fullmatch(path[len(PREFIX):]) or p["kind"] != record["kind"]
                    or p["id"] != record["id"] or p.get("state") != "accepted"
                    or not re.fullmatch("[0-9a-f]{40}", p.get("after") or "") or p["after"] != p.get("candidate")):
                gap(p, "invalid landing or queue shard path")
                continue
            if path in selected and selected[path]["id"] != p["id"]:
                gap(p, "immutable queue shard changed again")
                continue
            selected[path] = p

    if not selected:
        if cache is not None:
            cache.clear()
        return answer
    if recorded is None:
        recorded = history.read(sources=SOURCE)
    existing = {r["key"]: r for r in recorded if r["source"] == SOURCE}
    paths = sorted(selected)
    if cache is not None:
        # Recheck the admitted path inventory and the complete destination
        # projection at every poll. A changed shard set requires a fresh
        # chronological replay, even for an older path landed out of order.
        source = key([(path, selected[path]["repository"], selected[path]["id"], selected[path]["after"])
                      for path in paths])
        if not answer["gaps"] and cache.get("source") == source and cache["destination"] == _pin(existing):
            return dict(answer, checked=cache["checked"], skipped=cache["skipped"], cached=True)
        cache.clear()
    tree, prior, seen = _Local(authority.root), {}, set()
    legacy = {pair["note"]["path"]: pair["note"]["sha256"] for pair in queue_history.PAIRS.values()}
    notes = {}
    for start in range(0, len(paths), PAGE):
        page = [(selected[path], path) for path in paths[start:start + PAGE]]
        files = _read(tree, page)
        rows = []
        for p, path in page:
            try:
                raw = next(files)
            except (OSError, ValueError, subprocess.SubprocessError, StopIteration):
                gap(p, "queue inventory unavailable")
                continue
            if raw is None:
                gap(p, "missing, nonregular or oversized queue shard")
                continue
            try:
                row = _item(p, path, raw, prior, seen, notes)
                if row is None:
                    answer["skipped"] += 1
                    continue
                old = existing.get(row["key"])
                if old and any(old[k] != v for k, v in row.items()):
                    raise ValueError("different prior occurrence")
                if legacy.get(path) == row["data"]["journalSha256"]:
                    notes[path] = json.loads(raw)
            except (KeyError, ValueError, TypeError, AttributeError, RecursionError, IndexError, state.Problem):
                gap(p, "invalid queue audit evidence")
                continue
            answer["checked"] += 1
            if not old:
                rows.append(row)
        if rows:
            answer["added"] += len(history.append_batches(rows))
            existing.update((r["key"], r) for r in rows)
    if cache is not None and not answer["gaps"]:
        cache.update(source=source, destination=_pin(existing),
                     checked=answer["checked"], skipped=answer["skipped"])
    return answer
