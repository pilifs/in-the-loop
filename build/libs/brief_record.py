"""Read the machine-readable blocks of a durable brief without loading the execution settings."""
from __future__ import annotations

import json
import re


DELIVERY_SCHEMA = "durable-brief-delivery/v1"
DEL_START = "<!-- durable-brief:delivery:start -->"
DEL_END = "<!-- durable-brief:delivery:end -->"


def marked_json(text: str, start_marker: str, end_marker: str, label: str, error=ValueError) -> tuple[dict | None, tuple[int, int] | None]:
    start = text.find(start_marker)
    end = text.find(end_marker)
    if start == -1 and end == -1:
        return None, None
    if start == -1 or end == -1 or end < start:
        raise error(f"{label}: mismatched markers ({start_marker} / {end_marker})")
    if text.find(start_marker, start + len(start_marker)) != -1:
        raise error(f"{label}: duplicate start marker ({start_marker})")
    block = text[start + len(start_marker):end]
    matches = list(re.finditer(r"```json[ \t]*\r?\n(.*?)\r?\n```", block, re.S))
    if not matches:
        raise error(f"{label}: missing fenced ```json payload inside markers")
    try:
        parsed = json.loads(matches[-1].group(1))
    except ValueError as exc:
        raise error(f"{label}: invalid JSON payload: {exc}") from None
    if not isinstance(parsed, dict):
        raise error(f"{label}: JSON payload must be an object")
    return parsed, (start, end + len(end_marker))


def delivery(text: str, error=ValueError):
    """The delivery payload and its position. The brief manager validates it against the full definition."""
    return marked_json(text, DEL_START, DEL_END, "durable-brief delivery", error)
