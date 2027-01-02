"""The quick test's Java compiler must observe the same inputs as a fresh compiler."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from build.checks import javac_cache as cache  # noqa: E402
from build.checks.cost_tier import cost  # noqa: E402


class JavaCache(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "A.java"
        self.source.write_text("class A {}")
        self.cp = self.root / "classes"
        self.cp.mkdir()
        self.args = ["-g", "-proc:none", "-d", str(self.root / "out"), str(self.source)]
        env = patch.dict(os.environ, {"XDG_CACHE_HOME": str(self.root),
                                     "ITL_JAVAC_CACHE": "1"})
        env.start()
        for option in cache.OPTIONS:
            os.environ.pop(option, None)
        self.addCleanup(env.stop)

    def test_sources_compiler_options_and_directory_contents_count(self):
        def key(args, compiler="jdk"):
            return cache.recipe(args, compiler)[0]
        args = [*self.args, "-cp", str(self.cp)]
        original = key(args)
        self.assertNotEqual(original, key(args, "new-jdk"))
        self.assertNotEqual(original, key(args[1:]))
        self.source.write_text("class B {}")
        self.assertNotEqual(original, key(args))
        self.source.write_text("class A {}")
        with patch.object(Path, "cwd", return_value=self.cp):
            self.assertEqual(original, key(self.args))
            (self.cp / "B.class").write_bytes(b"new")
            self.assertNotEqual(original, key(self.args))
            self.assertNotEqual(original, key(args))
            first = key(args)
            (self.cp / "B.class").write_bytes(b"old")
            self.assertNotEqual(first, key(args))

    def test_implicit_and_transitive_packages_and_mtime_ties_between_entries(self):
        def key():
            return cache.recipe(self.args, "jdk")[0]
        with patch.object(Path, "cwd", return_value=self.cp):
            original = key()
            other = self.cp / "unrelated"
            other.mkdir()
            source = other / "B.java"
            source.write_text("package unrelated; public class B {}")
            self.assertEqual(key(), original)
            self.source.write_text("class A { p.C c; }")
            (self.cp / "p").mkdir()
            (self.cp / "p/C.class").write_bytes(b"names unrelated.B")
            prior = key()
            source.write_text("package unrelated; public class B { int x; }")
            self.assertNotEqual(key(), prior)
            self.source.write_text(r"class A { unrel\u0061ted.B b; }")
            prior = key()
            source.write_text("package unrelated; public class B {}")
            self.assertNotEqual(key(), prior)
        extra = self.root / "extra"
        (extra / "unrelated").mkdir(parents=True)
        (extra / "unrelated/B.class").touch()
        with self.assertRaises(ValueError):
            cache.recipe([*self.args, "-cp", os.pathsep.join(map(str, (self.cp, extra)))], "jdk")

    def test_ambiguous_commands_and_independent_compilations_bypass_the_cache(self):
        for a in ("@file", "-s", "-h", "-Xplugin:plugin", "-processorpath"):
            with self.assertRaises(ValueError):
                cache.recipe([a, *self.args], "jdk")
        for side in ("same-a", "same-b"):
            out = self.root / "summaries" / side / "classes"
            with self.assertRaises(ValueError):
                cache.recipe([*self.args[:3], str(out), self.args[-1]], "jdk")
        for option in cache.OPTIONS:
            with patch.dict(os.environ, {option: "extra"}), self.assertRaises(ValueError):
                cache.recipe(self.args, "jdk")

    @cost("tool")
    def test_bad_entries_and_failed_compilations_go_back_to_the_compiler(self):
        compiler = self.root / "bin/javac"
        compiler.parent.mkdir()
        compiler.write_text("""#!/bin/sh
echo call >> calls
case "$1" in
    -version) echo version; exit 0 ;;
esac
if test -f fail; then echo failed >&2; exit 7; fi
mkdir -p "$4/package"
cp "$5" "$4/package/A.class"
""")
        compiler.chmod(0o755)
        for f in ("release", "lib/modules", "lib/ct.sym"):
            (self.root / f).parent.mkdir(exist_ok=True)
            (self.root / f).touch()
        cwd = self.root / "cwd"
        cwd.mkdir()
        env = {"PATH": str(compiler.parent) + os.pathsep + os.defpath, "TMPDIR": str(self.root)}
        with cache.enabled([("lib/tests/test.rs", [], cwd, env), ("--doc", [], cwd, env)]) as units:
            self.assertEqual(units[1][3], env)
            def run(*args):
                return subprocess.run(["javac", *args], cwd=cwd, env={**os.environ, **units[0][3]},
                                      capture_output=True, text=True)
            for i in range(2):
                self.assertEqual(run("-version").stdout, "version\n")
            for name in ("one", "two"):
                out = self.root / name
                self.assertEqual(run(*self.args[:3], str(out), str(self.source)).returncode, 0)
                self.assertEqual((out / "package/A.class").read_text(), self.source.read_text())
            self.assertEqual((cwd / "calls").read_text().splitlines(), ["call", "call"])
            store = Path(units[0][3]["ITL_JAVAC_STORE"])
            for file in store.glob("*.entry"):
                file.write_bytes(b"damaged")
            (cwd / "fail").touch()
            for _ in range(2):
                bad = run(*self.args)
                self.assertEqual((bad.returncode, bad.stderr), (7, "failed\n"))
            self.assertEqual(len((cwd / "calls").read_text().splitlines()), 4)
        with patch.object(cache, "MAX_BYTES", 0):
            cache.trim(store)
        self.assertFalse(list(store.glob("*.entry")))
