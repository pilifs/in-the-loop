"""Portable inputs and small reproducible review receipts. No paths are read from a history."""
import hashlib
import os
from pathlib import Path
import re
from typing import NamedTuple

from . import decode, digest, encode, rules, same
from . import engine, projection, timing

HISTORY = "factory-time-history/v1"
RECEIPT = "factory-time-receipt/v1"


def put(path, raw):
    # Never overwrite the history or an earlier review, even via a symlink.
    with open(path, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as stream:
        stream.write(raw)


def frame(document):
    payload = encode(document)
    return digest(payload).encode() + b"\n" + payload + b"\n"


def save(path, document):
    raw = frame(document)
    put(path, raw)
    return raw[:64].decode()


class Embedded(NamedTuple):
    """Evidence supplied in memory. Never interpret its contents as a path."""
    raw: bytes

    def read_bytes(self):
        return self.raw


def content(path):
    return path.read_bytes() if isinstance(path, Embedded) else Path(path).read_bytes()


def read(path, expected=None):
    return unpack(content(path), expected)


def payload(raw, expected=None):
    """Check framing and both pins before consuming or embedding the payload."""
    sha, separator, data = raw.partition(b"\n")
    if not separator or not data.endswith(b"\n") or digest(data[:-1]).encode() != sha:
        raise ValueError("history digest mismatch or truncated history")
    if expected and sha.decode() != expected:
        raise ValueError("history differs from supplied pin")
    return data[:-1], sha.decode()


def unpack(raw, expected=None):
    data, sha = payload(raw, expected)
    return decode(data), sha


def object_bytes(fields, **encoded):
    """Join canonical JSON fragments by field, never by replacing marker text in a document."""
    return b"".join(object_parts(fields, **encoded))


def object_parts(fields, **encoded):
    """Finish encoding all fields before returning parts for a single write or hash."""
    values = {key: encode(value) for key, value in fields.items() if key not in encoded}
    values.update(encoded)
    # Large pre-encoded arrays can be views of a bridge response. Copy
    # each only once, directly into its final position in the envelope.
    parts = [b"{"]
    for i, key in enumerate(sorted(values)):
        if i:
            parts.append(b",")
        parts.extend((encode(key), b":", values[key]))
    parts.append(b"}")
    return parts


def load(path, expected=None):
    doc, sha = read(path, expected)
    validate_history(doc)
    return doc, sha


def validate_history(doc):
    """Apply the same input checks to a file and an in-memory reconstruction."""
    check_history(doc)
    # A raw history bypasses both capture and the signed bundle projection.
    # Check standalone and shared clocks before a v1 comparison can treat
    # a numeric flag as a Boolean or skip a malformed truncation marker.
    rules.check_recordings(_raw_steps(doc))


def _raw_steps(doc):
    if type(doc.get("sourceGaps")) is not int or doc["sourceGaps"] < 0:
        raise ValueError("invalid source gap count")
    for job in doc["jobs"]:
        for step in projection.checked_steps(job):
            if step.get("journal") is None:
                if "preview" in step:
                    raise ValueError("stall preview without a live journal")
                continue
            rules.validate_recording(step)
            if "preview" in step:
                observed = step["preview"]
                checked = rules.preview(step, observed, job["ceiling"], job["stall"])
                if not same(checked, observed):
                    raise ValueError("unexpected preview fields")
            yield step, job.get("ceiling"), job.get("stall")


def check_history(doc):
    if (not isinstance(doc, dict) or doc.get("schema") != HISTORY
            or not isinstance(doc.get("revision"), str) or not re.fullmatch("[0-9a-f]{40}", doc["revision"])):
        raise ValueError("unsupported history or invalid revision")


def source_digest(module):
    # SourceFileLoader and zipimporter both expose the exact Python source bytes.
    return digest(module.__loader__.get_data(module.__file__))


def receipt(report):
    return _receipt(report, digest(encode(report)))


def receipt_from_rows(report, parts):
    """Stream locally encoded decisions into the v1 commitment in field order."""
    if len(parts) != len(report["rows"]):
        raise ValueError("incomplete review decisions")
    pin = hashlib.sha256(b"{")
    for index, key in enumerate(sorted(report)):
        if index:
            pin.update(b",")
        pin.update(encode(key) + b":")
        if key == "rows":
            _array(pin, parts)
        else:
            pin.update(encode(report[key]))
    pin.update(b"}")
    return _receipt(report, pin.hexdigest())


def _array(pin, parts):
    pin.update(b"[")
    for i, part in enumerate(parts):
        if i:
            pin.update(b",")
        pin.update(part)
    pin.update(b"]")


def _receipt(report, pin):
    fork = report.get("fork")
    if fork:
        # The complete lists stay in the hashed report. Save just the binding
        # and counts so that a source review stays small as the cohort grows.
        fork = {key: len(value) if isinstance(value, list) else value for key, value in fork.items()}
    return dict(schema=RECEIPT, historySha256=report["historySha256"], revision=report["revision"],
                policy=report["policy"], summary=report["summary"], reportSha256=pin,
                fork=fork,
                rulesSha256=source_digest(rules.time_v1),
                engineSha256=source_digest(engine))


def read_receipt(path):
    # Historical receipts exist both with and without a single trailing LF.
    return decode(content(path).removesuffix(b"\n"))


def verify(path, history, sha):
    return reproduce(read_receipt(path), history, sha)


def review(history, sha, policy, parent=None):
    return complete(history, timing.review(history, sha, policy), parent)


def complete(history, report, parent=None):
    """Bind optional delivery observations and the preceding proposal to a time review."""
    if "inbox" in history:
        from . import delivery
        import inbox_policy

        for row in report["rows"]:
            if fact := history["inbox"].get(row["id"]):
                row["delivery"] = dict(fact, **delivery.compare(row, fact))
        linked = [r for r in report["rows"] if "delivery" in r]
        flips = [r for r in linked if r["delivery"]["changed"]]
        report["inbox"] = dict(linked=len(linked), changed=len(flips),
                               first=flips[0]["id"] if flips else None,
                               open=sum(r["delivery"]["open"] for r in linked),
                               rulesSha256=source_digest(inbox_policy),
                               readerSha256=source_digest(delivery))
    return engine.fork(report, parent) if parent else report


def reproduce(saved, history, sha, *, split=False):
    """Check a receipt. Optionally retain the very row bytes used for that check."""
    if saved["schema"] != RECEIPT or saved["historySha256"] != sha:
        raise ValueError("review belongs to another history or format")
    # Receipts can arrive embedded in a gate review, bypassing load().
    # A matching digest alone cannot establish the types of decision
    # flags or the consistency of an unselected preview arm.
    rules.check_recordings(_raw_steps(history))
    reader = timing.Review(history, sha)
    parent = complete(history, reader.review(saved["fork"]["policy"])) if saved.get("fork") else None
    report = complete(history, reader.review(saved["policy"]), parent)
    if split:
        parts = list(map(encode, report["rows"]))
        replayed = receipt_from_rows(report, parts)
    else:
        replayed = receipt(report)
    if not same(saved, replayed):
        raise ValueError("review differs from replay, check the engine, time rules and report digest")
    if split:
        decisions = hashlib.sha256()
        _array(decisions, parts)
        return report, parts, decisions.hexdigest()
    return report
