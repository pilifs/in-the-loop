"""The review's reading of a case's schedule exploration: what it accepts, and what it refuses."""
import copy
import gzip
import hashlib
import json
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "examples/tools"))

import project_schedule_cover  # noqa: E402
from project_pr import Problem  # noqa: E402
from targets.test_schedule_explorer import LOCKED, RACY, covered  # noqa: E402

ORIGINAL = "ab" * 32


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Case:
    """A case folder with one registered claim, and one collected exploration a side."""

    def __init__(self, root, programs, expected):
        self.directory = Path(root)
        self.out = self.directory / "runs/job-1"
        scenario = self.directory / "public/scenario/Counter.java"
        scenario.parent.mkdir(parents=True)
        scenario.write_text("final class Counter { }\n")
        self.source = sha(scenario.read_bytes())
        self.question = {"schema": "schedule-cover-question/v1", "claims": [{
            "claim": "C.1", "scenario": {"class": "program", "source": "public/scenario/Counter.java", "sha256": self.source},
            "actors": 2, "allowed": ["x=2"], "expected": expected}]}
        self.write_question()
        self.raw = {"job": "job-1", "classpath": {"pins": {side: [{"file": f"{side}/counter.jar", "sha256": ORIGINAL}] for side in programs}}}
        for side, program in programs.items():
            folder = self.out / "cover" / side
            folder.mkdir(parents=True)
            receipt, records = covered(program)
            self.store(side, receipt, records)
            (folder / "classpath.json").write_text(json.dumps([
                {"file": f"{side}/counter.jar", "sha256": ORIGINAL, "role": "original"},
                {"file": "scenario", "sha256": "cd" * 32, "role": "scenario", "sourceSha256": self.source}]))

    def write_question(self):
        path = self.directory / "schedule-cover.json"
        path.write_text(json.dumps(self.question))
        self.plan = {"claims": [{"id": "C.1"}], "route": {"scheduleCover": {"path": "schedule-cover.json", "sha256": sha(path.read_bytes())}}}

    def store(self, side, receipt, records):
        folder = self.out / "cover" / side
        with gzip.open(folder / "runs.jsonl.gz", "wt") as lines:
            lines.write("".join(json.dumps(record) + "\n" for record in records))
        receipt = {**receipt, "timedWaits": None, "records": {"file": "runs.jsonl.gz", "sha256": sha((folder / "runs.jsonl.gz").read_bytes())}}
        (folder / "receipt.json").write_text(json.dumps(receipt))
        return receipt

    def records(self, side):
        with gzip.open(self.out / "cover" / side / "runs.jsonl.gz", "rt") as lines:
            return [json.loads(line) for line in lines]

    def qualify(self, side):
        row = {"claim": "C.1", "side": side, "kind": "schedule-cover", "receipt": f"runs/job-1/cover/{side}/receipt.json"}
        return project_schedule_cover.qualify(self.directory, self.directory, row, self.plan, self.raw, self.out)


class Qualification(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.case = Case(self.temp.name, {"parent": RACY, "fix": LOCKED}, {"parent": "refuted", "fix": "established"})

    def test_a_cover_and_a_counterexample_are_each_read_again_and_held_to_the_prediction(self):
        fix, parent = self.case.qualify("fix"), self.case.qualify("parent")
        self.assertEqual((fix["kind"], fix["conclusion"], fix["scheduleCover"]["verdict"]), ("schedule cover", "matched", "established"))
        self.assertEqual((parent["kind"], parent["conclusion"]), ("schedule counterexample", "matched"))
        self.assertEqual(parent["scheduleCover"]["witness"]["observation"], "x=1")
        self.assertTrue(parent["scheduleCover"]["witness"]["replayed"])
        self.assertEqual(fix["scheduleCover"]["originals"], [{"file": "counter.jar", "sha256": ORIGINAL}])
        self.assertIn("Every schedule of 2 actor(s)", project_schedule_cover.sentence(fix))
        self.assertIn("ends in `x=1`", project_schedule_cover.sentence(parent))

    def test_a_retained_legacy_review_uses_the_original_collector_paths_and_row_shape(self):
        from unittest.mock import Mock

        case = self.case
        original = Path("assessments/original")
        case.question["claims"][0]["additionalParentCheck"] = {"allowed": ["x=1"], "expected": "refuted"}
        case.write_question()
        outputs = {str(original / p.relative_to(case.directory)): p.read_bytes()
                   for p in (case.out / "cover/parent").iterdir()}
        evidence = Mock()
        evidence.output.side_effect = outputs.__getitem__
        row = {"claim": "C.1", "side": "parent", "kind": "schedule-cover", "receipt": "runs/job-1/cover/parent/receipt.json"}

        def retained():
            return project_schedule_cover.qualify(case.directory.parent, case.directory, row, case.plan, case.raw,
                                                  case.out, evidence=evidence, collector_case=original)

        self.assertEqual(retained(), case.qualify("parent"))
        self.assertNotIn("additionalParentCheck", retained()["scheduleCover"])
        (case.out / "cover/parent/classpath.json").write_text("[]")
        with self.assertRaisesRegex(Problem, "workspace copy differs"):
            retained()

    def test_a_result_against_its_prediction_is_an_unexpected_difference(self):
        wrong = Case(self.temp.name + "-wrong", {"parent": LOCKED, "fix": RACY}, {"parent": "refuted", "fix": "established"})
        self.addCleanup(lambda: __import__("shutil").rmtree(wrong.directory, ignore_errors=True))
        self.assertEqual((wrong.qualify("fix")["kind"], wrong.qualify("fix")["conclusion"]), ("schedule counterexample", "unexpected difference"))
        self.assertEqual((wrong.qualify("parent")["kind"], wrong.qualify("parent")["conclusion"]), ("schedule cover", "unexpected difference"))

    def test_an_observation_can_include_the_terminal_separator(self):
        from targets import schedule_explorer

        def run(schedule):
            row = LOCKED.run(schedule)
            row["terminal"]["observation"] = "x=2 | unexpected"
            return row

        records = []
        core = schedule_explorer.cover(run, 2, records.append)
        self.case.store("fix", {"schema": schedule_explorer.SCHEMA, "scenario": "program", "actors": 2, **core}, records)
        answer = self.case.qualify("fix")
        self.assertEqual(answer["kind"], "schedule counterexample")
        self.assertEqual(answer["scheduleCover"]["witness"]["observation"], "x=2 | unexpected")
        self.case.question["claims"][0]["allowed"] = ["x=2 | unexpected"]
        self.case.write_question()
        answer = self.case.qualify("fix")
        self.assertEqual(answer["kind"], "schedule cover")
        self.assertIn("`x=2 | unexpected`", project_schedule_cover.sentence(answer))

    def test_an_exploration_that_met_a_refusal_is_an_open_row_with_its_first_stop(self):
        receipt, records = covered(LOCKED)
        explored = [r for r in records if "replayOf" not in r][:1]
        explored[0]["terminal"] = {"kind": "refused", "class": "jdk-summary", "at": "T0.run()V:3", "why": "a call with no registered effect."}
        self.case.store("fix", {**receipt, "complete": False, "runs": 1, "transitions": len(explored[0]["events"]), "terminals": [], "replays": [],
                                "refusal": {**explored[0]["terminal"], "run": 0}}, explored)
        row = self.case.qualify("fix")
        self.assertEqual((row["kind"], row["conclusion"]), ("open", "open"))
        self.assertIn("First stop, `jdk-summary`: a call with no registered effect. At `T0.run()V:3`", row["blocker"])

    def test_an_outside_observation_of_a_search_that_stopped_short_counts_when_it_was_run_again(self):
        from targets import schedule_explorer
        records = []
        short = schedule_explorer.cover(RACY.run, 2, records.append, max_runs=2)
        receipt = {"schema": schedule_explorer.SCHEMA, "scenario": "program", "actors": 2, **short}
        self.case.store("parent", receipt, records)
        row = self.case.qualify("parent")
        self.assertEqual((row["kind"], row["conclusion"], row["scheduleCover"]["witness"]["replayed"]), ("schedule counterexample", "matched", True))
        # without its second run the same observation refutes nothing: the row is open at the search's stop
        self.case.store("parent", {**receipt, "replays": []}, [r for r in records if "replayOf" not in r])
        row = self.case.qualify("parent")
        self.assertEqual((row["kind"], row["conclusion"], row["scheduleCover"]["outside"]), ("open", "open", ["x=1 | returned,returned"]))
        self.assertIn("stopped short: 2 runs made", row["blocker"])

    def refused(self, pattern, side="fix"):
        with self.assertRaisesRegex(Problem, pattern):
            self.case.qualify(side)

    def test_what_is_not_registered_or_not_the_original_is_refused(self):
        case = self.case
        plan = copy.deepcopy(case.plan)
        case.plan = {"claims": plan["claims"], "route": {}}
        self.refused("needs `route.scheduleCover`")
        case.plan = plan
        case.plan["route"]["scheduleCover"]["sha256"] = "0" * 64
        self.refused("not the file the plan registers")
        case.write_question()
        case.raw["classpath"]["pins"]["fix"][0]["sha256"] = "ef" * 32          # the job ran another archive
        self.refused("not the original archives")
        case.raw["classpath"]["pins"]["fix"][0]["sha256"] = ORIGINAL
        (case.directory / "public/scenario/Counter.java").write_text("final class Counter { int changed; }\n")
        self.refused("scenario's source is not the registered one")
        (case.directory / "public/scenario/Counter.java").write_text("final class Counter { }\n")
        case.question["claims"][0]["actors"] = 3
        case.write_question()
        self.refused("another scenario, actor count or wait rule")
        case.question["claims"][0]["actors"] = 2
        case.question["claims"][0]["expected"] = {"fix": "established"}
        case.write_question()
        self.refused("no registered schedule-cover question for the parent side", side="parent")
        case.question["claims"][0]["allowed"] = []
        case.write_question()
        self.refused("register the scenario")

    def test_records_that_do_not_hold_or_were_changed_are_refused(self):
        case = self.case
        receipt = json.loads((case.out / "cover/parent/receipt.json").read_text())
        records = case.records("parent")
        kept = [r for r in records if "replayOf" in r or r["terminal"]["observation"] != "x=1"]
        case.store("parent", {**receipt, "runs": len([r for r in kept if "replayOf" not in r]),
                              "transitions": sum(len(r["events"]) for r in kept if "replayOf" not in r),
                              "terminals": [t for t in receipt["terminals"] if t["observation"] != "x=1"]}, kept)
        self.refused("do not hold: .*no run takes", side="parent")           # the order that loses the update was taken out
        folder = case.out / "cover/fix"
        with gzip.open(folder / "runs.jsonl.gz", "at") as lines:
            lines.write("{}\n")
        self.refused("not the ones the schedule-cover receipt names")
        blind = json.loads((folder / "receipt.json").read_text())
        case.store("fix", {**blind, "blind": [0xb5]}, [r for r in case.records("fix") if r])
        self.refused("another scenario, actor count or wait rule")


class ExecutableRegisteredScheduleQuestion(unittest.TestCase):
    """End-to-end tests through project_evidence.job_manifest, jobs/project_inputs, project_worker, and project_review."""

    URL = "https://github.com/made/up/pull/452"
    REVS = {"parent": "a" * 40, "fix": "b" * 40}
    CASE_REL = f"verification/projects/made/up/452/{'a' * 40}-{'b' * 40}/assessments/worker-schedule-cover-1"

    def setUp(self):
        import shutil
        import zipfile
        import project_reuse as reuse

        self.root = Path(tempfile.mkdtemp(prefix="worker-schedule-test-")).resolve()
        self.addCleanup(shutil.rmtree, self.root, True)
        self.directory = self.root / self.CASE_REL
        self.public = self.directory / "public"
        self.public.mkdir(parents=True)

        # Copy real shared tools/sources into synthetic checkout root so work_key & admission read real files.
        real_root = HERE.parents[1]
        shared_files = [
            *reuse.MEASURING,
            "llm-dlc/tools/project_evidence.py",
            "llm-dlc/tools/case_helpers.py",
            "llm-dlc/tools/project_environment.py",
            "llm-dlc/tools/project_routing.py",
            "llm-dlc/tools/project_schedule_cover.py",
            "jobs/project_inputs.py",
            "lib/python/schedule_cover.py",
            "examples/tools/targets/schedule_explorer.py",
            "examples/tools/targets/java/schedules/ScheduleController.java",
            "examples/tools/targets/java/schedules/ScheduleMain.java",
        ]
        for rel in dict.fromkeys(shared_files):
            dst = self.root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(real_root / rel, dst)

        self.release = 'JAVA_VERSION="21.0.13"\nJAVA_RUNTIME_VERSION="21.0.13+9-LTS"\nIMPLEMENTOR="Eclipse Adoptium"\n'
        (self.root / "jdk").mkdir(parents=True)
        (self.root / "jdk/release").write_text(self.release)
        (self.root / "verification/setups/made-up").mkdir(parents=True)
        lock_bytes = b'{"entries": []}\n'
        (self.root / "verification/setups/made-up/input-lock.json").write_bytes(lock_bytes)
        self.lock_sha = sha(lock_bytes)

        # Build minimal valid ZIP archives for original and dependency JARs so class-shadowing checks inspect real JARs.
        self.kept = self.root / "kept-jars"
        self.jars = {}
        for side in ("parent", "fix"):
            (self.kept / side).mkdir(parents=True)
            jar_path = self.kept / side / "counter.jar"
            with zipfile.ZipFile(jar_path, "w") as zf:
                zf.writestr("made/up/CounterPool.class", f"counter-{side}".encode())
            self.jars[side] = [{"name": "counter.jar", "sha256": sha(jar_path.read_bytes()), "changedClasses": ["made/up/CounterPool.class"]}]
        dep_jar = self.kept / "dep.jar"
        with zipfile.ZipFile(dep_jar, "w") as zf:
            zf.writestr("org/opentest4j/AssertionFailedError.class", b"dep-bytes")
        self.dep_path = dep_jar
        self.dep_sha = sha(dep_jar.read_bytes())

        (self.public / "caller").mkdir(parents=True)
        (self.public / "caller/PublicCaller.java").write_text("public final class PublicCaller {}\n")
        (self.public / "scenario").mkdir(parents=True)
        (self.public / "scenario/CounterScenario.java").write_text("public final class CounterScenario {}\n")
        self.scenario_sha = sha((self.public / "scenario/CounterScenario.java").read_bytes())

        self.runtime_doc = {
            "cache": "prepared",
            "jdk": "jdk",
            "jdkReleaseSha256": sha(self.release.encode()),
            "sha256": {
                "parent/counter.jar": self.jars["parent"][0]["sha256"],
                "fix/counter.jar": self.jars["fix"][0]["sha256"],
            },
            "deployments": {
                "pins": {
                    "classpath": {
                        "parent": ["parent/counter.jar"],
                        "fix": ["fix/counter.jar"],
                    },
                    "providers": {"made.up.CounterPool": 0},
                }
            },
        }
        (self.public / "runtime.json").write_text(json.dumps(self.runtime_doc, indent=2) + "\n")
        self.runtime_sha = sha((self.public / "runtime.json").read_bytes())

        self.public_comparison = {
            "schema": "public-comparison/v1",
            "source": self.URL,
            "revisions": self.REVS,
            "questions": [
                {
                    "id": "F.1",
                    "history": "Serial counter increment returns count=1.",
                    "basis": "Clean finite control.",
                    "args": ["F.1"],
                    "expected": {"parent": {"return": "count=1"}, "fix": {"return": "count=1"}},
                }
            ],
        }
        (self.public / "comparison.json").write_text(json.dumps(self.public_comparison, indent=2) + "\n")

        self.question = {
            "schema": "schedule-cover-question/v1",
            "claims": [
                {
                    "claim": "C.1",
                    "actors": 2,
                    "scenario": {
                        "class": "CounterScenario",
                        "source": "public/scenario/CounterScenario.java",
                        "sha256": self.scenario_sha,
                    },
                    "allowed": ["x=2"],
                    "expected": {"parent": "refuted", "fix": "established"},
                    "runLimits": {"parent": 450, "fix": 20000},
                }
            ],
        }
        self.pair = {
            "schema": "project-pr-comparison/v1",
            "url": self.URL,
            "before": self.REVS["parent"],
            "after": self.REVS["fix"],
            "kind": "landed",
            "title": "Fix lost update in CounterPool",
            "submittedHead": self.REVS["fix"],
            "targetTip": self.REVS["parent"],
            "compare": self.URL,
            "assessment": "worker-schedule-cover-1",
            "submittedAt": "2026-12-21T08:00:00+00:00",
            "entry": "pr-made-up-452",
            "setup": {
                "request": "verification/setups/made-up/request.json",
                "case": "made-up-452",
                "record": "verification/setups/made-up/setup-record.json",
                "created": False,
            },
        }
        (self.directory / "comparison.json").write_text(json.dumps(self.pair, indent=2) + "\n")
        self.handoff_doc = {
            "schema": "project-setup-handoff/v1",
            "url": self.URL,
            "revisions": self.REVS,
            "setup": self.pair["setup"],
            "lock": "verification/setups/made-up/input-lock.json",
            "lockSha256": self.lock_sha,
            "jdk": {"id": "tool:jdk-21", "path": str(self.root / "jdk"), "treeSha256": "7" * 64},
            "tasks": [
                {
                    "task": "landed-tests",
                    "level": "tested",
                    "receipt": "verification/readiness/receipts/" + "2" * 64 + ".json",
                    "receiptKey": "2" * 64,
                    "job": "20261221-000001-setup",
                    "jobStatus": "passed",
                    "outputs": [
                        {
                            "path": "artifacts-parent.json",
                            "sha256": "3" * 64,
                            "contents": {"step": "parent", "revision": self.REVS["parent"], "jars": self.jars["parent"]},
                        },
                        {
                            "path": "artifacts-fix.json",
                            "sha256": "4" * 64,
                            "contents": {"step": "fix", "revision": self.REVS["fix"], "jars": self.jars["fix"]},
                        },
                    ],
                }
            ],
        }
        (self.directory / "handoff.json").write_text(json.dumps(self.handoff_doc, indent=2) + "\n")
        self.programs = {"parent": RACY, "fix": LOCKED}
        self.explore_calls = []
        self.write_registration()

    def write_registration(self, route_extra=None, claims_override=None):
        q_path = self.directory / "schedule-cover.json"
        q_path.write_text(json.dumps(self.question, indent=2) + "\n")
        schedule_pin = {
            "path": "schedule-cover.json",
            "sha256": sha(q_path.read_bytes()),
            "execution": "project-worker/v1",
            "estimatedDuration": "35m",
            "timeoutSeconds": 8400,
            "resources": {"cpus": 6, "memory": "4G"},
            **(route_extra or {}),
        }
        claims = claims_override if claims_override is not None else [
            {
                "id": "F.1",
                "role": "Control",
                "statement": "Serial counter increment returns count=1.",
                "domain": "One call.",
                "basis": "Clean finite control.",
                "expected": {"parent": {"return": "count=1"}, "fix": {"return": "count=1"}},
            },
            {
                "id": "C.1",
                "role": "Intent",
                "statement": "Two concurrent increments preserve both updates.",
                "domain": "Two actors under sequential consistency.",
                "basis": "Synchronized increment.",
                "control": "F.1",
            },
        ]
        self.plan = {
            "schema": "project-review-plan/v1",
            "url": self.URL,
            "revisions": self.REVS,
            "assessment": self.pair["assessment"],
            **({"routingSha256": self.pair["routingSha256"]} if self.pair.get("routingSha256") else {}),
            **({"environments": {"observation": {"task": "landed-tests"}}} if self.pair.get("routingSha256") else {}),
            "summary": "Verify finite control and registered schedule cover through the ordinary worker.",
            "entry": "Increment CounterPool from two actors.",
            "route": {
                "kind": "public-comparison",
                "asset": f"{self.CASE_REL}/public",
                "setupTask": "landed-tests",
                "provider": "made.up.CounterPool",
                "runtimeSha256": self.runtime_sha,
                "scheduleCover": schedule_pin,
            },
            "claims": claims,
        }
        (self.directory / "plan.json").write_text(json.dumps(self.plan, indent=2) + "\n")

    def fake_replay(self, case_dir, record=False, authored=False):
        comp = json.loads((case_dir / "comparison.json").read_bytes())
        json.loads((case_dir / "runtime.json").read_bytes())  # A replay needs a readable runtime record.
        obs = []
        for q in comp["questions"]:
            for side in ("parent", "fix"):
                if side not in q.get("omit", {}):
                    obs.append({"side": side, "id": q["id"], "outcome": {"return": "count=1"}, "prediction": "matched"})
        caller_files = [p for p in sorted((case_dir / "caller").rglob("*")) if p.is_file()]
        return {
            "schema": "public-observations/v1",
            "comparisonSha256": sha((case_dir / "comparison.json").read_bytes()),
            "runtimeSha256": sha((case_dir / "runtime.json").read_bytes()),
            "launcherSha256": sha((self.root / "examples/tools/targets/java/UpgradeObservation.java").read_bytes()),
            "inputs": {p.relative_to(case_dir).as_posix(): sha(p.read_bytes()) for p in caller_files},
            "deployments": {"pins": {"callerClasses": {}, "observations": obs}},
        }

    def fake_explore_case(self, jdk, sources, scenario, actors, entries, out, **options):
        from targets import schedule_explorer

        out = Path(out)
        side = out.name
        claim = out.parent.name
        self.explore_calls.append({
            "claim": claim,
            "side": side,
            "sources": [Path(s).name for s in sources],
            "scenario": scenario,
            "actors": actors,
            "entries": entries,
            "options": {k: v for k, v in options.items() if k != "progress"},
        })
        program = self.programs[(claim, side)] if (claim, side) in self.programs else self.programs[side]
        out.mkdir(parents=True, exist_ok=True)
        listing = [{"file": str(entry["file"]), "sha256": sha(Path(entry["file"]).read_bytes()), "role": entry["role"]} for entry in entries]
        listing.append({
            "file": "build/scenario",
            "sha256": "cd" * 32,
            "role": "scenario",
            "class": scenario,
            "classes": [f"{scenario}.class"],
            "sourceSha256": sha(Path(sources[0]).read_bytes()),
            "sources": [{"file": Path(s).name, "sha256": sha(Path(s).read_bytes())} for s in sources],
        })
        (out / "classpath.json").write_text(json.dumps(listing, indent=2) + "\n")
        records = []
        core = schedule_explorer.cover(
            lambda sched: {**program.run(sched), "scenario": scenario},
            actors,
            records.append,
            max_runs=options.get("max_runs", 20000),
            stop_on_outside=options.get("stop_on_outside"),
        )
        with gzip.open(out / "runs.jsonl.gz", "wt") as gz:
            for rec in records:
                gz.write(json.dumps(rec, separators=(",", ":")) + "\n")
        receipt = {
            "schema": schedule_explorer.SCHEMA,
            "scenario": scenario,
            "actors": actors,
            "memoryModel": "sequential consistency",
            "jvm": records[0]["jvm"],
            "jdk": schedule_explorer.jdk_release(jdk),
            "vmOptions": ["-Xint"],
            "timedWaits": options.get("timed_waits"),
            "sources": {
                name: sha((self.root / "examples/tools/targets/java/schedules" / name).read_bytes())
                for name in ("ScheduleController.java", "ScheduleMain.java")
            },
            "explorer": sha((self.root / "examples/tools/targets/schedule_explorer.py").read_bytes()),
            **core,
            "records": {"file": "runs.jsonl.gz", "sha256": sha((out / "runs.jsonl.gz").read_bytes())},
            "seconds": 0.1,
        }
        (out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        return receipt

    def collect_job(self, job_id):
        out = self.directory / "runs" / job_id
        outputs = [
            {"path": p.relative_to(self.root).as_posix(), "sha256": sha(p.read_bytes()), "bytes": p.stat().st_size}
            for p in sorted(out.rglob("*"))
            if p.is_file()
        ]
        res_path = self.root / "verification/results" / job_id / "result.json"
        res_path.parent.mkdir(parents=True, exist_ok=True)
        res_path.write_text(
            json.dumps(
                {
                    "id": job_id,
                    "status": "passed",
                    "fulfillment": {"state": "fulfilled"},
                    "sourceCommit": "1" * 40,
                    "finishedAt": "2026-12-21T08:10:00+00:00",
                    "job": {"path": f"verification/jobs/{job_id}.json", "spec": {"case": self.pair["entry"]}},
                    "outputs": outputs,
                },
                indent=2,
            )
            + "\n"
        )
        return res_path

    def run_worker_job(self, job_id="20261221-080000-worker-schedule-1"):
        import contextlib
        import io
        import unittest.mock
        import project_evidence
        import project_worker
        from targets import schedule_explorer

        manifest = project_evidence.job_manifest(self.root, self.pair)
        spec = manifest["rows"][0]["override"]
        with unittest.mock.patch.object(project_worker, "ROOT", self.root), \
                unittest.mock.patch.object(project_evidence, "ROOT", self.root), \
                unittest.mock.patch.object(project_schedule_cover, "ROOT", self.root), \
                unittest.mock.patch.object(project_worker, "original_jars", lambda h, t: copy.deepcopy(self.jars)), \
                unittest.mock.patch.object(project_worker, "rebuilt", return_value=(self.kept, copy.deepcopy(self.jars), [])), \
                unittest.mock.patch.object(project_worker.public_comparison, "replay", self.fake_replay), \
                unittest.mock.patch.object(schedule_explorer, "explore_case", self.fake_explore_case), \
                unittest.mock.patch.dict(project_worker.os.environ, {"VERIFY_JOB_ID": job_id, "ITL_READINESS_M2": str(self.kept)}):
            with contextlib.redirect_stdout(io.StringIO()):
                project_worker.main(self.directory)
        self.collect_job(job_id)
        raw = json.loads((self.directory / "runs" / job_id / "execution.json").read_bytes())
        return spec, raw

    def test_manifest_and_worker_execute_registered_schedule_question_alongside_finite_control(self):
        import project_review
        from project_evidence import JobOutput

        job_id = "20261221-080000-worker-schedule-1"
        spec, raw = self.run_worker_job(job_id)

        self.assertEqual(spec["projectWork"]["reader"], "schedule-cover/v1")
        inputs = spec["projectWork"]["inputs"]
        self.assertIn(f"{self.CASE_REL}/schedule-cover.json", inputs)
        self.assertIn(f"{self.CASE_REL}/public/scenario/CounterScenario.java", inputs)
        self.assertIn("examples/tools/targets/schedule_explorer.py", inputs)
        self.assertIn("examples/tools/targets/java/schedules/ScheduleController.java", inputs)
        self.assertIn("examples/tools/targets/java/schedules/ScheduleMain.java", inputs)
        self.assertIn("lib/python/schedule_cover.py", inputs)
        self.assertIn("llm-dlc/tools/project_schedule_cover.py", inputs)
        self.assertEqual(spec["resources"], {"cpus": 6, "memory": "4G", "duration": "35m"})
        self.assertEqual(spec["steps"][0]["timeout"], "8400s")

        by_key = {(r["claim"], r["side"]): r for r in raw["rows"]}
        self.assertEqual(set(by_key), {("F.1", "parent"), ("F.1", "fix"), ("C.1", "parent"), ("C.1", "fix")})
        self.assertEqual(by_key[("F.1", "parent")]["kind"], "finite")
        self.assertEqual(by_key[("C.1", "parent")]["kind"], "schedule-cover")
        self.assertEqual(by_key[("C.1", "fix")]["kind"], "schedule-cover")

        evidence = JobOutput(self.root, job_id)
        out = self.directory / "runs" / job_id
        obs = json.loads((out / "observations.json").read_bytes())
        rt = json.loads((out / "runtime.json").read_bytes())
        finite_parent = project_review.finite(self.directory, by_key[("F.1", "parent")], self.plan, raw, obs, runtime=rt)
        finite_fix = project_review.finite(self.directory, by_key[("F.1", "fix")], self.plan, raw, obs, runtime=rt)
        self.assertEqual((finite_parent["kind"], finite_parent["conclusion"]), ("finite original JVM", "matched"))
        self.assertEqual((finite_fix["kind"], finite_fix["conclusion"]), ("finite original JVM", "matched"))

        sched_parent = project_schedule_cover.qualify(
            self.root, self.directory, by_key[("C.1", "parent")], self.plan, raw, out, evidence=evidence
        )
        sched_fix = project_schedule_cover.qualify(
            self.root, self.directory, by_key[("C.1", "fix")], self.plan, raw, out, evidence=evidence
        )
        self.assertEqual((sched_parent["kind"], sched_parent["conclusion"]), ("schedule counterexample", "matched"))
        self.assertEqual(sched_parent["scheduleCover"]["witness"]["observation"], "x=1")
        self.assertTrue(sched_parent["scheduleCover"]["witness"]["replayed"])
        self.assertEqual((sched_fix["kind"], sched_fix["conclusion"]), ("schedule cover", "matched"))

    def test_single_producer_assignment_and_x47_duplicate_starts_zero_searches(self):
        import contextlib
        import io
        import unittest.mock
        import project_evidence
        import project_worker
        from targets import schedule_explorer

        # 1. Pre-launch overlap: C.1 registered in both finite public comparison.json and schedule-cover.json.
        overlapping = copy.deepcopy(self.public_comparison)
        overlapping["questions"].append(
            {"id": "C.1", "history": "overlap", "basis": "dup", "args": ["C.1"], "expected": {"parent": {"return": "x"}}}
        )
        (self.public / "comparison.json").write_text(json.dumps(overlapping, indent=2) + "\n")
        with self.assertRaisesRegex(Problem, r"\(C\.1, parent\) is assigned to multiple producers"):
            project_evidence.job_manifest(self.root, self.pair)
        self.assertEqual(len(self.explore_calls), 0)
        (self.public / "comparison.json").write_text(json.dumps(self.public_comparison, indent=2) + "\n")

        # 2. Post-finite X4.7 duplicate control: finite step unexpectedly emits a row for ("C.1", "parent").
        # Must fail BEFORE starting a single schedule search (zero searches started).
        def duplicate_emitting_replay(case_dir, record=False, authored=False):
            measured = self.fake_replay(case_dir, record=record, authored=authored)
            measured["deployments"]["pins"]["observations"].append(
                {"side": "parent", "id": "C.1", "outcome": {"return": "mixed"}, "prediction": "observed only"}
            )
            return measured

        job_id = "20261221-080100-x47-dup"
        with unittest.mock.patch.object(project_worker, "ROOT", self.root), \
                unittest.mock.patch.object(project_evidence, "ROOT", self.root), \
                unittest.mock.patch.object(project_schedule_cover, "ROOT", self.root), \
                unittest.mock.patch.object(project_worker, "original_jars", lambda h, t: copy.deepcopy(self.jars)), \
                unittest.mock.patch.object(project_worker, "rebuilt", return_value=(self.kept, copy.deepcopy(self.jars), [])), \
                unittest.mock.patch.object(project_worker.public_comparison, "replay", duplicate_emitting_replay), \
                unittest.mock.patch.object(schedule_explorer, "explore_case", self.fake_explore_case), \
                unittest.mock.patch.dict(project_worker.os.environ, {"VERIFY_JOB_ID": job_id, "ITL_READINESS_M2": str(self.kept)}):
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(Problem, "refusing duplicate producer"):
                project_worker.main(self.directory)
        self.assertEqual(len(self.explore_calls), 0)

        # Unknown observations and missing finite results also fail before starting searches.
        for rows, pattern in (([{"claim": "unknown", "side": "parent", "kind": "finite"}], "unregistered producer"),
                              ([], "missing finite result")):
            with self.assertRaisesRegex(Problem, pattern):
                project_schedule_cover.run_worker_schedules(
                    self.root, self.directory, self.plan, {"F.1", "C.1"}, {}, self.handoff_doc, {},
                    self.directory / "runs/invalid", {"rows": rows},
                )

        # 3. Invalid bounds, unknown claim ID, missing source, and unsupported early-stop + secondary check combinations.
        bad_cases = [
            (lambda q: q["claims"][0].update(actors=0), "register the scenario"),
            (lambda q: q["claims"][0].update(runLimits={"parent": 0}), "runLimits must assign positive integers"),
            (lambda q: q["claims"][0].update(runLimits=[]), "runLimits must assign positive integers"),
            (lambda q: q["claims"][0].update(runLimits=None), "runLimits must assign positive integers"),
            (lambda q: q["claims"][0].update(maxTransitions=0), "maxTransitions must be a positive integer"),
            (lambda q: q["claims"][0].update(claim="UNKNOWN.99"), "register the scenario"),
            (lambda q: q["claims"][0].update(claim="../other"), "single directory name"),
            (
                lambda q: q["claims"][0].update(
                    objective="first-outside-witness",
                    additionalParentCheck={"allowed": ["x=2"], "expected": "established"},
                ),
                "single-property search without secondary checks",
            ),
            (lambda q: q["claims"][0].update(unsupportedFlag=True), "unsupported schedule-cover field"),
        ]
        saved_q = copy.deepcopy(self.question)
        for mutate, pattern in bad_cases:
            self.question = copy.deepcopy(saved_q)
            mutate(self.question)
            self.write_registration()
            with self.assertRaisesRegex(Problem, pattern):
                project_evidence.job_manifest(self.root, self.pair)
        self.question = saved_q
        self.write_registration(route_extra={"execution": "unsupported/v99"})
        with self.assertRaisesRegex(Problem, "unsupported scheduleCover.execution"):
            project_evidence.job_manifest(self.root, self.pair)
        self.write_registration(route_extra={"timeoutSeconds": 0})
        with self.assertRaisesRegex(Problem, "invalid route.scheduleCover.timeoutSeconds"):
            project_evidence.job_manifest(self.root, self.pair)
        self.write_registration(route_extra={"resources": []})
        with self.assertRaisesRegex(Problem, "resources must be an object"):
            project_evidence.job_manifest(self.root, self.pair)
        self.write_registration()

        # Missing scenario file is rejected pre-launch.
        (self.public / "scenario/CounterScenario.java").unlink()
        with self.assertRaisesRegex(Problem, "missing registered scenario source"):
            project_evidence.job_manifest(self.root, self.pair)
        (self.public / "scenario/CounterScenario.java").write_text("public final class CounterScenario {}\n")

        # 4. Legacy `run_public` callers do not double-dispatch schedules.
        import project_worker as pw
        legacy_out = self.directory / "runs/20261221-080150-legacy"
        legacy_out.mkdir(parents=True)
        legacy_res = {
            "schema": "project-execution/v1",
            "url": self.URL,
            "revisions": self.REVS,
            "job": "20261221-080150-legacy",
            "planSha256": sha((self.directory / "plan.json").read_bytes()),
            "handoffSha256": sha((self.directory / "handoff.json").read_bytes()),
            "rows": [],
        }
        with unittest.mock.patch.object(pw, "ROOT", self.root), \
                unittest.mock.patch.object(project_evidence, "ROOT", self.root), \
                unittest.mock.patch.object(pw, "original_jars", lambda h, t: copy.deepcopy(self.jars)), \
                unittest.mock.patch.object(pw, "rebuilt", return_value=(self.kept, copy.deepcopy(self.jars), [])), \
                unittest.mock.patch.object(pw.public_comparison, "replay", self.fake_replay), \
                unittest.mock.patch.object(schedule_explorer, "explore_case", self.fake_explore_case):
            with contextlib.redirect_stdout(io.StringIO()):
                pw.run_public(self.plan, self.handoff_doc, self.handoff_doc["tasks"][0], self.public, legacy_out, self.root / "legacy-work", legacy_res)
        self.assertEqual(len(self.explore_calls), 0)
        self.assertEqual([r["kind"] for r in legacy_res["rows"]], ["finite", "finite"])

    def test_worker_readback_requires_the_registered_stage_budget_and_jvm(self):
        from unittest.mock import Mock, patch

        self.question["claims"][0]["maxTransitions"] = 100
        self.write_registration()
        _, raw = self.run_worker_job()
        out = self.directory / "runs" / raw["job"]
        row = next(r for r in raw["rows"] if r["claim"] == "C.1" and r["side"] == "fix")
        stage_path = self.directory / row["stageReceipt"]
        receipt_path = self.directory / row["receipt"]
        original = json.loads(stage_path.read_bytes())
        receipt = json.loads(receipt_path.read_bytes())

        def read(**kwargs):
            return project_schedule_cover.qualify(self.root, self.directory, row, self.plan, raw, out, **kwargs)

        self.assertEqual(read()["kind"], "schedule cover")
        # Retained worker assessments resolve collector outputs and sourceCommit inputs under collector_case.
        prior_case = Path("assessments/original-worker")
        retained_outputs = {
            f"{prior_case.as_posix()}/{p.relative_to(self.directory).as_posix()}": p.read_bytes()
            for p in out.rglob("*")
            if p.is_file()
        }
        retained_evidence = Mock()
        retained_evidence.output.side_effect = retained_outputs.__getitem__
        retained_evidence.outputs = retained_outputs
        prior_blobs = {
            f"{prior_case.as_posix()}/schedule-cover.json": (self.directory / "schedule-cover.json").read_bytes(),
            f"{prior_case.as_posix()}/public/scenario/CounterScenario.java": (
                self.directory / "public/scenario/CounterScenario.java"
            ).read_bytes(),
            **{
                rel: (self.root / rel).read_bytes()
                for rel in (
                    "examples/tools/targets/schedule_explorer.py",
                    "examples/tools/targets/java/schedules/ScheduleController.java",
                    "examples/tools/targets/java/schedules/ScheduleMain.java",
                )
            },
        }
        with patch.object(project_schedule_cover.job_setup, "shown", side_effect=lambda _rev, rel: prior_blobs.get(rel)):
            self.assertEqual(
                read(evidence=retained_evidence, collector_case=prior_case, source_commit="a" * 40)["kind"],
                "schedule cover",
            )
            rt_bytes = (out / "runtime.json").read_bytes()
            (out / "runtime.json").write_text("{}")
            with self.assertRaisesRegex(Problem, "workspace copy differs"):
                read(evidence=retained_evidence, collector_case=prior_case, source_commit="a" * 40)
            (out / "runtime.json").write_bytes(rt_bytes)
        with patch.object(project_schedule_cover.job_setup, "shown", return_value=None):
            with self.assertRaisesRegex(Problem, "missing registered schedule input"):
                read(source_commit="a" * 40)
        # The launcher precedes the compiled scenario. Matching stage digests
        # must not allow a second copy of any launcher class.
        cp_path = stage_path.with_name("classpath.json")
        cp_bytes = cp_path.read_bytes()
        for helper in ("ScheduleMain.class", "ScheduleMain$Call.class", "ScheduleMain$Observer.class"):
            listing = json.loads(cp_bytes)
            listing[-1]["classes"].append(helper)
            cp_path.write_text(json.dumps(listing))
            stage_path.write_text(json.dumps({**original, "classpathSha256": sha(cp_path.read_bytes())}))
            with self.subTest(helper=helper), self.assertRaisesRegex(Problem, "shadow ScheduleMain"):
                read()
        cp_path.write_bytes(cp_bytes)
        stage_path.unlink()
        with self.assertRaisesRegex(Problem, "missing schedule-cover output"):
            read()
        for field, value in (("side", "parent"), ("claim", "F.1"), ("verdict", "refuted"), ("runLimit", 10),
                             ("maxTransitions", 20), ("complete", 1), ("replayRuns", 2), ("objective", "first-outside-witness"),
                             ("receiptSha256", "c" * 64), ("classpathSha256", "c" * 64), ("recordsSha256", "c" * 64)):
            with self.subTest(field=field), self.assertRaisesRegex(Problem, "stage record disagrees"):
                stage_path.write_text(json.dumps({**original, field: value}))
                read()
        for field, value in (("memoryModel", "other"), ("vmOptions", []), ("jdk", {"JAVA_VERSION": "8"})):
            receipt_path.write_text(json.dumps({**receipt, field: value}))
            stage_path.write_text(json.dumps({**original, "receiptSha256": sha(receipt_path.read_bytes())}))
            with self.subTest(field=field), self.assertRaisesRegex(Problem, "JDK or registered JVM"):
                read()

    def test_role_admission_and_control_dependencies_withhold_cleanly_after_full_validation(self):
        import contextlib
        import io
        import unittest.mock
        import project_environment
        import project_evidence
        import project_worker
        from targets import schedule_explorer

        # Add C.2 (blocked directly) and C.3 (depends on control C.2).
        self.question["claims"].extend([
            {
                "claim": "C.2",
                "actors": 2,
                "scenario": {"class": "CounterScenario", "source": "public/scenario/CounterScenario.java", "sha256": self.scenario_sha},
                "allowed": ["x=2"],
                "expected": {"parent": "established", "fix": "established"},
            },
            {
                "claim": "C.3",
                "actors": 2,
                "scenario": {"class": "CounterScenario", "source": "public/scenario/CounterScenario.java", "sha256": self.scenario_sha},
                "allowed": ["x=2"],
                "expected": {"parent": "refuted", "fix": "established"},
            },
        ])
        claims = [
            {"id": "F.1", "role": "Control", "subjectId": "subj-1", "falsifier": "f", "control": "F.1", "statement": "s", "domain": "d", "basis": "b", "expected": {"parent": {"return": "count=1"}, "fix": {"return": "count=1"}}},
            {"id": "C.1", "role": "Intent", "subjectId": "subj-1", "falsifier": "f", "control": "F.1", "statement": "s", "domain": "d", "basis": "b"},
            {"id": "C.2", "role": "Control", "subjectId": "subj-1", "falsifier": "f", "control": "F.1", "statement": "s", "domain": "d", "basis": "b"},
            {"id": "C.3", "role": "Variation", "subjectId": "subj-1", "falsifier": "f", "control": "C.2", "statement": "s", "domain": "d", "basis": "b"},
        ]
        self.pair["routingSha256"] = "9" * 64
        (self.directory / "comparison.json").write_text(json.dumps(self.pair, indent=2) + "\n")

        fake_gate = {
            "eligible": ["F.1", "C.1"],
            "blocked": project_environment.with_control_stops(claims, {"C.2": "upstream-test role unavailable"}),
            "prepared": {},
            "roleStops": {"upstream-test": "upstream-test role unavailable"},
        }

        # Invalid bound on blocked claim C.2 must STILL fail full pre-filter validation!
        self.question["claims"][1]["runLimits"] = {"parent": -5}
        self.write_registration(claims_override=claims)
        with unittest.mock.patch("project_routing.checked", return_value={"decision": "build-proof", "rows": [{"id": "subj-1"}]}), \
                unittest.mock.patch("project_environment.admission", return_value=fake_gate):
            with self.assertRaisesRegex(Problem, "runLimits must assign positive integers"):
                project_evidence.job_manifest(self.root, self.pair)

        # Fix C.2's bound: C.1 runs, C.2 and C.3 run zero searches and each gets one explicit withheld reason.
        self.question["claims"][1].pop("runLimits")
        self.write_registration(claims_override=claims)
        job_id = "20261221-080200-gated"
        with unittest.mock.patch("project_routing.checked", return_value={"decision": "build-proof", "rows": [{"id": "subj-1"}]}), \
                unittest.mock.patch("project_environment.admission", return_value=fake_gate), \
                unittest.mock.patch.object(project_worker, "ROOT", self.root), \
                unittest.mock.patch.object(project_evidence, "ROOT", self.root), \
                unittest.mock.patch.object(project_schedule_cover, "ROOT", self.root), \
                unittest.mock.patch.object(project_worker, "original_jars", lambda h, t: copy.deepcopy(self.jars)), \
                unittest.mock.patch.object(project_worker, "rebuilt", return_value=(self.kept, copy.deepcopy(self.jars), [])), \
                unittest.mock.patch.object(project_worker.public_comparison, "replay", self.fake_replay), \
                unittest.mock.patch.object(schedule_explorer, "explore_case", self.fake_explore_case), \
                unittest.mock.patch.dict(project_worker.os.environ, {"VERIFY_JOB_ID": job_id, "ITL_READINESS_M2": str(self.kept)}):
            with contextlib.redirect_stdout(io.StringIO()):
                project_worker.main(self.directory)

        # Independent workers may start in either order. The published rows still follow registration order.
        self.assertCountEqual([(c["claim"], c["side"]) for c in self.explore_calls], [("C.1", "parent"), ("C.1", "fix")])
        raw = json.loads((self.directory / "runs" / job_id / "execution.json").read_bytes())
        self.assertEqual([(r["claim"], r["side"]) for r in raw["rows"] if r["kind"] == "schedule-cover"],
                         [("C.1", "parent"), ("C.1", "fix")])
        self.assertEqual(len(raw["rows"]), 8)
        rows_by_key = {(r["claim"], r["side"]): r for r in raw["rows"]}
        self.assertEqual(rows_by_key[("C.2", "parent")]["blocker"], "upstream-test role unavailable")
        self.assertEqual(rows_by_key[("C.3", "fix")]["blocker"], "independent control is blocked: upstream-test role unavailable")

    def test_independent_schedule_when_all_finite_questions_are_withheld(self):
        from unittest.mock import patch
        import project_environment
        import project_review

        self.pair["routingSha256"] = "9" * 64
        (self.directory / "comparison.json").write_text(json.dumps(self.pair))
        claims = self.plan["claims"]
        claims.append({**claims[0], "id": "C.2"})
        for claim in claims:
            claim.update(subjectId="s", falsifier="f")
            claim.setdefault("control", claim["id"])
        self.question["claims"].append({**self.question["claims"][0], "claim": "C.2"})
        self.write_registration(claims_override=claims)
        blocked = project_environment.with_control_stops(claims, {"F.1": "missing upstream tests"})
        self.assertEqual(set(blocked), {"F.1", "C.1"})
        gate = {"eligible": ["C.2"], "blocked": blocked, "prepared": {}, "roleStops": {}}
        self.enterContext(patch("project_routing.checked", return_value={"decision": "build-proof", "rows": [{"id": "s"}]}))
        self.enterContext(patch("project_environment.admission", return_value=gate))
        self.enterContext(patch.object(self, "fake_replay", side_effect=AssertionError("ran a withheld caller")))
        job = "20261221-080201-only-schedules"
        _, raw = self.run_worker_job(job)
        out = self.directory / "runs" / job
        self.assertFalse((out / "observations.json").exists())
        self.assertNotIn("measurement", raw)
        self.assertCountEqual([(c["claim"], c["side"]) for c in self.explore_calls], [("C.2", "parent"), ("C.2", "fix")])
        self.assertEqual({(r["claim"], r["side"]): r["blocker"] for r in raw["rows"] if r["kind"] == "open"},
                         {(k, s): reason for k, reason in blocked.items() for s in self.REVS})

        batch = self.root / "verification/batches/pr-made-up-452-proof.json"
        batch.parent.mkdir()
        batch.write_text(json.dumps({"rows": {"review": {"history": [{"job": job}]}}}))
        view = {"jobs": [{"id": job, "state": "collected", "result": {"where": "collected"}}]}
        self.enterContext(patch.object(project_schedule_cover.job_setup, "shown", side_effect=lambda rev, path: (self.root / path).read_bytes()))
        review = project_review.collect(self.root, self.pair, view)
        checked = {c["id"]: c["sides"] for c in review["claims"]}
        for ident in blocked:
            self.assertEqual([v["conclusion"] for v in checked[ident].values()], ["withheld at admission"] * 2)
        self.assertEqual([v["scheduleCover"]["verdict"] for v in checked["C.2"].values()], ["refuted", "established"])

        # Re-seal damaged outputs so the registration and deployment checks themselves must reject them.
        self.assertFalse(project_schedule_cover.all_finite_withheld({("F.1", "parent"): "finite", ("C.2", "parent"): "schedule-cover"}, {"blocked": blocked}))
        for missing in ("execution.json", "runtime.json"):
            receipt = self.collect_job(job)
            doc = json.loads(receipt.read_bytes())
            doc["outputs"] = [o for o in doc["outputs"] if o["path"] != (out / missing).relative_to(self.root).as_posix()]
            receipt.write_text(json.dumps(doc))
            with self.subTest(missing=missing), self.assertRaisesRegex(Problem, "withheld finite questions"):
                project_review.collect(self.root, self.pair, view)
        for changes in ({"observations": "observations.json"}, {"measurement": {}}, {"finiteWithheld": None}):
            (out / "execution.json").write_text(json.dumps({**raw, **changes}))
            self.collect_job(job)
            with self.assertRaisesRegex(Problem, "withheld finite questions"):
                project_review.collect(self.root, self.pair, view)
        (out / "execution.json").write_text(json.dumps(raw))
        stale_change = out / "change-plan/result.json"
        stale_change.parent.mkdir(parents=True)
        stale_change.write_text("{}")
        self.collect_job(job)
        with self.assertRaisesRegex(Problem, "withheld finite questions"):
            project_review.collect(self.root, self.pair, view)
        stale_change.unlink()
        stale_change.parent.rmdir()
        path = out / "runtime.json"
        runtime = json.loads(path.read_bytes())
        runtime["jdk"] = "other"
        path.write_text(json.dumps(runtime))
        raw["finiteWithheld"]["runtimeSha256"] = sha(path.read_bytes())
        (out / "execution.json").write_text(json.dumps(raw))
        self.collect_job(job)
        with self.assertRaisesRegex(Problem, "executed JDK"):
            project_review.collect(self.root, self.pair, view)

        self.public_comparison["questions"][0]["args"] = []
        (self.public / "comparison.json").write_text(json.dumps(self.public_comparison))
        self.explore_calls.clear()
        with self.assertRaisesRegex(ValueError, "incomplete question"):
            self.run_worker_job("20261221-080202-invalid-comparison")
        self.assertFalse(self.explore_calls)

    def test_input_inventory_admission_and_policy_drift_fail_at_earliest_boundary(self):
        import project_evidence
        import project_inputs

        with unittest.mock.patch.object(project_evidence, "ROOT", self.root):
            manifest = project_evidence.job_manifest(self.root, self.pair)
        job_spec = manifest["rows"][0]["override"]

        def tree_blobs():
            return {
                p.relative_to(self.root).as_posix(): p.read_bytes()
                for p in self.root.rglob("*")
                if p.is_file()
            }

        def check_admission(blobs):
            def show_many(_rev, paths):
                return {p: blobs.get(p) for p in paths}

            def list_files(_rev, prefixes):
                return [
                    k
                    for k in blobs
                    if any(k == pref or k.startswith(pref.rstrip("/") + "/") for pref in prefixes)
                ]

            return project_inputs.admission(job_spec, "deadbeef", show_many, list_files)

        base_blobs = tree_blobs()
        self.assertEqual(check_admission(base_blobs), [])
        job_spec["steps"][0]["timeout"] = "2100s"  # The 35-minute estimate is not the registered timeout.
        self.assertIn("step timeout", check_admission(base_blobs)[0])
        job_spec["steps"][0]["timeout"] = "8400s"

        # 1. Changed scenario source fails admission immediately.
        b1 = dict(base_blobs)
        scen_key = f"{self.CASE_REL}/public/scenario/CounterScenario.java"
        b1[scen_key] = b"public final class CounterScenario { int drift; }\n"
        self.assertTrue(any("changed registered" in msg for msg in check_admission(b1)))

        # 2. Missing scenario source fails admission immediately.
        b2 = dict(base_blobs)
        del b2[scen_key]
        self.assertTrue(any("missing registered project input" in msg for msg in check_admission(b2)))

        # 3. Unregistered helper dropped into public/scenario fails admission immediately.
        b3 = dict(base_blobs)
        b3[f"{self.CASE_REL}/public/scenario/ExtraHelper.java"] = b"class ExtraHelper {}\n"
        self.assertEqual(check_admission(b3), [f"new unregistered project input: {self.CASE_REL}/public/scenario/ExtraHelper.java"])

        # 4. Changed explorer or controller fails admission immediately.
        b4 = dict(base_blobs)
        b4["examples/tools/targets/schedule_explorer.py"] += b"\n# drift\n"
        self.assertEqual(check_admission(b4), ["changed registered project input: examples/tools/targets/schedule_explorer.py"])

        # 5. Changed search policy in schedule-cover.json fails admission and work_key immediately.
        changed_q = copy.deepcopy(self.question)
        changed_q["claims"][0]["objective"] = "first-outside-witness"
        b5 = dict(base_blobs)
        b5[f"{self.CASE_REL}/schedule-cover.json"] = (json.dumps(changed_q, indent=2) + "\n").encode()
        self.assertTrue(any("changed registered schedule question" in msg for msg in check_admission(b5)))

    def test_middle_external_dependency_roles_entry_equivalence_shadowing_and_readback_reuse(self):
        import contextlib
        import io
        import unittest.mock
        import zipfile
        import project_evidence
        from project_evidence import JobOutput
        import project_reuse as reuse
        import project_worker
        from targets import schedule_explorer

        # Build JUnit-shaped 3-JAR deployment: [original engine.jar, external dep.jar, original commons.jar]
        for side in ("parent", "fix"):
            eng = self.kept / side / "engine.jar"
            com = self.kept / side / "commons.jar"
            with zipfile.ZipFile(eng, "w") as zf:
                zf.writestr("org/junit/Engine.class", f"eng-{side}".encode())
            with zipfile.ZipFile(com, "w") as zf:
                zf.writestr("org/junit/Commons.class", f"com-{side}".encode())
            self.jars[side] = [
                {
                    "name": "engine.jar",
                    "sha256": sha(eng.read_bytes()),
                    "changedClasses": ["org/junit/Engine.class"],
                    "entries": {"count": 1, "sha256": "1" * 64},
                    "members": {"org/junit/Engine.class": sha(f"eng-{side}".encode())},
                },
                {
                    "name": "commons.jar",
                    "sha256": sha(com.read_bytes()),
                    "changedClasses": [],
                    "entries": [{"name": "org/junit/Commons.class", "sha256": "2" * 64}],
                },
            ]

        self.runtime_doc = {
            "cache": "prepared",
            "jdk": "jdk",
            "jdkReleaseSha256": sha(self.release.encode()),
            "sha256": {
                "parent/engine.jar": "ee" * 32,  # setupSha256 before attested entry-equivalent rebuild
                "dependencies/dep.jar": self.dep_sha,
                "parent/commons.jar": self.jars["parent"][1]["sha256"],
                "fix/engine.jar": self.jars["fix"][0]["sha256"],
                "fix/commons.jar": self.jars["fix"][1]["sha256"],
            },
            "deployments": {
                "pins": {
                    "classpath": {
                        "parent": ["parent/engine.jar", "dependencies/dep.jar", "parent/commons.jar"],
                        "fix": ["fix/engine.jar", "dependencies/dep.jar", "fix/commons.jar"],
                    },
                    "providers": {"org.junit.Engine": 0, "org.junit.Commons": 2},
                }
            },
        }
        (self.public / "runtime.json").write_text(json.dumps(self.runtime_doc, indent=2) + "\n")
        self.runtime_sha = sha((self.public / "runtime.json").read_bytes())
        self.handoff_doc["tasks"][0]["outputs"] = [
            {
                "path": "artifacts-parent.json",
                "sha256": "3" * 64,
                "contents": {
                    "step": "parent",
                    "revision": self.REVS["parent"],
                    "jars": [{**self.jars["parent"][0], "sha256": "ee" * 32}, self.jars["parent"][1]],
                },
            },
            {
                "path": "artifacts-fix.json",
                "sha256": "4" * 64,
                "contents": {"step": "fix", "revision": self.REVS["fix"], "jars": self.jars["fix"]},
            },
        ]
        (self.directory / "handoff.json").write_text(json.dumps(self.handoff_doc, indent=2) + "\n")
        self.write_registration()

        changes = [
            {
                "side": "parent",
                "jar": "engine.jar",
                "level": "entries",
                "setupSha256": "ee" * 32,
                "executedSha256": self.jars["parent"][0]["sha256"],
                "changedClasses": ["org/junit/Engine.class"],
            }
        ]
        replay_calls = 0

        def counting_replay(case_dir, record=False, authored=False):
            nonlocal replay_calls
            replay_calls += 1
            return self.fake_replay(case_dir, record=record, authored=authored)

        def run_once(job_id):
            with unittest.mock.patch.object(project_worker, "ROOT", self.root), \
                    unittest.mock.patch.object(project_evidence, "ROOT", self.root), \
                    unittest.mock.patch.object(project_schedule_cover, "ROOT", self.root), \
                    unittest.mock.patch.object(project_worker, "original_jars", lambda h, t: copy.deepcopy(self.handoff_doc["tasks"][0]["outputs"][0]["contents"]["jars"] if False else {"parent": [{**self.jars["parent"][0], "sha256": "ee" * 32}, self.jars["parent"][1]], "fix": self.jars["fix"]})), \
                    unittest.mock.patch.object(project_worker, "rebuilt", return_value=(self.kept, copy.deepcopy(self.jars), copy.deepcopy(changes))), \
                    unittest.mock.patch.object(project_worker.scopes, "dependency", return_value=self.dep_path), \
                    unittest.mock.patch.object(project_worker.public_comparison, "replay", counting_replay), \
                    unittest.mock.patch.object(schedule_explorer, "explore_case", self.fake_explore_case), \
                    unittest.mock.patch.dict(project_worker.os.environ, {"VERIFY_JOB_ID": job_id, "ITL_READINESS_M2": str(self.kept), reuse.FRESH: ""}):
                with contextlib.redirect_stdout(io.StringIO()):
                    project_worker.main(self.directory)
            self.collect_job(job_id)
            return json.loads((self.directory / "runs" / job_id / "execution.json").read_bytes())

        job1 = "20261221-080300-junit-shape-1"
        raw1 = run_once(job1)
        self.assertEqual(replay_calls, 1)
        # Check roles derived for JUnit's middle external dependency: [original, dependency, original]!
        parent_call = next(c for c in self.explore_calls if c["side"] == "parent")
        self.assertEqual([e["role"] for e in parent_call["entries"]], ["original", "dependency", "original"])

        evidence1 = JobOutput(self.root, job1)
        out1 = self.directory / "runs" / job1
        by_key1 = {(r["claim"], r["side"]): r for r in raw1["rows"]}
        qual_parent = project_schedule_cover.qualify(
            self.root, self.directory, by_key1[("C.1", "parent")], self.plan, raw1, out1, evidence=evidence1
        )
        self.assertEqual(
            qual_parent["scheduleCover"]["archiveBindings"],
            [
                {"file": "engine.jar", "sha256": self.jars["parent"][0]["sha256"], "binding": "entries", "setupSha256": "ee" * 32},
                {"file": "commons.jar", "sha256": self.jars["parent"][1]["sha256"], "binding": "bytes"},
            ],
        )

        # JVM readback reuse stays independent of schedule code changes: edit schedule_explorer.py -> finite readbacks reused (replay_calls stays 1), schedules run anew!
        (self.root / "examples/tools/targets/schedule_explorer.py").write_bytes(
            (self.root / "examples/tools/targets/schedule_explorer.py").read_bytes() + b"\n# schedule explorer update\n"
        )
        job2 = "20261221-080301-junit-shape-2"
        raw2 = run_once(job2)
        self.assertEqual(replay_calls, 1)
        self.assertEqual(raw2["measurement"]["reused"]["from"], job1)
        self.assertEqual(len(self.explore_calls), 4)

        # Negative controls on qualification: swapped sides, reordered dependencies, and shadowing helper class!
        # (a) Swapped sides: pass fix row's receipt under parent side -> refused!
        by_key2 = {(r["claim"], r["side"]): r for r in raw2["rows"]}
        out2 = self.directory / "runs" / job2
        swapped_row = {**by_key2[("C.1", "parent")], "receipt": by_key2[("C.1", "fix")]["receipt"]}
        with self.assertRaisesRegex(Problem, "evidence path differs from the registered claim or side"):
            project_schedule_cover.qualify(self.root, self.directory, swapped_row, self.plan, raw2, out2)

        # (b) Reordered dependencies in classpath.json -> refused!
        cp_file = out2 / "schedule-cover/C.1/fix/classpath.json"
        orig_cp = json.loads(cp_file.read_text())
        reordered_cp = [orig_cp[0], orig_cp[2], orig_cp[1], orig_cp[3]]
        cp_file.write_text(json.dumps(reordered_cp, indent=2) + "\n")
        with self.assertRaisesRegex(Problem, "ordered classpath, roles or archive digests differ"):
            project_schedule_cover.qualify(self.root, self.directory, by_key2[("C.1", "fix")], self.plan, raw2, out2)

        # (c) Scenario helper shadowing org/junit/Engine.class -> refused!
        shadow_cp = copy.deepcopy(orig_cp)
        shadow_cp[-1]["classes"] = ["CounterScenario.class", "org/junit/Engine.class"]
        cp_file.write_text(json.dumps(shadow_cp, indent=2) + "\n")
        with self.assertRaisesRegex(Problem, "shadows project class org/junit/Engine.class"):
            project_schedule_cover.qualify(self.root, self.directory, by_key2[("C.1", "fix")], self.plan, raw2, out2)

    def test_five_stages_t213_rejected_receipt_wrong_prediction_and_sibling_preservation(self):
        import contextlib
        import io
        import unittest.mock
        import project_evidence
        from project_evidence import JobOutput
        import project_worker
        from targets import schedule_explorer

        # Register 4 schedule claims exercising all 5 stages + secondary check + wrong prediction + T2.13 checker rejection.
        self.question = {
            "schema": "schedule-cover-question/v1",
            "claims": [
                {
                    "claim": "C.1",
                    "actors": 2,
                    "scenario": {"class": "CounterScenario", "source": "public/scenario/CounterScenario.java", "sha256": self.scenario_sha},
                    "allowed": ["x=2"],
                    "expected": {"parent": "refuted", "fix": "refuted"},  # fix will be established -> unexpected difference!
                },
                {
                    "claim": "C.2",
                    "actors": 2,
                    "scenario": {"class": "CounterScenario", "source": "public/scenario/CounterScenario.java", "sha256": self.scenario_sha},
                    "allowed": ["x=2"],
                    "expected": {"parent": "refuted", "fix": "established"},
                    "runLimits": {"parent": 20000, "fix": 1},  # fix stops at 1 run -> limit-reached!
                    "additionalParentCheck": {"allowed": ["x=1", "x=2"], "expected": "established"},
                },
                {
                    "claim": "C.3",
                    "actors": 2,
                    "scenario": {"class": "CounterScenario", "source": "public/scenario/CounterScenario.java", "sha256": self.scenario_sha},
                    "allowed": ["x=2"],
                    "expected": {"parent": "refuted", "fix": "established"},
                    "objective": "first-outside-witness",
                },
                {
                    "claim": "C.4",
                    "actors": 2,
                    "scenario": {"class": "CounterScenario", "source": "public/scenario/CounterScenario.java", "sha256": self.scenario_sha},
                    "allowed": ["x=2"],
                    "expected": {"parent": "refuted", "fix": "established"},
                },
            ],
        }
        claims = [
            {"id": cid, "role": "Control" if cid == "F.1" else "Intent", "statement": "s", "domain": "d", "basis": "b",
             **({"expected": {"parent": {"return": "count=1"}, "fix": {"return": "count=1"}}} if cid == "F.1" else {})}
            for cid in ("F.1", "C.1", "C.2", "C.3", "C.4")
        ]
        self.write_registration(claims_override=claims)

        def staged_explore_case(jdk, sources, scenario, actors, entries, out, **options):
            out = Path(out)
            side = out.name
            claim = out.parent.name
            if (claim, side) == ("C.1", "parent"):
                # Stage 1: failure BEFORE receipt.json is written.
                raise schedule_explorer.Stop("javac failed on CounterScenario")
            if (claim, side) == ("C.2", "parent"):
                # Stage 2: controller refusal during exploration.
                rec = self.fake_explore_case(jdk, sources, scenario, actors, entries, out, **options)
                with gzip.open(out / "runs.jsonl.gz", "rt") as gz:
                    first = json.loads(next(gz))
                first["terminal"] = {"kind": "refused", "class": "jdk-summary", "at": "T0.run()V:0", "why": "unsupported native"}
                with gzip.open(out / "runs.jsonl.gz", "wt") as gz:
                    gz.write(json.dumps(first) + "\n")
                updated = {
                    **rec,
                    "complete": False,
                    "runs": 1,
                    "transitions": len(first["events"]),
                    "terminals": [],
                    "replays": [],
                    "refusal": {**first["terminal"], "run": 0},
                    "records": {"file": "runs.jsonl.gz", "sha256": sha((out / "runs.jsonl.gz").read_bytes())},
                }
                (out / "receipt.json").write_text(json.dumps(updated, indent=2) + "\n")
                return updated
            if (claim, side) == ("C.4", "parent"):
                # Stage 4 (Pulsar T2.13): receipt.json IS written, but records fail independent schedule_cover.verify!
                rec = self.fake_explore_case(jdk, sources, scenario, actors, entries, out, **options)
                with gzip.open(out / "runs.jsonl.gz", "rt") as gz:
                    rows = [json.loads(line) for line in gz]
                rows[1]["given"] = [1, 1, 1]  # schedule drift -> checker rejects!
                with gzip.open(out / "runs.jsonl.gz", "wt") as gz:
                    for r in rows:
                        gz.write(json.dumps(r) + "\n")
                updated = {**rec, "records": {"file": "runs.jsonl.gz", "sha256": sha((out / "runs.jsonl.gz").read_bytes())}}
                (out / "receipt.json").write_text(json.dumps(updated, indent=2) + "\n")
                return updated
            return self.fake_explore_case(jdk, sources, scenario, actors, entries, out, **options)

        job_id = "20261221-080400-stages"
        with unittest.mock.patch.object(project_worker, "ROOT", self.root), \
                unittest.mock.patch.object(project_evidence, "ROOT", self.root), \
                unittest.mock.patch.object(project_schedule_cover, "ROOT", self.root), \
                unittest.mock.patch.object(project_worker, "original_jars", lambda h, t: copy.deepcopy(self.jars)), \
                unittest.mock.patch.object(project_worker, "rebuilt", return_value=(self.kept, copy.deepcopy(self.jars), [])), \
                unittest.mock.patch.object(project_worker.public_comparison, "replay", self.fake_replay), \
                unittest.mock.patch.object(schedule_explorer, "explore_case", staged_explore_case), \
                unittest.mock.patch.dict(project_worker.os.environ, {"VERIFY_JOB_ID": job_id, "ITL_READINESS_M2": str(self.kept)}):
            with contextlib.redirect_stdout(io.StringIO()):
                project_worker.main(self.directory)
        self.collect_job(job_id)

        evidence = JobOutput(self.root, job_id)
        out = self.directory / "runs" / job_id
        raw = json.loads((out / "execution.json").read_bytes())
        by_key = {(r["claim"], r["side"]): r for r in raw["rows"]}

        def qual(claim, side):
            return project_schedule_cover.qualify(
                self.root, self.directory, by_key[(claim, side)], self.plan, raw, out, evidence=evidence
            )

        # C.1/parent: before-receipt open row; sibling C.1/fix preserved and reports unexpected difference against wrong prediction!
        c1_p, c1_f = qual("C.1", "parent"), qual("C.1", "fix")
        self.assertEqual((c1_p["kind"], c1_p["stage"]), ("open", "before-receipt"))
        self.assertIn("Failure before a schedule-cover receipt", c1_p["blocker"])
        self.assertEqual((c1_f["kind"], c1_f["conclusion"], c1_f["stage"]), ("schedule cover", "unexpected difference", "completed-search"))

        # C.2/parent: controller-refusal; C.2/fix: limit-reached!
        c2_p, c2_f = qual("C.2", "parent"), qual("C.2", "fix")
        self.assertEqual((c2_p["kind"], c2_p["stage"]), ("open", "controller-refusal"))
        self.assertEqual((c2_f["kind"], c2_f["stage"]), ("open", "limit-reached"))

        # C.3/parent: early-stop-witness (incomplete, refuted); C.3/fix: completed-search (complete cover despite same objective!).
        c3_p, c3_f = qual("C.3", "parent"), qual("C.3", "fix")
        self.assertEqual((c3_p["kind"], c3_p["conclusion"], c3_p["stage"]), ("schedule counterexample", "matched", "early-stop-witness"))
        self.assertEqual(c3_p["scheduleCover"]["replayRuns"], 1)
        self.assertEqual((c3_f["kind"], c3_f["conclusion"], c3_f["stage"]), ("schedule cover", "matched", "completed-search"))

        # C.4/parent (Pulsar T2.13): receipt IS present and retained, rejected by independent checker, never mislabeled as missing receipt or turned into verdict; sibling C.4/fix preserved!
        c4_p, c4_f = qual("C.4", "parent"), qual("C.4", "fix")
        self.assertEqual((c4_p["kind"], c4_p["conclusion"], c4_p["stage"]), ("open", "open", "checker-rejection"))
        self.assertTrue(c4_p["receipt"].endswith("/receipt.json"))
        self.assertIn("Schedule-cover receipt present", c4_p["blocker"])
        self.assertIn("did not follow the schedule", c4_p["blocker"])
        self.assertEqual((c4_f["kind"], c4_f["conclusion"]), ("schedule cover", "matched"))

        # Altered records or altered source on an accepted sibling fail qualification immediately.
        (out / "schedule-cover/C.4/fix/runs.jsonl.gz").write_bytes(b"corrupted")
        with self.assertRaisesRegex(Problem, "collector receipt does not vouch for"):
            qual("C.4", "fix")


if __name__ == "__main__":
    unittest.main()
