"""Disk, measured: what is free where a runner writes, what a folder holds, and the most it held while work went on.

The runner held jobs on a memory floor and admitted them whatever the free disk: on 2026-12-01 two setup waves took
about 25 GB each in under an hour (VF-097 item 1), and nothing had measured what one job takes. These three are what
the admission in jobs/pipeline.py and a resolution in jobs/readiness.py measure with (VF-099, 2026-12-03):

  free(path)        the free bytes of the filesystem that holds a path
  used(*folders)    the bytes on disk of some folders, each file once
  Peak(folders)     the most those folders held between start() and stop(), sampled on a thread of its own

Nothing here decides anything: a floor, a reservation and what is done about either are the caller's.

Standard library only.
"""
from __future__ import annotations

import os
import stat
import threading
from pathlib import Path

FREE_FILE = "VERIFY_DISKFREE_FILE"


def free(path) -> int | None:
    """The free bytes of the filesystem holding `path` (of its nearest folder that exists: a state directory nobody
    made yet is on its parent's filesystem), as an unprivileged process may use them; None when it cannot be asked.
    A test stands in for the machine with a file holding a number of bytes, named by $VERIFY_DISKFREE_FILE, as
    $VERIFY_MEMAVAILABLE_FILE does for memory."""
    named = os.environ.get(FREE_FILE)
    if named:
        try:
            return int(Path(named).read_text().split()[0])
        except (OSError, ValueError, IndexError):
            pass
    at = Path(path).expanduser()
    for folder in (at, *at.parents):
        try:
            st = os.statvfs(folder)
        except FileNotFoundError:
            continue
        except OSError:
            return None
        return st.f_bavail * st.f_frsize
    return None


def device(path) -> int | None:
    """The device of the filesystem holding `path` (of its nearest folder that exists), to tell whether two folders
    share their free space; None when it cannot be asked."""
    at = Path(path).expanduser()
    for folder in (at, *at.parents):
        try:
            return os.stat(folder).st_dev
        except FileNotFoundError:
            continue
        except OSError:
            return None
    return None


def usage_by_device(*folders) -> dict:
    """The bytes these folders take on disk: the blocks of every file, folder and link under them (st_blocks, so a
    sparse file counts what it holds and a small one its whole block), no link followed, and an inode that has
    several names counted once, across the folders too. A folder that is not there holds 0, and a file that goes
    away while this walks is left out: the folders of a job at work change under any reader."""
    seen, totals = set(), {}

    def count(path):
        try:
            st = os.lstat(path)
        except OSError:
            return None
        if (st.st_dev, st.st_ino) not in seen:
            seen.add((st.st_dev, st.st_ino))
            row = totals.setdefault(st.st_dev, {"bytes": 0, "inodes": 0})
            row["bytes"] += st.st_blocks * 512
            row["inodes"] += 1
        return st

    for folder in folders:
        top = count(folder)
        if top is None or not stat.S_ISDIR(top.st_mode):
            continue
        for base, dirs, names in os.walk(folder, onerror=lambda _e: None):
            for name in dirs + names:
                count(os.path.join(base, name))
    return totals


def used(*folders) -> int:
    return sum(r["bytes"] for r in usage_by_device(*folders).values())


class Peak:
    """The most some folders held while work went on: `used` of them every `seconds`, on a daemon thread, between
    start() and stop(). `folders` is a list of paths, or a function that gives one when asked: a resolution's
    folders have names nobody knows before it makes them. A sample is a walk of the folders, which is why it is on
    a thread of its own and never in a loop that decides something; what happened between two samples is not seen,
    so the peak is the highest sample, not the highest moment.

        with Peak([attempt_folder]) as peak:
            ...
        peak.stop()   # {"peakBytes": ..., "endBytes": ..., "samples": ..., "seconds": 15.0}
    """

    def __init__(self, folders, seconds: float = 15.0, *, by_device=False):
        self.folders = folders
        self.seconds = max(0.05, float(seconds))
        self.peak = self.last = 0     # the highest sample and the latest one: readable while it runs
        self.samples = 0
        self.by_device, self.last_devices, self.device_peaks = by_device, {}, {}
        self._stop, self._thread, self._lock, self._said = threading.Event(), None, threading.Lock(), None

    def sample(self) -> int:
        """One sample, now. Never raises: a measurement does not fail the work it measures."""
        try:
            folders = self.folders() if callable(self.folders) else self.folders
            if self.by_device:
                devices = usage_by_device(*folders)
                now = sum(r["bytes"] for r in devices.values())
            else:
                now = used(*folders)
        except Exception:  # noqa: BLE001
            return self.last
        with self._lock:
            self.last, self.peak, self.samples = now, max(self.peak, now), self.samples + 1
            if self.by_device:
                self.last_devices = devices
                for dev, usage in devices.items():
                    self.device_peaks[dev] = max(self.device_peaks.get(dev, 0), usage["bytes"])
        return now

    def _run(self):
        self.sample()
        while not self._stop.wait(self.seconds):
            self.sample()

    def start(self) -> "Peak":
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="disk-peak", daemon=True)
            self._thread.start()
        return self

    def stop(self) -> dict:
        """End the sampling, take one last sample, and say what was seen. The same answer when asked again."""
        if self._said is None:
            self._stop.set()
            if self._thread is not None:
                self._thread.join()
            end = self.sample()
            self._said = {"peakBytes": self.peak, "endBytes": end, "samples": self.samples, "seconds": self.seconds}
            if self.by_device:
                self._said["devices"] = {str(d): {"peakBytes": peak, **self.last_devices.get(d, {"bytes": 0, "inodes": 0})}
                                         for d, peak in self.device_peaks.items()}
        return dict(self._said)

    def __enter__(self) -> "Peak":
        return self.start()

    def __exit__(self, *_exc) -> None:
        self.stop()
