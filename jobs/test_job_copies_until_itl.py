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
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class JobCopies(unittest.TestCase):
    @cost("tool")
    def test_only_what_git_holds_goes_and_it_all_comes_back(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            base = Path(tmp).resolve()
            repo, state, outside = base / "repo", base / "state", base / "outside"
            job, one = "20260101-000000-made-up-job-0000", "20260101-000000-made-up-job-0000.001.abc"

            def git(*args):
                return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], cwd=repo, check=True,
                                      capture_output=True, text=True).stdout.strip()

            names = ("same", "deep/er/same", "gone[1]*", "changed", "again", "late", "moved", "forged", "script", "deep/named/er/kept", "kept.txt", "linked/x")
            for name in names:
                (repo / name).parent.mkdir(parents=True, exist_ok=True)
                (repo / name).write_text(name)
            (repo / "link").symlink_to("same")
            git("init", "-q"), git("add", "-A"), git("commit", "-qm", "made up")
            commit = git("rev-parse", "HEAD")

            router = storage.Router(base / "volume", base / "journal")
            router.initialize()
            folder = Path(router.allocate("work", job, "test", allocation=one)["path"])
            (work := folder / "work").mkdir(parents=True)
            subprocess.run(f"git archive {commit} | tar -x -C '{work}'", shell=True, cwd=repo, check=True)
            (work / "gone[1]*").unlink()                            # what the job did: it deleted, changed and replaced files
            (work / "changed").write_text("CHANGED")            # as long as before, and with the time put back: the runner's list tells
            os.utime(work / "changed", ns=(os.stat(work / "same").st_mtime_ns,) * 2)
            (work / "again").write_text("again")                # the same text, but the job wrote it: it stays
            (work / "script").chmod(0o755)
            (work / "made").write_text("by the job")
            (work / "linked/x").unlink(), (work / "linked").rmdir(), outside.mkdir()
            (outside / "x").write_text("linked/x")
            (work / "linked").symlink_to(outside)
            time.sleep(.02)
            record = state / attempts.FOLDER / job / "001-abc"
            record.mkdir(parents=True)
            (record / "result.json").write_text(json.dumps({"finishedAt": datetime.now(timezone.utc).isoformat()}))
            (record / attempts.RECORD).write_text(json.dumps({"state": "finished", "source": commit, "capture": {"occurrences": {"logs": "L", "outputs": "O"}}}))
            time.sleep(.02)
            (work / "late").write_text("LATE")                  # after its end: a new text, and what a move to another drive does
            (work / "forged").write_text("FORGED")
            for name in ("moved", "forged"):
                os.utime(work / name, ns=(os.stat(work / "same").st_mtime_ns,) * 2)
            review = router.allocate("scratch", job, "test")
            listed = [{"path": p} for p in ("changed", "made", "linked", "link")]
            (Path(review["path"]) / "review.json").write_text(json.dumps({"attempt": one, "source": commit, "members": listed}))
            with router.writer() as db:
                db.execute("INSERT INTO settings VALUES(?,?)", ("review/" + one, review["id"]))
                router.event(db, "collection complete", one)

            originals = {"L": {"state": "remote_verified"}, "O": {"state": "missing_input"}}
            archive = mock.Mock(**{"occurrence_states.return_value": originals})
            with mock.patch.object(tool, "ROOT", repo), mock.patch.object(tool.pipeline, "open_archive", lambda: archive), \
                    mock.patch.object(attempts.os, "fsync", lambda fd: None):
                def left():
                    return {p.relative_to(work).as_posix() for p in work.rglob("*") if p.is_symlink() or p.is_file()}

                def stays():
                    ready, why = tool.folders(router, state)
                    return "ready" if ready else next(iter(why))
                before, was = left(), attempts.fingerprint(work)
                git("commit", "--allow-empty", "-qm", "pushed"), git("update-ref", "refs/remotes/origin/develop", git("commit-tree", "-m", "other", commit + "^{tree}"))
                self.assertEqual(stays(), "commit not on GitHub's develop")
                git("update-ref", "refs/remotes/origin/develop", "HEAD")
                originals["L"]["state"] = "sealed"
                self.assertEqual(stays(), "originals not verified in the archive")
                originals["L"]["state"] = "remote_verified"
                lease = router.lease(one, job)
                self.assertEqual(stays(), "not finished and collected")
                router.finish(lease)
                [ready], _ = tool.folders(router, state)

                gone, unlink = {"same", "deep/er/same", "moved"}, os.unlink
                with mock.patch.object(tool.capture, "_git_blob", lambda path: "another"), self.assertRaises(ValueError):
                    tool.trim(ready, {"deep/named", "kept.txt"})  # the spot check disagrees with the runner's list
                with self.assertRaisesRegex(ValueError, "another attempt"):
                    tool.trim({**ready, "id": "another"})
                self.assertEqual(left(), before)
                with mock.patch.object(tool.os, "unlink", mock.Mock(side_effect=[unlink, KeyboardInterrupt])) as stop, self.assertRaises(KeyboardInterrupt):
                    stop.side_effect = lambda path: unlink(path) if stop.call_count == 1 else (_ for _ in ()).throw(KeyboardInterrupt())
                    tool.trim(ready, {"deep/named", "kept.txt"})
                self.assertEqual(len(left()), len(before) - 1)
                self.assertEqual(stays(), "ready")
                self.assertEqual(tool.trim(ready, {"deep/named", "kept.txt"})["files"], len(gone))
                self.assertEqual((left(), (outside / "x").read_text()), (before - gone, "linked/x"))
                self.assertFalse((work / "deep/er").exists())
                self.assertEqual(tool.folders(router, state), ([], collections.Counter(trimmed=1)))

                self.assertEqual(tool.restore(router, job), 0)
                self.assertEqual(left(), before)
                self.assertEqual(attempts.fingerprint(work), was)   # names, sizes and times
                self.assertEqual(stays(), "restored")

                (record / attempts.RECORD).write_text("{}")
                (repo / "note.md").write_text(f"see /srv/x/proof-data/work/{job}/{one}/work/deep/named, and work/{job}/{one}/work/same")
                git("add", "note.md")
                self.assertEqual(tool.named(repo), {one: {"deep/named"}})
                with self.assertRaises(RuntimeError):  # a search that failed doesn't mean that nothing is named
                    tool.named(outside)


if __name__ == "__main__":
    unittest.main()
