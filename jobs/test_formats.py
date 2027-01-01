#!/usr/bin/env python3
"""Tests of the second job format (itl-job/v2) through the pipeline's own entry point, jobs/pipeline.py: each in a
throwaway git repository, as verification/test_pipeline.py's are, and with the same helper.

  python3 jobs/test_formats.py

What they show is the brief's test of generality: a job that has nothing to do with Java or a checker uses the same
submission, scheduling, artifact, reporting and retry services, on a PATH with no checker on it; a job that says it
runs tests is held to evidence of them; a required output that is missing leaves a job unfulfilled whatever it
exited with; and a verification job that ran exactly as expected may have refuted its claim.
"""

import argparse
import contextlib
import io
import itertools
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "verification"))
os.environ["VERIFY_MACHINE_CONFIG"] = ""        # this machine's runner settings are not a test's
os.environ.setdefault("ITL_ORIGINALS_OFF", "1")
import pipeline  # noqa: E402
import test_pipeline  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

sandbox = pipeline.sandbox
DESCRIPTION = "A stub job of the second format, for testing the pipeline itself."
# What a machine with no checker still has: a shell, git, and the few commands the steps here call.
BARE = ["bash", "env", "sed", "git", "tar", "python3", "mkdir", "sha256sum", "cat", "sleep", "true", "false", "timeout"]


class Repo(test_pipeline.Repo):
    ENTRY = "jobs/pipeline.py"

    def submit2(self, title, purpose, *args, env=None):
        out = self.pipeline("submit", "--title", title, "--description", DESCRIPTION, "--purpose", purpose, *args, env=env).stdout
        return out.split("verification/jobs/")[1].split(".json")[0].rsplit("/", 1)[-1]

    def job(self, job_id):
        return json.loads(self.job_path(job_id).read_text())


class ACommandTheJobWillNotFind(unittest.TestCase):
    """2026-12-06: a step called `rg`, which agents have in their own shells, and failed 127 in the job."""

    def test_a_step_calling_a_command_on_no_folder_of_path_is_named_and_the_shells_own_words_are_not(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "present").write_text("#!/bin/sh\n")
            (Path(folder) / "present").chmod(0o755)
            steps = [{"run": "cd src && present -n x | absent-one; FOO=1 present \"a|b\" # absent-in-a-comment"},
                     {"run": "for f in *; do present $f; done; ./made-here.sh $(absent-two) && present"}]
            self.assertEqual(pipeline.unfound_commands(steps, path=folder), [(1, "absent-one"), (2, "absent-two")])


class SecondFormat(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()
        self.addCleanup(self.repo.close)

    def bare_path(self):
        """A PATH with a shell, git and coreutils on it and nothing else: no java, no jbmc, no cargo, no bwrap."""
        bare = Path(tempfile.mkdtemp(prefix="bare-path-"))
        self.addCleanup(shutil.rmtree, bare, True)
        for name in BARE:
            (bare / name).symlink_to(shutil.which(name))
        return {"PATH": str(bare), "JAVA_HOME": "", "JBMC": "", "TLA2TOOLS": ""}

    def run_all(self, env=None):
        self.repo.commit("jobs")
        return self.repo.pipeline("run", "--rev", "HEAD", env=env).stdout


class AJobThatIsNotVerification(SecondFormat):
    def test_named_parent_and_fix_reports_survive_a_zero_test_preparation(self):
        script = self.repo.dir / "example-test.py"
        script.write_text("""import pathlib, sys, unittest
from xml.etree import ElementTree as xml
side, dest = sys.argv[1:]
class Change(unittest.TestCase):
    def test_value(self):
        if side == 'skip':
            self.skipTest('optional fixture absent')
        self.assertEqual(side, 'fix')
result = unittest.TestResult()
Change('test_value').run(result)
suite = xml.Element('testsuite', name='Change')
case = xml.SubElement(suite,'testcase',classname='Change',name='test_value')
if result.failures: xml.SubElement(case,'failure')
if result.skipped: xml.SubElement(case,'skipped',message=result.skipped[0][1])
target = pathlib.Path(dest)
target.parent.mkdir(parents=True,exist_ok=True)
xml.ElementTree(suite).write(target)
sys.exit(0 if result.wasSuccessful() else 1)
""")
        test = "Change.test_value"
        ids = {}
        for fixture in ("both", "missing", "skipped"):
            ident = self.repo.submit2("Named test "+fixture,"test","--run","true")
            job = self.repo.job(ident)
            job["steps"] = [{"name":"prepare","run":"true","phase":"build"}]
            for side in ("parent","fix"):
                mode = "skip" if fixture=="skipped" and side=="fix" else side
                report = f"actual/{side}/results.xml"
                population = ["Change.absent"] if fixture=="missing" and side=="fix" else [test]
                promise = {"population":population,"changed":population,"reports":[report],
                           **({"failing":[test]} if side=="parent" else {})}
                job["steps"].append({"name":side,"run":f"python3 example-test.py {mode} {report}","phase":"test",
                                     "promises":{"tests":promise},"expectExit":1 if side=="parent" else 0})
            self.repo.job_path(ident).write_text(json.dumps(job))
            ids[fixture] = ident
        self.repo.commit("Registered evidence steps")
        self.repo.pipeline("run","--rev","HEAD")
        for fixture,ident in ids.items():
            result = self.repo.result(ident,collected=False)
            prep,parent,fix = result["steps"]
            self.assertEqual(prep["status"],"passed")
            self.assertEqual((parent["status"],parent["evidence"][0]["failed"]),("passed",1))
            self.assertEqual(fix["status"],"passed" if fixture=="both" else "failed")
            if fixture=="skipped":
                self.assertIn("optional fixture absent",str(fix["unmet"]))
            if fixture=="missing":
                self.assertIn("Change.absent",str(fix["unmet"]))

    @unittest.skipUnless(test_pipeline.SYSTEMD, "systemd-run --user --scope is not available here")
    def test_a_report_counts_although_what_the_step_left_running_ends_late(self):
        """Whatever a step leaves running is stopped before its report is read, which can take longer than the step."""
        repo = Repo(isolation="systemd")
        self.addCleanup(repo.close)
        write = """import pathlib; pathlib.Path('results.xml').write_text('<testsuite><testcase classname="Change" name="test_value"/></testsuite>')"""
        (repo.dir / "example-test.py").write_text(write)
        ident = repo.submit2(repo.dir.name + " leaves something running",  # this machine's tests share one systemd
                             "test", "--run", "true")
        job = repo.job(ident)
        job["steps"] = [{"name": "test", "phase": "test", "run": "python3 example-test.py; (trap '' TERM; sleep 1.5) &",
                         "promises": {"tests": {"population": ["Change.test_value"], "changed": ["Change.test_value"], "reports": ["results.xml"]}}}]
        repo.job_path(ident).write_text(json.dumps(job))
        repo.commit("A step that leaves something running")
        repo.pipeline("run", "--rev", "HEAD")
        step = repo.result(ident, collected=False)["steps"][0]
        self.assertEqual((step["status"], step["evidence"][0]["executed"]), ("passed", 1), step.get("unmet"))

    def test_a_non_java_job_is_submitted_scheduled_kept_reported_and_retried_where_no_checker_is_installed(self):
        bare = self.bare_path()
        group = self.repo.dir / "group"
        group.write_text("0::/feature-loop-single-example.scope/sub\n")
        scope = pipeline.sha256(b"single-example\0" + os.fsencode(self.repo.dir.resolve()))
        bare.update(VERIFY_CGROUP_FILE=str(group), ITL_JOB_TURN=scope + ":3:21")
        (self.repo.dir / "README.md").write_text("what the artifact is made from\n")
        job_id = self.repo.submit2("Pack the manifest", "build", "--label", "project:docs", "--capability", "packing",
                                   "--case", "D01", "--phase", "build", "--output", "out/manifest.txt",
                                   "--session", "pack-author", "--by", "packager",
                                   "--run", "mkdir -p out && sha256sum README.md > out/manifest.txt", env=bare)
        job = self.repo.job(job_id)
        self.assertEqual((job["schema"], job["purpose"], job["case"], job["labels"]),
                         ("itl-job/v2", "build", "D01", {"project": ["docs"], "capability": ["packing"]}))
        self.assertEqual((self.repo.job_path(job_id).parent / job["$schema"]).resolve(), self.repo.dir.resolve() / "jobs/schema/job.schema.json")
        self.assertNotIn("capabilities", job)       # what the first format requires: a runner of before does not run this
        self.assertEqual(pipeline.workload_name(job), "generic")
        old_id = self.repo.submit("A job of the first format beside it", "--run", "true", env=bare)
        out = self.run_all(env=bare)
        self.assertIn(f"{job_id}: passed", out)
        self.assertIn(f"{old_id}: passed", out)
        result = self.repo.result(job_id, collected=False)
        self.assertEqual(result["schema"], "itl-job-result/v2")
        # The record of the machine asks for no checker, and the job's own requirements were looked for on PATH alone.
        self.assertEqual(sorted(result["environment"]["tools"]), ["coreutils", "git", "systemd"])
        self.assertEqual((result["status"], result["execution"]["status"], result["fulfillment"]), ("passed", "passed", {"state": "fulfilled", "unmet": []}))
        self.assertNotIn("conclusion", result)      # the generic workload concludes nothing
        declared, = result["declared"]
        self.assertEqual((declared["path"], declared["required"], declared["state"], declared["producer"]),
                         ("out/manifest.txt", True, "added", result["attempt"]["id"]))
        self.assertEqual(result["outputs"][0]["sha256"], pipeline.sha256((self.repo.dir / "verification/.state/results" / job_id / "outputs/out/manifest.txt").read_bytes()))
        step, = result["steps"]
        self.assertEqual((step["phase"], step["network"]["mode"]), ("build", "host"))
        timing = result["timing"]
        self.assertEqual((timing["requestedSteps"]["state"], timing["requestedSteps"]["ran"], timing["elapsed"]["state"], timing["preparation"]["state"]),
                         ("measured", 1, "measured", "measured"))
        self.assertEqual(list(timing["byPhase"]), ["build"])
        self.assertEqual(self.repo.result(old_id, collected=False)["schema"], "verification-result/v1")
        # Collected, reported and checked like any other.
        self.assertIn(f"{job_id}: passed: applied 1", self.repo.pipeline("collect", env=bare).stdout)
        self.assertTrue((self.repo.dir / "out/manifest.txt").exists())
        collected = self.repo.result(job_id)
        self.assertEqual(collected["job"]["spec"]["submitted"], job["submitted"])
        self.assertEqual(job["submitted"]["turn"], {"leg": 3, "cycle": 21})
        self.assertEqual((self.repo.collected(job_id) / collected["$schema"]).resolve(), self.repo.dir.resolve() / "jobs/schema/result.schema.json")
        self.assertEqual(pipeline.validate(collected, "result.schema.json"), [])
        self.assertEqual(self.repo.pipeline("validate", env=bare).returncode, 0)
        self.assertIn("packing", self.repo.pipeline("report", "--capability", "packing", env=bare).stdout)
        # A retry with other resources is a new job that names the old one; it is a job of the same format.
        again = self.repo.pipeline("resubmit", job_id, "--memory", "300M", env=bare).stdout
        new = self.repo.job(again.split("verification/jobs/")[1].split(".json")[0])
        self.assertEqual((new["schema"], new["supersedes"], new["resources"]["memory"], new["purpose"]), ("itl-job/v2", job_id, "300M", "build"))

    def test_a_required_output_that_is_missing_leaves_the_job_unfulfilled_though_every_step_exited_zero(self):
        missing = self.repo.submit2("Say it wrote a file", "build", "--output", "out/a.txt", "--run", "true")
        optional = self.repo.submit2("May write a file", "build", "--optional-output", "out/b.txt", "--run", "true")
        stopped = self.repo.submit2("Stops before it writes", "build", "--output", "out/c.txt",
                                    "--step", "fail", "exit 3", "--step", "write", "mkdir -p out && echo c > out/c.txt")
        self.run_all()
        result = self.repo.result(missing, collected=False)
        self.assertEqual((result["status"], result["execution"]["status"], result["execution"]["stopped"]), ("failed", "passed", None))
        self.assertEqual(result["fulfillment"]["state"], "unfulfilled")
        self.assertEqual([(u["kind"], u["path"], u["state"]) for u in result["fulfillment"]["unmet"]], [("output", "out/a.txt", "missing")])
        self.assertIn("not fulfilled: required output out/a.txt is not there (missing)", result["summary"])
        self.assertTrue(any("the job is not fulfilled without it" in a for a in result["attention"]))
        result = self.repo.result(optional, collected=False)
        self.assertEqual((result["status"], result["fulfillment"]["state"], result["declared"][0]["state"]), ("passed", "fulfilled", "missing"))
        result = self.repo.result(stopped, collected=False)
        self.assertEqual((result["status"], result["declared"][0]["state"]), ("failed", "never-reached"))
        self.assertEqual(result["execution"]["stopped"], {"step": 1, "name": "fail", "reason": "exit", "exitCode": 3})
        self.assertEqual(result["execution"]["skipped"], [{"step": 2, "why": "an earlier step failed"}])
        self.assertEqual([u["kind"] for u in result["fulfillment"]["unmet"]], ["step", "skipped", "output"])


class AJobThatSaysItRunsTests(SecondFormat):
    def test_real_tests_are_counted_and_a_step_that_ran_none_has_not_kept_its_promise(self):
        (self.repo.dir / "test_sums.py").write_text(
            "import unittest\n\nclass Sums(unittest.TestCase):\n    def test_one(self):\n        self.assertEqual(1 + 1, 2)\n"
            "    def test_two(self):\n        self.assertEqual(2 + 2, 4)\n\nif __name__ == '__main__':\n    unittest.main()\n")
        real = self.repo.submit2("Run the sums' tests", "test", "--phase", "test", "--tests", "2", "--run", "python3 test_sums.py")
        none = self.repo.submit2("Says it runs tests and compiles only", "test", "--phase", "test", "--tests", "1",
                                 "--step", "compile", "python3 -m py_compile test_sums.py", "--step", "after", "true")
        compile_only = self.repo.submit2("Compiles, and promises nothing", "build", "--run", "python3 -m py_compile test_sums.py")
        self.run_all()
        result = self.repo.result(real, collected=False)
        tests, = result["steps"][0]["evidence"]
        self.assertEqual((result["status"], tests["type"], tests["source"], tests["executed"], tests["unmet"]), ("passed", "tests", "log: unittest", 2, []))
        result = self.repo.result(none, collected=False)
        step = result["steps"][0]
        # The step's process went as expected (VF-070: three builds stopped at a test compile and their job passed).
        self.assertEqual((result["status"], step["status"], step["exitCode"], step["evidence"][0]["source"]), ("failed", "failed", 0, "none"))
        self.assertEqual(result["execution"]["stopped"]["reason"], "unmet-promise")
        self.assertEqual([u["kind"] for u in result["fulfillment"]["unmet"]], ["promise", "skipped"])
        self.assertIn("exited as expected and did not keep what it promised: 0 test(s) executed", " ".join(result["attention"]))
        self.assertNotIn("exited 0, expected 0", " ".join(result["attention"]))
        result = self.repo.result(compile_only, collected=False)
        self.assertEqual((result["status"], "evidence" in result["steps"][0]), ("passed", False))

    def test_an_expected_failing_assertion_is_a_fulfilled_job_and_not_a_build_failure(self):
        report = ('<testsuite name="Regression" tests="2"><testcase classname="Regression" name="holds"/>'
                  '<testcase classname="Regression" name="fails_before_the_fix"><failure message="expected 2, was 1"/></testcase></testsuite>')
        (self.repo.dir / "run_tests.sh").write_text(f"mkdir -p reports && cat > reports/TEST-Regression.xml <<'XML'\n{report}\nXML\nexit 1\n")
        expected = self.repo.submit2("The regression test fails on the revision before its fix", "test", "--expect-exit", "1",
                                     "--tests", "2", "--test-reports", "reports/*.xml", "--expect-failing", "fails_before_the_fix",
                                     "--run", "bash run_tests.sh")
        broke = self.repo.submit2("The build breaks before any test", "test", "--expect-exit", "1", "--tests", "1",
                                  "--test-reports", "reports/*.xml", "--expect-failing", "fails_before_the_fix", "--run", "exit 1")
        self.run_all()
        result = self.repo.result(expected, collected=False)
        tests, = result["steps"][0]["evidence"]
        self.assertEqual((result["status"], result["fulfillment"]["state"], tests["source"], tests["executed"], tests["failing"]),
                         ("passed", "fulfilled", "junit-xml", 2, ["Regression.fails_before_the_fix"]))
        result = self.repo.result(broke, collected=False)
        self.assertEqual((result["status"], result["execution"]["status"], result["fulfillment"]["state"]), ("failed", "passed", "unfulfilled"))


class AVerificationJobOfTheSecondFormat(SecondFormat):
    def test_a_job_that_ran_as_expected_may_have_refuted_its_claim_and_the_result_keeps_the_two_apart(self):
        # A stand-in for the checker: the line JBMC ends a refutation with, and its exit code for one.
        refuting = "echo '** 1 of 3 failed (2 iterations)'; echo 'VERIFICATION FAILED'; exit 10"
        second = self.repo.submit2("The checker refutes the claim", "verify", "--workload", "verification", "--expect-exit", "10",
                                   "--phase", "proof", "--run", refuting)
        first = self.repo.submit("The same, as a job of the first format", "--expect-exit", "10", "--run", refuting)
        self.run_all()
        for job_id in (second, first):
            result = self.repo.result(job_id, collected=False)
            self.assertEqual((result["status"], result["execution"]["status"], result["fulfillment"]["state"]), ("passed", "passed", "fulfilled"), job_id)
            self.assertEqual((result["conclusion"]["verdict"], result["conclusion"]["counts"]["refuted"]), ("refuted", 1), job_id)
        self.assertEqual(self.repo.result(second, collected=False)["timing"]["byPhase"].keys(), {"proof"})

    def test_a_workload_this_checkout_does_not_have_is_said_and_nothing_of_the_job_runs(self):
        job_id = self.repo.submit2("Asks for an adapter nobody wrote", "build", "--workload", "no_such_adapter",
                                   "--run", "echo ran > ran.txt", "--output", "ran.txt")
        beside = self.repo.submit2("A job this checkout can run", "build", "--run", "true")
        out = self.run_all()
        self.assertIn(f"{beside}: passed", out)
        self.assertNotIn(f"{job_id}: started", out)
        self.assertFalse((self.repo.dir / "verification/.state/results" / job_id).exists())
        status = self.repo.pipeline("status", "--rev", "HEAD").stdout
        self.assertIn("its workload 'no_such_adapter' has no adapter in this checkout", status)


class WithoutTheVerificationAdapter(unittest.TestCase):
    """restructure.md, A2.1: the runner serves a generic job although nothing here knows what a proof is. The commands are the real
    ones on a small repository, called in this process, so the route stays quick."""

    HOOK = "python3 examples/tools/build.py --index-only"
    TABLE = {"examples/README.md", "examples/index.json", "examples/gap-inventory.md"}

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        for number in (signal.SIGINT, signal.SIGTERM):      # a run in this process sets its own
            self.addCleanup(signal.signal, number, signal.getsignal(number))
        self.enterContext(patch.object(pipeline, "ROOT", self.root))
        self.enterContext(patch.dict(os.environ, {"VERIFY_CONFIG": ""}))
        wait = time.sleep       # the folder is thrown away, so nothing has to reach the disk, and a step that ended is seen at once
        self.enterContext(patch.object(time, "sleep", lambda seconds: wait(min(seconds, 0.005))))
        self.enterContext(patch.object(os, "fsync", lambda _: None))
        self.enterContext(patch.object(pipeline, "first_line", lambda command: None))    # no tool is asked for its version
        self.enterContext(patch.dict(pipeline._WORKLOADS, {"verification": None}))     # what a checkout without the file answers

    def given(self, *hooks):
        self.write("verification/pipeline.toml", '[runner]\nisolation = "none"\nlink = []\nhandover = "off"\nmemory_floor = "0"\ndisk_mode = "off"\n'
                   f'readiness_dir = "{self.root}/verification/.state/readiness"\nafter_collect = {json.dumps(hooks)}\n[defaults]\nmemory = "64M"\n')
        self.write(".gitignore", "verification/.state/\n")
        self.write("examples/tools/build.py", "open('examples/README.md', 'w').write('a table')\n")
        self.git("init", "-q")

    def write(self, name, text):
        (self.root / name).parent.mkdir(parents=True, exist_ok=True)
        (self.root / name).write_text(text)

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], cwd=self.root, check=True, capture_output=True)

    def say(self, *args):
        """What a command of the pipeline prints, on each stream, and how it ends."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = pipeline.main(list(args))
            except SystemExit as stopped:
                code = stopped.code
        return out.getvalue(), err.getvalue(), code

    def submit(self, title, *more):
        out, err, code = self.say("submit", "--title", title, "--description", DESCRIPTION, "--capability", "packing", *more)
        self.assertFalse(code, err)
        self.git("add", "-A")
        self.git("commit", "-qm", title)
        return re.search(r"\d{8}-\d{6}-[a-z0-9-]+", out)[0]

    @cost("tool")
    def test_a_generic_job_goes_from_its_submission_to_commit_paths(self):
        self.given()
        ident = self.submit("Pack", "--purpose", "build", "--output", "out.txt", "--run", "echo made > out.txt")
        self.assertIn(f"{ident}: passed", self.say("run", "--rev", "HEAD")[0])
        self.assertIn(f"{ident}: passed: applied 1", self.say("collect")[0])
        paths = self.say("commit-paths")[0].split()
        self.assertIn("out.txt", paths)
        self.assertFalse(self.TABLE & set(paths), "no hook of this checkout writes there")

    @cost("tool")
    def test_a_job_of_the_first_format_waits_and_no_example_can_be_submitted(self):
        self.given()
        proof = self.submit("A proof", "--run", "true")
        self.assertIn(f"{proof}: unschedulable: its workload 'verification' has no adapter", self.say("run", "--rev", "HEAD")[0])
        self.assertEqual(list((self.root / "verification/.state/results").iterdir()), [], "nothing of it ran")
        _, _, why = self.say("submit", "--title", "An example", "--description", DESCRIPTION, "--capability", "B1", "--example", "001")
        self.assertIn("lacks projects/java-proof-workflow/workloads/verification.py", why)

    @cost("tool")
    def test_an_old_receipt_of_the_verification_workload_can_be_read(self):
        self.given()
        with patch.dict(pipeline._WORKLOADS):
            del pipeline._WORKLOADS["verification"]     # it was here when the job ran
            old = self.submit("Proved before", "--run", "true")
            self.say("run", "--rev", "HEAD")
            self.say("collect")
        self.assertIsNone(pipeline.workload("verification"))
        report, = json.loads(self.say("report", "--format", "json", old)[0])["results"]
        self.assertEqual((report["id"], report["status"]), (old, "passed"))
        self.assertIn("0 file(s) with problems", self.say("validate")[0])

    @cost("tool")
    def test_what_a_hook_writes_is_named_only_for_results_at_hand_and_where_its_job_type_is_here(self):
        self.given(self.HOOK)
        with patch.dict(pipeline._WORKLOADS):
            del pipeline._WORKLOADS["verification"]
            self.submit("Pack", "--purpose", "build", "--output", "out.txt", "--run", "echo made > out.txt")
            self.say("run", "--rev", "HEAD")
            self.assertFalse(self.TABLE & set(self.say("commit-paths")[0].split()), "no result waits for its commit")
            self.say("collect")
            self.assertEqual((self.root / "examples/README.md").read_text(), "a table")
            named, err, _ = self.say("commit-paths")
            self.assertEqual((self.TABLE - set(named.split()), err), (set(), ""))
        named, err, _ = self.say("commit-paths")
        self.assertIn("out.txt", named.split())
        self.assertFalse(self.TABLE & set(named.split()))
        self.assertIn(self.HOOK, err, "whoever commits is told that the files of this hook aren't named")


class Given(argparse.Namespace):
    """The options of a command without its parser, which takes longer to build than such a command takes here. What isn't given is None."""

    def __getattr__(self, name):
        return None


class Submission(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with contextlib.suppress(ImportError):
            import jsonschema  # noqa: F401  (the first submission loads it, which takes longer than the rest of a test)

    def setUp(self):
        self.root = root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(pipeline, "ROOT", root))
        self.enterContext(patch.object(pipeline, "offline", return_value={"enforced": True}))
        self.enterContext(patch.dict(os.environ, {"VERIFY_MACHINE_CONFIG": ""}, clear=True))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.request = {"schema": pipeline.readiness.OPERATION, "describes": {"project": "org/repo"},
                        "level": "builds", "base": {"path": str(root)}, "task": {"steps": [{"run": "true"}]}}
        self.op = root / "operation.json"
        self.op.write_text(json.dumps(self.request))
        self.args = ["submit", "--title", "Prepared task", "--description", DESCRIPTION, "--purpose", "build",
                     "--needs-readiness", str(self.op)]
        self.folder = root / pipeline.readiness.FOLDER

    # guards: esc-690c8dc551074234a9b20f4f534e24e3
    def test_no_job_is_written_while_another_file_has_its_requests_name(self):
        """submit left the file as it was and said nothing. The job's commit then lacked the request."""
        key = pipeline.readiness.key(self.request)
        there = self.folder / f"{key}.json"
        there.parent.mkdir(parents=True)
        other = {**self.request, "describes": {"project": "org/other"}}
        by_key = self.root / "job.json"      # a job that is submitted from a file names the request by its key
        by_key.write_text(json.dumps({"needs": [{"readiness": key}]}))
        files = lambda: {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file()}
        named = [*self.args[:-2], "--from-file", str(by_key)]
        for held, args in ((json.dumps(other).encode(), self.args), (json.dumps(other).encode(), named), (b"{", [*self.args, "--dry-run"])):
            there.write_bytes(held)
            before, why = files(), f"another operation ({pipeline.readiness.key(other)[:12]})" if b"org/other" in held else "no operation"
            with self.subTest(held=held, args=args[-2:]):
                with self.assertRaises(SystemExit) as refused:
                    pipeline.main([*args, "--run", "true"])
                self.assertIn(f"{pipeline.readiness.FOLDER}/{key}.json holds {why}", str(refused.exception))
                self.assertEqual(files(), before)
        for damaged in (b"", b"[1]", b'{"storage": {"version": 1}}', b'{"describes": ["draft"]}', b"\xff"):
            there.write_bytes(damaged)
            self.assertIn(f"{key}.json holds no operation", pipeline.readiness.misplaced(there), damaged)
        for target in (self.op, self.root / "nowhere"):      # Git would commit the link, even to the right operation
            there.unlink()
            there.symlink_to(target)
            before = files()
            with self.assertRaisesRegex(SystemExit, f"{key}.json is a link"):
                pipeline.main([*self.args, "--run", "true"])
            self.assertEqual((files(), there.readlink()), (before, target))
        there.unlink()
        self.assertEqual(pipeline.main([*self.args, "--run", "true"]), 0)
        self.assertEqual(json.loads(there.read_text()), self.request)

    # guards: esc-48f70e8fc80c4db7913d934bf350a7c4
    def test_no_job_is_written_if_the_commit_that_it_names_lacks_its_request(self):
        """submit looked only here. `resolve` reads the request at the named commit, found none and wrote no job for it."""
        key = pipeline.readiness.key(self.request)
        name = f"{pipeline.readiness.FOLDER}/{key}.json"
        commits = {"right": "a" * 40, "empty": "b" * 40, "another": "c" * 40, "damaged": "d" * 40}      # by the name that a job gives
        held = {("a" * 40, name): json.dumps({**self.request, "title": "In other words"}), ("d" * 40, name): "{",
                ("c" * 40, name): json.dumps({**self.request, "describes": {"project": "org/other"}})}

        def resolve(named):
            if named not in commits:
                raise RuntimeError(f"git rev-parse: {named}")
            return commits[named]
        self.enterContext(patch.object(pipeline, "resolve", resolve))
        self.enterContext(patch.object(pipeline, "show", lambda commit, path: held.get((commit, path))))
        self.enterContext(patch.object(os, "fsync"))      # nothing here is about a power cut
        by_key, manifest = self.root / "job.json", self.root / "batch.json"

        def submit(how, named, dry_run=False):
            said = {"title": "Prepared task", "description": DESCRIPTION, "purpose": "build"}
            job = {**said, "environment": {"network": "none"}, "steps": [{"run": "true"}], "needs": [{"readiness": key}], "source": {"revision": named}}
            by_key.write_text(json.dumps({"schema": "itl-job/v2", **job}))
            manifest.write_text(json.dumps({"schema": pipeline.batch.MANIFEST_SCHEMA, "batch": "made-up", "created": "2026-12-26T00:00:00+00:00",
                                            "template": {"resources": {}, **job}, "rows": [{"row": "one"}]}))
            ways = {"options": {**said, "run": ["true"], "needs_readiness": [self.op], "revision": named}, "file": {"from_file": by_key}, "manifest": {"manifest": manifest}}
            return pipeline.cmd_submit(Given(**ways[how], dry_run=dry_run))
        for how in ("options", "file", "manifest"):
            self.assertEqual(submit(how, "right", dry_run=True), 0)      # also while this checkout lacks the request
        self.folder.mkdir(parents=True)
        (self.root / name).write_text(json.dumps(self.request))
        files = lambda: {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file() and path not in (by_key, manifest)}
        before = files()
        for how, named, *preview in (("options", "empty"), ("options", "another"), ("options", "damaged"), ("options", "empty", True),
                                     ("options", "unknown"), ("file", "empty"), ("manifest", "empty"), ("manifest", "unknown")):
            why = f"commit {commits[named]} lacks the request {name}," if named in commits else f"'unknown' is not a commit of this repository. Name one that has {name}, or none$"
            with self.subTest(how=how, named=named, preview=preview), self.assertRaisesRegex(SystemExit, why):
                submit(how, named, *preview)
            self.assertEqual(files(), before)
        submit("options", "right")
        job, = (json.loads(path.read_text()) for path in pipeline.layout.jobs(self.root).values())
        self.assertEqual(job["source"], {"revision": commits["right"]})
        (self.root / name).write_text(held["c" * 40, name])      # the job's own commit would carry this one, and `resolve` refuses it
        with self.assertRaisesRegex(SystemExit, f"{name} holds another operation"):
            submit("options", "right")

    # guards: esc-f7e765c55f094bc5a84078c2b8f9d4e5
    def test_a_job_keeps_the_commit_that_a_name_means_when_it_is_submitted(self):
        """submit stored `main` as it was typed. The runner looked it up later, when the job's own commit was on top of it."""
        commits, file = {"tag": "a" * 40, "^main": "^" + "a" * 40}, self.root / "said.json"

        def resolve(name):
            if name not in commits:
                raise RuntimeError(f"git rev-parse: {name}")
            found, commits["main"] = commits[name], "b" * 40      # main moves on with every look
            return found
        self.enterContext(patch.object(pipeline, "resolve", resolve))
        self.enterContext(patch.object(os, "fsync"))      # nothing here is about a power cut
        said = {"title": "At a commit", "description": DESCRIPTION}

        def submit(how, name, dry_run=False):
            commits["main"] = "a" * 40
            first = {**said, "capabilities": ["B8"], "kind": "other", "steps": [{"name": "one", "run": "true"}], "revision": name}
            second = {**said, "purpose": "build", "resources": {}, "steps": [{"run": "true"}], "source": {"revision": name}}
            manifest = {"schema": pipeline.batch.MANIFEST_SCHEMA, "batch": "made-up", "created": "2026-12-26T00:00:00+00:00", "template": second, "rows": [{"row": "one"}]}
            file.write_text(json.dumps({"file": {"schema": "itl-job/v2", **second}, "file, first format": first}.get(how, manifest)))
            options = {"options": {**said, "purpose": "build", "run": ["true"], "revision": name}, "options, first format": {**said, "capability": ["B8"], "run": ["true"], "revision": name},
                       "manifest": {"manifest": file, "json": True}}.get(how, {"from_file": file})
            with contextlib.redirect_stdout(io.StringIO()) as out:
                pipeline.cmd_submit(Given(**options, dry_run=dry_run))
            return json.loads(out.getvalue()) if dry_run else [json.loads(path.read_text()) for path in pipeline.layout.jobs(self.root).values()]
        named = lambda job: job["revision"] if "revision" in job else job["source"]["revision"]
        for how in ("options", "options, first format", "file", "file, first format", "manifest"):
            with self.subTest(how=how):
                works = set()
                for name in ("main", "tag"):      # two names of one commit are the same work
                    shutil.rmtree(self.root / "verification", ignore_errors=True)
                    job, = submit(how, name)
                    self.assertEqual(named(job), "a" * 40)
                    works.add(job["id"].rsplit("-", 1)[1])
                self.assertEqual(len(works), 1)
                shutil.rmtree(self.root / "verification")
                preview = submit(how, "main", dry_run=True)
                self.assertEqual(preview["rows"][0]["source"] if how == "manifest" else named(preview), "a" * 40)
                for name in ("nowhere", "^main"):
                    with self.assertRaisesRegex(SystemExit, re.escape(f"{name!r} is not a commit of this repository")):
                        submit(how, name)
                self.assertEqual(pipeline.layout.jobs(self.root), {})

    # guards: esc-e964277f4c0444f39f69b82b204e38e0
    def test_a_job_states_the_level_that_its_request_has_at_the_commit_that_it_names(self):
        """submit looked for the request's file only here. A job that names a request by its key can come from another state of the line."""
        there, here = {**self.request, "task": {"steps": [{"run": "true", "expectExit": 1}]}}, {**self.request, "door": {"ivy": ["https://dist.example.org/"]}}
        key = pipeline.readiness.key
        commits = {("a" * 40, f"{pipeline.readiness.FOLDER}/{key(request)}.json"): json.dumps(request) for request in (there, here)}
        self.enterContext(patch.object(pipeline, "resolve", lambda name: "a" * 40))
        self.enterContext(patch.object(pipeline, "show", lambda commit, path: commits.get((commit, path))))
        pipeline.write_json(self.folder / f"{key(here)}.json", here)
        file = self.root / "said.json"
        base = {"title": "By its key", "description": DESCRIPTION, "purpose": "build", "environment": {"network": "none"}, "steps": [{"run": "true"}], "resources": {}}

        def level(how, *requests, **more):
            job = {**base, "needs": [{"job": "20261226-000000-another"}, *({"readiness": key(request)} for request in requests)], **more}
            if how == "manifest":
                document = {"schema": pipeline.batch.MANIFEST_SCHEMA, "batch": "made-up", "created": "2026-12-26T00:00:00+00:00", "template": job, "rows": [{"row": "one"}]}
                return pipeline.batch.expand(document, pipeline)[0].get("format")
            file.write_text(json.dumps({"schema": "itl-job/v2", **job}))
            with contextlib.redirect_stdout(io.StringIO()) as out:
                pipeline.cmd_submit(Given(from_file=file, dry_run=True))
            return json.loads(out.getvalue()).get("format")
        named = {"source": {"revision": "main"}}
        for how in ("file", "manifest"):
            with self.subTest(how=how):
                self.assertEqual([level(how, there, **named), level(how, here, there, **named), level(how, here, **named), level(how, **named)], [7, 7, 4, None])
                self.assertEqual(level(how, there, **named, format=9), 9)      # a level that the submitter states beyond that stays
                self.assertEqual([level(how, here), level(how, there)], [4, None])      # without a commit the files here count, as before
                for failing in range(3):      # whichever read of the request fails, the level isn't too low
                    reads = itertools.count()
                    with (patch.object(pipeline, "show", lambda *at: None if next(reads) == failing else commits.get(at)),
                          contextlib.suppress(SystemExit, pipeline.batch.Problem)):
                        self.assertEqual(level(how, there, **named), 7)

    # guards: esc-f307f6c4425d433093a700c1067986b3
    def test_the_first_job_for_a_new_request_states_the_level_that_the_request_needs(self):
        """submit read the level from the request's file, which it writes only afterwards."""
        words = {1: {}, 4: {"door": {"pins": [{"path": "g/a/1/a-1.pom", "sha256": "ab" * 32}]}},
                 7: {"task": {"steps": [{"run": "true", "expectExit": 1}]}}, 12: {"door": {"names": ["https://repo.example.org/maven2/"]}}}
        requests = {level: {**self.request, **more} for level, more in words.items()}
        for level, request in requests.items():
            (self.root / f"{level}.json").write_text(json.dumps(request))

        def submit(*levels, more=()):
            given = [word for level in levels for word in ("--needs-readiness", str(self.root / f"{level}.json"))]
            with contextlib.redirect_stdout(io.StringIO()) as out:
                pipeline.main([*self.args[:-2], *given, "--run", "true", *more])
            return out.getvalue()

        def previewed(*levels, more=()):
            return json.loads(submit(*levels, more=(*more, "--dry-run"))).get("format")

        reader = ("--tests", "1", "--test-reader", "repository-test-runner")      # words of the job itself, of level 5
        self.assertEqual([previewed(1), previewed(7), previewed(4, more=reader), previewed(4, 7, 1, more=reader)], [None, 7, 5, 7])
        for title in ("The first job", "The second job"):
            submit(7, more=("--title", title))
            (self.root / "7.json").write_text(json.dumps({**requests[7], "title": "In other words"}))
        jobs = [json.loads(path.read_text()) for path in pipeline.layout.jobs(self.root).values()]
        self.assertEqual({job["title"]: job.get("format") for job in jobs}, {"The first job": 7, "The second job": 7})
        self.assertEqual([json.loads(path.read_text()) for path in self.folder.iterdir()], [requests[7]])      # as the first job described it
        # The request of level 7 has its file by now. A job that names it by its key can bring a new one along.
        by_key = self.root / "job.json"
        by_key.write_text(json.dumps({"needs": [{"readiness": pipeline.readiness.key(requests[7])}]}))
        self.assertEqual([previewed(level, more=("--from-file", str(by_key))) for level in (4, 12)], [7, 12])

    def test_readiness_is_published_only_after_the_entire_submission_is_accepted(self):
        root, request, args, folder = self.root, self.request, self.args, self.folder
        later = root / "another.json"
        later.write_text("{}")
        for invalid, reason in [(["--run", "true", "--network", "host"], "prepared inputs alone"),
                                (["--tests", "1"], "there are none"),
                                (["--run", "true", "--needs-readiness", str(later)], "not an operation")]:
            for mode in ([], ["--dry-run"]):
                with self.assertRaisesRegex(SystemExit, reason):
                    pipeline.main(args + invalid + mode)
                self.assertEqual(list(folder.glob("*.json")), [])
                self.assertEqual(pipeline.layout.jobs(root), {})

        # The same operation can be requested twice with different descriptive metadata.
        later.write_text(json.dumps({**request, "consumer": "another"}))
        valid = args + ["--run", "true", "--needs-readiness", str(later)]
        self.assertEqual(pipeline.main(valid + ["--dry-run"]), 0)
        self.assertFalse(folder.exists())
        self.assertEqual(pipeline.layout.jobs(root), {})
        self.assertEqual(pipeline.main(valid), 0)
        [saved] = folder.glob("*.json")
        self.assertEqual(json.loads(saved.read_text()), request)
        [job] = pipeline.layout.jobs(root).values()
        self.assertEqual(json.loads(job.read_text())["needs"], [{"readiness": saved.stem}])
        # A valid new operation must also wait for the existing job ID check.
        later.write_text(json.dumps({**request, "describes": {"project": "org/other"}}))
        original = job.read_bytes()
        for mode in ([], ["--dry-run"]):
            with self.assertRaisesRegex(SystemExit, "exists"):
                pipeline.main(["submit", "--from-file", str(job), "--needs-readiness", str(later), *mode])
            self.assertEqual(list(folder.glob("*.json")), [saved])
            self.assertEqual(job.read_bytes(), original)


class Prerequisites(SecondFormat):
    def state_file(self):
        return self.repo.dir / "verification/.state/scheduling.json"

    def test_a_dependent_starts_once_its_prerequisite_passed_and_what_a_failed_one_blocks_consumes_no_attempt(self):
        first = self.repo.submit2("Runs first, and looks at what the runner says of the rest", "build", "--output", "seen.json",
                                  "--run", "sleep 2; cat \"$VERIFY_RUNNER_ROOT/verification/.state/scheduling.json\" > seen.json")
        after = self.repo.submit2("Runs once the first passed", "build", "--needs", first, "--run", "true")
        fails = self.repo.submit2("Fails until the file is there", "build", "--run", "test -f there.txt")
        blocked = self.repo.submit2("Needs the one that fails", "build", "--needs", fails, "--run", "true")
        out = self.run_all()
        self.assertIn(f"{after}: waiting: {first} has not finished", out)
        self.assertIn(f"{blocked}: blocked: {fails} ended failed: resubmit it", out)
        done, later = self.repo.result(first, collected=False), self.repo.result(after, collected=False)
        self.assertEqual((done["status"], later["status"]), ("passed", "passed"))
        self.assertGreaterEqual(later["startedAt"], done["finishedAt"])
        # Nothing of the blocked job ran: no result, and no attempt of it on this machine.
        state = self.repo.dir / "verification/.state"
        self.assertFalse((state / "results" / blocked).exists())
        self.assertFalse((state / "attempts" / blocked).exists())
        # What the runner published while it was at work, as the first job's step read it; gone when the runner ended.
        seen = json.loads((state / "results" / first / "outputs/seen.json").read_text())
        self.assertEqual(seen["schema"], "itl-job-scheduling/v1")
        self.assertEqual(seen["jobs"][after], {"state": "waiting", "why": f"{first} has not finished"})
        self.assertFalse(self.state_file().exists())
        status = self.repo.pipeline("status", "--rev", "HEAD").stdout
        self.assertIn(f"blocked: {fails} ended failed", status)
        # The failed prerequisite is resubmitted at a commit where it passes: the job it blocked runs, its own file unchanged.
        (self.repo.dir / "there.txt").write_text("now\n")
        again = self.repo.pipeline("resubmit", fails).stdout.split("verification/jobs/")[1].split(".json")[0].rsplit("/", 1)[-1]
        out = self.run_all()
        self.assertIn(f"{again}: passed", out)
        self.assertIn(f"{blocked}: waiting: {again} (which supersedes {fails}) has not finished", out)
        self.assertEqual(self.repo.result(blocked, collected=False)["status"], "passed")

    def test_a_job_whose_prerequisite_nobody_can_finish_here_is_left_waiting_and_the_runner_ends(self):
        big = self.repo.submit2("Asks for more than the runner allows a job", "build", "--memory", "64G", "--run", "true")
        waits = self.repo.submit2("Needs the big one", "build", "--needs", big, "--run", "true")
        nobody = self.repo.submit2("Needs a job nobody submitted", "build", "--needs", "20200101-000000-never-submitted", "--run", "true")
        beside = self.repo.submit2("Needs nothing", "build", "--run", "true")
        out = self.run_all()
        self.assertIn(f"{big}: unschedulable: needs 64.0 GiB", out)
        self.assertIn(f"{waits}: left waiting: {big} has not finished", out)
        self.assertIn(f"{nobody}: blocked: 20200101-000000-never-submitted is not a job in the queue, and no result of it is recorded", out)
        self.assertIn(f"{beside}: passed", out)
        self.assertFalse((self.repo.dir / "verification/.state/results" / waits).exists())

    def test_a_readiness_prerequisite_nothing_answers_is_waited_for_and_the_runner_ends(self):
        (self.repo.dir / "job.json").write_text(json.dumps({
            "schema": "itl-job/v2", "purpose": "test", "title": "Needs a prepared bundle", "description": DESCRIPTION,
            "resources": {}, "steps": [{"run": "true"}], "needs": [{"readiness": "ab" * 32}]}))
        job_id = self.repo.submit2("Needs a prepared bundle", "test", "--from-file", "job.json")
        (self.repo.dir / "job.json").unlink()
        out = self.run_all()
        self.assertIn(f"{job_id}: left waiting: readiness abababababab has no receipt here yet, and no job in the queue resolves it", out)
        self.assertFalse((self.repo.dir / "verification/.state/results" / job_id).exists())    # it did not run unprepared


class TheNetworkAStepHas(SecondFormat):
    @unittest.skipUnless(sandbox.probe()["enforced"], "this host cannot take a step's network away (bubblewrap)")
    def test_a_step_with_no_network_runs_in_a_namespace_with_loopback_alone_and_the_result_keeps_what_was_seen(self):
        job_id = self.repo.submit2("Look at the interfaces", "test", "--network", "none", "--output", "seen.txt",
                                   "--run", "python3 -c \"import socket; print(sorted(n for _, n in socket.if_nameindex()))\" > seen.txt")
        self.run_all()
        result = self.repo.result(job_id, collected=False)
        network = result["steps"][0]["network"]
        self.assertEqual((result["status"], network["mode"], network["enforced"], network["probe"]["interfaces"]), ("passed", "none", True, ["lo"]))
        self.assertNotEqual(network["probe"]["connect"], "connected")
        self.assertEqual((self.repo.dir / "verification/.state/results" / job_id / "outputs/seen.txt").read_text(), "['lo']\n")

    def test_where_the_network_cannot_be_taken_away_the_job_is_not_started_and_the_queue_says_why(self):
        bare = self.bare_path()      # no bubblewrap on it
        job_id = self.repo.submit2("Would have run offline", "test", "--network", "none", "--run", "echo ran > ran.txt", "--output", "ran.txt", env=bare)
        beside = self.repo.submit2("Asks for no such thing", "test", "--run", "true", env=bare)
        out = self.run_all(env=bare)
        self.assertIn(f"{beside}: passed", out)
        self.assertNotIn(f"{job_id}: started", out)
        self.assertFalse((self.repo.dir / "verification/.state/results" / job_id).exists())
        self.assertIn("this machine cannot take the network away (bubblewrap (bwrap) is not installed",
                      self.repo.pipeline("status", "--rev", "HEAD", env=bare).stdout)

    def test_what_the_machine_may_fetch_from_is_the_runners_to_say_and_never_a_jobs_own_variable(self):
        """Review of 2026-11-28: a job's own variables were applied after the runner's, so a job that named
        ITL_FETCH_ALLOW decided for itself which sources its resolution might ask."""
        job_id = self.repo.submit2("Says where it may fetch from", "test", "--run", "env | grep -c ^ITL_FETCH_ > seen.txt; echo \"$ITS_OWN\" >> seen.txt",
                                   "--output", "seen.txt")
        path = self.repo.job_path(job_id)
        job = json.loads(path.read_text())
        job["environment"] = {**(job.get("environment") or {}), "variables": {
            "ITL_FETCH_ALLOW": '["https://anywhere.example/"]', "ITL_FETCH_RULE": '{"local": ["anywhere.example"]}',
            "ITL_FETCH_REPLACE": "{}", "ITL_READINESS_STORE": "/somewhere/else", "ITS_OWN": "kept"}}
        self.assertEqual([p.split(" is ")[0] for p in pipeline.job_problems(job) if "the runner's to set" in p],
                         ["environment: ITL_FETCH_ALLOW", "environment: ITL_FETCH_REPLACE", "environment: ITL_FETCH_RULE", "environment: ITL_READINESS_STORE"])
        # And were such a job run all the same, none of them would reach a step: what the job gives its steps is the rest.
        self.assertEqual(pipeline.job_env(job), {"ITS_OWN": "kept"})
        self.assertEqual(pipeline.job_env({"env": {"ITL_FETCH_ALLOW": "[]", "A": "1"}}), {"A": "1"})      # a job of the first format the same
        path.write_text(json.dumps(job, indent=2) + "\n")
        out = self.run_all()
        self.assertNotIn(f"{job_id}: started", out)
        self.assertIn("ITL_FETCH_ALLOW is the runner's to set", self.repo.pipeline("status", "--rev", "HEAD").stdout)

    def test_only_a_resolve_job_may_fetch(self):
        refused = self.repo.pipeline("submit", "--title", "A build that fetches", "--description", DESCRIPTION, "--purpose", "build",
                                     "--network", "fetch", "--run", "true", check=False)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("only a resolve job has a fetch step", refused.stderr)


class WhoSubmitted(SecondFormat):
    def cgroup(self, text):
        path = Path(tempfile.mkdtemp(prefix="cgroup-")) / "cgroup"
        path.write_text(text)
        self.addCleanup(shutil.rmtree, path.parent, True)
        return {"VERIFY_CGROUP_FILE": str(path)}

    def test_a_job_carries_the_run_its_submitter_works_in_read_from_the_loops_scope(self):
        inside = self.cgroup("0::/user.slice/user-1000.slice/user@1000.service/app.slice/feature-loop-single-made-up-run.scope/sub\n")
        scope = pipeline.sha256(b"single-made-up-run\0" + os.fsencode(self.repo.dir.resolve()))
        inside.update(ITL_JOB_TURN=scope + ":2:7", ANTIGRAVITY_CONVERSATION_ID="", CODEX_THREAD_ID="client", CLAUDE_CODE_SESSION_ID="")
        new = self.repo.job(self.repo.submit2("Submitted in a run", "build", "--run", "true", "--run-phase", "domain",
                                             "--session", "author", "--by", "planner", env=inside))
        submitted = new["submitted"]
        self.assertEqual((submitted["run"], submitted["phase"], submitted["session"], submitted["by"]),
                         ("single-made-up-run", "domain", "author", "planner"))
        old = self.repo.job(self.repo.submit("Submitted in a run, first format", "--run", "true", env=inside))
        self.assertEqual(old["submitted"]["run"], "single-made-up-run")
        self.assertEqual(old["submitted"]["session"], "client")
        for job in (new, old):
            self.assertEqual(job["submitted"]["turn"], {"leg": 2, "cycle": 7})
            self.assertEqual(job["format"], 10)
            self.assertIn("submitted.turn", pipeline.format_needed(job)[1])
        self.assertEqual(pipeline.validate(old, "job.schema.json"), [])
        alone = self.cgroup("0::/user.slice/user-1000.slice/session-3.scope\n")
        alone.update(ANTIGRAVITY_CONVERSATION_ID="", CODEX_THREAD_ID="", CLAUDE_CODE_SESSION_ID="")
        # A full job used as a template and a retry can both be submitted outside the original session.
        template = {key: value for key, value in new.items() if key != "id"}
        (self.repo.dir / "template.json").write_text(json.dumps(template))
        job = self.repo.job(self.repo.submit2("Submitted by hand", "build", "--from-file", "template.json", env=alone))
        self.assertEqual(set(job["submitted"]), {"at"})
        again = self.repo.pipeline("resubmit", new["id"], env=alone).stdout
        retry = self.repo.job(again.split("verification/jobs/")[1].split(".json")[0])
        self.assertEqual(set(retry["submitted"]), {"at"})
        self.assertEqual(self.repo.job(new["id"]), new)
        here = pipeline.sha256(b"single-made-up-run\0" + os.fsencode(pipeline.ROOT.resolve()))
        self.assertEqual(pipeline.submission_turn("single-made-up-run", here + ":2:1"), {"leg": 2, "cycle": 1})
        for marker in (here + ":1:0", here + ":1:01", here + ":2:1000000000", "bad", None):
            self.assertIsNone(pipeline.submission_turn("single-made-up-run", marker))
        elsewhere = dict(inside, ITL_JOB_TURN=here + ":4:9")
        other = self.repo.job(self.repo.submit2("Different checkout", "test", "--run", "true", env=elsewhere))
        self.assertNotIn("turn", other["submitted"])
        self.assertNotIn("format", other)

    def test_what_only_the_second_format_says_is_refused_for_a_job_of_the_first(self):
        refused = self.repo.pipeline("submit", "--title", "Promises tests", "--description", DESCRIPTION, "--capability", "test",
                                     "--run", "true", "--tests", "1", "--network", "none", check=False)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("--network, --tests: only a job of the second format says that; give it a --purpose", refused.stderr)
        self.assertEqual(list((self.repo.dir / "verification").glob("jobs/*.json")), [])


if __name__ == "__main__":
    unittest.main()
