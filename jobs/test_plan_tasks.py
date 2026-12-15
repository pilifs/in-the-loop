#!/usr/bin/env python3
"""A setup accounts for every task its plan names (jobs/setup.py: plan_tasks, plan_coverage, expand, map, staged).

  python3 jobs/test_plan_tasks.py

In process, on a made-up request, plan and receipts. Three of twelve setups of one wave served the plan's
`caller-runtime` as the template's `landed-tests`, said so in prose and landed as complete, and the proof stage then
refused them (VF-108, 2026-12-04). Here: `expand` writes each task the plan names as a task of its own; `map` records
which task serves a name the setup did not prepare; the coverage holds a mapped task to what the plan's role needs,
read from its receipt; and the record says a setup incomplete, with both names, while a named task is neither ready
nor mapped.

Since 2026-12-06 a setup also takes what its plan pins of a role's runtime (Reactor Core #3707's plan pinned its
caller to JDK 21 and its setup built on JDK 8), and a request that a later assessment of the same comparison reuses
is read for that assessment (Jackson Core #1825's third assessment could not load the request from its own view).
"""
import argparse
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ["VERIFY_MACHINE_CONFIG"] = ""
os.environ.setdefault("ITL_ORIGINALS_OFF", "1")
import setup  # noqa: E402

PARENT, FIX = "a" * 40, "b" * 40
URL = "https://github.com/made-up/library/pull/7"
CASE = f"verification/projects/made-up/library/7/{PARENT}-{FIX}"
KEYS = {"landed-tests": "1" * 64, "caller-runtime": "2" * 64, "package-compatibility": "3" * 64}


def receipt(key, level, *, tests=0, inventories=True, runtime=False):
    """A readiness receipt as a resolution writes one: ready, its last offline round passed, on a named bundle."""
    outputs = [{"path": f"artifacts-{side}.json", "sha256": "0" * 64, "archives": [{"name": "library.jar", "sha256": side[0] * 64}],
                **({"runtime": {".": {"own": ["library.jar"], "entries": []}}} if runtime else {})} for side in ("fix", "parent")] if inventories else []
    return {"key": key, "state": "ready", "level": level, "rounds": [{"result": "passed"}], "bundle": {"digest": "d" * 64},
            "offline": {"outputs": outputs, **({"evidence": {"executed": tests}} if tests else {})}}


def plan(observation="caller-runtime", module=None, **environments):
    """A made-up plan. MODULE: the route names a module, so the proof job takes the caller's class path from the
    task's receipt, and a task that serves the observation under another name has to keep the runtime closure."""
    return {"schema": "project-review-plan/v1", "url": URL, "revisions": {"parent": PARENT, "fix": FIX},
            "route": {"kind": "public-comparison", "asset": CASE + "/public", "setupTask": observation, **({"module": module, "provider": "library.jar"} if module else {})},
            "environments": {"observation": {"task": observation, "match": "compatible", "version": "21"}, **environments},
            "claims": [{"id": "q1", "role": "intent", "statement": "s", "domain": "d", "basis": "b"}]}


class Coverage(unittest.TestCase):
    def cover(self, plan_, ready, receipts, serves=(), asked=("landed-tests",), held=frozenset(), reasons=None, copies=frozenset()):
        return setup.plan_coverage(plan_, {name: {"key": KEYS[name], "level": receipts[KEYS[name]]["level"]} for name in ready}, list(asked), list(serves),
                                   receipts.get, held, reasons, copies)

    def test_every_task_a_plan_names_is_read_with_the_roles_that_name_it(self):
        named = setup.plan_tasks(plan(compile={"task": "package-compatibility", "match": "compatible", "version": "21"},
                                      checker={"task": "elsewhere", "setup": {"request": "another/request.json"}}))
        self.assertEqual(named, {"caller-runtime": ["route", "observation"], "package-compatibility": ["compile"]})

    def test_a_task_of_the_plans_own_name_is_ready_and_one_nothing_serves_is_missing_with_both_names(self):
        receipts = {KEYS["landed-tests"]: receipt(KEYS["landed-tests"], "tests-run", tests=40, runtime=True),
                    KEYS["caller-runtime"]: receipt(KEYS["caller-runtime"], "builds", runtime=True)}
        own = self.cover(plan(), ["landed-tests", "caller-runtime"], receipts)
        self.assertEqual([(r["planTask"], r["state"]) for r in own], [("caller-runtime", "ready")])
        self.assertEqual(setup.incomplete(own), [])
        # What Spring #37234's setup landed with: the template's task ready, and nothing under the plan's name.
        left = self.cover(plan(), ["landed-tests"], receipts)
        self.assertEqual([(r["planTask"], r["state"]) for r in left], [("caller-runtime", "missing")])
        self.assertEqual(setup.incomplete(left), left)
        self.assertIn("`caller-runtime`", left[0]["why"])
        self.assertIn("`landed-tests` at `tests-run`", left[0]["why"])
        self.assertIn("setup.py map", left[0]["why"])

    def test_a_mapping_counts_only_where_the_mapped_tasks_receipt_meets_the_role(self):
        mapping = [{"planTask": "caller-runtime", "task": "landed-tests", "by": "a setup run", "why": "the same step with the runtime closure"}]
        good = {KEYS["landed-tests"]: receipt(KEYS["landed-tests"], "tests-run", tests=40, runtime=True)}
        row, = self.cover(plan(), ["landed-tests"], good, mapping)
        self.assertEqual((row["state"], row["task"], row["key"]), ("mapped", "landed-tests", KEYS["landed-tests"]))
        # The setup's word is not enough: where the route names a module, the proof job takes the caller's class path
        # from the task's receipt, and this one keeps no runtime closure.
        bare = {KEYS["landed-tests"]: receipt(KEYS["landed-tests"], "tests-run", tests=40)}
        row, = self.cover(plan(module="library"), ["landed-tests"], bare, mapping)
        self.assertEqual(row["state"], "insufficient")
        self.assertRegex(row["why"], r"`caller-runtime` is mapped to `landed-tests`.*route: its receipt keeps no runtime closure")
        # A library with one archive a side runs without a closure: the same mapping is not refused for the lack of one.
        self.assertEqual(self.cover(plan(), ["landed-tests"], bare, mapping)[0]["state"], "mapped")
        # A role that runs tests is not met by a build: the level is read from the receipt.
        tests = plan(**{"upstream-test": {"task": "upstream", "match": "compatible", "version": "21"}})
        rows = self.cover(tests, ["caller-runtime"], {KEYS["caller-runtime"]: receipt(KEYS["caller-runtime"], "builds", runtime=True)},
                          [{"planTask": "upstream", "task": "caller-runtime", "by": "x", "why": "y"}], asked=("caller-runtime",))
        short = next(r for r in rows if r["planTask"] == "upstream")
        self.assertEqual(short["state"], "insufficient")
        self.assertIn("is at the level `builds`, and the role needs `tests-run`", short["why"])
        # Mapped to a task that is not ready at all.
        row, = self.cover(plan(), [], {}, mapping)
        self.assertEqual(row["state"], "insufficient")
        self.assertIn("which is not ready in this setup", row["why"])

    def test_a_task_every_claim_needs_that_is_asked_for_and_not_ready_stops_the_landing_and_one_some_claims_do_without_does_not(self):
        # `expand` writes every name of the plan into the request, so a task whose job failed is asked for and not
        # ready, not missing. When it is the route's or the observation's, the gate would admit no claim: the setup
        # that landed as complete with it was VF-108 again, under another word.
        ready = {KEYS["landed-tests"]: receipt(KEYS["landed-tests"], "tests-run", tests=1)}
        row, = self.cover(plan(), ["landed-tests"], ready, asked=("landed-tests", "caller-runtime"),
                          reasons={"caller-runtime": "withheld at the offline stage, failed: the build needs a plugin the bundle lacks"})
        self.assertEqual((row["state"], row["blocksEveryClaim"]), ("withheld", True))
        self.assertEqual(setup.incomplete([row]), [row])
        self.assertRegex(row["why"], r"the plan's task `caller-runtime` \(`route`, `observation`\) is asked for and not ready \(withheld at the offline stage, "
                                     r"failed: the build needs a plugin the bundle lacks\): the proof stage admits no claim of the plan without it")
        # A role only some claims need keeps the exemption: the setup lands, and the gate withholds what needs it.
        some = plan("landed-tests", compile={"task": "package-compatibility", "match": "compatible", "version": "21"})
        some["claims"] = [{"id": "q1", "requiresRoles": ["observation"]}, {"id": "q2", "requiresRoles": ["observation", "compile"]}]
        rows = self.cover(some, ["landed-tests"], ready, asked=("landed-tests", "package-compatibility"))
        self.assertEqual([(r["planTask"], r["state"], r.get("blocksEveryClaim")) for r in rows], [("landed-tests", "ready", None), ("package-compatibility", "withheld", None)])
        self.assertEqual(setup.incomplete(rows), [])
        # The same role, required by every claim (a claim that names none requires every environment), stops it.
        some["claims"] = [{"id": "q1"}, {"id": "q2", "requiresRoles": ["observation", "compile"]}]
        self.assertEqual([r["planTask"] for r in setup.incomplete(self.cover(some, ["landed-tests"], ready, asked=("landed-tests", "package-compatibility")))],
                         ["package-compatibility"])
        self.assertEqual(setup.needed_by_every_claim(some), {"route", "observation", "compile"})
        # A claim whose control is blocked is blocked with it at the gate: what the control needs, every claim that
        # names it needs. Two questions that ask for the observation alone, and a control that needs the upstream test.
        through = {"route": {"kind": "public-comparison"}, "environments": {"observation": {}, "upstream-test": {}},
                   "claims": [{"id": "control", "requiresRoles": ["upstream-test"]},
                              {"id": "q1", "control": "control", "requiresRoles": ["observation"]},
                              {"id": "q2", "control": "control", "requiresRoles": ["observation"]}]}
        self.assertEqual(setup.needed_by_every_claim(through), {"route", "observation", "upstream-test"})
        through["claims"].append({"id": "q3", "requiresRoles": ["observation"]})   # one claim does without the control
        self.assertEqual(setup.needed_by_every_claim(through), {"route", "observation"})

    def test_a_task_under_the_plans_own_name_is_held_to_the_role_by_its_receipt_and_expands_copy_as_a_mapping_is(self):
        # The plan names `upstream` for the role that runs the upstream tests. The template found no test, so
        # `expand` wrote the name at the level builds. It is ready, and it runs no test: until the review of
        # 2026-12-04 that was `ready`, and nothing ever noticed.
        tests = plan(**{"upstream-test": {"task": "package-compatibility", "match": "compatible", "version": "21"}})
        tests["claims"] = [{"id": "q1", "requiresRoles": ["observation"]}, {"id": "q2", "requiresRoles": ["upstream-test"]}]
        receipts = {KEYS["caller-runtime"]: receipt(KEYS["caller-runtime"], "builds"), KEYS["package-compatibility"]: receipt(KEYS["package-compatibility"], "builds")}
        rows = {r["planTask"]: r for r in self.cover(tests, ["caller-runtime", "package-compatibility"], receipts)}
        self.assertEqual((rows["caller-runtime"]["state"], rows["package-compatibility"]["state"]), ("ready", "withheld"))
        self.assertIn("is ready and does not meet the plan's role upstream-test: its receipt is at the level `builds`, and the role needs `tests-run`",
                      rows["package-compatibility"]["why"])
        self.assertEqual(setup.incomplete(list(rows.values())), [], "a role one claim does without: the setup lands, the gate withholds q2")
        # At tests-run with no test executed it is still short; with one it is ready.
        receipts[KEYS["package-compatibility"]] = receipt(KEYS["package-compatibility"], "tests-run")
        self.assertIn("shows no test that executed", self.cover(tests, ["caller-runtime", "package-compatibility"], receipts)[1]["why"])
        receipts[KEYS["package-compatibility"]] = receipt(KEYS["package-compatibility"], "tests-run", tests=3)
        self.assertEqual(self.cover(tests, ["caller-runtime", "package-compatibility"], receipts)[1]["state"], "ready")
        # The route names a module. A task written for the plan under its own name is not asked for the closure (its
        # caller may list its class path, and recorded cases do); the copy `expand` writes is, as a mapping would be.
        module = plan(module="library")
        bare = {KEYS["caller-runtime"]: receipt(KEYS["caller-runtime"], "builds")}
        self.assertEqual(self.cover(module, ["caller-runtime"], bare)[0]["state"], "ready")
        row, = self.cover(module, ["caller-runtime"], bare, copies={"caller-runtime"})
        self.assertEqual((row["state"], row["blocksEveryClaim"]), ("withheld", True))
        self.assertIn("does not meet the plan's role route: its receipt keeps no runtime closure", row["why"])
        self.assertEqual(setup.incomplete([row]), [row])
        full = {KEYS["caller-runtime"]: receipt(KEYS["caller-runtime"], "builds", runtime=True)}
        self.assertEqual(self.cover(module, ["caller-runtime"], full, copies={"caller-runtime"})[0]["state"], "ready")
        self.assertEqual(setup.copies_of({"tasks": [{"name": "caller-runtime", "describes": {"fromPlan": {"task": "caller-runtime"}}}, {"name": "landed-tests"}]}),
                         {"caller-runtime"})

    def test_a_ready_task_with_no_record_of_what_it_built_lacks_an_artifact_the_plan_needs(self):
        row, = self.cover(plan(), ["caller-runtime"], {KEYS["caller-runtime"]: receipt(KEYS["caller-runtime"], "builds", inventories=False)})
        self.assertEqual(row["state"], "insufficient")
        self.assertIn("records no inventory of what was built at the fix and the parent", row["why"])
        self.assertIn("lacks an artifact the plan needs", row["why"])

    def test_a_name_the_plan_was_revised_to_is_held_to_the_role_as_a_mapping_is(self):
        revised = plan("landed-tests", module="library")
        bare = {KEYS["landed-tests"]: receipt(KEYS["landed-tests"], "tests-run", tests=40)}
        self.assertEqual(self.cover(revised, ["landed-tests"], bare)[0]["state"], "ready")
        row, = self.cover(revised, ["landed-tests"], bare, held={"landed-tests"})
        self.assertEqual(row["state"], "insufficient")
        self.assertIn("was revised to name the task `landed-tests`", row["why"])
        full = {KEYS["landed-tests"]: receipt(KEYS["landed-tests"], "tests-run", tests=40, runtime=True)}
        self.assertEqual(self.cover(revised, ["landed-tests"], full, held={"landed-tests"})[0]["state"], "ready")


class MadeUp(unittest.TestCase):
    """A made-up request, its case's comparison and plan, and the commands run on them."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="plan-tasks-test-"))
        self.addCleanup(shutil.rmtree, self.root, True)
        for patch in (unittest.mock.patch.object(setup, "ROOT", self.root), unittest.mock.patch.dict(setup.REUSED, clear=True),
                      unittest.mock.patch.dict(os.environ)):
            patch.start()
            self.addCleanup(patch.stop)
        for name in ("ITL_SETUP_COMPARISON", "ITL_SETUP_ROUTING_INDEX"):
            os.environ.pop(name, None)
        case = self.root / CASE
        case.mkdir(parents=True)
        (case / "comparison.json").write_text(json.dumps({"schema": "project-pr-comparison/v1", "url": URL, "before": PARENT, "after": FIX}))
        self.write_plan(plan())
        self.request = self.root / "verification/setups/made-up/request.json"
        self.request.parent.mkdir(parents=True)
        self.template = {"name": "landed-tests", "level": "tests-run", "independent": True, "title": "pr-7: the task template",
                         "steps": [{"name": side, "run": f"python3 jobs/case_task.py SPEC {side} \"$ITL_READINESS_OUT\""} for side in ("fix", "parent")],
                         "tests": {"reports": ["reports/**/TEST-*.xml"], "min": 1},
                         "outputs": [{"path": "artifacts-fix.json", "archives": True}, {"path": "artifacts-parent.json", "archives": True}],
                         "describes": {"template": "jobs/case_task.py", "profile": {"repository": "made-up/library", "settings": []}},
                         "consumer": {"steps": [{"name": "fix", "run": "true"}]}}
        self.write({"schema": setup.REQUEST, "batch": "made-up", "created": "2026-12-04T00:00:00+00:00", "title": "made up", "askedBy": "a test",
                    "sources": [{"name": "library", "mirror": "~/made-up/library.git", "url": "https://github.com/made-up/library.git"}],
                    "cases": [{"case": "pr-7", "source": "library", "pullRequest": URL, "comparison": CASE + "/comparison.json",
                               "revisions": {"parent": PARENT, "fix": FIX}, "template": {"task": "landed-tests", "runtime": True}, "tasks": []}]})

    def write_plan(self, document):
        (self.root / CASE / "plan.json").write_text(json.dumps(document, indent=2) + "\n")

    def write(self, document):
        self.request.write_text(json.dumps(document, indent=1) + "\n")

    def case(self):
        return json.loads(self.request.read_text())["cases"][0]

    def run_command(self, func, **args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), unittest.mock.patch.object(setup, "edit_request", lambda a, edit: edit(a)):
            code = func(argparse.Namespace(request=str(self.request), **args))
        return code, out.getvalue(), err.getvalue()

    def expand(self):
        made = {"tools": [], "spec": {"schema": "itl-case-task/v1"}, "specPath": "verification/setups/made-up/cases/pr-7.json",
                "task": json.loads(json.dumps(self.template)), "tasks": [], "specs": {}, "case": {}}
        with unittest.mock.patch.object(setup.template, "expanded", lambda *a, **k: made):
            code, out, _ = self.run_command(setup.cmd_expand)
        self.assertEqual(code, 0)
        return json.loads(out)

    def record(self, receipts, lock=(), holds=()):
        """The record of the request as it stands, with its tasks' resolutions stood in by RECEIPTS. LOCK: the entries
        of its input lock; HOLDS: those each task's operation names."""
        request = setup.load(self.request)
        items = [{"case": "pr-7", "task": t["name"], "row": f"pr-7-{t['name']}", "level": t["level"], "key": KEYS[t["name"]], "spec": t,
                  "operation": {"lock": {"entries": list(holds)}, "describes": {}}} for t in request["cases"][0]["tasks"]]
        with unittest.mock.patch.object(setup, "planned", lambda *a: items), unittest.mock.patch.object(setup, "receipt_of", lambda key, entry, view: receipts.get(key)), \
                unittest.mock.patch.object(setup, "batch_rows", lambda *a: {}), unittest.mock.patch.object(setup, "waiting_tasks", lambda *a: []), \
                unittest.mock.patch.object(setup, "unprofiled", lambda *a: []):
            return setup.record(request, "verification/setups/made-up/request.json", {"state": "pinned", "entries": list(lock)}, {}, [])


class ARequest(MadeUp):
    """`expand`, `map`, `staged` and `record` on a made-up request, with the template's own expansion stood in."""

    def test_expand_writes_each_task_the_plan_names_as_a_task_of_its_own(self):
        self.write_plan(plan(compile={"task": "package-compatibility", "match": "compatible", "version": "21"},
                             **{"upstream-test": {"task": "landed-tests", "match": "compatible", "version": "21"}}))
        said = self.expand()
        tasks = {t["name"]: t for t in self.case()["tasks"]}
        self.assertEqual(list(tasks), ["landed-tests", "caller-runtime", "package-compatibility"])
        copy = tasks["caller-runtime"]
        # The template's step on the same spec, at the level the plan's roles need, with a receipt of its own.
        self.assertEqual((copy["level"], copy["steps"], copy["outputs"]), ("builds", self.template["steps"], self.template["outputs"]))
        self.assertNotIn("tests", copy)
        self.assertNotIn("consumer", copy)
        self.assertEqual(copy["describes"]["fromPlan"]["roles"], ["route", "observation"])
        self.assertEqual(said["planTasks"]["written"], [{"case": "pr-7", "task": "caller-runtime", "roles": ["route", "observation"], "level": "builds"},
                                                        {"case": "pr-7", "task": "package-compatibility", "roles": ["compile"], "level": "builds"}])
        self.assertEqual(setup.problems(json.loads(self.request.read_text())), [])
        # Written again, nothing changes; a task the case wrote itself under the plan's name is left as it wrote it,
        # what the case said of its tasks' routing stays, and a name the setup mapped gets no task.
        self.assertFalse(self.expand()["changed"])
        document = json.loads(self.request.read_text())
        own = {"name": "package-compatibility", "level": "builds", "steps": [{"name": "fix", "run": "python3 own.py"}], "routingSubject": "subject-1"}
        document["cases"][0]["tasks"] = [{**t, "routingSubject": "subject-2"} if t["name"] != "package-compatibility" else own for t in document["cases"][0]["tasks"]
                                         if t["name"] != "caller-runtime"]
        document["cases"][0]["serves"] = [{"planTask": "caller-runtime", "task": "landed-tests", "by": "a setup run", "why": "the same step"}]
        self.write(document)
        said = self.expand()
        tasks = {t["name"]: t for t in self.case()["tasks"]}
        self.assertEqual(list(tasks), ["landed-tests", "package-compatibility"])
        self.assertEqual(tasks["package-compatibility"], own)
        self.assertEqual(tasks["landed-tests"]["routingSubject"], "subject-2")
        self.assertEqual(said["planTasks"]["kept"], [{"case": "pr-7", "task": "package-compatibility", "roles": ["compile"], "as": "the case's own task of that name"}])

    def test_a_pinned_template_serves_duplicate_plan_tasks_once(self):
        self.template["describes"]["templateSha256"] = "a"*64
        self.write_plan(plan())
        self.expand()
        self.assertEqual([t["name"] for t in self.case()["tasks"]],["landed-tests"])
        mapped, = self.case()["serves"]
        self.assertEqual((mapped["planTask"],mapped["task"]),("caller-runtime","landed-tests"))
        self.assertIsNone(setup.mapping_unrecorded(self.request.parent,"pr-7",mapped))
        self.assertFalse(self.expand()["changed"])

    def test_a_case_with_tasks_of_its_own_is_told_which_of_the_plans_tasks_it_lacks(self):
        document = json.loads(self.request.read_text())
        document["cases"][0].pop("template")
        document["cases"][0]["tasks"] = [{"name": "scope-and-package", "level": "builds", "steps": [{"name": "fix", "run": "python3 own.py"}]}]
        self.write(document)
        code, out, _ = self.run_command(setup.cmd_expand)
        self.assertEqual(json.loads(out)["planTasks"]["notWritten"], [{"case": "pr-7", "task": "caller-runtime", "roles": ["route", "observation"]}])

    def test_map_records_which_task_serves_a_name_of_the_plan_and_staged_where_a_task_keeps_its_archives(self):
        self.expand()
        self.assertRaisesRegex(setup.Problem, "names no task 'no-such-task': it names caller-runtime", setup._map,
                               argparse.Namespace(request=str(self.request), case="pr-7", plan_task="no-such-task", task="landed-tests", by="b", why="w"))
        self.assertRaisesRegex(setup.Problem, "--task names another task of case pr-7", setup._map,
                               argparse.Namespace(request=str(self.request), case="pr-7", plan_task="caller-runtime", task="nothing", by="b", why="w"))
        code, out, _ = self.run_command(setup.cmd_map, case="pr-7", plan_task="caller-runtime", task="landed-tests", by="a setup run", why="the same step, with the runtime closure")
        self.assertEqual(code, 0)
        mapping, = self.case()["serves"]
        self.assertEqual({k: mapping[k] for k in ("planTask", "task", "by", "why")},
                         {"planTask": "caller-runtime", "task": "landed-tests", "by": "a setup run", "why": "the same step, with the runtime closure"})
        # The mapping's own record: kept under its digest, named by the request's entry, with who, why and when.
        kept, = (self.request.parent / "task-mappings").glob("*.json")
        event = json.loads(kept.read_text())
        self.assertEqual((event["schema"], event["roles"], event["previous"], event["at"], kept.stem), (setup.MAPPING, ["route", "observation"], None, mapping["at"], mapping["event"]))
        self.assertIsNone(setup.mapping_unrecorded(self.request.parent, "pr-7", mapping))
        self.assertTrue(json.loads(self.run_command(setup.cmd_map, case="pr-7", plan_task="caller-runtime", task="landed-tests", by="a setup run",
                                                    why="the same step, with the runtime closure")[1])["already"])
        # A `serves` entry nobody recorded (typed into the request, or into a handoff) is no mapping, and neither is
        # one that says something its record does not.
        typed = {k: mapping[k] for k in ("planTask", "task", "by", "why")}
        self.assertIn("names no record of its own", setup.mapping_unrecorded(self.request.parent, "pr-7", typed))
        self.assertIn("names a record that is not there", setup.mapping_unrecorded(self.request.parent, "pr-7", {**typed, "event": "0" * 64}))
        self.assertIn("differs from its record", setup.mapping_unrecorded(self.request.parent, "pr-7", {**mapping, "why": "another reason"}))
        self.assertIn("differs from its record", setup.mapping_unrecorded(self.request.parent, "another-case", mapping))
        code, out, _ = self.run_command(setup.cmd_staged, case="pr-7", task="landed-tests", at="main/")
        self.assertEqual((code, json.loads(out)["staged"]), (0, "main"))
        self.assertEqual(next(t for t in self.case()["tasks"] if t["name"] == "landed-tests")["staged"], "main")
        self.assertEqual(setup.problems(json.loads(self.request.read_text())), [])
        bad = json.loads(self.request.read_text())
        bad["cases"][0]["tasks"][0]["staged"] = "../elsewhere"
        bad["cases"][0]["serves"] = [{"planTask": "caller-runtime", "task": "gone", "by": "b", "why": "w"}]
        self.assertEqual(len([line for line in setup.problems(bad) if "`staged`" in line or "`serves`" in line]), 2)
        # A mapping that is refused leaves no record of itself behind: the request is checked before anything is kept.
        before = sorted(p.name for p in (self.request.parent / "task-mappings").glob("*.json"))
        self.assertRaisesRegex(setup.Problem, "with that mapping the request is not one", setup._map,
                               argparse.Namespace(request=str(self.request), case="pr-7", plan_task="caller-runtime", task="landed-tests", by=" ", why="said by nobody"))
        self.assertEqual(sorted(p.name for p in (self.request.parent / "task-mappings").glob("*.json")), before)

    def test_the_record_says_a_setup_incomplete_until_the_plans_task_is_ready_or_mapped(self):
        document = json.loads(self.request.read_text())
        document["cases"][0]["tasks"] = [{k: v for k, v in self.template.items() if k != "consumer"}]
        self.write(document)
        receipts = {KEYS["landed-tests"]: receipt(KEYS["landed-tests"], "tests-run", tests=40, runtime=True)}
        written = self.record(receipts)
        self.assertFalse(written["plan"]["complete"])
        stop = next(row for row in written["withheld"] if row.get("stage") == "plan")
        self.assertEqual((stop["task"], stop["outcome"]), ("caller-runtime", "not-prepared"))
        self.assertIn("`caller-runtime`", stop["why"])
        self.assertIn("`landed-tests`", stop["why"])
        self.assertIn("caller-runtime: withheld at the plan stage (not-prepared)", setup.render(written))
        self.run_command(setup.cmd_map, case="pr-7", plan_task="caller-runtime", task="landed-tests", by="a setup run", why="the same step")
        self.run_command(setup.cmd_staged, case="pr-7", task="landed-tests", at="main")
        written = self.record(receipts)
        self.assertTrue(written["plan"]["complete"])
        self.assertEqual([(r["planTask"], r["state"], r["task"]) for r in written["plan"]["tasks"]], [("caller-runtime", "mapped", "landed-tests")])
        self.assertEqual(written["ready"][0]["staged"], "main")
        self.assertTrue(any("the plan's task `caller-runtime` (route, observation) is served by `landed-tests`" in line for line in written["rely"]["may"]))
        self.assertEqual([row for row in written["withheld"] if row.get("stage") == "plan"], [])
        # The same mapping typed into the request, with no record of its own, serves nothing.
        recorded = json.loads(self.request.read_text())
        typed = json.loads(json.dumps(recorded))
        typed["cases"][0]["serves"] = [{k: v for k, v in typed["cases"][0]["serves"][0].items() if k != "event"}]
        self.write(typed)
        written = self.record(receipts)
        self.assertFalse(written["plan"]["complete"])
        self.assertEqual(sorted(row["outcome"] for row in written["withheld"] if row.get("stage") == "plan"), ["not-prepared", "unrecorded-mapping"])
        self.write(recorded)
        # A setup that has no plan to answer to is recorded as before.
        (self.root / CASE / "plan.json").unlink()
        self.assertNotIn("plan", self.record(receipts))

    def test_the_record_command_fails_while_the_setup_is_incomplete_and_still_writes_the_record(self):
        document = json.loads(self.request.read_text())
        document["cases"][0]["tasks"] = [{k: v for k, v in self.template.items() if k != "consumer"}]
        self.write(document)
        (self.request.parent / "input-lock.json").write_text("{}")
        receipts = {KEYS["landed-tests"]: receipt(KEYS["landed-tests"], "tests-run", tests=40, runtime=True)}
        incomplete = self.record(receipts)
        with unittest.mock.patch.object(setup, "queue_view", lambda: {}), unittest.mock.patch.object(setup, "read_lock", lambda *a: {"state": "pinned", "entries": []}), \
                unittest.mock.patch.object(setup, "record", lambda *a: incomplete):
            code, out, err = self.run_command(setup.cmd_record, into=None)
        self.assertEqual(code, 1)
        self.assertRegex(err, r"ERROR pr-7: the setup is not complete: the plan names the task `caller-runtime`")
        self.assertFalse(json.loads(out)["plan"]["complete"])
        self.assertTrue((self.request.parent / "setup-record.json").is_file())


def jdk(ident, version, runtime=None, vendor="Eclipse Adoptium"):
    """A JDK as an input lock pins one: its tree's digest and what its `release` file states."""
    return {"id": f"tool:{ident}", "kind": "jdk", "path": f"~/jdks/{ident}", "tree": {"sha256": ident[-1] * 64},
            "release": {"JAVA_VERSION": version, "IMPLEMENTOR": vendor, **({"JAVA_RUNTIME_VERSION": runtime} if runtime else {})}}


EIGHT, TWENTY_ONE = jdk("jdk-1.8.0_512", "1.8.0_512"), jdk("jdk-21.0.13-9-LTS", "21.0.13", "21.0.13+9-LTS")
PINNED = {"task": "caller-runtime", "match": "exact", "version": "21.0.13+9-LTS", "vendor": "Eclipse Adoptium"}


class AJudgmentKeptBeforeTheListWasWritten(MadeUp):
    def test_a_judgment_whose_event_is_on_file_is_recorded_from_it(self):
        # `judge` keeps the call as an event of its own, then writes the list. Interrupted between the two, the next
        # `judge` of the same call read the event with the request's loader and refused it as "not a setup request".
        call = dict(by="a test", what="the build's own verification is off", why="its plugin is not published", case="pr-7", rely="may-not", supersedes=None)
        code, out, _ = self.run_command(setup.cmd_judge, **call)
        first = json.loads(out)["recorded"]
        self.assertEqual(code, 0)
        (self.request.parent / "judgments.json").unlink()                # as if the list had never been written
        code, out, _ = self.run_command(setup.cmd_judge, **call)
        self.assertEqual((code, json.loads(out)["recorded"]), (0, first), "the call as its event holds it, with the time it was first made")
        self.assertEqual(json.loads((self.request.parent / "judgments.json").read_text()), [first])


class WhatAPlanPins(MadeUp):
    """Reactor Core #3707, 2026-12-06: the plan pinned the caller's runtime and the checker to JDK 21.0.13+9-LTS,
    the setup built on JDK 8, and nothing compared the two before the proof stage's gate."""

    def pinned_plan(self, **more):
        document = plan(checker=dict(PINNED), **more)
        document["environments"]["observation"] = dict(PINNED)
        return document

    def test_the_pins_of_a_plan_are_its_roles_releases_and_a_role_another_setup_serves_is_left_out(self):
        pins = setup.plan_pins(self.pinned_plan(compile={"task": "caller-runtime", "match": "compatible", "version": "8"},
                                                **{"upstream-test": {"task": "elsewhere", "match": "exact", "version": "17.0.21+9", "setup": {"request": "another/request.json"}}}))
        self.assertEqual([(p["role"], p["match"], p["version"], p["feature"]) for p in pins],
                         [("observation", "exact", "21.0.13+9-LTS", 21), ("checker", "exact", "21.0.13+9-LTS", 21), ("compile", "compatible", "8", 8)])
        self.assertEqual(pins[0]["vendor"], "Eclipse Adoptium")
        self.assertEqual(setup.plan_pins({"environments": {"observation": {"task": "t", "match": "exact", "version": "1.8.0_512"}}})[0]["feature"], 8)
        self.assertEqual(setup.plan_pins(None), [])

    def test_expand_makes_a_release_the_plan_pins_exactly_one_of_the_cases_and_the_request_carries_the_pins(self):
        self.write_plan(self.pinned_plan(compile={"task": "caller-runtime", "match": "compatible", "version": "8"}))
        given = []
        made = {"tools": [], "spec": {"schema": "itl-case-task/v1"}, "specPath": "verification/setups/made-up/cases/pr-7.json",
                "task": json.loads(json.dumps(self.template)), "tasks": [], "specs": {}, "case": {}}

        def expanded(request, case, folder, judgments=None):
            given.append(case)
            return made
        with unittest.mock.patch.object(setup.template, "expanded", expanded):
            code, out, _ = self.run_command(setup.cmd_expand)
        self.assertEqual(code, 0)
        # The template is given the release, so it makes that JDK a tool of the case (jobs/template.py, `jdkExact`).
        # The request carries the pins and nothing else of them: its template is the case's own, as it was written.
        self.assertEqual(given[0]["template"], {"task": "landed-tests", "runtime": True, "jdkExact": {"21": "21.0.13+9-LTS"}, "jdkFeatures": [8]})
        case = self.case()
        self.assertEqual(case["template"], {"task": "landed-tests", "runtime": True})
        self.assertEqual([(p["role"], p["match"], p["version"]) for p in case["planPins"]],
                         [("observation", "exact", "21.0.13+9-LTS"), ("checker", "exact", "21.0.13+9-LTS"), ("compile", "compatible", "8")])
        self.assertEqual(json.loads(out)["planPins"][0]["pins"][0], {"role": "observation", "task": "caller-runtime", "match": "exact", "version": "21.0.13+9-LTS",
                                                                     "vendor": "Eclipse Adoptium"})
        self.assertEqual(setup.problems(json.loads(self.request.read_text())), [])
        with unittest.mock.patch.object(setup.template, "expanded", expanded):
            self.assertFalse(json.loads(self.run_command(setup.cmd_expand)[1])["changed"], "written again, nothing changes")
        # The same release under the template's own word is one release; another release of the feature is refused,
        # and the refusal says whose the other is: the case's own, or another role's of the same plan.
        pinned = lambda case: setup.for_template(setup.with_plan_pins(case, self.pinned_plan()))        # noqa: E731
        self.assertEqual(pinned({"case": "pr-7", "template": {"task": "landed-tests", "jdkExact": {"21": "21.0.13+9"}}})["template"]["jdkExact"], {"21": "21.0.13+9"})
        self.assertEqual(pinned({"case": "pr-7", "template": {"task": "landed-tests", "jdkExact": {"17": "17.0.10+7"}}})["template"]["jdkExact"],
                         {"17": "17.0.10+7", "21": "21.0.13+9-LTS"}, "a release the case names itself is kept beside the plan's")
        self.assertRaisesRegex(setup.Problem, r"pins the role `observation` to JDK 21.0.13\+9-LTS \(exact\), and the case's own template names 21.0.12\+7 for JDK 21",
                               pinned, {"case": "pr-7", "template": {"task": "landed-tests", "jdkExact": {"21": "21.0.12+7"}}})
        two = self.pinned_plan()
        two["environments"]["checker"]["version"] = "21.0.10+7-LTS"
        self.assertRaisesRegex(setup.Problem, r"pins the role `checker` to JDK 21.0.10\+7-LTS \(exact\), and its plan pins the role `observation` to 21.0.13\+9-LTS: "
                                              "the plan names two releases of JDK 21",
                               setup.for_template, setup.with_plan_pins({"case": "pr-7", "template": "landed-tests"}, two))
        # A plan that pins nothing leaves the case as it is, and takes away pins an earlier plan left.
        self.assertEqual(setup.with_plan_pins({"case": "pr-7", "template": "landed-tests", "planPins": [{"role": "observation"}]}, {"environments": {}}),
                         {"case": "pr-7", "template": "landed-tests"})
        # A case with tasks of its own carries the pins, and its tasks are its own to give the JDK to.
        own = setup.for_template(setup.with_plan_pins({"case": "pr-7", "tasks": []}, self.pinned_plan()))
        self.assertEqual((len(own["planPins"]), "template" in own), (2, False))

    def expand_given(self):
        """`expand` with the template stood in: its exit status, what it said, and the case the template was given."""
        given = []
        made = {"tools": [], "spec": {"schema": "itl-case-task/v1"}, "specPath": "verification/setups/made-up/cases/pr-7.json",
                "task": json.loads(json.dumps(self.template)), "tasks": [], "specs": {}, "case": {}}

        def expanded(request, case, folder, judgments=None):
            given.append(case)
            return {**made, "specPath": f"verification/setups/made-up/cases/{case['case']}.json"}
        with unittest.mock.patch.object(setup.template, "expanded", expanded):
            code, out, err = self.run_command(setup.cmd_expand)
        return code, json.loads(out), err, given

    def test_a_revised_plan_replaces_the_release_the_template_is_given_and_a_dropped_pin_takes_it_back(self):
        # Until 2026-12-06 `expand` wrote the plan's release into the case's own `jdkExact`: a plan revised to another
        # release of the feature (what a runtime stop itself advises) was then refused against expand's own entry,
        # and a pin the plan dropped stayed in the case's tools for good.
        self.write_plan(self.pinned_plan())
        self.assertEqual(self.expand_given()[3][0]["template"]["jdkExact"], {"21": "21.0.13+9-LTS"})
        revised = self.pinned_plan()
        for role in ("observation", "checker"):
            revised["environments"][role]["version"] = "21.0.14+7-LTS"
        self.write_plan(revised)
        code, said, _, given = self.expand_given()
        self.assertEqual((code, given[0]["template"]["jdkExact"]), (0, {"21": "21.0.14+7-LTS"}))
        self.assertEqual({p["version"] for p in self.case()["planPins"]}, {"21.0.14+7-LTS"})
        self.write_plan(plan())                                   # the plan as it was made up at first: a feature version, no release
        code, said, _, given = self.expand_given()
        self.assertEqual((code, given[0]["template"]), (0, {"task": "landed-tests", "runtime": True, "jdkFeatures": [21]}))
        self.assertEqual(self.case()["template"], {"task": "landed-tests", "runtime": True})

    def test_a_case_whose_plan_names_two_releases_is_refused_alone_and_the_requests_other_cases_are_expanded(self):
        # The shape of Tika #3543's plan (its observation on 17.0.21+9, its checker on 17.0.10+7), in a request of two cases.
        two = self.pinned_plan()
        two["environments"]["checker"]["version"] = "21.0.10+7-LTS"
        self.write_plan(two)
        document = json.loads(self.request.read_text())
        document["cases"].append({k: v for k, v in document["cases"][0].items() if k != "comparison"} | {"case": "pr-8"})
        self.write(document)
        code, said, err, given = self.expand_given()
        self.assertEqual(code, 1)
        self.assertEqual([case["case"] for case in given], ["pr-8"], "the other case went to the template")
        self.assertEqual([row["case"] for row in said["refused"]], ["pr-7"])
        self.assertIn("ERROR case pr-7: its plan pins the role `checker` to JDK 21.0.10+7-LTS (exact)", err)
        on_file = {case["case"]: case for case in json.loads(self.request.read_text())["cases"]}
        self.assertEqual((on_file["pr-7"], [t["name"] for t in on_file["pr-8"]["tasks"]]), (document["cases"][0], ["landed-tests"]),
                         "the refused case is left as it was, and the other is written")

    def test_a_release_named_as_its_release_file_states_it_is_asked_for_as_its_publisher_names_it(self):
        # A plan pins 21.0.13+9-LTS, which is what a JDK's `release` file says and the gate compares. The publisher's
        # tag and file have no `-LTS`: a machine that does not hold the release asked for an address that is not there.
        tool = setup.template.jdk_for(21, "21.0.13+9-LTS", [])
        self.assertEqual((tool["kind"], tool["version"], tool["id"], tool["as"]),
                         ("jdk-distribution", "21.0.13+9", "jdk-temurin-21.0.13-9", "downloads/jdk-temurin-21.0.13-9.tar.gz"))
        url = "https://github.com/adoptium/temurin21-binaries/releases/download/jdk-21.0.13%2B9/OpenJDK21U-jdk_x64_linux_hotspot_21.0.13_9.tar.gz"
        self.assertEqual(setup.jdk_release(tool, self.root, None)["url"], url)
        # A request written before this, or by hand, with the suffix in its tool: the same address.
        self.assertEqual(setup.jdk_release({**tool, "version": "21.0.13+9-LTS"}, self.root, None)["url"], url)
        # A machine that holds the release names it as its `release` file does, and the plan's own words stay in the pins.
        held = [{"path": "~/jdks/21", "version": "21.0.13+9-LTS", "feature": 21, "implementor": "Eclipse Adoptium"}]
        self.assertEqual(setup.template.jdk_for(21, "21.0.13+9-LTS", held)["id"], "jdk-21.0.13-9-LTS")
        self.assertEqual(setup.plan_pins(self.pinned_plan())[0]["version"], "21.0.13+9-LTS")

    def test_a_pinned_runtime_the_setup_did_not_prepare_is_said_by_the_record_in_the_gates_words(self):
        case = {"case": "pr-7", "jdk": "jdk-1.8.0_512"}
        lock = {"entries": [EIGHT, TWENTY_ONE]}
        built_on_eight = {"caller-runtime": {"key": KEYS["caller-runtime"], "level": "builds", "lock": ["tool:jdk-1.8.0_512"]}}
        stops = setup.runtime_stops(self.pinned_plan(), case, lock, built_on_eight, [])
        self.assertEqual([s["role"] for s in stops], ["observation", "checker"])
        self.assertIn("observation: needs 21.0.13+9-LTS (exact), prepared 1.8.0_512 from Eclipse Adoptium", stops[0]["why"])
        self.assertIn("the task `caller-runtime` holds `jdk-1.8.0_512`", stops[0]["why"])
        self.assertIn("setup.py expand", stops[0]["why"])
        # The task holds the pinned release beside the build's: the launcher's pin selects it, and the build's JDK
        # stays the compiler's (a role pinned to the build's feature version is met, one pinned to another is not).
        both = {"caller-runtime": {**built_on_eight["caller-runtime"], "lock": ["tool:jdk-1.8.0_512", "tool:jdk-21.0.13-9-LTS"]}}
        self.assertEqual(setup.runtime_stops(self.pinned_plan(compile={"task": "caller-runtime", "match": "compatible", "version": "8"}), case, lock, both, []), [])
        stop, = setup.runtime_stops(self.pinned_plan(compile={"task": "caller-runtime", "match": "compatible", "version": "21"}), case, lock, both, [])
        self.assertEqual((stop["role"], "compile: needs 21 (compatible), prepared 1.8.0_512 from Eclipse Adoptium" in stop["why"]), ("compile", True))
        # Another vendor's build of the release is not the pinned one; a task served under another name is read by its mapping.
        other = {"entries": [EIGHT, jdk("jdk-21.0.13-9-LTS", "21.0.13", "21.0.13+9-LTS", vendor="Another Vendor")]}
        self.assertEqual(len(setup.runtime_stops(self.pinned_plan(), case, other, both, [])), 2)
        mapped = {"landed-tests": both["caller-runtime"]}
        self.assertEqual(setup.runtime_stops(self.pinned_plan(), case, lock, mapped, [{"planTask": "caller-runtime", "task": "landed-tests"}]), [])
        short = setup.runtime_stops(self.pinned_plan(), case, lock, {"landed-tests": built_on_eight["caller-runtime"]}, [{"planTask": "caller-runtime", "task": "landed-tests"}])
        self.assertEqual([(s["role"], s["task"]) for s in short], [("observation", "landed-tests"), ("checker", "landed-tests")])
        self.assertEqual(setup.runtime_stops(self.pinned_plan(), case, lock, {}, []), [], "a role whose task is not ready is the coverage's to say")
        self.assertEqual(setup.runtime_stops(plan(), case, {"entries": []}, both, []), [], "a lock that pins no JDK for the role is the handoff's to say")

    def test_a_role_that_names_its_jdk_is_read_against_that_jdk_as_the_gate_reads_it(self):
        # Jackson Core #1825's later plans pin all four roles to one tree by `jdkId`. On a case that builds on JDK 8
        # (as Reactor Core #3707 does) the compiler and the upstream tests were held against the build's JDK, where
        # the gate reads each by a handoff of its own on the JDK it names.
        case, lock = {"case": "pr-7", "jdk": "jdk-1.8.0_512"}, {"entries": [EIGHT, TWENTY_ONE]}
        named = {**PINNED, "jdkId": "tool:jdk-21.0.13-9-LTS", "treeSha256": TWENTY_ONE["tree"]["sha256"]}
        document = plan(checker=dict(named), compile=dict(named), **{"upstream-test": dict(named)})
        document["environments"]["observation"] = dict(named)
        both = {"caller-runtime": {"key": KEYS["caller-runtime"], "level": "builds", "lock": ["tool:jdk-1.8.0_512", "tool:jdk-21.0.13-9-LTS"]}}
        self.assertEqual(setup.runtime_stops(document, case, lock, both, []), [])
        # A JDK a role names that its task does not hold, in the gate's words, for the launcher and for the compiler.
        short = {"caller-runtime": {**both["caller-runtime"], "lock": ["tool:jdk-1.8.0_512"]}}
        stops = setup.runtime_stops(document, case, lock, short, [])
        self.assertEqual([s["role"] for s in stops], ["observation", "checker", "compile", "upstream-test"])
        self.assertTrue(all("the readiness task did not include the selected toolchain" in s["why"] for s in stops))
        # Another tree of the release than the one the plan names by its digest.
        other = {"entries": [EIGHT, {**TWENTY_ONE, "tree": {"sha256": "f" * 64}}]}
        self.assertIn("compile: the prepared JDK tree digest differs", [s for s in setup.runtime_stops(document, case, other, both, []) if s["role"] == "compile"][0]["why"])
        # The compiler pinned to the build's JDK by name, beside a launcher on the pinned release: both met.
        document["environments"]["compile"] = {"task": "caller-runtime", "match": "exact", "version": "1.8.0_512", "jdkId": "tool:jdk-1.8.0_512"}
        del document["environments"]["upstream-test"]
        self.assertEqual(setup.runtime_stops(document, case, lock, both, []), [])
        # The checker names another JDK than the launcher's: the handoff refuses that, in these words.
        document["environments"]["checker"] = {**named, "jdkId": "tool:jdk-1.8.0_512"}
        stop, = setup.runtime_stops(document, case, lock, both, [])
        self.assertEqual((stop["role"], "checker: the observation and checker must use the job's original deployment JDK" in stop["why"]), ("checker", True))

    def test_several_held_trees_of_the_pinned_release_are_said_as_the_gate_says_them(self):
        twin = jdk("jdk-21.0.13-9-LTS-b", "21.0.13", "21.0.13+9-LTS")
        case, lock = {"case": "pr-7", "jdk": "jdk-1.8.0_512"}, {"entries": [EIGHT, TWENTY_ONE, twin]}
        held = {"caller-runtime": {"key": KEYS["caller-runtime"], "level": "builds", "lock": ["tool:jdk-1.8.0_512", "tool:jdk-21.0.13-9-LTS", "tool:jdk-21.0.13-9-LTS-b"]}}
        stop, = setup.runtime_stops(self.pinned_plan(), case, lock, held, [])
        self.assertEqual((stop["role"], stop["why"]),
                         ("observation", "caller-runtime: multiple pinned JDKs match 21.0.13+9-LTS: tool:jdk-21.0.13-9-LTS, tool:jdk-21.0.13-9-LTS-b. Select a jdkId or treeSha256."))
        # The build's own tree among them is the one taken, as the gate takes it.
        self.assertEqual(setup.runtime_stops(self.pinned_plan(), {"case": "pr-7", "jdk": "jdk-21.0.13-9-LTS"}, lock, held, []), [])

    def test_the_record_command_fails_on_a_pin_that_is_not_met_and_passes_when_the_task_holds_the_release(self):
        self.write_plan(self.pinned_plan())
        document = json.loads(self.request.read_text())
        document["tools"] = [{"id": "jdk-1.8.0_512", "kind": "jdk", "path": "~/jdks/8"}, {"id": "jdk-21.0.13-9-LTS", "kind": "jdk", "path": "~/jdks/21"}]
        document["cases"][0].update(jdk="jdk-1.8.0_512", tasks=[{k: v for k, v in self.template.items() if k != "consumer"},
                                                                  {**{k: v for k, v in self.template.items() if k not in ("consumer", "tests")}, "name": "caller-runtime", "level": "builds"}])
        self.write(document)
        (self.request.parent / "input-lock.json").write_text("{}")
        receipts = {KEYS["landed-tests"]: receipt(KEYS["landed-tests"], "tests-run", tests=40, runtime=True),
                    KEYS["caller-runtime"]: receipt(KEYS["caller-runtime"], "builds", runtime=True)}
        short = self.record(receipts, lock=[EIGHT, TWENTY_ONE], holds=["tool:jdk-1.8.0_512"])
        self.assertFalse(short["plan"]["complete"])
        self.assertEqual([(r["role"], r["task"]) for r in short["plan"]["runtime"]], [("observation", "caller-runtime"), ("checker", "caller-runtime")])
        self.assertEqual({(w["stage"], w["outcome"]) for w in short["withheld"]}, {("plan", "runtime-pin")})
        self.assertIn("caller-runtime: withheld at the plan stage (runtime-pin): observation: needs 21.0.13+9-LTS (exact), prepared 1.8.0_512", setup.render(short))
        with unittest.mock.patch.object(setup, "queue_view", lambda: {}), unittest.mock.patch.object(setup, "read_lock", lambda *a: {"state": "pinned", "entries": []}), \
                unittest.mock.patch.object(setup, "record", lambda *a: short):
            code, out, err = self.run_command(setup.cmd_record, into=None)
        self.assertEqual(code, 1)
        self.assertRegex(err, r"ERROR pr-7: the setup is not complete: observation: needs 21.0.13\+9-LTS \(exact\), prepared 1.8.0_512")
        self.assertEqual(json.loads(out)["plan"]["runtime"][0]["needs"], {"match": "exact", "version": "21.0.13+9-LTS", "vendor": "Eclipse Adoptium"})
        met = self.record(receipts, lock=[EIGHT, TWENTY_ONE], holds=["tool:jdk-1.8.0_512", "tool:jdk-21.0.13-9-LTS"])
        self.assertTrue(met["plan"]["complete"])
        self.assertNotIn("runtime", met["plan"])

    def test_missing_match_or_version_stops_record_and_missing_external_task_is_reported(self):
        # Jackson Core #1847: a non-external environment missing `match`/`version` must stop setup.py record
        # before landing instead of passing silently and raising KeyError('match') at the gate.
        incomplete_plan = plan()
        incomplete_plan["environments"]["observation"] = {"task": "caller-runtime"}
        self.write_plan(incomplete_plan)
        document = json.loads(self.request.read_text())
        document["tools"] = [{"id": "jdk-21.0.13-9-LTS", "kind": "jdk", "path": "~/jdks/21"}]
        document["cases"][0].update(jdk="jdk-21.0.13-9-LTS", tasks=[
            {**{k: v for k, v in self.template.items() if k not in ("consumer", "tests")}, "name": "caller-runtime", "level": "builds"}
        ])
        self.write(document)
        (self.request.parent / "input-lock.json").write_text("{}")
        receipts = {KEYS["caller-runtime"]: receipt(KEYS["caller-runtime"], "builds", runtime=True)}
        bad = self.record(receipts, lock=[TWENTY_ONE], holds=["tool:jdk-21.0.13-9-LTS"])
        self.assertFalse(bad["plan"]["complete"])
        self.assertEqual([(r["role"], r["task"]) for r in bad["plan"]["runtime"]], [("observation", "caller-runtime")])
        self.assertIn("observation: declare an exact build or compatible feature release", bad["plan"]["runtime"][0]["why"])
        # Collections #701: an external setup named in environments.ROLE.setup that lacks the task is reported.
        ext_dir = self.root / "verification/setups/shared-family"
        ext_dir.mkdir(parents=True)
        (ext_dir / "setup-record.json").write_text(json.dumps({"ready": [{"case": "c1", "task": "landed-tests", "key": "k"}]}))
        ext_plan = plan(compile={"task": "attached-test-jar", "match": "compatible", "version": "21",
                                 "setup": {"request": "verification/setups/shared-family/request.json", "case": "c1"}})
        ext_plan["claims"] = [{"id": "q1", "role": "intent", "statement": "s", "domain": "d", "basis": "b", "requiresRoles": ["observation"]},
                              {"id": "q2", "role": "intent", "statement": "s", "domain": "d", "basis": "b", "requiresRoles": ["compile"]}]
        self.write_plan(ext_plan)
        checked = self.record(receipts, lock=[TWENTY_ONE], holds=["tool:jdk-21.0.13-9-LTS"])
        ext_rows = [r for r in checked["plan"]["tasks"] if r["planTask"] == "attached-test-jar"]
        self.assertEqual(len(ext_rows), 1)
        self.assertEqual(ext_rows[0]["state"], "withheld")
        self.assertIn("no ready task of that name", ext_rows[0]["why"])
        self.assertTrue(any("attached-test-jar" in line for line in checked["rely"]["mayNot"]))


class TheRecordReadsThePinsAsTheGateDoes(unittest.TestCase):
    """Every setup on the line whose plan pins a runtime and that has a handoff: what `record` would say of the pins
    (setup.runtime_stops, from the setup's record and lock) against what the proof stage's gate says of the same
    files (project_environment.qualify, on the handoff as committed). The two are one reading written twice, and
    this is what keeps them one. Nothing runs: the files are read."""

    RUNTIME = ("needs ", "declare an exact build or compatible feature release",
               "the prepared JDK tree digest differs", "the readiness task did not include the selected toolchain", "multiple pinned JDKs match",
               "the observation and checker must use")

    def test_on_every_setup_of_the_line_the_two_say_the_same_of_each_role(self):
        root = HERE.parent
        sys.path.insert(0, str(root / "llm-dlc/tools"))
        import project_environment
        import project_evidence
        import project_pr
        compared = 0
        for folder in sorted(p.parent for p in (root / "verification/projects").glob("**/handoff.json")):
            try:
                pair, document, handoff = (json.loads((folder / name).read_text()) for name in ("comparison.json", "plan.json", "handoff.json"))
                source = handoff.get("setup") or pair["setup"]
                case = next(c for c in json.loads((root / source["request"]).read_text())["cases"] if c["case"] == source["case"])
                lock = json.loads((root / handoff["lock"]).read_text())
                record = json.loads((root / source["request"]).with_name("setup-record.json").read_text())
            except (OSError, ValueError, KeyError, StopIteration):
                continue                # a case with no plan yet, or whose setup's files are not in this checkout
            if not setup.plan_pins(document) or project_evidence.digest((root / handoff["lock"]).read_bytes()) != handoff.get("lockSha256"):
                continue                # nothing pinned, or a lock that has moved on since the handoff was written
            ready = {r["task"]: {"key": r["key"], "level": r["level"], "lock": r.get("lock") or []}
                     for r in record.get("ready") or [] if r.get("case") == case["case"] and r.get("key")}
            said = {stop["role"]: stop["why"].split(". The plan pins")[0] for stop in setup.runtime_stops(document, case, lock, ready, case.get("serves") or [])}
            gate = {}
            for role, need in document["environments"].items():
                try:
                    # Compare the committed pins using the receipt the proof worker sees.
                    # This isolated test has no host view of private readiness metadata.
                    project_environment.qualify(root, pair, {"environments": {role: need}, "route": document.get("route")},
                                                handoff, worker=True)
                except project_pr.Problem as refusal:
                    if any(words in str(refusal) for words in self.RUNTIME):
                        gate[role] = str(refusal)
                except (OSError, ValueError, KeyError, TypeError):
                    pass                # what the gate cannot read here is not a runtime's
            self.assertEqual(said, gate, f"{folder.relative_to(root)}: the record and the gate differ on a pinned runtime")
            compared += 1
        if not compared:
            self.skipTest("this checkout holds no setup with a pinned runtime and a handoff")


SECOND = CASE + "/assessments/second-1"


class ARequestALaterAssessmentReuses(MadeUp):
    """Jackson Core #1825, 2026-12-06: the third assessment's setup reused the first one's request and receipts, and
    could run neither `check` nor `record` nor `judge` from its narrowed checkout, which holds neither the first
    assessment's comparison nor the first brief's routing file."""

    def setUp(self):
        super().setUp()
        document = json.loads(self.request.read_text())
        document["cases"][0]["tasks"] = [{k: v for k, v in self.template.items() if k != "consumer"}]
        self.write(document)
        later = self.root / SECOND
        later.mkdir(parents=True)
        (later / "comparison.json").write_text(json.dumps({
            "schema": "project-pr-comparison/v1", "url": URL, "before": PARENT, "after": FIX,
            "setup": {"request": "verification/setups/made-up/request.json", "case": "pr-7", "created": False}}))
        (later / "plan.json").write_text(json.dumps(plan("landed-tests")))       # the later assessment's own plan: another task than the first's
        # What a narrowed view of the later assessment does not hold: the first assessment's comparison and plan.
        (self.root / CASE / "comparison.json").unlink()
        (self.root / CASE / "plan.json").unlink()

    def as_worker(self, case=SECOND):
        marker = self.root / "verification/.state/assembly-worker"
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text(json.dumps({"case": case, "generation": "g" * 64, "producer": "pr-made-up-brief-setup"}))

    def test_member_with_no_original_comparison_retains_family_and_sibling_on_both_outcomes(self):
        document = json.loads(self.request.read_text())
        document["cases"][0].pop("comparison")
        sibling = {**document["cases"][0], "case":"pr-sibling", "comparison":CASE + "/sibling/comparison.json"}
        document["cases"].append(sibling)
        self.write(document)
        self.as_worker()
        family = [self.request.parent / n for n in ("setup-record.json","setup-record.md")]
        sibling_outcome = self.request.parent / "sibling-review.json"
        for path, content in zip([*family,sibling_outcome], ['{"owner":"family"}','Family evidence','{"outcome":"ready"}']):
            path.write_text(content)
        originals = {p:setup.sha256(p.read_bytes()) for p in [self.request,*family,sibling_outcome]}
        valid = {KEYS["landed-tests"]:receipt(KEYS["landed-tests"],"tests-run",tests=12,runtime=True)}
        for role, expected in (("landed-tests",0),("missing-observer",1)):
            (self.root/SECOND/"plan.json").write_text(json.dumps(plan(role)))
            projected = self.record(valid)
            self.assertTrue(all(r["case"] == "pr-7" for r in projected["asked"]))
            with unittest.mock.patch.object(setup,"queue_view",return_value={}), unittest.mock.patch.object(setup,"record",return_value=projected):
                code, _, _ = self.run_command(setup.cmd_record,into=None)
            self.assertEqual(code,expected)
            member = json.loads((self.root/SECOND/"member-setup.json").read_text())
            self.assertEqual(member["plan"]["complete"],expected==0)
            self.assertEqual({p:setup.sha256(p.read_bytes()) for p in originals},originals)
            self.assertTrue((self.root/SECOND/"member-setup.md").is_file())

    def test_a_request_is_read_for_the_assessment_whose_worker_runs_the_command(self):
        self.assertRaisesRegex(setup.Problem, "missing or invalid immutable comparison", setup.load, self.request)
        self.as_worker()
        request = setup.load(self.request)
        self.assertEqual(request["cases"][0]["comparison"], SECOND + "/comparison.json")
        self.assertEqual(setup.plan_tasks(setup.plan_of(request["cases"][0])), {"landed-tests": ["route", "observation"]})
        self.assertEqual(setup.reused(request, self.request), {"pr-7": {"filed": CASE + "/comparison.json", "for": SECOND + "/comparison.json"}})
        self.assertEqual(self.run_command(setup.cmd_check)[0], 0)
        # The queue names the assessment itself where it runs the command for one entry.
        (self.root / "verification/.state/assembly-worker").unlink()
        os.environ["ITL_SETUP_COMPARISON"] = SECOND + "/comparison.json"
        self.assertEqual(setup.load(self.request)["cases"][0]["comparison"], SECOND + "/comparison.json")
        # A comparison that does not name this request, or names another pull request's revisions, changes nothing.
        other = self.root / "verification/projects/made-up/library/8/other"
        other.mkdir(parents=True)
        (other / "comparison.json").write_text(json.dumps({"schema": "project-pr-comparison/v1", "url": URL.replace("/7", "/8"), "before": PARENT, "after": FIX,
                                                           "setup": {"request": "verification/setups/another/request.json", "case": "pr-7"}}))
        os.environ["ITL_SETUP_COMPARISON"] = str(other.relative_to(self.root)) + "/comparison.json"
        self.assertRaisesRegex(setup.Problem, "missing or invalid immutable comparison", setup.load, self.request)
        (other / "comparison.json").write_text(json.dumps({"schema": "project-pr-comparison/v1", "url": URL.replace("/7", "/8"), "before": PARENT, "after": FIX,
                                                           "setup": {"request": "verification/setups/made-up/request.json", "case": "pr-7"}}))
        self.assertRaisesRegex(setup.Problem, "setup revisions or URL differ", setup.load, self.request)

    def test_its_record_goes_into_the_assessments_page_and_the_requests_own_record_is_left_as_filed(self):
        self.as_worker()
        (self.request.parent / "input-lock.json").write_text("{}")
        shared = self.request.parent / "setup-record.json"
        shared.write_text('{"written": "by the setup that made the request"}\n')
        receipts = {KEYS["landed-tests"]: receipt(KEYS["landed-tests"], "tests-run", tests=40, runtime=True)}
        written = self.record(receipts)
        self.assertEqual((written["plan"]["complete"], [(r["planTask"], r["state"]) for r in written["plan"]["tasks"]]), (True, [("landed-tests", "ready")]),
                         "held to the later assessment's plan, which names the task the request has")
        page = self.root / "llm-dlc/loops/pr-made-up-brief-setup.md"
        page.parent.mkdir(parents=True)
        with unittest.mock.patch.object(setup, "queue_view", lambda: {}), unittest.mock.patch.object(setup, "read_lock", lambda *a: {"state": "pinned", "entries": []}), \
                unittest.mock.patch.object(setup, "record", lambda *a: written):
            code, out, _ = self.run_command(setup.cmd_record, into=str(page))
        said = json.loads(out)
        self.assertEqual((code, said["record"]), (0, ["llm-dlc/loops/pr-made-up-brief-setup.md"]))
        self.assertEqual(said["readFor"], {"pr-7": {"comparison": SECOND + "/comparison.json", "requestNames": CASE + "/comparison.json"}})
        self.assertEqual(said["leftAsFiled"], ["verification/setups/made-up/setup-record.json", "verification/setups/made-up/setup-record.md"])
        self.assertEqual(shared.read_text(), '{"written": "by the setup that made the request"}\n')
        self.assertFalse((self.request.parent / "setup-record.md").exists())
        self.assertEqual(set(setup.sections(page.read_text())), {name for name, _ in setup.SECTIONS})

    def test_a_command_that_edits_a_reused_request_writes_it_with_the_comparison_it_names_on_file(self):
        self.as_worker()
        code, _, _ = self.run_command(setup.cmd_staged, case="pr-7", task="landed-tests", at="main")
        self.assertEqual(code, 0)
        self.assertEqual((self.case()["comparison"], self.case()["tasks"][0]["staged"]), (CASE + "/comparison.json", "main"))

    def test_expand_for_a_later_assessment_writes_nothing_of_its_plan_into_the_request_on_file(self):
        # The later assessment's plan pins a release and names a task the request does not have. Its `expand` says
        # both and writes neither: the request is the first assessment's, and its next `expand` would take them out.
        later = plan("landed-tests", checker={"task": "caller-runtime", "match": "exact", "version": "21.0.13+9-LTS"})
        later["environments"]["observation"] = {"task": "landed-tests", "match": "exact", "version": "21.0.13+9-LTS"}
        (self.root / SECOND / "plan.json").write_text(json.dumps(later))
        document = json.loads(self.request.read_text())
        document["cases"][0]["planPins"] = [{"role": "observation", "task": "landed-tests", "match": "compatible", "version": "21", "feature": 21}]
        document["tools"] = []
        self.write(document)
        self.as_worker()
        given = []
        made = {"tools": [], "spec": {"schema": "itl-case-task/v1"}, "specPath": "verification/setups/made-up/cases/pr-7.json",
                "task": json.loads(json.dumps(document["cases"][0]["tasks"][0])), "tasks": [], "specs": {}, "case": {}}

        def expanded(request, case, folder, judgments=None):
            given.append(case)
            return made
        with unittest.mock.patch.object(setup.template, "expanded", expanded):
            code, out, _ = self.run_command(setup.cmd_expand)
        said = json.loads(out)
        self.assertEqual((code, said["changed"]), (0, False))
        self.assertEqual(json.loads(self.request.read_text()), document, "the request on file is as its own setup wrote it")
        self.assertEqual(given, [], "a reassessment must never expand the original template")
        left, = said["leftAsFiled"]
        self.assertEqual((left["case"], left["readFor"], left["requestNames"]), ("pr-7", SECOND + "/comparison.json", CASE + "/comparison.json"))
        self.assertEqual([(p["role"], p["version"]) for p in left["planPins"]], [("observation", "21.0.13+9-LTS"), ("checker", "21.0.13+9-LTS")])
        self.assertEqual(left["planTasksItLacks"], [{"task": "caller-runtime", "roles": ["checker"]}])
        self.assertNotIn("planPins", said)

    def test_add_and_map_write_a_reused_request_with_the_comparison_it_names_on_file(self):
        self.as_worker()
        task = {"name": "caller-runtime", "level": "builds", "steps": [{"run": "true"}]}
        code, _, _ = self.run_command(setup.cmd_add, case="pr-7", task=json.dumps(task), missing="the caller's runtime", by="a test", replace=False)
        self.assertEqual((code, self.case()["comparison"], [t["name"] for t in self.case()["tasks"]]), (0, CASE + "/comparison.json", ["landed-tests", "caller-runtime"]))
        (self.root / SECOND / "plan.json").write_text(json.dumps(plan("observed-runtime")))
        code, _, _ = self.run_command(setup.cmd_map, case="pr-7", plan_task="observed-runtime", task="caller-runtime", by="a test", why="it is that task")
        self.assertEqual((code, self.case()["comparison"], [m["planTask"] for m in self.case()["serves"]]), (0, CASE + "/comparison.json", ["observed-runtime"]))

    def test_a_comparison_named_from_outside_the_checkout_names_none(self):
        self.as_worker()
        for outside in ("/elsewhere/comparison.json", "../other/comparison.json", "~/comparison.json"):
            os.environ["ITL_SETUP_COMPARISON"] = outside
            self.assertIsNone(setup.invoking_comparison(), "and the worker's own case is not read in its place")
        del os.environ["ITL_SETUP_COMPARISON"]
        self.assertEqual(setup.invoking_comparison(), SECOND + "/comparison.json")

    def test_a_copy_of_the_index_with_other_bytes_than_the_request_pins_is_no_index_of_it(self):
        # A run that was given no index reads the later assessment's own copy only when it holds the bytes the
        # request pins. Until 2026-12-06 the copy was taken with its own digest, whatever it held.
        positions = {"schema": "project-generation-routing/v1", "positions": [{"position": 1, "url": URL, "revisions": {"parent": PARENT, "fix": FIX},
                     "routing": {"url": URL, "revisions": {"parent": PARENT, "fix": FIX}, "decision": "scope", "firstBlocker": "out of scope", "rows": []}}]}
        raw = json.dumps(positions).encode()
        document = json.loads(self.request.read_text())
        document["routingIndex"] = {"path": "llm-dlc/loops/pr-first-brief.routing.json", "sha256": setup.sha256(raw)}
        self.write(document)
        later = self.root / SECOND / "comparison.json"
        later.write_text(json.dumps({**json.loads(later.read_text()), "entry": "pr-later"}))
        mine = self.root / "llm-dlc/loops/pr-later-brief.routing.json"
        mine.parent.mkdir(parents=True)
        positions["positions"][0]["routing"]["decision"] = "build-proof"
        mine.write_bytes(json.dumps(positions).encode())
        self.as_worker()
        request = setup.load(self.request)
        self.assertRaisesRegex(setup.Problem, r"the copy beside this assessment's brief \(llm-dlc/loops/pr-later-brief.routing.json\) holds other bytes than the request pins",
                               setup.routed_tasks, request)
        # Where the request's own index is in the checkout, it is the one read.
        first = self.root / "llm-dlc/loops/pr-first-brief.routing.json"
        first.write_bytes(raw)
        self.assertEqual([r["decision"] for r in setup.routed_tasks(request).values()], ["scope"])
        first.unlink()
        mine.write_bytes(raw)
        self.assertEqual([r["decision"] for r in setup.routed_tasks(request).values()], ["scope"])

    def test_the_routing_index_is_the_runs_own_whatever_name_the_same_bytes_were_filed_under(self):
        positions = {"schema": "project-generation-routing/v1", "positions": [{"position": 1, "url": URL, "revisions": {"parent": PARENT, "fix": FIX},
                     "routing": {"url": URL, "revisions": {"parent": PARENT, "fix": FIX}, "decision": "build-proof", "rows": []}}]}
        raw = json.dumps(positions).encode()
        mine = self.root / "llm-dlc/loops/pr-later-brief.routing.json"
        mine.parent.mkdir(parents=True)
        mine.write_bytes(raw)
        filed = {"path": "llm-dlc/loops/pr-first-brief.routing.json", "sha256": setup.sha256(raw)}       # not in this checkout
        document = json.loads(self.request.read_text())
        document["routingIndex"] = filed
        self.write(document)
        self.as_worker()
        request = setup.load(self.request)
        self.assertRaisesRegex(setup.Problem, "routing index llm-dlc/loops/pr-first-brief.routing.json is not in this checkout", setup.routed_tasks, request)
        os.environ["ITL_SETUP_ROUTING_INDEX"] = json.dumps({"path": "llm-dlc/loops/pr-later-brief.routing.json", "sha256": setup.sha256(raw)})
        self.assertEqual(list(setup.routed_tasks(request)), [(URL, PARENT, FIX)])
        # A run that was given no index (Jackson's third setup was not): the assessment's own copy, beside its brief.
        del os.environ["ITL_SETUP_ROUTING_INDEX"]
        later = self.root / SECOND / "comparison.json"
        later.write_text(json.dumps({**json.loads(later.read_text()), "entry": "pr-later"}))
        self.assertEqual(list(setup.routed_tasks(request)), [(URL, PARENT, FIX)])
        os.environ["ITL_SETUP_ROUTING_INDEX"] = json.dumps({"path": "llm-dlc/loops/pr-later-brief.routing.json", "sha256": setup.sha256(raw)})
        # Other bytes: a reused request takes the index its run was given; a request of the run's own may not name another.
        changed = json.dumps({**positions, "note": "another classification"}).encode()
        mine.write_bytes(changed)
        os.environ["ITL_SETUP_ROUTING_INDEX"] = json.dumps({"path": "llm-dlc/loops/pr-later-brief.routing.json", "sha256": setup.sha256(changed)})
        self.assertEqual(list(setup.routed_tasks(request)), [(URL, PARENT, FIX)])
        setup.REUSED.clear()
        self.assertRaisesRegex(setup.Problem, "attempts to replace its watcher's frozen routing index", setup.routed_tasks, request)
        # The same bytes under another name are the same index, for a request of the run's own too.
        mine.write_bytes(raw)
        os.environ["ITL_SETUP_ROUTING_INDEX"] = json.dumps({"path": "llm-dlc/loops/pr-later-brief.routing.json", "sha256": setup.sha256(raw)})
        self.assertEqual(list(setup.routed_tasks(request)), [(URL, PARENT, FIX)])


if __name__ == "__main__":
    unittest.main()
