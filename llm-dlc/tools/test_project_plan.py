#!/usr/bin/env python3
"""Plans, setups and artifacts that agree with each other (project_plan.py, project_environment.py,
project_evidence.py, project_worker.py; VF-108 and VF-110).

    python3 llm-dlc/tools/test_project_plan.py

In process, on a made-up comparison in a temporary checkout. The proof stage's gate takes a task the plan names under
another name only by a mapping the setup recorded, held to the mapped task's own receipt; a setup lands as complete
only when it accounts for every task its plan names; a later phase can revise the plan, with the frozen plan kept
beside its successors and the review naming the revision in force; a prediction revised after its results is
labelled; and the worker finds a rebuilt JAR where the setup's record says it was staged.
"""
import hashlib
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
import project_environment  # noqa: E402
import project_evidence  # noqa: E402
import project_plan  # noqa: E402
import project_pr  # noqa: E402
import project_review  # noqa: E402
import project_worker  # noqa: E402

PARENT, FIX = "a" * 40, "b" * 40
URL = "https://github.com/made-up/library/pull/7"
PAIR = {"url": URL, "before": PARENT, "after": FIX, "kind": "landed", "entry": "pr-library-7-0123456789ab",
        "setup": {"request": "verification/setups/made-up/request.json", "case": "pr-7"}}
KEYS = {"landed-tests": "1" * 64, "caller-runtime": "2" * 64}
JDK = {"id": "tool:jdk-21", "kind": "jdk", "path": "~/made-up/jdk-21", "tree": {"sha256": "7" * 64},
       "release": {"JAVA_VERSION": "21.0.1", "JAVA_RUNTIME_VERSION": "21.0.1+12", "IMPLEMENTOR": "Made Up"}}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def plan(task="caller-runtime", module=None):
    """A made-up plan. MODULE: the route names a module, so the proof job takes the caller's class path from the
    task's receipt, and a task that serves the observation under another name has to keep the runtime closure."""
    return {"schema": "project-review-plan/v1", "url": URL, "revisions": {"parent": PARENT, "fix": FIX}, "summary": "a made-up change",
            "route": {"kind": "public-comparison", "asset": "public", "setupTask": task, **({"module": module, "provider": "library.jar"} if module else {})},
            "environments": {"observation": {"task": task, "match": "compatible", "version": "21"}},
            "claims": [{"id": "q1", "role": "intent", "statement": "the caller returns 2", "domain": "one caller", "basis": "the javadoc", "falsifier": "it returns 1"},
                       {"id": "c1", "role": "control", "statement": "the unchanged caller returns 0", "domain": "one caller", "basis": "both revisions"}]}


class Checkout(unittest.TestCase):
    """A temporary checkout with one comparison, its plan, its setup's lock and the receipts of two tasks."""

    def setUp(self):
        # A direct unittest invocation may itself be inside a recorded turn.
        self.enterContext(unittest.mock.patch.dict(os.environ, {
            k: "" for k in os.environ if k.startswith("ITL_EVENT_")
        }))
        self.root = Path(tempfile.mkdtemp(prefix="project-plan-test-"))
        self.addCleanup(shutil.rmtree, self.root, True)
        self.directory = self.root / project_pr.folder(PAIR)
        self.directory.mkdir(parents=True)
        self.write_plan(plan())
        lock = self.root / "verification/setups/made-up/input-lock.json"
        lock.parent.mkdir(parents=True)
        lock.write_text(json.dumps({"entries": [JDK]}))
        self.lock_sha = sha(lock.read_bytes())
        self.receipts = {}
        self.receipt("landed-tests", "tests-run", tests=40, runtime=True)

    def write_plan(self, document):
        (self.directory / "plan.json").write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n")

    def receipt(self, task, level, *, tests=0, runtime=False, inventories=True):
        key = KEYS[task]
        outputs = [{"path": f"artifacts-{side}.json", "sha256": "0" * 64, "archives": [{"name": "library.jar", "sha256": sha(side.encode())}],
                    **({"runtime": {".": {"own": ["library.jar"], "entries": []}}} if runtime else {})} for side in ("fix", "parent")] if inventories else []
        document = {"key": key, "state": "ready", "level": level, "rounds": [{"result": "passed"}], "bundle": {"digest": "d" * 64},
                    "offline": {"outputs": outputs, **({"evidence": {"executed": tests}} if tests else {})}}
        path = self.root / "verification/readiness/receipts" / f"{key}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(document))
        self.receipts[task] = document
        return document

    def task(self, name, level, staged=None):
        """A task as a setup handoff holds it: its receipt, its job, and what each side built."""
        return {"task": name, "level": level, "operation": f"verification/readiness/{KEYS[name]}.json", "receipt": f"verification/readiness/receipts/{KEYS[name]}.json",
                "receiptKey": KEYS[name], "job": "made-up-job", "jobStatus": "passed", "jobReceiptSha256": "9" * 64, **({"staged": staged} if staged else {}),
                "outputs": [{"path": f"out/artifacts-{side}.json", "sha256": "0" * 64,
                             "contents": {"case": "pr-7", "step": side, "revision": {"fix": FIX, "parent": PARENT}[side],
                                          "jars": [{"name": "library.jar", "sha256": sha(f"the {side} build".encode())}]}} for side in ("fix", "parent")]}

    def handoff(self, tasks=("landed-tests",), serves=()):
        return {"schema": "project-setup-handoff/v1", "url": URL, "revisions": {"parent": PARENT, "fix": FIX}, "setup": PAIR["setup"],
                "lock": "verification/setups/made-up/input-lock.json", "lockSha256": self.lock_sha,
                "jdk": {"id": JDK["id"], "path": JDK["path"], "treeSha256": JDK["tree"]["sha256"]},
                "tasks": [self.task(name, self.receipts[name]["level"]) for name in tasks], **({"serves": list(serves)} if serves else {})}

    def gate(self, handoff, document=None):
        return project_environment.admission(self.root, PAIR, document or json.loads((self.directory / "plan.json").read_text()), handoff)

    def mapped(self, plan_task="caller-runtime", task="landed-tests", by="a setup run", why="the template's step with the runtime closure"):
        """A mapping as `setup.py map` records it: the request's entry, and the mapping's own record beside the request."""
        immutable = project_plan.immutable
        mapping = {"planTask": plan_task, "task": task, "by": by, "why": why, "at": "2026-12-04T12:00:00Z"}
        event = immutable.encoded({"schema": project_evidence.job_setup.MAPPING, "case": "pr-7", **mapping, "roles": ["route", "observation"], "previous": None})
        mapping["event"] = immutable.digest(event)
        immutable.publish(self.root / "verification/setups/made-up/task-mappings" / f"{mapping['event']}.json", event)
        return mapping


MAPPING = {"planTask": "caller-runtime", "task": "landed-tests", "by": "a setup run", "why": "the template's step with the runtime closure"}
HANDOFF = project_evidence.handoff      # the function itself: one test stands the landing in at its name


class TheGate(Checkout):
    def test_a_plan_and_a_setup_with_a_recorded_mapping_pass_the_gate_and_one_without_is_refused_with_both_names(self):
        # What three setups of 2026-12-04 landed with: the template's task, ready, and the plan's name nowhere.
        gate = self.gate(self.handoff())
        self.assertEqual(gate["eligible"], [])
        self.assertRegex(gate["blocked"]["q1"], r"observation: the requested task has no passed readiness receipt: the plan names `caller-runtime`.*"
                                                r"no mapping for it \(its tasks: `landed-tests` at `tests-run`\)")
        gate = self.gate(self.handoff(serves=[self.mapped()]))
        self.assertEqual((gate["eligible"], gate["blocked"]), (["q1", "c1"], {}))
        self.assertEqual(gate["prepared"]["observation"]["receiptKey"], KEYS["landed-tests"])
        served = {"planTask": "caller-runtime", "task": "landed-tests", "by": MAPPING["by"], "why": MAPPING["why"]}
        self.assertEqual((gate["prepared"]["observation"]["servedBy"], gate["routeServedBy"]), (served, served), "the role's task and the route's alike")
        # The job that runs the plan takes the mapped task as the route's.
        self.assertEqual(project_evidence.route_task(plan(), self.handoff(serves=[self.mapped()]))["task"], "landed-tests")
        self.assertIsNone(project_evidence.route_task(plan(), self.handoff()))
        # A mapping is `setup.py map`'s record beside the setup's request. The same words written into a handoff by
        # hand, in the case's folder, where any phase lands files, are no mapping: the gate refuses them by name.
        gate = self.gate(self.handoff(serves=[MAPPING]))
        self.assertEqual(gate["eligible"], [])
        self.assertRegex(gate["blocked"]["q1"], r"the mapping of the plan's task `caller-runtime` to `landed-tests` names no record of its own")
        self.assertRegex(self.gate(self.handoff(serves=[{**self.mapped(), "why": "another reason"}]))["blocked"]["q1"], "differs from its record")
        # The review names a mapping it rests on.
        said = "\n".join(project_review.setup_mappings({"setup": {"serves": [self.mapped()]}}))
        self.assertIn("The plan's task `caller-runtime` is served by the setup's `landed-tests`", said)
        self.assertIn("Mapped by a setup run, 2026-12-04T12:00:00Z: the template's step with the runtime closure", said)
        self.assertEqual(project_review.setup_mappings({"setup": {"tasks": []}}), [])

    def test_a_separate_task_of_the_plans_name_passes_as_before_with_nothing_new_in_the_gates_answer(self):
        # Jackson Core #1698's setup: the template's step again under the plan's name, at the level builds.
        self.receipt("caller-runtime", "builds")
        gate = self.gate(self.handoff(("landed-tests", "caller-runtime")))
        self.assertEqual((gate["eligible"], gate["roleStops"]), (["q1", "c1"], {}))
        self.assertEqual(sorted(gate["prepared"]["observation"]), ["jobReceiptSha256", "receiptKey", "requested", "resolved", "revisions"])
        self.assertEqual(gate["prepared"]["observation"]["receiptKey"], KEYS["caller-runtime"])

    def test_a_mapping_whose_receipt_falls_short_of_the_roles_level_is_refused_by_the_receipt_not_the_setups_word(self):
        # The handoff's row says tests-run with everything; the receipt on file keeps no runtime closure, and the route
        # names a module, so the proof job would take the caller's class path from that receipt.
        self.receipt("landed-tests", "tests-run", tests=40, runtime=False)
        gate = self.gate(self.handoff(serves=[self.mapped()]), plan(module="library"))
        self.assertEqual(gate["eligible"], [])
        self.assertRegex(gate["blocked"]["q1"], r"the plan's task `caller-runtime` is mapped to `landed-tests`, which does not meet the role: "
                                                r"its receipt keeps no runtime closure at the fix and the parent")
        # A library with one archive a side runs without a closure: the same mapping is not refused for the lack of one.
        self.assertEqual(self.gate(self.handoff(serves=[self.mapped()]))["eligible"], ["q1", "c1"])
        # A role that runs the upstream tests is not met by a receipt at the level builds, whatever the handoff says.
        tests = plan()
        tests["environments"]["upstream-test"] = {"task": "upstream", "match": "compatible", "version": "21"}
        tests["claims"][0]["requiresRoles"] = ["upstream-test"]
        tests["claims"][1]["requiresRoles"] = ["observation"]
        self.receipt("landed-tests", "tests-run", tests=40, runtime=True)
        self.receipt("caller-runtime", "builds")
        handoff = self.handoff(("landed-tests", "caller-runtime"), serves=[self.mapped("upstream", "caller-runtime", why="w")])
        handoff["tasks"][1]["level"] = "tests-run"
        gate = self.gate(handoff, tests)
        self.assertRegex(gate["roleStops"]["upstream-test"], r"mapped to `caller-runtime`, which does not meet the role: its receipt is at the level `builds`, "
                                                             r"and the role needs `tests-run`")
        self.assertEqual(gate["eligible"], ["c1"])
        # A mapped task with no receipt on file at all meets nothing.
        (self.root / "verification/readiness/receipts" / f"{KEYS['landed-tests']}.json").unlink()
        self.assertRegex(self.gate(self.handoff(serves=[self.mapped()]))["blocked"]["q1"], "which does not meet the role: it has no ready receipt")

    def test_a_task_under_the_plans_own_name_is_held_to_the_role_and_expands_copy_to_the_runtime_closure_too(self):
        # The plan's own name for the role that runs the upstream tests, on a task at the level builds: the gate
        # returned it unchecked until the review of 2026-12-04, and nothing downstream noticed.
        tests = plan()
        tests["environments"]["upstream-test"] = {"task": "landed-tests", "match": "compatible", "version": "21"}
        tests["claims"][0]["requiresRoles"] = ["upstream-test"]
        tests["claims"][1]["requiresRoles"] = ["observation"]
        self.receipt("landed-tests", "builds")
        self.receipt("caller-runtime", "builds")
        gate = self.gate(self.handoff(("landed-tests", "caller-runtime")), tests)
        self.assertEqual(gate["eligible"], ["c1"])
        self.assertRegex(gate["roleStops"]["upstream-test"], r"upstream-test: the task `landed-tests` does not meet the role: its receipt is at the level `builds`")
        # The route names a module. The task written for the plan under its own name is not asked for a runtime
        # closure; `expand`'s copy of the template's step under that name (`fromPlan` in the handoff) is.
        module = plan(module="library")
        handoff = self.handoff(("landed-tests", "caller-runtime"))
        self.assertEqual(self.gate(handoff, module)["eligible"], ["q1", "c1"])
        handoff["tasks"][1]["fromPlan"] = True
        gate = self.gate(handoff, module)
        self.assertEqual(gate["eligible"], [])
        self.assertRegex(gate["blocked"]["q1"], r"the task `caller-runtime` does not meet the role: its receipt keeps no runtime closure")
        self.receipt("caller-runtime", "builds", runtime=True)
        self.assertEqual(self.gate(handoff, module)["eligible"], ["q1", "c1"])


class Revisions(Checkout):
    def test_a_foreign_invocation_cannot_cost_the_worktree_its_registration(self):
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        import claim_events
        from test_factory_events import History

        project_evidence.write(self.directory / "comparison.json", dict(PAIR, submittedAt="2026-12-10T00:00:00Z"))
        history = History(self.root)
        def local(rows):
            if any("elsewhere" in r["inputs"] for r in rows):
                raise ValueError("unknown input")
            return history.append(rows)

        with unittest.mock.patch.dict(os.environ, ITL_EVENT_CLI="/unused", ITL_EVENT_INVOCATION="elsewhere",
                                      ITL_EVENT_INPUT=""), unittest.mock.patch.object(
                claim_events.Events, "append", side_effect=local), unittest.mock.patch.object(
                claim_events.Events, "lookup", return_value={}), redirect_stderr(StringIO()) as err, redirect_stdout(StringIO()):
            self.assertEqual(project_plan.main(["check", URL], self.root), 0)
            self.assertIn("plan action unconfirmed", err.getvalue())
        report, = claim_events.claims(history.rows.values())
        self.assertEqual(report["actions"], [])
        self.assertEqual([c["claim"] for c in report["claims"]], ["q1", "c1"])

    def test_timed_out_plan_action_does_not_attempt_an_unguarded_registration(self):
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        import subprocess
        import claim_events

        project_evidence.write(self.directory / "comparison.json", dict(PAIR, submittedAt="2026-12-10T00:00:00Z"))
        with unittest.mock.patch.dict(os.environ, ITL_EVENT_CLI="/unused", ITL_EVENT_INVOCATION="step",
                                      ITL_EVENT_START="pin", ITL_EVENT_INPUT=""), \
                unittest.mock.patch.object(claim_events.Events, "lookup", return_value={}), \
                unittest.mock.patch("subprocess.run", side_effect=subprocess.TimeoutExpired("private", 5)) as cli, \
                redirect_stderr(StringIO()) as err, redirect_stdout(StringIO()):
            self.assertEqual(project_plan.main(["check", URL], self.root), 0)
        cli.assert_called_once()
        self.assertGreater(cli.call_args.kwargs["timeout"], 0)
        self.assertEqual(cli.call_args.args[0][-3:], ["--launch", "step", "pin"])
        self.assertIn("plan history gap (TimeoutError)", err.getvalue())
        self.assertNotIn("private", err.getvalue())

    def test_plan_blocker_survives_import_but_only_a_check_records_the_stop(self):
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        import claim_events
        import client_events
        import factory_events
        from test_factory_events import History

        project_evidence.write(self.directory / "comparison.json", dict(PAIR, submittedAt="2026-12-10T00:00:00Z"))
        document = plan()
        document["claims"].pop()  # the control would be required after the blocker
        reason = "a private setup detail"
        self.write_plan(dict(document, blocker=reason))
        history = History(self.root)
        group = factory_events.Group(history)
        registration = factory_events.Java(self.root, self.directory, plan_only=True)
        registration.register(group)
        group.flush()
        report, = claim_events.claims(history.rows.values())
        self.assertEqual(report["actions"], [])
        self.assertEqual(report["revisions"][0]["firstBlockerSha256"], sha(reason.encode()))
        context = group.add(client_events.SOURCE, "attempt", "ContextSelected",
                            dict(invocation="step", session="same", attempt="attempt"), "step")
        group.flush()
        with unittest.mock.patch.dict(os.environ, ITL_EVENT_CLI="/unused", ITL_EVENT_INVOCATION="step",
                                      ITL_EVENT_INPUT=context), unittest.mock.patch.object(
                claim_events, "Events", return_value=history), redirect_stderr(StringIO()) as err:
            for _ in range(2):
                with redirect_stdout(StringIO()) as out:
                    self.assertEqual(project_plan.main(["check", URL], self.root), 0)
                self.assertEqual(json.loads(out.getvalue())["firstBlocker"], reason)
            self.assertEqual(err.getvalue(), "")
            before = dict(history.rows)
            self.write_plan(document)
            self.assertEqual(project_plan.main(["check", URL], self.root), 2)
            self.assertEqual(history.rows, before)
        self.assertNotIn(reason, json.dumps(history.rows))
        rows = list(history.rows.values())
        action, = claim_events.claims(rows)[0]["actions"]
        self.assertEqual(action["kind"], "PlanCheckBlocked")
        self.assertEqual(action["blocker"], registration.blocker)
        self.assertEqual(action["selection"], context)
        turn, = factory_events.job_activity(rows)[0]
        self.assertEqual(turn["planActions"][0]["firstBlockerSha256"], sha(reason.encode()))
        with self.assertRaisesRegex(ValueError, "registered blocker"):
            claim_events.claims([row for row in rows if row["id"] != registration.blocker])

    def test_plan_check_and_amendments_precede_setup_and_keep_a_reversion(self):
        from contextlib import redirect_stdout
        from io import StringIO
        import claim_events
        import client_events
        import factory_events
        project_evidence.write(self.directory / "comparison.json", dict(PAIR, submittedAt="2026-12-10T00:00:00Z"))
        history = {}

        def append(rows):
            for row in rows:
                ref = claim_events.identity(row["source"], row["key"])
                item = dict(row, id=ref)
                self.assertEqual(history.setdefault(ref, item), item)
            return []

        action = dict(phase="domain", run="one", what="description", why="private reason")
        changed = plan()
        changed["claims"][0]["statement"] = "the caller returns 3"
        def attempt(number):
            group = factory_events.Group(None)
            ref = group.add(client_events.SOURCE, str(number), "ContextSelected",
                            dict(session="one", invocation="step", attempt=str(number)), "step")
            append(group.rows)
            os.environ["ITL_EVENT_INPUT"] = ref
            return ref

        with unittest.mock.patch.dict(os.environ, ITL_EVENT_CLI="/trusted/itl", ITL_EVENT_INVOCATION="step"), \
                unittest.mock.patch.object(claim_events.Events, "lookup", return_value=history), \
                unittest.mock.patch.object(claim_events.Events, "append", side_effect=append), redirect_stdout(StringIO()):
            self.assertEqual(project_plan.main(["show", URL], self.root), 0)
            project_plan.revise(self.root, PAIR, changed, **action, dry_run=True)
            self.assertFalse(history)
            first = attempt(1)
            self.assertEqual(project_plan.main(["check", URL], self.root), 0)
            initial, = claim_events.claims(history.values())
            self.assertEqual(initial["actions"][0]["invocation"], "step")
            self.assertEqual([c["claim"] for c in initial["claims"]], ["q1", "c1"])
            project_evidence.write(self.directory / "runs/job/execution.json",
                                   dict(rows=[dict(claim="q1", kind="finite")]))
            second = attempt(2)
            project_plan.revise(self.root, PAIR, changed, **action)
            project_plan.revise(self.root, PAIR, plan(), **action)
            # Recover interruption after writing the revision, before replacing plan.json.
            self.write_plan(changed)
            project_plan.revise(self.root, PAIR, plan(), **action)
        self.assertFalse((self.directory / "handoff.json").exists())
        restored, amended = claim_events.claims(history.values())
        self.assertEqual([r["revision"] for r in restored["revisions"]], [0, 2])
        self.assertEqual([r["kind"] for r in restored["actions"]], ["PlanChecked", "PlanRevisionApplied"])
        turns, _ = factory_events.job_activity(list(history.values()))
        self.assertEqual([t["selection"] for t in turns], [first, second])
        check, = turns[0]["planActions"]
        change, revert = turns[1]["planActions"]
        self.assertEqual([a["revision"] for a in (check, change, revert)], [0, 1, 2])
        self.assertEqual([check["registration"], revert["registration"]], [r["event"] for r in restored["revisions"]])
        self.assertEqual(check["claims"], revert["claims"])
        self.assertNotEqual(change["claims"], revert["claims"])
        self.assertEqual(restored["claims"], initial["claims"])
        self.assertEqual(amended["claims"][0]["statement"], changed["claims"][0]["statement"])
        self.assertEqual(amended["revisions"][0]["evidenceSeen"], ["job"])
        self.assertNotIn("private reason", json.dumps(history))

    def test_job_refuses_class_pins_present_only_on_the_public_readback(self):
        document = plan()
        pins = {side: {"PublicCaller": sha(side.encode())} for side in ("parent", "fix")}
        project_evidence.write(self.root / "public/comparison.json",
                               {"questions": [{"id": "q1", "preparedClasses": pins}, {"id": "c1"}]})
        self.receipt("caller-runtime", "builds", runtime=True)
        project_evidence.write(self.directory / "handoff.json", self.handoff(("caller-runtime",)))
        pair = {**PAIR, "submittedAt": "2026-12-11T00:00:00Z"}
        # Historical publication can still read and grade the registration as it stood.
        self.assertEqual(project_evidence.registered_plan(self.directory, PAIR), document)
        with self.assertRaisesRegex(project_pr.Problem, "q1.*preparedClasses"):
            project_evidence.job_manifest(self.root, pair)
        document["claims"][0]["preparedClasses"] = pins
        self.write_plan(document)
        with unittest.mock.patch.object(project_evidence, "work_key", return_value="bound-key"):
            spec = project_evidence.job_manifest(self.root, pair)
        self.assertEqual(spec["rows"][0]["override"]["projectWork"]["key"], "bound-key")

    def test_generation_check_reports_bad_control_references_and_missing_or_changed_runtime(self):
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        from project_routing import digest as routing_digest

        document = plan()
        decision = {"schema": "project-routing/v1", "url": URL, "revisions": document["revisions"],
                    "decision": "build-proof", "rows": [{"id": "api"}]}
        pair = {**PAIR, "submittedAt": "2026-12-10T00:00:00Z", "routingSha256": routing_digest(decision)}
        project_evidence.write(self.directory / "routing.json", decision)
        project_evidence.write(self.directory / "comparison.json", pair)
        document["routingSha256"] = pair["routingSha256"]
        runtime = b'{"deployments":{"pins":{}},"sha256":{}}'
        document["route"]["runtimeSha256"] = sha(runtime)
        document["claims"].append({**document["claims"][1], "id": "c2", "statement": "the second control returns 1"})
        for row in document["claims"]:
            row.update(subjectId="api", falsifier="a different return", control="q1")
        self.write_plan(document)

        def check():
            output = StringIO()
            with redirect_stderr(output), redirect_stdout(output):
                status = project_plan.main(["check", URL], root=self.root)
            return status, output.getvalue()

        status, reason = check()
        self.assertEqual(status, 2)
        self.assertIn("q1 -> 'q1', c1 -> 'q1'", reason)
        self.assertIn("Registered controls: c1", reason)
        for row in document["claims"]:
            row["control"] = "c2" if row["id"] == "c1" else "c1"
        self.write_plan(document)
        self.assertIn("missing registered public runtime at public/runtime.json", check()[1])
        target = self.root / "public/runtime.json"
        target.parent.mkdir()
        target.write_bytes(runtime + b"\n")
        self.assertIn("differs from the registered runtimeSha256", check()[1])
        target.write_bytes(runtime)
        status, output = check()
        self.assertEqual(status, 0)
        self.assertEqual([q["id"] for q in json.loads(output)["questions"]], ["q1", "c1", "c2"])

    def revise(self, successor, **said):
        return project_plan.revise(self.root, PAIR, successor, **{"phase": "setup", "run": "pr-library-7-brief-setup", "what": "names the task the setup prepared",
                                                                  "why": "the template's task keeps the runtime closure", "at": "2026-12-04T12:00:00Z", **said})

    def test_a_setup_that_revises_the_plan_to_name_its_own_task_passes_with_the_frozen_plan_kept_and_the_revision_named_in_the_review(self):
        frozen = (self.directory / "plan.json").read_bytes()
        self.assertEqual(self.gate(self.handoff())["eligible"], [])
        record = self.revise(project_plan.renamed(plan(), {"caller-runtime": "landed-tests"}))
        self.assertEqual((record["revision"], record["by"], sorted({c["kind"] for c in record["changes"]})),
                         (1, {"phase": "setup", "run": "pr-library-7-brief-setup"}, ["task"]))
        self.assertNotIn("evidence", record)
        # The frozen plan is kept byte for byte, the successor is the plan in force, and the chain says which follows which.
        self.assertEqual((self.directory / "plan-revisions/frozen.json").read_bytes(), frozen)
        self.assertEqual(project_plan.frozen(self.directory), plan())
        self.assertEqual(json.loads((self.directory / "plan.json").read_text())["environments"]["observation"]["task"], "landed-tests")
        state = project_plan.in_force(self.directory)
        self.assertEqual((state["revision"], state["frozenSha256"], state["planSha256"]), (1, sha(frozen), sha((self.directory / "plan.json").read_bytes())))
        self.assertEqual(project_evidence.registered_plan(self.directory, PAIR)["route"]["setupTask"], "landed-tests")
        # The gate follows the latest revision: the setup's own task now has the plan's name.
        gate = self.gate(self.handoff())
        self.assertEqual((gate["eligible"], gate["blocked"]), (["q1", "c1"], {}))
        # The published review names the revision in force, who made it and why, and links the frozen plan.
        said = "\n".join(project_review.plan_revisions({"planRevision": state}))
        self.assertIn("**Plan in force: revision 1** of the plan the generate stage froze", said)
        self.assertIn("[Plan as frozen](plan-revisions/frozen.json)", said)
        self.assertIn("Revision 1, by the setup phase (`pr-library-7-brief-setup`), 2026-12-04T12:00:00Z: names the task the setup prepared", said)
        self.assertNotIn("Made after results", said)
        self.assertEqual(project_review.plan_revisions({}), [])

    def test_the_level_check_applies_to_a_task_the_plan_was_revised_to_name(self):
        self.receipt("landed-tests", "tests-run", tests=40, runtime=False)
        self.write_plan(plan(module="library"))
        self.revise(project_plan.renamed(plan(module="library"), {"caller-runtime": "landed-tests"}))
        gate = self.gate(self.handoff())
        self.assertRegex(gate["blocked"]["q1"], r"the plan was revised to name the task `landed-tests`, which does not meet the role: its receipt keeps no runtime closure")

    def test_which_names_a_revision_gave_is_read_from_the_plans_and_a_record_that_misstates_its_changes_is_refused(self):
        job_setup = project_evidence.job_setup
        # A role dropped in one revision and added back in the next under the task the setup prepared: no single
        # record calls it a rename, and the name is a revision's all the same.
        self.write_plan(plan(module="library"))
        without = plan(module="library")
        del without["environments"]["observation"]
        self.revise(without, what="drops the observation", why="w")
        back = json.loads(json.dumps(without))
        back["environments"]["observation"] = {"task": "landed-tests", "match": "compatible", "version": "21"}
        self.revise(back, what="observes on the landed tests' task", why="w")
        self.assertEqual(job_setup.revision_named(self.directory), {"landed-tests"})
        self.assertEqual(project_environment.revised_names(self.root, PAIR), {"landed-tests"})
        # A record's own account of what it changed is recomputed from the two plans it stands between: one that
        # calls a changed prediction a renamed task is refused wherever the plan is read.
        folder = self.directory / "plan-revisions"
        record = json.loads((folder / "2.json").read_text())
        record["changes"] = [{"kind": "task", "path": "environments.observation.task", "from": None, "to": "landed-tests"}]
        (folder / "2.json").write_text(json.dumps(record))
        with self.assertRaisesRegex(project_pr.Problem, "revision 2 of the plan does not say what it changed"):
            project_evidence.registered_plan(self.directory, PAIR)
        with self.assertRaisesRegex(project_pr.Problem, "revision 2 of the plan does not say what it changed"):
            project_plan.in_force(self.directory)

    def test_a_revision_of_a_prediction_made_after_its_evidence_is_labelled(self):
        changed = plan()
        changed["claims"][0]["falsifier"] = "it returns 3"
        early = project_plan.revise(self.root, PAIR, changed, phase="domain", run="pr-library-7-brief", what="a sharper falsifier", why="w", dry_run=True)
        self.assertEqual((early["registers"], early["evidence"]), (["q1"], {"seen": [], "afterEvidence": False}))
        self.assertFalse((self.directory / "plan-revisions").exists())
        # A result for q1 is collected, under the plan as frozen.
        run = self.directory / "runs/20261204-120000-made-up-review-01234567"
        run.mkdir(parents=True)
        (run / "execution.json").write_text(json.dumps({"planSha256": sha((self.directory / "plan.json").read_bytes()),
                                                        "rows": [{"claim": "q1", "side": "fix", "kind": "finite"}, {"claim": "c1", "side": "fix", "kind": "open"}]}))
        record = self.revise(changed, phase="domain", run="pr-library-7-brief", what="a sharper falsifier", why="the first one could not fail")
        self.assertEqual(record["evidence"], {"seen": [{"run": run.name, "planSha256": record["previousSha256"], "claims": ["q1"]}], "afterEvidence": True})
        state = project_plan.in_force(self.directory)
        self.assertEqual((state["revisions"][0]["afterEvidence"], state["revisions"][0]["kinds"]), (True, ["prediction"]))
        self.assertIn("**Made after results were collected** for what it registers (`20261204-120000-made-up-review-01234567`)",
                      "\n".join(project_review.plan_revisions({"planRevision": state})))
        self.assertIn("LABELLED", project_plan.shown(state))
        # The control's row is one the gate withheld (open, with no receipt): it had no result, and a revision of it,
        # made now, is a registration before its evidence.
        control = json.loads(json.dumps(changed))
        control["claims"][1]["statement"] = "the unchanged caller returns 0 for every input of the fixture"
        second = self.revise(control, phase="domain", run="pr-library-7-brief", what="widens the control", why="w")
        self.assertEqual((second["revision"], second["registers"], second["evidence"]["afterEvidence"], second["previousSha256"]), (2, ["c1"], False, record["planSha256"]))
        self.assertEqual(project_plan.frozen(self.directory), plan())
        self.assertEqual(project_plan.in_force(self.directory)["revision"], 2)

    def test_a_strict_attempts_verdict_and_a_caller_targets_receipt_are_results_and_a_withheld_row_is_not(self):
        # What jsoup #2615's two collected attempts hold for its formal claim: open rows, each with the receipt of the
        # checker's attempt and the JVM's readbacks, from which the review says "refuted" or "matched". Until the
        # review of 2026-12-04 only `finite` and `target` rows counted, and a revision after them was "before evidence".
        run = self.directory / "runs/20261204-120000-made-up-review-01234567"
        run.mkdir(parents=True)
        rows = [{"claim": "q1", "side": "fix", "kind": "open", "blocker": "the checker met a gap", "receipt": f"runs/{run.name}/native-fix.json"},
                {"claim": "c1", "side": "fix", "kind": "open", "blocker": "observation: withheld at admission"},
                {"claim": "q2", "side": "fix", "kind": "caller-target", "execution": "e1"}]
        (run / "execution.json").write_text(json.dumps({"planSha256": "p", "rows": rows}))
        self.assertEqual([project_plan.is_evidence(r) for r in rows], [True, False, True])
        self.assertEqual(project_plan.evidence_seen(self.directory, ["q1"]), [{"run": run.name, "planSha256": "p", "claims": ["q1"]}])
        self.assertEqual(project_plan.evidence_seen(self.directory, ["c1"]), [])
        self.assertEqual(project_plan.evidence_seen(self.directory, ["*"])[0]["claims"], ["q1", "q2"])
        changed = plan()
        changed["claims"][0]["expected"] = {"fix": {"return": 3}}
        record = self.revise(changed, phase="domain", run="pr-library-7-brief", what="expects 3", why="w")
        self.assertTrue(record["evidence"]["afterEvidence"])

    def test_the_publisher_labels_a_registration_that_a_collected_attempt_precedes_whatever_its_record_says(self):
        # The revision is made in a workspace the result has not reached: its record says "before evidence".
        changed = plan()
        changed["claims"][0]["expected"] = {"fix": {"return": 3}}
        record = self.revise(changed, phase="domain", run="pr-library-7-brief", what="expects 3", why="w", at="2026-12-04T12:00:00Z")
        self.assertFalse(record["evidence"]["afterEvidence"])
        state = project_plan.in_force(self.directory)
        self.assertNotIn("afterEvidence", state["revisions"][0])
        # The publisher has the attempt, which finished an hour before the revision, and one that finished after it.
        for name in ("early", "late"):
            run = self.directory / "runs" / name
            run.mkdir(parents=True)
            (run / "execution.json").write_text(json.dumps({"planSha256": record["previousSha256"], "rows": [{"claim": "q1", "side": "fix", "kind": "finite"}]}))
        attempts = [{"job": "early", "finishedAt": "2026-12-04T11:00:00+00:00"}, {"job": "late", "finishedAt": "2026-12-04T13:00:00+00:00"}, {"job": "pending"}]
        labelled = project_plan.labelled_at_publication(self.directory, state, attempts)["revisions"][0]
        self.assertEqual((labelled["afterEvidence"], labelled["evidenceSeen"], labelled["labelledAtPublication"]), (True, ["early"], True))
        self.assertIn("**Made after results were collected** for what it registers (`early`)",
                      "\n".join(project_review.plan_revisions({"planRevision": {**state, "revisions": [labelled]}})))
        # With only the later attempt, nothing is added; and a label a record carries is never taken away.
        self.assertNotIn("afterEvidence", project_plan.labelled_at_publication(self.directory, state, attempts[1:])["revisions"][0])

    def test_an_attempt_made_under_an_earlier_plan_is_graded_against_that_plan_in_the_review(self):
        # The frozen plan predicts 2 at the fix. The first attempt observes 3: an unexpected difference. The domain
        # phase then revises the prediction to 3 (labelled), and the next attempt matches. The first attempt's
        # grade against the plan it ran under stays on the page.
        first = plan()
        first["claims"][0]["expected"] = {"fix": {"return": "2"}}
        self.write_plan(first)
        frozen_sha = sha((self.directory / "plan.json").read_bytes())
        out = self.directory / "runs/first"
        out.mkdir(parents=True)
        (out / "runtime.json").write_text("{}")
        observations = {"runtimeSha256": sha(b"{}"), "deployments": {"pins": {"observations": [{"id": "q1", "side": "fix", "outcome": {"return": "3"}},
                                                                                              {"id": "c1", "side": "fix", "outcome": {"return": "0"}}]}}}
        (out / "observations.json").write_text(json.dumps(observations))
        raw = {"job": "first", "planSha256": frozen_sha, "observations": True, "classpath": {"pins": {}},
               "rows": [{"claim": "q1", "side": "fix", "kind": "finite", "outcome": {"return": "3"}}, {"claim": "c1", "side": "fix", "kind": "finite", "outcome": {"return": "0"}},
                        {"claim": "q1", "side": "parent", "kind": "open", "blocker": "b"}]}
        passed = {"status": "passed", "fulfillment": {"state": "fulfilled"}}
        self.assertEqual(project_plan.kept_plans(self.directory), {}, "a plan that was never revised keeps no earlier plan")
        revised = json.loads(json.dumps(first))
        revised["claims"][0]["expected"] = {"fix": {"return": "3"}}
        self.revise(revised, phase="domain", run="pr-library-7-brief", what="expects 3", why="the observation")
        kept = project_plan.kept_plans(self.directory)
        self.assertEqual({v["revision"] for v in kept.values()}, {0, 1})
        graded = project_review.graded_under(self.directory, raw, out, kept, passed)
        self.assertEqual((graded["revision"], graded["planSha256"]), (0, frozen_sha))
        self.assertEqual([(r["claim"], r["side"], r["conclusion"]) for r in graded["rows"]], [("q1", "fix", "unexpected difference"), ("c1", "fix", "observed only")])
        self.assertIn("not checked again here", graded["basis"])
        said, = [line for line in project_review.graded_lines({"job": "first", "gradedAgainst": graded}) if line]
        self.assertIn("Attempt `first` ran under the plan as frozen, and is graded against it: `q1` at the fix: unexpected difference "
                      "(observed {\"return\": \"3\"}); the other 1 of its 2 finite observation(s) do not contradict that plan.", said)
        self.assertEqual(project_review.graded_lines({"job": "second"}), [])
        # An attempt that did not pass, one with no observations, and one under a plan this comparison never kept are not graded.
        self.assertIsNone(project_review.graded_under(self.directory, raw, out, kept, {"status": "failed"}))
        self.assertIsNone(project_review.graded_under(self.directory, {**raw, "planSha256": "0" * 64}, out, kept, passed))
        self.assertIsNone(project_review.graded_under(self.directory, {**raw, "observations": False}, out, kept, passed))

    def test_each_kind_of_change_is_named_and_what_serves_the_plan_is_no_registration(self):
        new = plan("landed-tests")
        new["environments"]["observation"]["version"] = "25"
        new["environments"]["compile"] = {"task": "landed-tests", "match": "compatible", "version": "21"}
        new["route"]["runtimeSha256"] = "5" * 64
        new["claims"].append({"id": "q2", "role": "variation", "statement": "a deeper observation", "domain": "d", "basis": "b"})
        new["claims"][0]["requiresRoles"] = ["observation"]
        kinds = {(c["kind"], c["path"]) for c in project_plan.changes(plan(), new)}
        self.assertEqual(kinds, {("task", "route.setupTask"), ("task", "environments.observation.task"), ("environment", "environments.observation"),
                                 ("environment", "environments.compile"), ("observation", "route.runtimeSha256"), ("question", "claims.q2"),
                                 ("check", "claims.q1.requiresRoles")})
        self.assertEqual(project_plan.registers(project_plan.changes(plan(), new)), ["q1", "q2"])
        # What serves the plan is not a registration: a task's name, an environment, where the caller and its
        # runtime are, the plan's own description of itself.
        serving = plan("landed-tests")
        serving["route"].update(asset="elsewhere", module="library", provider="library.jar")
        serving["summary"] = "said better"
        self.assertEqual(project_plan.registers(project_plan.changes(plan(), serving)), [])

    def test_a_change_to_how_a_claim_is_checked_is_a_registration_and_so_is_one_this_file_does_not_know(self):
        # What the review of 2026-12-04 found recorded as `observation`, `task` or `other`, with no label: each
        # decides the conclusion. The strict attempt replays the inputs the plan lists, and reports "refuted by
        # original JVM" when one returns false: cutting the list to the inputs that pass turns that into "matched".
        strict = plan()
        strict["route"]["formalAttempt"] = {"claim": "q1", "entry": "Caller#run(int)", "assume": "n >= 1 && n <= 16", "assert": "result",
                                            "replay": {"main": "Caller", "inputs": [["1"], ["8"], ["16"]]}}
        narrowed = json.loads(json.dumps(strict))
        narrowed["route"]["formalAttempt"].update(assume="n >= 1 && n <= 2", replay={"main": "Caller", "inputs": [["1"]]})
        found = project_plan.changes(strict, narrowed)
        self.assertEqual(([(c["kind"], c["path"], c.get("claim")) for c in found], project_plan.registers(found)), ([("check", "route.formalAttempt", "q1")], ["q1"]))
        for path, edit, registered in (
                ("claims.q1.tasks", lambda p: p["claims"][0].update(tasks={"parent": "T-easy", "fix": "T-easy-fix"}), ["q1"]),
                ("claims.q1.deployment", lambda p: p["claims"][0].update(deployment="another"), ["q1"]),
                ("claims.q1.requiresRoles", lambda p: p["claims"][0].update(requiresRoles=["compile"]), ["q1"]),
                ("verificationBatch", lambda p: p.update(verificationBatch={"name": "another-proof", "row": "review"}), ["*"]),
                ("reuse", lambda p: p.update(reuse={"from": "an earlier assessment"}), ["*"]),
                ("route.kind", lambda p: p["route"].update(kind="numbered-target"), ["*"]),
                ("route.qualification", lambda p: p["route"].update(qualification="weaker"), ["*"]),
                ("a-key-nobody-knows", lambda p: p.update({"a-key-nobody-knows": 1}), ["*"])):
            changed = json.loads(json.dumps(strict))
            edit(changed)
            found = project_plan.changes(strict, changed)
            self.assertEqual(([(c["kind"], c["path"]) for c in found], project_plan.registers(found)), ([("check", path)], registered), path)
        found = project_plan.changes(strict, {**strict, "controlCrossChecks": {"c1": []}})
        self.assertEqual(([c["kind"] for c in found], project_plan.registers(found)), (["control"], ["*"]))
        # Such a revision made after a result for the claim is labelled, like a revised prediction.
        self.write_plan(strict)
        run = self.directory / "runs/20261204-120000-made-up-review-01234567"
        run.mkdir(parents=True)
        (run / "execution.json").write_text(json.dumps({"planSha256": "p", "rows": [{"claim": "q1", "side": "fix", "kind": "open", "blocker": "a gap",
                                                                                     "receipt": f"runs/{run.name}/native-fix.json"}]}))
        record = self.revise(narrowed, phase="domain", run="pr-library-7-brief", what="replays one input", why="w")
        self.assertEqual((record["registers"], record["evidence"]["afterEvidence"]), (["q1"], True))
        self.assertIn("LABELLED", project_plan.shown(project_plan.in_force(self.directory)))

    def test_what_the_plan_is_about_cannot_change_and_a_revision_changes_something(self):
        for key, value in (("url", "https://github.com/made-up/library/pull/8"), ("revisions", {"parent": FIX, "fix": PARENT}), ("routingSha256", "1" * 64)):
            with self.assertRaisesRegex(project_pr.Problem, f"a revision does not change the plan's `{key}`"):
                project_plan.changes(plan(), {**plan(), key: value})
        with self.assertRaisesRegex(project_pr.Problem, "nothing to revise"):
            self.revise(plan())
        with self.assertRaisesRegex(project_pr.Problem, "register each material claim once"):
            self.revise({**plan(), "claims": []})
        with self.assertRaisesRegex(project_pr.Problem, "the plan names no task 'gone'"):
            project_plan.renamed(plan(), {"gone": "landed-tests"})
        self.assertFalse((self.directory / "plan-revisions").exists())

    def test_a_revised_plan_changed_in_place_is_refused_where_the_registered_plan_is_read(self):
        # What this shows is the chain's check, in `registered_plan` and `in_force` (the gates, the handoff, the
        # review). The worker reads plan.json itself: its work key, not the chain, is what binds a job to its plan.
        revised = project_plan.renamed(plan(), {"caller-runtime": "landed-tests"})
        self.revise(revised)
        edited = json.loads((self.directory / "plan.json").read_text())
        edited["summary"] = "edited in place"
        self.write_plan(edited)
        with self.assertRaisesRegex(project_pr.Problem, "plan.json is not the plan its revision 1 left"):
            project_evidence.registered_plan(self.directory, PAIR)
        # The frozen plan kept and no revision after it: plan.json is that plan, or it was edited in place. (Until the
        # review of 2026-12-04 this read as "revision 0", with the edited plan's digest given as the frozen one.)
        (self.directory / "plan-revisions/1.json").unlink()
        (self.directory / "plan-revisions/1.plan.json").unlink()
        with self.assertRaisesRegex(project_pr.Problem, "plan.json is not the plan kept as frozen"):
            project_plan.in_force(self.directory)
        with self.assertRaisesRegex(project_pr.Problem, "plan.json is not the plan kept as frozen"):
            project_evidence.registered_plan(self.directory, PAIR)
        self.write_plan(plan())
        self.assertEqual(project_plan.in_force(self.directory)["revision"], 0)
        # A plan that was never revised is read as before, whatever was done to it: nothing anchors it (project_plan.py).
        self.write_plan(edited)
        shutil.rmtree(self.directory / "plan-revisions")
        self.assertEqual(project_evidence.registered_plan(self.directory, PAIR)["summary"], "edited in place")
        self.assertEqual(project_plan.in_force(self.directory)["revision"], 0)

    def test_a_revise_that_was_interrupted_leaves_the_plan_readable_and_is_finished_by_the_next(self):
        # Interrupted after the successor's plan was kept and before its record: no record names that file.
        folder = self.directory / "plan-revisions"
        folder.mkdir()
        self.assertEqual(project_plan.records(self.directory), [], "an empty folder is a plan that was never revised")
        (folder / "frozen.json").write_bytes((self.directory / "plan.json").read_bytes())
        (folder / "1.plan.json").write_text("{\"an\": \"orphan\"}\n")
        self.assertEqual(project_plan.in_force(self.directory)["revision"], 0)
        self.assertEqual(project_evidence.registered_plan(self.directory, PAIR), plan())
        record = self.revise(project_plan.renamed(plan(), {"caller-runtime": "landed-tests"}))
        self.assertEqual((record["revision"], project_plan.in_force(self.directory)["revision"]), (1, 1))
        self.assertEqual(sha((folder / "1.plan.json").read_bytes()), record["planSha256"])
        # A numbered file further on is still out of sequence.
        (folder / "3.json").write_text("{}")
        with self.assertRaisesRegex(project_pr.Problem, "not in sequence: 3.json follows a missing revision 2"):
            project_plan.records(self.directory)

    def test_the_command_renames_a_task_and_shows_the_plan_in_force(self):
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out), unittest.mock.patch.object(project_pr, "lookup", lambda *a: PAIR):
            code = project_plan.main(["revise", URL, "--phase", "setup", "--run", "pr-library-7-brief-setup", "--what", "names the task the setup prepared",
                                      "--why", "it keeps the runtime closure", "--rename-task", "caller-runtime=landed-tests"], root=self.root)
            self.assertEqual(code, 0)
            self.assertEqual(project_plan.main(["show", URL], root=self.root), 0)
        self.assertIn("plan in force: revision 1", out.getvalue())
        self.assertEqual(json.loads((self.directory / "plan.json").read_text())["route"]["setupTask"], "landed-tests")


class ASetupLanding(Checkout):
    """The handoff a setup's landing writes (project_evidence.handoff), with the setup's own files stood in."""

    def land(self, ready=("landed-tests",), serves=(), staged=None, *, jdks=(JDK,), routed=False):
        asked, copies = getattr(self, "land_asked", None) or list(ready), getattr(self, "land_copies", set())
        request = {"batch": "made-up", "cases": [{"case": "pr-7", "tasks": [{"name": name, **({"describes": {"fromPlan": {"task": name}}} if name in copies else {})}
                                                                             for name in asked], **({"serves": list(serves)} if serves else {})}]}
        lock = {"state": "pinned", "entries": list(jdks)}
        case = {**request["cases"][0], "jdk": "jdk-21"}
        folder = Path("verification/setups/made-up")
        record = {"ready": [{"case": "pr-7", "task": name, "level": self.receipts[name]["level"], "key": KEYS[name], "operation": f"verification/readiness/{KEYS[name]}.json",
                             "receipt": f"verification/readiness/receipts/{KEYS[name]}.json", "job": {"id": "made-up-job"}, **({"staged": staged} if staged else {})}
                            for name in ready], "withheld": getattr(self, "land_withheld", [])}
        (self.root / folder / "setup-record.json").write_text(json.dumps(record))
        outputs = {f"out/artifacts-{side}.json": json.dumps({"case": "pr-7", "step": side, "revision": {"fix": FIX, "parent": PARENT}[side],
                                                              "jars": [{"name": "library.jar", "sha256": sha(side.encode())}]}).encode() for side in ("fix", "parent")}

        class Output:
            def __init__(self, root, job, result):
                self.outputs, self.receipt, self.raw = outputs, {"status": "passed"}, b"{}"

            def output(self, name):
                return outputs[name]
        operations = [{"case": "pr-7", "task": name, "key": KEYS[name], "operation": {"lock": self.receipts[name].get("lock", {})}}
                      for name in ready]
        patches = [unittest.mock.patch.object(project_evidence, "pinned_setup", lambda *a: (request, lock, case, folder)),
                   unittest.mock.patch.object(project_evidence.job_setup, "planned", return_value=operations),
                   unittest.mock.patch.object(project_evidence.job_setup, "receipt_of", lambda key, entry, view: next(r for r in self.receipts.values() if r["key"] == key)),
                   unittest.mock.patch.object(project_evidence, "JobOutput", Output)]
        if routed:
            patches.append(unittest.mock.patch.object(project_evidence.project_routing, "checked", return_value={"decision": "build-proof"}))
            patches.append(unittest.mock.patch.object(project_evidence, "registered_plan",
                                                       return_value=json.loads((self.directory / "plan.json").read_text())))
        for patch in patches:
            patch.start()
        try:
            return HANDOFF(self.root, PAIR, {"jobs": []})
        finally:
            for patch in patches:
                patch.stop()

    def test_exact_runtime_uses_its_task_tree_and_preserves_the_build_roles(self):
        other = {**JDK, "id": "tool:jdk-25", "path": "~/made-up/jdk-25", "tree": {"sha256": "8" * 64},
                 "release": {"JAVA_VERSION": "25", "JAVA_RUNTIME_VERSION": "25+3", "IMPLEMENTOR": "Made Up"}}
        jdks = (JDK, other)
        (self.root / PAIR["setup"]["request"]).with_name("input-lock.json").write_text(json.dumps({"entries": list(jdks)}))
        request = {"task": "caller-runtime", "match": "exact", "version": "25+3", "vendor": "Made Up"}
        document = plan()
        document["environments"] = {"observation": request, "checker": request,
                                    "compile": {"task": "caller-runtime", "match": "compatible", "version": "21"},
                                    "upstream-test": {"task": "landed-tests", "match": "compatible", "version": "21"}}
        self.write_plan(document)
        for task, level in (("caller-runtime", "builds"), ("landed-tests", "tests-run")):
            receipt = self.receipt(task, level, tests=4)
            receipt["lock"] = {"entries": [jdk["id"] for jdk in jdks]}
            receipt["reads"] = [{"path": jdk["path"], "sha256": jdk["tree"]["sha256"], "verified": True} for jdk in jdks]
            (self.root / f"verification/readiness/receipts/{KEYS[task]}.json").write_text(json.dumps(receipt))
        result = self.land(("caller-runtime", "landed-tests"), jdks=jdks, routed=True)
        self.assertEqual((result["buildJdk"]["id"], result["jdk"]["id"]), (JDK["id"], other["id"]))
        gate = self.gate(result)
        self.assertEqual(gate["blocked"], {})
        self.assertEqual({k: v["resolved"]["version"] for k, v in gate["prepared"].items()},
                         {"observation": "25+3", "checker": "25+3", "compile": "21.0.1+12", "upstream-test": "21.0.1+12"})
        receipt = self.receipts["caller-runtime"]
        receipt["reads"][-1]["sha256"] = "wrong"
        (self.root / f"verification/readiness/receipts/{KEYS['caller-runtime']}.json").write_text(json.dumps(receipt))
        self.assertIn("did not verify", self.gate(result)["roleStops"]["observation"])
        inputs = [jdk["id"] for jdk in jdks]
        self.assertIsNone(project_environment.exact_task_jdk(request, JDK["id"], jdks, inputs[:1]))
        compatible = {**request, "match":"compatible", "version":"25"}
        self.assertEqual(project_environment.exact_task_jdk(compatible, JDK["id"], jdks, inputs), other["id"])
        self.assertIsNone(project_environment.exact_task_jdk({**request, "vendor": "another vendor"}, JDK["id"], jdks, inputs))
        twin = {**other, "id": "tool:other-25", "tree": {"sha256": "9" * 64}}
        with self.assertRaisesRegex(project_pr.Problem, "multiple pinned JDKs"):
            project_environment.exact_task_jdk(request, JDK["id"], (*jdks, twin), inputs + [twin["id"]])
        self.assertEqual(project_environment.exact_task_jdk({**request, "treeSha256": twin["tree"]["sha256"]},
                         JDK["id"], (*jdks, twin), inputs + [twin["id"]]), twin["id"])

    def test_a_setup_cannot_land_as_complete_while_a_task_the_plan_names_is_neither_ready_nor_mapped(self):
        with self.assertRaisesRegex(project_pr.Problem, r"the setup is not complete: the plan names the task `caller-runtime` \(`route`, `observation`\), and this "
                                                        r"setup has no task of that name and no mapping for it \(ready here: `landed-tests` at `tests-run`\)"):
            self.land()
        # The landing writes the stop where the handoff would be, with the reason: the entry then waits on its setup.
        with unittest.mock.patch.object(project_evidence, "handoff", lambda *a: self.land()):
            written = project_evidence.write_handoff(self.root, PAIR, {})
        self.assertEqual(Path(written).name, "setup-stop.json")
        self.assertIn("`caller-runtime`", json.loads((self.root / written).read_text())["firstBlocker"])
        # A short setup cycle records the mapping; the same landing then writes the handoff, with the mapping in it.
        mapping = self.mapped()
        handoff = self.land(serves=[mapping], staged="main")
        self.assertEqual(handoff["serves"], [mapping], "with the name of the mapping's own record")
        self.assertEqual((handoff["tasks"][0]["task"], handoff["tasks"][0]["staged"]), ("landed-tests", "main"))
        self.assertEqual(self.gate(handoff)["eligible"], ["q1", "c1"])
        # The same words typed into the request, with no record of the mapping, do not land a setup as complete.
        with self.assertRaisesRegex(project_pr.Problem, "the setup is not complete: the mapping of the plan's task `caller-runtime` to `landed-tests` "
                                                        "names no record of its own"):
            self.land(serves=[{**MAPPING, "at": "2026-12-04T12:00:00Z"}])

    def test_a_setup_does_not_land_as_complete_while_a_task_every_claim_needs_is_asked_for_and_not_ready(self):
        # `expand` wrote the plan's name into the request and its job failed: asked for, not ready. The proof stage
        # would admit no claim, so the landing says so, with the record's own reason (VF-108's symptom, otherwise).
        self.land_asked = ["landed-tests", "caller-runtime"]
        self.land_withheld = [{"case": "pr-7", "task": "caller-runtime", "stage": "offline", "outcome": "failed", "why": "the build needs a plugin the bundle lacks"}]
        with self.assertRaisesRegex(project_pr.Problem, r"the setup is not complete: the plan's task `caller-runtime` \(`route`, `observation`\) is asked for and not ready "
                                                        r"\(withheld at the offline stage, failed: the build needs a plugin the bundle lacks\): the proof stage admits no claim"):
            self.land()
        # `expand`'s copy under the plan's name, ready, on a route that names a module: held to the runtime closure
        # as a mapping to the template's task would be, here and at the gate (the handoff's row says `fromPlan`).
        self.write_plan(plan(module="library"))
        self.land_withheld, self.land_copies = [], {"caller-runtime"}
        self.receipt("caller-runtime", "builds")
        with self.assertRaisesRegex(project_pr.Problem, r"the plan's task `caller-runtime` .* is ready and does not meet the plan's role route: its receipt keeps no runtime closure"):
            self.land(("landed-tests", "caller-runtime"))
        self.receipt("caller-runtime", "builds", runtime=True)
        handoff = self.land(("landed-tests", "caller-runtime"))
        self.assertEqual([t.get("fromPlan") for t in handoff["tasks"]], [None, True])

    def test_a_setup_whose_record_lacks_an_artifact_the_plan_needs_does_not_land_as_complete(self):
        self.receipt("caller-runtime", "builds", inventories=False)
        with self.assertRaisesRegex(project_pr.Problem, "the setup is not complete: the plan's task `caller-runtime` .* is ready, and its receipt records no inventory "
                                                        "of what was built at the fix and the parent .*lacks an artifact the plan needs"):
            self.land(("landed-tests", "caller-runtime"))
        self.receipt("caller-runtime", "builds")
        self.assertEqual([t["task"] for t in self.land(("landed-tests", "caller-runtime"))["tasks"]], ["landed-tests", "caller-runtime"])


class StagedArtifacts(Checkout):
    """The worker finds the JAR a setup's build left through the setup's record, not at a fixed place (VF-110)."""

    def rebuild(self, staged, where, also=()):
        """Run the worker's rebuild with the build's steps stood in: each side's JAR is left at WHERE under its folder."""
        work = Path(tempfile.mkdtemp(prefix="work-", dir=self.root))
        task = self.task("landed-tests", "tests-run", staged)
        request = {"cases": [{"case": "pr-7", "tasks": [{"name": "landed-tests", "steps": [{"name": "fix", "run": "true"}]}]}]}

        def build(argv, env=None, **kwargs):
            for side in ("fix", "parent"):
                for place in (where, *also):
                    target = Path(env["CASE_JARS_TO"]) / side / place / "library.jar"
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(f"the {side} build".encode())
        with unittest.mock.patch.object(project_worker, "load", lambda path: request), unittest.mock.patch.object(project_worker.subprocess, "run", build), \
                unittest.mock.patch.dict(project_worker.os.environ, {"ITL_READINESS_VIEW": "1"}):
            return project_worker.rebuilt(self.handoff(), task, work)

    def test_a_setup_stages_the_landed_jar_in_a_subfolder_and_records_it_and_the_worker_finds_it_through_the_record(self):
        kept, jars, changes = self.rebuild("main", "main")
        self.assertEqual(changes, [])
        for side in ("fix", "parent"):
            self.assertEqual((kept / side / "library.jar").read_bytes(), f"the {side} build".encode())
            self.assertEqual(jars[side][0]["sha256"], sha(f"the {side} build".encode()))
        # The record names a place and the build left nothing there: said, with the place.
        with self.assertRaisesRegex(project_pr.Problem, "the build left no library.jar at fix/main/library.jar, where the setup's record says"):
            self.rebuild("main", "elsewhere")

    def test_the_templates_flat_layout_and_an_unrecorded_subfolder_are_both_found(self):
        self.assertEqual(self.rebuild(None, ".")[2], [])
        # Commons Collections #742 and Commons Imaging #558: staged under main/, with nothing recorded.
        kept, _, changes = self.rebuild(None, "main")
        self.assertEqual((changes, (kept / "fix/library.jar").is_file()), ([], True))
        with self.assertRaisesRegex(project_pr.Problem, r"library.jar is staged in 2 places under fix/ \(main/library.jar, runtime/library.jar\)"):
            self.rebuild(None, "main", also=("runtime",))
        with self.assertRaisesRegex(project_pr.Problem, "the build left no library.jar for the fix under fix/"):
            self.rebuild_nothing()

    def rebuild_nothing(self):
        work = Path(tempfile.mkdtemp(prefix="work-", dir=self.root))
        request = {"cases": [{"case": "pr-7", "tasks": [{"name": "landed-tests", "steps": [{"name": "fix", "run": "true"}]}]}]}
        with unittest.mock.patch.object(project_worker, "load", lambda path: request), unittest.mock.patch.object(project_worker.subprocess, "run", lambda *a, **k: None), \
                unittest.mock.patch.dict(project_worker.os.environ, {"ITL_READINESS_VIEW": "1"}):
            (work / "jars/fix").mkdir(parents=True)
            return project_worker.rebuilt(self.handoff(), self.task("landed-tests", "tests-run"), work)

    def test_a_place_is_read_from_the_row_then_the_tasks_record_then_the_folder(self):
        folder = self.root / "side"
        (folder / "main").mkdir(parents=True)
        (folder / "main/library.jar").write_bytes(b"x")
        row = {"name": "library.jar"}
        self.assertEqual(project_evidence.staged_path(folder, {**row, "staged": "deep/library.jar"}, "main"), folder / "deep/library.jar")
        self.assertEqual(project_evidence.staged_path(folder, row, "main"), folder / "main/library.jar")
        self.assertEqual(project_evidence.staged_path(folder, row, {"library.jar": "main/library.jar"}), folder / "main/library.jar")
        self.assertEqual(project_evidence.staged_path(folder, row), folder / "main/library.jar")
        with self.assertRaisesRegex(project_pr.Problem, "leaves its side's folder"):
            project_evidence.staged_path(folder, row, "../elsewhere")

    def test_project_worker_reuses_verified_retained_setup_jars_without_rebuilding_and_falls_back_on_mismatch(self):
        import zipfile
        import archives
        import readiness

        def make_jar(path, content, date_time=(2026, 12, 15, 1, 0, 0)):
            path.parent.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(path, "w") as zf:
                info = zipfile.ZipInfo("pkg/App.class", date_time=date_time)
                zf.writestr(info, content)

        retained = self.root / "retained-artifacts"
        make_jar(retained / "fix/library.jar", b"fix-bytecode", (2026, 12, 15, 1, 0, 0))
        make_jar(retained / "parent/library.jar", b"parent-bytecode", (2026, 12, 15, 1, 0, 0))
        (retained / "fix/runtime/local.jar").parent.mkdir(parents=True, exist_ok=True)
        (retained / "fix/runtime/local.jar").write_bytes(b"local-runtime-dep")
        tree_sha = readiness.read_digest(retained)[0]

        fix_bytes = (retained / "fix/library.jar").read_bytes()
        parent_bytes = (retained / "parent/library.jar").read_bytes()
        handoff = self.handoff()
        task = self.task("landed-tests", "tests-run")
        for output in task["outputs"]:
            side = output["contents"]["step"]
            raw = fix_bytes if side == "fix" else parent_bytes
            jar_path = retained / side / "library.jar"
            output["contents"]["jars"] = [{
                "name": "library.jar",
                "sha256": sha(raw),
                "entries": archives.entries(jar_path),
                "members": archives.members(jar_path),
                "changedClasses": {"pkg/App.class": sha(b"fix-bytecode" if side == "fix" else b"parent-bytecode")},
            }]

        # Exact byte match: skips subprocess rebuild entirely and copies runtime/ deps.
        calls = []
        work = Path(tempfile.mkdtemp(prefix="work-exact-", dir=self.root))
        meta = {}
        with unittest.mock.patch.object(project_worker.subprocess, "run", lambda *a, **k: calls.append(a)), \
                unittest.mock.patch.dict(project_worker.os.environ, {
                    "ITL_READINESS_VIEW": "1", "ITL_RETAINED_JARS": str(retained), "ITL_RETAINED_JARS_DIGEST": tree_sha}):
            kept, jars, changes = project_worker.rebuilt(handoff, task, work, meta=meta)
        self.assertEqual((calls, changes, meta["retained"], meta["retainedDigest"]), ([], [], True, tree_sha))
        self.assertEqual((kept / "fix/library.jar").read_bytes(), fix_bytes)
        self.assertEqual((kept / "fix/runtime/local.jar").read_bytes(), b"local-runtime-dep")

        # Entry-level match (repacked JAR with different ZIP timestamp): still reuses retained JAR without rebuilding.
        repacked = self.root / "repacked-artifacts"
        make_jar(repacked / "fix/library.jar", b"fix-bytecode", (2026, 12, 15, 2, 0, 0))
        make_jar(repacked / "parent/library.jar", b"parent-bytecode", (2026, 12, 15, 2, 0, 0))
        repacked_sha = readiness.read_digest(repacked)[0]
        work2 = Path(tempfile.mkdtemp(prefix="work-entries-", dir=self.root))
        meta2 = {}
        with unittest.mock.patch.object(project_worker.subprocess, "run", lambda *a, **k: calls.append(a)), \
                unittest.mock.patch.dict(project_worker.os.environ, {
                    "ITL_READINESS_VIEW": "1", "ITL_RETAINED_JARS": str(repacked), "ITL_RETAINED_JARS_DIGEST": repacked_sha}):
            kept2, jars2, changes2 = project_worker.rebuilt(handoff, task, work2, meta=meta2)
        self.assertEqual((calls, meta2["retained"], len(changes2), changes2[0]["level"]), ([], True, 2, "entries"))

        # Tampered bytecode in retained tree: never trusted; falls back to running the source build.
        tampered = self.root / "tampered-artifacts"
        make_jar(tampered / "fix/library.jar", b"TAMPERED-bytecode", (2026, 12, 15, 1, 0, 0))
        make_jar(tampered / "parent/library.jar", b"parent-bytecode", (2026, 12, 15, 1, 0, 0))
        tampered_sha = readiness.read_digest(tampered)[0]
        request = {"cases": [{"case": "pr-7", "tasks": [{"name": "landed-tests", "steps": [{"name": "fix", "run": "true"}]}]}]}

        def fake_build(argv, env=None, **kwargs):
            calls.append(argv)
            for side, raw in (("fix", fix_bytes), ("parent", parent_bytes)):
                dst = Path(env["CASE_JARS_TO"]) / side / "library.jar"
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(raw)

        work3 = Path(tempfile.mkdtemp(prefix="work-fallback-", dir=self.root))
        meta3 = {}
        with unittest.mock.patch.object(project_worker, "load", lambda path: request), \
                unittest.mock.patch.object(project_worker.subprocess, "run", fake_build), \
                unittest.mock.patch.dict(project_worker.os.environ, {
                    "ITL_READINESS_VIEW": "1", "ITL_RETAINED_JARS": str(tampered), "ITL_RETAINED_JARS_DIGEST": tampered_sha}):
            kept3, jars3, changes3 = project_worker.rebuilt(handoff, task, work3, meta=meta3)
        self.assertEqual((len(calls), meta3.get("retained"), changes3), (1, None, []))
        self.assertEqual((kept3 / "fix/library.jar").read_bytes(), fix_bytes)


if __name__ == "__main__":
    unittest.main()
