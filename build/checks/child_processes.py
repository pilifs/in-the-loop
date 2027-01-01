"""For a test that starts a process and goes on beside it.

    p = ends_with(self, subprocess.Popen([sys.executable, "stand_in.py"], cwd=folder, start_new_session=True))
    until(lambda: (folder / "ready").exists(), p)
"""
from contextlib import suppress
import os
from pathlib import Path
import signal
import subprocess
import time


def ends_with(test, process):
    """PROCESS, killed and reaped when TEST ends, however it ends. With start_new_session=True so is whatever it started."""
    test.addCleanup(end, process, os.getpgid(process.pid) == process.pid)
    return process


def end(process, group):
    with process, suppress(ProcessLookupError):
        if group:  # a number of its own, and not the group of the test
            os.killpg(process.pid, signal.SIGKILL)
        else:
            process.kill()


def running(process):
    """What runs in the session of PROCESS, which was started with start_new_session=True: its number and those of its children."""
    found = subprocess.run(["pgrep", "-s", str(process.pid)], capture_output=True, text=True, timeout=30)
    if found.returncode > 1:  # 1 says that there's none
        raise AssertionError(f"pgrep failed: {found.stderr}")
    return [int(number) for number in found.stdout.split()]


def until(ready, *processes, seconds=30):
    """Wait until READY() says something true, and return that. Fails as soon as one of PROCESSES has ended without it, and
    after SECONDS at the latest."""
    late = time.monotonic() + seconds
    while True:
        ended = [p for p in processes if p.poll() is not None]  # before the look: one may get ready and end right after
        if said := ready():
            return said
        if ended:
            command = " ".join(Path(word).name for word in ended[0].args[:2])
            raise AssertionError(f"{command} ended with status {ended[0].returncode} before it was ready")
        if time.monotonic() >= late:
            raise AssertionError(f"not ready after {seconds} s")
        time.sleep(0.01)
