"""Review two recorded rehearsals without importing the studio or invoking itl."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pelican_runs as runs

COVER, TITLE = "cover-only", "cover-and-title"


class Rehearsals(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.base = self.root / runs.RUNS
        for name in (COVER, TITLE):
            shutil.copytree(HERE / name, self.base / name)

    def test_spreads_leave_and_return_by_identity(self):
        index = runs.catalog(self.root)
        self.assertEqual(index, runs.catalog(self.root))
        self.assertEqual([card.id for card in index.cards], [COVER, TITLE])
        for card, kept in zip(index.cards, (12, 10)):
            self.assertIn(f"{kept} of 12", card.summary)
            self.assertEqual([source.role for source in card.sources], ["report", "record", "rehearsal"])
            observation = json.loads((self.base / card.id / "rehearsal.json").read_bytes())
            for key in ("history", "receipt"):
                self.assertIn(observation[key], " ".join(card.details))
        for left, right, what in [(COVER, TITLE, "reopened"), (TITLE, COVER, "reusable")]:
            comparison = runs.compare(self.root, left, right)
            self.assertTrue(comparison.complete)
            self.assertIn(f"Newly {what} spreads · spread-01, spread-12", comparison.details)

    def test_the_live_report_requires_the_pinned_page_and_never_supplies_rehearsal_data(self):
        page = self.base / "bicycle.md"
        page.write_text("# Live report")
        self.enterContext(patch.object(runs, "BICYCLE_SHA256", sha256(page.read_bytes()).hexdigest()))
        index = runs.catalog(self.root)
        card, = [c for c in index.cards if c.kind == "report"]
        self.assertEqual(card.id, "report:bicycle")
        self.assertEqual(card.sources, [runs.Source("report", runs.RUNS + "/bicycle.md", runs.BICYCLE_SHA256)])
        self.assertEqual(index.inventory, {"records": 2, "observations": 2, "liveReports": 1})
        with self.assertRaisesRegex(ValueError, "scripted"):
            runs.compare(self.root, COVER, card.id)
        for damage in ("rename", "change"):
            if damage == "rename":
                page.rename(self.base / "renamed.md")
            else:
                page.write_text("Another report")
            self.assertEqual([c.id for c in runs.catalog(self.root).cards], [COVER, TITLE])
            self.assertTrue(runs.compare(self.root, COVER, TITLE).complete)

    def test_each_source_supports_only_its_own_claims(self):
        (self.base / COVER / "results.md").unlink()
        self.assertTrue(runs.compare(self.root, COVER, TITLE).complete)
        output = self.base / TITLE / "rehearsal.json"
        output.write_bytes(output.read_bytes() + b" ")
        index = runs.catalog(self.root)
        self.assertEqual(index.inventory, {"records": 2, "observations": 1, "liveReports": 0})
        self.assertEqual([source.role for source in index.cards[0].sources], ["record", "rehearsal"])
        self.assertEqual([source.role for source in index.cards[1].sources], ["report", "record"])
        comparison = runs.compare(self.root, COVER, TITLE)
        self.assertFalse(comparison.complete)
        self.assertIn("12 of 12", " ".join(comparison.details))
        self.assertNotIn("spread-01", " ".join(comparison.details))
        (self.base / TITLE / "run.json").unlink()
        self.assertEqual([card.id for card in runs.catalog(self.root).cards], [COVER])
        self.assertFalse(runs.compare(self.root, COVER, TITLE).complete)

    def test_an_id_survives_a_move_and_cannot_be_reused(self):
        moved = self.base / "archived"
        (self.base / COVER).rename(moved)
        self.assertTrue(runs.compare(self.root, COVER, TITLE).complete)
        shutil.copytree(moved, self.base / COVER)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            runs.catalog(self.root)
        record = moved / "run.json"
        record.write_text(json.dumps(dict(json.loads(record.read_bytes()), id="another-cover")))
        self.assertIn("another-cover", [card.id for card in runs.catalog(self.root).cards])

    def test_matching_digests_alone_cannot_establish_a_valid_observation(self):
        output = self.base / TITLE / "rehearsal.json"
        record = self.base / TITLE / "run.json"
        raw = output.read_bytes()
        row = json.loads(raw)
        for change in [raw.replace(b'"original":', b'"original": "bell", "original":'),
                       json.dumps(dict(row, reuse=["spread-02"] * 10)).encode(),
                       json.dumps(dict(row, receipt="")).encode()]:
            output.write_bytes(change)
            record.write_text(json.dumps(dict(json.loads(record.read_bytes()),
                                              rehearsalSha256=sha256(change).hexdigest())))
            self.assertFalse(runs.compare(self.root, COVER, TITLE).complete)

    def test_explicit_control_detects_a_different_receipt(self):
        def rehearse(*, retitle):
            name = TITLE if retitle else COVER
            row = json.loads((self.base / name / "rehearsal.json").read_bytes())
            return dict(row, receipt="0" * 64) if retitle else row

        with self.assertRaisesRegex(ValueError, TITLE):
            runs.check_rehearsals(self.root, rehearse)


if __name__ == "__main__":
    unittest.main()
