"""Private health observations for the integration service."""

import json
import os
from pathlib import Path
import tempfile
import time

HEALTH = "maintenance-health.json"


def read(path, default=None):
    try:
        return json.loads(path.read_bytes())
    except FileNotFoundError:
        return default


def write(path, data):
    """Atomic owner-only replacement. A torn setting must never confer authority."""
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as file:
        try:
            json.dump(data, file, allow_nan=False, sort_keys=True)
            file.flush()
            os.fsync(file.fileno())
            os.replace(file.name, path)
        finally:
            Path(file.name).unlink(missing_ok=True)
    fd = os.open(path.parent, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def health(authority, *, now=None):
    now = time.time() if now is None else now
    try:
        report = read(authority.directory / HEALTH, {})
        if report.get("schema") == "maintenance-health/v1":
            age = now - report["heartbeat"]
            if not 0 <= age <= max(60, report["interval"] * 3):
                report["state"] = "stale"
            return report
    except (ValueError, KeyError, TypeError, OSError):
        pass
    return {"state": "unknown", "verification": "unknown", "polling": "unknown"}
