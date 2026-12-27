"""Offline pairing and expiry with a fixture clock. No network or persistent state."""
from itertools import count
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.contracts.pairs_briefing_v1 import check as contract
from factory.services import pair_briefing_auth as auth


ORIGIN = "http://127.0.0.1:31001"
OTHER = "http://127.0.0.1:31002"
START = 1_900_000_000_000
MINUTE = 60_000


class Pairing(unittest.TestCase):
    def setUp(self):
        # Every example is constructed in memory and discarded with this test.
        numbers = count(1)
        self.enterContext(patch.object(auth.secrets, "token_hex", side_effect=lambda n: next(numbers).to_bytes(n).hex()))
        self.gate = auth.Gate()

    def refused(self, code, operation, *args, **kwargs):
        with self.assertRaises(auth.AuthError) as caught:
            operation(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)
        self.assertTrue(str(caught.exception) == code)

    def pair(self, now=START, read_only=False):
        proof = self.gate.issue(now, read_only=read_only)
        return self.gate.exchange(proof, ORIGIN, now)["session"]

    def test_one_use_and_only_the_first_valid_exchange_pins_the_origin(self):
        gate = self.gate
        proof = gate.issue(START)
        self.refused("unpaired", gate.exchange, "0" * 64, OTHER, START)
        for invalid in (None, "", "https://127.0.0.1:1", "http://localhost:1", "http://127.0.0.1:0",
                        "http://127.0.0.1:01", "http://127.0.0.1:65536", ORIGIN + "/", ORIGIN + "\n"):
            self.refused("withheld", gate.exchange, proof, invalid, START)
        at = START + MINUTE - 1
        session = gate.exchange(proof, ORIGIN, at)
        contract.validate("session", contract.encode(session), status=200, now=at)
        self.assertTrue(proof != session["session"])
        self.assertEqual(session["capabilities"], ["briefing.read", "briefing.refresh"])
        self.assertEqual(session["expiresAtMs"], at + 120 * MINUTE)
        self.refused("unpaired", gate.exchange, proof, ORIGIN, at)
        self.refused("unpaired", gate.check, proof, ORIGIN, at)
        self.refused("withheld", gate.check, session["session"], OTHER, at)
        second = gate.issue(at)
        self.refused("withheld", gate.exchange, second, OTHER, at)
        self.refused("unpaired", gate.exchange, second, ORIGIN, at + MINUTE)

    def test_read_only_polling_and_rejected_changes_never_renew(self):
        gate = auth.Gate(ORIGIN)
        proof = gate.issue(START, read_only=True)
        self.refused("withheld", gate.exchange, proof, OTHER, START)
        response = gate.exchange(proof, ORIGIN, START)
        self.assertEqual(response["capabilities"], ["briefing.read"])
        token = response["session"]
        response["capabilities"].append("briefing.refresh")
        end = START + 30 * MINUTE
        self.assertTrue(gate.check(token, None, end - 1, read=True))
        self.assertTrue(gate.check(token, ORIGIN, end - 1))
        self.refused("withheld", gate.accepted, token, end - 1)
        self.refused("unpaired", gate.check, token, None, end, read=True)

    def test_only_new_acceptance_moves_idle_deadline_and_never_the_absolute_limit(self):
        gate = self.gate
        fresh, repeated = self.pair(), self.pair()
        for minute in (10, 20, 29):
            self.assertFalse(gate.check(repeated, ORIGIN, START + minute * MINUTE))
        gate.accepted(fresh, START + 29 * MINUTE)
        self.refused("unpaired", gate.accepted, repeated, START + 30 * MINUTE)
        self.assertFalse(gate.check(fresh, ORIGIN, START + 30 * MINUTE))
        for minute in (58, 87, 116):
            gate.accepted(fresh, START + minute * MINUTE)
        end = START + 120 * MINUTE
        self.assertFalse(gate.check(fresh, ORIGIN, end - 1))
        self.refused("unpaired", gate.check, fresh, ORIGIN, end)

    def test_read_limit_is_per_session_and_rolls_without_charging_changes(self):
        self.gate = auth.Gate(reads_per_minute=2)
        gate = self.gate
        first, second = self.pair(), self.pair()
        self.refused("withheld", gate.check, first, None, START)
        self.refused("withheld", gate.check, first, OTHER, START, read=True)
        gate.check(first, None, START, read=True)
        gate.check(first, None, START + 1, read=True)
        gate.check(first, ORIGIN, START + 1)
        gate.check(second, None, START + 1, read=True)
        self.refused("limited", gate.check, first, None, START + MINUTE - 1, read=True)
        gate.check(first, None, START + MINUTE, read=True)
        self.refused("limited", gate.check, first, None, START + MINUTE, read=True)
        gate.check(first, None, START + MINUTE + 1, read=True)

    def test_logout_is_local_reset_includes_unspent_proofs(self):
        gate = self.gate
        first, second, unused = self.pair(), self.pair(), gate.issue(START)
        gate.end(first)
        self.refused("unpaired", gate.check, first, ORIGIN, START)
        self.assertFalse(gate.check(second, ORIGIN, START))
        gate.reset()
        self.refused("unpaired", gate.check, second, ORIGIN, START)
        self.refused("unpaired", gate.exchange, unused, ORIGIN, START)
        self.refused("withheld", gate.exchange, gate.issue(START), OTHER, START)

    def test_bounded_pools_keep_existing_entries_and_recover_capacity(self):
        gate = self.gate
        with patch.object(auth, "MAX_PROOFS", 1), patch.object(auth, "MAX_SESSIONS", 1):
            proof = gate.issue(START)
            self.refused("limited", gate.issue, START)
            first = gate.exchange(proof, ORIGIN, START)["session"]
            waiting = gate.issue(START)
            self.refused("limited", gate.exchange, waiting, ORIGIN, START)
            gate.check(first, ORIGIN, START)
            gate.end(first)
            gate.exchange(waiting, ORIGIN, START)
            gate.issue(START)
            self.pair(START + 30 * MINUTE)

    def test_invalid_clock_and_random_collisions_fail_closed(self):
        gate = self.gate
        for invalid in (False, True, 0, -1, 1.5, "10", 1 << 53):
            self.refused("withheld", gate.issue, invalid)
        proof = gate.issue(START)
        self.refused("withheld", gate.exchange, proof, ORIGIN, START - 1)
        for bad in ("0" * 64, proof):
            with patch.object(auth.secrets, "token_hex", return_value=bad):
                self.refused("withheld", gate.exchange, proof, ORIGIN, START)
        token = gate.exchange(proof, ORIGIN, START)["session"]
        for invalid in (None, "0" * 64, token + "\n", token[:-1], token.encode()):
            self.refused("unpaired", gate.check, invalid, ORIGIN, START)
        self.refused("withheld", gate.issue, (1 << 53) - 1)
