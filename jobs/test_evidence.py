#!/usr/bin/env python3
"""Tests of jobs/evidence.py: which tests a step executed, where that was read, and whether it keeps a promise.

  python3 jobs/test_evidence.py
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import evidence  # noqa: E402

SUITE = """<?xml version="1.0"?>
<testsuite name="org.example.SbomTest" tests="4">
  <testcase classname="org.example.SbomTest" name="readsManifest"/>
  <testcase classname="org.example.SbomTest" name="findsPayload"><failure message="expected CycloneDX">at ...</failure></testcase>
  <testcase classname="org.example.SbomTest" name="opensArchive"{error}
  <testcase classname="org.example.SbomTest" name="onWindows"><skipped/></testcase>
</testsuite>
"""


class WhichTestsExecuted(unittest.TestCase):
    def test_only_the_named_steps_population_can_supply_an_observation(self):
        name = "fixture.Changed.behavior"
        promise = {"min":1,"population":[name],"changed":[name],"reports":["reports/**/*.xml"]}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            report = root/"reports/TEST-changed.xml"
            report.parent.mkdir()
            log = root/"log"
            log.write_text("Tests run: 100, Failures: 0, Errors: 0, Skipped: 0\n")
            def read(label, child, expected=None):
                report.write_text(f'<testsuite><testcase classname="fixture.Changed" name="{label}">{child}</testcase></testsuite>')
                return evidence.tests(expected or promise, root, log)
            parent = read("behavior", "<failure/>", {**promise,"failing":[name]})
            fix = read("behavior", "")
            self.assertEqual((parent["failed"],fix["failed"],parent["unmet"],fix["unmet"]), (1,0,[],[]))
            missing = read("unrelated", "")
            self.assertIn("found 0", missing["unmet"][0])
            skipped = read("behavior", '<skipped message="requires an optional engine"/>')
            self.assertIn("requires an optional engine",str(skipped["unmet"]))
            report.unlink()
            self.assertTrue(evidence.tests(promise,root,log)["unmet"])
            result = evidence.scoped_tests({"min":2,"byStep":{"parent":promise,"fix":promise}},
                [{"name":"prepare"},{"name":"parent","testEvidence":parent},{"name":"fix","testEvidence":fix}])
            self.assertEqual((result["executed"],result["failed"],result["unmet"]), (2,1,[]))
            self.assertTrue(evidence.scoped_tests({"min":1,"byStep":{"fix":promise}},[{"name":"prepare"}])["unmet"])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.work = Path(self.tmp.name)
        self.log = self.work / "step.log"
        self.log.write_text("BUILD SUCCESSFUL in 4s\n")

    def report(self, error=False, name="build/test-results/test/TEST-org.example.SbomTest.xml"):
        path = self.work / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(SUITE.replace("{error}", "><error>java.io.IOException</error></testcase>" if error else "/>"))

    def test_a_report_gives_the_suite_the_count_and_the_names(self):
        self.report()
        record = evidence.tests({"reports": ["build/test-results/**/*.xml"]}, self.work, self.log)
        self.assertEqual((record["type"], record["source"], record["reports"], record["suites"]),
                         ("tests", "junit-xml", 1, ["org.example.SbomTest"]))
        self.assertEqual((record["executed"], record["failed"], record["errors"], record["skipped"]), (3, 1, 0, 1))
        self.assertEqual(record["failing"], ["org.example.SbomTest.findsPayload"])
        self.assertEqual(record["unmet"], ["1 test(s) failed and 0 ended in an error"])

    def test_a_report_that_was_there_before_the_step_began_is_not_tests_the_step_ran(self):
        self.report()
        written = (self.work / "build/test-results").rglob("*.xml").__next__().stat().st_mtime
        stale = evidence.tests({"reports": ["build/test-results/**/*.xml"]}, self.work, self.log, since=written + 60)
        self.assertEqual((stale["source"], stale["executed"]), ("none", 0))          # an earlier step's, or one committed with the source
        self.assertEqual(evidence.tests({"reports": ["build/test-results/**/*.xml"]}, self.work, self.log, since=written - 60)["executed"], 3)

    # guards: esc-4a42201c1312459b89f34985792f679c
    def test_a_step_starts_after_every_file_from_before_and_before_every_later_one(self):
        """Files get the time in steps of their file system. One written just before the step has the time that the next one gets."""
        def around(n):
            files = [self.work / f"{when}-{n}" for when in ("before", "after")]
            files[0].touch()
            began = evidence.started(self.work / f"{n}.log")
            files[1].touch()
            return files[0].stat().st_mtime, began, files[1].stat().st_mtime
        for n in range(8):
            before, began, after = around(n)
            self.assertTrue(before < began <= after, (n, before, began, after))

        def played(now, back=0, speed=1):
            """The same by a made-up clock that is set BACK during the first wait, on a file system that counts in two seconds."""
            def touch(path):
                path.open("a").close()
                os.utime(path, (now // 2 * 2,) * 2)

            def wait(seconds):
                nonlocal now, back
                now, back = now + speed * seconds - back, 0
            with mock.patch.object(Path, "touch", touch), mock.patch.object(evidence.time, "sleep", wait):
                return around(f"{now} {back} {speed}")
        self.assertEqual(played(1000), (1000, 1002, 1002))
        self.assertEqual(played(1002.5, back=1), (1002, 1004, 1004))
        with self.assertRaisesRegex(OSError, "can't be told from older ones"):
            played(1000, speed=0)

    def test_a_step_that_ran_no_test_has_not_kept_its_promise_whatever_it_exited_with(self):
        """VF-070, item 11: the build stopped at the test compile and the script around it exited 0."""
        self.log.write_text("> Task :compileTestGroovy FAILED\nBUILD FAILED in 9s\n")
        record = evidence.tests({"reports": ["build/test-results/**/*.xml"]}, self.work, self.log)
        self.assertEqual((record["source"], record["executed"]), ("none", 0))
        self.assertIn("0 test(s) executed, and the step promised at least 1", record["unmet"][0])
        self.assertIn("no file matches build/test-results/**/*.xml", record["unmet"][0])
        self.assertEqual(evidence.tests({"min": 0}, self.work, self.log)["unmet"], [])   # a step may promise that none need run

    def test_a_log_summary_is_read_when_no_report_is_named(self):
        cases = {
            "cargo test": ("running 3 tests\ntest result: ok. 3 passed; 0 failed; 1 ignored; 0 measured; 0 filtered out; finished in 0.1s\n"
                           "test result: FAILED. 4 passed; 2 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.2s\n", (9, 2, 0, 1)),
            "unittest": ("......\n----------------------------------------------------------------------\nRan 6 tests in 0.268s\n\nOK\n", (6, 0, 0, 0)),
            "pytest": ("============ 5 passed, 1 failed, 2 skipped in 0.43s ============\n", (6, 1, 0, 2)),
            "maven surefire": ("[INFO] Tests run: 12, Failures: 1, Errors: 2, Skipped: 3\n", (9, 1, 2, 3)),
            "gradle": ("7 tests completed, 1 failed, 2 skipped\n", (5, 1, 0, 2)),
        }
        for source, (text, counts) in cases.items():
            self.log.write_text(text)
            record = evidence.tests({}, self.work, self.log)
            self.assertEqual((record["source"], record["executed"], record["failed"], record["errors"], record["skipped"]),
                             (f"log: {source}", *counts), source)
        self.log.write_text("Ran 3 tests in 0.1s\n\nFAILED (failures=1, errors=1, skipped=1)\n")
        record = evidence.tests({}, self.work, self.log)
        self.assertEqual((record["executed"], record["failed"], record["errors"], record["skipped"]), (2, 1, 1, 1))

    def test_this_repositorys_own_runner_is_read_one_line_a_file_and_a_failed_files_output_is_not_counted_twice(self):
        """`lib/tools/test_costs.py run` prints a line a Python test file, with unittest's two lines joined, and a
        file's own output only when it failed. A step that ran 880 tests that way was held to have run none
        (job 20261203-234019-proof-campaign-replay-a-run-of-the-sessi-70054e4c6eb0)."""
        self.log.write_text("47 Python test file(s)\n"
                            "ok   llm-dlc/tools/test_performance.py: Ran 122 tests in 28.216s, OK (skipped=2)\n"
                            "ok   llm-dlc/tools/test_doctor.py: Ran 1 test in 0.001s, OK\n"
                            "FLAKY llm-dlc/tools/test_runs.py: Ran 13 tests in 0.174s, FAILED (failures=1) (failed, then passed on a second run)\n"
                            "FAIL llm-dlc/tools/test_review.py: Ran 37 tests in 0.539s, FAILED (failures=2, errors=1)\n"
                            "..F.\n----------------------------------------------------------------------\nRan 37 tests in 0.539s\n\nFAILED (failures=2, errors=1)\n"
                            "default tier: 3 of 4 passed\n")
        record = evidence.tests({"min": 170}, self.work, self.log)
        self.assertEqual((record["source"], record["runs"], record["executed"], record["failed"], record["errors"], record["skipped"]),
                         ("log: this repository's test runner", 4, 158, 2, 1, 2))
        self.assertEqual(record["unknownAttempts"][0]["qualifyingCounts"],"unknown")
        self.assertTrue(record["unmet"])                          # the failures: a step that promised tests is held to them passing
        self.log.write_text("ok   jobs/test_view.py: Ran 61 tests in 40.1s, OK\nok   jobs/test_door.py: Ran 28 tests in 41.6s, OK\nthe tests passed\n")
        record = evidence.tests({"min": 89}, self.work, self.log)
        self.assertEqual((record["executed"], record["unmet"]), (89, []))
        self.assertEqual(evidence.tests({"reader": "repository-test-runner"}, self.work, self.log)["files"], 2)
        self.assertTrue(evidence.tests({"min": 90}, self.work, self.log)["unmet"])
        self.log.write_text("test result: ok. 89 passed; 0 failed; 0 ignored\n")
        self.assertTrue(evidence.tests({"min": 89, "reader": "repository-test-runner"}, self.work, self.log)["unmet"])

    def test_a_gradle_run_in_which_every_test_passed_is_counted_by_its_reports_alone(self):
        """C8: Gradle prints `N tests completed` only when a test failed, so the log of a passing run has nothing to
        count and the step's promise needs its reports (the README says so)."""
        self.log.write_text("> Task :core:test\n\nBUILD SUCCESSFUL in 41s\n12 actionable tasks: 12 executed\n")
        by_log = evidence.tests({}, self.work, self.log)
        self.assertEqual((by_log["source"], by_log["executed"]), ("none", 0))
        self.assertIn("the log has no test summary", by_log["unmet"][0])
        self.report()
        by_reports = evidence.tests({"reports": ["build/test-results/**/*.xml"]}, self.work, self.log)
        self.assertEqual((by_reports["source"], by_reports["executed"]), ("junit-xml", 3))

    def test_an_expected_failing_assertion_keeps_the_promise_and_a_broken_build_does_not(self):
        """The regression test on the revision before its fix: the step's tool exits with its failure code, as the
        job expects, and what makes that the expected failure is the named test failing in a test."""
        promise = {"reports": ["build/test-results/**/*.xml"], "failing": ["findsPayload"]}
        self.report()
        self.assertEqual(evidence.tests(promise, self.work, self.log)["unmet"], [])
        self.assertEqual(evidence.tests({**promise, "failing": ["org.example.SbomTest.findsPayload"]}, self.work, self.log)["unmet"], [])
        # Another test failed instead, or as well: not the failure that was to be shown.
        said = evidence.tests({**promise, "failing": ["readsManifest"]}, self.work, self.log)["unmet"]
        self.assertEqual(said, ["expected to fail by assertion, and did not: readsManifest",
                                "failed, and was not expected to: org.example.SbomTest.findsPayload"])
        # An error is not an assertion.
        self.report(error=True)
        self.assertIn("1 test(s) ended in an error, not an assertion: org.example.SbomTest.opensArchive",
                      evidence.tests(promise, self.work, self.log)["unmet"])
        # The build broke before any test ran: the exit code is the expected one, and nothing was shown.
        (self.work / "build/test-results/test/TEST-org.example.SbomTest.xml").unlink()
        said = evidence.tests(promise, self.work, self.log)["unmet"]
        self.assertIn("0 test(s) executed", said[0])
        self.assertIn("only a report names the tests that did", said[1])

    def test_a_report_that_cannot_be_read_is_not_evidence_of_nothing(self):
        self.report()
        (self.work / "build/test-results/test/TEST-cut.xml").write_text("<testsuite name='cut'><testcase")
        record = evidence.tests({"reports": ["build/test-results/**/*.xml"], "failing": ["findsPayload"]}, self.work, self.log)
        self.assertEqual((record["executed"], len(record["unreadable"])), (3, 1))
        self.assertTrue(any("could not be read: TEST-cut.xml" in u for u in record["unmet"]))


if __name__ == "__main__":
    unittest.main()
