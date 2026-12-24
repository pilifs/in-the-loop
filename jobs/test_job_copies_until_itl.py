"""Test for job_copies_until_itl.py, to be deleted with it. A made-up repository, job folder and storage journal."""
import collections
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import attempts
import job_copies_until_itl as tool
import storage
import storage_review
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class JobCopies(unittest.TestCase):
    def test_storage_excludes_other_users_of_an_export_until_the_editor_exits(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(attempts.os, "fsync", lambda fd: None):
            base = Path(tmp).resolve()
            router = storage.Router(base / "volume", base / "journal")
            self.enterContext(mock.patch.object(router, "backup"))
            router.initialize()
            work = router.allocate("work", "one", "test")
            review = router.allocate("scratch", "one", "test")
            other = router.allocate("work", "two", "test")
            with router.writer() as db:
                db.execute("INSERT INTO settings VALUES(?,?)", ("review/" + work["id"], review["id"]))
            for row in (work, review):
                router.record_review(row["id"], "reviewed")
            def edit():
                return router.edit_export(work["id"], work["generation"], review["id"])

            with self.assertRaisesRegex(storage.Held, "generation|changed"):
                with router.edit_export(work["id"], "older"):
                    self.fail("accepted a different generation")
            lease = router.lease(review["id"], "busy")
            with self.assertRaisesRegex(storage.Held, "in use"), edit():
                self.fail("ignored the review lease")
            router.finish(lease)
            with self.assertRaises(KeyboardInterrupt), edit():
                for row in work, review:
                    with self.assertRaisesRegex(storage.Held, "trim or restore"):
                        router.lease(row["id"], "new")
                    with self.assertRaisesRegex(storage.Held, "trim or restore"):
                        router.release(row["id"], row["generation"], lambda _: None)
                with self.assertRaisesRegex(storage.Held, "trim or restore"):
                    router.queued({"id": "job", "steps": [work["path"]]})
                with self.assertRaisesRegex(storage.Held, "trim or restore"), edit():
                    self.fail("concurrent editor")
                with self.assertRaisesRegex(storage.Held, "trim or restore"):
                    storage.Router(base / "copy", router.control).bind_copy(router.root)
                router.finish(router.lease(other["id"], "unrelated"))
                raise KeyboardInterrupt
            router.finish(router.lease(work["id"], "after"))
            router.release(review["id"], review["generation"], lambda _: None)
            with self.assertRaisesRegex(storage.Held, "unavailable"), edit():
                self.fail("trim lacks its inventory")
            with router.edit_export(work["id"], work["generation"]):
                pass  # restore needs only its note

    @cost("tool")
    def test_only_what_git_holds_goes_and_it_all_comes_back(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            base = Path(tmp).resolve()
            repo, state, outside = base / "repo", base / "state", base / "outside"
            job = "20260101-000000-made-up-job-0000"

            def git(*args):
                return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], cwd=repo, check=True,
                                      capture_output=True, text=True).stdout.strip()

            names = ("same", "deep/er/same", "gone[1]*", "changed", "again", "late", "moved", "forged", "script",
                     "deep/named/er/kept", "kept.txt", "linked/x", "first.txt", "then-empty/gone")
            for name in names:
                (repo / name).parent.mkdir(parents=True, exist_ok=True)
                (repo / name).write_text(name)
            (repo / "link").symlink_to("same")
            (repo / "deleted-link").symlink_to("same")
            git("init", "-q"), git("add", "-A")
            commit = git("commit-tree", "-m", "made up", git("write-tree"))
            git("update-ref", "HEAD", commit)

            router = storage.Router(base / "volume", base / "journal")
            router.initialize()
            attempt = attempts.begin(state, job, commit, "test")
            one = attempt.id
            allocated = router.allocate("work", job, "test", allocation=one)
            attempt.save(storage={**allocated, "access": storage.ORDINARY})
            folder = attempt._bulk = Path(allocated["path"])
            (work := folder / "work").mkdir(parents=True)
            export = subprocess.check_output(["git", "archive", commit], cwd=repo)
            subprocess.run(["tar", "-x", "-C", work], input=export, check=True)
            (work / "gone[1]*").unlink()                        # what the job did: it deleted, changed and replaced files
            (work / "then-empty/gone").unlink()
            (work / "deleted-link").unlink()
            (work / "changed").write_text("CHANGED")
            os.utime(work / "changed", ns=(os.stat(work / "same").st_mtime_ns,) * 2)
            (work / "again").write_text("again")                # the same text, but the job wrote it: it stays
            (work / "script").chmod(0o755)
            (work / "made").write_text("by the job")
            (work / "linked/x").unlink(), (work / "linked").rmdir(), outside.mkdir()
            (outside / "x").write_text("linked/x")
            (work / "linked").symlink_to(outside)
            time.sleep(.02)
            attempt.captured("sealed", {"logs": "L", "outputs": "O"}, number=1)
            review = storage_review.handoff(router, attempt, {"id": job}, tool.capture, repo)
            result = {"finishedAt": datetime.now(timezone.utc).isoformat(), "sourceCommit": commit,
                      "attempt": {"id": one}, "storage": {"review": review}}
            (attempt.folder / "result.json").write_text(json.dumps(result))
            attempt.finished("passed")
            router.collected(job, one)
            time.sleep(.02)
            (work / "late").write_text("LATE")                  # after its end: a new text, and what a move to another drive does
            (work / "forged").write_text("FORGED")
            for name in ("moved", "forged"):
                os.utime(work / name, ns=(os.stat(work / "same").st_mtime_ns,) * 2)
            originals = {"L": {"state": "remote_verified", "job": job, "attempt": 1},
                         "O": {"state": "missing_input", "job": job, "attempt": 1}}
            archive = mock.Mock(**{"occurrence_states.return_value": originals})
            with mock.patch.object(tool, "ROOT", repo), mock.patch.object(tool.pipeline, "open_archive", lambda: archive), \
                    mock.patch.object(attempts.os, "fsync", lambda fd: None):
                def left():
                    return {p.relative_to(work).as_posix() for p in work.rglob("*") if p.is_symlink() or p.is_file()}

                def stays():
                    ready, why = tool.folders(router, state)
                    return "ready" if ready else next(iter(why))
                before, was = left(), attempts.fingerprint(work)
                git("update-ref", "refs/remotes/origin/develop", git("commit-tree", "-m", "other", commit + "^{tree}"))
                self.assertEqual(stays(), "commit not reachable from local origin/develop")
                git("update-ref", "refs/remotes/origin/develop", "HEAD")
                originals["L"]["state"] = "sealed"
                self.assertEqual(stays(), "originals not verified in the archive")
                originals["L"]["state"] = "remote_verified"
                with mock.patch.dict(originals["L"], attempt=2):
                    self.assertEqual(stays(), "originals not verified in the archive")
                [ready], _ = tool.folders(router, state)
                lease = router.lease(one, job)
                self.assertEqual(stays(), "not finished and collected")
                with self.assertRaisesRegex(ValueError, "in use"):
                    tool.trim(ready)
                router.finish(lease)
                self.assertFalse((folder / tool.NOTE).exists())

                gone, unlink = {"same", "deep/er/same", "moved", "first.txt"}, os.unlink
                with self.assertRaisesRegex(ValueError, "work allocation changed"):
                    tool.trim({**ready, "id": "another"})
                with mock.patch.object(tool.capture, "_git_blob", lambda path: "another"), self.assertRaisesRegex(ValueError, "runner.s list"):
                    tool.trim(ready, {"deep/named", "kept.txt"})  # the spot check disagrees with the runner's list
                keep = {"deep/named", "kept.txt"}
                self.assertEqual(tool.plan(ready, keep, verify_all=True), tool.plan(ready, keep))
                with mock.patch.object(tool.capture, "_git_blob", lambda path: "another"):
                    self.assertEqual(tool.plan(ready, keep, verify_all=True)[0], {})  # nothing goes unless it was read and is the same
                self.assertEqual(left(), before)

                def stop_after_one(path, **kwargs):
                    if stop.call_count > 1:
                        raise KeyboardInterrupt()
                    unlink(path, **kwargs)

                with mock.patch.object(tool.os, "unlink", side_effect=stop_after_one) as stop, self.assertRaises(KeyboardInterrupt):
                    tool.trim(ready, {"deep/named", "kept.txt"})
                self.assertEqual(len(left()), len(before) - 1)
                work.rename(folder / "original")
                work.symlink_to(folder / "original")
                with self.assertRaises(ValueError):
                    tool.trim(ready)
                work.unlink()
                (folder / "original").rename(work)
                self.assertEqual(stays(), "ready")
                write, timestamp = attempts.write_durably, (work / "same").stat().st_mtime_ns

                def edit_after_plan(path, note):
                    write(path, note)
                    (work / "same").write_text("EDIT")

                with mock.patch.object(attempts, "write_durably", edit_after_plan), self.assertRaisesRegex(ValueError, "changed since planning"):
                    tool.trim(ready, {"deep/named", "kept.txt"})
                self.assertEqual((work / "same").read_text(), "EDIT")
                (work / "same").write_text("same")
                os.utime(work / "same", ns=(timestamp, timestamp))
                self.assertEqual(tool.trim(ready, {"deep/named", "kept.txt"})["files"], len(gone))
                self.assertEqual((left(), (outside / "x").read_text()), (before - gone, "linked/x"))
                self.assertFalse((work / "deep/er").exists())
                self.assertTrue((work / "then-empty").is_dir())
                self.assertEqual(tool.folders(router, state), ([], collections.Counter(trimmed=1)))

                with tool.exclusive(folder):
                    self.assertEqual(tool.restore(router, job), 1)
                (work / "same").write_text("sa")
                self.assertEqual(tool.restore(router, job), 1)
                self.assertEqual(tool.note_of(folder)["state"], "trimmed")
                self.assertEqual((work / "same").read_text(), "sa")
                (work / "same").unlink()
                (work / "deep/er").symlink_to(outside)
                self.assertEqual(tool.restore(router, job), 1)
                self.assertFalse((outside / "same").exists())
                (work / "deep/er").unlink()
                run, notes = subprocess.run, []

                def synced(command, **options):
                    return notes.append(tool.note_of(folder)["state"]) if command[0] == "sync" else run(command, **options)

                with mock.patch.object(tool.subprocess, "run", synced), mock.patch.object(storage, "configured", return_value=router), \
                        tool.exclusive(router.root / "work"):   # other folders are being trimmed
                    self.assertEqual(tool.main(["restore", job]), 0)
                self.assertEqual(notes, ["trimmed"])        # the files are on the drive before the note says so
                self.assertEqual(left(), before)
                self.assertEqual((work / "changed").read_text(), "CHANGED")
                self.assertEqual((work / "deep/er/same").read_bytes(), (repo / "deep/er/same").read_bytes())
                self.assertEqual((work / "deep/er/same").stat().st_nlink, 1)
                self.assertEqual(attempts.fingerprint(work), was)   # names, sizes and times
                self.assertEqual(stays(), "restored")

                (repo / "note.md").write_text(f"see /srv/x/proof-data/work/{job}/{one}/work/deep/named, and work/{job}/{one}/work/same")
                git("add", "note.md")
                self.assertEqual(tool.named(repo), {one: {"deep/named"}})
                with self.assertRaises(ValueError):
                    tool.named(outside)

    def test_incomplete_blob_never_becomes_an_existing_file_on_retry(self):
        with tempfile.TemporaryDirectory() as tmp, tool.directory(tmp, "") as fd:
            digest = "0" * 40
            stream = io.BytesIO(f"{digest} blob 5\ncut".encode())
            with self.assertRaisesRegex(ValueError, "incomplete blob"):
                tool.restore_blob(stream, fd, "final", (False, digest, 5), 0)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_a_failed_reference_search_stops_all_trimming(self):
        with mock.patch.object(tool, "named", side_effect=ValueError("read failed")), \
                mock.patch.object(tool, "ProcessPoolExecutor") as pool, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(tool.trim_all([{}]), 1)
            pool.assert_not_called()


if __name__ == "__main__":
    unittest.main()
