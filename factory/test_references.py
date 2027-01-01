"""Controls for the Python forms the deprecation checker can prove."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.references import scan  # noqa: E402


def helpers(source):
    return [r for r in scan(source, "factory.commands") if r.kind in ("load", "tool")]


class References(unittest.TestCase):
    def test_either_loader_is_visible_through_aliases_and_relative_imports(self):
        forms = (
            ("factory.commands", "from ..areas import load as get", "get"),
            ("build.commands", "from .areas import load as get", "get"),
            ("build.commands.detail", "from .. import areas as a", "a.load"),
            ("factory.commands", "import build.commands.areas", "build.commands.areas.load"),
            ("factory.commands", "import build.commands as cmd", "cmd.areas.load"),
            ("build.commands", "from factory import areas", "areas.load"),
            ("build.commands", "from build import commands", "commands.areas.load"),
        )
        for package, statement, name in forms:
            with self.subTest(statement=statement):
                code = f"{statement}\ndef read():\n    {name}(name='doc_links')"
                row, = [ref for ref in scan(code.encode(), package) if ref.kind == "load"]
                self.assertEqual((row.spelling, row.definition, row.uncertain), ("doc_links", "read", ""))

    def test_the_new_loader_does_not_confirm_dynamic_or_shadowed_calls(self):
        for code in ("from build.commands.areas import *\nload('doc_links')",
                     "from build.commands.areas import load\nload(name)",
                     "from build.commands import areas\nareas.load = other\nareas.load('doc_links')",
                     "import build.commands.areas\nbuild.commands = other\nbuild.commands.areas.tool('file')"):
            row, = helpers(code.encode())
            self.assertTrue(row.uncertain)
        self.assertFalse(helpers(b"from other.commands.areas import load\nload('doc_links')"))

    def test_operation_ownership_sees_loaded_calls_in_both_layouts(self):
        operation = "factory.landing.writer_commit.commit"
        for module in ("factory.areas", "build.commands.areas"):
            code = (f"from {module} import load as get\n"
                    "get('factory.landing.writer_commit').commit()\n"
                    "get(name).commit()\n"
                    "x = get('factory.landing.writer_commit')\n")
            calls = [r for r in scan(code.encode(), "build.commands", operations={operation}) if r.kind == "call"]
            self.assertEqual([(r.spelling, r.uncertain) for r in calls], [
                (operation, ""), ("commit", "dynamic module"), ("factory.landing.writer_commit", "indirect module load")])

    def test_imports_keep_spelling_and_both_interpretations_of_from(self):
        rows = scan(b"""import doc_links as old, factory.older.doc_links
class C:
    async def test(self):
        if ready:
            from ..older import doc_links as links
""", "factory.commands")
        self.assertEqual([(r.kind, r.spelling, r.definition, r.line) for r in rows], [
            ("import", "doc_links", "<module>", 1), ("import", "factory.older.doc_links", "<module>", 1),
            ("import", "factory.older", "C.test", 5), ("from", "factory.older.doc_links", "C.test", 5)])
        self.assertTrue(scan(b"from ..older import doc_links", "")[0].uncertain)
        with self.assertRaises(SyntaxError):
            scan(b"import ??", "")

    def test_a_second_lookup_in_the_same_function_still_counts(self):
        rows = helpers(b"""from ..areas import load as get
from factory import areas as api
import factory.areas
def escapes():
    get('doc_links').anchors
    api.load('doc_links').anchors
    factory.areas.load(name='factory.older.doc_links').anchors
""")
        self.assertEqual([r.spelling for r in rows], ["doc_links", "doc_links", "factory.older.doc_links"])
        self.assertTrue(all(r.definition == "escapes" and not r.uncertain for r in rows))

    def test_only_the_unshadowed_helper_is_confirmed(self):
        rows = helpers(b"""from factory.areas import load
def different(load):
    load("doc_links")
def branch():
    if active: load = read
    load("doc_links")
class Adapter:
    load = other
    def call(self):
        load("doc_links")
def dispatch():
    from elsewhere import load
    load("doc_links")
[load("doc_links") for load in readers]
load(prefix + suffix)
""")
        self.assertEqual([r.definition for r in rows if not r.uncertain], ["Adapter.call"])
        self.assertEqual([r.definition for r in rows if r.uncertain], ["different", "branch", "dispatch", "<module>", "<module>"])
        self.assertFalse(helpers(b"from elsewhere import load\nload('doc_links')"))
        self.assertTrue(helpers(b"from factory.areas import *\nload('doc_links')")[0].uncertain)
        self.assertTrue(helpers(b"from factory import areas\nareas.load = other\nareas.load('doc_links')")[0].uncertain)
        self.assertTrue(helpers(b"from factory.areas import load\n[(load := f) for f in readers]\nload('doc_links')")[0].uncertain)

    def test_tool_literals_stop_at_a_flag_or_a_dynamic_argument(self):
        rows = helpers(b"""import factory.areas as api
SCRIPT = 'llm-dlc/tools/brief_queue.py'
api.tool(SCRIPT, 'hold', '--reason', 'x')
api.tool(SCRIPT, 'resume', *args)
api.tool('sync.py', 'writer', 'land-candidate', revision)
def caller(SCRIPT):
    api.tool(SCRIPT, 'next')
api.tool(*words)
""")
        self.assertEqual([(r.spelling, r.operation) for r in rows if not r.uncertain], [
            ("llm-dlc/tools/brief_queue.py", ("hold",)), ("llm-dlc/tools/brief_queue.py", ("resume",)),
            ("sync.py", ("writer", "land-candidate"))])
        self.assertEqual([r.line for r in rows if r.uncertain], [7, 8])
