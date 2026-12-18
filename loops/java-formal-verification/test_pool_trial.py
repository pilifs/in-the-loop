"""Compare two labels for the same lookup without contacting any provider."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pool_trial as t


class PoolTrial(unittest.TestCase):
    def test_one_experiment_holds_the_excerpts_and_record_contents_fixed(self):
        h = t.inputs()
        waves = list(t.schedule())
        for a, b in zip(waves[::2], waves[1::2]):
            for left, right in zip(a, b):
                self.assertEqual({left["view"], right["view"]}, set(t.LABELS))
                self.assertEqual({**left, "view": right["view"]}, right)
                for pick in (None, "A", "B", "C"):
                    x, refs = t.packet(h, left, pick)
                    y, other = t.packet(h, right, pick)
                    self.assertEqual(refs, other)
                    self.assertNotEqual(x, y)
                    self.assertEqual(x.splitlines()[:5], y.splitlines()[:5])
                    self.assertEqual(x.splitlines()[8:], y.splitlines()[8:])
                    self.assertNotIn("disposition", x)
                    if left["item"].startswith("diagnostic"):
                        self.assertNotIn("primary-2", refs)

    def mock_trial(self, reply):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        path = Path(tmp) / "private"
        with patch.object(t.subprocess, "check_output", return_value="v1"), \
                patch.object(t.providers, "invoke", side_effect=reply):
            t.run(path, t.inputs())
        return path, (path / "receipts.jsonl").read_bytes()

    def test_public_check_replays_the_route_and_private_check_binds_answers(self):
        def reply(cli, model, prompt, timeout):
            if t.ASK in prompt:
                return t.providers.Reply('{"pick":"A","question":"private question"}')
            return t.providers.Reply('{"parent":"open","seen":"yes","next":"private action"}')

        path, raw = self.mock_trial(reply)
        self.assertNotIn(b"private", raw)
        h = t.verify(raw, t.pin(raw), path)
        self.assertEqual(t.verify(raw, t.pin(raw)).revision, h.revision)
        self.assertIsNone(h.trace("0-0-decide")["included"])
        self.assertEqual(h["0-0-decide"]["facts"]["route"], "plan")
        self.assertTrue(h["0-0-decide/comparison"]["facts"]["matches_parent"])
        self.assertFalse(h["4-0-decide/comparison"]["facts"]["matches_parent"])
        wrong = raw.replace(b'"pick":"A"', b'"pick":"B"', 1)
        with self.assertRaisesRegex(ValueError, "prepared input"):
            t.verify(wrong, t.pin(wrong))
        (path / "0-0-ask.out").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "private bytes"):
            t.verify(raw, t.pin(raw), path)

    def test_only_the_requested_projection_enters_the_return(self):
        h = t.inputs()
        trial = next(t.schedule())[0]
        plan, links = t.packet(h, trial, "A")
        self.assertIn("first-level diagnostic", plan)
        self.assertEqual(links, ["diagnostic-54", "plan-1", "primary-1"])
        replay, links = t.packet(h, trial, "B")
        self.assertIn("highlighted observation: 2.", replay)
        self.assertEqual(links, ["diagnostic-54"])
        self.assertNotIn("Primary search:", replay)
        self.assertNotIn("first-level diagnostic", replay)
        coverage, links = t.packet(h, trial, "C")
        self.assertIn("450 runs", coverage)
        self.assertEqual(links, ["diagnostic-54", "primary-1"])

    def test_public_receipt_replays_both_kinds_of_disagreement(self):
        raw = (t.HERE / "pool-trial.jsonl").read_bytes()
        h = t.verify(raw, "99e118bf790dc7567d8e705479d0bb5096ce9f0c0d4bf81a617e129e513f5f39")
        self.assertEqual(h.revision, "1336039d3b2bf8f41570ea90457a6365368328109025270fabbc239709d04657")
        self.assertEqual(h.search("comparison", "matches_parent", "eq", False).answer()["matches"],
                         ["0-1-decide/comparison"])
        self.assertEqual(h.search("comparison", "matches_focus", "eq", False).answer()["matches"],
                         ["2-1-decide/comparison"])
        self.assertEqual(h["0-1-decide"]["facts"]["route"], "replay")
        self.assertEqual(h["2-1-decide"]["facts"]["route"], "plan")

    def test_an_invalid_answer_cannot_direct_dispatch_or_erase_a_hard_stop(self):
        self.assertEqual(t.choice('{"pick":"C","pick":"B"}', "ask"), {})
        self.assertEqual(t.choice('{"pick":"../other"}', "ask"), {})
        _, raw = self.mock_trial(lambda *args: t.providers.Reply(error="provider limit"))
        h = t.verify(raw, t.pin(raw))
        self.assertEqual(h.search("attempt", "stage", "eq", "ask").answer()["matches"],
                         ["0-0-ask", "0-1-ask"])
        self.assertFalse(h.search("attempt", "stage", "eq", "decide").answer()["matches"])


if __name__ == "__main__":
    unittest.main()
