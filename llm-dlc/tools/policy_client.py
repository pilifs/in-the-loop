"""Standalone trace diagnostics use the same policy owner as publication. Only masked findings leave that process."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

TOOL = Path(__file__).with_name("sync.py")


def command(operation, args):
    return subprocess.run([sys.executable, str(TOOL), "_policy", operation, *args], check=False).returncode


def findings(text: str) -> list[str]:
    proc = subprocess.run([sys.executable, str(TOOL), "_policy", "findings"], input=text.encode(), capture_output=True)
    if proc.returncode:
        raise RuntimeError("the configured trace policy could not check the outgoing text")
    found = json.loads(proc.stdout)
    if not isinstance(found, list) or not all(isinstance(item, str) for item in found):
        raise RuntimeError("the trace policy returned no usable masking verdict")
    return found
