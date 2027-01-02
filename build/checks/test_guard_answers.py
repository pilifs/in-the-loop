"""The guard check of a landing gives these answers word for word, however it saves work. Made-up sources, inventory, records and strategies only."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib/tools"))
import claim_strategy
import guard_links as links

KEY, OTHER = "esc-" + "a" * 32, "esc-" + "b" * 32
READ, PARSE = "test_read.py::Read.test_one", "checks/test_parse.py::Parse.test_one"
BROKEN = f"{READ} · SyntaxError"


def case(name, key, method="test_one", base="unittest.TestCase", head="import unittest\n"):
    return f"{head}\nclass {name}({base}):\n    # guards: {key}\n    def {method}(self): pass\n\n    def test_plain(self): pass\n"


class Checkout(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.rows = [dict(file=file, name=f"{name}.{method}", tier="unit") for file, name in (("test_read.py", "Read"), ("checks/test_parse.py", "Parse"))
                     for method in ("test_one", "test_plain")]
        self.group = dict(id="read", behavior="Read", paths=["reader.py"], blocker="No event before the read", claims=[
            dict(strategy="deterministic test", claim="Refuse bad input", tests=[READ], reason="In process", alternative=PARSE)])
        self.write("test_read.py", case("Read", KEY))
        self.write("checks/test_parse.py", case("Parse", OTHER))
        for key, selector in ((KEY, READ), (OTHER, PARSE)):
            self.write(f"llm-dlc/regressions/{key}.json", dict(id=key, paths=["reader.py"], stage="review", symptom="Missed", evidence="made-up.md",
                                                              next="Check it", guards=[dict(selector=selector)]))
        self.settle()

    def write(self, file, value):
        path = self.root / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value if isinstance(value, str) else json.dumps(value))

    def settle(self):
        self.write("lib/tests/costs.json", dict(python=self.rows, rust=[]))
        self.write(claim_strategy.FOLDER + "/read.json", self.group)

    def answer(self):
        """The errors and what the landing preview reports, with the strategies asked too."""
        said = []
        errors = links.validate(self.root, ["lib/tests/costs.json"], [], report=lambda *args: said.append(args))
        return errors, said


class Faults(Checkout):
    def test_a_sound_checkout_has_no_finding(self):
        self.assertEqual(self.answer(), ([], []))

    def test_a_lost_guard_is_named(self):
        self.write("test_read.py", case("Read", KEY).replace(f"    # guards: {KEY}\n", ""))
        self.assertEqual(self.answer(), (["test_read.py · source guards and escape records disagree"], [(KEY, READ, "missing marker")]))

    def test_a_renamed_test_is_missing_from_the_source_and_from_the_inventory(self):
        self.write("test_read.py", case("Read", KEY, "test_first"))
        self.assertEqual(self.answer(), (
            [f"{KEY} {READ} · missing or ambiguous source test", "test_read.py · source guards and escape records disagree",
             "test strategy · read · missing or ambiguous source test"],
            [(KEY, READ, "unresolved guard"), (KEY, "test_read.py::Read.test_first", "unexpected marker")]))
        self.rows[0]["name"] = "Read.test_first"
        self.settle()
        self.assertEqual(self.answer(), (
            [f"{KEY} {READ} · missing or ambiguous inventory test", "test strategy · read · missing or ambiguous inventory test"],
            [(KEY, READ, "unresolved guard")]))

    def test_the_same_name_in_two_files_stays_two_tests_and_twice_in_one_file_is_ambiguous(self):
        self.write("checks/test_parse.py", case("Read", OTHER))
        self.rows[2]["name"] = "Read.test_one"
        self.settle()
        self.assertEqual(self.answer(), (
            [f"{OTHER} {PARSE} · missing or ambiguous inventory test", "test strategy · read · missing or ambiguous inventory test"],
            [(OTHER, PARSE, "unresolved guard")]))
        self.rows.append(dict(self.rows[0]))
        self.settle()
        self.assertEqual(self.answer()[0][0], f"{KEY} {READ} · missing or ambiguous inventory test")

    def test_a_file_that_cannot_be_parsed_is_a_finding_of_both_parts(self):
        self.write("test_read.py", "class Read(unittest.TestCase:\n")
        errors, said = self.answer()
        self.assertEqual(errors[0], f"{KEY} {BROKEN}")
        self.assertRegex(errors[1], r"^test strategy · read · .+ \(<unknown>, line 1\)$")
        self.assertEqual((len(errors), said), (2, [(KEY, READ, "unresolved guard")]))

    def test_a_strategy_that_names_a_missing_test_is_a_finding(self):
        self.group["claims"][0]["alternative"] = "checks/test_parse.py::Parse.test_gone"
        self.settle()
        self.assertEqual(self.answer(), (["test strategy · read · missing or ambiguous inventory test"], []))


if __name__ == "__main__":
    unittest.main()
