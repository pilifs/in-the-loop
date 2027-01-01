"""Follow Factory's public routes without importing a subject, executing a target or probing the host."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import ROOT, commands, run  # noqa: E402,F401
from factory.base import deprecation  # noqa: E402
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
            data = self.ask("build/libs/headings.py")
        self.assertEqual((data["owner"], data["module"]), ("base", "build.libs.headings"))
        self.assertIn("section", data["exports"])
        self.assertNotIn("selections", data)
        self.assertIn("test_base.py", data["documentation"])
        self.assertIn("section(", data["documentation"])

    def test_fixture_selection_has_an_interface_but_test_helpers_do_not(self):
        api = self.ask("build/checks/fixture_selection.py")
        self.assertEqual(api["guide"], "build/checks/README.md#interface-and-dependencies")
        self.assertIn("plan", api["exports"])
        helper = interfaces.describe(ROOT, "jobs/fixtures/submission_dates.py", scripts)
        self.assertEqual((helper["kind"], helper["owner"], helper["guide"]), ("path", None, None))
        self.assertNotIn("exports", helper)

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

    # guards: esc-71b526edf4ac4bb182386f019492570b
    def test_an_old_entry_point_names_its_new_place(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "llm-dlc/tools").mkdir(parents=True)
            old = root / "llm-dlc/tools/notes.py"
            said = "Moved to factory/base/notes.py. This file keeps the old name working."
            for text, expected in ((f'#!/usr/bin/env python3\n"""{said}"""\nraise AssertionError("import")\n', said),
                                   ("x = 1\n", None), ("def broken(:\n", None)):
                old.write_text(text)
                data = interfaces.describe(root, "llm-dlc/tools/notes.py", scripts)
                self.assertEqual(data.get("about"), expected)
                self.assertEqual("About  " + said in interfaces.lines(data), expected is not None)

    def test_the_printed_command_and_its_module_show_the_same_call(self):
        for name, expected in (
                ("change explain", ("python3 factory change explain PATH · ask", "Show the rules")),
                ("factory/commands/changes.py", ("python3 factory change explain PATH · ask", "python3 factory change callers PATH · ask"))):
            self.printed(name, expected)

    def test_the_printed_plan_and_reader_name_their_effects(self):
        for name, expected in (
                ("scripts guides", ("python3 factory scripts run guides --dry-run", "python3 llm-dlc/tools/doc_links.py --changed")),
                ("projects/pelican-swarm-benchmark/runs/pelican_runs.py",
                 ("pelican.run-review  project binding  pelican", "Calls  pelican_runs.catalog", "Effects  read-project-evidence"))):
            self.printed(name, expected)

    def printed(self, name, expected):
        out = []
        self.assertEqual(run.run(["guide", name, "--interface", "--full"], out=out.append), 0)
        for words in expected:
            self.assertIn(words, "\n".join(out))

    def test_a_guide_without_an_interface_section_is_named_as_such(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "factory").mkdir()
            (root / "factory/README.md").write_text("# Notes\n")
            data = interfaces.describe(root, "factory", scripts)
        self.assertEqual((data["guide"], data["documentation"]), ("factory/README.md", None))
        self.assertIn("No interface section here. Check the owning guide and path restrictions before use.", interfaces.lines(data))

    def test_the_other_views_lead_here(self):
        self.assertEqual(scripts.scripts("guides").next, "guide 'scripts guides' --interface")
        with patch.object(deprecation, "explain", return_value=dict(ok=True, tracked=True)), \
                patch.object(deprecation, "lines", return_value=["made up"]):
            self.assertIn("python3 factory guide 'made up/notes.py' --interface", run.TABLE["change explain"].call("made up/notes.py").lines)

    def test_a_command_uses_its_real_signature_and_effect(self):
        entry = run.TABLE["scripts run"]
        self.assertIn("guide 'scripts run' --interface", "\n".join(run.explain(entry)))
        data = self.ask("python3 factory scripts run")
        self.assertEqual(data["path"], "build/commands/scripts.py")
        self.assertEqual(self.ask("python3 build scripts run")["commands"], data["commands"])
        old = self.ask("factory/commands/scripts.py")
        self.assertIn("build/commands/scripts.py", old["about"])
        self.assertEqual(old["commands"], self.ask(data["path"])["commands"])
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

    def test_migrated_core_projects_and_forwarders_report_owner_and_declarations(self):
        from factory.older import doc_links

        # Discover the real set of guides once for this checkout.
        self.enterContext(patch.object(doc_links, "guides", return_value=doc_links.guides(ROOT)))
        with patch.object(itl_plugins, "load", side_effect=AssertionError("catalog")):
            engine_client = self.ask("core/engine/python/itl.py")
            self.assertEqual((engine_client["kind"], engine_client["owner"], engine_client["module"]),
                             ("module", "engine", "core.engine.python.itl"))
            self.assertEqual(engine_client["guide"], "core/engine/python/README.md#interface-and-dependencies")
            self.assertTrue(engine_client["about"])

            review = self.ask("projects/run_review.py")
            self.assertEqual((review["kind"], review["owner"], review["module"]), ("module", "projects", "projects.run_review"))
            self.assertIn("Card", review["exports"])
            self.assertIn("main", review["exports"])

            discovery = self.ask("projects/discovery/review.py")
            self.assertEqual((discovery["kind"], discovery["owner"], discovery["module"]),
                             ("module", "discovery", "projects.discovery.review"))
            self.assertEqual(discovery["guide"], "projects/discovery/README.md#interface-and-dependencies")

            intake = self.ask("planning/intake/brief_intake.py")
            self.assertEqual(intake["guide"], "briefs/README.md#interface-and-dependencies")
            self.assertEqual((intake["owner"], intake["module"]), ("briefs", "planning.intake.brief_intake"))

            ledger = self.ask("build/orchestration/clients/turn_ledger.py")
            self.assertEqual((ledger["kind"], ledger["owner"]), ("module", "clients"))
            self.assertIn("Ledger", ledger["exports"])
            self.assertEqual(ledger["guide"], "build/orchestration/clients/README.md#interface-and-dependencies")

        for old_path, expected in (("engine/python/itl.py", "Moved to core/engine/python/itl.py."),
                                   ("loops/run_review.py", "Moved to projects/run_review.py.")):
            out = []
            self.assertEqual(run.run(["guide", old_path, "--interface", "--json"], out=out.append), 0)
            data = json.loads(out[0])
            self.assertEqual(data["kind"], "path")
            self.assertTrue((data.get("about") or "").startswith(expected), data)
            self.assertIn("About  " + data["about"], interfaces.lines(data))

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
