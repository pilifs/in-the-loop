"""Standalone trace diagnostics use the same policy owner as publication. Only masked findings leave that process."""
from __future__ import annotations

from pathlib import Path
import subprocess
import sys

TOOL = Path(__file__).with_name("sync.py")


def command(operation, args):
    return subprocess.run([sys.executable, str(TOOL), "_policy", operation, *args], check=False).returncode
