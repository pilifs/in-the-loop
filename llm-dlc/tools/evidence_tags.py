"""Tag a pinned set of ITL snapshots offline. Tags are hints, never proof.

    update(folder / "tags.json", [("worker", history, copy, head)], rules=rule_path)

Use a private report folder outside the snapshots. Copy the 0600 file into
another private report folder to advance the same streams. The verified
journal cursors work across relocated copies. Start a fresh file to change
scope or policy. The checksum detects damage, it does not authenticate a file.

An application may set data.itlTags, for example ["follow-up","hot-path"].
Declarations are advisory. Supply up to eight labels of 1 to 64 ASCII letters,
digits or . _ : - starting with a letter or digit. An invalid list produces
one advisory invalid-declaration flag without retaining its contents.

An optional JSON file adds exact matches on kind, version (default 1),
optional source and a subset of top-level string, integer, boolean or null data fields.

    {"schema":"itl-tag-rules/v1","rules":[
      {"tag":"write","kind":"JobResolved","source":"jobs/direct",
       "data":{"file_action":"write"}}]}

Trusted Python callers can supply callback(stream, copy_of_event) and
callback_version="my-logic-v1". The optional local stand-in agent(metadata)
gets only fixed categories and returns advisory labels. Pass agent_version
with it. Neither function is loaded from a file. Both must be pure, return
lists of at most eight short label strings and change version when their logic
changes. No provider, live journal, handler dispatch or network is required.
"""
from copy import deepcopy
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat


SCHEMA = "itl-evidence-tags/v1"
ADVISORY = ("declared", "agent", "diagnostic")
CLIENTS = ("agent-client/agy", "agent-client/codex", "agent-client/claude")
STREAMS = ("agy-stream", "codex-exec", "claude-stream")


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _label(value):
    return isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:-]{0,63}", value)


def _head(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value)


def _encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _object(pairs):
    item = dict(pairs)
    _require(len(item) == len(pairs), "duplicate key in tag file")
    return item


def _rules(path):
    if path is None:
        return [], None
    raw = Path(path).read_bytes()
    doc = json.loads(raw, object_pairs_hook=_object)
    _require(isinstance(doc, dict) and doc.keys() == {"schema", "rules"} and doc["schema"] == "itl-tag-rules/v1"
             and isinstance(doc["rules"], list), "invalid tag rule file")
    for rule in doc["rules"]:
        _require(isinstance(rule, dict) and rule.keys() <= {"tag", "kind", "version", "source", "data"}
                 and _label(rule.get("tag")) and isinstance(rule.get("kind"), str) and rule["kind"]
                 and isinstance(rule.get("source", "*"), str) and rule.get("source", "*")
                 and type(rule.get("version", 1)) is int and rule.get("version", 1) > 0
                 and isinstance(rule.get("data", {}), dict)
                 and all(v is None or type(v) in (str, bool, int) for v in rule.get("data", {}).values()),
                 "invalid tag rule")
    return doc["rules"], hashlib.sha256(raw).hexdigest()


def _matches(rule, row):
    data = row["data"]
    return (row["version"] == rule.get("version", 1) and row["kind"] == rule["kind"]
            and ("source" not in rule or row["source"] == rule["source"])
            and all(k in data and type(data[k]) is type(v) and data[k] == v for k, v in rule.get("data", {}).items()))


def _default(row):
    source, kind, data = row["source"], row["kind"], row["data"]
    if row["version"] != 1:
        return
    if source in ("jobs/direct", "jobs/batch") and kind == "JobResolved" and data.get("file_action") == "reuse":
        return "job-reuse"
    if source.startswith("java/") and kind == "PlanCheckBlocked":
        return "plan-blocked"
    if source in CLIENTS + STREAMS and kind == "ToolFinished":
        if data.get("status") == "cancelled":
            return "tool-cancelled"
        if data.get("status") == "failed" or (type(data.get("exit")) is int and data["exit"] != 0):
            return "tool-failed"
    if source in CLIENTS and kind in ("LaunchFailed", "ContextSelected", "ThreadBound"):
        return {"LaunchFailed": "launch-failed", "ContextSelected": "turn-selected",
                "ThreadBound": "thread-bound"}[kind]
    if source.startswith("collector/") and kind == "JobCollected":
        return "job-collected"
    if source.startswith("writer/") and kind == "ViewPublished":
        return "view-published"
    if source in CLIENTS and kind == "TurnObservationInterrupted":
        return "turn-interrupted"
    if source in STREAMS and kind == "ToolCaptureFailed":
        return "capture-failed"


def _labels(values):
    return isinstance(values, list) and len(values) <= 8 and all(map(_label, values))


def _metadata(row, category):
    # Give an optional classifier useful context without forwarding arbitrary
    # provider names, event payloads, commands, outputs or argument values.
    result = {"category": category or "other"}
    if row["kind"] in ("JobSubmitted", "BatchSubmitted", "JobResolved", "JobCollected", "PlanChecked",
                       "PlanCheckBlocked", "ToolStarted", "ToolFinished", "ContextSelected", "ClientAttempt"):
        result["kind"] = row["kind"]
    for name, choices in (("tool", ("file_read", "command_execution", "file_change", "web_search")),
                          ("status", ("completed", "cancelled", "failed", "passed"))):
        value = row["data"].get(name)
        if value in choices:
            result[name] = value
    return result


def _classify(stream, row, rules, callback, agent):
    declared = row["data"].get("itlTags", [])
    if _labels(declared):
        for label in dict.fromkeys(declared):
            yield "declared", label
    else:
        yield "diagnostic", "invalid-declaration"
    default = _default(row)
    if default:
        yield "builtin", default
    for index, rule in enumerate(rules, 1):
        if _matches(rule, row):
            yield f"rule:{index}", rule["tag"]
    for origin, function in (("callback", callback), ("agent", agent)):
        if function is None:
            continue
        # No free text, event IDs, source names, private rules or callback
        # results cross the stand-in boundary, even for unfamiliar events.
        labels = (function(stream, deepcopy(row)) if origin == "callback" else
                  function(_metadata(row, default)))
        _require(_labels(labels), "expected up to eight short tag labels")
        for label in dict.fromkeys(labels):
            yield origin, label


def _load(directory, name, policy, streams):
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    except FileNotFoundError:
        return {}, [], None
    with os.fdopen(fd, "rb") as source:
        info = os.fstat(fd)
        _require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and info.st_nlink == 1
                 and stat.S_IMODE(info.st_mode) == 0o600, "expected an owner-only tag file")
        state = json.load(source, object_pairs_hook=_object)
    _require(isinstance(state, dict) and state.keys() == {"schema", "cursors", "policy", "tags", "sha256"}
             and state["schema"] == SCHEMA, "unknown tag state")
    digest = state.pop("sha256")
    _require(digest == hashlib.sha256(_encode(state)).hexdigest(), "damaged tag state")
    cursors, tags = state["cursors"], state["tags"]
    _require(state["policy"] == policy and isinstance(cursors, dict) and cursors.keys() == streams
             and all(map(_head, cursors.values())), "tag scope or policy changed, use a fresh file")
    _require(isinstance(tags, list) and all(
        isinstance(tag, dict) and tag.keys() == {"stream", "event", "origin", "tag", "advisory"}
        and tag["stream"] in streams and _label(tag["origin"]) and _label(tag["tag"])
        and isinstance(tag["event"], str) and re.fullmatch("[0-9a-f]{32}", tag["event"])
        and tag["advisory"] is (tag["origin"] in ADVISORY) for tag in tags), "invalid saved tag")
    return cursors, tags, digest


def _save(directory, name, state):
    temporary = ".tags-" + secrets.token_hex(12)
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=directory)
    try:
        with os.fdopen(fd, "wb") as target:
            os.fchmod(fd, 0o600)
            target.write(_encode(state) + b"\n")
            target.flush()
            os.fsync(fd)
        os.replace(temporary, name, src_dir_fd=directory, dst_dir_fd=directory)
        os.fsync(directory)
    finally:
        try:
            os.unlink(temporary, dir_fd=directory)
        except FileNotFoundError:
            pass


def update(path, histories, *, rules=None, callback=None, callback_version=None, agent=None, agent_version=None):
    """Advance all (stream, Events, offline directory, pinned head) tuples together."""
    path = Path(path).absolute()
    inputs = {}
    for stream, history, offline, pin in histories:
        _require(isinstance(stream, str) and stream.strip() and stream not in inputs and _head(pin)
                 and offline and not path.resolve().is_relative_to(Path(offline).resolve()),
                 "expected distinct pinned snapshots outside the tag output")
        inputs[stream] = history, Path(offline), pin
    _require(inputs and path.parent.resolve() == path.parent, "expected report folder and snapshots")
    rules, digest = _rules(rules)
    for func, version in ((callback, callback_version), (agent, agent_version)):
        _require((func is None and version is None) or (callable(func) and _label(version)),
                 "each supplied tagger requires a version")
    policy = dict(builtin="v1", rules=digest, callback=callback_version, agent=agent_version)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(directory)
        _require(info.st_uid == os.getuid() and not info.st_mode & 0o077, "expected a private report folder")
        fcntl.flock(directory, fcntl.LOCK_EX | fcntl.LOCK_NB)
        cursors, tags, previous = _load(directory, path.name, policy, inputs.keys())
        for stream, (history, offline, pin) in inputs.items():
            after, through = cursors.get(stream), None
            # ITL checks the saved boundary belongs to this history at or
            # before pin, even on a no-op refresh of a relocated snapshot.
            for page in history.pages(offline=offline, at=pin, after=after):
                _require(through != pin and page["head"] == pin and _head(page["through"])
                         and (after != pin or not page["events"]), "inconsistent tag page")
                through = page["through"]
                for row in page["events"]:
                    for origin, label in _classify(stream, row, rules, callback, agent):
                        tags.append(dict(stream=stream, event=row["id"], origin=origin, tag=label, advisory=origin in ADVISORY))
            _require(through == pin, "incomplete tag stream")
            cursors[stream] = pin
        # Stable across a single replay and several incremental passes.
        tags.sort(key=lambda tag: tag["stream"])
        state = dict(schema=SCHEMA, policy=policy, cursors=cursors, tags=tags)
        state["sha256"] = hashlib.sha256(_encode(state)).hexdigest()
        if state["sha256"] != previous:
            _save(directory, path.name, state)
        return state
    finally:
        os.close(directory)
