"""Private response accounting for supplied, pinned thread readings. No launcher or file access."""
from __future__ import annotations

from hashlib import sha256

if __package__:
    from .itl_jsonl import ReadGap, Reading, _rows
    from .itl_lineage import Thread
    from .itl_session_types import native_handle
else:
    from itl_jsonl import ReadGap, Reading, _rows
    from itl_lineage import Thread
    from itl_session_types import native_handle

_FIELDS = ("input", "cache_read", "cache_write", "output", "reasoning")
_LIMIT = 1 << 63


def _usage(client, samples, gap):
    """Agree on the provider fields first, before conversion can hide a conflict."""
    cache = (("cache_read_input_tokens", "cache_creation_input_tokens") if client == "claude"
             else ("cached_input_tokens", "cache_write_input_tokens"))
    keys = ("input_tokens", *cache, "output_tokens", "reasoning_output_tokens")
    raw, origins, rejected = {}, {}, set()
    for n, source, usage in samples:
        if not isinstance(usage, dict):
            gap(n, "invalid-usage")
            continue
        if not any(key in usage for key in keys):
            gap(n, "missing-usage")
            continue
        for field, key in zip(_FIELDS, keys):
            if key not in usage:
                continue
            value = usage[key]
            if type(value) is not int or not 0 <= value < _LIMIT:
                rejected.add(field)
                gap(n, "invalid-usage")
            elif field in raw and raw[field] != value:
                rejected.add(field)
                gap(n, "conflicting-usage")
            else:
                raw[field] = value
                origins.setdefault(field, set()).add(source)
    counts = {field: v for field, v in raw.items() if field not in rejected}

    def reject(part, whole):
        counts.pop(whole, None)
        counts.pop(part, None)
        gap(samples[-1][0], "invalid-usage")

    if "input" in counts:
        sent = counts.pop("input")
        if client == "claude" and "cache_write" in counts:
            counts["input"] = sent + counts["cache_write"]
            if counts["input"] >= _LIMIT:
                reject("cache_write", "input")
        elif client == "codex" and "cache_read" in counts:
            counts["input"] = sent - counts["cache_read"]
            if counts["input"] < 0:
                reject("cache_read", "input")
    for part, whole in (("cache_write", "input"), ("reasoning", "output")):
        if part in counts and whole in counts and counts[part] > counts[whole]:
            reject(part, whole)
    sources = sorted({origin for field in counts for origin in origins[field]})
    return dict(source=sources, tokens=counts, missing=[k for k in _FIELDS if k not in counts])


def _interruption(message, n, gap):
    # Empty means no signal. A malformed or conflicting signal must
    # still participate when another chunk gives a definite answer.
    flags = set()
    if "interrupted" in message:
        if type(message["interrupted"]) is not bool:
            gap(n, "invalid-interruption")
            return {None}
        flags.add(message["interrupted"])
    reason = message.get("stop_reason")
    if reason in ("cancelled", "interrupted"):
        flags.add(True)
    elif reason in ("end_turn", "tool_use", "max_tokens", "stop_sequence"):
        flags.add(False)
    elif reason is not None:
        gap(n, "invalid-interruption")
        return {None}
    if len(flags) > 1:
        gap(n, "conflicting-interruption")
        return {None}
    return flags


def responses(thread: Thread, data: bytes) -> dict:
    """Project every complete row of this cut. Refresh by replacement, never by adding two views."""
    if type(thread) is not Thread or type(data) is not bytes:
        raise ValueError("expected a thread reading and immutable bytes")
    pin = thread._reading
    if (type(pin) is not Reading or type(pin.pending_bytes) is not int or pin.pending_bytes < 0
            or type(pin.offset) is not int or pin.offset < 0 or type(thread.copied) is not int
            or not 0 <= thread.copied <= pin.snapshot.rows
            or data.count(b"\n", 0, pin.offset) != pin.snapshot.rows
            or len(data) != pin.offset + pin.pending_bytes or data.rfind(b"\n") + 1 != pin.offset
            or sha256(memoryview(data)[:pin.offset]).hexdigest() != pin.sha256):
        raise ReadGap("different-cut")
    snapshot = thread.snapshot
    client, session = snapshot.client, snapshot.session
    gaps = [dict(row=n, why=reason) for n, reason in snapshot.gaps]
    totals, messages, effects, owners = [], {}, {}, {}
    result = dict(version="responses/v1", stream=thread.stream, thread=thread.thread, cut=thread.cut,
                  responses=[], effects=[], totals=totals, gaps=gaps)
    if any(why in ("different-session", "uncertain-history") for _, why in snapshot.gaps):
        return result

    def gap(row, why):
        gaps.append(dict(row=row, why=why))

    absent = object()
    missing = set()

    def record(number, name, origin, usage=absent, *, states=(), call=None):
        response = native_handle("response", session, name)
        if call:
            owners.setdefault(call, set()).add(response)
        if not response:
            gap(number, "missing-response")
            return None
        item = messages.setdefault(response, dict(id=response, rows=[], calls=[], samples=[], states=set()))
        item["rows"].append(number)
        item["states"].update(states)
        if usage is not absent:
            item["samples"].append((number, origin, usage))
        elif origin == "codex-response":
            gap(number, "missing-usage")
            missing.add(response)
        return response

    observations = {(o.row, o.block): o for o in snapshot.observations if o.phase in ("start", "effect")}
    for n, row in enumerate(_rows(data, 0, pin.offset), 1):
        if n <= thread.copied or not isinstance(row, dict):
            continue
        kind = row.get("type")
        if client == "claude":
            msg = row.get("message")
            if kind != "assistant" or not isinstance(msg, dict) or msg.get("role", "assistant") != "assistant":
                continue
            if not isinstance(msg.get("content"), (str, list)):
                continue
            state = _interruption(msg, n, gap)
            response = record(n, msg.get("id"), "claude-message", msg.get("usage", absent), states=state)
            blocks = msg.get("content")
            for block in range(1, len(blocks) + 1) if isinstance(blocks, list) else ():
                op = observations.get((n, block))
                if op:
                    owners.setdefault(op.call, set()).add(response)
            continue

        payload = row.get("payload")
        if not isinstance(payload, dict):
            continue
        rid, sub = payload.get("response_id"), payload.get("type")
        if kind == "token_usage_record":
            record(n, rid, "codex-response", payload.get("usage", absent))
        elif kind == "response_item" and (sub in ("function_call", "custom_tool_call", "reasoning") or
                                          sub == "message" and payload.get("role") == "assistant"):
            call = None
            if sub in ("function_call", "custom_tool_call"):
                call = native_handle("call", session, payload.get("call_id"))
                if not call:
                    gap(n, "missing-call")
            record(n, rid, "codex-item", call=call)
        elif kind == "event_msg" and sub == "turn_aborted":
            if rid is None:
                gap(n, "unbound-interruption")
            else:
                record(n, rid, "codex-interruption", states=(True,))
        elif kind == "event_msg" and sub == "token_count":
            info = payload.get("info")
            if not isinstance(info, dict) or not ("total_token_usage" in info or "last_token_usage" in info):
                gap(n, "missing-usage")
                continue
            if "total_token_usage" in info:
                sample = _usage(client, [(n, "codex-conversation", info["total_token_usage"])], gap)
                totals.append(dict(row=n, **sample))
            if "last_token_usage" in info:
                record(n, rid, "codex-last", info["last_token_usage"])
        elif (op := observations.get((n, None))) is not None:
            item = payload["item"]
            call = native_handle("call", session, item.get("call_id"))
            if "response_id" in payload:
                record(n, rid, "codex-effect", call=call)
            effects[n] = call
    for call, ids in owners.items():
        if len(ids) == 1 and None not in ids:
            messages[next(iter(ids))]["calls"].append(call)
        else:
            for ident in ids - {None}:
                gap(messages[ident]["rows"][0], "conflicting-call")

    for item in messages.values():
        states = item.pop("states")
        item["interrupted"] = next(iter(states)) if len(states) == 1 else None
        if len(states) > 1 and None not in states:
            gap(item["rows"][0], "conflicting-interruption")
        samples = item.pop("samples")
        if not samples and item["id"] not in missing:
            gap(item["rows"][0], "missing-usage")
        item["usage"] = _usage(client, samples, gap)
        result["responses"].append(item)

    seen = {}
    for op in observations.values():
        call = op.call if client == "claude" else effects.get(op.row)
        ids = owners.get(call, ())
        response = next(iter(ids)) if len(ids) == 1 else None
        if not call or not response:
            gap(op.row, "unbound-effect")
        if op.call in seen:
            existing = seen[op.call]
            if existing["call"] != call or existing["response"] != response:
                existing.update(call=None, response=None)
            gap(op.row, "repeated-effect")
            continue
        seen[op.call] = dict(id=op.call, row=op.row, block=op.block, call=call, response=response)
        result["effects"].append(seen[op.call])
    gaps.sort(key=lambda gap: gap["row"])
    return result
