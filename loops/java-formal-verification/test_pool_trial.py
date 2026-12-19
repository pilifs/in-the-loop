"""Compare two labels for the same lookup without contacting any provider."""
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import pool_status as status
import pool_trial as t


def reply_data(text="", error=""):
    return SimpleNamespace(text=text, error=error, usage={})


class PoolTrial(unittest.TestCase):
    def test_offline_projection_has_no_provider_import(self):
        with patch.dict(sys.modules, {"providers": None}), patch.object(sys, "path", sys.path.copy()):
            del sys.modules["pool_trial"], sys.modules["pool_status"]
            import pool_status as offline

            with patch.object(offline.trial, "live_providers", side_effect=AssertionError("live import")):
                h = offline.inventory(offline.RECEIPTS.read_bytes(), offline.PIN)
                self.assertEqual(h.revision, "ec5b62aeee299777da7488249c9c17e43c3fb11c646e1433ef6a585dfe2646ae")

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

    def mock_trial(self, reply, followup=False):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        path = Path(tmp) / "private"
        with patch.object(t.subprocess, "check_output", return_value="v1"), \
                patch.object(t, "live_providers") as adapter:
            adapter.return_value.__file__ = __file__
            adapter.return_value.invoke.side_effect = reply
            t.run(path, t.inputs(), followup)
        return path, (path / "receipts.jsonl").read_bytes()

    def test_status_attaches_only_the_rule_and_source_to_records_that_omit_them(self):
        h = t.inputs()
        rows = [r for wave in t.schedule(status=True) for r in wave]
        self.assertEqual(len(rows), 36)
        self.assertEqual(len({(r["item"], r["model"], r["view"], r["order"]) for r in rows}), 36)
        for r in rows:
            self.assertCountEqual(r["arms"], t.ARMS)
            for pick, route in zip("ABC", r["order"]):
                control, refs = t.packet(h, r, pick)
                self.assertEqual(t.packet(h, r, pick, "repeat"), (control, refs))
                changed, extra = t.packet(h, r, pick, "status")
                if route == "plan":
                    self.assertEqual((control, refs), (changed, extra))
                else:
                    self.assertEqual(extra, [*refs, "status/" + r["item"]])
                    self.assertNotIn(t.RULE, control)
                    tag = " " + t.source_status(h[r["item"]]["facts"])
                    self.assertEqual(changed, control.removesuffix(t.ANSWER) + tag + t.ANSWER)

    def test_interrupted_status_trial_keeps_planned_slots_without_inventing_decisions(self):
        def reply(cli, model, prompt, timeout):
            if t.ASK in prompt:
                return reply_data('{"pick":"B"}' if cli == "claude" else "malformed")
            return reply_data(error="provider limit")

        path, raw = self.mock_trial(reply, True)
        h = status.inventory(raw, t.pin(raw), path)
        self.assertEqual(h.revision, status.inventory(raw, t.pin(raw)).revision)
        self.assertEqual(h["reading/0-1-status"]["gaps"]["parent"], "no valid choice")
        self.assertEqual(h["reading/0-0-selected"]["gaps"]["parent"], "provider limit")
        self.assertEqual(h["reading/5-5-selected"]["gaps"]["parent"], "trial stopped")
        pairs = h.watch_pairs(kind="reading", by=["lookup"], arm="arm", left="selected", right="status",
                              measure="parent").directions()
        self.assertEqual(pairs["cases"], dict(changed=0, same=0, unresolved=36))
        self.assertEqual(pairs["excluded"], 36)
        self.assertEqual(pairs["directions"], [])
        lines = raw.splitlines(keepends=True)
        for changed in (b"".join(lines[:-1]), raw.replace(b'"pick":"B"', b'"pick":"C"', 1)):
            with self.assertRaises(ValueError):
                status.inventory(changed, t.pin(changed))

    def test_checked_status_receipts_preserve_missing_lookups_and_the_unfavorable_case(self):
        h = status.inventory(status.RECEIPTS.read_bytes(), status.PIN)
        self.assertEqual(h.revision, "ec5b62aeee299777da7488249c9c17e43c3fb11c646e1433ef6a585dfe2646ae")
        self.assertEqual(h["reading/0-5-repeat"]["gaps"]["parent"], "no valid choice")
        self.assertEqual(h["reading/2-1-selected"]["gaps"]["parent"], "timeout")
        self.assertEqual(h["0-1-selected"]["facts"]["prepared"], h["0-1-repeat"]["facts"]["prepared"])
        self.assertEqual(h["3-2-status"]["facts"]["parent"], "established")
        self.assertFalse(h["3-2-status/comparison"]["facts"]["matches_parent"])
        pairs = h.watch_pairs(kind="reading", by=["lookup"], arm="arm", left="selected", right="status",
                              measure="parent", where={"item": "diagnostic-54"}).directions()
        self.assertEqual(pairs["cases"], dict(changed=3, same=4, unresolved=5))
        self.assertIn(dict(left="refuted", right="open", cases=3), pairs["directions"])

    def test_complete_status_comparisons_depend_on_which_menu_and_model_must_return(self):
        h = status.inventory(status.RECEIPTS.read_bytes(), status.PIN)
        for scope, total, ready in (("lookup", 36, 22), ("both menus", 18, 10),
                                    ("both models", 18, 4), ("both menus and models", 9, 1)):
            w = status.reading_groups(h, scope)
            counts = w.summary()
            self.assertEqual([counts[k] for k in ("groups", "ready", "unknown", "met")],
                             [total, ready, 42, 66])
        self.assertEqual(w.answer()["ready"], ["diagnostic-26/plan-replay-coverage"])
        detail = status.reading_groups(h, "lookup").case("0-5-ask")
        self.assertEqual(detail["unknown"], {f"reading/0-5-{a}": "no valid choice" for a in t.ARMS})
        self.assertEqual(detail["absent"], [])

    def test_public_check_replays_the_route_and_private_check_binds_answers(self):
        def reply(cli, model, prompt, timeout):
            if t.ASK in prompt:
                return reply_data('{"pick":"A","question":"private question"}')
            return reply_data('{"parent":"open","seen":"yes","next":"private action"}')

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
        _, raw = self.mock_trial(lambda *args: reply_data(error="provider limit"))
        h = t.verify(raw, t.pin(raw))
        self.assertEqual(h.search("attempt", "stage", "eq", "ask").answer()["matches"],
                         ["0-0-ask", "0-1-ask"])
        self.assertFalse(h.search("attempt", "stage", "eq", "decide").answer()["matches"])


if __name__ == "__main__":
    unittest.main()
