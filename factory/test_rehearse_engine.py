"""Offline controls for an unchanged move and a candidate with edits to its paths."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.services import rehearse_engine as move, rehearse_move  # noqa: E402
from cost_tier import cost  # noqa: E402


def fixture(folder):
    return f'PAGE = "{folder}/install.md"\ncheckout = ["sparse-checkout", "set", "{folder}"]\n'


def instructions(folder):
    return f"git sparse-checkout set {folder}\ncargo install --locked --path {folder}/cli\n"


class RehearseEngine(unittest.TestCase):
    def test_release_inputs_are_read_as_data_and_all_four_routes_matter(self):
        folder = "core/engine"
        script = "raise RuntimeError()\n" + fixture(folder)
        self.assertFalse(move.release_paths(folder, script, instructions(folder)))
        self.assertEqual(len(move.release_paths(folder, fixture("engine"), instructions("engine"))), 4)
        for index in (0, 1):
            with self.subTest(index=index):
                partial = script.splitlines()
                partial[index+1] = fixture("engine").splitlines()[index]
                self.assertEqual(len(move.release_paths(folder, "\n".join(partial), instructions(folder))), 1)
                self.assertEqual(len(move.release_paths(folder, script, instructions(folder).splitlines()[index])), 1)

    def test_an_external_input_stays_at_the_repository_root(self):
        src = {"cli/tests/a.rs": 'include_str!("../../../.itl/events/a.toml"); include_bytes!("../guide.md");'}
        paths = {".itl/events/a.toml", "engine/cli/guide.md", "core/engine/cli/guide.md"}
        self.assertEqual(move.missing_includes("engine", src, paths), [])
        self.assertEqual(move.missing_includes("core/engine", src, paths), ["cli/tests/a.rs needs core/.itl/events/a.toml"])
        self.assertEqual(move.missing_includes("engine", src, paths - {"engine/cli/guide.md"}),
                         ["cli/tests/a.rs needs engine/cli/guide.md"])

    @cost("tool")
    def test_unedited_and_proposed_moves_use_the_pinned_files_and_actual_cargo(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            git = rehearse_move.git
            git(root, "init", "-q")

            def put(path, text):
                file = root / path
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(text)

            def save(parent=None):
                git(root, "add", "-A")
                args = ["-p", parent] if parent else []
                return git(root, "commit-tree", git(root, "write-tree"), "-m", "fixture", *args)

            put(".gitignore", "target/\n__pycache__/\n")
            put("engine/install.md", instructions("engine"))
            put("engine/release-test/release_test.py", fixture("engine"))
            put("engine/python/itl.py", "value = 1")
            manifest = '[package]\nversion = "0.0.0"\nedition = "2021"\nname = '
            put("engine/Cargo.toml", manifest + '"itl-engine"\n[workspace]\nmembers = ["sha"]\n'
                '[dependencies]\nitl-sha = { path = "sha" }\n[features]\ndefault = ["host"]\nhost = []\n')
            put("engine/src/lib.rs", "")
            put("engine/sha/Cargo.toml", manifest + '"itl-sha"\n')
            put("engine/sha/src/lib.rs", "")
            subprocess.run(["cargo", "generate-lockfile", "--offline"], cwd=root / "engine", check=True, capture_output=True)
            base = save()
            (root / "core").mkdir()
            (root / "engine").rename(root / "core/engine")
            put("core/engine/install.md", instructions("core/engine"))
            put("core/engine/release-test/release_test.py", fixture("core/engine"))
            put("engine/python/compat.py", "# old entry point")
            candidate = save(base)
            put("core/engine/python/itl.py", "value = 2")
            changed = save(base)
            put("core/engine/python/itl.py", "value = 1")

            def tampered(path, change):
                file = root / path
                before = file.read_bytes() if file.exists() else None
                change(file)
                made = save(base)
                file.unlink(missing_ok=True)
                if before is not None:
                    file.write_bytes(before)
                return made

            def appended(text):
                return lambda file: file.write_text(file.read_text() + text)

            broken = {
                "same workspace files": tampered("core/engine/python/itl.py", Path.unlink),
                "same Cargo metadata": tampered("core/engine/sha/Cargo.toml", appended('description = "other"\n')),
                "crate boundaries after": tampered("core/engine/Cargo.toml", appended("extra = []\n")),
                "literal Rust includes after": tampered("core/engine/src/lib.rs", appended('const A: &str = include_str!("gone");')),
                "all source visible and output ignored": tampered(".gitignore", appended("install.md\n"))}
            linked = tampered("engine/python/linked.py", lambda file: file.symlink_to("../../core/engine/python/itl.py"))
            put("engine/Cargo.toml", "[workspace]")
            duplicate = save(base)

            # Only the two crates of this stand-in exist. Model the upgraded reader separately.
            with (patch.dict(move.rust_borders.WORKSPACES, engine={"itl-engine": {"itl-sha"}, "itl-sha": set()}),
                  patch.dict(move.rust_borders.FEATURES, {"itl-engine": {"default": {"host"}, "host": set()}})):
                # Exercise a reader that knows only the old name, even once the real one learns both.
                with patch("rust_test_run.engine_packages", side_effect=lambda path: [
                        p.parent for p in (path / "engine").rglob("Cargo.toml")]):
                    first = move.rehearse(root, base)
                self.assertFalse(first["candidate"])
                self.assertFalse(first["ok"])
                self.assertEqual(len(first["checks"]["release routes after"]), 4)
                self.assertEqual(first["checks"]["test discovery after"], ["missing core/engine", "missing core/engine/sha"])
                self.assertIs(first["checks"]["minimal downstream graph"], True)
                with patch("rust_test_run.engine_packages", side_effect=lambda path: [
                        p.parent for p in path.rglob("Cargo.toml")]):
                    result = move.rehearse(root, candidate)
                    self.assertEqual(result["base"], base)
                    self.assertTrue(result["ok"], result)
                    self.assertEqual(result["byHand"], ["core/engine/install.md", "core/engine/release-test/release_test.py",
                                                         "engine/python/compat.py"])

                    def overwrite_output(path):
                        (path / "engine/target/kept").write_bytes(b"overwritten")
                        return True

                    with patch.object(move, "_consumer", side_effect=overwrite_output):
                        damaged = move.rehearse(root, candidate)
                    self.assertFalse(damaged["ok"])
                    self.assertFalse(damaged["checks"]["ignored output survives"])
                    wrong = move.rehearse(root, changed)
                    self.assertFalse(wrong["ok"])
                    self.assertEqual(wrong["checks"]["lock and Python exports unchanged"], ["python/itl.py"])
                    for check, revision in broken.items():
                        with self.subTest(check=check):
                            said = move.rehearse(root, revision)
                            self.assertFalse(said["ok"])
                            self.assertIsNot(said["checks"][check], True)
                with self.assertRaisesRegex(ValueError, "need regular files"):
                    move.rehearse(root, linked)
                with self.assertRaisesRegex(ValueError, "second manifest"):
                    move.rehearse(root, duplicate)
            self.assertEqual((root / "engine/Cargo.toml").read_text(), "[workspace]")

            # An extra identity can disappear when the resolver's answer is indexed only by name.
            metadata = move._metadata

            def repeated_package(project):
                doc = metadata(project)
                doc["packages"].append(doc["packages"][0].copy())
                return doc

            with patch.object(move, "_metadata", side_effect=repeated_package):
                self.assertFalse(move._consumer(root))
