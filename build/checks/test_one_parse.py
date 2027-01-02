"""One check parses a test file once. Made-up sources only."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib/tools"))
import guard_links as links
from build.checks import test_guard_answers as answers
from build.checks.test_guard_answers import KEY, case


class ParsedOnce(answers.Checkout):
    """Within one run the links and the strategies share what a test file said, as long as it still reads the same."""
    def setUp(self):
        super().setUp()
        self.write("base.py", "import unittest\n\n\nclass Shared(unittest.TestCase):\n    def test_shared(self): pass\n")
        self.write("test_read.py", case("Read", KEY, base="Shared", head="from base import Shared\n"))

    def source(self, parsed):
        try:
            return links._sources(self.root, "test_read.py", "test_read.py", parsed)
        except ValueError as exc:
            return str(exc)

    def test_both_parts_ask_and_the_file_is_parsed_once_per_run(self):
        with patch.object(links.cost_inventory, "PyModule", wraps=links.cost_inventory.PyModule) as parse:
            for runs in (1, 2):    # nothing is kept for the next run
                self.assertEqual(self.answer(), ([], []))
                own = [call.args[0].name for call in parse.call_args_list if call.args[0].name.startswith("test_")]
                self.assertEqual(sorted(own), sorted(["test_read.py", "test_parse.py"] * runs))

    def test_an_answer_is_dropped_when_the_file_or_one_of_its_bases_reads_differently(self):
        parsed = {}
        before = self.source(parsed)
        tests, plain = "import unittest\n\n\nclass Shared(unittest.TestCase): pass\n", "class Shared: pass\n"    # only the first makes Read a test class
        for name, change in (("the file", {"test_read.py": case("Read", KEY, "test_first", "Shared", "from base import Shared\n")}), ("its base", {"base.py": plain}),
                             ("the next place", {"base.py": None, "base/__init__.py": tests}), ("an earlier place again", {"base.py": plain}),
                             ("no file", {"test_read.py": None})):
            with self.subTest(name):
                for file, text in change.items():
                    (self.root / file).unlink() if text is None else self.write(file, text)
                now = self.source(parsed)
                self.assertEqual(now, self.source(None))    # what a reader says that keeps nothing
                self.assertNotEqual(now, before)
                before = now

    # guards: esc-56a89ed61a8f489fb3475a33d7a69eb6
    def test_a_base_that_changes_in_the_middle_of_a_reading_leaves_no_answer_behind(self):
        """Somebody saves the base file after the class has counted as a test class. The strategies read it again and find no test."""
        tests, plain = "import unittest\n\n\nclass Shared(unittest.TestCase): pass\n", "class Shared: pass\n"
        missing = "test strategy · read · missing or ambiguous source test"
        for name, start in (("a base that changes", {"base.py": tests}), ("a base that appears", {"base/__init__.py": tests})):
            with self.subTest(name):
                (self.root / "base.py").unlink(missing_ok=True)
                for file, text in start.items():
                    self.write(file, text)
                looks, read = [], links._base

                def look(place):
                    said = read(place)
                    if place.name in ("base.py", "__init__.py") and said and not looks:
                        looks.append(place)
                        self.write("base.py", plain)
                    return said

                with patch.object(links, "_base", look):
                    self.assertEqual(self.answer(), ([missing], []))

    def test_a_reader_cannot_change_what_the_next_one_gets(self):
        parsed = {}
        keys, marked = self.source(parsed)
        for answer in (keys, self.source(parsed)[0]):
            self.assertEqual(answer["test_read.py::Read.test_gone"], [])    # only asking adds a name
        keys["test_read.py::Read.test_one"][0].append("more")
        marked[KEY] += 1
        self.assertEqual(self.source(parsed), self.source(None))


if __name__ == "__main__":
    unittest.main()
