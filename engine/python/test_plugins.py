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
        self.assertEqual(chosen.settings, dict(page_size=8))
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


class SavedCalls(Repository):
    """Go back to a call. `loaded` counts every provider load, and a refused request must leave it empty."""

    def setUp(self):
        super().setUp()
        self.put("java/review.py", "review")
        self.put("java/helper.py", "helper")
        self.put("java/late.py", "imported by the call")
        self.put("notes.md", "two words")
        self.loaded = []
        self.saved = self.save(self.mine())
        self.loaded.clear()

    def mine(self, name="java.run-review", files=("java/review.py", "java/helper.py"), answer="java", **external):
        def load():
            self.loaded.append(name)
            return dict(catalog=lambda: [answer, (self.root / "notes.md").read_text()], compare=print)
        return {name: plugins.Implementation(load, files, external)}

    def save(self, mine, **request):
        chosen = plugins.load(self.root).attach(mine, interface=REVIEW, **request or dict(project="java"))
        inputs = plugins.digests(self.root, ["notes.md", "absent.md"])
        return json.loads(json.dumps(plugins.record(self.root, chosen, ["catalog"], inputs=inputs, code=["java/late.py", "java/review.py"],
                                                    result=chosen.operations["catalog"]())))

    def refused(self, *kinds, saved=None, mine=None, interface=REVIEW, **request):
        """The reasons, after checking that both requests agree on them and that nothing was loaded."""
        saved, mine = saved or self.saved, mine or self.mine()
        found = plugins.inspect(self.root, saved, mine, interface=interface, **request)
        self.assertEqual((found["exact"], [row["kind"] for row in found["gaps"]]), (False, list(kinds)))
        with self.assertRaises(plugins.Gaps) as caught:
            plugins.replay(self.root, saved, mine, interface=interface, **request)
        self.assertEqual((list(caught.exception.gaps), self.loaded), (found["gaps"], []))
        json.dumps(found, allow_nan=False)
        return str(caught.exception)

    def change(self, value, *path):
        """A copy of the saved call with one value replaced."""
        saved = row = json.loads(json.dumps(self.saved))
        for key in path[:-1]:
            row = row[key]
        row[path[-1]] = value
        return saved

    def test_a_replay_is_the_same_call_whatever_the_catalog_says_now(self):
        (self.root / ".itl/plugins.toml").write_text("broken")
        found = plugins.inspect(self.root, self.saved, self.mine(), interface=REVIEW)
        self.assertEqual((found["exact"], found["gaps"], found["unchecked"], self.loaded), (True, [], [], []))
        again = plugins.replay(self.root, self.saved, self.mine(), interface=REVIEW)
        self.assertEqual((again.report, again.settings, self.loaded),
                         (self.saved["selection"], dict(page_size=12), ["java.run-review"]))
        self.assertEqual(plugins.fingerprint(again.operations["catalog"]()), self.saved["result"])
        self.assertEqual([row["path"] for row in self.saved["code"]], ["java/late.py"])

    def test_changed_code_is_never_loaded(self):
        for name in ("java/review.py", "java/helper.py", "java/late.py"):
            before = (self.root / name).read_text()
            with self.subTest(name):
                self.put(name, "changed")
                self.assertIn(f"{name} has changed", self.refused("code"))
                (self.root / name).unlink()
                self.assertIn(f"{name} can no longer be read", self.refused("code"))
            self.put(name, before)
        self.assertEqual(plugins.inspect(self.root, self.saved, self.mine(), interface=REVIEW)["gaps"], [])

    def test_other_code_behind_the_same_id_is_never_loaded(self):
        self.put("java/other.py", "review")  # the same bytes at a place that nobody vouched for
        why = self.refused("code", "code", mine=self.mine(files=("java/other.py", "java/helper.py")))
        self.assertIn("no longer uses java/review.py", why)
        self.assertIn("uses java/other.py, which was not recorded", why)
        self.refused("code", mine=self.mine(files=("java/review.py", "java/helper.py", "java/other.py")))
        self.assertIn("no implementation of java.run-review", self.refused("provider", mine=self.mine("docs.other")))
        self.assertIn("does not identify the implementation", self.refused("code", saved=self.change([], "selection", "code")))
        # An application that says the wrong files is found out by its answer.
        wrong = plugins.replay(self.root, self.saved, self.mine(answer="other"), interface=REVIEW)
        self.assertNotEqual(plugins.fingerprint(wrong.operations["catalog"]()), self.saved["result"])

    def test_changed_or_missing_inputs_and_a_lone_choice_are_refused(self):
        self.put("absent.md", "")
        self.put("notes.md", "changed")
        self.assertEqual(self.refused("input", "input"), "absent.md is new since this call was recorded\n"
                         "notes.md has changed since this call was recorded")
        (self.root / "absent.md").unlink()
        (self.root / "notes.md").unlink()
        self.assertIn("notes.md can no longer be read", self.refused("input"))
        self.put("notes.md", "two words")
        self.assertIn("without the request and its inputs", self.refused("input", saved=self.saved["selection"]))
        self.assertIn("notes.md has changed", self.refused("input", identify=lambda name: "0" if name == "notes.md" else None))

    def test_another_interface_version_or_contract_is_refused(self):
        self.assertIn(f"is for {REVIEW}, not for {PLAN}", self.refused("interface", interface=PLAN))
        java = (self.root / "java/component.toml").read_text()
        self.put("java/component.toml", java.replace("1.0.0", "1.1.0"))
        self.assertIn("java/component.toml has changed", self.refused("manifest"))
        self.put("java/component.toml", java)
        self.assertIn("does not agree with the manifest", self.refused("manifest", saved=self.change("9.0.0", "selection", "version")))
        self.assertIn("does not agree with the contract",
                      self.refused("contract", saved=self.change(["catalog"], "selection", "operations")))
        planned = plugins.load(self.root).resolve("harness.pi")
        saved = self.change(dict(self.saved["selection"], **{key: planned[key] for key in (
            "interface", "contract", "operations", "settings")}), "selection")
        self.assertIn("does not agree with the manifest", self.refused("manifest", saved=saved, interface=PLAN))
        self.put("contracts/review.toml", REVIEW_CONTRACT.replace("100", "50"))
        self.assertIn("contracts/review.toml has changed", self.refused("contract"))

    def test_an_edited_setting_is_refused(self):
        for value, reason in ((0, "below the minimum"), (True, "not of type integer"), ("2", "not of type integer")):
            with self.subTest(value):
                self.assertIn(reason, self.refused("setting", saved=self.change(value, "selection", "settings", "page_size", "value")))
        self.assertIn("has no recorded value", self.refused("setting", saved=self.change({}, "selection", "settings")))
        extra = dict(self.saved["selection"]["settings"], colour=dict(value=1))
        self.assertIn("is not a setting", self.refused("setting", saved=self.change(extra, "selection", "settings")))

    def test_what_a_provider_needs_is_checked_too(self):
        self.put("contracts/types.toml", contract(TYPES, "added"))
        self.assertIn("contracts/types.toml has changed", self.refused("dependency"))
        self.put("contracts/types.toml", contract(TYPES))
        self.assertIn("does not identify what it requires", self.refused("dependency", saved=self.change([], "selection", "dependencies")))
        self.put("java/component.toml", component("java.run-review", REVIEW, requires=[PLAN]) + "".join(
            f"[[external]]\nname = '{name}'\nfor = ['compare']\noptional = {optional}\non_missing = 'unavailable'\n"
            for name, optional in (("python", "false"), ("jdk", "false"), ("queue", "true"))))
        self.catalog(f'[bindings]\n"{PLAN}" = "harness.pi"\n')
        self.put("pi/plan.py", "plan")
        both = self.mine(jdk="25") | self.mine("harness.pi", ("pi/plan.py",))
        saved = self.save(both)
        self.assertEqual(self.loaded, ["java.run-review"])
        self.loaded.clear()
        self.assertEqual(plugins.inspect(self.root, saved, both, interface=REVIEW),
                         dict(schema="itl-plugin-inspection/v1", id="java.run-review", interface=REVIEW, exact=True, gaps=[],
                              unchecked=["queue"]))
        self.assertIn("jdk was 25 and is now 26", self.refused("dependency", saved=saved, mine=both | self.mine(jdk="26")))
        self.assertIn("is not stated by this application", self.refused("dependency", saved=saved, mine=both | self.mine()))
        self.assertIn("no implementation of harness.pi", self.refused("provider", saved=saved, mine=self.mine(jdk="25")))
        self.put("pi/plan.py", "changed")
        self.assertIn("pi/plan.py has changed", self.refused("code", saved=saved, mine=both))
        self.put("pi/plan.py", "plan")
        self.put("pi/component.toml", component("harness.pi", PLAN, limits=["new"]))
        self.assertIn("pi/component.toml has changed", self.refused("dependency", saved=saved, mine=both))
        saved["selection"]["runtime"]["python"] = "3.1"
        self.assertIn("python was 3.1", self.refused("dependency", "dependency", saved=saved, mine=both))

    # guards: esc-c6bfffbd75dd4e81988c559cc4d7ef89
    def test_an_edited_answer_cannot_hide_what_the_provider_needs(self):
        """The digest of the manifest is right each time. What it says decides, and not what the answer repeats of it."""
        self.put("java/component.toml", component("java.run-review", REVIEW, requires=[PLAN]) + "".join(
            f"[[{kind}]]\n{key} = '{name}'\nfor = ['compare']\n{more}" for kind, key, name, more in (
                ("optional", "interface", TYPES, ""), ("external", "name", "jdk", "optional = false\non_missing = 'unavailable'\n"))))
        self.put("pi/component.toml", component("harness.pi", PLAN, requires=[TYPES]))
        self.catalog(f'[bindings]\n"{PLAN}" = "harness.pi"\n')
        self.put("pi/plan.py", "plan")
        both = self.mine(jdk="25") | self.mine("harness.pi", ("pi/plan.py",))
        self.saved = self.save(both)
        self.loaded.clear()
        self.assertEqual(plugins.inspect(self.root, self.saved, both, interface=REVIEW)["gaps"], [])
        chosen = self.saved["selection"]
        rows, tree = chosen["dependencies"], chosen["requires"]
        self.assertEqual([(row["interface"], row["supplied_by"]) for row in rows], [(PLAN, "harness.pi"), (TYPES, "host"), (TYPES, "host")])

        def without(row, *keys):
            return {key: value for key, value in row.items() if key not in keys}
        bare = [dict(tree[0], requires=[]), tree[1]]
        name = "pelican/component.toml"  # a listed provider of another interface, which requires the same as harness.pi
        other = dict(path=name, sha256=plugins.digests(self.root, [name])[name])
        both |= self.mine("pelican.run-review", ("pi/plan.py",))
        for name, edits in dict(
                nothing=dict(requires=[], dependencies=[]), rows=dict(dependencies=[]), tree=dict(requires=[]),
                nested=dict(dependencies=rows[:1] + rows[2:], requires=[dict(tree[0], requires=[]), tree[1]]),
                more=dict(dependencies=rows + rows[1:2], requires=tree + tree[1:]),
                manifest=dict(dependencies=[without(rows[0], "manifest"), rows[2]], requires=bare),
                contract=dict(dependencies=[without(rows[0], "contract"), *rows[1:]]),
                supplier=dict(dependencies=[dict(without(rows[0], "manifest", "code"), supplied_by=None), rows[2]],
                              requires=[dict(bare[0], supplied_by=None), tree[1]]),
                other=dict(dependencies=[dict(rows[0], supplied_by="pelican.run-review", manifest=other), *rows[1:]],
                           requires=[dict(tree[0], supplied_by="pelican.run-review"), tree[1]])).items():
            with self.subTest(name):
                saved = dict(self.saved, selection=dict(chosen, **edits))
                self.assertIn("does not identify what it requires", self.refused("dependency", saved=saved, mine=both))
        for edits in (dict(external=[]), dict(external=[dict(chosen["external"][0], optional=True)]), dict(limits=["none"]), dict(public=[])):
            with self.subTest(edits):
                self.assertIn("does not agree with the manifest", self.refused(
                    "manifest", saved=dict(self.saved, selection=dict(chosen, **edits)), mine=both))
        # An optional interface may have had no supplier.
        lone = dict(rows[2], supplied_by=None)
        saved = dict(self.saved, selection=dict(chosen, dependencies=[*rows[:2], lone], requires=[tree[0], dict(tree[1], supplied_by=None)]))
        self.assertEqual(plugins.inspect(self.root, saved, both, interface=REVIEW)["gaps"], [])

    # guards: esc-c6bfffbd75dd4e81988c559cc4d7ef89
    def test_the_right_digest_of_the_wrong_file_is_a_gap(self):
        wrong = [dict(path=name, sha256=digest) for name, digest in plugins.digests(self.root, ["notes.md", "pi/component.toml"]).items()]
        for kind in ("manifest", "contract"):
            for pin in wrong:
                with self.subTest(kind, pin=pin["path"]):
                    self.assertIn(f"{pin['path']} doesn't describe", self.refused(kind, saved=self.change(pin, "selection", kind)))

    # guards: esc-c6bfffbd75dd4e81988c559cc4d7ef89
    def test_a_comparison_names_a_changed_file_that_only_the_call_had_loaded(self):
        def names():
            chosen, changed = plugins.compare(plugins.load(self.root), self.saved, self.mine(), project="java")
            return [(row["kind"], row["name"], row["current"]) for row in changed]
        self.assertEqual(names(), [])
        self.put("java/late.py", "changed")
        self.assertEqual(names(), [("code", "java/late.py", plugins.digests(self.root, ["java/late.py"])["java/late.py"])])
        (self.root / "java/late.py").unlink()
        self.assertEqual(names(), [("code", "java/late.py", None)])

    def test_a_provider_that_does_more_than_read_is_never_loaded_again(self):
        self.put("java/component.toml", component("java.run-review", REVIEW, requires=[TYPES], effects=["read-notes", "run-client"]))
        saved = self.save(self.mine())
        self.loaded.clear()
        self.assertIn("declares run-client", self.refused("effect", saved=saved))
        with self.assertRaisesRegex(plugins.Gaps, "declares run-client"):
            plugins.compare(plugins.load(self.root), self.saved, self.mine(), project="java")
        self.assertEqual(self.loaded, [])
        # Leaving the effect out of the saved answer doesn't help.
        saved["selection"]["effects"] = ["read-notes"]
        self.assertIn("does not agree with the manifest", self.refused("manifest", saved=saved))

    # guards: esc-5d6b0e548f094f768a0948c019df1dcd
    def test_the_same_bytes_at_a_new_place_are_still_the_same(self):
        moved = {name: f"moved/{name}" for name in ("java/review.py", "java/helper.py", "java/late.py", "java/component.toml",
                                                    "contracts/review.toml", "contracts/types.toml", "notes.md")}
        for old, new in moved.items():
            self.put(new, (self.root / old).read_text())
            (self.root / old).unlink()
        there = self.mine(files=("moved/java/review.py", "moved/java/helper.py"))
        self.assertEqual(plugins.inspect(self.root, self.saved, there, interface=REVIEW, moved=moved)["gaps"], [])
        catalog = (self.root / ".itl/plugins.toml").read_text()
        for old, new in moved.items():
            catalog = catalog.replace(f'"{old}"', f'"{new}"')
        self.put(".itl/plugins.toml", catalog)
        request = dict(project="java", identify=lambda name: self.saved["inputs"][name])
        _, changed = plugins.compare(plugins.load(self.root), self.saved, there, moved=moved, **request)
        self.assertEqual(changed, [])
        _, changed = plugins.compare(plugins.load(self.root), self.saved, there, **request)
        self.assertEqual({row["kind"] for row in changed}, {"manifest", "contract", "code", "dependency"})
        self.put("notes.md", "two words")  # this stand-in reads its old place
        again = plugins.replay(self.root, self.saved, there, interface=REVIEW, moved=moved)
        self.assertEqual(plugins.fingerprint(again.operations["catalog"]()), self.saved["result"])
        self.loaded.clear()
        self.put("moved/java/helper.py", "changed")
        self.assertIn("java/helper.py has changed", self.refused("code", mine=there, moved=moved))
        self.put("moved/java/late.py", "also changed")
        _, changed = plugins.compare(plugins.load(self.root), self.saved, there, moved=moved, **request)
        self.assertEqual([row["name"] for row in changed], ["moved/java/helper.py", "moved/java/late.py"])
        for row in changed:
            self.assertTrue(row["recorded"] and row["current"])
            self.assertNotEqual(row["recorded"], row["current"])

    def test_a_comparison_names_every_changed_identity_and_needs_the_same_inputs(self):
        self.put("pelican/review.py", "other")
        both = self.mine() | self.mine("pelican.run-review", ("pelican/review.py",), "pelican")
        chosen, changed = plugins.compare(plugins.load(self.root), self.saved, both, project="pelican")
        self.assertEqual((chosen.report["id"], self.loaded), ("pelican.run-review", ["pelican.run-review"]))
        self.assertEqual([(row["kind"], row["name"]) for row in changed],
                         [("provider", "id"), ("manifest", "java/component.toml"), ("setting", "page_size"), ("code", "java/review.py"),
                          ("code", "java/helper.py"), ("manifest", "pelican/component.toml"), ("code", "pelican/review.py")])
        self.assertEqual((changed[2]["recorded"], changed[2]["current"]), (12, 8))
        self.assertNotEqual(plugins.fingerprint(chosen.operations["catalog"]()), self.saved["result"])
        self.assertEqual(plugins.compare(plugins.load(self.root), self.saved, both, project="java")[1], [])
        self.loaded.clear()
        self.put("notes.md", "changed")
        for saved, reason in ((self.saved, "notes.md has changed"), (self.saved["selection"], "only the choice was saved")):
            with self.assertRaisesRegex(plugins.Gaps, reason):
                plugins.compare(plugins.load(self.root), saved, both, project="pelican")
        self.assertEqual(self.loaded, [])

    def test_a_damaged_or_unused_answer_is_an_error_and_not_a_gap(self):
        unused = plugins.load(self.root).explain(interface=REVIEW)
        chosen = self.saved["selection"]
        for bad, reason in ((unused, "never used"), (dict(chosen, schema="other"), "expected a saved"), ([], "expected a saved"),
                            (dict(chosen, settings=None), "incomplete"), (dict(chosen, code=123), "incomplete"),
                            (dict(chosen, code=[{"path": 1}]), "incomplete"), (dict(chosen, dependencies=[1]), "incomplete"),
                            (dict(chosen, external=[{}]), "incomplete"), (dict(chosen, runtime=[1]), "incomplete"),
                            (dict(chosen, interface=None), "incomplete"), (dict(chosen, requires=[dict(requires=1)]), "incomplete"),
                            (dict(self.saved, inputs=[]), "call is incomplete"),
                            (dict(self.saved, inputs={"a": 1}), "call is incomplete"), (dict(self.saved, result=None), "call is incomplete"),
                            (dict(self.saved, code=[{}]), "call is incomplete"), (dict(self.saved, selection=None), "expected a saved")):
            with self.subTest(reason, bad=str(bad)[:60]), self.assertRaisesRegex(plugins.PluginError, reason) as caught:
                plugins.replay(self.root, bad, self.mine(), interface=REVIEW)
            self.assertNotIsInstance(caught.exception, plugins.Gaps)
        self.assertEqual(self.loaded, [])

    def test_the_imported_files_of_the_repository_are_found(self):
        here = Path(plugins.__file__).resolve().parent
        self.assertIn("itl_plugins.py", plugins.loaded(here))
        self.assertEqual(plugins.loaded(self.root), [])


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
