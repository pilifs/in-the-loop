"""Folders that several areas have to find."""
from __future__ import annotations

import os
from pathlib import Path
import tempfile

from .problem import Problem

SHARED_WORKSPACE = "foundation-domain-streams"   # where a queued brief runs if nothing names another workspace


def watcher_root(root):
    """The checkout that owns the queue and lands: the default workspace, seen from any other one."""
    if not (root / ".jj").exists():
        return root
    from run_common import jj
    default = jj(root, "workspace", "root", "--name", "default", snapshot=False)
    if default.returncode or not default.stdout.strip():
        raise Problem("cannot locate the default workspace that owns the watcher's project queue")
    return Path(default.stdout.strip()).resolve()


def scratch(prefix):
    """Use the worker's disk scratch or the host cache, even from a bare operator shell."""
    configured_tmp = os.environ.get("TMPDIR")
    root = Path(configured_tmp).resolve() if configured_tmp and Path(configured_tmp).is_absolute() else None
    if root is None or root.is_relative_to("/tmp"):
        root = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "in-the-loop/writer-tmp"
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    return tempfile.TemporaryDirectory(prefix=prefix, dir=root)
