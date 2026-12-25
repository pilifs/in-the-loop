"""Disposable trim and recovery trial. Queue --full on the proof data volume.

    python3 verification/storage/cleanup_trial.py --full --output verification/storage/cleanup-trial.json

Use --crash on the small trial to stop the editor between unlinks and restore
from the interrupted note. Add --local-bundle to use an unlanded source and
remove access to the original Git repository before restoring.
--impact requires a queued full-size trial. It
brackets one pass with controls for the same proof in the same job sandbox.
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
import multiprocessing
from pathlib import Path
import stat
import subprocess
import sys
import time
import unittest
from unittest import mock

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

    def crash(self, job):
        """Lose the editor without unwinding it. Its journal and original files survive."""
        def edit():
            unlink = os.unlink
            def interrupt(path, **kwargs):
                unlink(path, **kwargs)
                # A written bundle trial also unlinks disposable member files.
                fd = kwargs.get("dir_fd")
                if (fd is not None and str(path).startswith("member-")
                        and Path(f"/proc/self/fd/{fd}").resolve().is_relative_to(job.work_dir)):
                    os._exit(86)
            with mock.patch.object(os, "unlink", interrupt):
                self.run_cleanup(self.method)
        editor = multiprocessing.get_context("fork").Process(target=edit)
        editor.start()
        editor.join()
        self.assertEqual(editor.exitcode, 86)
        editor.close()
        self.assertEqual(copies.note_of(job.bulk)["state"], "trimming")
        return inventory(job.work_dir)

    def runTest(self):
        n, blobs = self.count, []
        if self.impact:
            import cleanup_impact
        for i in range(n):
            parent = self.repo / "sample/data" if self.impact and i < cleanup_impact.PROBE_FILES else self.repo
            directory = parent / f"verification/results/2026/12/part-{i // 100:04}/{i // 10 % 10}/{i % 10 // 4}"
            directory.mkdir(parents=True, exist_ok=True)
            dest = directory / f"member-{i:06}"
            if i < 32:
                dest.write_bytes(bytes([i]) * 38_000)
                blobs.append(dest)
            else:
                os.link(blobs[i % 32], dest)
        if self.interrupt:
            for name in ("amended", "deleted", "executable"):
                (self.repo / name).write_text(name)
            (self.repo / "executable").chmod(0o755)
            (self.repo / "link").symlink_to("original")
        published = self.source
        self.source = self.revision("-p", published)
        if not self.local:
            self.git("update-ref", "refs/remotes/origin/develop", self.source)
        job = self.make("trial", "failed")
        if self.interrupt:
            (job.work_dir / "amended").write_text("changed by the job")
            (job.work_dir / "deleted").unlink()
        self.router.collected(job.job, job.id)
        if self.local:
            self.git("update-ref", copies.LINE, self.revision("-p", published))
            self.assertNotIn(self.source, copies.commits(copies.LINE))
        else:
            self.admit()
        before = inventory(job.work_dir)
        self.assertEqual(before["files"], n + (5 if self.interrupt else 3))
        folders = sum(path.is_dir() for path in job.work_dir.rglob("*"))
        if self.full:
            forget(job.work_dir)
        self.mode("report")
        start = time.monotonic()
        self.assertEqual(self.run_cleanup("report")["eligible"], int(not self.local))
        if self.local:
            self.assertEqual(self.run_cleanup("report-local")["needBundle"], 1)
            self.assertFalse((self.router.root / copies.storage.EXPORT_BUNDLES).exists())
        report = time.monotonic() - start
        self.assertFalse(copies.note_of(job.bulk))
        self.method = "local-bundle" if self.local else "published"
        self.mode(self.method)
        comparison = None
        start = time.monotonic()
        if self.interrupt:
            left = self.crash(job)
            self.assertTrue(2 < left["files"] < before["files"])
        else:
            if self.impact:
                sample = self.git("commit-tree", self.git("rev-parse", self.source + ":sample"), "-m", "proof inputs")
                result, comparison = cleanup_impact.measure(self.run_cleanup, lambda work: copies.pipeline.unpack(sample, work),
                                                            copies.attempts.fingerprint)
            else:
                result = self.run_cleanup(self.method)
            self.assertEqual(result["errors"], [])
            self.assertEqual(result["trimmed"][0]["files"], n + 1)
            left = inventory(job.work_dir)
            self.assertEqual(left["files"], 2)
        seconds = time.monotonic() - start if self.interrupt else result["seconds"]
        self.assertEqual((job.work_dir / "mine").read_bytes(), b"new")
        self.assertEqual((job.work_dir / "named").read_bytes(), b"keep")
        self.mode("off")
        with self.assertRaisesRegex(copies.storage.Held, "disabled"):
            self.run_cleanup()
        self.assertEqual(copies.pipeline.repository_copy_mode(), "off")
        self.assertEqual(inventory(job.work_dir), left)
        if self.local:
            self.assertEqual(fixture.cleanup.bundle_report(self.router)["unreferenced"], 0)
            self.repo.rename(self.repo.with_name("unavailable"))
            copies.tree.cache_clear()
            old = os.umask(0o077)
            self.addCleanup(os.umask, old)
        start = time.monotonic()
        self.assertEqual(copies.restore(self.router, job.id), 0)
        restored = time.monotonic() - start
        after = inventory(job.work_dir)
        for key in ("sha256", "bytes", "files"):
            self.assertEqual(before[key], after[key], key)
        if self.local:
            self.assertEqual(fixture.cleanup.bundle_report(self.router)["unreferenced"], 1)
        else:
            self.assertEqual(self.run_cleanup("report")["eligible"], 0)
        record = {"schema": "repository-cleanup-trial/v3", "interrupted": self.interrupt, "stopped": True,
                  "syntheticFiles": n, "folders": folders, "readers": copies.READERS, "before": before, "trimmed": left,
                  "after": after, "reportSeconds": report, "trimSeconds": seconds, "restoreSeconds": restored,
                  "reclaimedBlocksBytes": before["blocksBytes"] - left["blocksBytes"],
                  "fullSize": self.full, "singlePassJobsPerHour": 3600 / seconds if self.full else None}
        if comparison:
            record["proof"] = comparison
        if self.local:
            record["localBundle"] = copies.note_of(job.bulk)["localBundle"]
        print(json.dumps(record))
        if self.output:
            self.output.write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--full", action="store_true", help="107,000 synthetic files, about 4 GB. Queue this size")
    cli.add_argument("--output", type=Path)
    cli.add_argument("--crash", action="store_true", help="small trial only, restore after an abrupt editor exit")
    cli.add_argument("--local-bundle", action="store_true", help="small trial only, restore without the original Git repository")
    cli.add_argument("--impact", action="store_true", help="with --full in the queue, time TLC with and without a trim")
    args = cli.parse_args()
    if args.full and (not os.environ.get("VERIFY_JOB_ID") or args.crash or args.local_bundle or not args.output):
        cli.error("queue --full with --output and without --crash or --local-bundle")
    if args.impact and not args.full:
        cli.error("--impact requires a full-size queued trial")
    trial = Rehearsal()
    trial.interrupt, trial.impact, trial.local = args.crash, args.impact, args.local_bundle
    trial.full, trial.count, trial.output = args.full, 107_000 if args.full else 40, args.output
    sys.exit(0 if unittest.TextTestRunner().run(trial).wasSuccessful() else 1)
