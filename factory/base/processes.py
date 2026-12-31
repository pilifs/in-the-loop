"""Which process did something, and whether it has certainly ended.

A number alone names no process, since it is given out again. With the start time and the boot it does. The landing writer has
the same check in landing_record.py. It keeps its own, because a running service restarts when that file changes."""
import functools
import hashlib
import os
from pathlib import Path


def _stat(pid):
    """The state, thread count and start time of a process, or None if there is none."""
    try:
        fields = Path(f"/proc/{pid}/stat").read_text(errors="replace").rpartition(")")[2].split()
        return fields[0], int(fields[17]), int(fields[19])
    except (FileNotFoundError, ProcessLookupError):
        return None


@functools.lru_cache(maxsize=1)
def _here():
    try:
        host = Path("/etc/machine-id").read_bytes()
    except OSError:
        host = os.uname().nodename.encode()
    return {"boot": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
            "host": hashlib.sha256(b"itl-process " + host).hexdigest(), "space": os.stat("/proc/self/ns/pid").st_ino}


def identity(pid=None):
    """What names this process, or the child PID, for good. A child that has already ended has no start time."""
    pid = pid or os.getpid()
    return {"pid": pid, "started": (_stat(pid) or (None, 0, None))[2], **_here()}


def gone(who):
    """Whether the process has certainly ended. False also means that it cannot be known from here, as on another host."""
    here = _here()
    try:
        if who["host"] != here["host"]:
            return False
        if who["boot"] != here["boot"]:
            return True
        if who["space"] != here["space"]:
            return False
        found = _stat(int(who["pid"]))
    except (KeyError, TypeError, ValueError, OSError):
        return False
    return found is None or found[2] != who["started"] or found[0] in "ZX" and found[1] <= 1
