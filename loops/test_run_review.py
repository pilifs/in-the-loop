"""Run review stays within the caller's visible project and takes no action by default."""
from contextlib import redirect_stdout, redirect_stderr
from dataclasses import replace
from io import StringIO
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_review as review


class Review(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "repo"
        self.root.mkdir()
        self.card = review.Card("same", "Question", "practice", "Changed", [])

    def invoke(self, loop, *args):
        with redirect_stdout(StringIO()) as out:
            review.main(self.root, loop, lambda root: review.Catalog([self.card]),
                        lambda root, a, b: review.Comparison("Drafts", ["One missing"], [], False),
                        ("one", "two"), args)
        return out.getvalue()

    def test_relative_paths_never_follow_links_or_open_a_pipe_for_reading(self):
        secret = self.root.parent / "outside"
        secret.write_text("hidden")
        (self.root / "link").symlink_to(secret)
        (self.root / "escape").symlink_to(self.root.parent)
        os.mkfifo(self.root / "pipe")
        for path in ("../outside", "escape/outside", "link", str(secret), "pipe", "link/../link"):
            self.assertIsNone(review.read(self.root, path, "source"))
            self.assertFalse(review.regular(self.root, path))
        self.assertEqual(review.files(self.root, "escape"), [])
        self.assertEqual(review.directories(self.root, "escape"), [])

    def test_ambiguous_documents_never_supply_pins(self):
        for raw in (b'{"a":1,"a":1}', b'{"a":{"q":true,"q":1}}', b'NaN', b'[1e9999]'):
            with self.assertRaises(ValueError):
                review.strict_json(raw)

    def test_same_id_in_two_loops_stays_local_and_unknown_id_fails(self):
        for loop in ("one", "two"):
            obj = json.loads(self.invoke(loop, "show", "same", "--json"))
            self.assertEqual((obj["schema"], obj["loop"], obj["card"]["id"]), ("loop-review/v1", loop, "same"))
        self.assertEqual(json.loads(self.invoke("one", "list", "unrelated", "--json"))["cards"], [])
        self.assertFalse(json.loads(self.invoke("one", "compare", "a", "b", "--json"))["comparison"]["complete"])
        with self.assertRaises(ValueError):
            review.Catalog([self.card, self.card])
        with self.assertRaises(SystemExit), redirect_stderr(StringIO()):
            self.invoke("one", "show", "../same")
        self.assertEqual(list(self.root.iterdir()), [])

    # guards: esc-60866bd827ea4463ba2d7f1c920daa1c
    def test_what_a_reader_returns_in_another_shape_is_refused_in_words(self):
        """A reader can come from another project. A traceback would say nothing about whose fault it is."""
        source, phase = review.Source("report", "a.md", "a" * 64), review.Phase("same", "domain", "same", 1, 0, [])

        def index(**fields):
            found = review.Catalog([self.card], ["note"], {"files": 1})
            for name, value in fields.items():
                setattr(found, name, value)
            return found

        def card(**fields):
            return index(cards=[replace(self.card, **fields)])
        good = card(sources=[source], phases=[replace(phase, sources=[source])], details=["one"])
        self.assertIs(review.checked(good, review.Catalog), good)
        for wrong in ([], None, index(cards=None), index(cards=["same"]), index(notes=None), index(notes=[1]), index(inventory=[]),
                      card(id=""), card(id=" "), card(id=3), card(title=None), card(kind=None), card(summary=1), card(details="text"), card(details=[1]),
                      card(sources=None), card(sources=[{}]), card(phases=None), card(phases=[1]), card(phases=[replace(phase, sources=None)]),
                      card(phases=[replace(phase, run=None)])):
            with self.subTest(str(wrong)[:90]), self.assertRaisesRegex(ValueError, "this reader returned"):
                review.checked(wrong, review.Catalog)
        view = review.Comparison("Two", ["one"], [source])
        self.assertIs(review.checked(view, review.Comparison), view)
        for fields in (dict(sources=None), dict(details=None), dict(details=[1]), dict(title=None), dict(complete="yes")):
            with self.subTest(fields), self.assertRaisesRegex(ValueError, "this reader returned"):
                review.checked(replace(view, **fields), review.Comparison)
        with redirect_stderr(StringIO()) as err, self.assertRaises(SystemExit):
            review.main(self.root, "one", lambda root: index(cards=None), None, ("a", "b"), ["list"])
        self.assertIn("this reader returned no list of entries", err.getvalue())

    def test_source_search_uses_exact_card_and_phase_sources_without_opening_them(self):
        report = review.Source("report", "archive/report.md", "a" * 64)
        event = review.Source("start", "actions.jsonl:15", "b" * 64)
        self.card.sources.append(report)
        self.card.phases.append(review.Phase("entry", "setup", "start", 1, 0, [event]))
        self.card.summary = "See another/report.md for context."

        def ids(*args):
            return [c["id"] for c in json.loads(self.invoke("one", "list", *args, "--json"))["cards"]]

        for key in (report.sha256, report.path, event.path, event.sha256):
            self.assertEqual(ids(key), ["same"])
            self.assertEqual(ids("changed", "--source", key), [])
            self.assertEqual(ids("question", "--source", key, "--kind", "practice"), ["same"])
        self.assertEqual(ids("another/report.md"), ["same"])
        for key in ("another/report.md", "report.md", "actions.jsonl:1", report.sha256[:12], "../outside"):
            self.assertEqual(ids("--source", key), [])
        self.assertEqual(ids("--source", report.path, "--kind", "other"), [])
        self.assertEqual(list(self.root.iterdir()), [])

    def test_browse_is_explicit_private_and_exclusive(self):
        page = self.root.parent / "review.html"
        self.invoke("one", "browse", str(page))
        self.assertEqual(page.stat().st_mode & 0o077, 0)
        self.assertIn("Question", page.read_text())
        for target in (page, self.root / "new.html"):
            with self.assertRaises(SystemExit), redirect_stderr(StringIO()):
                self.invoke("one", "browse", str(target))
        self.assertEqual(list(self.root.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
