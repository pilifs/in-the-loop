"""Blind controls, sampled challenges, and prefix checks on a tiny rehearsal."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import jury
import jury_card
import jury_review
import jury_watch
import packet
import providers
import scorecard
import test_roundtable


class Jury(unittest.TestCase):
    def fixture(self, questions):
        directory, original, _ = test_roundtable.Roundtable.fixture(self)
        parent = packet.pin(directory / "lock.json")
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        root = Path(scratch.name) / "trial"

        def prepare(kit, target, contract):
            path = target / "assignment.md"
            path.write_text("Another private assignment")
            contract["inputs"] = dict(assignment=packet.pin(path))
            return path.read_text(), []

        first = True
        def reply(cli, model, prompt, timeout):
            nonlocal first
            if jury.READ in prompt:
                self.assertNotIn("DO NOT FORWARD", prompt)
                self.assertNotIn("EDIT:", prompt)
                if first:
                    first = False
                    return providers.Reply("bad json")
                choice = "YX" if model == providers.HAIKU[1] else "YN"
            elif jury.RESOLVE in prompt:
                choice = "ASK What changed?" if questions and jury.ASK in prompt else "N"
            else:
                choice = "Private answer"
            return providers.Reply(json.dumps(dict(choice=choice, reason="Private reason")))

        with patch.object(packet, "prepare", prepare), patch.object(jury.subprocess, "check_output",
                return_value="cli"), patch.object(providers, "invoke", side_effect=reply), redirect_stdout(io.StringIO()):
            jury.run(root, None, directory, parent, 9, 1, 100, 30)
        folder = root / "jury"
        review = jury_review.Review(folder, packet.pin(folder / "lock.json"), directory)
        with patch.object(providers, "invoke", side_effect=AssertionError("offline")):
            data = review.check()
        self.assertTrue(review.h.export().startswith(original.h.export()))
        self.assertNotIn(b"Private", review.h.export())
        self.assertNotIn(b"DO NOT FORWARD", review.h.export())
        return directory, folder, review, data["cases"]

    def test_duplicate_and_original_preserve_request_through_one_retry_and_two_questions(self):
        _, _, review, cases = self.fixture(True)
        self.assertEqual(len(review.events), jury.maximum(4)+1)
        self.assertEqual([c["panel"]["rounds"] for c in cases if c["panel"]], [2,2])
        self.assertEqual(len({e["agent"] for e in review.events.values()}), 46)
        for key,e in review.events.items():
            if e["ok"]:
                parts = review.h[f"field/{key}/review"]["links"]
                self.assertEqual([a[1] for a in parts], [f"field/{key}/choice", f"field/{key}/reason"])
            if e["stage"] == "read":
                prompt = review.h["prompt/"+key]
                self.assertEqual(prompt["links"][0][1], "jury/assignment")
                self.assertEqual(len(prompt["facts"]["spans"]), 3)
                self.assertTrue(prompt["facts"]["spans"][2]["id"].endswith("/body"))
            if e["stage"] == "chair" and e["route"] == "split":
                self.assertTrue(review.h["call/"+key]["links"][-1][1].startswith("sample/"))
                self.assertEqual(len(review.h["prompt/"+key]["facts"]["spans"]), 5)
        live = jury_watch.Watch(review.contract)
        before = live.report()
        self.assertEqual(before["neither_side"], 8)
        for row in review.lines:
            if json.loads(row)["stage"] != "read":
                break
            live.accept(row)
            live.report()
        seen = live.report()
        self.assertEqual((seen["failed"], seen["remaining"], seen["neither_side"]), (1,0,0))
        full = review.h.watch_pairs(**seen["question"]).directions()
        for k in ("cases", "directions", "excluded", "unknown"):
            self.assertEqual(full[k], seen[k])
        self.assertEqual(before["directions"], [])
        with self.assertRaisesRegex(ValueError, "invalid read"):
            live.accept(review.lines[1])
        original = scorecard.extract(cases)
        raw = jury_card.extract(cases)
        h, public = jury_card.decode_rows(raw, original)
        self.assertEqual(jury_review.check_selection(public["cases"], 9), 2)
        self.assertEqual(jury_card.comparisons(h), jury_card.comparisons(review.h))
        self.assertEqual(h["vote/pitch-001-Luna-real"]["facts"]["verdict"], "N")
        self.assertEqual(public["cases"][0]["votes"]["Luna"]["real"]["action"], "Y")
        next(c for c in public["cases"] if c["panel"])["panel"] = None
        with self.assertRaisesRegex(ValueError, "sample"):
            jury_review.check_selection(public["cases"], 9)

    def test_unselected_cases_and_withheld_input_remain_visible(self):
        directory, folder, review, cases = self.fixture(False)
        self.assertFalse(any(e["stage"] == "clarify" for e in review.events.values()))
        self.assertEqual(sum(c["panel"] is None for c in cases), 2)
        self.assertEqual(jury.verdict("YY because ..."), "?")
        self.assertEqual(jury.codes(" y  x "), "YX")
        key = next(iter(review.events))
        path = folder / "calls" / (key + ".in")
        source = path.read_bytes()
        path.unlink()
        def reconstruct():
            return jury_review.Review(folder, packet.pin(folder / "lock.json"), directory).check()
        with self.assertRaisesRegex(ValueError, "regular"):
            reconstruct()
        path.write_bytes(source)
        self.assertEqual(reconstruct()["revision"], review.h.revision)
        (directory / "assignment.md").write_text("different")
        with self.assertRaisesRegex(ValueError, "hash"):
            reconstruct()


if __name__ == "__main__":
    unittest.main()
