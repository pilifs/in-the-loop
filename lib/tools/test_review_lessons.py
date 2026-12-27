"""Deterministic suggestions from a disposable register. Never replay, verify guards or start a test."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[2])]
import escapes
import replay
import test_costs
from factory import run as cli
from factory.commands import tests
from test_escapes import capture


def key(n):
    return f"esc-{n:032x}"


def register(root):
    def save(n, path, symptom, invariant, lesson, rev, **more):
        return capture(root, id=key(n), paths=[path], classification="escape", stage="review",
                       component=path.split("/")[0], symptom=symptom, invariant=invariant, lesson=lesson,
                       firstFailure=rev*40, evidence="observations.md#"+rev, next="Check the first read in the runner.", **more)

    save(1, "parcel/prepare.py", "A generated delivery step failed to read its input beneath an empty home.",
         "The runner must see the declared input file.", "Check the first input in a clean runner.", "1",
         gap="Input missing in a second environment.", owner="delivery", settledBy="Check the consumer in that environment.")
    save(2, "storage/move.py", "An empty home hid the mirror from a generated step.",
         "The generated runner needs its own mirror.", "Trace the first mirror path under the runner home.", "2",
         sightings=[dict(evidence="observations.md#b", stage="integration")], related=[key(4)])
    save(3, "docs/report.py", "The mirror step started with its home empty.",
         "The mirror must be visible to the runner.", "Check the mirror before the generated step.", "2", duplicateOf=key(2))
    save(4, "compiler/inputs.py", "A runner with an empty home lost the requested compiler.",
         "Generated steps require an explicit tool directory.", "Supply the compiler cache to the generated step.", "4",
         related=[key(2)], guards=[dict(selector="compiler/test_inputs.py::Setup.test_root")])
    save(5, "lounge/copy.py", "An empty list kept a local file open.",
         "Close copies after the last entry.", "Test an empty list and a list with one item.", "5", miss="missing scenario")
    save(6, "table/change.py", "Malformed columns hid a value in an otherwise readable row.",
         "Tables have a stable column order.", "Move two columns and inspect the value.", "6")


class Lessons(unittest.TestCase):
    scope = "parcel/prepare.py"
    words = "home empty generated runner step"

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(tests, "ROOT", self.root))
        self.enterContext(patch.object(escapes, "_commits", return_value=set()))
        self.enterContext(patch.object(escapes, "check_pin", side_effect=AssertionError("pin replay")))
        self.enterContext(patch.object(replay, "ask", side_effect=AssertionError("guard ran")))
        register(self.root)

    def test_paraphrased_terms_find_two_lessons_and_one_repeated_sighting(self):
        original = tests.escapes(self.scope, needs_work=True).data
        for words in (self.words, "RUNNERS, generated STEPS with EMPTY homes"):
            answer = tests.escapes(self.scope, related=words)
            for field in ("records", "needsWork", "followUp"):
                self.assertEqual(answer.data[field], original[field])
            a, b = answer.data["suggestions"]
            self.assertEqual([a["id"], b["id"]], [key(2), key(4)])
            self.assertEqual(a["also"][0]["id"], key(3))
            self.assertEqual(len(a["record"]["sightings"]), 1)
            self.assertEqual(set(b["reason"]["words"]), {"runner", "step", "home", "empty", "generated"})
            self.assertIn("compiler/test_inputs.py::Setup.test_root", cli.render(answer))
            self.assertIn("Trace the first mirror path", cli.render(answer))
            self.assertIn("additional sightings 1", cli.render(answer))
            self.assertIn("observations.md#b", cli.render(answer, full=True))

    def test_changed_scope_preserves_strong_path_and_pending_work_above_suggestions(self):
        for n in range(10, 28):
            capture(self.root, id=key(n), paths=["parcel"], classification="pre-existing")
        capture(self.root, id=key(28), paths=["parcel"], classification="escape",
                gap="Unverified environment", owner="operations", settledBy="Check a release")
        with patch.object(test_costs, "changed_paths", return_value=[self.scope]) as diff:
            said = []
            args = ["test","escapes","--changed","--from","base","--related",self.words]
            self.assertEqual(cli.run(args, out=said.append), 0)
            diff.assert_called_once_with(self.root, "base")
            self.assertEqual(cli.run(args+["--json"], out=said.append), 0)
        short, data = said[0], json.loads(said[1])
        self.assertIn("Input missing in a second environment", short)
        self.assertLess(short.index(key(1)), short.index("Suggestions"))
        self.assertIn("more exact records in --full", short)
        self.assertEqual(len(data["records"]), 20)
        self.assertEqual(data["needsWork"], [key(1), key(28)])
        self.assertEqual(len(data["suggestions"]), 2)
        self.assertLessEqual(len(short.splitlines()), cli.LINES)
        capture(self.root, id=key(1), paths=[self.scope], classification="pre-existing")
        shown = cli.render(tests.escapes(self.scope, related=self.words))
        self.assertIn(key(1), shown)
        self.assertIn("Unverified environment", shown)

    def test_weak_and_empty_text_leave_suggestions_empty(self):
        for query in ("", " \t ", "file test RUN missing scenario", "empty", "missing integration", "weak assertion"):
            result = tests.escapes(self.scope, related=query)
            self.assertEqual(result.data["suggestions"], [])
            self.assertIn("No suggestions", cli.render(result))
            self.assertIn(key(1), cli.render(result))
        self.assertEqual(tests.escapes(self.scope, related="column order").data["suggestions"][0]["id"], key(6))
        self.assertEqual(tests.escapes("table/change.py", related="column order").data["suggestions"], [])

    def test_reference_links_and_symbols_are_metadata_even_for_vf_150(self):
        capture(self.root, id=escapes.PIN, paths=["lib/pin.py"], vf="VF-150", symbols=["lib/pin.py::mirror"])
        capture(self.root, id=key(7), paths=["lib/load.py"], symbols=["lib/pin.py::mirror"], symptom="A different name")
        for source in (escapes.PIN, "VF-150", "lib/pin.py::mirror"):
            result = tests.escapes(self.scope, related=source)
            suggestions = {r["id"]:r for r in result.data["suggestions"]}
            self.assertEqual(suggestions[key(7)]["reason"]["symbols"], ["lib/pin.py::mirror"])
        self.assertEqual(tests.escapes("VF-150", related=key(2)).data["records"][0]["id"], escapes.PIN)
        link = tests.escapes(self.scope, related=key(2)).data["suggestions"][0]
        self.assertEqual(link["id"], key(4))
        self.assertTrue(link["reason"]["linked"])
        for extra in (dict(related=key(99)), dict(related="home", search="empty"), dict(related="home", patterns=True)):
            with self.assertRaises(tests.Refused):
                tests.escapes(self.scope, **extra)

    def test_a_correction_keeps_the_dispute_and_a_recurrence_stays_separate(self):
        old = capture(self.root, id=key(7), classification="disputed", symptom="Copper crate moved",
                      paths=["old.py"], firstFailure="7"*40)
        capture(self.root, **dict(old, id=key(8)))
        capture(self.root, id=key(9), classification="pre-existing", symptom="Different reason",
                corrects=key(7), lesson="Compare other containers")
        capture(self.root, id=key(10), symptom="Copper crate moved", evidence="else.md", firstFailure="7"*40,
                recurrenceOf=key(7), classification="escape")
        answer = tests.escapes(self.scope, related="crate copper")
        a, b = answer.data["suggestions"]
        self.assertEqual({a["id"],b["id"]}, {key(9),key(10)})
        corrected = next(i for i in (a,b) if i["id"]==key(9))
        self.assertEqual([r["id"] for r in corrected["also"]], [key(7),key(8)])
        self.assertIn("disputed", cli.render(answer, full=True))
        self.assertIn("disputed", cli.render(answer))
        self.assertIn("Compare other containers", cli.render(answer))

    def test_a_partial_register_keeps_valid_matches_and_names_the_bad_record(self):
        path = self.root/escapes.FOLDER/(key(99)+".json")
        for bad in ("[", "{}", json.dumps({"id":key(99)})):
            path.write_text(bad)
            shown = tests.escapes(self.scope, related=self.words)
            self.assertEqual(shown.code, 1)
            self.assertFalse(shown.data["complete"])
            self.assertIn("Incomplete register", cli.render(shown))
            self.assertIn(path.name, cli.render(shown))
            self.assertEqual(shown.data["records"][0]["id"], key(1))
            with self.assertRaises(tests.Refused):
                tests.escapes(self.scope)

    def test_stable_ties_and_bounded_display_keep_controls_out_of_text(self):
        for n in reversed(range(10, 16)):
            capture(self.root, id=key(n), paths=["office.py"], symptom=f"torn folder {n}",
                    lesson=chr(27)+"[31m\n"+"z"*2000)
        a = tests.escapes(self.scope, related="folders torn")
        self.assertEqual([r["id"] for r in a.data["suggestions"]], [key(n) for n in (10,11,12)])
        self.assertEqual(a.data["candidates"], 6)
        self.assertNotIn(chr(27), cli.render(a, full=True))
        self.assertNotIn("z"*130, cli.render(a))
        self.assertIn("z"*130, cli.render(a, full=True))
        self.assertEqual(cli.render(a, as_json=True), cli.render(tests.escapes(self.scope, related="folders torn"), as_json=True))
