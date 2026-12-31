"""One catalog, two ways to select a provider. Every repository here is made up and disposable."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import itl_plugins as plugins

REVIEW, TYPES, PLAN = "loop-review/v1", "review-types/v1", "harness-plan/v1"
CATALOG = f"""
schema = "itl-plugins/v1"
[interfaces."{REVIEW}"]
contract = "contracts/review.toml"
[interfaces."{TYPES}"]
contract = "contracts/types.toml"
host = true
[interfaces."{PLAN}"]
contract = "contracts/plan.toml"
[providers."java.run-review"]
manifest = "java/component.toml"
[providers."pelican.run-review"]
manifest = "pelican/component.toml"
[providers."harness.pi"]
manifest = "pi/component.toml"
[projects.java]
bindings = {{ "{REVIEW}" = "java.run-review" }}
[projects.pelican]
bindings = {{ "{REVIEW}" = "pelican.run-review" }}
[projects.pelican.defaults."{REVIEW}"]
page_size = 8
[workflows.weekly.defaults."{REVIEW}"]
page_size = 6
"""
REVIEW_CONTRACT = f"""
schema = "itl-interface/v1"
id = "{REVIEW}"
summary = "List and compare runs."
operations = ["catalog", "compare"]
[settings.page_size]
type = "integer"
summary = "Entries on a page."
default = 12
minimum = 1
maximum = 100
"""


def contract(name, *operations):
    return f'schema = "itl-interface/v1"\nid = "{name}"\nsummary = "S."\noperations = {json.dumps(operations)}\n'


def component(name, *provides, **extra):
    data = dict(id=name, version="1.0.0", owner="tests", provides=provides, public=["module.function"], **extra)
    return 'schema = "itl-component/v1"\n' + "".join(f"{key} = {json.dumps(value)}\n" for key, value in data.items())


class Repository(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.put(".itl/project.toml", 'schema = "itl-project/v1"\n[projects.java]\n[projects.pelican]\n[projects.other]\n')
        self.put(".itl/plugins.toml", CATALOG)
        self.put("contracts/review.toml", REVIEW_CONTRACT)
        self.put("contracts/types.toml", contract(TYPES))
        self.put("contracts/plan.toml", contract(PLAN, "plan"))
        self.put("java/component.toml", component("java.run-review", REVIEW, requires=[TYPES]))
        self.put("pelican/component.toml", component("pelican.run-review", REVIEW, requires=[TYPES]))
        self.put("pi/component.toml", component("harness.pi", PLAN))

    def put(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def catalog(self, extra="", *, old="", new=""):
        self.assertIn(old, CATALOG)
        self.put(".itl/plugins.toml", CATALOG.replace(old, new) + extra)
        return plugins.load(self.root)

    def run_cli(self, *argv):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            code = plugins.main(self.root, "", {}, ["plugins", *argv])
        return code, out.getvalue(), err.getvalue()


class Selection(Repository):
    def test_an_exact_id_and_a_project_binding_use_the_same_catalog(self):
        catalog = plugins.load(self.root)
        self.assertEqual(catalog.check()["problems"], [])
        named = catalog.resolve("harness.pi", interface=PLAN)
        self.assertEqual((named["selected_by"], named["operations"]), ("exact ID", ["plan"]))
        for project in ("java", "pelican"):
            bound = catalog.resolve(interface=REVIEW, project=project)
            self.assertEqual((bound["id"], bound["selected_by"]), (f"{project}.run-review", "project binding"))
            self.assertEqual(bound["requires"], [dict(interface=TYPES, supplied_by="host")])

    def test_a_project_binding_wins_and_an_unbound_interface_stays_unbound(self):
        catalog = plugins.load(self.root)
        for project in ("other", None):
            self.assertIn("is not bound", catalog.explain(interface=REVIEW, project=project)["problems"][0])
        catalog = self.catalog(old="[projects.java]", new=f'[bindings]\n"{REVIEW}" = "pelican.run-review"\n[projects.java]')
        for project, name, how in (("other", "pelican.run-review", "repository binding"),
                                   (None, "pelican.run-review", "repository binding"),
                                   ("java", "java.run-review", "project binding")):
            report = catalog.resolve(interface=REVIEW, project=project)
            self.assertEqual((report["id"], report["selected_by"]), (name, how))

    def test_an_invalid_project_binding_never_falls_back(self):
        for wrong, reason in (("java.unlisted", "is not listed"), ("harness.pi", "does not provide")):
            with self.subTest(wrong):
                catalog = self.catalog(f'[bindings]\n"{REVIEW}" = "pelican.run-review"\n',
                                       old=f'"{REVIEW}" = "java.run-review"', new=f'"{REVIEW}" = "{wrong}"')
                report = catalog.explain(interface=REVIEW, project="java")
                self.assertEqual(report["id"], wrong)
                self.assertIn(reason, report["problems"][0])
                self.assertTrue(any(wrong in p for p in catalog.check()["problems"]))
                with self.assertRaisesRegex(plugins.PluginError, reason):
                    catalog.resolve(interface=REVIEW, project="java")

    def test_the_four_answers_stay_apart(self):
        catalog = plugins.load(self.root)
        def answers(*args, **kwargs):
            return list(catalog.explain(*args, **kwargs)["answers"].values())
        self.assertEqual(answers("harness.pi"), ["yes", "yes", "unknown", "unknown"])
        self.assertEqual(answers("harness.pi", interface=REVIEW), ["yes", "no", "unknown", "unknown"])
        self.assertEqual(answers("harness.pi", interface="harness-execution/v1"), ["yes", "no", "unknown", "unknown"])
        self.assertEqual(answers("harness.claude"), ["no", "unknown", "unknown", "unknown"])

    def test_no_catalog_and_an_empty_catalog_expose_nothing(self):
        (self.root / ".itl/plugins.toml").unlink()
        absent = plugins.load(self.root)
        self.assertEqual((absent.listing()["providers"], absent.check()["problems"]), ([], []))
        self.put(".itl/plugins.toml", 'schema = "itl-plugins/v1"\n')
        empty = plugins.load(self.root)
        self.assertEqual((empty.listing()["providers"], empty.check()["problems"]), ([], []))
        self.assertIsNotNone(empty.source)
        for catalog in (absent, empty):
            self.assertEqual(catalog.explain("harness.pi")["answers"]["registered"], "no")


class Settings(Repository):
    def value(self, catalog, **request):
        row = catalog.resolve(interface=REVIEW, **request)["settings"]["page_size"]
        return row["value"], row["source"], [old["value"] for old in row["replaced"]]

    def test_each_level_wins_over_the_ones_before_it_and_keeps_them(self):
        catalog = plugins.load(self.root)
        self.assertEqual(self.value(catalog, project="java"), (12, "interface", []))
        self.assertEqual(self.value(catalog, project="pelican"), (8, "project", [12]))
        self.assertEqual(self.value(catalog, project="pelican", workflow="weekly"), (6, "workflow", [12, 8]))
        self.assertEqual(self.value(catalog, project="pelican", workflow="weekly", settings=dict(page_size=4)),
                         (4, "invocation", [12, 8, 6]))
        catalog = self.catalog(f'[defaults."{REVIEW}"]\npage_size = 20\n')
        self.assertEqual(self.value(catalog, project="java"), (20, "repository", [12]))
        self.assertEqual(self.value(catalog, project="pelican"), (8, "project", [12, 20]))

    def test_a_refused_override_is_reported_and_changes_nothing(self):
        catalog = plugins.load(self.root)
        for settings, reason in (([("page_size", 0)], "below the minimum"), ([("page_size", 101)], "above the maximum"),
                                 ([("page_size", True)], "not of type integer"), ([("page_size", "8")], "not of type"),
                                 ([("colour", 1)], "no setting colour"),
                                 ([("page_size", 4), ("page_size", 5)], "given twice")):
            with self.subTest(settings):
                report = catalog.explain(interface=REVIEW, project="java", settings=settings)
                self.assertIn(reason, report["rejected"][0]["reason"])
                self.assertIn(reason, report["problems"][0])
                self.assertEqual(report["settings"]["page_size"]["value"], 4 if len(settings) == 2 else 12)

    def test_a_contract_limits_who_may_override_and_can_leave_a_value_open(self):
        self.put("contracts/review.toml", REVIEW_CONTRACT + 'levels = ["repository", "invocation"]\n')
        catalog = plugins.load(self.root)
        self.assertIn("cannot be set by the project", " ".join(catalog.check()["problems"]))
        self.assertIn("cannot be set by the workflow", " ".join(catalog.check()["problems"]))
        self.assertEqual(self.value(catalog, project="java", settings=dict(page_size=5))[0], 5)
        self.put("contracts/review.toml", REVIEW_CONTRACT.replace("default = 12\n", ""))
        report = plugins.load(self.root).explain(interface=REVIEW, project="java")
        self.assertEqual((report["missing_settings"], report["settings"]), (["page_size"], {}))
        self.assertIn("needs a value for page_size", report["problems"][0])
        self.put("contracts/review.toml", REVIEW_CONTRACT.replace("default = 12\n", "").replace("minimum = 1", "minimum = 200"))
        self.assertIn("minimum 200 is above maximum 100", "\n".join(plugins.load(self.root).check()["problems"]))


class Declarations(Repository):
    def problems(self, catalog):
        return "\n".join(catalog.check()["problems"])

    def test_a_malformed_catalog_exposes_nothing(self):
        for text, reason in (
                ("schema = 1", "expected schema"), (CATALOG.replace("itl-plugins/v1", "itl-plugins/v2"), "expected schema"),
                (CATALOG + "[surprise]\n", "unknown key surprise"),
                (CATALOG + '[providers."harness.pi"]\nmanifest = "x"\n', "providers"),
                (CATALOG + '[bindings]\n"harness-plan" = "harness.pi"\n', "is not an interface"),
                (CATALOG.replace('manifest = "pi/component.toml"', 'manifest = "pi/component.toml"\nrun = "sh"'), "unknown key run")):
            with self.subTest(reason):
                self.put(".itl/plugins.toml", text)
                catalog = plugins.load(self.root)
                self.assertEqual((catalog.usable, catalog.listing()["providers"]), (False, []))
                self.assertIn(reason, self.problems(catalog))
                self.assertIn(reason, catalog.explain("harness.pi")["problems"][0])

    def test_a_broken_manifest_stops_only_what_depends_on_it(self):
        good = component("java.run-review", REVIEW, requires=[TYPES])
        for text, reason in ((good.replace("java.run-review", "java.other"), "the catalog lists java.run-review"),
                             (good.replace("1.0.0", "1.0"), "is not a version"), (good + 'command = "sh"\n', "unknown key command"),
                             (good.replace('owner = "tests"\n', ""), "missing owner"),
                             (component("java.run-review", REVIEW, effects=["launch"]), "is not an effect"),
                             (good.replace('"module.function"', '"rm -rf"'), "is not a dotted entry point"),
                             (good + "[[external]]\nname = 'jdk'\nfor = ['compare']\noptional = false\non_missing = 'reduced'\n",
                              "the operation is unavailable")):
            with self.subTest(reason):
                self.put("java/component.toml", text)
                catalog = plugins.load(self.root)
                self.assertIn(reason, self.problems(catalog))
                self.assertIn(reason, catalog.explain(interface=REVIEW, project="java")["problems"][0])
                self.assertEqual(catalog.explain(interface=REVIEW, project="pelican")["problems"], [])
                self.assertEqual([row["status"] for row in catalog.listing()["providers"]], ["ok", "broken", "ok"])

    def test_paths_stay_inside_and_links_are_not_followed(self):
        outside = Path(self.enterContext(TemporaryDirectory())).resolve()
        (outside / "component.toml").write_text(component("harness.pi", PLAN))
        (self.root / "linked").symlink_to(outside)
        (self.root / "pi/link.toml").symlink_to(outside / "component.toml")
        for path in ("../component.toml", str(outside / "component.toml"), "pi/../pi/component.toml", "linked/component.toml",
                     "pi/link.toml", "pi", "pi/absent.toml"):
            with self.subTest(path):
                catalog = self.catalog(old="pi/component.toml", new=path)
                self.assertTrue(catalog.explain("harness.pi")["problems"])
                self.assertIsNone(catalog.providers["harness.pi"])

    def test_an_interface_of_the_host_cannot_be_bound(self):
        self.put("pi/component.toml", component("harness.pi", PLAN, TYPES))
        catalog = self.catalog(f'[bindings]\n"{TYPES}" = "harness.pi"\n')
        self.assertIn("supplied by the host", self.problems(catalog))
        self.assertIn("supplied by the host", catalog.explain(interface=TYPES)["problems"][0])
        self.assertEqual(catalog.resolve("java.run-review")["requires"], [dict(interface=TYPES, supplied_by="host")])
        # Binding one interface of a multi-interface provider must not skip checking its other provided interfaces.
        self.put("java/component.toml", component("java.run-review", REVIEW, TYPES, requires=[TYPES]))
        self.assertIn("supplied by the host", self.problems(plugins.load(self.root)))

    def test_a_contract_answers_only_to_its_own_name_and_a_provided_one_must_be_declared(self):
        self.put("contracts/plan.toml", contract("other-plan/v1", "plan"))
        catalog = plugins.load(self.root)
        self.assertIn(f"the catalog lists {PLAN}", self.problems(catalog))
        self.assertIn(f"the catalog lists {PLAN}", catalog.explain("harness.pi")["problems"][0])
        self.put("contracts/plan.toml", contract(PLAN, "plan"))
        self.put("pi/component.toml", component("harness.pi", PLAN, "harness-events/v1"))
        self.assertIn("provides harness-events/v1, which", self.problems(plugins.load(self.root)))

    def test_an_unknown_project_and_operation_are_named(self):
        catalog = self.catalog(f'[projects.absent]\nbindings = {{ "{REVIEW}" = "java.run-review" }}\n')
        self.assertIn("projects.absent is not a project", self.problems(catalog))
        self.assertIn("no project absent", catalog.explain(interface=REVIEW, project="absent")["problems"][0])
        self.put("pi/component.toml", component("harness.pi", PLAN)
                 + "[[external]]\nname = 'node'\nfor = ['compare']\noptional = true\non_missing = 'reduced'\n")
        self.assertIn("node is for compare", self.problems(plugins.load(self.root)))


class Dependencies(Repository):
    def test_a_required_interface_needs_the_right_version_and_a_binding(self):
        self.put("java/component.toml", component("java.run-review", REVIEW, requires=["review-types/v2"]))
        problem = plugins.load(self.root).explain(interface=REVIEW, project="java")["problems"][0]
        self.assertIn("review-types/v2 is not declared", problem)
        self.assertIn("it declares review-types/v1", problem)
        self.put("java/component.toml", component("java.run-review", REVIEW, requires=[PLAN]))
        self.assertIn("which is not bound", plugins.load(self.root).explain("java.run-review")["problems"][0])
        catalog = self.catalog(f'[bindings]\n"{PLAN}" = "harness.pi"\n')
        chain = catalog.resolve("java.run-review")["requires"]
        wrong = self.catalog(f'[bindings]\n"{PLAN}" = "pelican.run-review"\n').explain("java.run-review")
        self.assertIn("pelican.run-review does not provide harness-plan/v1", wrong["problems"][0])
        self.assertEqual(chain, [dict(interface=PLAN, supplied_by="harness.pi", version="1.0.0", requires=[])])

    def test_an_optional_dependency_can_be_missing_but_a_cycle_cannot(self):
        def optional(name, provides, wanted, operation):
            return component(name, provides) + f'[[optional]]\ninterface = "{wanted}"\nfor = ["{operation}"]\n'
        self.put("java/component.toml", optional("java.run-review", REVIEW, PLAN, "compare"))
        row, = plugins.load(self.root).resolve("java.run-review")["requires"]
        self.assertEqual((row["supplied_by"], row["for"], row["optional"]), (None, ["compare"], True))
        self.assertIn("not bound", row["missing"])
        self.put("pi/component.toml", optional("harness.pi", PLAN, REVIEW, "plan"))
        catalog = self.catalog(f'[bindings]\n"{PLAN}" = "harness.pi"\n"{REVIEW}" = "java.run-review"\n')
        self.assertIn("java.run-review → harness.pi → java.run-review", catalog.explain("java.run-review")["problems"][0])
        self.assertIn("need each other", "\n".join(catalog.check()["problems"]))


class Calls(Repository):
    """An application brings the code. The catalog only says which of it is meant."""

    def setUp(self):
        super().setUp()
        self.put("java/review.py", "raise AssertionError('no text of the repository is imported')")
        self.loaded = []

    def implementations(self, *names, **operations):
        def load(name):
            self.loaded.append(name)
            return dict(dict(catalog=lambda: name, compare=lambda *pair: (name, *pair), extra=print), **operations)
        return {name: plugins.Implementation(lambda name=name: load(name), ("java/review.py",)) for name in names}

    def test_only_the_selected_provider_is_loaded_and_only_the_contracts_operations_come_back(self):
        both = self.implementations("java.run-review", "pelican.run-review")
        chosen = plugins.load(self.root).attach(both, interface=REVIEW, project="pelican")
        self.assertEqual((self.loaded, list(chosen.operations)), (["pelican.run-review"], ["catalog", "compare"]))
        self.assertEqual(chosen.operations["compare"]("a", "b"), ("pelican.run-review", "a", "b"))
        self.assertEqual((chosen.settings, chosen.gaps), (dict(page_size=8), ()))
        self.assertEqual([row["path"] for row in chosen.report["code"]], ["java/review.py"])

    def test_nothing_is_loaded_after_a_refusal(self):
        catalog = plugins.load(self.root)
        java = self.implementations("java.run-review")
        for request, reason in ((dict(interface=REVIEW, project="pelican"), "no implementation of pelican.run-review"),
                                (dict(interface=REVIEW, project="java", settings=dict(page_size=0)), "below the minimum"),
                                (dict(interface=REVIEW), "is not bound")):
            with self.subTest(reason), self.assertRaisesRegex(plugins.PluginError, reason):
                catalog.attach(java, **request)
        self.assertEqual(self.loaded, [])
        with self.assertRaisesRegex(plugins.PluginError, "lacks compare"):
            catalog.attach(self.implementations("java.run-review", compare=None), interface=REVIEW, project="java")
        (self.root / "java/review.py").unlink()
        with self.assertRaisesRegex(plugins.PluginError, r"cannot identify the implementation · java/review\.py"):
            catalog.attach(java, interface=REVIEW, project="java")
        (self.root / "java/review.py").symlink_to(self.root / "contracts/review.toml")
        with self.assertRaisesRegex(plugins.PluginError, "symlinks are not followed"):
            catalog.attach(java, interface=REVIEW, project="java")
        bad_files = {"java.run-review": plugins.Implementation(lambda: {}, "java/review.py")}
        with self.assertRaisesRegex(plugins.PluginError, "sequence of file paths"):
            catalog.attach(bad_files, interface=REVIEW, project="java")

    def test_a_replay_keeps_its_provider_and_settings_when_the_catalog_changes(self):
        both = self.implementations("java.run-review", "pelican.run-review")
        saved = json.loads(json.dumps(plugins.load(self.root).attach(both, interface=REVIEW, project="pelican").report))
        self.put(".itl/plugins.toml", CATALOG.replace("page_size = 8", "page_size = 3").replace(
            f'"{REVIEW}" = "pelican.run-review"', f'"{REVIEW}" = "java.run-review"'))
        now = plugins.load(self.root).attach(both, interface=REVIEW, project="pelican")
        self.assertEqual((now.report["id"], now.settings), ("java.run-review", dict(page_size=3)))
        (self.root / ".itl/plugins.toml").write_text("broken")
        again = plugins.replay(self.root, saved, both)
        self.assertEqual((again.report, again.settings, again.gaps), (saved, dict(page_size=8), ()))
        self.assertEqual(again.operations["catalog"](), "pelican.run-review")

    def test_a_replay_names_what_it_cannot_recover_and_refuses_what_was_never_used(self):
        both = self.implementations("java.run-review", "pelican.run-review")
        saved = plugins.load(self.root).attach(both, interface=REVIEW, project="java").report
        self.put("java/review.py", "changed")
        (self.root / "contracts/review.toml").unlink()
        gaps = plugins.replay(self.root, saved, both).gaps
        self.assertEqual(gaps, ("contracts/review.toml can no longer be read",
                                "java/review.py has changed since this selection was recorded"))
        self.assertIn("does not identify the implementation", plugins.replay(self.root, dict(saved, code=[]), both).gaps[-1])
        self.loaded.clear()
        refused = plugins.load(self.root).explain(interface=REVIEW)
        for bad, reason in ((refused, "never used"), (dict(saved, schema="other"), "expected a saved"), ([], "expected a saved"),
                            (dict(saved, settings=None), "incomplete"), (dict(saved, code=123), "incomplete"),
                            (dict(saved, code=[{"path": 1}]), "incomplete"),
                            (dict(saved, id="docs.other"), "no implementation of docs.other")):
            with self.subTest(reason), self.assertRaisesRegex(plugins.PluginError, reason):
                plugins.replay(self.root, bad, both)
        self.assertEqual(self.loaded, [])


class CommandLine(Repository):
    def test_text_and_json_come_from_the_same_answer(self):
        code, out, _ = self.run_cli("explain", "--interface", REVIEW, "--project", "pelican", "--set", "page_size=4", "--json")
        report = json.loads(out)
        self.assertEqual((code, report["settings"]["page_size"]["value"]), (0, 4))
        self.assertEqual(report, plugins.load(self.root).explain(interface=REVIEW, project="pelican", settings=dict(page_size=4)))
        code, out, _ = self.run_cli("explain", "--interface", REVIEW, "--project", "pelican", "--set", "page_size=4")
        self.assertIn("page_size = 4 from invocation, over 8 from project, over 12 from interface", out)
        self.assertEqual(self.run_cli("list")[0], 0)
        self.assertIn("problems 0", self.run_cli("check")[1])

    def test_problems_and_bad_requests_exit_nonzero(self):
        code, out, _ = self.run_cli("explain", "harness.absent", "--json")
        self.assertEqual((code, json.loads(out)["answers"]["registered"]), (1, "no"))
        self.assertEqual(self.run_cli("explain", "java.run-review", "--set", "page_size=2026-01-01")[0], 1)
        code, out, err = self.run_cli("explain", "java.run-review", "--set", "page_size")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("expected NAME=VALUE", err)
        self.put(".itl/plugins.toml", CATALOG.replace("page_size = 8", "page_size = 2026-01-01"))
        self.assertEqual(self.run_cli("check", "--json")[0], 1)
        code, out, _ = self.run_cli("explain", "--interface", REVIEW, "--project", "pelican", "--json")
        self.assertEqual(json.loads(out)["rejected"][0]["value"], "2026-01-01")
        self.put(".itl/plugins.toml", CATALOG.replace("page_size = 8", "page_size = inf"))
        code, out, _ = self.run_cli("explain", "--interface", REVIEW, "--project", "pelican", "--json")
        self.assertEqual((code, json.loads(out)["rejected"][0]["value"]), (1, "inf"))
        self.put(".itl/plugins.toml", CATALOG + '"\\u001b[2J" = 1\n')
        code, out, _ = self.run_cli("check")
        self.assertEqual((code, "\x1b" in out, "no setting ?[2J" in out), (1, False, True))


if __name__ == "__main__":
    unittest.main()
