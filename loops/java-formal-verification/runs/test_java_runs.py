"""Exercise relationships without looking at the watcher, a live repository or its history."""
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import java_runs as app
import queue_reader


def line(**row):
    return (json.dumps(row) + "\n").encode()


def pin(raw):
    return sha256(raw).hexdigest()


class JavaHistory(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / app.BASE
        self.folder.mkdir(parents=True)
        self.page = self.folder / "report-results.md"
        self.page.write_text("# Did it work?\n\nA local observation.\n\n## Stopping point\n\nStill open.")
        self.brief = self.folder / "request.md"
        self.brief.write_text("# Different name")
        self.log = self.folder / "queue.jsonl"
        self.add = line(action="add", name="first", kind="product", copy=app.BASE + "/request.md")
        self.start = line(action="start", name="first", run="first", ranWith={"phase": "domain"})
        self.log.write_bytes(self.add + self.start)
        (self.root / app.LINKS).parent.mkdir(parents=True)

    def cards(self):
        return {card.id: card for card in app.catalog(self.root, queue=queue_reader.history).cards}

    def link(self, *adds):
        docs = [{"kind": "study", "reportSha256": pin(self.page.read_bytes()), "admissions": list(map(pin, adds))}]
        (self.root / app.LINKS).write_bytes(line(schema="java-report-links/v1", reports=docs))

    def test_a_shared_report_keeps_admissions_and_phases_distinct(self):
        another = line(action="add", name="second", copy=app.BASE + "/request.md")
        transition = line(action="transition", name="second", after={"runs": {"review": "another"}})
        resumed = line(action="start", name="first", run="first", round={"returns": "1"})
        self.log.write_bytes(self.add + self.start + resumed + another + transition)
        self.link(self.add, another)
        cards = self.cards()
        self.assertEqual(cards, self.cards())
        self.assertEqual(set(cards), {"first", "second"})
        self.assertEqual(cards["first"].sources[0], cards["second"].sources[0])
        first, = cards["first"].phases
        other, = cards["second"].phases
        self.assertEqual((first.starts, first.returns, other.starts), (2, 1, 0))
        self.assertEqual((other.phase, other.run), ("review", "another"))
        self.assertEqual(first.sources[1].sha256, pin(resumed))
        self.assertTrue(other.sources[0].path.endswith(":5"))
        self.assertIn("Still open", str(cards["first"].details))
        comparison = app.compare(self.root, "first", "second", queue=queue_reader.history)
        self.assertIn("Both entries cite the same report.", comparison.details)
        self.assertEqual(sum(s.role == "report" for s in comparison.sources), 1)
        self.page.rename(self.folder / "later-results.md")
        self.assertEqual(self.cards()["first"].title, cards["first"].title)

    def test_a_correction_or_a_second_copy_withdraws_attribution_only(self):
        self.link(self.add)
        copy = self.folder / "copy-results.md"
        copy.write_bytes(self.page.read_bytes())
        cards = self.cards()
        self.assertIn("report:copy", cards)
        self.assertEqual(cards["first"].kind, "execution")
        copy.unlink()
        self.page.write_text("# New result\n\nNew evidence.")
        self.assertEqual(self.cards()["report:report"].summary, "New evidence.")
        self.assertNotIn("New evidence", repr(self.cards()["first"]))
        self.link(self.add)
        self.assertEqual(self.cards()["first"].summary, "New evidence.")
        self.log.write_bytes(self.add.replace(b"product", b"changed") + self.start)
        self.assertIn("report:report", self.cards())

    def test_withheld_inputs_stay_absent_even_with_private_state_and_a_link(self):
        self.link(self.add)
        private = self.root / "llm-dlc/loop-summaries"
        private.mkdir()
        self.page.rename(private / self.page.name)
        self.page.symlink_to(private / self.page.name)
        self.brief.unlink()
        (private / "queue.json").write_bytes(self.add)
        visible = json.dumps(asdict(app.catalog(self.root, queue=queue_reader.history)))
        for withheld in ("first", "Did it work?", "Still open", pin(self.add), pin(self.page.read_bytes())):
            self.assertNotIn(withheld, visible)

    def test_setup_reservation_is_not_a_start_and_reuse_is_counted_once(self):
        reserved = line(action="preparation", name="first", run="early", state="reserved")
        self.log.write_bytes(self.add + reserved)
        card = self.cards()["first"]
        self.assertEqual((card.phases, card.kind), ([], "preparation"))
        self.assertIn("reserved", repr(card))
        self.log.write_bytes(self.add + reserved + line(action="transition", name="first", after={"runs": {"setup": "early"}}))
        setup, = self.cards()["first"].phases
        self.assertEqual((setup.phase, setup.run, setup.starts), ("setup", "early", 0))

    def test_corrupt_append_cannot_supply_a_phase_or_hide_a_visible_report(self):
        self.link(self.add)
        day = self.folder / "queue-journal/2026-12-10"
        day.mkdir(parents=True)
        row = line(action="done", name="first")
        tail = day / f"20261210T101010.000001Z-{pin(row)[:12]}.json"
        tail.write_bytes(row)
        self.assertIn("done", repr(self.cards()["first"].details))
        tail.write_bytes(row + b" ")
        index = app.catalog(self.root, queue=queue_reader.history)
        self.assertIn("Invalid", str(index.notes))
        self.assertIn("report:report", self.cards())
        self.assertNotIn("first", self.cards())
        tail.unlink()
        self.log.write_bytes(self.add + b'{"action":"done","action":"done"}')
        self.assertIn("Invalid", str(app.catalog(self.root, queue=queue_reader.history).notes))

    def test_a_copy_without_the_factory_reader_still_opens_reports(self):
        self.link(self.add)
        with patch.dict(sys.modules, {"phase_history": None}):
            index = app.catalog(self.root, queue=queue_reader.history)
        self.assertIn("Factory reader unavailable", str(index.notes))
        self.assertFalse(any(c.phases for c in index.cards))
        self.assertEqual([c.title for c in index.cards if c.id == "report:report"], ["Did it work?"])

    def test_new_reports_are_visible_without_inferring_any_launch(self):
        self.log.unlink()
        (self.folder / "request-results.md").write_text("# Added")
        (self.folder / "lonely-setup.md").write_text("# Prepared")
        (self.folder / "domain-prompt-example.md").write_text("# Template")
        cards = self.cards()
        self.assertEqual(cards["file:lonely-setup"].kind, "setup")
        self.assertEqual(cards["file:domain-prompt-example"].kind, "document")
        self.assertEqual(cards["report:request"].sources[1].role, "candidate brief")
        self.assertFalse(any(c.phases for c in cards.values()))
        self.assertEqual(app.catalog(self.root, queue=queue_reader.history).inventory["visibleFiles"], 5)

    def test_a_report_names_every_accepted_copy_of_its_brief_as_a_hint(self):
        from factory.base import brief_paths
        self.assertEqual(app.ACCEPTED, brief_paths.ACCEPTED)
        found = []
        for path in brief_paths.copies("report"):
            (self.root / path).parent.mkdir(parents=True)
            (self.root / path).write_text("# Same name")
            found.append(path)
            self.assertEqual([s.path for s in self.cards()["report:report"].sources if s.role == "candidate brief"], found)

    def test_duplicate_admission_or_conflicting_run_never_merges_histories(self):
        self.log.write_bytes(self.add + self.start + self.add)
        self.assertNotIn("first", self.cards())
        self.log.write_bytes(self.add + self.start + self.add.replace(b"first", b"second") +
                             line(action="start", name="second", run="first"))
        self.assertFalse(any(c.phases for c in self.cards().values()))


if __name__ == "__main__":
    unittest.main()
