"""Checks for source lint selection, process boundaries and the development manifest."""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [p for p in (str(ROOT), str(ROOT / "lib/tools")) if p not in sys.path[:2]]
from build.checks import source_lint, toolchains  # noqa: E402
from build.checks.cost_tier import cost  # noqa: E402
from factory import commands, run  # noqa: E402,F401
from factory.commands import lint, tools  # noqa: E402


class Lint(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(lint, "ROOT", self.root))
        self.enterContext(patch.object(tools, "ROOT", self.root))

    def put(self, name, data=""):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data)
        return path

    def cli(self, *args, code=0):
        out = []
        self.assertEqual(run.run([*args, "--json"], out=out.append, err=self.fail), code)
        return json.loads(out[0])

    def test_only_requested_checks_and_no_process_on_preview(self):
        self.put("file.py")
        self.put("a.toml", "bad =")
        self.put("lib/Cargo.toml")
        with patch.object(source_lint, "invoke", side_effect=AssertionError), patch.object(toolchains, "probe", side_effect=AssertionError):
            report = self.cli("lint", "file.py", "lib/Cargo.toml", "--dry-run")
            self.assertEqual(report["state"], "preview")
            self.assertEqual([c["targets"] for c in report["checks"]], [["file.py"], ["lib/Cargo.toml"], ["lib/Cargo.toml"]])
            result = self.cli("lint", "file.py", "a.toml", "--only", "toml", code=1)
            self.assertEqual(result["checks"][0]["findings"][0]["rule"], "TOML")
            self.assertEqual(len(result["checks"]), 1)
        # A genuine undefined name in the default or the body stays visible.
        for path in ("factory/commands/demo.py", "build/commands/demo.py"):
            self.put(path, '@command("demo")\ndef demo(word: "NAME" = missing):\n    return other\n')
            rows = [dict(path=path, rule="F821", line=line, column=col) for line, col in [(2, 17), (2, 25), (3, 12)]]
            self.assertEqual(list(source_lint.without_labels(rows, lambda name: (self.root / name).read_bytes())), rows[1:])
        for words in (["--changed", "file.py"], ["--from", "base", "file.py"], ["--only", "other"],
                      ["absent"], ["/etc"], ["../file.py"]):
            with self.subTest(words):
                self.assertEqual(run.run(["lint", *words], err=lambda _: None), 2)

    def test_changed_config_moves_and_deleted_files(self):
        self.put("a.py")
        self.put("b.py")
        (self.root / "link.py").symlink_to("a.py")
        self.put("verification/results/old/a.py")
        changes = {"a.py", "gone.py", "link.py", "engine/src/b.rs", "lib/src/a.rs", "lib/src/b.rs",
                   "verification/results/old/a.py", "ruff.toml"}
        with (patch.object(source_lint, "changes", return_value=changes) as scope,
              patch.object(source_lint, "tracked", return_value={"b.py", "other.toml"})):
            report = self.cli("lint", "--from", "base", "--dry-run")
            scope.assert_called_once_with(self.root, "base")
        self.assertEqual([c["targets"] for c in report["checks"]], [["a.py", "b.py"], ["engine/Cargo.toml", "lib/Cargo.toml"]])
        self.assertEqual(report["skipped"], ["gone.py", "link.py", "ruff.toml"])
        with patch.object(source_lint, "changes", return_value=set()):
            self.assertEqual(self.cli("lint", "--changed")["state"], "empty")

    def test_either_side_of_an_engine_move_selects_one_current_workspace(self):
        for folder in ("engine", "core/engine"):
            manifest = self.put(folder + "/Cargo.toml")
            for changed in ({"engine/src/a.rs"}, {"core/engine/Cargo.lock"},
                            {"engine/Cargo.toml", "core/engine/Cargo.toml"}, {"core/engine/cli/.clippy.toml"},
                            {"clippy-lint.toml"}):
                expected = [folder + "/Cargo.toml"]
                if "clippy-lint.toml" in changed:
                    expected.append("lib/Cargo.toml")
                with patch.object(source_lint, "changes", return_value=changed.copy()):
                    result = self.cli("lint", "--changed", "--only", "rust", "--dry-run")
                    self.assertEqual(result["checks"][0]["targets"], expected)
            manifest.unlink()
        self.assertIsNone(source_lint.workspace_of("core/engine-old/src/lib.rs"))
        self.assertIsNone(source_lint.workspace_of("other/engine/src/lib.rs"))
        self.put("engine/Cargo.toml")
        self.put("core/engine/Cargo.toml")
        with patch.object(source_lint, "invoke", side_effect=AssertionError), self.assertRaisesRegex(ValueError, "two engine"):
            source_lint.run(self.root, ["engine/Cargo.toml"], only="rust")

    def test_clippy_keeps_exact_findings_and_reports_stale_pins_in_either_layout(self):
        for folder in ("engine", "core/engine"):
            manifest = self.put(folder + "/Cargo.toml")
            self.put("clippy-lint.toml", f'[kept]\n"{folder}/src/a.rs" = ["len_zero", "never_loop"]\n'
                     '"core/other/src/a.rs" = ["manual_map"]\n')
            rows = [dict(reason="compiler-message", message=dict(level="warning", code=dict(code="clippy::" + rule),
                         message="warning", spans=[dict(is_primary=True, file_name="src/a.rs", line_start=n)]))
                    for n, rule in enumerate(("len_zero", "len_zero", "manual_map"), 1)]
            output = "\n".join(map(json.dumps, [*rows, dict(reason="build-finished", success=True)]))
            with patch.object(source_lint, "invoke", return_value=subprocess.CompletedProcess([], 0, output, "")) as invoke:
                check, = self.cli("lint", folder + "/Cargo.toml", "--only", "rust", code=1)["checks"]
            self.assertEqual(invoke.call_args.args[1][3], folder + "/Cargo.toml")
            self.assertEqual(check["kept"], 2)
            warning, stale = check["findings"]
            self.assertEqual((warning["path"], warning["rule"]), (folder + "/src/a.rs", "clippy::manual_map"))
            self.assertEqual(stale["rule"], "stale-entry")
            self.assertIn(folder + "/src/a.rs no longer has a finding of never_loop", stale["message"])
            manifest.unlink()

    def test_engine_dependencies_and_ruff_follow_the_manifest_even_with_a_forward(self):
        header = (ROOT / "toolchains.toml").read_text().split("[dependencies]")[0]
        config = self.put("toolchains.toml", header + '[dependencies]\nengine = ["engine/Cargo.toml", "engine/Cargo.lock"]\n')
        self.put("ruff.toml", (ROOT / "ruff.toml").read_text())

        def stale():
            return [row for row in source_lint.stale_paths(self.root) if "itl_catalog" in row["message"]]

        for folder in ("engine", "core/engine"):
            manifest = self.put(folder + "/Cargo.toml")
            self.assertEqual(len(stale()), 1)
            self.put(folder + "/python/itl_catalog.py")
            self.assertFalse(stale())
            with self.assertRaisesRegex(ValueError, folder + "/Cargo.lock"):
                toolchains.read(self.root)
            self.put(folder + "/Cargo.lock")
            doc, source = toolchains.snapshot(self.root)
            self.assertEqual(doc["dependencies"]["engine"], [folder + "/Cargo.toml", folder + "/Cargo.lock"])
            self.assertEqual(source["sha256"], hashlib.sha256(config.read_bytes()).hexdigest())
            if folder == "engine":
                manifest.unlink()  # The old lock and import route remain.
        old = self.put("engine/Cargo.toml")
        with self.assertRaisesRegex(ValueError, "two engine"):
            toolchains.read(self.root)
        old.unlink()
        old.symlink_to(manifest)
        with self.assertRaisesRegex(ValueError, "regular engine manifest"):
            toolchains.read(self.root)

    def test_broad_scopes_leave_out_what_ruff_excludes_and_a_named_file_is_read(self):
        self.put("ruff.toml", 'extend-exclude = ["saved/study"]')
        for name in ("a.py", "saved/study/b.py", "saved/study/c.toml", "saved/studying.py"):
            self.put(name)
        with patch.object(source_lint, "tracked", return_value={"a.py", "saved/study/b.py", "saved/study/c.toml", "saved/studying.py"}):
            for scope, python in (((), ["a.py", "saved/studying.py"]), (("saved",), ["saved/studying.py"])):
                checks = self.cli("lint", *scope, "--dry-run")["checks"]
                self.assertEqual([c["targets"] for c in checks], [python, ["saved/study/c.toml"]])
        self.assertEqual(self.cli("lint", "saved/study/b.py", "--dry-run")["checks"][0]["targets"], ["saved/study/b.py"])
        with patch.object(source_lint, "changes", return_value={"a.py", "saved/study/b.py"}):
            self.assertEqual(self.cli("lint", "--changed", "--dry-run")["checks"][0]["targets"], ["a.py"])
        for wrong in ('extend-exclude = ["saved/*"]', "extend-exclude = 1", "bad ="):
            self.put("ruff.toml", wrong)
            with self.subTest(wrong):
                self.assertEqual(run.run(["lint", "a.py"], err=lambda _: None), 3)
        self.put("elsewhere.toml", 'extend-exclude = ["saved/study"]')
        (self.root / "ruff.toml").unlink()
        (self.root / "ruff.toml").symlink_to("elsewhere.toml")
        self.assertEqual(run.run(["lint", "a.py", "--dry-run"], err=lambda _: None), 3)

    def test_clippy_takes_its_rules_and_the_kept_findings_from_one_file(self):
        self.put("lib/Cargo.toml")
        self.put("clippy-lint.toml", 'allow = ["type_complexity"]\n[kept]\n"lib/a.rs" = ["len_zero", "never_loop"]\n"engine/b.rs" = ["precedence"]\n')
        found = [("a.rs", "len_zero"), ("a.rs", "manual_map"), ("c.rs", "len_zero")]
        rows = [dict(reason="compiler-message", target={}, message=dict(level="warning", message="m", code=dict(code="clippy::" + rule),
                spans=[dict(is_primary=True, file_name=name, line_start=1, column_start=1)])) for name, rule in found]
        output = "\n".join(map(json.dumps, [*rows, dict(reason="build-finished", success=True)]))
        with patch.object(source_lint, "invoke", return_value=subprocess.CompletedProcess([], 0, output, "")) as invoke:
            check, = self.cli("lint", "lib/Cargo.toml", "--only", "rust", code=1)["checks"]
            self.assertEqual(invoke.call_args.args[1][-3:], ["--", "--cap-lints=warn", "-Aclippy::type_complexity"])
        self.assertEqual([(f["path"], f["rule"]) for f in check["findings"]],
                         [("lib/a.rs", "clippy::manual_map"), ("lib/c.rs", "clippy::len_zero"), ("clippy-lint.toml", "stale-entry")])
        self.assertEqual(check["kept"], 1)
        self.assertIn("lib/a.rs no longer has a finding of never_loop", check["findings"][-1]["message"])
        with patch.object(source_lint, "changes", return_value={"clippy-lint.toml"}):
            targets = {c["language"]: c["targets"] for c in self.cli("lint", "--changed", "--dry-run")["checks"]}
        self.assertEqual(targets["rust"], ["engine/Cargo.toml", "lib/Cargo.toml"])
        for wrong in ("allow = [1]", 'allow = ["clippy::len_zero"]', "other = 1", "kept = 1", "bad ="):
            self.put("clippy-lint.toml", wrong)
            with self.subTest(wrong):
                self.assertIn("clippy-lint.toml", self.cli("lint", "lib/Cargo.toml", "--only", "rust", code=3)["checks"][0]["problems"][0]["reason"])

    def test_a_setting_for_a_path_that_moved_is_a_finding(self):
        self.put("ruff.toml", """extend-exclude = ["saved", "old/study"]
[per-file-target-version]
"jobs/a.py" = "py312"
"jobs/moved.py" = "py312"
[lint.per-file-ignores]
"cases/[0-9]*/**" = ["F401"]
"studies/*/**" = ["F401"]
""")
        for name in ("a.py", "saved/b.py", "jobs/a.py", "cases/12-x/c.py"):
            self.put(name)
        with (patch.object(toolchains, "ruff", return_value="ruff"),
              patch.object(source_lint, "invoke", return_value=subprocess.CompletedProcess([], 0, "[]", ""))):
            found = self.cli("lint", "a.py", code=1)["checks"][0]["findings"]
        self.assertEqual([(f["path"], f["rule"], f["message"].split(" matches ")[1].split(". ")[0]) for f in found],
                         [("ruff.toml", "stale-path", name) for name in ("old/study", "jobs/moved.py", "studies/*/**")])
        self.assertEqual(source_lint.stale_paths(ROOT), [])

    def test_reports_keep_partial_findings_when_another_tool_fails(self):
        self.put("ruff.toml")
        self.put("file.py")
        self.put("lib/Cargo.toml", "title = [1,2]")
        self.put("other.toml", "bad = 1\nbad = 2")
        seen = []

        def invoke(root, argv):
            seen.append(argv)
            return subprocess.CompletedProcess(argv, 0, "truncated", "")

        with patch.object(toolchains, "ruff", side_effect=OSError("missing Ruff")), patch.object(source_lint, "invoke", invoke):
            result = self.cli("lint", "file.py", "lib/Cargo.toml", "other.toml", code=3)
        python, toml, rust = result["checks"]
        self.assertEqual(python["problems"][0]["reason"], "missing Ruff")
        self.assertEqual(toml["findings"][0]["line"], 2)
        self.assertEqual(rust["checked"], 0)
        self.assertTrue(rust["problems"])
        self.assertIn("--offline", seen[0])
        self.assertIn("--locked", seen[0])
        self.assertIn("--all-targets", seen[0])
        self.assertEqual(seen[0][-2:], ["--", "--cap-lints=warn"])

    @cost("tool")
    def test_install_is_pinned_and_scoped_then_the_real_cli_reads_a_standin(self):
        self.enterContext(patch.dict(os.environ, XDG_DATA_HOME=str(self.root / "state")))
        self.enterContext(patch.object(toolchains.platform, "machine", return_value="x86_64"))
        self.enterContext(patch.object(sys, "platform", "linux"))
        self.put("file.py", "import os\n")
        self.put("ruff.toml")
        wheel = self.root / "fixture.whl"
        with zipfile.ZipFile(wheel, "w") as archive:
            archive.writestr("ruff-1.2.3.data/scripts/ruff", """#!/usr/bin/env python3
import sys, json
if sys.argv[1:] == ["--version"]:
    print("ruff 1.2.3")
    sys.exit(0)
assert "--no-fix" in sys.argv and "--no-cache" in sys.argv
assert sys.argv[-2:] == ["--", "file.py"]
print(json.dumps([dict(filename="file.py", code="F401", message="unused", location=dict(row=1,column=1))]))
sys.exit(1)
""")
        digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
        self.put("toolchains.toml", f'''schema = "itl-toolchains/v2"
[groups]
lint = ["ruff"]
[dependencies]
lint = ["ruff.toml"]
[tools.ruff]
installer = "python-wheel"
exact = "1.2.3"
[tools.ruff.linux-x86_64]
url = "https://files.pythonhosted.org/test.whl"
sha256 = "{digest}"
readiness = "{'1'*64}"
''')
        installed = self.cli("tools", "install", "ruff", "--wheel", str(wheel))
        self.assertTrue(Path(installed["path"]).is_relative_to(self.root / "state"))
        self.assertEqual(subprocess.check_output([installed["path"], "--version"], text=True), "ruff 1.2.3\n")
        self.assertEqual(self.cli("tools", "lint")["tools"][0]["version"], "1.2.3")
        manifest = self.root / "toolchains.toml"
        original = manifest.read_text()
        manifest.write_text(original.replace('exact = "1.2.3"', 'exact = "1.2.4"'))
        with patch.dict(os.environ, PATH=str(Path(installed["path"]).parent) + os.pathsep + os.environ["PATH"]):
            drift = self.cli("tools", "show", "ruff", code=3)["tools"][0]
        self.assertEqual((drift["version"], drift["state"], drift["requirement"]["exact"]), ("1.2.3", "drift", "1.2.4"))
        manifest.write_text(original)
        result = self.cli("lint", "file.py", code=1)
        self.assertEqual(result["checks"][0]["findings"][0]["rule"], "F401")
        wheel.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            toolchains.install(self.root, wheel)
        self.assertEqual(self.cli("tools", "lint")["tools"][0]["state"], "ok")

    @cost("tool")
    def test_isolated_nextest_installations(self):
        data = self.root / "state"
        self.enterContext(patch.dict(os.environ, XDG_DATA_HOME=str(data)))
        self.enterContext(patch.object(toolchains, "supported", return_value=True))
        doc = toolchains.read(ROOT)
        template = (ROOT / "toolchains.toml").read_text().split("[dependencies]")[0] + "[dependencies]\ntesting = []\n"
        spec = doc["tools"]["nextest"]

        def workspace(label, version, reported):
            root = self.root / label
            root.mkdir()
            archive = root / "input.tar.gz"
            script = f'#!/bin/sh\n[ "$*" = "nextest --version" ] || exit 1\necho "cargo-nextest {reported} (fixture)"\n'.encode()
            with tarfile.open(archive, "w:gz") as tar:
                member = tarfile.TarInfo("cargo-nextest")
                member.size = len(script)
                tar.addfile(member, io.BytesIO(script))
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            (root / "toolchains.toml").write_text(template.replace(spec["exact"], version)
                                                   .replace(spec[toolchains.PLATFORM]["sha256"], digest))
            return root, archive

        first, one = workspace("one", "1.0.0", "1.0.0")
        second, two = workspace("two", "2.0.0", "2.0.0")
        wrong, bad = workspace("bad", "2.0.0", "2.0.0-rc1")
        with patch.object(tools, "ROOT", first):
            preview = self.cli("tools", "install", "nextest", "--dry-run")
            self.assertFalse(data.exists())
            installed = self.cli("tools", "install", "nextest", "--archive", str(one))
        old = Path(installed["path"])
        self.assertEqual(preview["path"], str(old))
        self.assertIn("cargo-nextest 1.0.0", subprocess.check_output([old, "nextest", "--version"], text=True))
        inode = old.stat().st_ino
        new = toolchains.install(second, name="nextest", archive=two)
        self.assertNotEqual(new["path"], str(old))
        self.assertEqual(toolchains.check(first, tool="nextest")["tools"][0]["version"], "1.0.0")
        self.assertEqual(toolchains.check(second, tool="nextest")["tools"][0]["version"], "2.0.0")
        self.assertEqual(toolchains.install(first, name="nextest", archive=one)["state"], "verified")
        self.assertEqual(old.stat().st_ino, inode)
        with self.assertRaisesRegex(ValueError, "version check"):
            toolchains.install(wrong, name="nextest", archive=bad)
        self.assertFalse(Path(toolchains.plan(wrong, "nextest")["path"]).parent.exists())
        old.write_text("damaged")
        with patch.object(toolchains.subprocess, "run", side_effect=AssertionError):
            self.assertEqual(toolchains.check(first, tool="nextest")["tools"][0]["state"], "unavailable")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                toolchains.install(first, name="nextest")
        with self.assertRaisesRegex(ValueError, "outside Factory"):
            toolchains.install(first, name="python")

    @cost("tool")
    def test_sync_uses_only_prepared_inputs_and_keeps_external_tools_manual(self):
        import readiness
        from unittest.mock import Mock

        state = self.root / "state"
        self.enterContext(patch.dict(os.environ, XDG_DATA_HOME=str(state), RUFF_VIEW=""))
        self.enterContext(patch.object(toolchains, "supported", return_value=True))
        self.enterContext(patch.object(toolchains.shutil, "which", return_value=None))
        local = Mock()
        local.bundle.return_value = self.root / "bundle"
        self.enterContext(patch.object(toolchains, "readiness_store", return_value=local))
        wheel = self.put("bundle/ruff.whl")
        with zipfile.ZipFile(wheel, "w") as archive:
            archive.writestr("ruff-1.2.3.data/scripts/ruff", "#!/bin/sh\necho ruff 1.2.3\n")
        digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
        pin = toolchains.read(ROOT)["tools"]["ruff"][toolchains.PLATFORM]
        operation = json.loads((ROOT / "verification/readiness" / (pin["readiness"] + ".json")).read_text())
        operation["describes"]["version"] = "1.2.3"
        operation["pinned"][0].update(sha256=digest, url="https://files.pythonhosted.org/test.whl")
        key = readiness.key(operation)
        request = self.put(f"verification/readiness/{key}.json", json.dumps(operation))
        self.put("toolchains.toml", f'''schema = "itl-toolchains/v2"
[groups]
lint = ["ruff"]
other = ["ruff", "git"]
[dependencies]
lint = []
[tools.git]
installer = "system"
exact = "1.2.3"
[tools.ruff]
installer = "python-wheel"
exact = "1.2.3"
[tools.ruff.linux-x86_64]
url = "https://files.pythonhosted.org/test.whl"
sha256 = "{digest}"
readiness = "{key}"
''')
        with self.assertRaises(ValueError):
            toolchains.sync(self.root, ["lint", "unknown"])
        local.check.assert_not_called()
        for status, action in (("waiting", "wait"), ("failed", "blocked")):
            local.check.return_value = dict(state=status, why="fixture")
            row = self.cli("tools", "sync", "lint", code=3)["tools"][0]
            self.assertEqual((row["action"], row["readiness"]), (action, key))
        local.bundle.assert_not_called()
        local.check.return_value = dict(state="satisfied")
        with patch.object(toolchains.subprocess, "run", side_effect=AssertionError):
            preview = self.cli("tools", "sync", "lint", "lint", "--dry-run")
            self.assertEqual([r["action"] for r in preview["tools"]], ["install"])
            self.assertFalse(preview["ok"])
            request.write_text(json.dumps(dict(operation, level="other")))
            self.assertIn("does not match", self.cli("tools", "sync", "lint", code=3)["tools"][0]["reason"])
            request.write_text(json.dumps(operation))
            good = wheel.read_bytes()
            wheel.write_bytes(b"damaged")
            self.assertIn("SHA-256", self.cli("tools", "sync", "lint", code=3)["tools"][0]["reason"])
            wheel.write_bytes(good)
        self.assertFalse(state.exists())
        with patch.dict(os.environ, RUFF_VIEW=str(wheel.parent)), patch.object(toolchains, "readiness_store", side_effect=AssertionError):
            report = self.cli("tools", "sync", "lint", "other", code=3)
        self.assertEqual([r["action"] for r in report["tools"]], ["installed", "manual"])
        path = report["tools"][0]["path"]
        self.assertEqual(subprocess.check_output([path, "--version"], text=True).strip(), "ruff 1.2.3")
        wheel.unlink()
        self.assertEqual(self.cli("tools", "sync", "lint")["tools"][0]["action"], "keep")

    def test_release_previews_round_trip_the_pin_without_writes(self):
        import readiness
        from build.checks import tool_updates

        manifest = (ROOT / "toolchains.toml").read_text().split("[dependencies]")[0] + "[dependencies]\nlint = []\n"
        original = toolchains.read(ROOT)["tools"]
        platform = toolchains.PLATFORM
        for name in toolchains.MANAGED:
            key = original[name][platform]["readiness"]
            path = f"verification/readiness/{key}.json"
            self.put(path, (ROOT / path).read_text())
        self.enterContext(patch.object(toolchains.subprocess, "run", side_effect=AssertionError))
        self.enterContext(patch.object(toolchains, "readiness_store", side_effect=AssertionError))
        self.enterContext(patch.object(toolchains, "store", side_effect=AssertionError))

        def files():
            return {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

        for name in ("ruff", "nextest"):
            current = original[name]
            pin = current[platform]
            old = current["exact"]
            version = old.rsplit(".", 1)[0] + "." + str(int(old.split(".")[-1]) + 1)
            url = pin["url"].replace(old, version)
            cmd = ["tools", "upgrade", name, version, "--sha256", "a" * 64]
            if name == "ruff":
                cmd += ["--url", url]
            self.put("toolchains.toml", manifest)
            before = files()
            change = self.cli(*cmd)
            self.assertEqual(before, files())
            new = change["proposed"][platform]
            self.assertEqual(change["current"], current)
            self.assertEqual(change["request"], "submit")
            self.assertEqual(new["url"], url)
            self.assertEqual(readiness.key(change["operation"]), new["readiness"])
            self.assertFalse(readiness.problems(change["operation"]))
            self.assertNotEqual(change["previousPath"], change["proposedPath"])
            self.assertEqual(change["groups"], ["lint" if name == "ruff" else "testing"])
            pending = self.put(change["requestPath"], json.dumps(change["operation"]))
            self.assertEqual(self.cli(*cmd)["request"], "reuse")
            updated = manifest.replace(f'exact = "{old}"', f'exact = "{version}"')
            for field, value in pin.items():
                updated = updated.replace(value, new[field])
            self.put("toolchains.toml", updated)
            before = files()
            reverse = self.cli("tools", "rollback", name, pin["readiness"])
            self.assertEqual(reverse["proposed"], current)
            self.assertEqual(reverse["proposedPath"], change["previousPath"])
            self.assertEqual(reverse["request"], "reuse")
            self.assertEqual(before, files())
            pending.write_text(json.dumps(dict(change["operation"], level="other")))
            with self.assertRaisesRegex(ValueError, "does not match"):
                tool_updates.preview(self.root, name, rollback=pin["readiness"])
            pending.unlink()

        self.put("toolchains.toml", manifest)
        key = original["nextest"][platform]["readiness"]
        for kwargs in (dict(rollback="../bad"), dict(rollback=key), dict(version="latest"),
                       dict(version="0.0.1"), dict(version="99.0.0", sha256="bad"),
                       dict(version="99.0.0", sha256="b" * 64, url=original["ruff"][platform]["url"])):
            with self.assertRaises(ValueError):
                tool_updates.preview(self.root, "ruff", **kwargs)
        with self.assertRaisesRegex(ValueError, "outside Factory"):
            tool_updates.preview(self.root, "git", version="99.0.0")
        with self.assertRaises(FileNotFoundError):
            tool_updates.preview(self.root, "ruff", rollback="b" * 64)

    def test_plugin_tools_bind_declarations_without_attaching_providers(self):
        from engine.python import itl_plugins
        from build.checks import plugin_tools

        self.enterContext(patch.object(tools, "ROOT", ROOT))
        self.enterContext(patch.object(itl_plugins.Catalog, "attach", side_effect=AssertionError))
        self.enterContext(patch.object(toolchains.subprocess, "run", side_effect=AssertionError))
        probe = self.enterContext(patch.object(toolchains, "probe", side_effect=AssertionError))
        java = ["tools", "plugin", "--interface", "loop-review/v1", "--project", "java"]
        preview = self.cli(*java, "--operation", "compare", "--pins-only")
        provider = preview["providers"][0]
        self.assertEqual((provider["id"], provider["selectedBy"]), ("java.run-review", "project binding"))
        self.assertEqual([r["for"] for r in provider["external"]], [["compare"]])
        self.assertEqual(provider["external"][0]["state"], "pin-only")
        self.assertIsNone(preview["tools"]["python"]["observation"])
        for source in (preview["catalog"], preview["toolchains"], provider["manifest"], provider["contract"]):
            self.assertEqual(source["sha256"], hashlib.sha256((ROOT / source["path"]).read_bytes()).hexdigest())
        with self.assertRaisesRegex(ValueError, "no operation"):
            plugin_tools.check(ROOT, "harness.codex", operation="execute")
        with self.assertRaisesRegex(ValueError, "not listed"):
            plugin_tools.check(ROOT, "harness.unknown")
        probe.assert_not_called()
        probe.side_effect = None
        probe.return_value = dict(version=preview["tools"]["python"]["pin"]["exact"], state="ok", path="/fixture/python")
        report = self.cli("tools", "plugin")
        self.assertEqual({r["id"] for r in report["providers"]}, set(itl_plugins.load(ROOT).providers))
        probe.assert_called_once_with("python", preview["tools"]["python"]["pin"])
        self.assertEqual(report["tools"]["python"]["observation"]["path"], "/fixture/python")
        rows = self.cli(*java, "--operation", "catalog")["providers"][0]["external"]
        self.assertEqual([(r["name"], r["state"]) for r in rows], [("python", "ok")])
        probe.return_value = dict(version="3.12.1", state="drift")
        drift = self.cli("tools", "plugin", "harness.codex", code=3)["providers"][0]["external"][0]
        self.assertEqual((drift["state"], drift["localMatches"]), ("drift", True))
        probe.return_value = dict(state="missing")
        self.assertFalse(self.cli(*java, code=3)["ok"])

    def test_plugin_tools_reject_unmapped_and_conflicting_requirements_before_dispatch(self):
        self.put(".itl/plugins.toml", '''schema = "itl-plugins/v1"
[interfaces."reader/v1"]
contract = "reader.toml"
[providers."demo.reader"]
manifest = "component.toml"
''')
        self.put("reader.toml", '''schema = "itl-interface/v1"
id = "reader/v1"
summary = "Review records."
operations = ["list", "compare"]
''')
        self.put("component.toml", '''schema = "itl-component/v1"
id = "demo.reader"
owner = "example"
version = "1.0.0"
provides = ["reader/v1"]
public = ["not_imported.review"]
[[external]]
name = "python"
version = ">=3.9,<3.11"
for = ["list"]
optional = false
on_missing = "unavailable"
[[external]]
name = "not-a-command"
for = ["compare"]
optional = false
on_missing = "unavailable"
''')
        text = (ROOT / "toolchains.toml").read_text().split("[dependencies]")[0]
        self.put("toolchains.toml", text + "[dependencies]\nlint = []\n")
        with patch.object(toolchains, "probe", side_effect=AssertionError):
            report = self.cli("tools", "plugin", "demo.reader", "--pins-only", code=3)
            self.assertEqual([item["state"] for item in report["providers"][0]["external"]], ["pin-conflict", "unpinned"])
            current = self.cli("tools", "plugin", "demo.reader", "--operation", "compare", code=3)
            self.assertEqual(current["tools"], {})
            with (self.root / ".itl/plugins.toml").open("a") as stream:
                stream.write('[providers."demo.broken"]\nmanifest = "missing.toml"\n')
            scoped = self.cli("tools", "plugin", "demo.reader", "--operation", "compare", code=3)
            self.assertEqual(scoped["providers"], current["providers"])
            from build.checks import plugin_tools
            with self.assertRaisesRegex(ValueError, "missing.toml"):
                plugin_tools.check(self.root, pins_only=True)
            path = self.root / "component.toml"
            path.write_text(path.read_text().replace('for = ["compare"]', 'for = ["unknown"]'))
            with self.assertRaisesRegex(ValueError, "unknown operation"):
                plugin_tools.check(self.root, "demo.reader", pins_only=True)

    def test_provider_inventory_scopes_interfaces_and_probes(self):
        from engine.python import itl_plugins
        from build.checks import plugin_tools

        self.put(".itl/plugins.toml", '''schema = "itl-plugins/v1"
[interfaces."preview/v1"]
contract = "preview.toml"
[interfaces."render/v1"]
contract = "render.toml"
[providers."demo.reader"]
manifest = "component.toml"
''')
        for name in ("preview", "render"):
            self.put(name + ".toml", f'''schema = "itl-interface/v1"
id = "{name}/v1"
summary = "Test interface"
operations = ["inspect", "{name}"]
''')
        manifest = self.put("component.toml", '''schema = "itl-component/v1"
id = "demo.reader"
owner = "example"
version = "1.0.0"
provides = ["preview/v1", "render/v1"]
public = ["not_imported.reader"]
[[external]]
name = "python"
version = ">=3.11"
for = ["preview", "inspect", "render"]
optional = false
on_missing = "unavailable"
[[external]]
name = "git"
version = ">=2.0"
for = ["render"]
optional = true
on_missing = "reduced"
''')
        text = (ROOT / "toolchains.toml").read_text().split("[dependencies]")[0]
        self.put("toolchains.toml", text + "[dependencies]\nlint = []\n")
        self.enterContext(patch.object(itl_plugins.Catalog, "attach", side_effect=AssertionError))
        cmd = ("tools", "plugin", "demo.reader")
        with patch.object(toolchains, "probe", side_effect=AssertionError):
            both = self.cli(*cmd, "--pins-only")
            self.assertEqual([r["interface"] for r in both["providers"]], ["preview/v1", "render/v1"])
            self.assertEqual([r["operations"] for r in both["providers"]], [["inspect", "preview"], ["inspect", "render"]])
            single = self.cli(*cmd, "--interface", "preview/v1", "--pins-only")
            self.assertEqual(single["providers"], both["providers"][:1])
            self.assertEqual(list(single["tools"]), ["python"])
            with self.assertRaisesRegex(ValueError, "no operation"):
                plugin_tools.check(self.root, "demo.reader", operation="absent", all_interfaces=True)
            with self.assertRaisesRegex(ValueError, "choose one with an interface"):
                itl_plugins.load(self.root).resolve("demo.reader")

        def observe(name, spec):
            return dict(state="ok", version=spec["exact"]) if name == "python" else git

        with patch.object(toolchains, "probe", side_effect=observe) as probe:
            shared = self.cli(*cmd, "--operation", "inspect")
            self.assertEqual([r["operations"] for r in shared["providers"]], [["inspect"], ["inspect"]])
            self.assertEqual(probe.call_count, 1)
            self.assertEqual(probe.call_args.args[0], "python")
            git = dict(state="missing")
            reduced = self.cli(*cmd, "--operation", "render")
            self.assertEqual(len(reduced["providers"]), 1)
            self.assertFalse(reduced["providers"][0]["external"][1]["blocking"])
            for git, expected in ((dict(state="unavailable"), "unavailable"),
                                  (dict(state="drift", version="1.9.9"), "incompatible"),
                                  (dict(state="drift", version="2.10.0"), "drift")):
                item = self.cli(*cmd, code=3)["providers"][1]["external"][1]
                self.assertEqual((item["state"], item["blocking"]), (expected, True))
            manifest.write_text(manifest.read_text().replace(">=2.0", "<1.0"))
            probe.reset_mock()
            conflict = self.cli(*cmd, "--pins-only", code=3)
            self.assertEqual(conflict["providers"][1]["external"][1]["state"], "pin-conflict")
            probe.assert_not_called()

    def test_manifest_rejects_bad_fields_and_matches_readiness(self):
        doc = toolchains.read(ROOT)
        for name in toolchains.MANAGED:
            info = toolchains.plan(ROOT, name) if toolchains.supported() else None
            if info:
                with patch.dict(os.environ, {toolchains.VIEWS[name][0]: str(self.root)}):
                    self.put(toolchains.VIEWS[name][1])
                    self.assertEqual(toolchains.prepared(ROOT, info)[0]["state"], "satisfied")
        pin = doc["tools"]["ruff"][toolchains.PLATFORM]
        operation = json.loads((ROOT / "verification/readiness" / (pin["readiness"] + ".json")).read_text())
        self.assertEqual(operation["pinned"], [dict(path="ruff.whl", url=pin["url"], sha256=pin["sha256"])])
        self.assertEqual(operation["describes"]["version"], doc["tools"]["ruff"]["exact"])
        for spec, version, ok in [({"major": 25}, "25.0.1", True), ({"minimum": "3.11"}, "3.9.4", False),
                                  ({"exact": "1.2.0"}, "1.2.1", False), ({"minimum": "1.2.0"}, "1.2", True)]:
            self.assertEqual(toolchains.matches(spec, version), ok)
        self.put("toolchains.toml", 'schema = "itl-toolchains/v2"\nunknown = true\n')
        result = self.cli("lint", "toolchains.toml", code=1)
        self.assertEqual(result["checks"][0]["findings"][0]["rule"], "toolchains")
        text = (ROOT / "toolchains.toml").read_text()
        for key, value in (("installer", "unknown"), ("minimum", "999.0"), ("exact", "latest")):
            site = f'{key} = "{doc["tools"]["python"][key]}"'
            self.put("toolchains.toml", text.replace(site, f'{key} = "{value}"', 1))
            with self.assertRaises(ValueError):
                toolchains.read(self.root)
        self.assertEqual(toolchains.verdict({"exact": "1.2.3"}, "1.2.3rc1"), "drift")
        self.assertEqual(toolchains.verdict({"exact": "1.2.3"}, "unknown"), "unavailable")
        fake = self.put("versions/2.1.358", "fixture")
        with (patch.object(toolchains.subprocess, "run", side_effect=AssertionError),
              patch.object(toolchains.shutil, "which", return_value=str(fake))):
            self.assertEqual(toolchains.probe("claude", doc["tools"]["claude"])["version"], fake.name)
            self.assertEqual(toolchains.probe("codex", doc["tools"]["codex"])["state"], "unavailable")
            self.assertEqual(toolchains.probe("agy", doc["tools"]["agy"])["state"], "drift")

    @cost("tool")
    def test_git_checkout_and_nul_delimited_paths(self):
        def git(*args):
            subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)
        git("init")
        self.put("example/config file.toml", "x = true")
        self.put("example/untracked.toml", "x =")
        git("add", "example/config file.toml")
        self.assertEqual(self.cli("lint", "example")["checks"][0]["targets"], ["example/config file.toml"])
        self.assertEqual(run.run(["lint", "--changed"], err=lambda _: None), 3)
