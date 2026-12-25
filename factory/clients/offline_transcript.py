"""Private replay of verified offline worker cuts. No launch, discovery or publication."""
from __future__ import annotations

import json
import os
from pathlib import Path
import stat
import uuid

from factory.base.problem import Problem
from factory.clients.continuity import digest, require
from cache_files import sha256
import opencode_transcript
import pi_transcript

VERSION = "itl-offline-transcript/v1"


def identifier(record, prior, data):
    return digest([VERSION, record["trace"], record["client"], record["build"], record["native"], prior, data])


def cuts(record):
    history = record.get("transcript", [])
    previous = None
    for item in history:
        data = {k: v for k, v in item.items() if k != "id"}
        require(item["id"] == identifier(record, previous, data), "inconsistent offline transcript checkpoint")
        previous = item["id"]
    return history


def capture(binding, checkpoint, evidence, *, active):
    """Called under the native binding lock, only after verifying the transport snapshot."""
    record = binding.record
    pending = record["pending"]
    require(record["state"] == "pending" and pending, "no active offline delivery")
    history = cuts(record)
    prior = history[-1] if history else None
    phase = "running" if active else "settled"
    same = prior and (prior["attempt"], prior["phase"]) == (pending["attempt"], phase)
    require(not active or pending["operation"] == "prompt", "compaction cannot have a running tool")
    if same:
        require(prior["nativeCheckpoint"] == digest(checkpoint), "conflicting transcript checkpoint")
    elif prior:
        require((prior["phase"] == "running" and not active and prior["attempt"] == pending["attempt"])
                or (prior["phase"] == "settled" and prior["attempt"] != pending["attempt"]
                    and prior["nativeCheckpoint"] == digest(record["checkpoint"])), "unexpected transcript transition")
    if record["client"] == "opencode":
        path = binding.path.with_suffix(".opencode.jsonl")
        position = opencode_transcript.append(path, record["trace"], checkpoint, evidence, prior, active=active)
    else:
        require(record["client"] == "pi", "unsupported transcript client")
        position = pi_transcript.checkpoint(record, checkpoint, evidence)
    data = dict(position, attempt=pending["attempt"], operation=pending["operation"],
                phase=phase, nativeCheckpoint=digest(checkpoint))
    if same:
        require(data == {k: v for k, v in prior.items() if k != "id"}, "conflicting offline transcript observation")
        return prior
    if prior:
        require(position["bytes"] > prior["bytes"], "offline transcript did not advance")
    item = dict(data, id=identifier(record, prior["id"] if prior else None, data))
    binding.save(transcript=[*history, item])
    return item


class Recorder:
    """A failed optional observation must never retry a model turn or invalidate its outcome."""
    def __init__(self, binding):
        self.binding = binding
        self.gap = binding.record.get("transcriptGap", False)

    def __call__(self, checkpoint, evidence, *, active):
        if self.gap:
            return
        try:
            capture(self.binding, checkpoint, evidence, active=active)
        except (Problem, OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, OverflowError):
            self.gap = True
            self.binding.save(transcriptGap=True)


def source(store, record):
    if record["client"] == "opencode":
        return store / "bindings" / (record["trace"] + ".opencode.jsonl")
    # Translate only the exact authorized virtual file within the private session store.
    file = Path(record["native"]["file"])
    require(file.is_absolute() and file.parent == Path("/lab/profile/sessions") and file.name not in (".", ".."),
            "invalid Pi transcript location")
    return store / "profile/sessions" / file.name


def selected_cut(record, number):
    history = cuts(record)
    if number is None:
        require(not record.get("transcriptGap"), "offline transcript has a gap")
        number = len(history)
    require(type(number) is int and 0 < number <= len(history), "no such offline transcript checkpoint")
    return history[number - 1]


def projection(raw, record, cut, *, capture=None):
    if record["client"] == "opencode":
        return opencode_transcript.read(raw, record["trace"], capture=capture)
    return pi_transcript.read(raw, record, cut["leaf"], capture=capture)


def replay(store, record, number=None):
    """Open exactly one saved prefix. Later appends cannot change a previous cut."""
    cut = selected_cut(record, number)
    path = source(store, record)
    require(path == path.resolve() and path.is_file(), "missing or moved offline transcript")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), "invalid offline transcript file")
        raw = stream.read(cut["bytes"])
    require(len(raw) == cut["bytes"] and sha256(raw) == cut["sha256"], "changed offline transcript prefix")
    return cut, projection(raw, record, cut)


def verified(client, trace, cwd, state, number):
    """Pin the private binding and selection before opening a source, even on an active turn."""
    from factory.clients.managed_worker import SCHEMA
    state = state.resolve()
    store = state / "offline" / trace
    path = state / (trace + ".json")
    private = store / "bindings" / (trace + ".json")
    try:
        require(client in ("opencode", "pi") and str(uuid.UUID(trace)) == trace, "invalid offline session")
        require(path == path.resolve() and private == private.resolve(), "moved offline transcript binding")
        host = path.read_bytes()
        bound = json.loads(host)
        require(bound["schema"] == SCHEMA and bound["folder"] == str(cwd) and bound["client"] == client
                and bound["session"] == trace and bound["queueEligible"] is False, "wrong offline transcript binding")
        raw = private.read_bytes()
        record = json.loads(raw)
        build = digest([bound["build"], bound["thread"], bound["instructionsSha256"],
                        bound["policy"], bound["sandbox"], bound["skills"]])
        require(record["session"] == record["trace"] == trace and record["client"] == client
                and record["build"] == build and record["cwd"] == "/lab/a" and record["profile"] == "/lab/profile",
                "changed offline transcript identity")
        ready = bound["status"] == "ready"
        if ready:
            require(record["state"] == "ready" and sha256(raw) == bound["checkpoint"],
                    "changed offline binding checkpoint")
        else:
            require(bound["status"] == record["state"] == "pending", "offline transcript needs reconciliation")
        delivery = record["last" if ready else "pending"]
        require(delivery["attempt"] == bound["attemptId"] and delivery["promptSha256"] == bound["promptSha256"]
                and delivery["operation"] == bound["operation"], "unmatched offline transcript attempt")
        cut = selected_cut(record, number)
        if number is None:
            require(cut["attempt"] == delivery["attempt"] and cut["phase"] == ("settled" if ready else "running"),
                    "latest offline transcript is incomplete")
            if ready:
                require(cut["nativeCheckpoint"] == digest(record["checkpoint"]), "changed transcript history")

        def validate():
            require(path.read_bytes() == host and private.read_bytes() == raw, "offline transcript advanced during inspection")

        return store, record, cut, validate
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, OverflowError):
        raise Problem("offline transcript could not be verified") from None


def describe(client, trace, cwd, state, number=None):
    """Expose counts and opaque checkpoints only, including while the host holds the launch lock."""
    store, record, cut, validate = verified(client, trace, cwd, state, number)
    try:
        _, view = replay(store, record, number)
        validate()
        return dict(schema=VERSION, session=trace, client=client, cut=number or len(record["transcript"]),
                    cuts=len(record["transcript"]), phase=cut["phase"], operation=cut["operation"],
                    id=cut["id"], bytes=cut["bytes"], sha256=cut["sha256"], gap=bool(record.get("transcriptGap")),
                    historyRecords=len(view.history), contextRecords=len(view.context),
                    compactions=sum(r.get("subtype") == "compact_boundary" for r in view.history))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, OverflowError):
        raise Problem("offline transcript could not be verified") from None


def provider_prefix(client, trace, cwd, state, number=None):
    """Select the existing CaptureStore's input. No file discovery, launch or unredacted staging copy."""
    from capture_store import ProviderPrefix
    from factory.clients import pi_client, transcript_rows

    store, record, cut, validate = verified(client, trace, cwd, state, number)
    path = source(store, record)
    require(path.resolve() == path and path.is_file(), "missing or moved offline transcript")
    modules = (opencode_transcript,) if client == "opencode" else (pi_transcript, pi_client)
    files = [Path(__file__), Path(transcript_rows.__file__), *(Path(m.__file__) for m in modules)]
    fingerprint = digest([sha256(file.read_bytes()) for file in files])
    stream = f"{trace}/offline/{client}/" + digest([record["native"], record["build"]])

    def project(raw, start):
        rows = []
        projection(raw, record, cut, capture=rows)
        return rows[raw.count(b"\n", 0, start):]

    return ProviderPrefix(path, trace, stream, client, cut["bytes"], cut["sha256"], cut["id"],
                          number or len(record["transcript"]), fingerprint, project, validate)
