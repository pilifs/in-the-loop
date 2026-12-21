"""Offline review data stays tied to the same verified comparison."""
import json
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from factory_review import factory_page
from itl import Claim, History, Impact, Node


class Page(unittest.TestCase):
    def test_roles_unknowns_and_inert_statements_survive_export(self):
        claim = Claim("published", ["measurement"], ["review"])
        history = History([Node("measurement"), Node("review")], [claim], revision="v1")
        result = Impact(history, ("review",), (), (), frozenset({"review"}),
                        frozenset({"review"}), frozenset(), (), ())
        view = factory_page.snapshot("example", result)
        text = "</script><aside>untrusted</aside>"
        section = factory_page.section(history, [view], dict(questions=[dict(statement=text)]))
        html = factory_page.render(section, section).decode()
        self.assertNotIn(text, html)
        element = re.search(r'<script id="report" type="application/json">(.+?)</script>', html)
        data = json.loads(element.group(1))[0]
        self.assertEqual(data["history"], history.pin)
        self.assertEqual(data["claims"][0][-1], text)
        selected = data["choices"][0]
        self.assertEqual(selected["states"], ["context"])
        self.assertEqual(selected["paths"]["0"][0]["role"], "context")
        self.assertEqual(selected["experiment"]["rows"], [0])
        self.assertEqual(selected["counts"]["context_only"], 1)
        limits = factory_page.pack_limits(history, [view, view], 0)
        self.assertEqual(len(limits["paths"]), 1)
        self.assertEqual(limits["rows"][1]["states"], "c")
        self.assertEqual(limits["rows"][1]["affected"], [1])
        self.assertEqual(limits["paths"][limits["rows"][0]["paths"][0]], view["paths"][0])
        with self.assertRaisesRegex(ValueError, "gaps"):
            factory_page.pack_limits(history, [view, dict(view, missing=["review"])], 0)
        missing = Impact(history, (), ("measurement",), (), frozenset(), frozenset(),
                         frozenset({"measurement"}), (), ())
        self.assertEqual(factory_page.snapshot("omit", missing)["states"], ["unknown"])


if __name__ == "__main__":
    unittest.main()
