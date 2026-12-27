"""In-process controls for the temporary script producer. No checkout, client or ledger."""
from copy import deepcopy
from contextlib import nullcontext
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from factory.base.refs import encoded, key
from factory.services import script_observations as obs
from factory.services.script_dark import Gap


def edition():
    return {k: key(k) for k in ("classifier", "writer", "rule", "loaded")}


def waiting():
    return dict(request=key("request"), ordinal=1, producer=edition(), state="waiting", settlement="retry")


class Producer(unittest.TestCase):
    def test_ordinary_objects_cannot_start_observation(self):
        with self.assertRaises(Gap):
            obs.Observer(object())

    def test_log_omits_the_lease_and_raw_failure(self):
        log = obs._Log(4096)
        probe = obs._Attempt(SimpleNamespace(loaded=edition(), git=None), log)
        noise = " ".join(("invented", "private", "detail"))
        lease = {"try": 1, "consumer": obs.HANDLER, "token": noise,
                 "event": dict(id=key("request"), revision="a" * 40)}
        probe.delivery(dict(lease=lease), "call", None)
        probe.delivery(dict(lease=lease), "return", ("retry", {"reason": noise}))
        with patch.object(obs.dark, "edition", return_value=edition()):
            probe.finish()
        self.assertNotIn(noise.encode(), log.rows[0])
        self.assertEqual(set(log.read()[0]), set(waiting()))
        self.assertIn("partial-attempt", log.gaps)

    def test_only_fixed_fields_and_opaque_references_can_be_saved(self):
        row = waiting()
        for field in ("reason", "token", "sourceText", "path", "input", "request", "state", "settlement"):
            with self.assertRaises(Gap):
                obs._bounded_row({**row, field: "unexportable"})
        row["producer"]["extra"] = key("other")
        with self.assertRaises(Gap):
            obs._bounded_row(row)

    def test_the_storage_bound_stops_capture_without_truncating_a_row(self):
        row = waiting()
        limit = len(obs._bounded_row(row))
        log = obs._Log(limit)
        log.append(row)
        log.append(dict(row, ordinal=2))
        self.assertEqual((log.bytes, log.read()), (limit, [row]))
        self.assertEqual(log.gaps, {"storage-bound", "observation-lost"})

    def test_loss_or_reordering_is_visible_even_if_the_last_attempt_survives(self):
        for drop in (True, False):
            log = obs._Log(4096)
            log.append(waiting())
            log.append(dict(waiting(), ordinal=2))
            if drop:
                log.rows.pop(0)
            else:
                log.rows.reverse()
            log.read()
            self.assertEqual(log.gaps, {"observation-lost"})

    def test_a_changed_edition_stays_a_gap_after_the_code_changes_back(self):
        log = obs._Log(4096)
        probe = obs._Attempt(SimpleNamespace(loaded=edition()), log)
        probe.row = waiting()
        changed = dict(edition(), writer=key("other"))
        with patch.object(obs.dark, "edition", side_effect=(edition(), changed, edition())):
            probe.edition()
            probe.edition()
            probe.edition()
        self.assertFalse(probe.valid)
        self.assertEqual(log.gaps, {"edition-changed"})

    def test_unexpected_output_never_adds_its_path_to_evidence(self):
        good = dict.fromkeys(obs.PATHS, b"file")
        submission = "projection/" + key("submission")
        event = dict(id=key("fact"), kind="ViewPublished", aggregate=obs.ITEM, cause=submission)
        git = SimpleNamespace(ref=lambda _: key("tree"), ledger=lambda: nullcontext(
            SimpleNamespace(lookup=lambda **_: [event])))
        for files in ({**good, "elsewhere": b"extra"}, {obs.PATHS[0]: b"file"}, {**good, obs.PATHS[0]: None}):
            log = obs._Log(4096)
            probe = obs._Attempt(SimpleNamespace(loaded=edition(), git=git), log)
            probe.row = dict(waiting(), input=key("input"))
            with patch.object(obs.dark, "edition", return_value=edition()):
                probe.outputs({}, "return", files)
                probe.admission(dict(submission=submission), "call", None)
                probe.admission({}, "return", dict(descriptor=key("receipt")))
                probe.publication({}, "return", event)
                probe.settlement = "done"
                probe.finish()
            row, = log.read()
            self.assertEqual((row["event"], row["descriptor"], row["state"]), (event["id"], key("receipt"), "done"))
            self.assertTrue({"files", "seal"}.isdisjoint(row))
            self.assertNotIn(b"elsewhere", log.rows[0])
            self.assertEqual(log.gaps, {"unexpected-output"})
        partial = dict(waiting(), state="admitted", files={path: key(path) for path in obs.PATHS})
        self.assertTrue(obs._bounded_row(partial))
        partial["files"]["unrelated"] = key("extra")
        with self.assertRaises(Gap):
            obs._bounded_row(partial)

    def test_the_interval_keeps_a_repeated_ordinal_after_release(self):
        admitted = dict(waiting(), state="admitted", settlement="released")
        later = dict(waiting(), state="done", settlement="done", event=key("page"), seal={})
        attempts = list(map(obs._attempt, [admitted, later]))
        self.assertEqual([(a["state"], a["ordinal"]) for a in attempts], [("admitted", 1), ("done", 1)])
        self.assertNotIn("event", attempts[0])
        self.assertEqual(attempts[1]["event"], key("page"))

    def test_external_pin_is_required_and_the_file_cannot_claim_real_credit(self):
        packet = dict(form=1, interval={"end": {"source": "fixture"}}, observations=[waiting()], gaps=[])
        pin = key(packet)
        self.assertEqual(obs._read(encoded(packet).encode(), pin), packet)
        changed = deepcopy(packet)
        changed["observations"].clear()
        with self.assertRaises(Gap):
            obs._read(encoded(changed).encode(), pin)
        changed["interval"]["end"]["source"] = "real"
        with self.assertRaises(Gap):
            obs._read(encoded(changed).encode(), key(changed))
