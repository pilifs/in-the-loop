"""Competing first reads use fresh evidence. No real send, clock delay or Git access."""
import fcntl
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.python import itl_work as itl
from factory.base.problem import Problem
from factory.services import dispatch_line as line, dispatch_recipient as recipient
from factory.services.dispatch_files import Vault
from factory.services.pair_dispatch import slot
from factory.test_dispatch_groups import DispatchFixture


class Contention(DispatchFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.d.vault = Vault(Path(self.enterContext(tempfile.TemporaryDirectory())).resolve())
        self.other = os.open(self.d.vault.folder, os.O_RDONLY | os.O_DIRECTORY)
        self.addCleanup(os.close, self.other)

    def competing(self):
        try:
            fcntl.flock(self.other, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        fcntl.flock(self.other, fcntl.LOCK_UN)
        return True

    # guards: esc-7b5c32e10f4042b4874653c60c2f47ca
    def test_retry_excludes_the_competing_reader_and_rechecks_the_ticket(self):
        # The competitor advances the head at every uncoordinated attempt.
        # Test contention before ticket validation as well as at the effect.
        original, observations = self.desk.ticket, []

        def ticket(*args, **kwargs):
            observations.append(self.competing())
            return original(*args, **kwargs)

        save = self.d.work.apply.side_effect

        def write(*changes, **kwargs):
            if self.competing():
                raise itl.Refused("headMoved", "another first read")
            return save(*changes, **kwargs)

        self.d.work.apply.side_effect = write
        with patch.object(self.desk, "ticket", ticket):
            text = self.desk.read(self.ref, self.actor, with_receipt=True)
        self.assertEqual(observations, [True, False])
        self.assertTrue(self.competing())
        self.assertEqual(self.desk.read(self.ref, self.actor, with_receipt=True), text)
        self.assertEqual(self.d.work.apply.call_count, 2)
        self.assertEqual(self.records[self.ref]["command"]["state"], "read")

    def test_replacement_after_conflict_refuses_and_releases_the_lock(self):
        def replace(*args, **kwargs):
            self.values[slot(self.desk.manifest(self.batch)["draft"])] = ("cancelled", 3)
            raise itl.Refused("headMoved", "withdrawn during the read")

        self.d.work.apply.side_effect = replace
        with self.assertRaisesRegex(Problem, "cancelled"):
            self.desk.read(self.ref, self.actor)
        self.assertEqual(self.d.work.apply.call_count, 1)
        self.assertTrue(self.competing())
        self.assertEqual(self.records[self.ref]["command"]["state"], "pending")

    def test_timeout_under_another_lock_makes_no_second_attempt(self):
        fcntl.flock(self.other, fcntl.LOCK_EX)
        self.d.work.apply.side_effect = itl.Refused("headMoved", "busy")
        with patch.object(recipient, "time") as clock:
            clock.monotonic.side_effect = [0, 30]
            with self.assertRaisesRegex(Problem, "retry"):
                self.desk.read(self.ref, self.actor)
            clock.sleep.assert_not_called()
        self.assertEqual(self.d.work.apply.call_count, 1)
        self.assertEqual(self.records[self.ref]["command"]["state"], "pending")

    def test_five_conflicts_with_an_independent_writer_still_stop(self):
        self.d.work.apply.side_effect = itl.Refused("headMoved", "independent writes")
        with self.assertRaises(itl.Refused):
            self.desk.read(self.ref, self.actor)
        self.assertEqual(self.d.work.apply.call_count, 5)
        self.assertTrue(self.competing())
        self.assertEqual(self.records[self.ref]["command"]["state"], "pending")


class Observations(DispatchFixture, unittest.TestCase):
    # guards: esc-565ce06f5c5242508f38d81e38291e4e
    def test_unavailable_ancestry_preserves_the_batch_and_its_wait(self):
        from factory.services import dispatch_blanket_audit as audit, dispatch_wait as watch

        origin = dict(name=self.desk.manifest(self.batch)["author"])

        def probe(args, **kwargs):
            if "refs/remotes/origin/develop" in args:
                return subprocess.CompletedProcess(args, 128, b"")
            if "merge-base" in args or timeout:
                raise subprocess.TimeoutExpired(args, 5)
            return subprocess.CompletedProcess(args, 0, b"a" * 40)

        review = dict(event=dict(data=dict(revision="b" * 40)))
        with (patch.object(line, "git", self.original_git), patch.object(line.subprocess, "run", probe),
              patch.object(watch, "advisor", return_value=origin), patch.object(watch, "undecided", return_value=False),
              patch.object(self.d, "proposal", return_value=dict(origin=origin)),
              patch.object(audit.sources, "reviewed", return_value=(None, review))):
            for timeout in (False, True):
                with self.subTest(tip_timeout=timeout):
                    row, = self.desk.status(self.batch)
                    self.assertEqual(row["availability"], "awaiting landing")
                    self.assertTrue(watch.drain(self.desk, self.actor, [self.batch])[2])
                    self.assertEqual(audit.landing(self.d, dict(blanket=dict(hold=False)), self.batch,
                                                   dict(team="Birch", round="autumn")), "not confirmed on develop")
                    with self.assertRaisesRegex(Problem, "cannot check the writer line"):
                        self.desk.read(self.ref, self.actor)
        self.d.work.apply.assert_not_called()
        self.d.programs.queue.assert_not_called()

    def setUp(self):
        self.original_git = line.git
        super().setUp()
        self.d.vault = Vault(Path(self.enterContext(tempfile.TemporaryDirectory())).resolve())


class Ancestry(unittest.TestCase):
    # guards: esc-f71c5fe4c9084360aa58d3034e194013
    def test_a_timed_out_ancestry_probe_is_not_a_negative_answer(self):
        d = Mock()
        d.vault.folder = Path("trial") / "private"

        def invoke(args, **kwargs):
            self.assertEqual(kwargs["timeout"], 5)
            if "merge-base" in args:
                if isinstance(outcome, Exception):
                    raise outcome
                return subprocess.CompletedProcess(args, outcome, b"")
            return subprocess.CompletedProcess(args, 0, b"a" * 40)

        with patch.object(line.subprocess, "run", invoke):
            for outcome in (subprocess.TimeoutExpired([], 5), OSError(), 128):
                with self.subTest(outcome), self.assertRaisesRegex(Problem, "cannot check the writer line"):
                    line.check(d, ["b" * 40])
            outcome = 1
            with self.assertRaisesRegex(Problem, "waiting for the landing"):
                line.check(d, ["b" * 40])
            outcome = 0
            line.check(d, ["b" * 40])


if __name__ == "__main__":
    unittest.main()
