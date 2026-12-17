"""Offline journal projection of an already authenticated turn selection.

V1 frame JSON follows the Rust struct declaration order. Receipt arrays
contain only positional fields. Neither encoding includes the prompt text.
"""
import json

from . import digest, encode, native

GROUP = 256


def _wire(value):
    return json.dumps(value, separators=(",", ":")).encode("ascii")


def _receipt(head, i, request, outcome, cause, reply):
    effects = [request] if outcome == "fresh" else []
    return digest(encode(["itl-turn-receipt/v1", head, i, request, [outcome, cause], reply, effects]))


def _frame(raw, payload):
    pin = digest(payload)
    raw.extend(len(payload).to_bytes(4, "little"))
    raw.extend(payload)
    raw.extend(pin.encode("ascii"))
    return pin


def reference(sha, tape, replay):
    """Reconstruct the exact group commits using the source-only turn rule."""
    raw = bytearray()
    identity = dict(stream=sha, revision="turn-review/v1", slots=1)
    head = _frame(raw, _wire(["itl-journal/v1", identity, None]))
    baseline = [(s, launch, gap, before, before, reply) for s, launch, gap, before, _, reply in tape]
    blocked, proposed = {}, {}
    original, edited = replay(baseline, blocked), replay(tape, proposed)
    pairs, requests = [], []
    for start in range(0, len(tape), GROUP):
        inputs, outputs, decisions = [], [], []
        for i, (s, launch, gap, before, requested, reply) in enumerate(tape[start:start + GROUP], start):
            key = list(bytes.fromhex(before))
            answer = list(bytes.fromhex(reply)) if reply else None
            inputs.append(dict(run=0, input=dict(session=s, launch=launch, gap=gap,
                                                 before=key, requested=key, reply=answer)))
            outcome, cause = next(original)
            if cause:
                observed = dict(Dependent=cause - 1)
            elif outcome == "recorded":
                observed = dict(Recorded=answer)
            else:
                observed = "Unknown"
            outputs.append(_wire([observed, []]))
            after, prior = next(edited)
            if after == "fresh":
                requests.append([i, requested])
            decisions.append(((before, outcome, cause, reply if outcome == "recorded" else None),
                              (requested, after, prior, reply if after == "recorded" else None)))
        # Blockers in the human-facing rule are one-based. The journal
        # stores offsets and orders context keys as unsigned integers.
        state = {k: blocked[k] - 1 for k in sorted(blocked)}
        head = _frame(raw, b"\n".join([_wire([head, start, inputs]), *outputs, _wire([0, state])]))
        for i, pair in enumerate(decisions, start):
            pairs.append([_receipt(head, i, *arm) for arm in pair])
    after = {k: proposed[k] - 1 for k in sorted(proposed)}
    return dict(head=dict(next=len(tape), sha256=head), beforeState=digest(_wire(state)),
                afterState=digest(_wire(after)), receipts=pairs, requests=requests), raw


def _check(report, tape, trace, raw):
    """Bind the displayed cold comparison to every proposed receipt."""
    def frame(pos):
        n = int.from_bytes(raw[pos:pos + 4], "little")
        pos += 4
        head = digest(memoryview(raw)[pos:pos + n])
        pos += n
        if not n or raw[pos:pos + 64] != head.encode("ascii"):
            raise ValueError("invalid journal frame")
        return pos + 64, head

    if len(trace["receipts"]) != len(tape):
        raise ValueError("incomplete journal comparison")
    requests = []
    pos, head = frame(0)
    for group in range(0, len(tape), GROUP):
        pos, head = frame(pos)
        for i in range(group, min(group + GROUP, len(tape))):
            row, request = report["rows"][i], tape[i][4]
            if row["outcome"] == "fresh":
                requests.append([i, request])
            expected = _receipt(head, i, request, row["outcome"], row["blockedBy"], row["historicalReply"])
            if trace["receipts"][i][1] != expected:
                raise ValueError(f"journal differs from full replay at turn {i + 1}")
    if (pos != len(raw) or trace["head"] != dict(next=len(tape), sha256=head)
            or requests != trace["requests"]):
        raise ValueError("journal extent or proposed requests differ from replay")


def rebuild(report, tape, replay):
    """Trace one authenticated selection, independent of the output path."""
    if not 1 <= len(tape) <= 16_384:
        raise ValueError("journal needs 1 to 16384 turns")
    sha, proposal = report["historySha256"], report["proposal"]
    if native.library():
        proposals = proposal if type(proposal) is list else [proposal] if proposal else []
        edits = [item["at"] - 1 for item in proposals]
        packet = native.query({"TurnTrace": (sha, tape, edits)}, binary=True)
        at = packet.index(b"\n")
        trace, raw = json.loads(packet[:at]), memoryview(packet)[at + 1:]
    else:
        trace, raw = reference(sha, tape, replay)
    _check(report, tape, trace, raw)
    trace.update(format="itl-journal/v1", bytes=len(raw), sha256=digest(raw))
    return trace, raw


def verify(path, raw):
    """Compare a received journal in bounded chunks, including EOF."""
    with path.open("rb") as source:
        for start in range(0, len(raw), 65536):
            chunk = raw[start:start + 65536]
            if source.read(len(chunk)) != chunk:
                raise ValueError("journal differs from the signed turn selection")
        if source.read(1):
            raise ValueError("journal continues after the selected turns")
