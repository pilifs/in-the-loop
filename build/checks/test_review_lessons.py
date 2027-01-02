"""Deterministic suggestions from a disposable register. Never replay, verify guards or start a test."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from build.checks import escapes, replay, test_costs  # noqa: E402
from build.checks.test_escapes import capture  # noqa: E402
from factory import run as cli  # noqa: E402
from factory.commands import tests  # noqa: E402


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
        self.enterContext(patch("factory.base.deprecation.explain", return_value=dict(ok=True, findings=[])))
        self.enterContext(patch.object(escapes, "_commits", return_value=set()))
        self.enterContext(patch.object(escapes, "check_pin", side_effect=AssertionError("pin replay")))
        self.enterContext(patch.object(replay, "ask", side_effect=AssertionError("guard ran")))
        register(self.root)

    # guards: esc-11123b5c6f0949819372de81bc69b5ad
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

    # guards: esc-eddd3820169b47cfbd7e03ecc81f6f86
    def test_two_frequent_terms_need_another_clue(self):
        for n in range(12, 36):
            capture(self.root, id=key(n), symptom=f"Orchard table in region {n}", evidence=f"p.md#{n}")
        capture(self.root, id=key(36), symptom="Orchard table lost the spindle.")
        weak = tests.escapes(self.scope, related="table orchard")
        self.assertEqual(weak.data["candidates"], 0)
        specific = tests.escapes(self.scope, related="spindle orchard")
        self.assertEqual([s["id"] for s in specific.data["suggestions"]], [key(36)])

    # guards: esc-56e9a4dd39124c8cb603afdb74025039
    def test_an_account_of_a_direct_match_or_reference_stays_in_the_short_view(self):
        for shown in (tests.escapes("storage/move.py", related=self.words),
                      tests.escapes(self.scope, related=key(2))):
            self.assertEqual([r["id"] for r in shown.data["companions"]], [key(3)])
            self.assertIn(key(3), cli.render(shown))
            self.assertFalse({key(2),key(3)} & {s["id"] for s in shown.data["suggestions"]})

    # guards: esc-0fc96fb56fcd4ad8a3161812e751a8ee
    def test_an_invalid_optional_gap_marks_the_answer_incomplete(self):
        capture(self.root, id=key(8), paths=[self.scope], gap=15)
        answer = tests.escapes(self.scope, related=self.words)
        self.assertEqual(answer.code, 1)
        self.assertFalse(answer.data["complete"])
        self.assertIn(key(8), cli.render(answer))
        self.assertIn("gap", answer.data["registerIssues"][0])
        self.assertIn(key(1), cli.render(answer))

    # guards: esc-860c6601f75f4396a26a73c59d292bd2
    def test_a_self_reference_or_missing_target_is_not_another_account(self):
        for target in (key(8),key(99)):
            capture(self.root, id=key(8), duplicateOf=target)
            shown = tests.escapes(self.scope, related=self.words)
            self.assertEqual(shown.code, 1)
            self.assertIn(key(8), shown.data["registerIssues"][0])
            self.assertIn("duplicateOf", cli.render(shown))

    def test_deleted_changed_record_and_missing_or_empty_register_stay_visible(self):
        with self.assertRaises(tests.Refused):
            tests.escapes(related=self.words)
        with patch.object(test_costs, "changed_paths", return_value=[f"{escapes.FOLDER}/{key(90)}.json"]):
            answer = tests.escapes(changed=True, related=self.words)
            self.assertEqual(answer.code, 1)
            self.assertEqual(answer.data["changedIds"], [key(90)])
            self.assertIn(key(90), cli.render(answer))
        other = self.root/"other"
        with patch.object(tests, "ROOT", other):
            for label in ("register unavailable", "empty register"):
                answer = tests.escapes(self.scope, related=self.words)
                self.assertEqual(answer.code, 1)
                self.assertIn(label, cli.render(answer))
                self.assertFalse(answer.data["complete"])
                if not other.exists():
                    (other/escapes.FOLDER).mkdir(parents=True)

    def test_either_direction_of_a_link_precedes_invariants_then_text(self):
        invariant = "Deliveries preserve the seal"
        capture(self.root, id=key(20), invariant=invariant, symptom="Marked crates outside warehouse", related=[key(21)])
        capture(self.root, id=key(21), symptom="Mirrors reflect sunlight", evidence="other.md")
        capture(self.root, id=key(22), invariant=invariant, symptom="Double entry")
        capture(self.root, id=key(23), symptom="Marked crates outside warehouse delayed", evidence="second.md")
        result = tests.escapes(self.scope, related=key(20)).data["suggestions"]
        self.assertEqual([s["id"] for s in result], [key(21),key(22),key(23)])
        self.assertTrue(result[1]["reason"]["sameInvariant"])
        self.assertTrue(tests.escapes(self.scope, related=key(21)).data["suggestions"][0]["reason"]["linked"])
        for n in (20, 22):
            capture(self.root, id=key(n), invariant="missing scenario", symptom=f"a file {n}")
        self.assertEqual(tests.escapes(self.scope, related=key(20)).data["suggestions"], [])

    def test_correction_in_the_other_direction_and_shared_failure_evidence(self):
        capture(self.root, id=key(20), symptom="Parcel weight", correctedBy=key(21))
        capture(self.root, id=key(21), symptom="Scale changed", lesson="Check the scale")
        answer = tests.escapes(self.scope, related="weight parcel")
        self.assertIn("matched "+key(20), cli.render(answer))
        self.assertIn("Check the scale", cli.render(answer))
        for n, text in ((22, "Saffron coral"), (23, "Kestrel brass"), (24, "Saffron alone")):
            capture(self.root, id=key(n), symptom=text, firstFailure="9"*40, evidence="first.md#both")
        shown = tests.escapes(self.scope, related="brass saffron coral kestrel")
        a,b = shown.data["suggestions"]
        self.assertEqual([a["id"], b["id"]], [key(23),key(22)])
        self.assertEqual(a["sameEvidenceAs"], [key(22)])
        self.assertEqual(b["sameEvidenceAs"], [key(23)])
        self.assertIn("same first-failure revision and evidence as "+key(22), cli.render(shown))
