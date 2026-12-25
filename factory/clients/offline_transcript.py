"""Private replay of verified offline worker cuts. No launch, discovery or publication."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import stat
import uuid

from factory.base.problem import Problem
from factory.clients import offline_usage, transcript_rows
from factory.clients.continuity import FAILED, digest, require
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


def capture(binding, checkpoint, evidence, *, active, call=None, session_tokens=None, failure=None):
    """Called under the native binding lock, only after verifying the transport snapshot."""
    record = binding.record
    pending = record["pending"]
    require(record["state"] == "pending" and pending, "no active offline delivery")
    history = cuts(record)
    prior = history[-1] if history else None
    require(failure is None or (failure in FAILED and not active), "invalid offline failure boundary")
    phase = failure or ("running" if active else "settled")
    same = prior and (prior["attempt"], prior["phase"]) == (pending["attempt"], phase)
    next_call = same and active and call and prior.get("activeCall") != digest(call)
    if next_call:
        require(all(c.get("activeCall") != digest(call) for c in history if c["attempt"] == pending["attempt"]),
                "repeated offline tool")
        same = False
    require(not active or pending["operation"] == "prompt", "compaction cannot have a running tool")
    if same:
        require(prior["nativeCheckpoint"] == digest(checkpoint), "conflicting transcript checkpoint")
    elif prior:
        require((prior["phase"] == "running" and (not active or next_call) and prior["attempt"] == pending["attempt"])
                or (prior["phase"] in ("settled", *FAILED) and prior["attempt"] != pending["attempt"]
                    and prior["nativeCheckpoint"] == digest(record["checkpoint"])), "unexpected transcript transition")
    if record["client"] == "opencode":
        path = binding.path.with_suffix(".opencode.jsonl")
        position = opencode_transcript.append(path, record["trace"], checkpoint, evidence, prior, active=active)
    else:
        require(record["client"] == "pi", "unsupported transcript client")
        position = pi_transcript.checkpoint(record, checkpoint, evidence)
    data = dict(position, attempt=pending["attempt"], operation=pending["operation"],
                phase=phase, nativeCheckpoint=digest(checkpoint))
    if active and call:
        data["activeCall"] = digest(call)
        # Only at this point do we have the native call that names both
        # the host's dispatch and the private transcript's tool block.
        # An older cut stays byte-for-byte unchanged on repeated capture.
        if not same or "workerCall" in prior:
            data["workerCall"] = digest([pending["attempt"], call])
            data["streamCall"] = digest(transcript_rows.key(record["trace"], record["client"], "tool", call))
    if isinstance(session_tokens, dict) and record["client"] == "opencode" and not active:
        usage = offline_usage.counters(dict(tokens=session_tokens), "opencode")
        data["sessionUsage"] = {k: v for k, v in usage.items() if k.endswith("_tokens") and k != "reported_total_tokens"}
        data["sessionUsage"]["reasoning_output_tokens"] = usage["output_tokens_details"]["thinking_tokens"]
    if same:
        require(data == {k: v for k, v in prior.items() if k != "id"}, "conflicting offline transcript observation")
        return prior
    if prior:
        # Pi can settle a cancellation or refuse compaction without appending an entry.
        unchanged = (failure and (prior["phase"] == "running" or pending["operation"] == "compact")
                     and record["client"] == "pi"
                     and prior["nativeCheckpoint"] == data["nativeCheckpoint"])
        require(position["bytes"] > prior["bytes"] or unchanged, "offline transcript did not advance")
    item = dict(data, id=identifier(record, prior["id"] if prior else None, data))
    binding.save(transcript=[*history, item])
    return item


class Recorder:
    """A failed optional observation must never retry a model turn or invalidate its outcome."""
    def __init__(self, binding):
        self.binding = binding
        self.gap = binding.record.get("transcriptGap", False)

    def __call__(self, checkpoint, evidence, *, active, call=None, session_tokens=None, failure=None):
        if self.gap:
            return
        try:
            capture(self.binding, checkpoint, evidence, active=active, call=call, session_tokens=session_tokens, failure=failure)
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


def replay(store, record, number=None, *, prefixes=()):
    """Open exactly one saved prefix. Later appends cannot change a previous cut."""
    cut = selected_cut(record, number)
    path = source(store, record)
    require(path == path.resolve() and path.is_file(), "missing or moved offline transcript")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), "invalid offline transcript file")
        raw = stream.read(cut["bytes"])
    require(len(raw) == cut["bytes"] and sha256(raw) == cut["sha256"], "changed offline transcript prefix")
    if prefixes:
        # Check all running prefixes in one pass over the terminal bytes.
        start, total = 0, hashlib.sha256()
        for prefix in prefixes:
            end = prefix["bytes"]
            require(type(end) is int and start < end <= len(raw), "unordered worker checkpoints")
            total.update(memoryview(raw)[start:end])
            require(total.hexdigest() == prefix["sha256"], "changed running checkpoint")
            start = end
    if record["client"] == "opencode":
        return cut, opencode_transcript.read(raw, record["trace"], opencode_transcript.recover_usage(store, record))
    return cut, pi_transcript.read(raw, record, cut["leaf"])


def verified(client, trace, cwd, state, number, *, expected=None):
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
        if expected is not None:
            require(all(bound.get(k) == v for k, v in expected.items()), "different offline worker delivery")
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
            phases = (delivery.get("phase", "settled"),) if ready else ("running", *FAILED)
            if ready:
                require(phases[0] in ("settled", *FAILED), "invalid offline terminal phase")
            require(cut["attempt"] == delivery["attempt"] and cut["phase"] in phases,
                    "latest offline transcript is incomplete")
            if ready:
                require(cut["nativeCheckpoint"] == digest(record["checkpoint"]), "changed transcript history")

        def validate():
            require(path.read_bytes() == host and private.read_bytes() == raw, "offline transcript advanced during inspection")

        return store, record, cut, validate
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, OverflowError):
        raise Problem("offline transcript could not be verified") from None


def context_size(rows, cut):
    """The last answer alone determines handover size. Never fall back to an older step."""
    if cut["phase"] != "settled" or cut["operation"] == "compact":
        return None
    last = next((row for row in reversed(rows) if row.get("usageKind") == "assistant"), None)
    if not last:
        return None
    usage = (last.get("message") if last["type"] == "assistant" else last)["usage"]
    # Reasoning is already included in output. All four categories must be known.
    return offline_usage.total(offline_usage.count(usage.get(field)) for field in (
        "input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens")) or None


def accounting(store, record, cut, history):
    """The previous completed request delimits this one. Running cuts are overlapping views."""
    pricing = offline_usage.prices()
    checks = record["transcript"]
    before = checks.index(cut)
    while before and checks[before - 1]["attempt"] == cut["attempt"]:
        before -= 1
    start = len(replay(store, record, before)[1].history) if before else 0
    running = cut["phase"] == "running"
    turn = offline_usage.summarize(history[start:], pricing, running=running)
    totals = offline_usage.summarize(history, pricing, running=running, native=cut.get("sessionUsage"))
    ends = (e for e in turn_events(history[start:], cut) if e["type"] == "tool_end")
    results = []
    for e in sorted(ends, key=lambda event: event["call"]):
        result = dict(status=e["status"], exit_code=e["exit"])
        # If a stop left an earlier call open, the position in this list
        # alone would assign this result to the wrong command.
        if e["call"] != len(results) + 1:
            result["call"] = e["call"]
        results.append(result)
    return dict(turn=turn, totals=totals, tool_results=results, contextTokens=context_size(history[start:], cut),
                compactedSince=cut["phase"] == "settled" and cut["operation"] == "compact")


def result_fields(client, trace, cwd, state, attempt):
    """A missing observation must never borrow the last successful attempt's totals."""
    empty = dict(usage=None, turn_cost_usd=None, total_cost_usd=None)
    try:
        store, record, cut, validate = verified(client, trace, cwd, state, None)
        if cut["attempt"] != attempt:
            return empty
        _, view = replay(store, record)
        measure = accounting(store, record, cut, view.history)
        validate()
        turn = measure["turn"]
        usd = turn["cost_usd"]
        return dict(usage=turn["usage"], turn_cost_usd=usd, total_cost_usd=usd,
                    tool_results=measure["tool_results"],
                    known_usage=turn["known_usage"], steps_without_usage=turn["steps_without_usage"],
                    incomplete_steps=turn["incomplete_steps"],
                    reported_cost_usd=turn["reported_cost_usd"], reported_cost_source=turn["reported_cost_source"],
                    estimated_cost_usd=turn["estimated_cost_usd"], unpriced_calls=turn["unpriced_calls"],
                    usage_issues=turn["issues"])
    except (Problem, OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError):
        return empty


def describe(client, trace, cwd, state, number=None):
    """Expose counts and opaque checkpoints only, including while the host holds the launch lock."""
    store, record, cut, validate = verified(client, trace, cwd, state, number)
    try:
        _, view = replay(store, record, number)
        measured = accounting(store, record, cut, view.history)
        validate()
        return dict(schema=VERSION, session=trace, client=client, cut=number or len(record["transcript"]),
                    cuts=len(record["transcript"]), phase=cut["phase"], operation=cut["operation"],
                    id=cut["id"], bytes=cut["bytes"], sha256=cut["sha256"], gap=bool(record.get("transcriptGap")),
                    historyRecords=len(view.history), contextRecords=len(view.context),
                    compactions=sum(r.get("subtype") == "compact_boundary" for r in view.history), **measured)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, OverflowError):
        raise Problem("offline transcript could not be verified") from None


def turn_events(history, cut):
    """Only counts, ordinals and recognized outcomes cross the stream boundary."""
    phase = cut["phase"]
    require(phase in ("running", "settled", *FAILED) and cut["operation"] in ("prompt", "compact"),
            "unknown worker phase")
    data = offline_usage.summarize(history, {"models": {}}, running=phase == "running")
    usage = dict(data["usage"], **{k: data[k] for k in ("known_usage", "steps", "steps_without_usage",
                                                      "incomplete_steps", "reported_cost_usd")})
    usage["provider_cost_usd"] = data["reported_cost_usd"] if data["reported_cost_source"] == "provider" else None
    yield dict(type="turn_start", operation=cut["operation"], usage=usage)
    calls = {}
    opened = 0
    for row in history:
        blocks = row.get("message", {}).get("content")
        if not isinstance(blocks, list):
            continue
        for block in blocks:
            if block["type"] == "tool_use":
                require(block["name"] == "Bash" and block["id"] not in calls, "ambiguous worker tool")
                opened += 1
                calls[block["id"]] = opened
                yield dict(type="tool_start", call=opened)
            if block["type"] == "tool_result":
                call = calls.pop(block["tool_use_id"])
                code = block.get("exit_code")
                require(type(block["is_error"]) is bool and (code is None or type(code) is int), "invalid worker result")
                cancelled = block.get("is_cancelled", False)
                require(type(cancelled) is bool and (not cancelled or block["is_error"]), "invalid cancellation")
                yield dict(type="tool_end", call=call, exit=code,
                           status="cancelled" if cancelled else "failed" if block["is_error"] else "completed")
    require(not calls or phase != "settled", "missing completed worker result")
    yield dict(type="turn_end", phase=phase)


def event_stream(client, trace, cwd, state, number=None, last_turn=False):
    """Export the verified chronology offline, or only its last request. Exclude intermediate
    snapshots of the same request. ITL records a turn's opaque digest for one invocation only."""
    store, record, cut, validate = verified(client, trace, cwd, state, number)
    selected = record["transcript"][:number]
    body, before, seen = [], [], set()
    try:
        for i, boundary in enumerate(selected, 1):
            attempt = boundary["attempt"]
            if i < len(selected) and selected[i]["attempt"] == attempt:
                require(boundary["phase"] == "running", "overlapping settled worker turns")
                continue
            require(attempt not in seen, "repeated worker delivery")
            seen.add(attempt)
            if last_turn and attempt != cut["attempt"]:
                if selected[i]["attempt"] == cut["attempt"]:
                    _, previous = replay(store, record, i)
                    before = previous.history
                continue
            _, view = replay(store, record, i)
            start = len(before)
            require(view.history[:start] == before, "worker history changed between cuts")
            events = [*turn_events(view.history[start:], boundary)]
            events[0]["turn"] = digest(["worker turn", trace, attempt])
            body.extend(events)
            before = view.history
        validate()
        payload = "".join(json.dumps(event, allow_nan=False, separators=(",", ":")) + "\n" for event in body)
        header = dict(type="itl-offline-stream", version=1, client=client, turns=1 if last_turn else len(seen),
                      sha256=sha256(payload.encode()), checkpoint=cut["id"])
        return json.dumps(header, separators=(",", ":")) + "\n" + payload
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, OverflowError):
        raise Problem("offline worker stream could not be verified") from None


def worker_checkpoint(client, trace, cwd, state, *, number, attempt, prompt, thread, commands, tools):
    """Bind just the host's observed calls to this verified, terminal worker prompt."""
    from factory.clients.offline_policy import CHECK
    expected = dict(attemptId=attempt, attempts=number, promptSha256=prompt, thread=thread,
                    commands=commands, operation="prompt")
    store, record, cut, validate = verified(client, trace, cwd, state, None, expected=expected)
    require(cut["operation"] == "prompt" and cut["attempt"] == attempt and cut["phase"] in ("settled", *FAILED)
            and 0 < len(tools) == len(commands) <= 256 and all(c in ("ok", "fail") for c in commands),
            "incomplete worker prompt")
    cuts_before = len(record["transcript"]) - len(tools) - 1
    require(cuts_before >= 0 and all(item["attempt"] != attempt for item in record["transcript"][:cuts_before]),
            "wrong worker checkpoint count")
    running = record["transcript"][cuts_before:-1]
    require(len({step["activeCall"] for step in running}) == len(tools)
            and all(step["attempt"] == attempt and step["phase"] == "running" and step["operation"] == "prompt"
                    for step in running), "unmatched running calls")
    _, view = replay(store, record, prefixes=running)
    start = len(replay(store, record, cuts_before)[1].history) if cuts_before else 0
    uses = []
    for row in view.history[start:]:
        require(row.get("subtype") != "compact_boundary", "unexpected worker compaction")
        content = row.get("message", {}).get("content")
        if isinstance(content, list):
            uses.extend(block for block in content if block["type"] == "tool_use")
    require(len(uses) == len(tools), "unmatched worker tool count")
    links, pairs, observed = [], [], set()
    for i, ((call, item), step, block) in enumerate(zip(tools.items(), running, uses, strict=True), 1):
        refs = (item.get("start"), item.get("finish"))
        require(step.get("workerCall") == call and step.get("streamCall") == digest(block["id"])
                and re.fullmatch("[0-9a-f]{64}", call) and block["input"]["command"] == CHECK
                and all(ref and re.fullmatch("[0-9a-f]{32}", ref) for ref in refs)
                and item["status"] in ("completed", "failed"), "unmatched worker tool")
        observed.update(refs)
        links.append(dict(call=call, running=step["id"], start=item["start"], finish=item["finish"]))
        pairs.extend((dict(type="tool_start", call=i), dict(type="tool_end", call=i, status=item["status"], exit=item["exit"])))
    require(len(observed) == 2 * len(tools), "repeated worker observation")
    stream = event_stream(client, trace, cwd, state, last_turn=True)
    header, first, *events = map(json.loads, stream.splitlines())
    require(header["checkpoint"] == cut["id"] and header["turns"] == 1 and first["operation"] == "prompt"
            and first["turn"] == digest(["worker turn", trace, attempt])
            and events == [*pairs, dict(type="turn_end", phase=cut["phase"])], "different exported worker turn")
    validate()
    return dict(client=client, attempt=uuid.UUID(attempt).hex, checkpoint=cut["id"], stream=stream, tools=links)


def provider_prefix(client, trace, cwd, state, number=None):
    """Select the existing CaptureStore's input. No file discovery, launch or unredacted staging copy."""
    from capture_store import ProviderPrefix
    from factory.clients import opencode_client, pi_client

    store, record, cut, validate = verified(client, trace, cwd, state, number)
    path = source(store, record)
    require(path.resolve() == path and path.is_file(), "missing or moved offline transcript")
    modules = (opencode_transcript, opencode_client) if client == "opencode" else (pi_transcript, pi_client)
    files = [Path(__file__), *(Path(m.__file__) for m in (transcript_rows, offline_usage, *modules))]
    recovered = opencode_transcript.recover_usage(store, record) if client == "opencode" else None
    fingerprint = digest([bool(recovered), *(sha256(file.read_bytes()) for file in files)])
    stream = f"{trace}/offline/{client}/" + digest([record["native"], record["build"]])

    def project(rows, cursor):
        if client == "opencode":
            return opencode_transcript.capture_rows(rows, trace, cursor, recovered)
        return pi_transcript.capture_rows(rows, record, cut["leaf"], cursor)

    return ProviderPrefix(path, trace, stream, client, cut["bytes"], cut["sha256"], cut["id"],
                          number or len(record["transcript"]), fingerprint, project, validate)
