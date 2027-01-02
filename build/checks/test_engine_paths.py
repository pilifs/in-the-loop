"""Compare test inventory, selection and saved evidence on disposable engine layouts. No build runs."""
import contextlib
import gzip
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from build.checks import test_costs as costs  # noqa: E402
from build.checks import (  # noqa: E402
    claim_strategy,
    cost_inventory as ci,
    cost_observations as observations,
    cost_view,
    cost_view_tree,
    escapes,
    guard_evidence,
    run_evidence,
    rust_test_run as runner,
)
from build.checks.cost_tier import cost  # noqa: E402

sys.path.append(str(ROOT / "llm-dlc/tools"))
from factory.base import layout  # noqa: E402
from writer_projections import test_cost_input as selected_input  # noqa: E402


class EnginePaths(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.write("lib/Cargo.toml", "")
        self.write("engine/Cargo.toml", '[package]\nname="demo"\n')
        self.write("engine/src/lib.rs", '#[test]\nfn first() {}\n')
        self.write("engine/member/Cargo.toml", '[package]\nname="reader"\n')
        self.write("engine/member/tests/read.rs", '#[test]\nfn reads() {\n    Command::new("cli");\n}\n')
        self.write("engine/target/Cargo.toml", "")
        self.write("engine/target/src/lib.rs", '#[test]\nfn ignored() {}\n')

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def move(self):
        (self.root / "core").mkdir()
        (self.root / "engine").rename(self.root / "core/engine")
        (self.root / "core/engine/target").rename(self.root / "output")
        (self.root / "engine").mkdir()
        (self.root / "output").rename(self.root / "engine/target")

    def commands(self, changed=None, tests=(), tier="default"):
        with contextlib.redirect_stdout(io.StringIO()):
            rows = costs.selected_runs(tier, {"python": []}, self.root, "rust", tests, None, changed)
        return {label: argv[3:] for label, argv, _, _ in rows}

    def test_the_selected_manifest_follows_the_tree_and_not_the_changed_spelling(self):
        self.assertEqual(tuple(p + "/" for p in layout.places("engine")), run_evidence.ENGINE_PREFIXES)
        old = self.commands(["engine/src/lib.rs"])
        self.assertEqual(old, {costs.ENGINE_RUN: ["engine/Cargo.toml", "--workspace", "--locked"]})
        self.move()
        new = {costs.ENGINE_RUN: ["core/engine/Cargo.toml", "--workspace", "--locked"]}
        for path in ("engine/src/lib.rs", "core/engine/Cargo.lock", "core/engine/member/tests/read.rs"):
            self.assertEqual(self.commands([path]), new)
        self.assertEqual(self.commands(["core/engine/readme.md", "core/engine-old/input.rs"]), {})
        self.assertEqual(self.commands(tests=["read"], tier="proof"),
                         {costs.ENGINE_RUN: [*new[costs.ENGINE_RUN], "--release", "--test", "read", "--", "--ignored"]})
        self.assertEqual(runner.missing_targets(self.root, [("core/engine/src/lib.rs",)], set(), engine=True),
                         {"core/engine/member/tests/read.rs"})

    # guards: esc-d10e7a8398374dc0b37dfe9723674a6e
    def test_the_register_command_takes_rust_tests_at_both_places(self):
        from factory.commands import tests
        for name, held in (("engine/work/src/lib.rs", True), ("core/engine/cli/tests/cli.rs", True), ("lib/tests/a.rs", True),
                           ("core/engine-old/src/lib.rs", False), ("other/engine/src/lib.rs", False), ("core/engine/readme.md", False)):
            self.assertIs(tests.can_hold_tests(name), held, name)
        file = "core/engine/member/tests/read.rs"
        with patch.object(tests, "tool", return_value=Mock(code=0, text="")) as tool:
            self.assertEqual(tests.add(file).data["files"], (file,))
            tool.assert_called_with(tests.RUNNER, "tag", file)

    # guards: esc-462a1f6ddf9243d5bd85b129f1beabe2
    @cost("tool")
    def test_native_inventory_sees_the_same_sources_in_both_layouts(self):
        # Only compile the independent standard-library source walker. The full tiers
        # integration target also depends on the JVM checker and the real inventory.
        source = (Path(__file__).resolve().parents[2] / "lib" / "tests/tiers.rs").read_text()
        start = source.index("fn sources()")
        walker = source[start:source.index("\n}", start) + 2]
        code = ('use std::path::{Path, PathBuf};\nfn lib() -> PathBuf { PathBuf::from("lib") }\n' + walker +
                '\nfn main() { for path in sources() { println!("{}", path.display()); } }')
        exe = self.root / "walk"
        subprocess.run(["rustc", "--edition=2021", "-o", exe, "-"], input=code, cwd=self.root, text=True, check=True, timeout=5)
        for moved in (False, True):
            if moved:
                self.move()
            paths = subprocess.check_output([exe], cwd=self.root, text=True, timeout=2).splitlines()
            self.assertEqual(paths, sorted(str(p.relative_to(self.root)) for _, p, _ in ci.rust_files(self.root)))
        self.write("engine/Cargo.toml", "")
        stopped = subprocess.run([exe], cwd=self.root, text=True, capture_output=True, timeout=2)
        self.assertNotEqual(stopped.returncode, 0)
        self.assertIn("two engine workspaces", stopped.stderr)

    def test_two_manifests_or_a_link_stop_before_any_cargo_call(self):
        self.move()
        old = self.write("engine/Cargo.toml", "")
        with self.assertRaisesRegex(ValueError, "two engine"):
            self.commands()
        with self.assertRaisesRegex(ValueError, "two engine"):
            ci.rust_tests(self.root)
        old.unlink()
        old.symlink_to(self.root / "core/engine/Cargo.toml")
        with self.assertRaisesRegex(ValueError, "regular engine manifest"):
            self.commands()
        old.unlink()
        (self.root / "core/engine/link").symlink_to("member")
        with self.assertRaisesRegex(ValueError, "indirect engine package"):
            self.commands()

    def test_sparse_projection_keeps_the_recorded_moved_row(self):
        self.move()
        (self.root / "core/engine/Cargo.toml").unlink()
        (self.root / "lib/Cargo.toml").unlink()
        self.write(observations.BASELINE, "").write_bytes(gzip.compress(json.dumps(dict(
            read={}, evidence=dict(rust={}, python={}), exceptions=dict(rust=[], python=[]))).encode()))
        file = "core/engine/member/tests/read.rs"
        prior = {"rust": [dict(file=file, name="reads", calls=[])]}
        kept, = costs.estimate(self.root, previous=prior)["rust"]
        self.assertEqual((kept["file"], kept["name"]), (file, "reads"))
        self.assertTrue(costs.PAIRS_INPUT.fullmatch("core/engine/python/itl_work.py"))

    # guards: esc-fb78303b465543598a132ccfee354618
    def test_the_pairs_contract_has_the_same_inputs_at_every_place(self):
        inputs = ("factory/base/pairing.py", "factory/commands/store.py", "factory/rules/pairs.py", "factory/services/pairs.py", "factory/services/pair_evidence.py",
                  "factory/services/pairs_provider.py", "factory/operational/pairs_read.py", "factory/operational/follow.py", "engine/python/itl_work.py")
        places = {old: layout.places(old) for old in inputs}
        self.assertEqual({old for old, at in places.items() if len(at) != 2}, set(), "each of them has one planned place")
        self.assertEqual([path for at in places.values() for path in at if not costs.pairs_input(path)], [])
        self.assertEqual([path for old in costs.PAIRS_TESTS for path in layout.places(old) if not costs.pairs_test(path)], [])
        self.assertEqual([path for path in ("build/libs/refusal.py", "build/commands/tests.py", "build/orchestration/pairs/dispatch_wait.py") if costs.pairs_input(path)], [])

    def test_cached_inputs_and_raw_costs_stay_with_the_actual_package(self):
        self.assertEqual([r["name"] for r in ci.rust_tests(self.root)], ["first", "reads"])
        _, old, _ = cost_view.discover(self.root, {})
        self.move()
        rows, files, counts = cost_view.discover(self.root, old)
        self.assertEqual(counts["rust"], {"parsed": 2, "reused": 0})
        self.assertEqual(rows["rust"], ci.rust_tests(self.root))
        path = "core/engine/member/tests/read.rs"
        for name in ("core/engine/Cargo.toml", "core/engine/member/Cargo.toml"):
            self.assertIn(name, files["rust", path]["inputs"])
        self.write("core/engine/Cargo.toml", '[package]\nname="renamed"\n')
        self.assertEqual(cost_view.discover(self.root, files)[2]["rust"]["parsed"], 2)
        text = (self.root / path).read_text()
        tagged, count = ci.tier_calls(text, path, {"reads": {"tier": "tool"}})
        self.assertEqual(count, 1)
        self.assertIn(ci.ENGINE_GUARD, tagged)
        self.assertEqual(ci.tier_calls(tagged, path, {}), (text, 1))
        self.write("watch/run.json", json.dumps(dict(binary="reader::read", name="reads", wall_s=0.1, exit=0)))
        observations.collect_raw(self.root, self.root, "sample", "a" * 40, "fixture", ci)
        (record, _), = observations.events(self.root)
        self.assertEqual(record["identity"]["file"], path)

    def test_projection_selects_only_the_engine_sources_of_that_revision(self):
        for folder in ("engine", "core/engine"):
            for name in ("Cargo.toml", "member/Cargo.toml", "member/tests/read.rs", "src/lib.rs"):
                self.assertTrue(selected_input(f"{folder}/{name}"))
            self.assertFalse(selected_input(f"{folder}/target/src/lib.rs"))
        self.assertFalse(selected_input("other/engine/src/lib.rs"))
        self.move()
        base = self.root / observations.BASELINE
        base.parent.mkdir(parents=True)
        base.write_bytes(gzip.compress(json.dumps(dict(read={}, evidence=dict(rust={}, python={}),
                                                       exceptions=dict(rust=[], python=[]))).encode()))
        (self.root / "lib/Cargo.toml").unlink()
        prior = {"rust": [dict(file="engine/tests/old.rs", name="gone", calls=[])]}
        fresh = costs.estimate(self.root, previous=prior)
        self.assertEqual([r["name"] for r in fresh["rust"]], ["first", "reads"])

    @cost("tool")
    def test_history_uses_the_pinned_manifest_even_when_the_checkout_has_both(self):
        def git(*args):
            return subprocess.check_output(["git", "-c", "user.name=Fixture", "-c", "user.email=t@example.invalid", *args],
                                           cwd=self.root, env=dict(PATH=os.defpath, GIT_CONFIG_NOSYSTEM="1",
                                                                   GIT_CONFIG_GLOBAL=os.devnull), text=True).strip()

        def snapshot():
            git("add", "-A")
            return git("commit-tree", git("write-tree"), "-m", "stand-in")

        git("init", "--quiet", "--template=")
        self.write("lib/tools/test_costs.py", "raise AssertionError('historical code ran')\n")
        self.write(observations.BASELINE, "unused")
        before = snapshot()
        self.move()
        after = snapshot()
        self.write("engine/Cargo.toml", "uncommitted")
        for revision, prefix in ((after, "core/engine/"), (before, "engine/")):
            with cost_view_tree.pinned(self.root, revision) as (folder, commit, _):
                self.assertEqual(commit, revision)
                self.assertEqual([test["file"] for test in ci.rust_tests(folder)],
                                 [prefix + "src/lib.rs", prefix + "member/tests/read.rs"])

    def test_a_saved_run_never_supplies_a_pass_to_a_different_path(self):
        path, tree, run = "engine/member/tests/read.rs", "a" * 40, "b" * 32
        ref = dict(target=path, log="c" * 32 + "/output.log", number=1)
        doc = dict(schema="test-run/v1", id=run, tree=tree, endTree=tree, treeVerified=True,
                   result="clean-pass", rustTargets=[path], attempts=[ref])
        attempt = dict(ref, run=run, build=False, complete=True, exit=0, planned=["reads"],
                       cases=[dict(name="reads", status="passed")], executed=1, failed=0, errors=0, skipped=0,
                       profile={"JVMCONTRACT_TEST_TIER": "tool"})
        self.write(f"{run}/run.json", json.dumps(doc))
        self.write(f"{run}/" + "c" * 32 + "/attempt.json", json.dumps(attempt))
        self.move()
        saved = json.loads((self.root / run / "run.json").read_text())
        link = dict(kind="rust", target=path, name="reads", tier="unit", pending=False)
        for target, expected in ((path, "matched"), ("core/" + path, "left out")):
            self.assertEqual(guard_evidence.assess(self.root / run, saved, dict(link, target=target), tree, self.root), expected)
        self.assertEqual(saved, doc)

    def test_moved_guards_and_tier_filters_stay_out_of_the_jvm_workspace(self):
        self.move()
        target = "core/engine/member/tests/read.rs"
        link = dict(kind="rust", target=target, selector=target + "::reads", tier="tool", pending=False)
        current = costs.tier_runs("default", {"python": []}, self.root, only="rust")
        with patch.object(guard_evidence.guard_links, "inspect", return_value=([link], [])):
            for runs, expected in ((current, "planned"), (current[:1], "file not reached")):
                self.assertEqual(guard_evidence.planned(self.root, [], {}, runs, runs, False)[0][1], expected)
            current[1][1][3] = "engine/Cargo.toml"
            self.assertEqual(guard_evidence.planned(self.root, [], {}, current, current, False)[0][1], "file not reached")
        journal = Mock()
        with self.assertRaisesRegex(ValueError, "changed after selection"):
            runner.run(current[1][1], {}, self.root, 1, {}, self.root, journal, False, "unused")
        journal.attempt.assert_not_called()

    def test_a_record_leads_to_its_tests_before_and_after_the_move(self):
        key, old = "esc-" + "0" * 32, "engine/python/reader.py"
        python, rust = "engine/python/test_read.py::Read.test_one", "engine/member/tests/read.rs::reads"
        self.write(old, "def answer():\n    pass\n")
        self.write("engine/python/test_read.py", f"import unittest\n\n\nclass Read(unittest.TestCase):\n    # guards: {key}\n"
                                                 "    def test_one(self):\n        pass\n\n    def test_two(self):\n        pass\n")
        self.write("engine/member/tests/read.rs", f"// guards: {key}\n#[test]\nfn reads() {{}}\n")
        self.write("replays/read/component.py", "")
        self.write("replays/read/made-up-one.json", json.dumps(dict(id="made-up/one")))
        self.write(f"{claim_strategy.FOLDER}/read.json", json.dumps(dict(id="read", behavior="Read", paths=[old], claims=[
            dict(strategy="replay", claim="Read one", tests=["replay:read:made-up/one"], rule=old + "::answer", origin="synthetic", expected="One"),
            dict(strategy="deterministic test", claim="Read", tests=[python, rust], reason="Two readers", alternative="replay:read:made-up/one")])))
        record = self.write(f"{escapes.FOLDER}/{key}.json", json.dumps(dict(
            id=key, stage="review", symptom="Refused", evidence="case.md", next="Read", paths=[old], strategy="read",
            guards=[dict(selector=python), dict(selector=rust)])))
        saved = record.read_bytes()

        def inventory(*prefixes):
            data = dict(python=[dict(file=p + "python/test_read.py", name=f"Read.test_{n}", tier="unit") for p in prefixes for n in ("one", "two")],
                        rust=[dict(file=p + "member/tests/read.rs", name="reads", tier="unit") for p in prefixes])
            self.write(costs.INVENTORY_PATH, json.dumps(data))
            return data

        def check(prefix):
            tests = inventory(prefix)
            rows = escapes.records(self.root)
            links, errors = guard_evidence.guard_links.inspect(self.root, rows)
            self.assertEqual(errors, [])
            now = [prefix + s.removeprefix("engine/") for s in (python, rust)]
            self.assertEqual([(g["selector"], g["identity"]) for g in links], [(python, now[0]), (rust, now[1])])
            for place in run_evidence.ENGINE_PREFIXES:
                file, test = (place + s.removeprefix("engine/") for s in (old, python))
                for found in (dict(query=file), dict(query=place + "python"), dict(query=test), dict(files=[file]), dict(files=[test.partition("::")[0]])):
                    self.assertEqual(escapes.lookup(self.root, **found), rows, found)
                self.assertTrue(claim_strategy.affected(self.root, [file]))
                _, data = escapes.strategy(self.root, test.partition("::")[0])
                self.assertEqual(([g["id"] for g in data["strategies"]], [t["selector"] for t in data["legacy"]]),
                                 (["read"], [now[0].replace("test_one", "test_two")]))
                self.assertTrue(claim_strategy.matches(data["strategies"][0], file))
            self.assertEqual(escapes.lookup(self.root, "core/engine-old/python/reader.py"), [])
            # A run is planned and reported under the name that its own inventory has.
            runs = [(now[0].partition("::")[0], ["python"], {"TEST_COST": "tool"}, self.root),
                    (costs.ENGINE_RUN, ["cargo", "test", "--manifest-path", prefix + "Cargo.toml"], {"JVMCONTRACT_TEST_TIER": "tool"}, self.root)]
            plan = guard_evidence.planned(self.root, [old], tests, runs, runs, False)
            self.assertEqual(guard_evidence.selection(self.root, plan), [dict(escape=key, selector=s, status="planned") for s in now])

        check("engine/")
        self.move()
        self.write(old, "# a forward\n")
        check("core/engine/")
        self.assertEqual(record.read_bytes(), saved)
        inventory("engine/", "core/engine/")
        _, errors = guard_evidence.guard_links.inspect(self.root, escapes.records(self.root))
        self.assertIn(f"{key} {python} · missing or ambiguous inventory test", errors)

    def test_the_engines_python_files_find_their_checkout_at_both_places(self):
        """Only the lines that name the checkout run here, as if the file lay elsewhere. A sparse copy has no marker, and a
        checkout can have the name core. None of them may take a checkout further up. The Java receipt inventory pins the
        path and bytes of review_order.py, so its one line changes with the move (row C1.5)."""
        root = Path(__file__).resolve().parents[2]
        folder = next(root / place for place in layout.places("engine") if (root / place / "Cargo.toml").is_file())
        (self.root / "lib/tools").mkdir(parents=True)
        named = self.root / "above/core"
        (named / "lib/tools").mkdir(parents=True)
        found = {}
        for path in (p for part in ("*.py", "python/*.py", "tools/**/*.py", "work/**/*.py") for p in folder.glob(part)):
            name, text = path.relative_to(folder), path.read_text()
            leaving = [n for n in re.findall(r"__file__\)\.resolve\(\)\.parents\[(\d+)\]", text) if int(n) >= len(name.parts)]
            if leaving and name != Path("python/review_order.py"):
                block = re.search(r"^CHECKOUT = .*\nif CHECKOUT.*\n    CHECKOUT = .*\n", text, re.M)
                self.assertTrue(block and len(leaving) == 1, name)
                found[str(name)] = compile(block[0], str(name), "exec")
        self.assertIn("timeout_oracle.py", found)
        for name, code in found.items():
            for checkout in (self.root, self.root / "above/sparse", named):
                for place in layout.places("engine"):
                    scope = dict(Path=Path, __file__=str(checkout / place / name))
                    exec(code, scope)
                    self.assertEqual(scope["CHECKOUT"], checkout, (name, place))

    def test_cargo_evidence_and_exact_names_use_the_selected_prefix(self):
        self.move()
        path = "core/engine/member/tests/read.rs"
        argv = self.commands(tests=["read"])[costs.ENGINE_RUN]
        output = json.dumps(dict(reason="compiler-artifact", profile=dict(test=True),
                                 target=dict(src_path=str(self.root / path)), executable=str(self.root / "stand-in"),
                                 manifest_path=str(self.root / "core/engine/member/Cargo.toml")))
        journal = Mock(doc={})
        journal.attempt.return_value = (dict(exit=0), output)
        with patch.object(runner, "target", return_value=({"state": "passed", "target": path}, [], 0)) as target, \
                contextlib.redirect_stdout(io.StringIO()):
            ok, _, _ = runner.run(["cargo", "test", "--manifest-path", *argv], {}, self.root, 1, {}, self.root,
                                  journal, False, "test.json", only_cases={path: ["reads"], "lib/tests/read.rs": ["wrong"]})
        self.assertTrue(ok)
        self.assertEqual(journal.attempt.call_args.args[0], "core/engine/cargo build tests")
        journal.rust_targets.assert_called_once_with([path])
        unit = target.call_args.args[0]
        self.assertEqual(unit[1][1:], ["--exact", "reads"])
        self.assertEqual(unit[2], self.root / "core/engine/member")
        # An exact tier list for the whole workspace cannot lose an executable.
        journal.folder = self.root
        journal.attempt.return_value = (dict(exit=0, executed=0, failed=0, errors=0, skipped=0, log="unused"), output)
        with patch.object(runner, "missing_targets", return_value=set()), contextlib.redirect_stdout(io.StringIO()):
            ok, _, records = runner.run(["cargo", "test", "--manifest-path", *argv[:3]], {}, self.root, 1, {}, self.root,
                                        journal, False, "test.json", only_cases={"core/engine/src/lib.rs": ["first"]})
        self.assertFalse(ok)
        self.assertEqual(records[0]["unexecutedTargets"], ["core/engine/src/lib.rs"])

    def test_a_moved_engine_failure_still_needs_investigation(self):
        with patch.object(run_evidence, "home", return_value=self.root), contextlib.redirect_stdout(io.StringIO()):
            run = run_evidence.Run(self.root, "sample", [], None, 1, workload="stand-in")
            run.rows = [dict(target=prefix + "member/tests/read.rs", number=1, start=0, seconds=1, exit=1,
                             build=False, log="unused", cases=[dict(name="reads", status="failed")])
                        for prefix in ("engine/", "core/engine/", "other/engine/")]
            run.finish([], True, [])
        self.assertEqual([r["target"] for r in run.doc["investigate"]],
                         ["engine/member/tests/read.rs", "core/engine/member/tests/read.rs"])
