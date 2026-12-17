"""Rebuild v1 journal bytes for verified decisions, in Rust field order."""
import json

from . import digest


def wire(value):
    return json.dumps(value, separators=(",", ":")).encode("ascii")


def append(raw, payload):
    if len(payload) > 16 << 20:
        raise ValueError("journal frame exceeds 16 MiB")
    pin = digest(payload)
    raw.extend(len(payload).to_bytes(4, "little"))
    raw.extend(payload)
    raw.extend(pin.encode("ascii"))
    return pin


def _frame(*lines):
    raw = bytearray()
    append(raw, b"\n".join(map(wire, lines)))
    return bytes(raw)


def delivery_header(review_sha256, width, items):
    identity = dict(stream=review_sha256, revision="delivery/v1", slots=1)
    return _frame(["itl-journal/v1", identity, dict(width=width, items=items)])


def delivery_frame(head: str, position: int, done: int, input: dict) -> bytes:
    """Encode one successful event at its zero-based offset, given the prior acknowledged count."""
    if set(input) == {"Issue"}:
        effects = input["Issue"]
    elif set(input) == {"Acknowledge"}:
        effects = []
        input = dict(Acknowledge=dict(sorted(input["Acknowledge"].items())))
        done += len(input["Acknowledge"])
    else:
        raise ValueError("unexpected delivery input")
    state = dict(acknowledged=done, issued=done + len(effects))
    return _frame([head, position, [dict(run=0, input=input)]], [dict(Ok=None), effects], [0, state])


def delivery_checkpoint(header, size, remote, parent, done, pending):
    """Reference encoding of the engine's single-slot pending snapshot and store cut."""
    count, _ = remote
    rows = [wire(dict(acknowledged=done, issued=done + len(pending)))]
    if pending:
        rows.append(wire(dict(batch=parent, run=0, offset=count - 1, effects=pending)))
    state = b"".join(rows)
    index = wire(dict(format="itl-pending-snapshot/v1", header_sha256=header[-64:].decode("ascii"),
                      head=dict(next=count, sha256=parent), journal_end=size,
                      pages=[[len(row), digest(row)] for row in rows], state_pages=1))
    pin = dict(index_offset=len(state), sha256=digest(index))
    return wire(["itl-delivery-checkpoint/v1", dict(next=count, sha256=remote[1]), parent, pin]) + b"\n" + state + index
