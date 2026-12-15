"""Portable inputs and small reproducible review receipts. No paths are read from a history."""
import json
import os
from pathlib import Path
import re

from . import digest, encode, rules
from . import engine

HISTORY = "factory-time-history/v1"
RECEIPT = "factory-time-receipt/v1"


def put(path, raw):
    # Never overwrite the history or an earlier review, even via a symlink.
    with open(path, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as stream:
        stream.write(raw)


def save(path, document):
    payload = encode(document)
    sha = digest(payload)
    put(path, sha.encode() + b"\n" + payload + b"\n")
    return sha


def load(path, expected=None):
    sha, separator, data = Path(path).read_bytes().partition(b"\n")
    if not separator or not data.endswith(b"\n") or digest(data[:-1]).encode() != sha:
        raise ValueError("history digest mismatch or truncated history")
    if expected and sha.decode() != expected:
        raise ValueError("history differs from supplied pin")
    doc = json.loads(data)
    if doc["schema"] != HISTORY or not re.fullmatch("[0-9a-f]{40}", doc["revision"]):
        raise ValueError("unsupported history or invalid revision")
    return doc, sha.decode()


def receipt(report):
    fork = report.get("fork")
    if fork:
        # The complete lists stay in the hashed report. Save just the binding
        # and counts so that a source review stays small as the cohort grows.
        fork = {key: len(value) if isinstance(value, list) else value for key, value in fork.items()}
    return dict(schema=RECEIPT, historySha256=report["historySha256"], revision=report["revision"],
                policy=report["policy"], summary=report["summary"], reportSha256=digest(encode(report)),
                fork=fork,
                rulesSha256=digest(Path(rules.__file__).read_bytes()),
                engineSha256=digest(Path(engine.__file__).read_bytes()))


def verify(path, history, sha):
    saved = json.loads(Path(path).read_bytes())
    if saved["schema"] != RECEIPT or saved["historySha256"] != sha:
        raise ValueError("review belongs to another history or format")
    report = engine.review(history, sha, saved["policy"])
    if saved.get("fork"):
        engine.fork(report, engine.review(history, sha, saved["fork"]["policy"]))
    if encode(saved) != encode(receipt(report)):
        raise ValueError("review differs from replay, check the engine, time rules and report digest")
    return report
