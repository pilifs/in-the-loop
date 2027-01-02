"""What a change to one part of the code concerns, on made-up files."""
from pathlib import Path
import sys
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from build.checks import code_units  # noqa: E402
from build.checks.code_units import DOCS, IMPORTS, LOAD, SCRIPT  # noqa: E402


def read(text):
    return code_units.units(textwrap.dedent(text))


class Differences(unittest.TestCase):
    BEFORE = """
        import json
        LIMIT = 3
        class Shop:
            size = 1
            def open(self): return 1
        def price(): return 2
        """

    def changed(self, old, new, **more):
        return code_units.difference(read(self.BEFORE), read(self.BEFORE.replace(old, new)))

    def test_a_change_is_named_by_the_part_it_is_in(self):
        self.assertEqual(self.changed("return 2", "return 3"), {"price": "changed"})
        self.assertEqual(self.changed("return 1", "return 3"), {"Shop.open": "changed"})
        self.assertEqual(self.changed("size = 1", "size = 2"), {"Shop": "changed"})
        self.assertEqual(self.changed("LIMIT = 3", "LIMIT = 4"), {"LIMIT": "changed"})
        self.assertEqual(self.changed("price", "cost"), {"price": "gone", "cost": "new"})
        self.assertEqual(self.changed("import json", "import json, os"), {"os": "new", IMPORTS: "changed"})
        self.assertEqual(self.changed("LIMIT = 3", "LIMIT = 3\n        print(LIMIT)"), {LOAD: "changed"})
        self.assertEqual(self.changed("LIMIT = 3", "LIMIT = 3\n        if __name__ == '__main__': price()"), {SCRIPT: "changed"})

    def test_another_order_of_the_assignments_changes_how_the_file_loads(self):
        old = "A = 1\nB = A\nC = 3\ndef f(): pass\ndef g(): pass"
        self.assertEqual(code_units.difference(read(old), read("B = A\nA = 1\nC = 4\ndef f(): pass\ndef g(): pass")), {LOAD: "changed", "C": "changed"})
        self.assertEqual(code_units.difference(read(old), read("A = 1\nNEW = 2\nB = A\nC = 3\ndef g(): pass\ndef f(): pass")), {"NEW": "new"})

        for left, right in (("A = 1", "def f(value=A): return value"),
                            ("A = 1", "assert A"),
                            ("def f(): return 1", "assert f()"),
                            ("import os", "name = os.name"),
                            ("class Base: pass", "class Child(Base): pass"),
                            ("def f(): pass", "def g(fn=f): return fn")):
            first = read(f"{left}\n{right}\nOTHER = 1")
            second = read(f"{right}\n{left}\nOTHER = 2")
            self.assertEqual(code_units.difference(first, second), {LOAD: "changed", "OTHER": "changed"}, left)

        self.assertEqual(code_units.difference(read("A = 1\nB = A\nA = 2"), read("A = 1\nA = 2\nB = A")), {LOAD: "changed"})
        before = read("class C:\n    n = 1\n    def f(self, x=n): return x")
        after = read("class C:\n    def f(self, x=n): return x\n    n = 1")
        self.assertEqual(code_units.difference(before, after), {"C": "changed"})

    def test_comments_and_layout_change_nothing_and_docstrings_are_apart(self):
        self.assertEqual(self.changed("def price(): return 2", "def price():  # cheap\n\n            return 2"), {})
        self.assertEqual(self.changed("def price(): return 2", 'def price():\n            """The price."""\n            return 2'), {DOCS: "changed"})
        a = read('class A:\n    def f(): "help"\nclass B:\n    def f(): pass')
        b = read('class A:\n    def f(): pass\nclass B:\n    def f(): "help"')
        self.assertEqual(code_units.difference(a, b), {DOCS: "changed"})
        self.assertEqual(code_units.difference(read('def f(): ""'), read("def f(): pass")), {DOCS: "changed"})

    def test_a_file_that_does_not_parse_has_no_units(self):
        self.assertIsNone(read("def broken(:"))

    def test_base_class_and_metaclass_are_distinct(self):
        self.assertEqual(code_units.difference(read("class A(B): pass"), read("class A(metaclass=B): pass")), {"A": "changed"})


class Concerned(unittest.TestCase):
    def concerned(self, files, path, changes):
        """The units that changes concern, without those that changed, as `file:unit` and only for functions."""
        code = code_units.Code({name: read(text) for name, text in files.items()})
        kinds = {(f, n): u["kind"] for f, units in code.files.items() for n, u in units.items()}
        return sorted(f"{Path(f).stem}:{n}" for f, n in code.concerned(path, changes) if kinds.get((f, n)) == "def" and n not in changes)

    def test_a_constant_concerns_what_mentions_it_in_any_file_also_through_other_constants(self):
        files = {"shop.py": """
                    LIMIT = 3
                    TWICE = LIMIT * 2
                    def direct(): return LIMIT
                    def through(): return TWICE
                    def neither(): return direct()
                    """,
                 "a.py": "import shop\ndef dotted(): return shop.LIMIT\ndef other(): return shop.neither()",
                 "b.py": "from shop import TWICE as double\ndef taken(): return double",
                 "c.py": "def inside():\n    from shop import LIMIT\n    return LIMIT",
                 "d.py": "import a\ndef by_way_of(): return a.shop.LIMIT",
                 "e.py": "import unittest.mock as mock\ndef patched(): mock.patch('shop.LIMIT', 1)\ndef named(): getattr(shop, 'LIMIT')"}
        self.assertEqual(self.concerned(files, "shop.py", {"LIMIT": "changed"}),
                         ["a:dotted", "b:taken", "c:inside", "d:by_way_of", "e:named", "e:patched", "shop:direct", "shop:through"])

    def test_a_changed_function_concerns_nothing_else_as_the_record_says_who_ran_it(self):
        files = {"shop.py": "def price(): return 2\ndef total(): return price()"}
        self.assertEqual(self.concerned(files, "shop.py", {"price": "changed"}), [])
        self.assertEqual(self.concerned(files, "shop.py", {"price": "gone"}), ["shop:total"])

    def test_what_imports_a_file_that_is_gone_is_known_by_its_name(self):
        code = code_units.Code({"a.py": read("import gone\ndef late():\n    from tools import gone\ndef by_path(): return load('x', HERE / 'gone.py')\ndef other(): return 1")})
        self.assertEqual(code.importing("tools/gone.py"), {("a.py", "late"), ("a.py", "by_path")})

    def test_the_text_a_script_shows_as_its_help_concerns_who_shows_it(self):
        files = {"tool.py": '"""Does it."""\ndef main(): return __doc__\ndef other(): """Not this."""', "test_tool.py": "import tool\ndef shown(): return tool.__doc__"}
        self.assertEqual(code_units.difference(read(files["tool.py"]), read(files["tool.py"].replace("Does", "Did"))), {"__doc__": "changed"})
        self.assertEqual(self.concerned(files, "tool.py", {"__doc__": "changed"}), ["test_tool:shown", "tool:main"])
        files = {"tool.py": 'def run(): """Runs."""', "menu.py": "import tool\ndef named(): return tool.run.__doc__.strip()\ndef any(f): return f.__doc__\ndef other(): return tool.run()"}
        self.assertEqual(self.concerned(files, "tool.py", {DOCS: "changed"}), ["menu:any", "menu:named"])

        self.assertIn("__doc__", code_units.difference(read('""\nvalue = __doc__'), read('value = __doc__')))

    def test_a_constant_of_a_module_that_was_handed_on(self):
        files = {"rules.py": "RATE = 1\nplain = 2", "work.py": "core = None\ndef step(): return core.rules.RATE + core.plain",
                 "start.py": "import rules\ndef hand(): return run(rules)\ndef ask(): return rules.other()"}
        self.assertEqual(self.concerned(files, "rules.py", {"RATE": "changed"}), ["start:hand", "work:step"])

    def test_a_functions_own_variable_hides_a_global_of_the_same_name(self):
        files = {"shop.py": """
                    path = 1
                    def own(path): return path
                    def shared(): return path
                    def default(path=path): return path
                    def nested():
                        def inner(path): return path
                        return inner(path)
                    def items(): return path, [path for path in range(3)]
                    """}
        self.assertEqual(self.concerned(files, "shop.py", {"path": "changed"}),
                         ["shop:default", "shop:items", "shop:nested", "shop:shared"])

    def test_dotted_import_through_a_namespace_package(self):
        files = {"p/a.py": "RATE = 2", "p/u.py": "import p.a\ndef f(): return p.a.RATE"}
        self.assertEqual(self.concerned(files, "p/a.py", {"RATE": "changed"}), ["u:f"])

    def test_a_class_concerns_its_methods_its_subclasses_and_whoever_mentions_it(self):
        files = {"shop.py": "class Shop:\n    size = 1\n    def open(self): return self.size\ndef make(): return Shop()",
                 "big.py": "import shop\nclass Big(shop.Shop):\n    def close(self): pass"}
        self.assertEqual(self.concerned(files, "shop.py", {"Shop": "changed"}), ["big:Big.close", "shop:Shop.open", "shop:make"])

    def test_a_new_method_concerns_the_class_only_where_it_can_replace_another(self):
        files = {"base.py": "class Base:\n    def ready(self): pass",
                 "test_it.py": "import base, unittest\nclass T(base.Base, unittest.TestCase):\n    def test_a(self): pass\n    def test_b(self): pass"}
        for method, wanted in {"test_c": [], "helper": [], "ready": ["test_it:T.test_a", "test_it:T.test_b"],
                               "setUp": ["test_it:T.test_a", "test_it:T.test_b"], "__eq__": ["test_it:T.test_a", "test_it:T.test_b"]}.items():
            self.assertEqual(self.concerned(files, "test_it.py", {f"T.{method}": "new"}), wanted, method)

    def test_a_name_means_the_file_beside_it_first(self):
        files = {"jobs/tool.py": "SIZE = 1", "other/tool.py": "SIZE = 1", "jobs/use.py": "import tool\ndef f(): return tool.SIZE",
                 "far/use.py": "import tool\ndef g(): return tool.SIZE"}
        self.assertEqual(self.concerned(files, "jobs/tool.py", {"SIZE": "changed"}), ["use:f", "use:g"])
        self.assertEqual(self.concerned(files, "other/tool.py", {"SIZE": "changed"}), ["use:g"])


if __name__ == "__main__":
    unittest.main()
