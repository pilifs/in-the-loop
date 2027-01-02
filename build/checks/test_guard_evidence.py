"""Verify made-up run receipts. No lookup can start a test, a job or a history scan."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [p for p in (str(ROOT), str(ROOT / "lib/tools")) if p not in sys.path[:2]]
from build.checks import guard_evidence as evidence, replay, rust_test_run  # noqa: E402
from factory import run as cli  # noqa: E402
from factory.commands import tests  # noqa: E402


class Guards(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.run = "a" * 32
        self.folder = self.root / "runs" / self.run
        self.folder.mkdir(parents=True)
        self.tree = "b" * 40
        self.enterContext(patch.dict(os.environ, ITL_TEST_RUNS=str(self.folder.parent)))
        self.enterContext(patch.object(tests, "ROOT", self.root))
        self.rev = "0" * 40
        self.real_revision = evidence.revision
        self.enterContext(patch.object(evidence, "revision", return_value=(self.rev, self.tree)))
        self.enterContext(patch.object(replay, "ask", side_effect=AssertionError("ran a replay")))
        self.enterContext(patch.object(evidence.run_evidence, "reports", side_effect=AssertionError("read history")))
        self.path = "test_example.py"
        self.key = "esc-" + "a" * 32
        self.name = "Example.test_read"
        self.exact = "test_example." + self.name
        self.selector = self.path + "::" + self.name
        (self.root / self.path).write_text(f"class Example(unittest.TestCase):\n    # guards: {self.key}\n    def test_read(self): pass\n")
        self.write("lib/tests/costs.json", dict(python=[dict(file=self.path, name=self.name, tier="unit")], rust=[]))
        case = dict(id="one", input={"a": 1}, answer=True)
        self.write("replays/demo/case.json", case)
        (self.root / "replays/demo/component.py").touch()
        self.result = dict(component="demo", id="one", file="case.json", digest=replay.case_digest(case), status="matched")
        self.write(f"llm-dlc/regressions/{self.key}.json", dict(
            id=self.key, vf="VF-901", classification="escape", stage="review", symptom="refused", paths=["lib/read.py"],
            evidence="case.md", next="real check", guards=[dict(selector=self.selector),
            dict(selector="replays/demo/case.json", caseId="one", digest=self.result["digest"])]))
        self.doc = dict(schema="test-run/v1", id=self.run, result="clean-pass", treeVerified=True,
                        tree=self.tree, endTree=self.tree, selected=[self.path], attempts=[],
                        replayEvidence=dict(schema="saved-replays/v1", complete=True, cases=[self.result]))
        self.attempt()

    def write(self, name, doc):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(doc))

    def attempt(self, number=1, *, file=None, **updates):
        slot = str(number + (2 if file else 0)) * 32
        ref = dict(log=slot + "/output.log", target=file or self.path, number=number)
        if ref not in self.doc["attempts"]:
            self.doc["attempts"].append(ref)
        row = dict(ref, run=self.run, build=False, complete=True, exit=0, planned=[self.exact],
                   cases=[dict(name=self.exact, status="passed")], executed=1, failed=0, errors=0, skipped=0,
                   profile={"TEST_COST": "unit"})
        self.write(self.folder / slot / "attempt.json", {**row, **updates})

    def query(self, **args):
        self.write(self.folder / "run.json", self.doc)
        return tests.guards(run=self.run, **args)

    def compare(self, *keys, run=None):
        """Compare the same records and exact guards through both existing commands."""
        run = run or self.run
        self.write(self.folder / "run.json", self.doc)
        shown = tests.compare(*keys, run=run, rev=self.rev)
        self.assertEqual([r["id"] for r in shown.data["records"]], list(keys))
        for row in shown.data["records"]:
            key = row["id"]
            if row.get("missing"):
                with self.assertRaises(tests.Refused):
                    tests.escapes(key, needs_work=True)
                continue
            current = tests.escapes(key, needs_work=True).data
            self.assertEqual(row["followUp"], current["followUp"][0])
            for field in ("owner", "gap", "next", "settledBy"):
                self.assertEqual(row.get(field), current["records"][0].get(field))
            self.assertEqual([g["selector"] for g in row["guards"]], evidence.escapes.selectors(current["records"][0]))
            if not row["guards"]:
                self.assertEqual(tests.guards(run=run, rev=self.rev, escape=key).code, 1)
            for g in row["guards"]:
                self.assertEqual(g["demonstrated"], g["selector"] not in row["followUp"]["unproved"])
                check = tests.guards(run=run, rev=self.rev, escape=key, guard=[g["selector"]])
                self.assertEqual(check.code, 0 if g["execution"] == "matched" else 1)
                if check.data["guards"]:
                    self.assertEqual(g["execution"], check.data["guards"][0]["execution"])
                else:
                    self.assertEqual(g["execution"], "unavailable")
                    self.assertIn(check.data["problem"].removeprefix("guard metadata · "), cli.render(shown, full=True))
        return shown

    def shared_guards(self):
        """One file with a shared unit test and a different slower test for each record."""
        keys = self.key, evidence.escapes.PIN
        methods = [("read", " ".join(keys)), ("first", keys[0]), ("second", keys[1])]
        (self.root / self.path).write_text("class Example(unittest.TestCase):\n" + "".join(
            f"    # guards: {ids}\n    def test_{name}(self): pass\n" for name, ids in methods))
        self.write("lib/tests/costs.json", dict(python=[
            dict(file=self.path, name="Example.test_" + name, tier="unit" if name == "read" else "tool")
            for name, _ in methods], rust=[]))
        for name, key in methods[1:]:
            self.write(f"llm-dlc/regressions/{key}.json", dict(
                id=key, stage="use", classification="escape", paths=["read.py"], symptom="omission", evidence="check.md",
                gap="Slow check outstanding", settledBy="Observe " + name, owner="reader", next="Review the run",
                guards=[dict(selector=self.selector), dict(selector=self.path + "::Example.test_" + name)]))
        return keys

    def passed(self, *names):
        cases = [dict(name="test_example.Example.test_" + name, status="passed") for name in names]
        self.attempt(planned=[c["name"] for c in cases], cases=cases, executed=len(cases), profile={"TEST_COST": "tool"})

    def another_target(self):
        file = "test_other.py"
        (self.root / file).write_text(f"class Example(unittest.TestCase):\n    # guards: {self.key}\n    def test_read(self): pass\n")
        for path, field, item in (
            ("lib/tests/costs.json", "python", dict(file=file, name=self.name, tier="unit")),
            (f"llm-dlc/regressions/{self.key}.json", "guards", dict(selector=file + "::" + self.name)),
        ):
            doc = json.loads((self.root / path).read_bytes())
            doc[field].append(item)
            self.write(path, doc)
        self.doc["selected"].append(file)
        return file, "test_other." + self.name

    def check_inventory_reads(self):
        """Exercise a shared selector after the independent record, replay and missing-ID checks."""
        file = self.root / "lib/tests/costs.json"
        read, decode = Path.read_bytes, json.loads
        self.write(self.folder / "run.json", self.doc)

        def compare(keys, reads=1, decodes=1):
            observed = []

            def watch(path):
                if path == file:
                    observed.append("read")
                return read(path)

            def parse(data, *args, **kwargs):
                if data == contents:
                    observed.append("decode")
                return decode(data, *args, **kwargs)

            with patch.object(Path, "read_bytes", watch), patch.object(json, "loads", parse):
                answer = tests.compare(*keys, run=self.run, rev=self.rev)
            self.assertEqual(observed, ["read"] * reads + ["decode"] * decodes)
            return answer

        empty, missing = ("esc-" + letter * 32 for letter in "bc")
        old = json.loads((self.root / f"llm-dlc/regressions/{self.key}.json").read_bytes())
        self.write(f"llm-dlc/regressions/{empty}.json", dict(old, id=empty, guards=[]))
        self.write(f"llm-dlc/regressions/{self.key}.json", dict(old, guards=old["guards"][1:]))
        contents = read(file)
        self.assertEqual(compare([self.key, empty, missing], 0, 0).data["executions"], {"matched": 1})
        a, b = self.shared_guards()
        self.passed("read", "first", "second")
        contents = read(file)
        answer = compare([b, a, b])
        self.assertEqual([r["id"] for r in answer.data["records"]], [b, a])
        self.assertEqual((answer.code, answer.data["executions"]), (0, {"matched": 4}))

        # Each call sees new bytes. Each record still gets its own diagnostics.
        changed = decode(contents)
        changed["python"][1]["tier"] = "proof"
        self.write(file, changed)
        contents = read(file)
        self.assertEqual(compare([a, b]).data["executions"], {"matched": 3, "left out": 1})
        for contents, issue in ((b"{", "JSONDecodeError"), (b"null", "TypeError"), (None, "FileNotFoundError")):
            if contents is None:
                file.unlink()
            else:
                file.write_bytes(contents)
            failed = compare([a, b], decodes=int(contents is not None))
            self.assertEqual((failed.code, failed.data["executions"]), (1, {"unavailable": 4}))
            for row in failed.data["records"]:
                self.assertEqual(len(row["issues"]), 2)
                self.assertTrue(all(issue in text for text in row["issues"]))

    def test_every_requested_guard_must_match_and_execution_is_separate_from_demonstration(self):
        by_case = tests.escapes("replay:demo:one").data
        self.assertEqual([r["id"] for r in by_case["records"]], [self.key])
        self.assertIn("2 linked", by_case["guardHealth"])
        strategy = tests.strategy(self.selector).data
        self.assertEqual({g["tier"] for g in strategy["guards"]}, {"unit", "replay"})
        self.assertEqual(strategy["unreviewed"], 1)  # A guard link alone does not classify a test.
        shown = self.query(escape="VF-901")
        self.assertEqual(shown.code, 0, shown.lines)
        self.assertEqual(len(shown.data["guards"]), 2)
        for g in shown.data["guards"]:
            self.assertEqual((g["linked"], g["demonstrated"], g["execution"]), (True, False, "matched"))
        self.doc["selected"], self.doc["attempts"] = [], []
        self.assertEqual(self.query(escape=self.key).data["guards"][0]["execution"], "left out")
        self.assertEqual(self.query(escape=self.key).code, 1)
        self.assertEqual(self.query(guard=["replay:demo:one"]).code, 0)
        self.assertEqual(self.query(guard=["replay:demo:one", "missing"]).code, 1)
        self.assertEqual(self.query(escape="VF-902").code, 1)
        self.assertEqual(tests.guards(run="../elsewhere").code, 1)
        self.assertEqual(tests.guards(run="f" * 32).code, 1)

        keys = self.shared_guards()
        self.doc["selected"] = [self.path]
        for slow, expected in (("first", ["matched", "left out"]), ("second", ["left out", "matched"])):
            with self.subTest(slow):
                self.doc["id"] = self.run = ("b" if slow == "first" else "c") * 32
                self.folder = self.folder.parent / self.run
                self.passed("read", slow)
                shown = self.compare(*keys)
                self.assertEqual(shown.code, 1)
                self.assertEqual(shown.data["executions"], {"matched": 3, "left out": 1})
                self.assertEqual(shown.data["needsWork"], list(keys))
                for row, status in zip(shown.data["records"], expected):
                    self.assertEqual([g["execution"] for g in row["guards"]], ["matched", status])
                self.assertIn("left out", cli.render(shown))

    def test_guard_views_share_attempts_only_within_one_assessment(self):
        keys = self.shared_guards()
        self.passed("read", "first", "second")
        other, name = self.another_target()
        self.attempt(file=other, planned=[name], cases=[dict(name=name, status="passed")])
        self.write(self.folder / "run.json", self.doc)
        run = SimpleNamespace(folder=self.folder, doc=self.doc)
        links = self.query().data["guards"]
        plan = [(g, "planned") for g in links]
        self.assertEqual(len(plan), 5)  # one shared by two records, one in another file
        read, opened = Path.read_bytes, []

        def watch(path):
            if path.name == "attempt.json":
                opened.append(path.parent.name)
            return read(path)

        with patch.object(Path, "read_bytes", watch):
            for call in (lambda: tests.guards(run=self.run, rev=self.rev),
                         lambda: tests.compare(*keys, run=self.run, rev=self.rev)):
                opened.clear()
                self.assertEqual(call().code, 0)
                self.assertCountEqual(opened, ["1"*32, "3"*32])
            for repeat in (1, 2):
                opened.clear()
                rows = evidence.selection(self.root, plan * repeat, run)
                self.assertEqual([r["selector"] for r in rows], [g["selector"] for g in links] * repeat)
                self.assertEqual([r["status"] for r in rows], ["matched"] * len(rows))
                self.assertCountEqual(opened, ["1"*32, "3"*32])

            self.attempt(exit=1, failed=1, cases=[dict(name=self.exact, status="failed")])
            self.attempt(2)
            opened.clear()
            rows = evidence.selection(self.root, plan, run)
            self.assertEqual([r["status"] for r in rows if r["selector"] == self.selector], ["retry-only"] * 2)
            self.assertCountEqual(opened, ["1"*32, "2"*32, "3"*32])

    def test_shared_attempt_bytes_do_not_merge_references_or_hide_a_change(self):
        self.shared_guards()
        self.passed("read", "first", "second")
        other, name = self.another_target()
        self.attempt(file=other, planned=[name], cases=[dict(name=name, status="passed")])
        first, second = self.doc["attempts"]
        links = self.query().data["guards"]
        plan = [(g, "planned") for g in links]
        path = self.folder / ("1"*32) / "attempt.json"
        original = path.read_bytes()
        read = Path.read_bytes

        def check(expected, *refs, replace=False):
            opened = []

            def watch(file):
                content = read(file)
                if file == path:
                    opened.append(file)
                    if replace:
                        file.write_bytes(b"{}")
                return content

            run = SimpleNamespace(folder=self.folder, doc=dict(self.doc, attempts=[first, second, *refs]))
            with patch.object(Path, "read_bytes", watch):
                rows = evidence.selection(self.root, plan, run)
            self.assertEqual([r["status"] for r in rows],
                             ["matched" if g["target"] == other else expected for g in links])
            self.assertEqual(len(opened), 1)

        check("ambiguous", first)
        check("unavailable", dict(first, number=2))
        # The same path can be claimed by the wrong target first or last. Check both orders.
        for requested in (plan, list(reversed(plan))):
            seen = []

            def count(file):
                if file.name == "attempt.json":
                    seen.append(file)
                return read(file)

            run = SimpleNamespace(folder=self.folder, doc=dict(self.doc, attempts=[dict(first, target=other), first, second]))
            with patch.object(Path, "read_bytes", count):
                rows = evidence.selection(self.root, requested, run)
            self.assertEqual(seen, [path])
            self.assertEqual([r["status"] for r in rows],
                             ["unavailable" if g["target"] == other else "matched" for g, _ in requested])
        check("unavailable", replace=True)
        path.write_bytes(b"{")
        check("unavailable")
        path.write_bytes(original)
        check("matched")

    def test_old_summaries_incomplete_duplicate_or_wrong_replays_do_not_pass(self):
        self.doc["replays"] = "replays: all agree"
        for change in (dict(digest="wrong"), dict(component="other"), dict(id="two"), dict(file="other.json"),
                       dict(status="mismatch"), dict(status="refused"), dict(status="timed out")):
            self.doc["replayEvidence"]["cases"] = [{**self.result, **change}]
            self.assertEqual(self.query().code, 1, change)
        self.doc["replayEvidence"]["cases"] = [self.result, self.result]
        self.assertEqual(self.query().code, 1)
        del self.doc["replayEvidence"]
        self.assertEqual(self.query().data["guards"][1]["execution"], "unavailable")

    def test_only_a_complete_first_attempt_of_the_exact_case_and_target_counts(self):
        for change, state in [
            (dict(cases=[dict(name=self.exact, status="skipped")]), "skipped"),
            (dict(cases=[dict(name="other." + self.name, status="passed")]), "left out"),
            (dict(complete=False), "incomplete"), (dict(exit=124), "timed out"),
            (dict(build=True), "unavailable"), (dict(target="other.py"), "unavailable"),
            (dict(run="another"), "unavailable"), (dict(planned=[]), "incomplete"),
            (dict(planned=self.exact), "incomplete"), (dict(executed=0, failed=1), "incomplete"),
            (dict(failureKind="test-error"), "incomplete"),
        ]:
            self.attempt(**change)
            result = self.query(guard=[self.selector])
            self.assertEqual((result.code, result.data["guards"][0]["execution"]), (1, state), change)
        self.attempt(exit=1, cases=[dict(name=self.exact, status="failed")])
        self.attempt(2)
        self.assertEqual(self.query().data["guards"][0]["execution"], "retry-only")

    def test_a_proxy_or_a_different_tree_cannot_clear_the_obligation(self):
        self.write("lib/tests/costs.json", dict(python=[dict(file=self.path, name=self.name, tier="proof")], rust=[]))
        self.attempt(profile={"TEST_COST": "tool"})
        self.assertEqual(self.query(guard=[self.selector]).code, 1)
        self.doc["treeVerified"] = False
        self.assertEqual(self.query().data["guards"][1]["execution"], "incomplete")
        self.doc["treeVerified"] = True
        self.doc["tree"] = "d" * 40
        with patch.object(evidence.default_run, "_out", return_value="llm-dlc/regressions/" + self.key + ".json"):
            self.assertEqual(self.query().data["guards"][1]["execution"], "stale tree")

        import git_objects

        keys = self.shared_guards()
        self.passed("read", "first", "second")
        self.doc["tree"] = self.tree
        # Exercise the real definition and tier comparisons against an invented Git tree.
        def snapshot():
            return {p.relative_to(self.root).as_posix(): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

        saved = snapshot()

        def git(root, *args):
            commit = args[-1] == self.rev + "^{commit}"
            self.assertEqual(args, ("rev-parse", "--verify", self.rev + ("^{commit}" if commit else "^{tree}")))
            return SimpleNamespace(stdout=(self.rev if commit else self.tree).encode())

        def files(root, jj, wanted):
            return {(rev, path): saved.get(path) for rev, path in wanted}

        self.enterContext(patch.object(evidence, "revision", self.real_revision))
        self.enterContext(patch.multiple(git_objects, git=git, tree_files=files))
        self.assertEqual(self.compare(*keys).code, 0)
        record = f"llm-dlc/regressions/{self.key}.json"
        costs = "lib/tests/costs.json"
        tiers = json.loads(saved[costs])
        tiers["python"][1]["tier"] = "unit"
        for path, changed, expected in (
            (record, saved[record] + b" ", ["unavailable", "unavailable"]),
            (costs, json.dumps(tiers).encode(), ["matched", "unavailable"]),
        ):
            with self.subTest(path), patch.dict(saved, {path: changed}):
                bad, other = self.compare(*keys).data["records"]
                self.assertEqual([g["execution"] for g in bad["guards"]], expected)
                self.assertEqual([g["execution"] for g in other["guards"]], ["matched", "matched"])
        del tiers["python"][1]["tier"]
        with patch.dict(saved, {costs: json.dumps(tiers).encode()}):
            partial = tests.compare(*keys, run=self.run, rev=self.rev)
            self.assertEqual(partial.data["executions"], {"matched": 3, "unavailable": 1})
            self.assertIn("definition unavailable", cli.render(partial))
        with patch.object(evidence.default_run, "_out", return_value="read.py"), patch.dict(self.doc, endTree="d" * 40):
            stale = self.compare(*keys)
            self.assertEqual(stale.data["executions"], {"stale tree": 4})
            self.assertIn("problem", stale.data)
        with patch.dict(self.doc, treeVerified=False):
            self.assertEqual(self.compare(*keys).data["executions"], {"incomplete": 4})
        missing = self.compare(*keys, run="d" * 32)
        self.assertEqual(missing.data["executions"], {"unavailable": 4})
        self.assertIn("run receipt unavailable", cli.render(missing))
        self.assertEqual(self.compare(*keys, run="bad").data["executions"], {"unavailable": 4})
        with patch.object(git_objects, "git", return_value=SimpleNamespace(stdout=b"")):
            refused = self.compare(*keys)
            self.assertEqual(refused.data["needsWork"], list(keys))
            self.assertEqual(refused.data["problem"], "revision unavailable")

        file, name = self.another_target()
        self.attempt(file=file, planned=[name], cases=[dict(name=name, status="passed")])
        saved = snapshot()
        saved[file] += b"\n"
        bad, other = self.compare(*keys).data["records"]
        self.assertEqual([g["execution"] for g in bad["guards"]], ["matched", "matched", "unavailable"])
        self.assertEqual([g["execution"] for g in other["guards"]], ["matched", "matched"])

    # guards: esc-298578a76ffb41e1a799a7988159e74d
    def test_a_persistent_failure_is_not_a_successful_retry(self):
        failed = dict(exit=1, failed=1, cases=[dict(name=self.exact, status="failed")])
        self.attempt(**failed)
        self.attempt(2, **failed)
        self.assertEqual(self.query().data["guards"][0]["execution"], "mismatch")
        self.attempt(2)
        self.assertEqual(self.query().data["guards"][0]["execution"], "retry-only")
        self.attempt()  # it had passed at once
        self.assertEqual(self.query().data["guards"][0]["execution"], "ambiguous")
        del self.doc["attempts"][0]
        self.assertEqual(self.query().data["guards"][0]["execution"], "incomplete")

        keys = self.shared_guards()
        file, name = self.another_target()
        self.doc.update(result="verified-retry", attempts=[])
        self.attempt()
        self.attempt(file=file, planned=[name], exit=1, failed=1, cases=[dict(name=name, status="failed")])
        self.attempt(2, file=file, planned=[name], cases=[dict(name=name, status="passed")])
        mixed = self.compare(*keys)
        self.assertEqual([g["execution"] for g in mixed.data["records"][0]["guards"]], ["matched", "left out", "retry-only"])
        self.assertEqual(mixed.code, 1)

    def rust(self, first, again, *, only=False, crash=()):
        """Let the real harness and receipt writer record one Rust test binary. Only its processes are made up.

        FIRST says how each case ends, AGAIN how it ends when repeated. A case in CRASH kills its retry.
        The answer has the run's folder and what the harness says about it: the suite's state and the cases it cleared."""
        binary, source = self.root / "lib/target/debug/deps/read-0123456789abcdef", self.root / "lib/tests/read.rs"
        words, ran = dict(passed="ok", failed="FAILED"), set()

        def start(argv, *, stdout, **_):
            asked = [word for word in argv[argv.index("--exact") + 1:] if word != "--list"] if "--exact" in argv else [*first]
            if argv[0] == "cargo":
                said, code = json.dumps(dict(reason="compiler-artifact", executable=str(binary), profile=dict(test=True), target=dict(src_path=str(source)))), 0
            elif "--list" in argv:
                said, code = "".join(f"{name}: test\n" for name in asked) + f"\n{len(asked)} tests, 0 benchmarks\n", 0
            elif ran.issuperset(asked) and ran.intersection(asked, crash):
                said, code = "\nrunning 1 test\n", -9
            else:
                ends = {name: (again if name in ran else first)[name] for name in asked}
                ran.update(ends)
                bad = [name for name, end in ends.items() if end == "failed"]
                said = f"\nrunning {len(ends)} tests\n" + "".join(f"test {name} ... {words[end]}\n" for name, end in ends.items())
                if bad:
                    said += "\nfailures:\n\n" + "".join(f"---- {name} stdout ----\nthread '{name}' panicked at tests/read.rs:3:5:\n\n" for name in bad)
                said += f"\ntest result: {'FAILED' if bad else 'ok'}. {len(ends) - len(bad)} passed; {len(bad)} failed; 0 ignored; 0 measured\n"
                code = 101 if bad else 0
            stdout.write(said.encode())
            return SimpleNamespace(returncode=code)

        with contextlib.redirect_stdout(io.StringIO()), patch.object(evidence.run_evidence.subprocess, "run", start), \
                patch.object(evidence.run_evidence, "tree_rss", return_value=0):
            journal = evidence.run_evidence.Run(self.root, "fixture", [], self.tree, {})
            passed, cleared, suites = rust_test_run.run(["cargo", "test", "--test", "read"], dict.fromkeys(("JVMCONTRACT_TEST_TIER", "TEST_COST"), "unit"), self.root / "lib", 1, {},
                                                        self.root, journal, True, "times.json", only_cases={"lib/tests/read.rs": [*first]} if only else None)
            journal.doc.update(treeVerified=True, endTree=self.tree)
            journal.finish(suites, [] if passed else ["cargo test"], cleared)
        return journal.folder, suites[0]["state"], cleared

    def rust_guards(self, *names):
        """One Rust test file with a guard of the same record on each test."""
        self.write("lib/tests/costs.json", dict(python=[], rust=[dict(file="lib/tests/read.rs", name=name, tier="unit") for name in names]))
        (self.root / "lib/tests/read.rs").write_text("".join(f"// guards: {self.key}\n#[test]\nfn {name}() {{}}\n" for name in names))
        record = f"llm-dlc/regressions/{self.key}.json"
        self.write(record, {**json.loads((self.root / record).read_bytes()), "guards": [dict(selector="lib/tests/read.rs::" + name) for name in names]})

    def answers(self, folder):
        """What the single check and the comparison of records both say about each guard."""
        return [g["execution"] for g in self.compare(self.key, run=folder.name).data["records"][0]["guards"]]

    # guards: esc-cbca58481e7f458e966d502bf2ffe357
    def test_a_rust_retry_counts_as_the_harness_counts_it(self):
        self.rust_guards("reads", "writes", "closes")
        ok, bad = dict.fromkeys(("reads", "writes", "closes"), "passed"), dict(reads="failed", writes="failed", closes="passed")
        # The binary failed, so a case that passed in it proves nothing by itself.
        one = {**ok, "reads": "failed"}
        for first, again, how, state, cleared, expected in (
            (ok, ok, {}, "clean-pass", [], ["matched"] * 3),
            (bad, ok, {}, "verified-retry", ["reads", "writes"], ["retry-only", "retry-only", "incomplete"]),
            (bad, one, {}, "failed/incomplete", ["writes"], ["mismatch", "retry-only", "incomplete"]),
            (bad, one, dict(only=True), "failed/incomplete", ["writes"], ["mismatch", "retry-only", "incomplete"]),
            (bad, ok, dict(crash=["reads"]), "failed/incomplete", ["writes"], ["mismatch", "retry-only", "incomplete"]),
        ):
            with self.subTest(first=first, again=again, how=how):
                folder, *said = self.rust(first, again, **how)
                self.assertEqual(said, [state, cleared])
                self.assertEqual(self.answers(folder), expected)

    # guards: esc-cbca58481e7f458e966d502bf2ffe357
    def test_a_rust_retry_without_its_own_first_failure_or_command_recovers_nothing(self):
        self.rust_guards("reads", "writes")
        folder, *_ = self.rust(dict(reads="failed", writes="failed"), dict(reads="passed", writes="passed"))
        doc, links = json.loads((folder / "run.json").read_bytes()), tests.guards(run=folder.name).data["guards"]
        saved = {ref["log"]: json.loads((folder / ref["log"]).with_name("attempt.json").read_bytes()) for ref in doc["attempts"]}
        first, reads, writes = (next(log for log, row in saved.items() if (row["build"], row["number"], row["case"]) == key)
                                for key in ((False, 1, None), (False, 2, "reads"), (False, 2, "writes")))

        def answers(changes=(), refs=None):
            """The answers for both cases after CHANGES to single attempts, with only REFS in the run's record."""
            for log, row in saved.items():
                (folder / log).with_name("attempt.json").write_text(json.dumps({**row, **dict(changes).get(log, {})}))
            listed = [ref for ref in doc["attempts"] if ref["log"] in (saved if refs is None else refs)]
            return [evidence.assess(folder, {**doc, "attempts": listed}, link, self.tree, self.root) for link in links]

        passed, failed = (lambda name: dict(name=name, status="passed")), (lambda name: dict(name=name, status="failed"))
        command, both = saved[reads]["command"], ["retry-only"] * 2
        self.assertEqual(answers(), both)
        self.assertNotIn("planned", saved[reads])
        self.assertEqual(answers({reads: dict(planned=["reads"])}), both)
        for what, change in {
            "it failed again": dict(cases=[failed("reads")], exit=101, failed=1, failureKind="assertion"),
            "it was asked for another case": dict(case="writes"), "its command names another case": dict(command=[*command[:-1], "writes"]),
            "its command names two cases": dict(command=[*command, "writes"]), "it has no command": dict(command=None),
            "another executable": dict(command=[command[0] + "0", *command[1:]]), "another option": dict(command=[command[0], "--ignored", *command[1:]]),
            "another profile": dict(profile={**saved[reads]["profile"], "JVMCONTRACT_TEST_TIER": "tool"}), "another folder": dict(cwd="elsewhere"),
            "another plan": dict(planned=["writes"]), "a case too many": dict(cases=[passed("reads"), passed("closes")], executed=2),
            "a case too many in its plan as well": dict(cases=[passed("reads"), passed("closes")], executed=2, planned=["reads", "closes"]),
            "other counts": dict(executed=2), "a count that is no number": dict(executed=True), "an end by a signal": dict(termination={"signal": 9}),
            "an end that is no number": dict(termination={"exit": False}),
            "a third attempt": dict(number=3), "it was killed": dict(complete=False, exit=-9, failureKind="signal"), "it never ended": dict(complete=False, exit=None),
            "it ran out of time": dict(complete=False, exit=124), "it ended with an error": dict(exit=1, failureKind="incomplete"),
        }.items():
            with self.subTest(what):
                if "number" in change:
                    doc["attempts"] = [{**ref, **change} if ref["log"] == reads else ref for ref in doc["attempts"]]
                found = answers({reads: change})
                doc["attempts"] = [dict(ref, number=saved[ref["log"]]["number"]) for ref in doc["attempts"]]
                self.assertIn(found[0], ("mismatch", "incomplete", "timed out", "ambiguous"))
                # A record that names the other case is a second retry of that one.
                self.assertEqual(found[1], "ambiguous" if "writes" in (change.get("case"), *(change.get("command") or ())) else "retry-only")
        for what, change in {
            "it passed at first": dict(cases=[passed("reads"), failed("writes")], failed=1), "it wasn't in the first attempt": dict(cases=[failed("writes")], planned=["writes"], failed=1, executed=1),
            "the first attempt ended early": dict(complete=False, unexecuted=["reads"]), "the first attempt has another plan": dict(planned=["writes"]),
            "the first attempt has no plan": dict(planned=None), "the first attempt ended well": dict(exit=0), "the first attempt was killed": dict(exit=-6), "the first attempt ended with another code": dict(exit=1, termination={"exit": 1}),
            "the first attempt has other counts": dict(failed=0), "the first attempt ended by a signal": dict(termination={"signal": 9}),
            "the first attempt was for one case": dict(case="reads"), "the first attempt failed in another way": dict(failureKind="signal"),
            "the first attempt had an error, which Rust doesn't have": dict(cases=[dict(name="reads", status="error"), failed("writes")], failed=1, errors=1),
            "the first command has only the other case": dict(command=[*command[:-1], "writes"]),
        }.items():
            with self.subTest(what):
                self.assertEqual(answers({first: change})[0], "incomplete")
        for what, change in (("no executable", lambda row: dict(command=["", *row["command"][1:]])), ("no name of one", lambda row: dict(command=[1, *row["command"][1:]])),
                             ("no command", lambda row: dict(command=row["command"][1:])), ("no folder", lambda row: dict(cwd=None)), ("a folder without a name", lambda row: dict(cwd="")),
                             ("two tiers", lambda row: dict(profile=dict(JVMCONTRACT_TEST_TIER="tool", TEST_COST="unit"))),
                             ("half a tier", lambda row: dict(profile=dict(JVMCONTRACT_TEST_TIER="tool")))):
            with self.subTest(what):
                self.assertEqual(answers({log: change(saved[log]) for log in (first, reads, writes)}), ["incomplete"] * 2)
        letters = {first: dict(command="z"), **{log: dict(command=["z", "--exact", saved[log]["case"]]) for log in (reads, writes)}}
        self.assertEqual(answers(letters), ["incomplete"] * 2)
        both_named = {first: dict(command=[command[0], "--exact", "writes", "reads", "--show-output"])}
        self.assertEqual(answers(both_named), both)
        self.assertEqual(answers(refs=[reads, writes]), ["incomplete"] * 2)
        self.assertEqual(answers(refs=[first, writes]), ["mismatch", "retry-only"])
        # The same retry twice, and once more after one that was killed before it got to the case.
        doc["attempts"].append(doc["attempts"][[ref["log"] for ref in doc["attempts"]].index(reads)] | dict(log="f" * 32 + "/output.log"))
        (folder / ("f" * 32)).mkdir()
        gone = dict(cases=[], complete=False, exit=-9)
        for change in (dict(), gone, dict(gone, case="closes"), dict(gone, command=command[:1])):
            saved["f" * 32 + "/output.log"] = {**saved[reads], "log": "f" * 32 + "/output.log", **change}
            self.assertEqual(answers(), ["ambiguous", "retry-only"])

    # guards: esc-e5304c40406e4de3a1921b693261706b
    def test_tool_and_pending_guards_need_the_profile_that_runs_them(self):
        for tier, pending, profile, expected in (
            ("tool", False, "unit", "left out"), ("tool", False, "tool", "matched"),
            ("proof", True, "unit", "left out"), ("proof", True, "tool", "matched"),
            ("proof", False, "tool", "left out"), ("proof", False, "proof", "matched"),
        ):
            with self.subTest(tier=tier, pending=pending, profile=profile):
                test = dict(file=self.path, name=self.name, tier=tier, retier="pending" if pending else None)
                self.write("lib/tests/costs.json", dict(python=[test], rust=[]))
                self.attempt(profile={"TEST_COST": profile})
                self.assertEqual(self.query().data["guards"][0]["execution"], expected)

    def fate(self, *, tier="unit", pending=None, reached=True, left=(), started=True, replays=True, changed="lib/read.py", run=None):
        """The status of the two linked guards for a change to lib/read.py, and with RUN their results."""
        inventory = dict(python=[dict(file=self.path, name=self.name, tier=tier, retier=pending)], rust=[])
        file = (self.path, ["python3"], {"TEST_COST": "tool"}, self.root)
        kept = (*file[:2], {**file[2], "ITL_TESTS_LEFT_OUT": "\n".join(left)}, self.root)
        plan = evidence.planned(self.root, [changed], inventory, [file] if reached else [], [kept] if started else [], replays)
        rows = evidence.selection(self.root, plan, run)
        self.assertTrue(all(row["escape"] == self.key and set(map(type, row.values())) == {str} for row in rows))
        return [row["status"] for row in rows]

    def test_a_guard_that_a_run_leaves_out_has_a_reason_of_its_own(self):
        out = "file not reached"
        for facts, test, saved in ((dict(), "planned", "planned"), (dict(reached=False, started=False), out, "planned"), (dict(replays=False), "planned", out),
                                   (dict(left=[self.name]), "time filter", "planned"), (dict(left=["Example.other"]), "planned", "planned"),
                                   (dict(started=False), "time filter", "planned"),  # the file has no quick test at all
                                   (dict(tier="proof"), "other tier", "planned"), (dict(tier="proof", pending="pending"), "planned", "planned"),
                                   (dict(tier="timing", left=[self.name]), "other tier", "planned")):
            with self.subTest(facts):
                self.assertEqual(self.fate(**facts), [test, saved])
        self.assertEqual(self.fate(changed="lib/another.py"), [])
        # A guard line above the test starts nothing. The guard is related to the change, and still has not run.
        self.assertEqual(self.fate(changed=self.path, left=[self.name])[0], "time filter")

    def test_a_planned_guard_has_the_result_that_the_receipt_proves_and_no_better_one(self):
        run = SimpleNamespace(folder=self.folder, doc=self.doc)
        self.assertEqual(self.fate(run=run), ["matched", "matched"])
        self.assertEqual(self.fate(run=run, left=[self.name]), ["time filter", "matched"])  # an attempt of the same name proves nothing here
        failed = dict(exit=1, failed=1, cases=[dict(name=self.exact, status="failed")])
        for change, test in ((failed, "mismatch"), (dict(profile={"TEST_COST": "proof"}), "unavailable"), (dict(complete=False), "incomplete"),
                             (dict(cases=[]), "unavailable"), (dict(run="another"), "unavailable")):
            self.attempt(**change)
            with self.subTest(change):
                self.assertEqual(self.fate(run=run), [test, "matched"])
        self.attempt(**failed)
        self.attempt(2)
        self.assertEqual(self.fate(run=run)[0], "retry-only")
        self.doc["attempts"] = []
        self.assertEqual(self.fate(run=run)[0], "unavailable")
        self.doc["treeVerified"] = False
        self.assertEqual(self.fate(run=run), ["incomplete"] * 2)

    def test_a_rust_guard_needs_its_workspace_and_its_test_binary(self):
        text = f"// guards: {self.key}\n#[test]\nfn reads() {{}}\n"
        for file, target, commands, expected in (
            ("lib/tests/read.rs", "lib/tests/read.rs", {"cargo test": ["--test", "read"]}, "planned"),
            ("lib/tests/read.rs", "lib/tests/read.rs", {"cargo test": []}, "planned"),
            ("lib/tests/read.rs", "lib/tests/read.rs", {"cargo test": ["--test", "tiers"]}, "file not reached"),
            ("lib/tests/read.rs", "lib/tests/read.rs", {"cargo test (engine)": []}, "file not reached"),
            ("engine/cli/tests/read.rs", "engine/cli/tests/read.rs", {"cargo test (engine)": []}, "planned"),
        ):
            with self.subTest(target, commands=commands):
                (self.root / file).parent.mkdir(parents=True, exist_ok=True)
                (self.root / file).write_text(text)
                self.write(f"llm-dlc/regressions/{self.key}.json", dict(id=self.key, stage="review", symptom="refused", paths=["lib/read.rs"],
                           evidence="case.md", next="check", guards=[dict(selector=target + "::reads")]))
                runs = [(label, ["cargo", "test", *words], {"JVMCONTRACT_TEST_TIER": "tool"}, self.root) for label, words in commands.items()]
                for tier, status in (("tool", expected), ("proof", "other tier" if expected == "planned" else expected)):
                    inventory = dict(python=[], rust=[dict(file=file, name="reads", tier=tier)])
                    plan = evidence.planned(self.root, ["lib/read.rs"], inventory, runs, runs, True)
                    self.assertEqual([status for _, status in plan], [status])

    def test_the_quick_run_names_the_guards_it_left_out_and_never_fails_for_it(self):
        from build.checks import test_costs as tc
        self.enterContext(patch.multiple(tc, ROOT=self.root, changed_selection=lambda *_: (None, {self.path: "it changed"})))
        times = {self.path: dict.fromkeys((self.name, "Example.other"), [3.0] * 3)}
        self.enterContext(patch.object(tc.quick_tests, "times", return_value=times))
        self.enterContext(patch.object(tc.subprocess, "Popen", side_effect=AssertionError("asked the saved cases")))
        inventory = self.root / "lib/tests/costs.json"

        def quick(**options):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(tc.run_tier("default", inventory, self.root, changed=["lib/read.py"], evidence=(doc := {}), **options), 0)
            return out.getvalue(), doc

        rows = [dict(escape=self.key, selector=self.selector, status="time filter"),
                dict(escape=self.key, selector="replays/demo/case.json", status="file not reached")]
        said, doc = quick()
        self.assertEqual(doc["guardSelection"], rows)
        line = next(line for line in said.splitlines() if line.startswith("ITL test evidence "))
        self.assertEqual(json.loads(line.partition("evidence ")[2])["guardSelection"], rows)
        self.assertEqual(json.loads((self.folder.parent / doc["id"] / "run.json").read_text())["guardSelection"], rows)
        self.assertIn(f"  time filter: {self.selector}  ({self.key})\n", said)
        self.assertTrue(said.endswith("nothing to run for what changed\n"), said)
        for output in (said, quick(dry_run=True)[0]):
            self.assertIn(f"  time filter: {self.selector}  ({self.key})\n", output)
            self.assertIn("1 default-tier registrations", output)
            self.assertIn("1 unmatched (possibly stale)", output)
            self.assertIn("Filtered Python guards · 1 distinct", output)
            self.assertIn("recorded minimum · 'test_example.py'", output)
        # One guard can protect two records. Its minimum is exactly at the hypothetical ceiling.
        times[self.path][self.name] = [2, 1, 3]
        shared = [*rows, dict(rows[0], escape="esc-" + "b"*32)]
        with patch.object(evidence, "selection", return_value=shared):
            said, doc = quick()
        self.assertEqual(doc["guardSelection"], shared)
        self.assertIn("Filtered Python guards · 1 distinct", said)
        self.assertIn("recorded minimum · none", said)
        for part, name in ((evidence.escapes, "lookup"), (evidence, "selection")):  # before the run, and when its results are read
            with self.subTest(name), patch.object(part, name, side_effect=ValueError("a damaged record")):
                said, doc = quick()
                self.assertIn("not compared, ValueError: a damaged record", said)
                self.assertIn("Filtered Python guards · unknown", said)
                self.assertEqual((doc["result"], "guardSelection" in doc), ("clean-pass", False))
        with patch.object(evidence.escapes, "lookup", return_value=[]):
            self.assertEqual(quick()[1]["guardSelection"], [])  # nothing is linked. A guard that can't be found is something else
        row = dict(file=self.path, name=self.name, tier="unit")
        for tests_ in ([dict(row, name="Example.other")], [row, row]):
            self.write(inventory, dict(python=tests_, rust=[]))
            said, doc = quick()
            self.assertIn("not compared, ValueError: " + self.key, said)
            self.assertNotIn("guardSelection", doc)

    def test_unrelated_rows_cannot_hide_or_invalidate_the_selected_inventory(self):
        self.write("llm-dlc/regressions/esc-" + "9"*32 + ".json", dict(
            id="esc-" + "9"*32, stage="use", paths=["other.py"], symptom="bad", evidence="other", next="fix",
            guards=[dict(selector="test_missing.py::Missing.test")]))
        self.assertEqual(self.query(escape=self.key).code, 0)
        self.assertEqual(self.query().code, 1)
        self.assertFalse(tests.strategy(self.selector).data["issues"])
        inventory = self.root / "lib/tests/costs.json"
        doc = json.loads(inventory.read_bytes())
        doc["python"].append(dict(file=self.path, name="Other.test", tier="unit"))
        self.write(inventory, doc)
        for path in (self.path, "./" + self.path):
            self.assertEqual(tests.strategy(path).data["unreviewed"], 2)

        path = f"llm-dlc/regressions/{self.key}.json"
        record = json.loads((self.root / path).read_bytes())
        record.update(gap="JDK branch unconfirmed", settledBy="Observe the pinned JDK branch", owner="reader")
        for g in record["guards"]:
            g.update(claim="Reject a bad input", control="Accept a valid one",
                     demonstration=dict(kind="historical", evidence="proof.md#control", digest=g.get("digest")))
        self.write(path, record)
        self.assertFalse(self.compare(self.key).data["records"][0]["guards"][0]["demonstrated"])
        (self.root / "proof.md").write_text("# Control\n")
        matched = self.compare(self.key)
        self.assertEqual(matched.code, 0)
        self.assertTrue(all(g["demonstrated"] for g in matched.data["records"][0]["guards"]))
        self.assertIn("confirmation", matched.data["records"][0]["followUp"]["needs"])
        self.assertIn(record["settledBy"], cli.render(matched))

        none, broken, absent = ("esc-" + c * 32 for c in "89b")
        self.write(f"llm-dlc/regressions/{none}.json", dict(record, id=none, guards=[], settledBy="Find a usable guard"))
        keys = [self.key, broken, none, absent]
        shown = self.compare(*keys)
        self.assertEqual(shown.code, 1)
        self.assertEqual(shown.data["executions"], {"matched": 2, "unavailable": 1})
        self.assertEqual(shown.data["withoutGuards"], [broken, none])
        self.assertEqual(shown.data["missing"], [absent])
        short = cli.render(shown)
        for text in ("1 missing", "2 without linked guards", "1 unavailable", "--full"):
            self.assertIn(text, short)
        self.assertIn("Find a usable guard", cli.render(shown, full=True))
        output = []
        args = ["test", "compare", *keys, "--run", self.run, "--rev", self.rev, "--json"]
        self.assertEqual(cli.run(args, out=output.append), 1)
        self.assertEqual(json.loads(output[0]), shown.data)
        self.assertEqual(tests.compare(self.key, run=self.run, rev="").code, 1)
        with self.assertRaises(tests.Refused):
            tests.compare(self.selector, run=self.run, rev=self.rev)
        self.assertEqual((self.root / path).read_bytes(), json.dumps(record).encode())

        # Even a comparison with no usable guards must report shared receipt problems.
        with patch.object(evidence.default_run, "_out", return_value="read.py"):
            for change in (dict(tree="d"*40), dict(treeVerified=False), dict(result=""), dict(schema="old"), dict(id="other")):
                with self.subTest(change), patch.dict(self.doc, change):
                    empty = self.compare(none)
                    self.assertIn("problem", empty.data)
                    self.assertIn(empty.data["problem"], cli.render(empty))
        repeated = evidence.compare(self.root, [none, none], self.run, self.rev, None)
        self.assertEqual([r["id"] for r in repeated["records"]], [none])
        self.check_inventory_reads()


if __name__ == "__main__":
    unittest.main()
