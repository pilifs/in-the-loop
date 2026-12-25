"""Java in routed steps, including jobs that never ask for Rust."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import pipeline


class JavaSteps(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.jdk = self.home / "jdk"
        self.bin = self.home / "commands"
        self.bin.mkdir()
        self.enterContext(mock.patch.dict(os.environ, {"HOME": str(self.home), "PATH": str(self.bin)}, clear=True))
        self.enterContext(mock.patch.object(pipeline.step_tools.rust_tools, "add", side_effect=AssertionError("unexpected Rust lookup")))
        self.entry = {"storageLease": "test"}
        self.job = {"schema": pipeline.JOB_SCHEMA_V2, "purpose": "test", "requires": ["java", "javac"]}

    def provide(self, *names, home=None, marker="lib/modules"):
        home = home or self.jdk
        for rel in (marker, *("bin/" + name for name in names)):
            path = home / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
            path.chmod(0o755)

    def missing(self):
        return pipeline.step_tools.missing(self.job, self.entry, pipeline.workload_of(self.job), pipeline.sandbox)

    def installed(self, **submitted):
        self.assertEqual(self.missing(), [])
        env = {"PATH": "/usr/bin", "CARGO_BUILD_JOBS": "2", **submitted}
        box = ["box", "--"]
        self.entry["stepTools"].install(box, env, submitted)
        return box, env

    def test_schedule_job_gets_both_tools_through_the_runners_current_jdk(self):
        folder = pipeline.layout.find_result(pipeline.CODE, "20261215-222714-loop-test-3987b37db0c948beb66b")
        recorded = json.loads((folder / "result.json").read_bytes())
        self.assertEqual(recorded["status"], "failed")
        self.job = recorded["job"]["spec"]
        self.assertEqual(self.job["requires"], ["java", "javac"])
        self.provide("java", "javac")
        (self.bin / "java").symlink_to(self.jdk / "bin/java")
        self.provide("java", "javac", home=self.home / "second")
        os.environ["JAVA_HOME"] = str(self.home / "second")
        box, env = self.installed()
        self.assertEqual(box, ["box", "--ro-bind", str(self.jdk), "/run/itl-jdk", "--"])
        self.assertEqual(env, {"PATH": "/run/itl-jdk/bin:/usr/bin", "JAVA_HOME": "/run/itl-jdk", "CARGO_BUILD_JOBS": "2"})

    def test_java_alone_can_use_the_runners_java_home_without_a_compiler(self):
        self.job["requires"] = ["java"]
        self.provide("java")
        os.environ["JAVA_HOME"] = str(self.jdk)
        box, env = self.installed(JAVA_HOME="/step/own")
        self.assertEqual(box[2], str(self.jdk))
        self.assertEqual(env["JAVA_HOME"], "/step/own")
        self.assertEqual(env["PATH"].split(":")[0], "/run/itl-jdk/bin")

    def test_javac_only_can_find_an_older_jdk_by_its_compiler(self):
        self.job["requires"] = ["javac"]
        self.provide("javac", marker="jre/lib/rt.jar")
        (self.bin / "javac").symlink_to(self.jdk / "bin/javac")
        self.assertEqual(self.installed()[0][2], str(self.jdk))

    def test_both_commands_must_come_from_one_installation(self):
        self.provide("java")
        (self.bin / "java").symlink_to(self.jdk / "bin/java")
        self.provide("javac", home=self.home / "other")
        (self.bin / "javac").symlink_to(self.home / "other/bin/javac")
        refusal, = self.missing()
        self.assertIn("java, javac", refusal)
        self.assertNotIn("stepTools", self.entry)
        self.provide("java", "javac", home=self.home / "complete")
        os.environ["JAVA_HOME"] = str(self.home / "complete")
        self.assertEqual(self.installed()[0][2], str(self.home / "complete"))

    def test_the_step_cannot_choose_a_host_directory_or_get_the_runners_entire_home(self):
        self.provide("java", "javac", home=self.home)
        self.provide("java", "javac")
        self.job["environment"] = {"variables": {"JAVA_HOME": str(self.jdk)}}
        os.environ["JAVA_HOME"] = str(self.home)
        self.assertIn("--needs-readiness", self.missing()[0])
        self.assertNotIn("stepTools", self.entry)

    def test_wrappers_in_local_bin_must_never_mount_the_parent_directory(self):
        folder = self.home / ".local/bin"
        folder.mkdir(parents=True)
        for name in ("java", "javac"):
            (folder / name).write_text("#!/bin/sh\nexit 1\n")
            (folder / name).chmod(0o755)
        os.environ["PATH"] = str(folder)
        self.assertIn("no Java installation", self.missing()[0])
        self.assertNotIn("stepTools", self.entry)

    def test_the_selected_installation_must_contain_its_tools(self):
        self.provide("java")
        self.provide("javac", home=self.home / "other")
        (self.jdk / "bin/javac").symlink_to(self.home / "other/bin/javac")
        os.environ["JAVA_HOME"] = str(self.jdk)
        self.assertIn("no Java installation", self.missing()[0])
        self.assertNotIn("stepTools", self.entry)

    def test_verification_can_supply_tlc_beside_java(self):
        self.job.update(requires=["java", "tlc"], workload="verification")
        self.provide("java")
        os.environ["JAVA_HOME"] = str(self.jdk)
        self.assertIn("TLC jar", self.missing()[0])
        jar = self.home / "tools/tla2tools.jar"
        jar.parent.mkdir()
        jar.touch()
        box, env = self.installed()
        self.assertEqual(box[-4:], ["--ro-bind", str(jar), env["TLA2TOOLS_JAR"], "--"])

    def test_tlc_alone_needs_a_runtime_for_the_jar_in_verification(self):
        self.job.update(workload="verification", requires=["tlc"])
        jar = self.home / "tools/tla2tools.jar"
        jar.parent.mkdir()
        jar.touch()
        self.assertIn("java", self.missing()[0])
        self.provide("java")
        os.environ["JAVA_HOME"] = str(self.jdk)
        box, env = self.installed()
        self.assertEqual(box, ["box", "--ro-bind", str(self.jdk), "/run/itl-jdk",
                               "--ro-bind", str(jar), "/run/itl-tools/tla2tools.jar", "--"])
        self.assertEqual(env["JAVA_HOME"], "/run/itl-jdk")

    def test_keep_prepared_jobs_services_and_non_routed_jobs_on_their_own_path(self):
        for job, entry in ((self.job, {}), ({**self.job, "needs": [{"readiness": "key"}]}, self.entry),
                           ({**self.job, "purpose": "resolve"}, self.entry)):
            adapter = mock.Mock()
            adapter.missing.return_value = []
            self.assertEqual(pipeline.step_tools.missing(job, entry, adapter, pipeline.sandbox), [])
            adapter.missing.assert_called_once_with(["java", "javac"])
            self.assertNotIn("stepTools", entry)


if __name__ == "__main__":
    unittest.main()
