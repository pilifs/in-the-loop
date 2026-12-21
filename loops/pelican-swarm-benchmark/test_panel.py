"""Synthetic panel controls with stand-in answers only."""
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import panel
from providers import Reply
from test_art import book


def lock(directory, title, *, credits=14, renderer="art"):
    folder = directory / "submission"
    folder.mkdir(parents=True)
    source = dict(book(), title=title, profile="private")
    source["cover"]["reason"] = "private"
    source["spreads"][0]["credits"] = "private"
    (folder / "book.json").write_text(json.dumps(source))
    for name in ("book.pdf", "alternate.svg", "transcript.json", "credits.md", "sources.md",
                 *(f"{i:02}.svg" for i in range(1, 14))):
        (folder / name).write_text(name)
    files = {p.name: sha256(p.read_bytes()).hexdigest() for p in folder.iterdir()}
    run = dict(id=title, vehicle="bicycle", start=1, workflow="swarm", profile="private",
               agents=10, credits=credits, deadline=300, effort="low", workers=4, research=True,
               inputs=dict(packet="kit"), versions=dict(codex="test"),
               sources={"art.py": renderer, "press.py": "press", "production.py": "production",
                        "providers.py": "providers", "packet.py": "packet"})
    (directory / "contract.json").write_text(json.dumps(run))
    (directory / "events.jsonl").touch()
    (directory / "evidence.json").write_text("[]")
    manifest = json.dumps(dict(schema="pelican/v1", run=title, files=files,
                               contract_sha256=panel.pin(directory / "contract.json"),
                               events_sha256=panel.pin(directory / "events.jsonl"),
                               evidence_sha256=panel.pin(directory / "evidence.json"))).encode()
    (folder / "manifest.json").write_bytes(manifest)
    run.update(status="complete", manifest_sha256=sha256(manifest).hexdigest())
    (directory / "run.json").write_text(json.dumps(run))
    return run


class SyntheticPanel(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.a, self.b, self.out = [Path(temp.name) / side for side in ("a", "b", "out")]
        lock(self.a, "Pip")
        self.run_b = lock(self.b, "Polly")

    def test_blind_orders_cover_isolation_and_keep_denominator(self):
        def answer(cli, model, question, timeout):
            self.assertNotIn("private", question)
            self.assertNotIn("alternate", question)
            self.assertNotIn("swarm", question)
            data = json.loads(question.split("\n")[-1])
            if "second time" in question:
                self.assertEqual(list(data), ["A"])
                self.assertEqual(data["A"]["title"], "Pip")
                return Reply(text="yes")
            if "take home" in question:
                self.assertEqual(len(data["B"]["spreads"]), 12)
                return Reply(text="A") if data["A"]["title"] == "Pip" else Reply(error="timeout")
            for row in data.values():
                self.assertEqual(set(row), {"title", "cover"})
                if row["title"] == "Polly":
                    self.assertEqual(row["cover"], book()["cover"])
                elif row["cover"] == book()["alternate"]:
                    return Reply(text="neither")
            return Reply(text="A")

        with patch.object(panel.providers, "invoke", side_effect=answer) as invoke:
            self.assertEqual(panel.evaluate(self.a, self.b, self.out), "partial")
            self.assertEqual(invoke.call_count, 7)
        data = json.loads((self.out / "results.json").read_text())
        self.assertTrue(data["synthetic"])
        self.assertEqual(data["exploratory_differences"], [])
        for line in (self.out / "events.jsonl").read_text().splitlines():
            event = json.loads(line)
            call = self.out / "calls" / event["id"]
            self.assertEqual(panel.pin(call.with_suffix(".in")), event["input_sha256"])
            self.assertEqual(panel.pin(call.with_suffix(".out")), event["output_sha256"])
        scores = data["scores"]
        self.assertEqual(scores["keep"], dict(assigned=2, swarm=1, comparator=0, neither=0,
                                              unfinished=1, net_per_100=50))
        self.assertEqual(scores["cover"]["net_per_100"], 0)
        self.assertEqual(scores["runner-up"]["neither"], 2)
        self.assertEqual(scores["repeat"]["swarm"]["yes"], 1)
        self.assertIsNone(scores["repeat"]["comparator"]["response_rate"])
        self.assertIn("Synthetic choices", (self.out / "report.md").read_text())
        for trial in panel.TRIALS:
            self.assertCountEqual([r["order"][0] for r in data["choices"] if r["trial"] == trial], panel.SIDES)

    @patch.object(panel.providers, "invoke")
    def test_check_both_locks_and_match_before_dispatch(self, invoke):
        for changes in (dict(start=2), dict(vehicle="ferry"), dict(status="failed"), dict(manifest_sha256="bad"),
                        dict(credits=999), dict(sources={})):
            (self.b / "run.json").write_text(json.dumps(dict(self.run_b, **changes)))
            with self.assertRaises(ValueError):
                panel.evaluate(self.a, self.b, self.out)
        (self.b / "run.json").write_text(json.dumps(self.run_b))
        (self.a / "submission/13.svg").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "13.svg"):
            panel.evaluate(self.a, self.b, self.out)
        self.assertFalse(self.out.exists())
        invoke.assert_not_called()

    @patch.object(panel.providers, "invoke")
    def test_incomplete_manifest_cannot_enter_the_panel(self, invoke):
        path = self.b / "submission/manifest.json"
        original = path.read_bytes()
        for missing in ("contract_sha256", "events_sha256", "credits.md", "transcript.json", "sources.md"):
            data = json.loads(original)
            section = data if missing in data else data["files"]
            del section[missing]
            path.write_text(json.dumps(data))
            (self.b / "run.json").write_text(json.dumps(dict(self.run_b, manifest_sha256=panel.pin(path))))
            with self.assertRaisesRegex(ValueError, "lock"):
                panel.evaluate(self.a, self.b, self.out)
        invoke.assert_not_called()

    @patch.object(panel.providers, "invoke", return_value=Reply(text="neither"))
    def test_mismatched_terms_visible_to_operator_only(self, invoke):
        other = self.b.parent / "other"
        lock(other, "Pilot", credits=100, renderer="other")
        self.assertEqual(panel.evaluate(self.a, other, self.out), "complete")
        results = json.loads((self.out / "results.json").read_text())
        self.assertEqual(results["exploratory_differences"], ["credits", "renderer"])
        self.assertIn("Exploratory comparison", (self.out / "report.md").read_text())
        for call in invoke.call_args_list:
            self.assertNotIn("credits", call.args[2])

    @patch.object(panel.providers, "invoke", return_value=Reply(error="provider limit"))
    def test_provider_stop_leaves_queued_assignments_unfinished(self, invoke):
        self.assertEqual(panel.evaluate(self.a, self.b, self.out, workers=1, pairs=2), "failed")
        invoke.assert_called_once()
        results = json.loads((self.out / "results.json").read_text())
        self.assertEqual(sum(r["error"] == "panel stopped" for r in results["choices"]), 11)
        self.assertEqual(results["scores"]["keep"]["unfinished"], 4)
        self.assertIn("provider limit", (self.out / "report.md").read_text())
        self.assertEqual(len((self.out / "events.jsonl").read_text().splitlines()), 1)

    @patch.object(panel.providers, "invoke")
    def test_unstarted_assignments_stay_in_the_denominator_without_call_credit(self, invoke):
        with patch.object(panel, "monotonic", side_effect=[0] + [2] * 6):
            self.assertEqual(panel.evaluate(self.a, self.b, self.out, deadline=1), "failed")
        invoke.assert_not_called()
        self.assertEqual((self.out / "events.jsonl").read_bytes(), b"")
        results = json.loads((self.out / "results.json").read_text())
        self.assertEqual(results["scores"]["keep"]["unfinished"], 2)


if __name__ == "__main__":
    unittest.main()
