"""Interrupt the supervisor without requiring a cluster or a live writer."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from loop_review import digest, encode
from loop_review.quorum import ownership


HEADER = digest(b"partition")
ZERO = (0, digest(b"installation"))
ONE = (1, digest(b"first"))
TWO = (2, digest(b"second"))


def sealed(current, pending=None):
    data = encode(["itl-writer/v1", HEADER, current, pending])
    return data + b"\n" + digest(data).encode()


class Handoff(unittest.TestCase):
    def test_only_one_matching_confirmation_can_settle_a_transfer(self):
        initial = ownership.register(HEADER, ZERO[1])
        self.assertEqual(initial, sealed(ZERO))
        for reply in (ZERO, TWO, (True, ONE[1]), (1., ONE[1]), (1, TWO[1]), None, ONE):
            request = ownership.prepare(HEADER, initial, ZERO, ONE[1])
            self.assertEqual((request.source, request.previous, request.requested, request.record),
                             ("Fresh", ZERO, ONE, sealed(ZERO, ONE)))
            if reply is ONE:
                self.assertEqual(request.confirm(reply), sealed(ONE))
            else:
                with self.assertRaises(ValueError):
                    request.confirm(reply)
            with self.assertRaises(ValueError):
                request.confirm(ONE)

    def test_corruption_foreign_stamps_and_generation_wrap_never_request_a_swap(self):
        pending = sealed(ZERO, ONE)
        for raw in (pending[:-1], pending + b"\n", sealed(ZERO, TWO), sealed(ZERO, (1, ZERO[1])),
                    sealed((False, ZERO[1])), sealed(ZERO, (1., ONE[1]))):
            with self.assertRaises(ValueError):
                ownership.prepare(HEADER, raw, ZERO, TWO[1])
        for foreign in (TWO, (0, ONE[1]), (1, ZERO[1]), (False, ZERO[1]), (1., ONE[1])):
            with self.assertRaises(ValueError):
                ownership.prepare(HEADER, pending, foreign, TWO[1])
        with self.assertRaises(ValueError):
            ownership.prepare(HEADER, pending, ZERO, None)
        with self.assertRaises(ValueError):
            ownership.prepare(TWO[1], pending, ZERO, TWO[1])
        last = (2**64 - 1, ONE[1])
        with self.assertRaises(ValueError):
            ownership.prepare(HEADER, sealed(last), last, TWO[1])

    def test_the_lock_survives_replacement_and_both_crashes_leave_one_intent(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder) / "supervisor"
            initial = (0, ownership.install(directory, HEADER))
            receipt = directory / "owner"
            attempts = []
            peer = initial

            def acquire(swap):
                return ownership.acquire(directory, HEADER, lambda: peer, swap)

            def interrupted(previous, requested):
                nonlocal peer
                self.assertEqual(previous, peer)
                self.assertEqual(receipt.read_bytes(), sealed(peer, requested))
                with self.assertRaises(BlockingIOError):
                    acquire(self.fail)
                attempts.append(requested)
                if len(attempts) == 2:
                    peer = requested
                raise OSError("interrupted")

            for _ in range(2):
                with self.assertRaisesRegex(OSError, "interrupted"):
                    acquire(interrupted)
            self.assertEqual(attempts, [peer, peer])
            self.assertEqual(receipt.read_bytes(), sealed(initial, peer))
            source, fresh = acquire(lambda previous, requested: requested)
            self.assertEqual(source, "LostReply")
            self.assertEqual(fresh[0], peer[0] + 1)
            self.assertEqual(receipt.read_bytes(), sealed(fresh))
            # An old peer position is now a rollback.
            swap = Mock()
            with self.assertRaises(ValueError):
                acquire(swap)
            with self.assertRaises(FileExistsError):
                ownership.install(directory, HEADER)
            receipt.unlink()
            with self.assertRaises(FileNotFoundError):
                acquire(swap)
            swap.assert_not_called()

    def test_no_swap_before_sync_and_no_authority_after_a_failed_settlement(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder) / "supervisor"
            initial = (0, ownership.install(directory, HEADER))
            observed = Mock(return_value=initial)
            swap = Mock(side_effect=lambda old, new: new)
            with patch.object(ownership.os, "fsync", side_effect=OSError("unsynced")):
                with self.assertRaisesRegex(OSError, "unsynced"):
                    ownership.acquire(directory, HEADER, observed, swap)
            swap.assert_not_called()
            self.assertEqual((directory / "owner").read_bytes(), sealed(initial))
            with patch.object(ownership.os, "fsync", side_effect=[None, None, OSError("unsynced")]):
                with self.assertRaisesRegex(OSError, "unsynced"):
                    ownership.acquire(directory, HEADER, observed, swap)
            swap.assert_called_once()
            won = swap.call_args.args[1]
            self.assertEqual((directory / "owner").read_bytes(), sealed(initial, won))
            observed.return_value = won
            source, grant = ownership.acquire(directory, HEADER, observed, swap)
            self.assertEqual((source, grant[0]), ("LostReply", 2))
