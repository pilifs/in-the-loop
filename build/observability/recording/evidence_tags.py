"""Tag verified ITL pages. Tags are hints, never proof.

    update(folder / "tags.json", [("worker", history, copy, head)], rules=rule_path)

Use a private report folder outside the snapshots. Copy the 0600 file into
another private report folder to advance the same streams. The verified
journal cursors work across relocated copies. Start a fresh file to change
scope or policy. The checksum detects damage, it does not authenticate a file.
A copy of a live file can resume offline using the same verified stream IDs
and cursors. Live inode checks only apply while following live worktrees.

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
NATIVE = ("native/codex", "native/claude", "native/agy")
NATIVE_TAGS = {"SessionStarted": "native-session-started", "PromptSubmitted": "native-prompt",
               "TurnInterrupted": "turn-interrupted", "TurnStopped": "native-turn-stopped",
               "SessionEnded": "native-session-ended", "ToolStarted": "native-tool-started",
               "TurnFailed": "native-turn-failed", "ModelStarted": "native-model-started",
               "ModelFinished": "native-model-finished", "SubagentStarted": "native-subagent-started",
               "SubagentStopped": "native-subagent-stopped", "CompactionStarted": "compaction-started",
               "CompactionFinished": "compaction-finished"}
ADVISORY = ("declared", "agent", "diagnostic")
CLIENTS = ("agent-client/agy", "agent-client/codex", "agent-client/claude")
STREAMS = ("agy-stream", "codex-exec", "claude-stream", "opencode-stream", "pi-stream")


class TagError(ValueError):
    """Fixed diagnostics that contain no event or operator content."""


def _require(ok, message):
    if not ok:
        raise TagError(message)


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


def _loop_tag(kind, data):
    """Use the loop's closed vocabulary. A tag never establishes an event's binding."""
    import loop_events

    try:
        if kind == "CycleDecision":
            basis, decision = data["basis"], data["decision"]
            loop_events.check_decision(data["cycle"], basis, decision, data["committed"])
            return "cycle-not-asked" if basis == "count" else f"cycle-{basis}-{decision}"
        if kind == "CompactionPolicy":
            loop_events.check_compaction(data["cycle"], data["client"], data["outcome"])
            return "compaction-" + data["outcome"]
        if kind == "LoopTurnResult" and data.get("outcome") in ("completed", "failed", "unknown"):
            return "loop-turn-" + data["outcome"]
    except (KeyError, TypeError, ValueError):
        return None


def _default(row):
    source, kind, data = row["source"], row["kind"], row["data"]
    if row["version"] != 1:
        return
    if source == "feature-loop":
        return _loop_tag(kind, data)
    if source == "agent-client/claude" and kind in ("TurnProgress", "LaunchPolicy"):
        import client_events
        if kind == "TurnProgress" and client_events.valid_progress(row):
            return "claude-progress"
        if kind == "LaunchPolicy" and data.get("permissionMode") == "auto" and client_events.valid_claude_policy(row):
            return "claude-permission-auto"
    if source == "claude-stream" and kind == "TurnObserved":
        import client_events
        if row.get("stdout") and client_events.observed_claude(row, row["stdout"]):
            return "claude-stream-observed"
    if source == "managed-recording" and kind == "ManagedRecordingGap":
        return "recording-gap"
    if source in ("jobs/direct", "jobs/batch") and kind == "JobResolved" and data.get("file_action") == "reuse":
        return "job-reuse"
    if source.startswith("java/") and kind == "PlanCheckBlocked":
        return "plan-blocked"
    if source == "job-attempts/direct" and kind == "JobSubmissionAttempted":
        return "job-submission-attempted"
    if source == "job-attempts/batch" and kind == "BatchSubmissionAttempted":
        return "batch-submission-attempted"
    if source in NATIVE and kind in NATIVE_TAGS:
        return NATIVE_TAGS[kind]
    if source in CLIENTS + STREAMS + NATIVE and kind == "ToolFinished":
        if data.get("status") == "cancelled":
            return "tool-cancelled"
        if data.get("status") == "failed" or (type(data.get("exit")) is int and data["exit"] != 0):
            return "tool-failed"
        if source in NATIVE:
            return "native-tool-completed" if data.get("status") == "completed" else "native-tool-unknown"
    if source in CLIENTS and kind in ("LaunchFailed", "ContextSelected", "ThreadBound"):
        return {"LaunchFailed": "launch-failed", "ContextSelected": "turn-selected",
                "ThreadBound": "thread-bound"}[kind]
    if source.startswith("collector/") and kind == "JobCollected":
        return "job-collected"
    if source.startswith("writer/") and kind in ("ViewPublished", "CommitLanded", "SubmissionSatisfied"):
        return {"ViewPublished": "view-published", "CommitLanded": "commit-landed",
                "SubmissionSatisfied": "submission-satisfied"}[kind]
    if source.startswith("writer-state/"):
        if kind == "WriterScanCompleted":
            return "writer-scan"
        if kind == "CommandStateObserved" and data.get("state") == "launch_unknown":
            return "launch-unknown"
        if kind == "DeliveryStateObserved" and data.get("state") in ("retry", "blocked", "waiting"):
            return "delivery-" + data["state"]
        if kind == "SubmissionStateObserved" and data.get("state") in ("blocked", "stale", "superseded"):
            return "submission-" + data["state"]
    if source.startswith("writer-review/") and kind == "AcceptedReviewChecked":
        if data.get("projection") in ("java", "pins-only"):
            return "review-" + data["projection"]
    if source == "queue-lifecycle" and kind == "QueueTransitionRecorded":
        return "queue-transition"
    if source.startswith("runner-admission/") and kind == "JobAdmissionRefused":
        return "admission-refused"
    if source.startswith("runner-attempts/"):
        if kind == "RunnerAttemptInterrupted":
            return "runner-interrupted"
        if kind == "RunnerAttemptFinished" and data.get("status") in (
                "passed", "failed", "error", "cancelled", "timeout", "out-of-memory"):
            return "runner-" + data["status"]
        if kind == "RunnerAttemptObserved" and data.get("capture") == "failed":
            return "runner-capture-failed"
    if source == "plan-attempts" and kind == "PlanOperationFinished" and data.get("outcome") in (
            "checked", "applied", "blocked", "rejected", "failed"):
        return "plan-operation-" + data["outcome"]
    if source == "test-runs" and kind == "TestRunFinished":
        if data.get("outcome") == "failed/incomplete":
            return "test-run-incomplete"
        if data.get("outcome") in ("clean-pass", "verified-retry"):
            return "test-run-" + data["outcome"]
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
                       "PlanCheckBlocked", "ToolStarted", "ToolFinished", "ContextSelected", "ClientAttempt",
                       "JobSubmissionAttempted", "BatchSubmissionAttempted", "PlanOperationAttempted",
                       "PlanOperationFinished", "TestRunRequested", "TestRunFinished", "WriterScanCompleted",
                       "DeliveryStateObserved", "CommandStateObserved", "SubmissionStateObserved",
                       "AcceptedReviewChecked", "QueueTransitionRecorded", "JobAdmissionRefused", "RunnerAttemptInterrupted",
                       "RunnerAttemptFinished", "RunnerAttemptObserved", "CycleDecision", "CompactionPolicy",
                       "LoopTurnResult", "TurnProgress", "LaunchPolicy", "TurnObserved", *NATIVE_TAGS):
        result["kind"] = row["kind"]
    for name, choices in (("tool", ("file_read", "command_execution", "file_change", "manage_task", "web_search", "mcp_tool_call")),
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


def _load(directory, name, policy, streams, stores):
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    except FileNotFoundError:
        return {}, [], None
    with os.fdopen(fd, "rb") as source:
        info = os.fstat(fd)
        _require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and info.st_nlink == 1
                 and stat.S_IMODE(info.st_mode) == 0o600, "expected an owner-only tag file")
        state = json.load(source, object_pairs_hook=_object)
    _require(isinstance(state, dict) and state.keys() - {"liveStores"} == {"schema", "cursors", "policy", "tags", "sha256"}
             and state["schema"] == SCHEMA, "unknown tag state")
    digest = state.pop("sha256")
    _require(digest == hashlib.sha256(_encode(state)).hexdigest(), "damaged tag state")
    if "liveStores" in state:
        saved = state["liveStores"]
        _require(isinstance(saved, dict) and saved.keys() == streams and all(map(_head, saved.values())),
                 "invalid saved stream identities")
        _require(stores is None or saved == stores, "live journal replaced, use a fresh file")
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


def update(path, histories, *, rules=None, callback=None, callback_version=None, agent=None, agent_version=None,
           live_guard=None):
    """Advance all (stream, Events, offline directory, pinned head) tuples together.

    Only evidence_follow supplies live_guard. Live streams take their pin from
    the first page. A cached pin can skip an unchanged source after validation.
    """
    path = Path(path).absolute()
    inputs = {}
    for stream, history, offline, pin in histories:
        _require(isinstance(stream, str) and stream.strip() and stream not in inputs, "expected distinct streams")
        if live_guard is None:
            _require(_head(pin) and offline and not path.resolve().is_relative_to(Path(offline).resolve()),
                     "expected pinned snapshots outside the tag output")
        else:
            _require(offline is None and (pin is None or _head(pin)), "expected a live history")
        inputs[stream] = history, offline, pin
    _require(inputs and path.parent.resolve() == path.parent, "expected report folder and histories")
    rules, digest = _rules(rules)
    for func, version in ((callback, callback_version), (agent, agent_version)):
        _require((func is None and version is None) or (callable(func) and _label(version)),
                 "each supplied tagger requires a version")
    # A v5 cursor can already be past untagged OpenCode and Pi tool events.
    policy = dict(builtin="v6", loop="v1", rules=digest, callback=callback_version, agent=agent_version)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(directory)
        _require(info.st_uid == os.getuid() and not info.st_mode & 0o077, "expected a private report folder")
        fcntl.flock(directory, fcntl.LOCK_EX | fcntl.LOCK_NB)
        stores = None if live_guard is None else live_guard()
        cursors, tags, previous = _load(directory, path.name, policy, inputs.keys(), stores)
        for stream, (history, offline, pin) in inputs.items():
            after, through = cursors.get(stream), None
            if stores is not None and pin is not None and pin == after:
                continue
            # ITL checks the saved boundary belongs to this history at or
            # before pin, even on a no-op refresh of a relocated snapshot.
            for page in history.pages(offline=offline, at=pin, after=after):
                if pin is None:
                    pin = page["head"]
                    _require(_head(pin), "expected an initialized journal")
                _require(through != pin and page["head"] == pin and _head(page["through"])
                         and (after != pin or not page["events"]), "inconsistent tag page")
                through = page["through"]
                for row in page["events"]:
                    for origin, label in _classify(stream, row, rules, callback, agent):
                        tags.append(dict(stream=stream, event=row["id"], origin=origin, tag=label, advisory=origin in ADVISORY))
            _require(through is not None and through == pin, "incomplete tag stream")
            cursors[stream] = pin
        # Stable across a single replay and several incremental passes.
        tags.sort(key=lambda tag: tag["stream"])
        state = dict(schema=SCHEMA, policy=policy, cursors=cursors, tags=tags)
        if live_guard is not None:
            _require(live_guard() == stores, "live journal changed identity during projection")
            state["liveStores"] = stores
        state["sha256"] = hashlib.sha256(_encode(state)).hexdigest()
        if state["sha256"] != previous:
            _save(directory, path.name, state)
        return state
    finally:
        os.close(directory)
