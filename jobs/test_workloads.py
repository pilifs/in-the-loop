#!/usr/bin/env python3
"""Tests of the workload adapters (jobs/workloads/) and of how the pipeline chooses one for a job.

  python3 jobs/test_workloads.py
"""

import ast
import contextlib
from dataclasses import fields
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ["VERIFY_MACHINE_CONFIG"] = ""        # this machine's runner settings are not a test's
os.environ.setdefault("ITL_ORIGINALS_OFF", "1")
import pipeline  # noqa: E402
import readiness  # noqa: E402
import workload_services  # noqa: E402
from factory.base import decided  # noqa: E402


class WhichWorkload(unittest.TestCase):
    def test_a_job_of_the_first_format_is_the_verification_workloads_and_a_second_format_job_names_its_own(self):
        self.assertEqual(pipeline.workload_name({"schema": "verification-job/v1"}), "verification")
        self.assertEqual(pipeline.workload_name({}), "verification")                 # as every job was until 2026-11-27
        self.assertEqual(pipeline.workload_name({"schema": "itl-job/v2"}), "generic")
        self.assertEqual(pipeline.workload_name({"schema": "itl-job/v2", "workload": "verification"}), "verification")
        self.assertIs(pipeline.workload_of({"schema": "itl-job/v2"}), pipeline.workload("generic"))
        self.assertIsNone(pipeline.workload("no_such_adapter"))
        self.assertIsNone(pipeline.workload("../pipeline"))                          # a name, never a path

    def test_a_project_keeps_its_job_type_in_its_own_folder_and_nothing_else_there_becomes_one(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(pipeline, "CODE", Path(tmp)), mock.patch.object(pipeline, "_WORKLOADS", {}):
            folder = Path(tmp) / "projects/java-proof-workflow/workloads"
            folder.mkdir(parents=True)
            for name in ("verification", "setup"):
                (folder / f"{name}.py").write_text(f"NAME = {name!r}\n")
            self.assertEqual(pipeline.workload_names(), ["generic", "release_rehearsal", "resolution", "verification"])
            self.assertEqual(Path(pipeline.workload("verification").__file__).parent, folder)
            self.assertIsNone(pipeline.workload("setup"))

    def test_a_job_with_registered_project_inputs_waits_where_their_reader_is_missing(self):
        with mock.patch.object(pipeline, "project_inputs", None):
            self.assertEqual(pipeline.project_problems({}, "HEAD"), [])
            said, = pipeline.project_problems({"projectWork": {"key": "made up"}}, "HEAD")
        self.assertIn("lacks jobs/project_inputs.py", said)

    def test_both_adapters_answer_everything_the_pipeline_asks(self):
        generic, verification = pipeline.workload("generic"), pipeline.workload("verification")
        asked = ["NAME", "SIGNALS", "SUSPICIOUS", "COLLECT_HOOKS", "tools", "missing", "reservation", "prepare", "step_env",
                 "scan", "verdicts", "conclusion"]
        for adapter in (generic, verification):
            self.assertEqual([name for name in asked if not hasattr(adapter, name)], [], adapter.NAME)
            self.assertIs(adapter.services, pipeline.SERVICES)

    def test_every_version_of_the_source_lists_is_kept_once_under_the_digest_that_a_receipt_names(self):
        settings = {**pipeline.DEFAULTS["runner"], "readiness_dir": "store", "fetch_allow": ["https://one.example/"]}
        job = {"schema": "itl-job/v2", "id": "job", "workload": "resolution"}

        def given(folder, env):
            runner = pipeline.Runner.__new__(pipeline.Runner)
            runner.runner, runner.state = settings, Path(folder)
            pipeline.workload("resolution").step_env(runner.services_for(job, Path(folder)), job, {}, Path(folder), env)

        with tempfile.TemporaryDirectory() as folder, mock.patch.object(pipeline, "times_file", lambda state: Path(folder) / "times"):
            digests = []
            for more in ([], [], ["https://two.example/"]):
                settings["fetch_allow"] += more
                env = {}
                given(folder, env)
                with mock.patch.dict(os.environ, env):
                    allowed = json.loads(env["ITL_FETCH_ALLOW"])
                    digests.append(readiness.lists_in_force(allowed, readiness.fetch_rule(), readiness.replacements())[1])
            rows = list(decided.rows(folder, "sources/lists"))
            with (mock.patch.object(pipeline, "times_file", side_effect=ValueError("invalid pointer")),
                  mock.patch.object(decided, "save", side_effect=OSError("disk full")), mock.patch("builtins.print")):
                again = {}
                given(folder, again)
                self.assertEqual(again, env)
                self.assertEqual([gap["error"] for gap in decided.gaps(folder)], ["OSError"])
        self.assertEqual([r["about"] for r in rows], [digests[0], digests[2]])
        self.assertEqual(rows[1]["basis"]["allow"], ["https://one.example/", "https://two.example/"])

    def test_a_missing_tool_is_named(self):
        self.assertEqual(pipeline.workload("verification").missing(["no-such-tool-anywhere"]), ["no-such-tool-anywhere"])

    def test_a_job_type_says_what_its_hook_writes_and_when_it_is_not_needed(self):
        table, other = "python3 examples/tools/build.py --index-only", "echo another hook"
        config = {"runner": {"after_collect": [table, other]}}
        self.assertEqual(list(pipeline.hook_outputs([table, other, pipeline.COSTS_HOOK])),
                         ["examples/README.md", "examples/index.json", "examples/gap-inventory.md", "lib/tests/costs.json"])
        project, timing = "verification/projects/a/b/1/review.md", "verification/test-costs/observations/one.json"
        for applied, hooks in (([], [table, other]), (["out.txt"], [table, other]), ([project], [other]), ([project, "out.txt"], [table, other]),
                               ([timing], [table, other, pipeline.COSTS_HOOK])):
            with self.subTest(applied):
                self.assertEqual(pipeline.collect_hooks(config, applied), hooks)
        unset = {"runner": {"after_collect": None}}
        self.assertEqual(pipeline.collect_hooks(unset, ["out.txt"]), [table])
        with mock.patch.dict(pipeline._WORKLOADS, {"verification": None}):    # as where the checkout lacks it: the hook runs, and nobody knows its files
            self.assertEqual((list(pipeline.hook_outputs([table])), pipeline.collect_hooks(config, [project])), ([], [table, other]))
            self.assertEqual(pipeline.collect_hooks(unset, ["out.txt"]), [])
            self.assertEqual(pipeline.unclaimed([table, other, pipeline.COSTS_HOOK]), [table, other])
        self.assertEqual(pipeline.unclaimed([table, other, pipeline.COSTS_HOOK]), [other])

    def test_a_hook_that_nobody_knows_still_runs_and_the_collect_says_so(self):
        said = io.StringIO()
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(pipeline, "ROOT", Path(folder)), contextlib.redirect_stderr(said):
            rows = pipeline.regenerate({"runner": {"after_collect": ["true", "false"]}}, ["out.txt"])
        self.assertEqual([(r["command"], r["exitCode"], r.get("outputs")) for r in rows], [("true", 0, "unknown"), ("false", 1, None)])
        self.assertEqual(said.getvalue().count("no commit of these results names it"), 1)

    def test_a_runner_loads_every_job_type_at_its_start_and_a_broken_one_stops_no_other(self):
        real, said, table = pipeline.records.load, io.StringIO(), "python3 examples/tools/build.py --index-only"

        def load(name, path):
            if path.stem in broken:
                raise SyntaxError("half a file")
            return real(name, path)
        with mock.patch.object(pipeline.records, "load", load), contextlib.redirect_stderr(said):
            # The hook is asked of the adapters in turn. A broken one that knows it leaves it unclaimed, and one before it is passed over.
            for broken, names in (({"verification"}, []), ({"release_rehearsal"}, ["examples/README.md", "examples/index.json", "examples/gap-inventory.md"])):
                with self.subTest(broken), mock.patch.object(pipeline, "_WORKLOADS", {}):
                    self.assertEqual((list(pipeline.hook_outputs([table])), pipeline.collect_hooks({"runner": {"after_collect": [table]}}, ["out.txt"])),
                                     (names, [table]))
                    pipeline.load_workloads()
                    self.assertEqual({name for name, adapter in pipeline._WORKLOADS.items() if adapter is None}, broken)
                    self.assertEqual(set(pipeline._WORKLOADS), {"generic", "release_rehearsal", "resolution", "verification"})
        self.assertEqual(said.getvalue().splitlines(), [f"{pipeline.workload_place(name)} can't be loaded, and its jobs wait: SyntaxError: half a file"
                                                       for name in ("verification", "release_rehearsal")], "each is told once")
        broken = {"generic"}
        with mock.patch.object(pipeline.records, "load", load), mock.patch.object(pipeline, "_WORKLOADS", {}), self.assertRaises(SyntaxError):
            pipeline.workload("generic")


class WhatAWorkloadGets(unittest.TestCase):
    """The two contracts of workload_services.py are all of the runner that reaches a job type (restructure.md, A2.1)."""

    FILES = list(pipeline.workload_files().values())
    CONTRACTS = {"services": workload_services.Services, "host": workload_services.JobServices}

    def test_an_adapter_uses_what_the_contracts_name_and_they_name_nothing_that_none_uses(self):
        used = {name: set() for name in self.CONTRACTS}
        for path in self.FILES:
            tree = ast.parse(path.read_text())
            for node in ast.walk(tree):
                if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in used:
                    used[node.value.id].add(node.attr)
                names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module] if isinstance(node, ast.ImportFrom) else []
                self.assertEqual([n for n in names if n.partition(".")[0] not in {*sys.stdlib_module_names, "checker_source"}], [], path.name)
        self.assertEqual(used, {name: {f.name for f in fields(contract)} for name, contract in self.CONTRACTS.items()})

    def test_every_adapter_works_with_stand_ins_where_there_is_no_pipeline(self):
        receipts = {"a": {"state": "ready", "level": "builds"}, "b": {"state": "withheld", "stage": "fetch", "outcome": "absent"}}
        adapters = {}
        services = workload_services.Services(
            scan_log=lambda log, patterns: ([], {f"{tool}:{kind}": 1 for tool, kind, _ in patterns}, 7), signal_verdicts=lambda steps: ["said"],
            first_line=lambda command: "1.0", find_command=lambda name: name == "packer", read_git=lambda *args: SimpleNamespace(returncode=1),
            root=lambda: Path("/nowhere"), generic=lambda: adapters["generic"], readiness_receipt=lambda store, key: receipts.get(key))
        host = workload_services.JobServices(state=Path("/nowhere"), build_memory=9, fetch_access=lambda: {"ITL_FETCH_ALLOW": "[]"})
        with mock.patch.dict(sys.modules, {"pipeline": None, "jobs_pipeline": None, "readiness": None}):
            for path in self.FILES:
                adapter = adapters[path.stem] = pipeline.records.load(f"alone_{path.stem}", path)
                adapter.services = services
            for name, adapter in adapters.items():
                with self.subTest(name):
                    self.assertEqual((adapter.NAME, adapter.missing(["packer", "absent"])), (name, ["absent"]))
                    self.assertEqual(adapter.reservation(host, {"requires": []}, {"memoryLimit": 5}, "HEAD"), 5)
                    self.assertEqual(adapter.scan("log")[1:], ({f"{t}:{k}": 1 for t, k, _ in adapter.SIGNALS}, 7))
                    env = {}
                    adapter.step_env(host, {}, {"limits": {"memoryLimitBytes": 1 << 30}}, Path("/nowhere"), env)
                    self.assertEqual("ITL_FETCH_ALLOW" in env, name == "resolution")
            self.assertEqual(adapters["verification"].reservation(host, {"requires": ["jvmcontract"]}, {"memoryLimit": 5}, "HEAD"), 9)
            concluded = adapters["resolution"].conclusion({"labels": {"readiness": ["a", "b", "c"]}}, {})
            self.assertEqual((concluded["verdict"], [row["verdict"] for row in concluded["readiness"]]), ("withheld", ["ready", "withheld", "none"]))
        self.assertEqual(adapters["resolution"].REQUESTS, readiness.FOLDER)

    def runner(self, folder, **settings):
        runner = pipeline.Runner.__new__(pipeline.Runner)
        runner.state, runner.isolation, runner.wrapper = Path(folder), "none", Path(folder) / "wrapper"
        runner.runner = {**pipeline.DEFAULTS["runner"], "readiness_dir": folder, "build_memory": 300, "stall_window": 60, "max_timeout": 900,
                         "job_oom_score_adj": 7, **settings}
        return runner

    def test_only_a_resolution_job_gets_the_permission_to_fetch_and_only_a_started_one_runs_a_command(self):
        with tempfile.TemporaryDirectory() as folder:
            runner = self.runner(folder)
            for name in ("generic", "verification", "resolution", "release_rehearsal"):
                job = {"schema": "itl-job/v2", "id": "job", "workload": name}
                before, started = runner.services_for(job), runner.services_for(job, Path(folder), {}, {})
                self.assertEqual((before.run_first, before.allow_reading, before.fetch_access), (None, None, None), name)
                self.assertEqual((started.fetch_access is not None, callable(started.run_first)), (name == "resolution", True), name)
            self.assertIsNone(runner.services_for({"id": "job"}, Path(folder), {}, {}).fetch_access, "a job of the first format")

    def test_a_command_before_the_steps_runs_under_the_runners_limits_and_can_be_stopped_with_the_job(self):
        made = []

        class Step:
            def __init__(self, *limits):
                made.append(limits)

            def run(self, command, work, env, log, stats, wrapper, timeout):
                log.parent.mkdir(parents=True, exist_ok=True)
                log.write_text("building\nfatal: Cannot allocate memory\n")
                made.append((command, env, stats.name, wrapper, timeout))
                return dict(next(outcomes))
        outcomes = iter([{"exitCode": 0, "oomKills": 0}, {"exitCode": 1, "oomKills": 1}, {"exitCode": 1, "oomKills": 0}])
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(pipeline, "Step", Step):
            runner = self.runner(folder)
            job, result = {"id": "20261231-000000-made-up"}, {"id": "20261231-000000-made-up", "steps": []}
            entry = {"attempt": SimpleNamespace(run_dir=Path(folder)), "cpus": 0.5, "memory": 200, "steps": []}
            host = runner.services_for(job, Path(folder), result, entry)
            record = host.run_first("build jvmcontract", "cargo build", {"A": "1"}, 60)
            self.assertEqual(made, [(f"vjob-{pipeline.scope_id(job['id'])}-build", "none", 1, 300, 60, 900, 7),
                                    ("cargo build", {"A": "1"}, "0-build-jvmcontract.stats", runner.wrapper, 60)])
            self.assertEqual((record["index"], record["name"], record["status"], record["log"]["path"], record["signalCounts"]),
                             (0, "build jvmcontract", "passed", "logs/0-build-jvmcontract.log", {"memory:out-of-memory": 1}))
            self.assertIs(result["steps"][0], record)
            self.assertIsInstance(entry["steps"][0], Step, "what stops the job reaches it here")
            self.assertEqual([host.run_first("again", "x", {}, 1)["status"] for _ in range(2)], ["out-of-memory", "failed"])
            host.allow_reading("/tool")
            self.assertNotIn("readonly", entry, "the steps of this job see the machine as it is")
            entry["alone"] = Path(folder)
            host.allow_reading("/tool")
            self.assertEqual(entry["readonly"], ["/tool"])


class TheGenericWorkload(unittest.TestCase):
    """What makes the pipeline usable where no checker is installed: it asks the machine for nothing but the job's
    own requirements, on PATH."""

    def setUp(self):
        self.generic = pipeline.workload("generic")

    def test_it_looks_for_a_requirement_on_the_path_and_knows_no_checker(self):
        with tempfile.TemporaryDirectory() as bare, mock.patch.dict(os.environ, {"PATH": bare, "JAVA_HOME": "/somewhere/else"}):
            tool = Path(bare) / "packer"
            tool.write_text("#!/bin/sh\n")
            tool.chmod(0o755)
            self.assertEqual(self.generic.missing(["packer", "java", "jbmc"]), ["java", "jbmc"])
            # The verification workload takes a JDK from JAVA_HOME; this one does not know what a JDK is.
            self.assertEqual(pipeline.workload("verification").missing(["java"]), [])

    def test_a_record_of_the_machine_lists_no_checker_and_probes_for_none(self):
        with mock.patch.object(pipeline, "_ENVIRONMENT", {}), mock.patch.object(pipeline, "first_line", lambda cmd: f"{cmd[0]} here") as _:
            tools = pipeline.environment("made-up", self.generic)["tools"]
            self.assertEqual(sorted(tools), ["coreutils", "git", "systemd"])
            verifying = pipeline.environment("made-up", pipeline.workload("verification"))["tools"]
            self.assertTrue({"java", "javac", "jbmc", "tlc", "cargo", "rustc"} <= set(verifying))

    def test_it_reserves_the_jobs_limit_adds_nothing_to_a_step_and_concludes_nothing(self):
        self.assertEqual(self.generic.reservation(None, {"requires": ["jvmcontract"]}, {"memoryLimit": 123}, "HEAD"), 123)
        env = {"PATH": "/bin"}
        self.generic.step_env(None, {}, {"limits": {"memoryLimitBytes": 1 << 30}}, Path("/nowhere"), env)
        self.assertEqual(env, {"PATH": "/bin"})
        self.assertIsNone(self.generic.conclusion({}, {"status": "passed", "steps": []}))

    def test_it_reads_one_thing_out_of_a_log(self):
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "log"
            log.write_text("VERIFICATION SUCCESSFUL\nfatal: Cannot allocate memory\ntest result: ok. 3 passed; 0 failed\n")
            signals, counts, lines = self.generic.scan(log)
            self.assertEqual((counts, lines, [s["line"] for s in signals]), ({"memory:out-of-memory": 1}, 3, [2]))
            _, verifying, _ = pipeline.workload("verification").scan(log)
            self.assertEqual(verifying, {"jbmc:proved": 1, "memory:out-of-memory": 1, "cargo:tests": 1})


class TheCheckerAJobRequires(unittest.TestCase):
    """The verification workload builds jvmcontract for a job that requires it, and tells the job's steps which one they have."""

    def setUp(self):
        self.runner = pipeline.Runner.__new__(pipeline.Runner)
        self.runner.state = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.runner.runner = {"build_memory": 6 * 1024 ** 3}

    def test_a_box_office_b12_job_requires_jvmcontract_and_its_build(self):
        job = {"id": "job", "requires": pipeline.example_job_parts("110")["requires"]}    # as `submit --example 110` writes it
        self.assertEqual(job["requires"], ["java", "javac", "gradle", "jvmcontract"])
        self.assertEqual(self.runner.reservation(job, {"memoryLimit": 1024 ** 3}, "HEAD"), 6 * 1024 ** 3)
        adapter = pipeline.workload("verification")
        result = {"jvmcontract": {"path": "/runner/tools/selected-tree/jvmcontract"}}
        entry = {"alone": self.runner.state, "readonly": ["/bundle"]}
        with mock.patch.object(adapter, "build_jvmcontract"):
            adapter.prepare(self.runner.services_for(job, self.runner.state, result, entry), job, "HEAD", self.runner.state, result)
        self.assertEqual(entry["readonly"], ["/bundle", "/runner/tools/selected-tree/jvmcontract"])

    def test_a_jobs_own_jvmcontract_is_named_by_the_lib_tree_it_was_built_from(self):
        """A job that requires jvmcontract gets $JVMCONTRACT and $JVMCONTRACT_LIB_TREE (the git tree id of the lib/ it
        was built from, which $VERIFY_SOURCE_COMMIT's lib/ is), so a record can name the binary's source; a job
        without one gets neither."""
        exe = self.runner.state / "tools" / "jvmcontract" / ("a" * 40) / "jvmcontract"
        result = {"limits": {"memoryLimitBytes": 4 * 1024 ** 3, "cpus": 2}, "sourceCommit": "b" * 40,
                  "jvmcontract": {"libTree": "a" * 40, "path": str(exe), "built": True}}
        env = self.runner.step_env({"id": "job"}, result, self.runner.state / "work")
        self.assertEqual((env["JVMCONTRACT"], env["JVMCONTRACT_LIB_TREE"], env["VERIFY_SOURCE_COMMIT"]),
                         (str(exe), "a" * 40, "b" * 40))
        del result["jvmcontract"]
        with mock.patch.dict(os.environ, {"JVMCONTRACT_LIB_TREE": "c" * 40}):
            env = self.runner.step_env({"id": "job"}, result, self.runner.state / "work")
        self.assertNotIn("JVMCONTRACT_LIB_TREE", env, "an inherited tree would name a binary the job didn't build")


class WhatACheckerSaid(unittest.TestCase):
    """A job that ran as expected and a claim that held are two things."""

    def conclude(self, status, *steps):
        result = {"status": status, "steps": [{"index": i, "status": "passed", "signalCounts": counts, "signals": signals}
                                              for i, (counts, signals) in enumerate(steps, 1)]}
        return pipeline.workload("verification").conclusion({}, result)

    def example(self, verdict):
        return {"tool": "example", "kind": "as-expected", "line": 9, "text": "", "groups": ["146", verdict]}

    def test_a_job_that_passed_may_have_refuted_its_claim(self):
        refuted = self.conclude("passed", ({"tlc:invariant-violated": 1, "example:as-expected": 1}, [self.example("violation")]))
        self.assertEqual((refuted["verdict"], refuted["counts"]["refuted"], refuted["asExpected"]), ("refuted", 2, {"examples": 1, "unexpected": 0}))
        self.assertIn("at the bounds and the source revision of the job", refuted["scope"])
        proved = self.conclude("passed", ({"jbmc:proved": 2}, []))
        self.assertEqual((proved["verdict"], proved["counts"]), ("established", {"established": 2, "refuted": 0, "open": 0}))

    def test_no_checkers_line_is_never_established_and_steps_that_disagree_are_mixed(self):
        self.assertEqual(self.conclude("passed", ({"cargo:tests": 1}, []))["verdict"], "none")
        self.assertEqual(self.conclude("passed", ({}, []))["verdict"], "none")
        self.assertEqual(self.conclude("passed", ({"jbmc:proved": 1}, []), ({"jbmc:refuted": 1}, []))["verdict"], "mixed")
        self.assertEqual(self.conclude("passed", ({"jbmc:proved": 1, "jbmc:no-verdict": 1}, []))["verdict"], "open")
        # A job stopped at a limit gave no verdict, whatever its log held before it was stopped.
        self.assertEqual(self.conclude("timeout", ({"jbmc:proved": 1}, []))["verdict"], "none")

    def test_pipeline_build_dir_uses_shared_subdir_when_external_build_dir_configured(self):
        verification = pipeline.workload("verification")
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            cargo_home, build_root, default = base / "cargo-home", base / "cargo-targets", base / "state/cargo-target"
            cargo_home.mkdir()
            build_root.mkdir()
            env = {k: v for k, v in os.environ.items() if k != "CARGO_BUILD_BUILD_DIR"}
            env["CARGO_HOME"] = str(cargo_home)
            with mock.patch.dict(os.environ, env, clear=True):
                self.assertEqual(verification._pipeline_build_dir(default), default)
                (cargo_home / "config.toml").write_text(
                    f'[build]\nbuild-dir = "{build_root}/{{workspace-path-hash}}"\n',
                    encoding="utf-8",
                )
                self.assertEqual(verification._pipeline_build_dir(default), build_root.resolve() / "pipeline")


if __name__ == "__main__":
    unittest.main()
