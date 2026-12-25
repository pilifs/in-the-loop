"""For a test that starts a process and goes on beside it.

    p = ends_with(self, subprocess.Popen([sys.executable, "stand_in.py"], cwd=folder, start_new_session=True))
    until(lambda: (folder / "ready").exists(), p)
"""
from contextlib import suppress
import os
from pathlib import Path
import signal
import time


def ends_with(test, process):
    """PROCESS, killed and reaped when TEST ends, however it ends. With start_new_session=True so is whatever it started."""
    test.addCleanup(end, process)
    return process


def end(process):
    with process, suppress(ProcessLookupError):
        process.kill()
        os.killpg(process.pid, signal.SIGKILL)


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
