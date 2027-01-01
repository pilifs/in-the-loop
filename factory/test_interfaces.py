"""Follow Factory's public routes without importing a subject, executing a target or probing the host."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import ROOT, commands, run  # noqa: E402,F401
from factory.commands import scripts  # noqa: E402
from factory.services import interfaces  # noqa: E402
from engine.python import itl_plugins  # noqa: E402
import toolchains  # noqa: E402


class Interfaces(unittest.TestCase):
    def setUp(self):
        for module, name in ((itl_plugins.Catalog, "attach"), (toolchains, "probe"), (scripts, "run")):
            self.enterContext(patch.object(module, name, side_effect=AssertionError(name)))
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError("process")))

    def ask(self, name):
        out = []
        self.assertEqual(run.run(["guide", name, "--interface", "--json"], out=out.append), 0)
        data = json.loads(out[0])
        self.assertTrue(data["guide"].endswith("#interface-and-dependencies"))
        return data

    def test_plain_exports_reach_their_example_and_test(self):
        with patch.object(itl_plugins, "load", side_effect=AssertionError("catalog")):
            data = self.ask("factory/base/headings.py")
        self.assertEqual((data["owner"], data["module"]), ("base", "factory.base.headings"))
        self.assertIn("section", data["exports"])
        self.assertNotIn("selections", data)
        self.assertIn("test_base.py", data["documentation"])
        self.assertIn("section(", data["documentation"])

    def test_a_new_export_needs_no_catalog_or_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            folder = root / "factory/base"
            folder.mkdir(parents=True)
            module = folder / "notes.py"
            for names in (["read"], ["read", "count"]):
                module.write_text(f"__all__ = {names!r}\nraise AssertionError('import')\n" +
                                  "".join(f"def {name}(text): return len(text)\n" for name in names))
                data = interfaces.describe(root, "factory/base/notes.py", scripts)
                self.assertEqual(data["exports"], names)
                self.assertIsNone(data["guide"])
            self.assertFalse((root / ".itl").exists())

    def test_a_command_uses_its_real_signature_and_effect(self):
        entry = run.TABLE["scripts run"]
        self.assertIn("guide 'scripts run' --interface", "\n".join(run.explain(entry)))
        data = self.ask("python3 factory scripts run")
        self.assertEqual(data["path"], "factory/commands/scripts.py")
        self.assertEqual(data["commands"], [dict(name=entry.name, usage="python3 factory " + entry.use,
                                                 effect=run.START, help=entry.text)])
        self.assertNotIn("selections", data)

    def test_a_named_check_and_its_script_lead_to_the_same_plan(self):
        with patch.object(itl_plugins, "load", side_effect=AssertionError("catalog")):
            by_name = self.ask("scripts guides")
            by_path = self.ask("llm-dlc/tools/doc_links.py")
        self.assertEqual(by_name["plans"], by_path["plans"])
        plan, = by_path["plans"]
        self.assertEqual(plan, scripts.shown("guides").data)
        self.assertEqual(plan["checks"][0]["command"], ["python3", "llm-dlc/tools/doc_links.py", "--changed"])
        self.assertIn("test_scripts.py", by_name["documentation"])
        self.assertNotIn("selections", by_name)

    def test_a_reader_names_its_project_binding_without_loading_it(self):
        data = self.ask("projects/pelican-swarm-benchmark/runs/pelican_runs.py")
        row, = data["selections"]
        self.assertEqual((row["id"], row["project"], row["selected_by"]), ("pelican.run-review", "pelican", "project binding"))
        self.assertEqual(row["answers"]["available"], "unknown")
        self.assertEqual(row["answers"]["authorized"], "unknown")
        self.assertEqual(row["effects"], ["read-project-evidence"])
        self.assertIn("test_review_contract.py", data["documentation"])
        self.assertIn("cover-only cover-and-title", data["documentation"])

    def test_a_sibling_does_not_inherit_provider_selection(self):
        root = "projects/pelican-swarm-benchmark/runs/"
        self.assertNotIn("selections", self.ask(root + "review.py"))
        self.assertEqual(self.ask(root + "component.toml")["selections"][0]["id"], "pelican.run-review")

    def test_unknown_commands_and_linked_sources_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "other").mkdir()
            (root / "link").symlink_to(root / "other")
            for subject in ("scripts missing", "lost command", "../other", "/outside", "link"):
                with self.subTest(subject=subject), self.assertRaises((ValueError, run.Refused)):
                    interfaces.describe(root, subject, scripts)


if __name__ == "__main__":
    unittest.main()
