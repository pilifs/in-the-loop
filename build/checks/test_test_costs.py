#!/usr/bin/env python3
"""Tests for test_costs.py, on made-up inputs; `measure` itself is never run here.
Run: python3 lib/tools/test_costs.py run build/checks/test_test_costs.py"""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from build.checks import test_costs as tc  # noqa: E402
from build.checks.cost_tier import cost  # noqa: E402

HERE = Path(__file__).resolve().parent

JUNIT_DEBUG = """<?xml version="1.0" encoding="UTF-8"?>
<testsuites name="nextest-run" tests="4">
  <testsuite name="jvmcontract" tests="1">
    <testcase name="spec::tests::parses" classname="jvmcontract" time="0.012"/>
  </testsuite>
  <testsuite name="jvmcontract::conformance" tests="3">
    <testcase name="the_runner_compiles" classname="jvmcontract::conformance" time="4.500"/>
    <testcase name="the_corpus_agrees" classname="jvmcontract::conformance" time="61.000">
      <failure type="test failure">assertion failed</failure>
    </testcase>
    <testcase name="a_slow_pure_test" classname="jvmcontract::conformance" time="2.000"/>
  </testsuite>
</testsuites>
"""

JUNIT_RELEASE = """<?xml version="1.0" encoding="UTF-8"?>
<testsuites name="nextest-run" tests="1">
  <testsuite name="jvmcontract::heap" tests="1">
    <testcase name="the_object_properties_under_jbmc" classname="jvmcontract::heap" time="120.000"/>
  </testsuite>
</testsuites>
"""

CARGO_TEST = """\
    Finished `test` profile [unoptimized + debuginfo] target(s) in 0.40s
     Running unittests src/lib.rs (target/debug/deps/jvmcontract-0123456789abcdef)
test result: ok. 258 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 3.00s
     Running tests/conformance.rs (target/debug/deps/conformance-0123456789abcdef)
test result: FAILED. 10 passed; 1 failed; 2 ignored; 0 measured; 0 filtered out; finished in 60.50s
   Doc-tests jvmcontract
test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.10s
"""


def watched(binary, name, attempt=1, **extra):
    return {"binary": binary, "name": name, "profile": "measure", "attempt": str(attempt), "wall_s": 1.0,
            "cpu_s": 0.5, "max_rss_mb": 50.0, "tree_peak_mb": 40.0, "spawned": {}, "exit": 0, **extra}


class Names(unittest.TestCase):
    def test_tool_names(self):
        jdk = "/opt/jdk/bin"
        cases = [
            (("/usr/bin/jbmc", ["jbmc", "Foo.class"]), "jbmc"),
            ((f"{jdk}/javac", ["javac", "-d", "out", "A.java"]), "javac"),
            ((f"{jdk}/java", ["java", "-cp", "out", "Runner"]), "java"),
            ((f"{jdk}/java", ["java", "-cp", "/x/tla2tools.jar", "tlc2.TLC", "M"]), "tlc"),
            (("/usr/bin/bash", ["bash", "/opt/tools/bin/tlc", "M.tla"]), "tlc"),
            (("/usr/bin/dash", ["sh", "/tmp/t/jbmc-stand-in", "--version"]), "sh jbmc-stand-in"),
            (("/usr/bin/python3.14", ["python3", "-I", "fake_jbmc.py"]), "python3 fake_jbmc.py"),
            (("/repo/lib/target/debug/jvmcontract", ["jvmcontract", "prove"]), "jvmcontract"),
            (("/usr/bin/gnusleep", ["sleep", "1"]), "sleep"),
            (("/usr/bin/jbmc", []), "jbmc"),
            ((None, []), "?"),
        ]
        for (exe, argv), name in cases:
            self.assertEqual(tc.tool_name(exe, argv), name, argv)


class Tiers(unittest.TestCase):
    def test_tiers_by_tool_time_and_memory(self):
        self.assertEqual(tc.tier(0.2, 30, {}), ("unit", "in process, under 1 s"))
        self.assertEqual(tc.tier(1.5, 30, {})[0], "tool")
        self.assertEqual(tc.tier(0.5, 30, {"javac": 1}), ("tool", "spawns javac"))
        self.assertEqual(tc.tier(0.5, 30, {"jbmc": 2, "javac": 1}), ("proof", "spawns jbmc"))
        self.assertEqual(tc.tier(3.0, 30, {"tlc": 1})[0], "proof")
        self.assertEqual(tc.tier(10.0, 30, {"javac": 1}), ("proof", "10.0 s, over the tool tier's 10 s"))
        self.assertEqual(tc.tier(2.0, 1500, {"java": 1}), ("proof", "1500 MB, over the tool tier's 1024 MB"))


class Parsing(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_junit(self):
        (self.dir / "j.xml").write_text(JUNIT_DEBUG)
        cases = tc.read_junit(self.dir / "j.xml", "debug")
        self.assertEqual(cases[("jvmcontract::conformance", "the_corpus_agrees")],
                         {"time_s": 61.0, "status": "failed", "profile": "debug"})
        self.assertEqual(cases[("jvmcontract", "spec::tests::parses")]["status"], "passed")
        self.assertEqual(tc.read_junit(self.dir / "missing.xml", "debug"), {})

    def test_watch_records_keep_the_last_attempt(self):
        w = self.dir / "watch"
        w.mkdir()
        (w / "1.json").write_text(json.dumps(watched("b", "t", attempt=2, cpu_s=9.0)))
        (w / "2.json").write_text(json.dumps(watched("b", "t", attempt=1)))
        (w / "3.json").write_text(json.dumps(watched("b", "u")))
        records = tc.read_watch(w)
        self.assertEqual(records[("b", "t")]["cpu_s"], 9.0)
        self.assertEqual(set(records), {("b", "t"), ("b", "u")})
        self.assertEqual(tc.read_watch(self.dir / "none"), {})

    def test_cargo_test_output(self):
        (self.dir / "c.log").write_text(CARGO_TEST)
        self.assertEqual(tc.read_cargo_test(self.dir / "c.log"), [
            {"binary": "src/lib.rs", "passed": 258, "failed": 0, "ignored": 0, "time_s": 3.0},
            {"binary": "tests/conformance.rs", "passed": 10, "failed": 1, "ignored": 2, "time_s": 60.5},
            {"binary": "doc-tests jvmcontract", "passed": 0, "failed": 0, "ignored": 0, "time_s": 0.1}])

    def test_group_config_puts_each_binary_alone(self):
        tc._group_config(self.dir / "g.toml", ["jvmcontract", "jvmcontract::bin/jvmcontract", "jvmcontract::heap"])
        doc = tomllib.loads((self.dir / "g.toml").read_text())
        self.assertEqual(doc["test-groups"], {"jvmcontract": {"max-threads": 1},
                                              "jvmcontract--bin-jvmcontract": {"max-threads": 1},
                                              "jvmcontract--heap": {"max-threads": 1}})
        self.assertEqual(doc["profile"]["measure"]["overrides"][2],
                         {"filter": "binary_id(=jvmcontract::heap)", "test-group": "jvmcontract--heap"})

    def test_inventory_from_raw_files(self):
        raw = self.dir / "raw"
        (raw / "watch").mkdir(parents=True)
        (raw / "junit-debug.xml").write_text(JUNIT_DEBUG)
        (raw / "junit-release.xml").write_text(JUNIT_RELEASE)
        records = [watched("jvmcontract", "spec::tests::parses", wall_s=0.01, max_rss_mb=20.0, tree_peak_mb=20.0),
                   watched("jvmcontract::conformance", "the_runner_compiles", spawned={"javac": 1, "java": 3}),
                   watched("jvmcontract::conformance", "the_corpus_agrees", spawned={"jbmc": 12}),
                   watched("jvmcontract::heap", "the_object_properties_under_jbmc", max_rss_mb=1300.0,
                           spawned={"jbmc": 4})]
        for i, r in enumerate(records):
            (raw / "watch" / f"{i}.json").write_text(json.dumps(r))
        (raw / "python.jsonl").write_text("".join(json.dumps(r) + "\n" for r in [
            {"file": "a/test_a.py", "name": "test_a.T.test_fast", "wall_s": 0.01, "cpu_s": 0.01, "tree_peak_mb": 0,
             "spawned": {}, "status": "passed"},
            {"file": "a/test_a.py", "name": "test_a.T.test_build", "wall_s": 3.0, "cpu_s": 2.0, "tree_peak_mb": 200,
             "spawned": {"javac": 2}, "status": "passed"},
            {"file": "a/test_a.py", "name": "test_a.T.test_skip", "wall_s": 0.0, "status": "skipped"},
            {"file": "b/test_b.py", "name": None, "status": "failed", "error": "ImportError: x"}]))
        (raw / "run.json").write_text(json.dumps({"cpus": 8, "default_cargo_test": {"wall_s": 70.0}}))
        path = self.dir / "costs.json"
        doc = tc.write_inventory(raw, "job 20000101-000000-x", path)
        self.assertEqual(json.loads(path.read_text()), doc)
        rust = {(r["binary"], r["name"]): r for r in doc["rust"]}
        self.assertEqual(rust[("jvmcontract", "spec::tests::parses")]["tier"], "unit")
        self.assertEqual(rust[("jvmcontract::conformance", "the_runner_compiles")]["why"], "spawns java, javac")
        self.assertEqual(rust[("jvmcontract::conformance", "the_corpus_agrees")]["tier"], "proof")
        slow = rust[("jvmcontract::conformance", "a_slow_pure_test")]
        self.assertEqual((slow["tier"], slow["cpu_s"], slow["peak_mb"]), ("tool", None, None))
        heap = rust[("jvmcontract::heap", "the_object_properties_under_jbmc")]
        self.assertEqual((heap["declared"], heap["profile"], heap["peak_mb"], heap["source"]),
                         ("ignored", "release", 1300.0, "job 20000101-000000-x"))
        summary = doc["summary"]["rust"]
        self.assertEqual((summary["tests"], summary["failed"], summary["default_proof_tier"],
                          summary["ignored_below_proof"]), (5, 1, 1, 0))
        self.assertEqual(summary["by_declared"]["default"], {"unit": 1, "tool": 2, "proof": 1})
        python = {r["name"]: r for r in doc["python"]}
        self.assertEqual(python["test_a.T.test_build"]["tier"], "tool")
        self.assertEqual(python["test_a.T.test_skip"]["tier"], None)
        self.assertEqual(python[None]["why"], "the file failed to load")
        self.assertEqual(doc["summary"]["python"]["by_file"]["a/test_a.py"], {"unit": 1, "tool": 1, "not measured": 1})
        self.assertEqual(doc["default_cargo_test"], {"wall_s": 70.0})


class Files(unittest.TestCase):
    def test_module_for_a_file_in_a_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg = Path(tmp) / "tools" / "targets"
            pkg.mkdir(parents=True)
            (pkg / "__init__.py").write_text("")
            (pkg / "test_x.py").write_text("")
            (Path(tmp) / "tools" / "test_y.py").write_text("")
            top, here, module = tc._module_for(pkg / "test_x.py")
            self.assertEqual((top, here, module), (pkg.parent.resolve(), pkg.resolve(), "targets.test_x"))
            self.assertEqual(tc._module_for(Path(tmp) / "tools" / "test_y.py")[2], "test_y")

    def test_python_test_files_leave_out_examples_and_build_outputs(self):
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel in ["examples/tools/test_build.py", "examples/052-x/test_inner.py", "lib/target/test_gen.py",
                        "verification/test_pipeline.py", "verification/helper.py", ".jj/test_no.py"]:
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                (root / rel).write_text("")
            with patch.object(os, "scandir", wraps=os.scandir) as scanned:
                found = [str(p.relative_to(root)) for p in tc.python_test_files(root)]
            self.assertNotIn(root / "examples/052-x", [Path(call.args[0]) for call in scanned.call_args_list])
            self.assertEqual(found, ["examples/tools/test_build.py", "verification/test_pipeline.py"])


class RunningATier(unittest.TestCase):
    """`run`'s commands for each tier, from a made-up inventory; the one test that runs them runs made-up files."""
    DOC = {"python": [
        {"file": "tools/targets/test_x.py", "name": "X.test_unit", "tier": "unit"},
        {"file": "tools/targets/test_x.py", "name": "X.test_proof", "tier": "proof"},
        {"file": "tools/test_y.py", "name": "Y.test_pending", "tier": "proof", "retier": "pending"},
        {"file": "tools/test_y.py", "name": "Y.test_tool", "tier": "tool"},
    ]}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "tools/targets").mkdir(parents=True)
        (self.root / "tools/targets/__init__.py").write_text("")

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_default_and_unit_tiers_run_cargo_and_every_python_file_with_both_variables_set(self):
        for tier, value in (("default", "tool"), ("unit", "unit")):
            runs = tc.tier_runs(tier, self.DOC, self.root)
            self.assertEqual([r[0] for r in runs], ["cargo test", "tools/targets/test_x.py", "tools/test_y.py"])
            label, argv, env, cwd = runs[0]
            self.assertEqual(argv, ["cargo", "test", "--manifest-path", "lib/Cargo.toml", "--profile", "test-fast"])
            own = os.path.join(tempfile.gettempdir(), "itl-tests-own")
            self.assertEqual((env, cwd), ({"JVMCONTRACT_TEST_TIER": value, "TEST_COST": value, "VERIFY_MACHINE_CONFIG": "",
                                           "ITL_ORIGINALS_OFF": "1",
                                   # no test takes a slot of this host's transfer budget (llm-dlc/tools/transfers.py)
                                   "ITL_TRANSFERS_HOME": os.path.join(tempfile.gettempdir(), "itl-transfers-of-tests"),
                                   # nor writes this checkout's traces, this machine's state or its Codex folder, nor
                                   # starts its clients (tests_own)
                                   **tc.tests_own(own)}, self.root))
            _, argv, env, _ = runs[1]
            self.assertEqual(argv[1:], ["-m", "unittest", "targets.test_x"])
            self.assertEqual(env["PYTHONPATH"], os.pathsep.join(["tools", "tools/targets"]))
            self.assertEqual(runs[2][2]["PYTHONPATH"], "tools")

    def test_every_test_is_started_off_this_machines_sessions_state_and_clients(self):
        # 2026-12-03: a test of cmd_sync rewrote real sessions' manifests in the working copy, so the next commit
        # synced them again, and a test of a command that is gone now started this machine's own Codex.
        with tempfile.TemporaryDirectory() as own:
            given = tc.tests_own(own, {"PATH": "/usr/bin"})
            self.assertEqual(given, {"ITL_UNDER_TEST": "1", "XDG_STATE_HOME": os.path.join(own, "state"),
                                     "CODEX_HOME": os.path.join(own, "codex"), "CLAUDE_CONFIG_DIR":os.path.join(own,"claude"),
                                     "ITL_TRANSFERS_HOME":os.path.join(own,"transfers"), "ITL_TEST_RUNS":os.path.join(own,"run-evidence"), "PATH": f"{tc.GUARDS}{os.pathsep}/usr/bin"})
            # Nor with the permit or the routing of the setup run whose agent started them.
            of_a_setup = {"PATH": "/usr/bin", "ITL_EARLY_SETUP": "{}", "ITL_SETUP_ROUTING_INDEX": "{}"}
            self.assertEqual(tc.tests_own(own, of_a_setup), {**given, "ITL_EARLY_SETUP": "", "ITL_SETUP_ROUTING_INDEX": ""})
            # Nor with a program that this machine starts as a client.
            of_a_client = {"PATH": "/usr/bin", "AGENT_CLIENT_AGY": "/made/up/agy", "AGENT_CLIENT_CODEX": "/made/up/codex"}
            self.assertEqual(tc.tests_own(own, of_a_client), {**given, "AGENT_CLIENT_AGY": "", "AGENT_CLIENT_CODEX": ""})
            for label, argv, env, cwd in tc.tier_runs("default", self.DOC, self.root, own=own):
                with self.subTest(run=label):
                    self.assertEqual({k: env.get(k) for k in ("ITL_UNDER_TEST", "XDG_STATE_HOME", "CODEX_HOME")},
                                     {"ITL_UNDER_TEST": "1", "XDG_STATE_HOME": os.path.join(own, "state"),
                                      "CODEX_HOME": os.path.join(own, "codex")})
                    self.assertEqual(env["PATH"].split(os.pathsep)[0], str(tc.GUARDS))
            real = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state")
            self.assertNotEqual(Path(given["XDG_STATE_HOME"]), real)

    @cost("tool")
    def test_no_live_client_is_reached_and_a_tests_own_stand_in_is(self):
        marks, clients = self.root / "marks", ("agy", "claude", "codex")
        behind = self.root / "bin"      # in place of the real clients: each leaves a mark
        behind.mkdir()
        for client in clients:
            (behind / client).write_text(f"#!/bin/sh\necho {client} >> {marks}\n")
            (behind / client).chmod(0o755)
        standin = self.root / "standin"
        standin.write_text("#!/bin/sh\necho stand-in\n")
        standin.chmod(0o755)
        inherited = {"AGENT_CLIENT_AGY": str(behind / "agy"), "AGENT_CLIENT_CODEX": str(behind / "codex"), "PRIVATE": "a secret"}
        for path in ({"PATH": str(behind)}, {}, {"PATH": ""}):
            env = {**inherited, **path}
            env.update(tc.tests_own(self.root / "own", env))
            for client in clients:
                with self.subTest(client=client, path=path):
                    name = f"AGENT_CLIENT_{client.upper()}"      # as factory/clients starts them
                    said = subprocess.run([env.get(name) or client, "-p", "a made-up prompt"], env=env, capture_output=True, text=True)
                    self.assertEqual((said.returncode, said.stdout), (97, ""))
                    self.assertIn(f"{client}: a test reached this machine's real {client} client", said.stderr)
                    for private in ("prompt", "secret", str(behind)):
                        self.assertNotIn(private, said.stderr)
                    if client != "claude":
                        named = next(word.split("=", 1)[1] for word in said.stderr.split() if word.startswith(name + "="))
                        self.assertTrue(os.access(tc.ROOT / named, os.X_OK), named)
                        own = {**env, name: str(standin)}
                        self.assertEqual(subprocess.run([own.get(name) or client], env=own, capture_output=True, text=True).stdout, "stand-in\n")
        self.assertFalse(marks.exists())
        self.assertEqual(len({(tc.GUARDS / client).read_bytes() for client in clients}), 1)

    def test_measuring_keeps_the_tests_off_live_clients_too(self):
        class Started(Exception):
            pass
        starts = {"measure": (tc, "_run", lambda: tc.measure(self.root / "out", 1, "a test")),
                  "watch": (tc.os, "posix_spawnp", lambda: tc.watch(["true"])),
                  "python": (tc, "_run_python_file", lambda: tc.run_python_file("test_x.py", None))}
        guarded = f"{tc.GUARDS}{os.pathsep}/usr/bin"
        for path in ("/usr/bin", guarded):      # `measure` starts the other two, whose tests see the guards once
            for name, (where, start, call) in starts.items():
                seen = {}

                def started(*args, **_):
                    seen.update(next((a for a in args if isinstance(a, dict)), os.environ))
                    raise Started
                with self.subTest(name, path=path), \
                     mock.patch.dict(os.environ, {"AGENT_CLIENT_AGY": "/made/up/agy", "ITL_EVENT_CLI": "/made/up/itl", "PATH": path}), \
                     mock.patch.object(tc.subprocess, "run", return_value=mock.Mock(stdout="")), \
                     mock.patch.object(where, start, side_effect=started), self.assertRaises(Started):
                    call()
                self.assertEqual((seen["AGENT_CLIENT_AGY"], seen["PATH"], seen.get("ITL_EVENT_CLI") or ""), ("", guarded, ""), name)
        # The wrapper itself starts the guard for a client's name, and any other program as it was given.
        for given, program in (("agy", tc.GUARDS / "agy"), (sys.executable, sys.executable), ("no-such-program", "no-such-program")):
            with mock.patch.dict(os.environ, PATH="/usr/bin"), mock.patch.object(tc.os, "posix_spawnp", side_effect=Started) as start, \
                 self.assertRaises(Started):
                tc.watch([given, "-p"])
            self.assertEqual(start.call_args.args[:2], (str(program), [given, "-p"]))

    @cost("tool")
    def test_a_run_gives_its_tests_a_folder_of_its_own_that_goes_with_it(self):
        seen = self.root / "seen.json"
        (self.root / "tools/test_y.py").write_text(
            "import json, os, unittest\nclass Y(unittest.TestCase):\n    def test_tool(self):\n"
            "        own = os.path.dirname(os.environ['XDG_STATE_HOME'])\n"
            "        self.assertTrue(os.path.isdir(own), own)\n"
            f"        json.dump({{k: os.environ.get(k) for k in ('ITL_UNDER_TEST', 'XDG_STATE_HOME', 'CODEX_HOME', 'PATH')}}, open({str(seen)!r}, 'w'))\n")
        inventory = self.root / "costs.json"
        inventory.write_text(json.dumps({"python": [r for r in self.DOC["python"] if r["file"] == "tools/test_y.py"]}))
        out = subprocess.run([sys.executable, "-c", "import sys; from build.checks import test_costs as tc; sys.exit(tc.run_tier("
                              f"'default', {str(inventory)!r}, __import__('pathlib').Path({str(self.root)!r}), only='python', retry=False))"],
                             cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        env = json.loads(seen.read_text())
        own = os.path.dirname(env["XDG_STATE_HOME"])
        self.assertTrue(os.path.basename(own).startswith("itl-tests-own-"), own)
        self.assertEqual((env["ITL_UNDER_TEST"], env["XDG_STATE_HOME"], env["CODEX_HOME"]), ("1", os.path.join(own, "state"), os.path.join(own, "codex")))
        self.assertEqual(env["PATH"].split(os.pathsep)[0], str(tc.GUARDS))
        self.assertFalse(os.path.exists(own), "the folder went with the run: no journal or lock is left for the next one")

    def test_the_proof_tier_runs_the_ignored_rust_tests_in_release_and_only_the_python_proof_tests(self):
        runs = tc.tier_runs("proof", self.DOC, self.root, tests=["heap"], test_threads=4)
        self.assertEqual(runs[0][1], ["cargo", "test", "--manifest-path", "lib/Cargo.toml", "--release",
                                      "--test", "heap", "--", "--ignored", "--test-threads", "4"])
        self.assertEqual([r[0] for r in runs[1:]], ["tools/targets/test_x.py"])
        self.assertEqual(runs[1][1][-2:], ["-k", "X.test_proof"])
        self.assertEqual(runs[1][2]["TEST_COST"], "proof")

    def test_the_timing_tier_runs_only_timing_tests_and_is_excluded_from_default_and_proof(self):
        from build.checks import cost_tier
        for value in (None, "", "unit", "tool", "proof"):
            self.assertFalse(cost_tier.included("timing", value), value)
        self.assertTrue(cost_tier.included("timing", "timing"))
        self.assertFalse(cost_tier.included("proof", "timing"))
        doc = {"python": [*self.DOC["python"], {"file": "tools/test_y.py", "name": "Y.test_timed", "tier": "timing"}]}
        runs = tc.tier_runs("timing", doc, self.root, test_threads=2)
        self.assertEqual(runs[0][1], ["cargo", "test", "--manifest-path", "lib/Cargo.toml", "--profile", "test-fast",
                                      "--", "--ignored", "--test-threads", "2"])
        self.assertEqual([r[0] for r in runs[1:]], ["tools/test_y.py"])
        self.assertEqual(runs[1][1][-2:], ["-k", "Y.test_timed"])
        self.assertEqual(runs[1][2]["TEST_COST"], "timing")
        self.assertEqual([r[0] for r in tc.tier_runs("proof", doc, self.root)[1:]], ["tools/targets/test_x.py"])

    def test_one_language_and_a_misspelt_tier(self):
        self.assertEqual([r[0] for r in tc.tier_runs("unit", self.DOC, self.root, only="rust")], ["cargo test"])
        self.assertNotIn("cargo test", [r[0] for r in tc.tier_runs("unit", self.DOC, self.root, only="python")])
        with self.assertRaises(ValueError):
            tc.tier_runs("tool", self.DOC, self.root)

    # guards: esc-5ce7032f96734fb294087d127c5a13be
    def test_every_start_forgets_the_repository_that_started_it(self):
        kept = {"GIT_AUTHOR_NAME": "Made Up", "GIT_CONFIG_COUNT": "0", "GIT_CONFIG_PARAMETERS": "", "GIT_CONFIG_GLOBAL": "/made/up"}
        # Both calls stop at their arguments. By then the names have to be gone.
        for start in (lambda: tc.run_tier("default", no_slow_exceptions=True), lambda: tc.main(["no-such-command"])):
            with mock.patch.dict(os.environ, {**dict.fromkeys(tc.ELSEWHERE, "/made/up"), **kept}), \
                 contextlib.redirect_stderr(io.StringIO()), contextlib.suppress(SystemExit):
                try:
                    start()
                finally:
                    self.assertEqual([name for name in tc.ELSEWHERE if name in os.environ], [])
                    self.assertEqual({name: os.environ.get(name) for name in kept}, kept)

    # guards: esc-5ce7032f96734fb294087d127c5a13be esc-7fe91d88000a4a83be3f4e7de98c3baf
    @cost("tool")
    def test_git_in_a_test_stays_out_of_the_repository_that_started_the_run(self):
        clean = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
        decoy = self.root / "decoy"
        subprocess.run(["git", "init", "-q", str(decoy)], env=clean, check=True)
        before = {path: path.read_bytes() for path in decoy.rglob("*") if path.is_file()}
        self.assertIn(decoy / ".git/config", before)
        # Settings and the author are no way to another repository, so they still reach a test.
        env = {**clean, "GIT_DIR": str(decoy / ".git"), "GIT_COMMON_DIR": str(decoy / ".git"), "GIT_INDEX_FILE": str(decoy / ".git/index"),
               "GIT_CONFIG": str(decoy / ".git/config"),
               "GIT_AUTHOR_NAME": "Made Up", "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "made.up", "GIT_CONFIG_VALUE_0": "kept"}
        rows = self.DOC["python"]
        for row in rows:
            own = self.root / (row["name"] + "-own")
            (self.root / row["file"]).write_text(
                "import os, subprocess, unittest\nclass {}(unittest.TestCase):\n    def {}(self):\n".format(*row["name"].split("."))
                + f"        git = lambda *a: subprocess.run(['git', *a], cwd={str(own)!r}, check=True, capture_output=True, text=True).stdout.strip()\n"
                f"        os.makedirs({str(own)!r}, exist_ok=True)\n        git('init', '-q')\n        git('config', 'a.test', 'wrote')\n"
                "        self.assertEqual((git('config', 'made.up'), os.environ['GIT_AUTHOR_NAME']), ('kept', 'Made Up'))\n"
                f"        self.assertEqual(git('rev-parse', '--absolute-git-dir'), {str(own.resolve() / '.git')!r})\n")
        inventory = self.root / "costs.json"
        inventory.write_text(json.dumps({"python": rows}))
        whole = ("import pathlib, sys; from build.checks import test_costs as tc; sys.exit(tc.run_tier("
                 f"'default', {str(inventory)!r}, pathlib.Path({str(self.root)!r}), only='python', retry=False, python_jobs=2))")
        for name, argv in {"a run": ["-c", whole], "one file, measured": [
                "build/checks/test_costs.py", "python", str(self.root / rows[0]["file"]), "--out", str(self.root / "out.jsonl")]}.items():
            with self.subTest(name):
                out = subprocess.run([sys.executable, *argv], cwd=tc.ROOT, env=env, capture_output=True, text=True)
                self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
                self.assertEqual({path: path.read_bytes() for path in decoy.rglob("*") if path.is_file()}, before)

    @cost("tool")
    def test_running_a_tier_reports_each_python_file_and_fails_if_one_does(self):
        cases = "import os, unittest\nclass {c}(unittest.TestCase):\n    def test_{t}(self):\n        {body}\n"
        (self.root / "tools/targets/test_x.py").write_text(
            cases.format(c="X", t="unit", body="self.assertEqual(os.environ['TEST_COST'], 'unit')"))
        (self.root / "tools/test_y.py").write_text(cases.format(c="Y", t="tool", body="self.fail('made up')"))
        inventory = self.root / "costs.json"
        inventory.write_text(json.dumps(self.DOC))
        out = subprocess.run([sys.executable, "-c", "import sys; from build.checks import test_costs as tc; sys.exit(tc.run_tier("
                              f"'unit', {str(inventory)!r}, __import__('pathlib').Path({str(self.root)!r}), "
                              "'python'))"], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
        lines = [line for line in out.stdout.splitlines() if not line.startswith("ITL test ")]
        self.assertTrue(lines[0].startswith("ok   tools/targets/test_x.py: Ran 1 test in"), lines)
        self.assertTrue(lines[0].endswith(", OK"), lines)
        self.assertTrue(lines[1].startswith("FAIL tools/test_y.py: retry did not clear"), lines)
        self.assertIn("AssertionError: made up", out.stdout)
        self.assertEqual(lines[-1], "unit tier: 1 of 2 passed; failed: tools/test_y.py")


    def run_both(self, cargo_body, *flags):
        """run_tier over a stand-in cargo on PATH (cargo_body is its Python) and the two files the test writes."""
        bin = self.root / "bin"
        bin.mkdir(exist_ok=True)
        (bin / "cargo").write_text("#!" + sys.executable + "\nimport os, sys, time\n" + cargo_body)
        (bin / "cargo").chmod(0o755)
        inventory = self.root / "costs.json"
        inventory.write_text(json.dumps(self.DOC))
        env = {**os.environ, "PATH": f"{bin}:{os.environ['PATH']}", "MARKS": str(self.root)}
        only = dict(flags).get("only", "None")
        call = (f"'unit', {str(inventory)!r}, __import__('pathlib').Path({str(self.root)!r}), {only}"
                + "".join(f", {f}={v}" for f, v in flags if f != "only"))
        return subprocess.run([sys.executable, "-c", f"import sys; from build.checks import test_costs as tc; sys.exit(tc.run_tier({call}))"],
                              cwd=ROOT, capture_output=True, text=True, env=env)

    @cost("tool")
    def test_cargo_runs_beside_the_python_files_and_what_passes_on_a_second_run_is_flaky(self):
        body = "import os, unittest\nclass {c}(unittest.TestCase):\n    def test_{t}(self):\n        {b}\n"
        flaky = ("import pathlib, time; m = pathlib.Path(os.environ['MARKS']) / 'x-ran'; first = not m.exists(); "
                 "m.write_text(''); time.sleep(0.5); self.assertFalse(first, 'made-up flake')")
        (self.root / "tools/targets/test_x.py").write_text(body.format(c="X", t="unit", b=flaky))
        leaves = "import tempfile; open(os.path.join(os.environ['MARKS'], 'left-%s'), 'w').write(tempfile.mkdtemp())"
        (self.root / "tools/test_y.py").write_text(body.format(c="Y", t="tool", b=leaves % "python"))
        # The direct executable is the same binary on both attempts.
        test_bin=self.root/"bin-tests"
        test_bin.write_text("#!"+sys.executable+"\nimport os,sys,time\n"
                            "if '--list' in sys.argv: print('a::b: test\\n1 test, 0 benchmarks'); sys.exit(0)\n"
                            "m=os.path.join(os.environ['MARKS'],'cargo-ran')\nfirst=not os.path.exists(m)\n"
                            "open(m,'a').write(str(time.time())+'\\n')\n"
                            + leaves % "rust" + "\n"
                            "print('test a::b ... '+('FAILED' if first else 'ok'))\n"
                            "print('test result: '+('FAILED. 0 passed; 1 failed' if first else 'ok. 1 passed; 0 failed')+'; 0 ignored')\n"
                            "sys.exit(101 if first else 0)\n")
        test_bin.chmod(0o755)
        artifact={"reason":"compiler-artifact","executable":str(test_bin),"profile":{"test":True},
                  "target":{"src_path":str(self.root/"lib/tests/a.rs")}}
        cargo = f"if '--no-run' in sys.argv: print({json.dumps(artifact)!r})\nelse: print('test result: ok. 0 passed; 0 failed; 0 ignored')\n"
        out = self.run_both(cargo)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn("FLAKY tools/targets/test_x.py", out.stdout)
        self.assertIn("FLAKY cargo test: a::b", out.stdout)
        self.assertEqual(out.stdout.splitlines()[-1], "unit tier: 3 of 3 passed; flaky: tools/targets/test_x.py, cargo test")
        for language in ("python", "rust"):  # a folder that a test leaves behind goes with the run (VF-036)
            left = Path((self.root / f"left-{language}").read_text())
            self.assertTrue(left.parent.parent.name.startswith("itl-tests-own-"), left)
            self.assertFalse(left.exists())
        started = float((self.root / "cargo-ran").read_text().split()[0])
        self.assertLess(started, (self.root / "x-ran").stat().st_mtime, "cargo started before the first Python file ended")
        (self.root / "cargo-ran").unlink()
        (self.root / "x-ran").unlink()
        out = self.run_both(cargo, ("retry", "False"), ("serial", "True"))
        self.assertEqual(out.returncode, 1)
        self.assertEqual(out.stdout.splitlines()[-1], "unit tier: 1 of 3 passed; failed: cargo test, tools/targets/test_x.py")


    @cost("tool")
    def test_rust_test_binaries_run_several_at_a_time_the_longest_first_and_a_failing_one_is_shown_whole(self):
        # A stand-in cargo: --no-run names three binaries as cargo's JSON does, --doc runs the doctests, and each
        # binary is a script that notes when it started and ended.
        binary = ("#!" + sys.executable + "\nimport os, sys, time\nname = os.path.basename(sys.argv[0])\n"
                  "if '--list' in sys.argv: print('t::of_'+name+': test\\n1 test, 0 benchmarks'); sys.exit(0)\n"
                  "if '--exact' in sys.argv: open(os.path.join(os.environ['MARKS'],'again'),'w').write(' '.join(sys.argv[1:]))\n"
                  "else: open(os.path.join(os.environ['MARKS'], name + '.began'), 'w').write(str(time.time()))\n"
                  "time.sleep(0.6)\nif '--exact' not in sys.argv: open(os.path.join(os.environ['MARKS'], name + '.cwd'), 'w').write(os.getcwd() + ' ' + ' '.join(sys.argv[1:]))\n"
                  "bad = name == 'slow' and not os.path.exists(os.path.join(os.environ['MARKS'], 'again'))\n"
                  "print('test t::of_' + name + ' ... ' + ('FAILED' if bad else 'ok'))\n"
                  "print('test result: ' + ('FAILED. 0 passed; 1 failed' if bad else 'ok. 1 passed; 0 failed') + '; 0 ignored; 0 measured; 0 filtered out; finished in 0.60s')\n"
                  "sys.exit(101 if bad else 0)\n")
        (self.root / "lib/tests").mkdir(parents=True)
        deps = self.root / "target/debug/deps"  # where cargo puts them: the target directory is two folders up
        deps.mkdir(parents=True)
        for name in ("quick", "slow", "other"):
            (deps / name).write_text(binary)
            (deps / name).chmod(0o755)
        cargo = ("import json\nroot = os.environ['MARKS']\n"
                 "if '--no-run' in sys.argv:\n"
                 "    print('   Compiling made-up', file=sys.stderr)\n"
                 "    for name in ('quick', 'slow', 'other'):\n"
                 "        print(json.dumps({'reason': 'compiler-artifact', 'profile': {'test': True}, 'executable': os.path.join(root, 'target', 'debug', 'deps', name),\n"
                 "                          'manifest_path': os.path.join(root, 'lib', 'Cargo.toml'),\n"
                 "                          'target': {'src_path': os.path.join(root, 'lib', 'tests', name + '.rs')}}))\n"
                 "    print(json.dumps({'reason': 'compiler-artifact', 'profile': {'test': False}, 'executable': os.path.join(root, 'main'), 'target': {'src_path': 'x'}}))\n"
                 "elif '--doc' in sys.argv:\n    print('test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s')\n"
                 "else:\n    open(os.path.join(root, 'again'), 'w').write(' '.join(sys.argv[1:]))\n"
                 "    print('test t::of_slow ... ok')\n")
        doc = dict(self.DOC, rust=[{"file": "lib/tests/slow.rs", "name": "t::of_slow", "cost": {"seconds": 9}},
                                   {"file": "lib/tests/other.rs", "name": "t::of_other", "cost": {"seconds": 2}}])
        self.DOC, kept_doc = doc, self.DOC
        try:
            for name in ("test_x.py", "test_y.py"):
                where = self.root / ("tools/targets" if name == "test_x.py" else "tools") / name
                where.write_text("import unittest\nclass T(unittest.TestCase):\n    def test_it(self):\n        pass\n")
            out = self.run_both(cargo, ("rust_jobs", "2"), ("test_threads", "3"))
        finally:
            self.DOC = kept_doc
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        began = {n: float((self.root / f"{n}.began").read_text()) for n in ("quick", "slow", "other")}
        self.assertLess(began["slow"], began["quick"], "the longest by the inventory starts first")
        self.assertLess(began["other"] - began["slow"], 0.5, "two at a time: the second starts while the first runs")
        self.assertGreater(began["quick"] - began["slow"], 0.5, "and the third waits for a place")
        self.assertEqual((self.root / "slow.cwd").read_text(), f"{self.root / 'lib'} --test-threads 3",
                         "a binary runs in its package's folder with the arguments after --, as under cargo")
        self.assertIn("     Running lib/tests/slow.rs (", out.stdout)
        self.assertIn("test t::of_slow ... FAILED", out.stdout, "a failing binary's output is shown whole")
        self.assertIn("error: test failed, to rerun pass `--test slow`", out.stdout)
        self.assertNotIn("test t::of_quick ... ok", out.stdout, "a passing binary is its result line alone")
        self.assertRegex(out.stdout, r"test result: ok\. 1 passed; .* \[\d+s with the others\]")
        self.assertIn("cargo test: 4 test binaries, 2 at a time", out.stdout)
        self.assertIn("--exact t::of_slow", (self.root / "again").read_text(), "what failed is retried by exact name in the same executable")
        self.assertIn("FLAKY cargo test: t::of_slow", out.stdout)
        self.assertEqual(out.stdout.splitlines()[-1], "unit tier: 3 of 3 passed; flaky: cargo test")
        # What each took is kept where the binaries are, and orders the next run, whatever the inventory says.
        kept = self.root / "target" / tc.BINARY_SECONDS
        self.assertEqual(sorted(json.loads(kept.read_text())), ["lib/tests/other.rs", "lib/tests/quick.rs", "lib/tests/slow.rs"])
        kept.write_text(json.dumps({"lib/tests/quick.rs": 99, "lib/tests/slow.rs": 1, "lib/tests/other.rs": 2}))
        self.DOC = doc
        try:
            out = self.run_both(cargo, ("rust_jobs", "2"))
        finally:
            self.DOC = kept_doc
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        began = {n: float((self.root / f"{n}.began").read_text()) for n in ("quick", "slow", "other")}
        self.assertEqual(max(began, key=began.get), "slow", "the shortest by the last run starts last")

    def test_binaries_at_a_time_are_half_the_cpus_at_most_four_and_one_per_gigabyte_and_a_half_of_a_jobs_memory(self):
        self.assertEqual(tc._rust_jobs({}, cpus=30), 4)
        self.assertEqual(tc._rust_jobs({}, cpus=2), 1)
        self.assertEqual(tc._rust_jobs({"VERIFY_CPUS": "6"}), 3)
        self.assertEqual(tc._rust_jobs({"VERIFY_CPUS": "6", "VERIFY_MEMORY_LIMIT_MB": "4096"}), 2)
        self.assertEqual(tc._rust_jobs({"VERIFY_CPUS": "6", "VERIFY_MEMORY_LIMIT_MB": "1024"}), 1)

    @cost("tool")
    def test_python_files_run_several_at_a_time_and_a_failed_ones_second_run_is_alone_after_the_others(self):
        body = ("import os, pathlib, time, unittest\nclass T(unittest.TestCase):\n    def test_it(self):\n"
                "        marks = pathlib.Path(os.environ['MARKS'])\n"
                "        runs = len(list(marks.glob('{n}.began*')))\n"
                "        (marks / ('{n}.began' + str(runs))).write_text(str(time.time()))\n"
                "        time.sleep(0.6)\n"
                "        (marks / ('{n}.ended' + str(runs))).write_text(str(time.time()))\n"
                "        {more}\n")
        (self.root / "tools/targets/test_x.py").write_text(body.format(n="x", more="self.assertTrue(runs, 'made-up clash')"))
        (self.root / "tools/test_y.py").write_text(body.format(n="y", more="pass"))
        out = self.run_both("print('test result: ok.')\n", ("python_jobs", "2"), ("only", "'python'"))
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        at = {p.name: float(p.read_text()) for p in self.root.glob("*.*[0-9]")}
        self.assertLess(at["y.began0"], at["x.ended0"], "two at a time: the second starts while the first runs")
        self.assertLess(at["x.began0"], at["y.ended0"])
        self.assertGreater(at["x.began1"], at["y.ended0"], "the second run of the one that failed waits for the others")
        self.assertIn("FLAKY tools/targets/test_x.py", out.stdout)
        self.assertEqual(out.stdout.splitlines()[-1], "unit tier: 2 of 2 passed; flaky: tools/targets/test_x.py")

    @cost("tool")
    def test_a_build_that_fails_is_cargos_own_words_and_a_failure(self):
        cargo = ("import json\nprint(json.dumps({'reason': 'compiler-message', 'message': {'rendered': 'error[E0425]: made up'}}))\n"
                 "print('error: could not compile', file=sys.stderr)\nsys.exit(101)\n")
        for name in ("tools/targets/test_x.py", "tools/test_y.py"):
            (self.root / name).write_text("import unittest\nclass T(unittest.TestCase):\n    def test_it(self):\n        pass\n")
        out = self.run_both(cargo, ("rust_jobs", "2"))
        self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
        self.assertIn("error[E0425]: made up", out.stdout)
        self.assertIn("error: could not compile", out.stdout)
        self.assertEqual(out.stdout.splitlines()[-1], "unit tier: 2 of 3 passed; failed: cargo test")


class Changed(unittest.TestCase):
    """run --changed: the tests a change asks for, chosen statically from the files alone."""

    def test_pairs_contract_and_producer_are_checked_as_one(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        files = {"factory/operational/test_pairs_" + part + ".py" for part in ("wire", "read", "store", "board")}
        files.add("factory/test_pairs_provider.py")
        briefing = {"factory/test_pairs_briefing.py"}
        doc = {"python": [{"file": f} for f in files | briefing]}
        for f in files | briefing:
            (root / f).parent.mkdir(parents=True, exist_ok=True)
            (root / f).touch()
        for path in ("contracts/pairs_board_v2/new", "contracts/pairs_board_v2/README.md", "contracts/pairs_board_v2.sha256",
                     "commands/store.py", "services/pairs_provider.py", "operational/pairs_read.py", "rules/pairs.py"):
            self.assertEqual(set(tc.changed_selection(root, doc, ["factory/" + path])[1]), files, path)
        for suffix in ("/examples/new.json", "/README.md", "/SHA256SUMS", ".sha256"):
            path = "factory/contracts/pairs_briefing_v1" + suffix
            self.assertEqual(set(tc.changed_selection(root, doc, [path])[1]), briefing, path)
        self.assertFalse(tc.changed_selection(root, doc, ["factory/contracts/pairs_board_v1/check.py"])[1])

        # Keep both readers on the roster. Only the provider follows individual
        # calls to example(), even after deletion or a change of reference.
        provider = "factory/test_pair_briefing_provider.py"
        doc["python"].append({"file": provider})
        folder = "factory/contracts/pairs_briefing_v1/examples/"
        name = "01-briefing" + ".json"
        sample = root / folder / name
        sample.parent.mkdir(parents=True)
        sample.write_bytes(b"{}")
        (root / provider).write_text('label = "other"\nreply = example("01-briefing")\n')

        def chosen(path):
            return set(tc.changed_selection(root, doc, [path])[1])

        self.assertEqual(chosen(folder + name), briefing | {provider})
        self.assertEqual(chosen(folder + "other.json"), briefing)
        self.assertNotIn(provider, chosen("other/" + name))
        sample.unlink()
        self.assertEqual(chosen(folder + name), briefing | {provider})
        (root / provider).write_text('reply = example("other")\n')
        self.assertEqual(chosen(folder + name), briefing)
        self.assertEqual(chosen(folder + "other.json"), briefing | {provider})

    def test_engine_members_have_their_own_cargo_run_and_required_targets(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for path in ("engine/Cargo.toml", "engine/src/lib.rs", "engine/tests/event_engine.rs",
                     "engine/cli/Cargo.toml", "engine/cli/src/main.rs", "engine/cli/tests/commands.rs",
                     "engine/target/Cargo.toml", "engine/target/tests/ignore.rs", "lib/tests/a.rs"):
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).touch()

        def manifests(changed=None, tests=()):
            runs = tc.selected_runs("default", {"python": []}, root, "rust", tests, None, changed)
            return {args[3]: args[4:] for _, args, _, _ in runs}

        engine = {"engine/Cargo.toml": ["--workspace", "--locked"]}
        self.assertEqual(manifests(["engine/cli/src/main.rs"]), engine)
        self.assertEqual(manifests(["engine/README.md"]), {})
        self.assertEqual(manifests(["lib/tests/a.rs", "engine/Cargo.lock"]),
                         {**engine, "lib/Cargo.toml": ["--profile", "test-fast", "--test", "a"]})
        self.assertEqual(manifests(tests=["commands"]), {"engine/Cargo.toml": ["--workspace", "--locked", "--test", "commands"]})
        self.assertEqual(set(manifests()), {"lib/Cargo.toml", "engine/Cargo.toml"})
        missing = tc.rust_test_run.missing_targets(root, [("engine/src/lib.rs",)], set(), engine=True)
        self.assertEqual(missing, {"engine/tests/event_engine.rs", "engine/cli/src/main.rs", "engine/cli/tests/commands.rs"})
        (root / "lib/tests/commands.rs").touch()
        self.assertEqual(set(manifests(tests=["commands"])), {"lib/Cargo.toml", "engine/Cargo.toml"})
        self.assertEqual(set(manifests(["lib/tests/commands.rs"])), {"lib/Cargo.toml"})

    def test_a_test_is_chosen_by_changing_by_importing_what_changed_or_by_naming_it_in_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = {
                "tools/helper.py": "def f():\n    return 1\n",
                "tools/test_imports.py": "import helper\n",
                "tools/test_reads.py": '"""It reads schema/thing.schema.json, says the docstring."""\nPATH = "data/thing.json"\n',
                "tools/test_docstring_only.py": '"""See schema/thing.schema.json and pages/guide.md."""\n',
                "tools/test_other.py": "x = 1\n",
                "tools/test_edited.py": "y = 2\n",
                "tools/cost_tier.py": 'INVENTORY = "lib/tests/costs.json"\n',
                "tools/test_with_costs.py": "import cost_tier\n",
            }
            (root/"lib/tests").mkdir(parents=True,exist_ok=True)
            (root/"lib/tests/pairing.rs").touch()
            for rel, text in files.items():
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                (root / rel).write_text(text)
            doc = {"python": [{"file": rel, "name": "T.test", "tier": "unit"} for rel in files if "/test_" in rel]}
            rust, chosen = tc.changed_selection(root, doc, ["tools/helper.py", "data/thing.json", "tools/test_edited.py",
                                                            "schema/thing.schema.json", "lib/tests/costs.json"])
            self.assertEqual(chosen, {"tools/test_edited.py": "it changed", "tools/test_imports.py": "it imports tools/helper.py",
                                      "tools/test_reads.py": "it names data/thing.json"})
            self.assertIsNone(rust, "the inventory chooses nothing: a new row is no reason to run cargo test")
            from unittest.mock import patch
            with patch.object(tc, "_python_modules", side_effect=AssertionError("empty selection walked the checkout")):
                for changed in ([], ["lib/tests/costs.json"]):
                    self.assertEqual(tc.changed_selection(root, doc, changed), (None, {}))
            self.assertEqual(tc.changed_selection(root, doc, ["lib/src/thing.rs", "lib/tests/costs.json"])[0], [])
            self.assertEqual(tc.changed_selection(root, doc, ["lib/tests/pairing.rs"])[0], ["pairing"])
            self.assertEqual(tc.changed_selection(root, doc, ["lib/tools/test_costs.py", "lib/tests/pairing.rs"])[0], ["pairing", "tiers"])
            self.assertEqual(tc.changed_selection(root, doc, ["lib/tools/cost_tier.py", "lib/src/thing.rs"])[0], [])
            self.assertIsNone(tc.changed_selection(root, doc, ["lib/README.md", "tools/helper.py"])[0])

    @cost("tool")
    def test_a_merge_counts_what_either_side_brought_in_not_only_its_conflict_resolution(self):
        # 2026-11-24: after merging the brief queue, --changed saw only the merge's resolution of findings.md and
        # chose none of the tests of the code the merge brought in.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            env = {**os.environ, "JJ_USER": "Made Up", "JJ_EMAIL": "made@up.invalid", "JJ_CONFIG": os.devnull}
            jj = lambda *args: subprocess.run(["jj", "--quiet", *args], cwd=root, env=env, check=True,
                                              capture_output=True, text=True).stdout
            root.mkdir()
            jj("git", "init")
            (root / "notes.md").write_text("base\n")
            jj("commit", "-m", "base")
            base = jj("log", "--no-graph", "-r", "@-", "-T", "change_id").strip()
            (root / "line.py").write_text("x = 1\n")
            (root / "notes.md").write_text("base\nline\n")
            jj("commit", "-m", "the line")
            line = jj("log", "--no-graph", "-r", "@-", "-T", "change_id").strip()
            jj("new", base)
            (root / "side.py").write_text("y = 2\n")
            (root / "notes.md").write_text("base\nside\n")
            jj("commit", "-m", "the side")
            side = jj("log", "--no-graph", "-r", "@-", "-T", "change_id").strip()
            jj("new", line, side)
            (root / "notes.md").write_text("base\nline\nside\n")  # the conflict, resolved
            old = os.environ.copy()
            os.environ.update(env)
            try:
                self.assertEqual(tc.changed_paths(root), ["line.py", "notes.md", "side.py"])
                self.assertEqual(tc.changed_paths(root, since=line), ["notes.md", "side.py"])  # --from is unchanged
                jj("new")
                (root / "edit.py").write_text("z = 3\n")
                self.assertEqual(tc.changed_paths(root), ["edit.py"])  # an ordinary @ is unchanged
                (root / "test_line.py").write_text("import line\n")
                jj("commit", "-m", "a reader of the old name")
                (root / "line.py").rename(root / "moved.py")
                for changed in (tc.changed_paths(root), tc.changed_paths(root, since="@-")):
                    self.assertEqual(changed, ["line.py", "moved.py"])
                    self.assertIn("test_line.py", tc.changed_selection(root, {"python": [{"file": "test_line.py"}]}, changed)[1])
            finally:
                os.environ.clear()
                os.environ.update(old)

    def test_a_failed_jj_log_ends_the_run_and_never_reads_as_nothing_changed(self):
        # Until 2026-12-24 a failed `jj log` counted as "no parents". It is also what records the files on disk, so the
        # run missed new edits, said "nothing to run for what changed" and ended with 0. In a merge it missed all that
        # the merge brought in.
        said = lambda out: subprocess.CompletedProcess([], 0, out, "")
        failed = subprocess.CompletedProcess([], 1, "", "Error: the lock was not given\n")
        parents, an_edit = said("a" * 40 + "\n" + "b" * 40 + "\n"), "edit.py\0edit.py\0"
        for name, logs, seen in (("an ordinary change", [failed], ""),
                                 ("a merge, of which jj diff shows the resolution alone", [failed, parents], "notes.md\0notes.md\0"),
                                 ("the second log, which names the parents to compare with", [parents, failed], an_edit)):
            answers = iter(logs)
            run = lambda argv, **kw: next(answers) if "log" in argv else said(seen)
            with self.subTest(name), mock.patch.object(tc.subprocess, "run", run), \
                    mock.patch.object(tc, "join_kill_order"), mock.patch.object(tc, "run_tier", return_value=0) as tier:
                with self.assertRaisesRegex(SystemExit, "jj log: Error: the lock was not given"):
                    tc.main(["run", "--changed", "--dry-run"])
                tier.assert_not_called()


class ListedRustTests(unittest.TestCase):
    """A tier's run names its Rust tests from the inventory. One that is gone must fail the run, not shorten it."""

    def run_with(self, listed, engine=False):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            root = Path(tmp)
            (root / "lib/tests").mkdir(parents=True)
            (root / "lib/Cargo.toml").write_text("[package]\nname = 'a'\nversion = '0.0.0'\n")
            (root / "lib/tests/a.rs").write_text("")
            built = json.dumps({"reason": "compiler-artifact", "executable": str(root / "x/y/z/a"), "profile": {"test": True},
                                "target": {"src_path": str(root / "lib/tests/a.rs")}, "manifest_path": str(root / "lib/Cargo.toml")})
            ran = []

            def attempt(name, argv, env, cwd, number=1, *, build=False, planned=None, case=None):
                if not build:
                    ran.append(argv)
                row = dict(exit=0, complete=True, log="log", executed=1, skipped=0, failed=0, errors=0, seconds=0.0, termination={},
                           cases=[] if build else [{"name": "slow_one", "status": "passed"}])
                return row, "slow_one: test\n\n1 test, 0 benchmarks\n" if "--list" in argv else built if build else "test result: ok."

            journal = mock.Mock(folder=root, doc={}, attempt=attempt)
            ok, _, _ = tc.rust_test_run.run(["cargo", "test", "--", "--ignored"], {}, root, 1, {}, root, journal, True, "s.json",
                                            only_cases=listed)
            return ok, len(ran)

    def test_a_listed_test_that_no_binary_has_fails_the_run(self):
        here = "lib/tests/a.rs"
        self.assertEqual(self.run_with({here: ["slow_one"], "engine/cli/tests/z.rs": ["the other workspace's"]}), (True, 1))
        self.assertEqual(self.run_with({here: ["slow_one", "its_old_name"]}), (False, 0))
        self.assertEqual(self.run_with({here: ["slow_one"], "lib/tests/gone.rs": ["it"]}), (False, 0))

    def test_two_workspaces_run_beside_each_other_within_one_number_of_binaries(self):
        both, counting = threading.Barrier(2, timeout=10), threading.Lock()
        now = most = 0

        def one(name, slots):
            nonlocal now, most
            both.wait()  # breaks unless the other workspace has started too

            def binary(_):
                nonlocal now, most
                with slots:
                    with counting:
                        now += 1
                        most = max(most, now)
                    time.sleep(0.005)
                    with counting:
                        now -= 1

            with ThreadPoolExecutor(max_workers=3) as pool:
                list(pool.map(binary, range(9)))
            return name

        self.assertEqual(tc.rust_test_run.workspaces(["lib", "engine"], one, 3, limited=False), ["lib", "engine"])
        self.assertEqual(most, 3)

    def test_a_single_job_or_a_memory_limit_takes_the_workspaces_in_turn(self):
        for jobs, limited in ((1, False), (4, True)):
            seen = []

            def one(name, _):
                seen.append(name + " begins")
                time.sleep(0.01)
                seen.append(name + " ends")

            tc.rust_test_run.workspaces(["lib", "engine"], one, jobs, limited=limited)
            self.assertEqual(seen, ["lib begins", "lib ends", "engine begins", "engine ends"])


class KillOrder(unittest.TestCase):
    """A test run comes after the verification jobs and before the agents in the kernel's kill order."""

    def test_a_test_run_raises_its_oom_score_to_500_and_never_lowers_one_already_later(self):
        with tempfile.TemporaryDirectory() as d:
            adj = Path(d) / "oom_score_adj"
            adj.write_text("0\n")
            self.assertEqual(tc.join_kill_order(path=adj), 500)
            self.assertEqual(adj.read_text().strip(), "500")
            adj.write_text("1000\n")  # a test run inside a verification job keeps the job's place, first
            self.assertEqual(tc.join_kill_order(path=adj), 1000)
            self.assertEqual(adj.read_text().strip(), "1000")
            self.assertIsNone(tc.join_kill_order(path=Path(d) / "missing"), "no /proc: the run goes on as it is")


class Watching(unittest.TestCase):
    """The process sampling, on made-up commands. Each outlives a pause of the sampler on a busy machine: with 0.2 s,
    nine runs in two days saw no process at all."""

    @cost("tool")
    def test_watch_records_a_spawned_process_and_passes_the_exit_on(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "TEST_COSTS_DIR": tmp, "NEXTEST_BINARY_ID": "demo::bin", "NEXTEST_TEST_NAME": "t"}
            code = subprocess.run([sys.executable, str(HERE / "test_costs.py"), "watch", "--", "sh", "-c",
                                   "sleep 2; exit 3"], env=env).returncode
            self.assertEqual(code, 3)
            [record] = [json.loads(p.read_text()) for p in Path(tmp).glob("*.json")]
            self.assertEqual((record["binary"], record["name"], record["exit"]), ("demo::bin", "t", 3))
            self.assertEqual(record["spawned"], {"sleep": 1})
            self.assertGreaterEqual(record["wall_s"], 2)
            self.assertGreater(record["max_rss_mb"], 0)

    @cost("tool")
    def test_watch_without_a_directory_only_runs_the_command(self):
        env = {k: v for k, v in os.environ.items() if k != "TEST_COSTS_DIR"}
        self.assertEqual(subprocess.run([sys.executable, str(HERE / "test_costs.py"), "watch", "true"],
                                        env=env).returncode, 0)

    @cost("tool")
    def test_python_file_test_by_test(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "test_demo.py"
            f.write_text(
                "import os, subprocess, unittest\n"
                "assert not any(k.startswith('ITL_EVENT_') for k in os.environ)\n"
                "assert os.environ['ITL_UNDER_TEST'] == os.environ['ITL_ORIGINALS_OFF'] == '1'\n"
                "assert not os.environ['VERIFY_MACHINE_CONFIG']\n"
                "assert 'AGENT_CLIENT_ITL_JOURNAL_WRITE' not in os.environ\n"
                "assert 'itl-tests-own-' in os.environ['XDG_STATE_HOME']\n"
                "class T(unittest.TestCase):\n"
                "    def test_spawns(self):\n"
                "        self.assertFalse(any(k.startswith('ITL_EVENT_') for k in os.environ))\n"
                "        subprocess.run(['sleep', '2'], check=True)\n"
                "    def test_fails(self):\n"
                "        self.fail('made up')\n"
                "    @unittest.skip('made up')\n"
                "    def test_skipped(self):\n"
                "        pass\n")
            out = Path(tmp) / "out.jsonl"
            env = dict(os.environ, ITL_EVENT_CLI="/unavailable", ITL_EVENT_INPUT="other-turn",
                       ITL_EVENT_START="foreign", ITL_EVENT_FUTURE="ambient", VERIFY_MACHINE_CONFIG="outer",
                       AGENT_CLIENT_ITL_JOURNAL_WRITE="/unavailable",
                       ITL_UNDER_TEST="0", ITL_ORIGINALS_OFF="0", XDG_STATE_HOME=tmp)
            code = subprocess.run([sys.executable, str(HERE / "test_costs.py"), "python", str(f), "--out", str(out)],
                                  env=env, capture_output=True).returncode
            self.assertEqual(code, 1)
            records = {r["name"]: r for r in map(json.loads, out.read_text().splitlines())}
            self.assertEqual({n: r["status"] for n, r in records.items()},
                             {"test_demo.T.test_spawns": "passed", "test_demo.T.test_fails": "failed",
                              "test_demo.T.test_skipped": "skipped"})
            spawns = records["test_demo.T.test_spawns"]
            self.assertEqual(spawns["spawned"], {"sleep": 1})
            self.assertGreaterEqual(spawns["wall_s"], 2)
            self.assertEqual(records["test_demo.T.test_fails"]["spawned"], {})


if __name__ == "__main__":
    unittest.main()
