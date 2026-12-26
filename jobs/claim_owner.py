"""A local process number can outlive the process that made a claim."""
from datetime import datetime
import os
from pathlib import Path
import socket
import time
from typing import NamedTuple
import uuid


class Owner(NamedTuple):
    # Only False allows release. None keeps the claim, with a reason for the view.
    alive: bool | None
    reason: str


def valid_pid(pid):
    return type(pid) is int and 0 < pid < 2**31


def observe(pid):
    """Read the start tick after the final ')' of comm, which can itself contain spaces and ')'."""
    try:
        fields = Path(f"/proc/{pid}/stat").read_bytes().rpartition(b")")[2].split()
    except FileNotFoundError:
        # A hidden or unmounted procfs looks the same as an exited process.
        os.kill(pid, 0)
        raise
    if len(fields) < 20 or not fields[19].isdigit():
        raise ValueError("bad process record")
    return fields[0], int(fields[19])


def boot():
    return str(uuid.UUID(Path("/proc/sys/kernel/random/boot_id").read_text().strip()))


def identity(pid):
    if valid_pid(pid):
        try:
            _, ticks = observe(pid)
            return {"boot": boot(), "startTicks": ticks}
        except (OSError, ValueError):
            pass
    return None


def legacy(ticks, when):
    """Allow for the old whole-second timestamp and kernel tick resolution."""
    if not isinstance(when, str):
        return Owner(None, "missing claim time")
    try:
        at = datetime.fromisoformat(when)
        if at.tzinfo is None:
            raise ValueError
        timestamp = at.timestamp()
        now = time.time()
        if timestamp > now:
            return Owner(None, "claim time is in the future")
        started = now - time.clock_gettime(time.CLOCK_BOOTTIME) + ticks / os.sysconf("SC_CLK_TCK")
    except (AttributeError, ValueError, OSError, OverflowError, ZeroDivisionError):
        return Owner(None, "cannot compare the process start and claim times")
    if abs(started - timestamp) <= 1:
        return Owner(None, "process start and claim time are too close to distinguish")
    if started > timestamp:
        return Owner(False, "the process started after the claim")
    return Owner(True, "")


def check(pid, host, when, stamp=...):
    """Compare an observation with the recorded owner, including owners of earlier formats."""
    if not host or not isinstance(host, str):
        return Owner(None, "missing claim host")
    if host != socket.gethostname():
        return Owner(None, "the owner is on another host")
    if not valid_pid(pid):
        return Owner(None, "invalid or missing process number")
    try:
        state, ticks = observe(pid)
    except ProcessLookupError:
        return Owner(False, "the process exited")
    except (OSError, ValueError):
        return Owner(None, "cannot read the process start")
    if state in (b"Z", b"X", b"x"):
        return Owner(False, "the process has ended")
    if stamp is ...:
        return legacy(ticks, when)
    if (not isinstance(stamp, dict) or not isinstance(stamp.get("boot"), str)
            or type(stamp.get("startTicks")) is not int or stamp["startTicks"] < 0):
        return Owner(None, "incomplete owner identity")
    try:
        original = str(uuid.UUID(stamp["boot"]))
        current = boot()
    except (OSError, ValueError):
        return Owner(None, "cannot verify the boot identity")
    if original != current:
        return Owner(False, "the owner belongs to an earlier boot")
    if ticks != stamp["startTicks"]:
        return Owner(False, "the process number has been reused")
    return Owner(True, "")


def claim(record):
    if not isinstance(record, dict):
        return Owner(None, "unreadable claim")
    return check(record.get("pid"), record.get("host"), record.get("at"), record.get("processIdentity", ...))
