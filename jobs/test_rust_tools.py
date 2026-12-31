"""Rust requirements on the runner and the tool view passed to a queued step."""
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

import pipeline
import rust_tools


class RustTools(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(mock.patch.dict(os.environ, {"HOME": str(self.home), "PATH": str(self.home / "system")}, clear=True))
        self.job = {"schema": pipeline.JOB_SCHEMA_V2, "purpose": "test", "requires": ["cargo"],
                    "steps": [{"run": "python3 tests.py"}]}
        self.entry = {"storageLease": "lease"}
        self.root = self.home / ".rustup/toolchains/current"
        self.cargo = self.home / ".cargo"
        self.program(self.root / "bin/rustc")
        self.program(self.root / "bin/cargo")
        self.program(self.cargo / "bin/rustup")
        for name in ("cargo", "rustc"):
            (self.cargo / "bin" / name).symlink_to("rustup")
        self.select = self.enterContext(mock.patch.object(rust_tools.subprocess, "run",
                                       return_value=SimpleNamespace(returncode=0, stdout=str(self.root / "bin/rustc") + "\n")))

    def program(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
        path.chmod(0o755)

    def prepare(self):
        runner = self.runner = pipeline.Runner.__new__(pipeline.Runner)
        runner.state = self.home / "state"
        runner.runner = {"link": [], "build_memory": 1, "stall_window": 5, "max_timeout": 30, "job_oom_score_adj": None}
        self.entry["attempt"] = mock.Mock()
        result = {"status": None, "attention": []}
        with mock.patch.object(pipeline, "conflicted", return_value=False), mock.patch.object(pipeline, "unpack"), \
                mock.patch.object(runner, "lay_readiness", return_value=True):
            runner.prepare(self.job, "source", self.home / "work", result, self.entry)
        return result

    def test_indirect_cargo_gets_the_real_toolchain_and_only_public_downloads(self):
        public = "index.crates.io-1949cf8c6b5b557f"
        for part in ("cache", "index", "src"):
            for source in (public, "elsewhere"):
                (self.cargo / "registry" / part / source).mkdir(parents=True)
        (self.cargo / "registry/index/index.crates.io-0000000000000000").symlink_to(self.home, target_is_directory=True)
        self.job["environment"] = {"variables": {"RUSTUP_HOME": "/untrusted", "PATH": "/from-job"}}
        self.assertIsNone(self.prepare()["status"])
        self.assertEqual(self.select.call_args.args[0], [str(self.cargo / "bin/rustup"), "which", "rustc"])
        self.assertEqual(self.select.call_args.kwargs["cwd"], self.home)
        box, env = ["box", "--"], {"PATH": "/from-job", "RUSTC_WRAPPER": "host", "CARGO_TARGET_DIR": "shared"}
        self.entry["stepTools"].install(box, env, {})
        self.assertEqual(box[:2] + box[-1:], ["box", "--ro-bind", "--"])
        self.assertEqual(box[1:-1:3], ["--ro-bind"] * 3)
        self.assertEqual(box[2:-1:3], [str(self.root), *(str(self.cargo / "registry" / k / public) for k in ("index", "cache"))])
        self.assertEqual(env, {"PATH": "/run/itl-rust/bin:/from-job", "CARGO_HOME": "/tmp/itl-cargo"})
        self.assertEqual(box[3:-1:3], ["/run/itl-rust", *(f"/tmp/itl-cargo/registry/{k}/{public}" for k in ("index", "cache"))])

    def test_a_missing_native_cargo_stops_preparation_even_when_the_proxy_exists(self):
        (self.root / "bin/cargo").unlink()
        result = self.prepare()
        self.assertEqual(result["status"], "error")
        self.assertIn("lacks cargo", result["attention"][0])
        self.assertIn("--needs-readiness", result["attention"][0])
        self.assertNotIn("stepTools", self.entry)

    def test_unusable_selection_never_mounts_an_arbitrary_parent(self):
        self.select.return_value.stdout = str(self.cargo / "bin/rustc")
        result = self.prepare()
        self.assertEqual(result["status"], "error")
        self.assertNotIn("stepTools", self.entry)

    def test_the_failed_timing_job_gets_its_declared_tools_before_the_python_step(self):
        # Replay the actual job through preparation and command assembly. Never run its timing workload.
        receipt = pipeline.layout.find_result(pipeline.CODE, "20261225-014954-measure-where-one-quick-checker-commit-c-11f913c80e13")
        recorded = json.loads((receipt / "result.json").read_bytes())
        self.job = recorded["job"]["spec"]
        self.assertEqual(recorded["status"], "failed")
        self.assertNotIn("cargo", self.job["steps"][0]["run"])
        self.assertIn("cargo", self.job["requires"])
        for name in ("cc", "ar", "jbmc"):
            self.program(self.home / "system" / name)
        for name in ("bin/java", "bin/javac", "lib/modules"):
            self.program(self.home / "jdk" / name)
        os.environ["JAVA_HOME"] = str(self.home / "jdk")
        result = self.prepare()
        self.assertIsNone(result["status"], result["attention"])
        result.update(sourceCommit="example", steps=[], limits={"cpus": 1, "memoryLimitBytes": 1024 ** 3, "timeoutSeconds": 30})
        self.runner.stopping, self.runner.isolation = False, "none"
        self.runner.state, self.runner.wrapper = self.home / "state", self.home / "wrapper"
        self.entry.update(steps=[], alone=self.home / "attempt")
        self.entry["attempt"].bulk = self.home / "attempt"
        with mock.patch.object(pipeline, "git", return_value=SimpleNamespace(stdout="tree")), \
                mock.patch.object(pipeline.sandbox, "prefix", return_value=["box", "--"]), \
                mock.patch.object(pipeline.Step, "run", side_effect=StopIteration) as run, self.assertRaises(StopIteration):
            self.runner.run_steps(self.job, self.home / "work", self.home / "attempt", result, self.entry)
        self.assertEqual(run.call_args.args[0], self.job["steps"][0]["run"])
        self.assertTrue(run.call_args.args[2]["PATH"].startswith("/run/itl-rust/bin:/run/itl-jdk/bin:"))
        self.assertIn(str(self.root), self.entry["steps"][0].prefix)

    def test_generic_rust_jobs_can_declare_java_and_use_a_relocated_registry(self):
        self.job.update(requires=["cargo", "java"])
        os.environ["JAVA_HOME"] = str(self.home / "jdk")
        self.program(self.home / "jdk/bin/java")
        self.program(self.home / "jdk/lib/modules")
        other = self.home / "second-drive"
        public = other / "index/index.crates.io-1949cf8c6b5b557f"
        public.mkdir(parents=True)
        (self.cargo / "registry").symlink_to(other, target_is_directory=True)
        self.assertIsNone(self.prepare()["status"])
        self.assertEqual([source for source, _ in self.entry["stepTools"].mounts], [self.root, public, self.home / "jdk"])

    def test_other_prerequisites_and_job_owned_cargo_home_are_preserved(self):
        self.job["requires"].append("missing-test-command")
        (self.cargo / "registry/cache/index.crates.io-1949cf8c6b5b557f").mkdir(parents=True)
        self.assertIn("missing-test-command", self.prepare()["attention"][0])
        box = ["--"]
        custom = {"CARGO_HOME": "/tmp/own", "CARGO_TARGET_DIR": "out"}
        env = custom.copy()
        self.entry["stepTools"].install(box, env, custom)
        self.assertEqual(box, ["--ro-bind", str(self.root), "/run/itl-rust", "--"])
        self.assertEqual({k: env[k] for k in custom}, custom)

    def test_declared_jdk_and_tlc_are_visible_to_the_verification_workload(self):
        self.job.update(workload="verification", requires=["cargo", "java", "javac", "tlc"])
        jdk = self.home / "jdk"
        for name in ("bin/java", "bin/javac", "lib/modules"):
            self.program(jdk / name)
        os.environ["JAVA_HOME"] = str(jdk)
        jar = self.home / "tools/tla2tools.jar"
        self.program(jar)
        self.assertIsNone(self.prepare()["status"])
        box, env = ["--"], {}
        self.entry["stepTools"].install(box, env, {})
        self.assertEqual(box[1::3], [str(self.root), str(jdk), str(jar)])
        self.assertEqual(env["TLA2TOOLS_JAR"], "/run/itl-tools/tla2tools.jar")
        self.assertIn(env["JAVA_HOME"] + "/bin", env["PATH"].split(os.pathsep))

    def test_no_extra_mounts_for_prepared_inputs_service_steps_and_non_rust_jobs(self):
        for job, entry in ((self.job, {}), ({**self.job, "needs": [{"readiness": "key"}]}, self.entry),
                           ({**self.job, "purpose": "resolve"}, self.entry), ({"requires": ["jvmcontract"]}, self.entry)):
            adapter = mock.Mock()
            adapter.missing.return_value = ["as before"]
            self.assertEqual(pipeline.step_tools.missing(job, entry, adapter, pipeline.sandbox), ["as before"])
            adapter.missing.assert_called_once_with(job["requires"])
            self.assertNotIn("stepTools", entry)
        self.select.assert_not_called()


if __name__ == "__main__":
    unittest.main()
