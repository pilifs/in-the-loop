"""Disposable trim and recovery trial. Queue --full on the proof data volume.

    python3 verification/storage/cleanup_trial.py --full --output verification/storage/cleanup-trial.json

The small default exercises the same control flow. No host allocations, commits
or archives are used. The source fixture uses repeated blobs to bound Git pack
cost. Each file in the runner's export still has independent bytes and an inode.
The full size has about as many folders as the repository. The timed steps start
with the files on the drive, because the trial has just written and read them all.
Their names and sizes can still be in memory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "jobs"))
import job_copies_until_itl as copies
import test_repository_cleanup as fixture


def inventory(root):
    """Independent comparison of every path, including empty directories."""
    digest = hashlib.sha256()
    count = size = disk = 0
    for path in sorted(root.rglob("*")):
        info = path.lstat()
        disk += info.st_blocks * 512
        row = [str(path.relative_to(root)), stat.S_IFMT(info.st_mode)]
        if path.is_symlink():
            row.append(os.readlink(path))
        elif path.is_file():
            with path.open("rb") as data:
                row.extend([info.st_mtime_ns, info.st_mode, info.st_size, hashlib.file_digest(data, "sha256").hexdigest()])
            count += 1
            size += info.st_size
        digest.update(json.dumps(row).encode() + b"\n")
    return {"sha256": digest.hexdigest(), "files": count, "bytes": size, "blocksBytes": disk}


def forget(root):
    """Drop the contents of these files from memory, as a pass finds them some time after the job."""
    subprocess.run(["sync", "-f", root], check=True)
    for path in root.rglob("*"):
        if path.is_file() and not path.is_symlink():
            with path.open("rb") as data:
                os.posix_fadvise(data.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)


class Rehearsal(fixture.Export):
    durable = True

    def setUp(self):
        # The sandbox makes TMPDIR an isolated /tmp. The volume guard requires
        # dedicated disk storage, so put both fixtures in the disposable job export.
        if os.environ.get("VERIFY_JOB_ID"):
            self.scratch = Path.cwd()
        super().setUp()

    def runTest(self):
        n, blobs = self.count, []
        for i in range(n):
            directory = self.repo / f"verification/results/2026/12/part-{i // 100:04}/{i // 10 % 10}/{i % 10 // 4}"
            directory.mkdir(parents=True, exist_ok=True)
            dest = directory / f"member-{i:06}"
            if i < 32:
                dest.write_bytes(bytes([i]) * 38_000)
                blobs.append(dest)
            else:
                os.link(blobs[i % 32], dest)
        self.source = self.revision("-p", self.source)
        self.git("update-ref", "refs/remotes/origin/develop", self.source)
        job = self.make("trial", "failed")
        self.router.collected(job.job, job.id)
        self.admit()
        before = inventory(job.work_dir)
        self.assertEqual(before["files"], n + 3)
        folders = sum(path.is_dir() for path in job.work_dir.rglob("*"))
        forget(job.work_dir)
        start = time.monotonic()
        self.assertEqual(self.run_cleanup("report")["eligible"], 1)
        report = time.monotonic() - start
        self.assertFalse(copies.note_of(job.bulk))
        start = time.monotonic()
        result = self.run_cleanup()
        seconds = time.monotonic() - start
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["trimmed"][0]["files"], n + 1)
        left = inventory(job.work_dir)
        self.assertEqual(left["files"], 2)
        self.assertEqual((job.work_dir / "mine").read_bytes(), b"new")
        self.assertEqual((job.work_dir / "named").read_bytes(), b"keep")
        start = time.monotonic()
        self.assertEqual(copies.restore(self.router, job.id), 0)
        restored = time.monotonic() - start
        after = inventory(job.work_dir)
        for key in ("sha256", "bytes", "files"):
            self.assertEqual(before[key], after[key], key)
        self.assertEqual(self.run_cleanup()["eligible"], 0)
        record = {"schema": "repository-cleanup-trial/v2", "syntheticFiles": n, "folders": folders, "readers": copies.READERS, "before": before, "trimmed": left,
                  "after": after, "reportSeconds": report, "trimSeconds": seconds, "restoreSeconds": restored,
                  "reclaimedBlocksBytes": before["blocksBytes"] - left["blocksBytes"],
                  "fullSize": self.full, "singlePassJobsPerHour": 3600 / seconds if self.full else None}
        print(json.dumps(record))
        if self.output:
            self.output.write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--full", action="store_true", help="107,000 synthetic files, about 4 GB. Queue this size")
    cli.add_argument("--output", type=Path)
    args = cli.parse_args()
    trial = Rehearsal()
    trial.full, trial.count, trial.output = args.full, 107_000 if args.full else 40, args.output
    sys.exit(0 if unittest.TextTestRunner().run(trial).wasSuccessful() else 1)
