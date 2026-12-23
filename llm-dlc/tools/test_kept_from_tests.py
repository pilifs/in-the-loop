#!/usr/bin/env python3
"""No test writes the traces of the checkout its tools run from (sync.kept_from_tests).

On 2026-12-03 a commit synced sessions that no session had touched: a test of `cmd_sync` ran on this checkout's own
traces, and `end_idle_elsewhere` marked `ended` every session whose manifest said `open` and whose transcript was
not among the test's three made-up ones. The manifests are tracked files, so the next `sync.py commit` found those
sessions changed and processed them again, a 190 MB log among them. The test runner now marks every test it starts
(`ITL_UNDER_TEST`, lib/tools/test_costs.py), and under that mark sync refuses the write where it would happen.

In process, and it writes nothing into the real folder: the refusals are the point.

Run: python3 -m unittest llm-dlc/tools/test_kept_from_tests.py
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from factory.older import sync  # noqa: E402

MADE_UP = "made-up-session-of-test-kept-from-tests"


class KeptFromTests(unittest.TestCase):
    def setUp(self):
        marked = mock.patch.dict(os.environ, {sync.UNDER_TEST: "1"})
        marked.start()
        self.addCleanup(marked.stop)
        self.assertFalse((sync.OWN_TRACES / MADE_UP).exists())
        self.addCleanup(lambda: self.assertFalse((sync.OWN_TRACES / MADE_UP).exists(), "nothing was written into the real traces"))

    def test_the_folder_is_the_one_of_the_checkout_this_file_is_in(self):
        self.assertEqual(sync.OWN_TRACES, Path(__file__).resolve().parents[1] / "traces")
        with mock.patch.object(sync, "TRACES", Path("/made/up/traces")):
            self.assertEqual(sync.OWN_TRACES, Path(__file__).resolve().parents[1] / "traces", "whatever a test points TRACES at")

    def test_a_write_into_this_checkouts_traces_is_refused_where_it_happens(self):
        for write in (lambda: sync.atomic_write(sync.OWN_TRACES / MADE_UP / "manifest.json", "{}\n"),
                      lambda: sync.write_if_changed(sync.OWN_TRACES / MADE_UP / "summary.md", "made up\n"),
                      lambda: sync.save_manifest(MADE_UP, {"status": "ended"}),
                      lambda: sync.store_log(MADE_UP, b"{}\n"),
                      lambda: sync.atomic_write(Path(os.path.relpath(sync.OWN_TRACES / MADE_UP / "manifest.json")), "{}\n")):
            with self.subTest(write=write), self.assertRaises(sync.TestWroteTraces) as refused:
                write()
            self.assertIn("point sync.TRACES (and sync.REPO) at a folder of the test's own", str(refused.exception))
        self.assertTrue(issubclass(sync.TestWroteTraces, AssertionError), "a failure of the test, and no error a cache write swallows")
        self.assertFalse(issubclass(sync.TestWroteTraces, OSError))

    def test_ending_idle_sessions_cannot_rewrite_a_real_manifest(self):
        # What the test of cmd_sync did until 2026-12-04, on a made-up session: its manifest says `open`, and its
        # transcript is on no machine.
        idle = {MADE_UP: {"session_id": MADE_UP, "status": "open", "ended": "2026-01-01T01:00:00Z"}}
        with mock.patch.object(sync, "all_manifests", return_value=idle), mock.patch.object(sync, "standing_sessions", return_value={}), \
                mock.patch.object(sync, "transcript_anywhere", return_value=None), self.assertRaises(sync.TestWroteTraces):
            sync.end_idle_elsewhere(set())

    def test_a_folder_of_the_tests_own_is_written_as_before(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(sync, "REPO", Path(tmp)), mock.patch.object(sync, "TRACES", Path(tmp) / "traces"):
            sync.save_manifest(MADE_UP, {"status": "ended"})
            self.assertEqual(sync.load_manifest(MADE_UP)["status"], "ended")
            idle = {MADE_UP: {"session_id": MADE_UP, "status": "open", "ended": "2026-01-01T01:00:00Z"}}
            with mock.patch.object(sync, "all_manifests", return_value=idle), mock.patch.object(sync, "standing_sessions", return_value={}), \
                    mock.patch.object(sync, "transcript_anywhere", return_value=None):
                self.assertEqual(sync.end_idle_elsewhere(set()), [MADE_UP])
        with tempfile.TemporaryDirectory() as tmp:  # and what is not a trace is nobody's to refuse
            sync.atomic_write(Path(tmp) / "state" / "cache.json", "{}")
            self.assertEqual((Path(tmp) / "state" / "cache.json").read_text(), "{}")

    def test_a_test_reads_this_checkouts_repository_as_it_is_and_snapshots_nothing(self):
        asked = []

        def ran(argv, **kwargs):
            asked.append((argv, kwargs["cwd"]))
            return mock.Mock(returncode=0, stdout="", stderr="")

        with mock.patch.object(sync.subprocess, "run", ran):
            sync.jj("log", "-r", "@")
            with tempfile.TemporaryDirectory() as tmp, mock.patch.object(sync, "REPO", Path(tmp)):
                sync.jj("log", "-r", "@")  # a repository of the test's own: jj as any command runs it
            with mock.patch.dict(os.environ):
                os.environ.pop(sync.UNDER_TEST, None)
                sync.jj("log", "-r", "@")  # and outside a test run
        own, made_up, outside = asked
        self.assertEqual(own[1], sync.OWN_REPO)
        self.assertIn("--ignore-working-copy", own[0])
        self.assertEqual(own[0][-3:], ["log", "-r", "@"])
        self.assertNotIn("--ignore-working-copy", made_up[0])
        self.assertNotIn("--ignore-working-copy", outside[0])

    def test_outside_a_test_run_nothing_is_refused(self):
        with mock.patch.dict(os.environ):
            os.environ.pop(sync.UNDER_TEST, None)
            self.assertIsNone(sync.kept_from_tests(sync.OWN_TRACES / MADE_UP / "manifest.json"), "a sync's own write")


if __name__ == "__main__":
    unittest.main()
