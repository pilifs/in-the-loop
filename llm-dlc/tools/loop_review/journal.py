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
