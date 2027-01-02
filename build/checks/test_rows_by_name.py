"""One check walks the test inventory once. Made-up rows only."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib/tools"))
import claim_strategy
import guard_links as links
from build.checks import test_guard_answers as answers
from build.checks.test_guard_answers import KEY, OTHER, PARSE, READ


class FoundByName(answers.Checkout):
    """One walk through the inventory finds every guard. What an inventory can get wrong still reaches each guard by itself."""
    def faults(self, rows):
        self.rows = rows
        self.settle()
        return self.answer()[0]

    def test_an_inventory_that_cannot_be_read_is_an_error_of_each_guard(self):
        nameless = {"file": "other.py", "tier": "unit"}
        for name, rows, said in (("a row without a name", [*self.rows, nameless], "KeyError"), ("a row that is no row", [*self.rows, "test"], "TypeError"),
                                 ("no list", None, "TypeError")):
            with self.subTest(name):
                self.assertEqual(self.faults(rows)[:2], [f"{KEY} {READ} · {said}", f"{OTHER} {PARSE} · {said}"])
        self.write("lib/tests/costs.json", {"rust": []})
        self.assertEqual(self.answer()[0], [f"{KEY} {READ} · KeyError", f"{OTHER} {PARSE} · KeyError", "test strategy · read · 'python'"])
        self.write("lib/tests/costs.json", "{")
        self.assertEqual(self.answer()[0][:2], [f"{KEY} {READ} · JSONDecodeError", f"{OTHER} {PARSE} · JSONDecodeError"])

    def test_the_first_fault_on_the_way_is_the_error(self):
        """A row that matches comes before a broken one. Each guard used to meet the faults in the order of the list."""
        rows = [{"name": "Read.test_one"}, self.rows[2], None]
        self.assertEqual(self.faults(rows), [f"{KEY} {READ} · KeyError", f"{OTHER} {PARSE} · TypeError", "test strategy · read · 'file'"])

    def test_a_name_that_is_no_text_is_no_test(self):
        self.assertEqual(self.faults([*self.rows, *(dict(file="test_read.py", name=name, tier="unit") for name in (None, 1, ["Read.test_one"]))]), [])

    def test_the_list_is_walked_once_for_all_guards(self):
        walks = []

        class Rows(list):
            def __iter__(self):
                walks.append(1)
                return super().__iter__()

        rows = [json.loads(path.read_bytes()) for path in sorted((self.root / "llm-dlc/regressions").glob("*.json"))]
        found, errors = links.inspect(self.root, rows, inventory=dict(python=Rows(self.rows), rust=[]))
        self.assertEqual((len(found), errors, len(walks)), (2, [], 1))
        self.assertEqual(list(claim_strategy.catalog(self.root, rows, dict(python=Rows(self.rows), rust=[]))), ["read"])
        self.assertEqual(len(walks), 2)


if __name__ == "__main__":
    unittest.main()
