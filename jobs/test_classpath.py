#!/usr/bin/env python3
"""A caller's class path from a readiness receipt (jobs/classpath.py), on made-up receipts and small archives.

In process, with no build and no JVM: the class path as the receipt's resolved runtime scope gives it, the
exceptions a caller may declare and the ones it may not make, and the laying of each entry held to the receipt.

    python3 jobs/test_classpath.py
"""
import contextlib
import hashlib
import io
import json
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import archives  # noqa: E402
import case_task  # noqa: E402
import classpath  # noqa: E402
import readiness  # noqa: E402


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def jar(path: Path, entries: dict, second: int = 0) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as packed:
        for name, data in entries.items():
            packed.writestr(zipfile.ZipInfo(name, (2026, 12, 3, 0, 0, second)), data)
    return path


class FromAReceipt(unittest.TestCase):
    """Caffeine #2010 in small: a changed module `jcache` whose runtime scope is its sibling `caffeine` at the same
    pin and two dependencies, and a bundle that also holds the released core."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="classpath-test-"))
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.built = {side: {"jcache-3.3.0-SNAPSHOT.jar": jar(self.dir / f"resolved/{side}/jcache-3.3.0-SNAPSHOT.jar", {"j/CacheProxy.class": side.encode()}),
                             "caffeine-3.3.0-SNAPSHOT.jar": jar(self.dir / f"resolved/{side}/caffeine-3.3.0-SNAPSHOT.jar", {"c/Caffeine.class": b"the core"})}
                      for side in ("fix", "parent")}
        self.m2 = self.dir / "view/m2"
        self.files = {"m2/javax/cache/cache-api/1.1.1/cache-api-1.1.1.jar": b"the API", "m2/com/typesafe/config/1.4.9/config-1.4.9.jar": b"config",
                      "m2/com/github/ben-manes/caffeine/caffeine/3.2.4/caffeine-3.2.4.jar": b"the released core", "m2/org/x/unrelated/1/unrelated-1.jar": b"a plugin's"}
        for path, data in self.files.items():
            (self.dir / "view" / path).parent.mkdir(parents=True, exist_ok=True)
            (self.dir / "view" / path).write_bytes(data)
        scope = {"own": ["jcache-3.3.0-SNAPSHOT.jar"], "entries": [
            {"kind": "project", "project": ":caffeine", "jar": "caffeine-3.3.0-SNAPSHOT.jar", "sha256": "ignored: the inventory's row is what is recorded"},
            {"kind": "module", "coordinates": "javax.cache:cache-api:1.1.1", "file": "cache-api-1.1.1.jar", "sha256": sha(b"the API")},
            {"kind": "module", "coordinates": "com.typesafe:config:1.4.9", "file": "config-1.4.9.jar", "sha256": sha(b"config")}]}
        self.receipt = {"schema": "itl-readiness-receipt/v1", "key": "24eb" * 16, "state": "ready",
                        "bundle": {"digest": "b" * 64, "files": [{"path": path, "sha256": sha(data), "bytes": len(data)} for path, data in self.files.items()]},
                        "offline": {"outputs": [{"path": f"artifacts-{side}.json", "runtime": {"jcache": scope},
                                                 "archives": [{"name": name, **{k: v for k, v in archives.identity(path).items() if k in ("sha256", "entries")}}
                                                              for name, path in sorted(self.built[side].items())]} for side in ("fix", "parent")]}}

    def test_the_class_path_is_the_modules_own_jar_its_siblings_and_its_dependencies_in_the_builds_order(self):
        """Tika #3543: six observations threw NoClassDefFoundError for a jar the bundle held. Caffeine #2010: the
        sibling core jar was not kept, and setup was asked again mid-run."""
        document = classpath.written(self.receipt, "jcache")
        self.assertEqual((document["schema"], document["receipt"], document["exceptions"], document["from"]),
                         (classpath.SCHEMA, "24eb" * 16, [], "the receipt's resolved runtime scope"))
        self.assertEqual(document["classpath"], {side: [f"{side}/jcache-3.3.0-SNAPSHOT.jar", f"{side}/caffeine-3.3.0-SNAPSHOT.jar",
                                                        "dependencies/cache-api-1.1.1.jar", "dependencies/config-1.4.9.jar"] for side in ("fix", "parent")})
        fix = document["sides"]["fix"]
        self.assertEqual([(r["kind"], r.get("project") or r.get("coordinates"), r.get("bundle")) for r in fix],
                         [("own", None, None), ("sibling", ":caffeine", None), ("module", "javax.cache:cache-api:1.1.1", "m2/javax/cache/cache-api/1.1.1/cache-api-1.1.1.jar"),
                          ("module", "com.typesafe:config:1.4.9", "m2/com/typesafe/config/1.4.9/config-1.4.9.jar")])
        # A sibling's digest is the one of the archive the resolution built and the receipt recorded, with its entries.
        self.assertEqual((fix[1]["sha256"], fix[1]["entries"]["count"]), (sha(self.built["fix"]["caffeine-3.3.0-SNAPSHOT.jar"].read_bytes()), 1))
        self.assertEqual(document["sha256"]["dependencies/cache-api-1.1.1.jar"], sha(b"the API"))
        self.assertEqual(classpath.written(self.receipt, "jcache", sides=("fix",))["classpath"].keys(), {"fix"})

    def test_several_modules_give_one_class_path_each_ones_jar_and_scope_in_turn_and_nothing_twice(self):
        """Tika #3543's parser modules depend on tika-core as `provided`: Maven's runtime scope of a parser module
        has no entry for it, and a class path of that scope alone threw NoClassDefFoundError for every Tika class. The
        caller names tika-core as a module of its own, and both scopes come from the one receipt."""
        for output in self.receipt["offline"]["outputs"]:
            # The core as a changed module with a scope of its own; the adapter's scope leaves it to its host.
            output["runtime"]["caffeine"] = {"own": ["caffeine-3.3.0-SNAPSHOT.jar"], "entries": [
                {"kind": "module", "coordinates": "com.typesafe:config:1.4.9", "file": "config-1.4.9.jar", "sha256": sha(b"config")}]}
            output["runtime"]["jcache"] = {"own": ["jcache-3.3.0-SNAPSHOT.jar"], "entries": [
                {"kind": "module", "coordinates": "javax.cache:cache-api:1.1.1", "file": "cache-api-1.1.1.jar", "sha256": sha(b"the API")}]}
        alone = classpath.written(self.receipt, "jcache")
        self.assertEqual(alone["classpath"]["fix"], ["fix/jcache-3.3.0-SNAPSHOT.jar", "dependencies/cache-api-1.1.1.jar"])       # no core: the build leaves it to the host
        document = classpath.written(self.receipt, ["caffeine", "jcache"])
        self.assertEqual(document["classpath"], {side: [f"{side}/caffeine-3.3.0-SNAPSHOT.jar", f"{side}/jcache-3.3.0-SNAPSHOT.jar", "dependencies/config-1.4.9.jar",
                                                        "dependencies/cache-api-1.1.1.jar"] for side in ("fix", "parent")})
        self.assertEqual((document["module"], document["modules"], document["exceptions"], document["from"]),
                         ("caffeine", ["caffeine", "jcache"], [], "the receipt's resolved runtime scopes of 2 modules, in the order given"))
        self.assertEqual([(r["kind"], r.get("module")) for r in document["sides"]["fix"][:2]], [("own", "caffeine"), ("own", "jcache")])
        # A module that is also another's sibling is there once, as its own jar.
        for output in self.receipt["offline"]["outputs"]:
            output["runtime"]["jcache"]["entries"].insert(0, {"kind": "project", "project": ":caffeine", "jar": "caffeine-3.3.0-SNAPSHOT.jar", "sha256": "x"})
        again = classpath.written(self.receipt, ["jcache", "caffeine"])
        self.assertEqual(again["classpath"]["fix"], ["fix/jcache-3.3.0-SNAPSHOT.jar", "fix/caffeine-3.3.0-SNAPSHOT.jar", "dependencies/cache-api-1.1.1.jar", "dependencies/config-1.4.9.jar"])
        with self.assertRaisesRegex(classpath.Problem, "records no runtime scope of core"):
            classpath.written(self.receipt, ["jcache", "core"])
        # A jar a module packs beside itself is not the module: Tika's first receipt with tika-core listed its test
        # jar with dependencies as its own, in front of the module on a caller's class path.
        self.assertEqual(archives.main_jars(["tika-core-4.3.0-SNAPSHOT-test-jar-with-dependencies.jar", "tika-core-4.3.0-SNAPSHOT.jar", "notes.txt"]), ["tika-core-4.3.0-SNAPSHOT.jar"])
        self.assertEqual(archives.main_jars(["jcache-3.3.0-SNAPSHOT.jar", "jcache-3.3.0-SNAPSHOT-test-resources.jar"]), ["jcache-3.3.0-SNAPSHOT.jar"])
        self.assertEqual(archives.main_jars(["a-1.jar", "b-1.jar"]), ["a-1.jar", "b-1.jar"])
        self.assertEqual(archives.main_jars(["core.jar","core-api.jar","core-tests.jar"]),["core.jar","core-api.jar"])
        same = {"key":"1"*64,"offline":{"outputs":[{"path":"artifacts-fix.json","runtime":{".":{
            "entries":[{"file":"same.jar","sha256":s*64,"kind":"module"} for s in "aba"]}}}]}}
        self.assertEqual(classpath.written(same,".",sides=["fix"])["classpath"]["fix"],
                         [f"dependencies/{s*64}/same.jar" for s in "ab"])
        for output in self.receipt["offline"]["outputs"]:
            output["runtime"]["jcache"]["own"] = ["jcache-3.3.0-SNAPSHOT-tests.jar", "jcache-3.3.0-SNAPSHOT.jar"]
        self.assertEqual(classpath.written(self.receipt, "jcache")["classpath"]["fix"][0], "fix/jcache-3.3.0-SNAPSHOT.jar")
        with self.assertRaisesRegex(classpath.Problem, "at least one module"):
            classpath.written(self.receipt, [])

    def test_what_is_not_the_receipts_scope_is_a_declared_exception_with_its_reason_or_is_refused(self):
        """Caffeine #2010's first observation ran the changed JCache jar over the *released* core: a configuration of
        its own, which is now said as one."""
        released = "m2/com/github/ben-manes/caffeine/caffeine/3.2.4/caffeine-3.2.4.jar"
        document = classpath.written(self.receipt, "jcache", replace=[(":caffeine", released, "the adapter as published, over the released core")],
                                     without=[("com.typesafe:config", "the caller configures the cache in code")], extra=[("m2/org/x/unrelated/1/unrelated-1.jar", "the caller's own logging")])
        self.assertEqual(document["classpath"]["fix"], ["fix/jcache-3.3.0-SNAPSHOT.jar", "dependencies/caffeine-3.2.4.jar", "dependencies/cache-api-1.1.1.jar", "dependencies/unrelated-1.jar"])
        self.assertEqual([(e["how"], e["what"], e["why"]) for e in document["exceptions"]],
                         [("without", "com.typesafe:config", "the caller configures the cache in code"), ("replace", ":caffeine", "the adapter as published, over the released core"),
                          ("extra", "m2/org/x/unrelated/1/unrelated-1.jar", "the caller's own logging")])
        self.assertEqual((document["sides"]["fix"][1]["inPlaceOf"], document["sides"]["fix"][1]["sha256"], document["from"]),
                         (":caffeine", sha(b"the released core"), "the receipt's resolved runtime scope, with 3 declared exception(s)"))
        for kwargs, said in (({"extra": [("m2/org/x/unrelated/1/unrelated-1.jar", " ")]}, "an exception says why: extra"),
                             ({"without": [(":caffeine", "")]}, "an exception says why: without :caffeine"),
                             ({"extra": [("/home/someone/.m2/repository/x.jar", "it was to hand")]}, "is not a file of the bundle the receipt 24eb24eb24eb names"),
                             ({"replace": [(":caffeine", "m2/not/there.jar", "why")]}, "is not a file of the bundle"),
                             ({"without": [(":nothing", "why")]}, "has no entry these name: --without :nothing")):
            with self.assertRaisesRegex(classpath.Problem, said):
                classpath.written(self.receipt, "jcache", **kwargs)

    def test_a_receipt_that_records_no_scope_or_is_not_ready_gives_no_class_path_and_says_what_to_ask_for(self):
        with self.assertRaisesRegex(classpath.Problem, "records no runtime scope of core at the fix: it has jcache"):
            classpath.written(self.receipt, "core")
        older = json.loads(json.dumps(self.receipt))
        for row in older["offline"]["outputs"]:
            del row["runtime"]
        with self.assertRaisesRegex(classpath.Problem, "records no runtime scope at the fix: its task was not asked to keep one. Say \"runtime\": true"):
            classpath.written(older, "jcache")
        path = self.dir / "withheld.json"
        path.write_text(json.dumps({**self.receipt, "state": "withheld", "outcome": "absent"}))
        with self.assertRaisesRegex(classpath.Problem, "is not ready \\(withheld, absent\\)"):
            classpath.receipt_at(str(path))
        unpacked = json.loads(json.dumps(self.receipt))
        unpacked["offline"]["outputs"][0]["runtime"]["jcache"]["entries"].append({"kind": "project", "project": "api", "path": "classes", "unpacked": True})
        with self.assertRaisesRegex(classpath.Problem, "has an entry that was no file when the build read it"):
            classpath.written(unpacked, "jcache")

    def test_each_entry_is_laid_from_what_a_job_built_and_the_view_and_held_to_the_receipt(self):
        """The job builds the pin again: its jars are bound to the resolution's by their bytes or, where only times
        and order differ, by their entries. A changed class, or a dependency of other bytes, is not laid."""
        document = classpath.written(self.receipt, "jcache")
        jars = self.dir / "jars"
        for side in ("fix", "parent"):
            shutil.copytree(self.dir / "resolved" / side, jars / side)
        jar(jars / "fix/caffeine-3.3.0-SNAPSHOT.jar", {"c/Caffeine.class": b"the core"}, second=30)       # built again, at another time: other bytes, the same entries
        said = classpath.laid(document, jars, self.m2, self.dir / "cache", view=self.dir / "view")
        self.assertEqual([(r["file"], r["boundBy"]) for r in said["bound"]["fix"]],
                         [("fix/jcache-3.3.0-SNAPSHOT.jar", "archive"), ("fix/caffeine-3.3.0-SNAPSHOT.jar", "entries"), ("dependencies/cache-api-1.1.1.jar", "archive"),
                          ("dependencies/config-1.4.9.jar", "archive")])
        self.assertEqual(said["classPath"]["fix"].split(":"), [str(self.dir / "cache" / name) for name in document["classpath"]["fix"]])
        self.assertEqual((self.dir / "cache/dependencies/cache-api-1.1.1.jar").read_bytes(), b"the API")
        # Without the view's own folder a dependency is found by its coordinates, and failing that by its name and digest.
        shutil.rmtree(self.dir / "cache")
        self.assertEqual(classpath.laid(document, jars, self.m2, self.dir / "cache")["bound"]["parent"][2]["boundBy"], "archive")
        jar(jars / "fix/caffeine-3.3.0-SNAPSHOT.jar", {"c/Caffeine.class": b"another class"})
        with self.assertRaisesRegex(classpath.Problem, "fix/caffeine-3.3.0-SNAPSHOT.jar is not the build the receipt proved"):
            classpath.laid(document, jars, self.m2, self.dir / "cache2")
        shutil.copy(self.dir / "resolved/fix/caffeine-3.3.0-SNAPSHOT.jar", jars / "fix/caffeine-3.3.0-SNAPSHOT.jar")
        (self.m2 / "javax/cache/cache-api/1.1.1/cache-api-1.1.1.jar").write_bytes(b"not the API the resolution fetched")
        with self.assertRaisesRegex(classpath.Problem, "the view holds no cache-api-1.1.1.jar with the digest the receipt records"):
            classpath.laid(document, jars, self.m2, self.dir / "cache3")
        (jars / "parent/jcache-3.3.0-SNAPSHOT.jar").unlink()
        with self.assertRaisesRegex(classpath.Problem, "the job built no parent/jcache-3.3.0-SNAPSHOT.jar"):
            classpath.laid(classpath.written(self.receipt, "jcache", sides=("parent",)), jars, self.m2, self.dir / "cache4")

    def test_generated_file_dependencies_survive_the_build_tree_and_require_their_original_bytes(self):
        """Spring Context needs the repacks made in another module's temporary build tree."""
        jars = self.dir / "resolved"
        side = jars / "fix"
        generated = self.dir / "build"
        paths = [jar(generated / name / "repack.jar", {"dependency.class": name.encode()})
                 for name in ("one", "two")]
        rows = case_task.runtime_rows([("file", "", path) for path in paths], side)
        self.receipt["offline"]["outputs"][0]["runtime"]["jcache"]["entries"].extend(rows)
        document = classpath.written(self.receipt, "jcache", sides=["fix"])
        shutil.rmtree(generated)
        laid = classpath.laid(document, jars, self.m2, self.dir / "cache")
        actual = [sha(Path(path).read_bytes()) for path in laid["classPath"]["fix"].split(":")[-2:]]
        self.assertEqual(actual, [row["sha256"] for row in rows])
        (side / "runtime" / rows[0]["sha256"]).write_bytes(b"changed after the build")
        with self.assertRaisesRegex(classpath.Problem, "no repack.jar with the digest"):
            classpath.laid(document, jars, self.m2, self.dir / "changed")
        # Older callers retained dependencies by name. The digest still decides which entry it can serve.
        legacy = side / "runtime/repack.jar"
        legacy.write_bytes(Path(laid["classPath"]["fix"].split(":")[-2]).read_bytes())
        self.assertEqual(classpath.retained_file(side, legacy.name, rows[0]["sha256"]), legacy)
        self.assertIsNone(classpath.retained_file(jars / "parent", legacy.name, rows[0]["sha256"]))

    def test_the_command_writes_the_document_and_every_exception_says_why(self):
        path = self.dir / "receipt.json"
        path.write_text(json.dumps(self.receipt))
        out = self.dir / "out/classpath.json"
        with contextlib.redirect_stdout(io.StringIO()) as printed:
            code = classpath.main(["write", str(path), "--module", "jcache", "--side", "fix", "--replace",
                                   ":caffeine=m2/com/github/ben-manes/caffeine/caffeine/3.2.4/caffeine-3.2.4.jar", "--why", "over the released core", "--out", str(out)])
        self.assertEqual(code, 0)
        self.assertIn("jcache from receipt 24eb24eb24eb: 4 entries at the fix; 1 declared exception(s)", printed.getvalue())
        self.assertEqual(json.loads(out.read_text())["exceptions"][0]["why"], "over the released core")
        with contextlib.redirect_stderr(io.StringIO()) as said:
            self.assertEqual(classpath.main(["write", str(path), "--module", "jcache", "--without", ":caffeine"]), 1)
        self.assertIn("every exception says why", said.getvalue())

    def test_a_receipt_repeats_the_runtime_scope_its_tasks_inventory_states(self):
        """The scope is the receipt's to record: what a caller's class path is taken from later, with no file of the
        resolution's work folder to hand."""
        out = self.dir / "out"
        out.mkdir()
        scope = self.receipt["offline"]["outputs"][0]["runtime"]
        (out / "artifacts-fix.json").write_text(json.dumps({"jars": [{"name": "jcache-3.3.0-SNAPSHOT.jar", "sha256": "a" * 64, "members": {"j/CacheProxy.class": "1" * 64}}], "runtime": scope}))
        (out / "artifacts-parent.json").write_text(json.dumps({"jars": [{"name": "jcache-3.3.0-SNAPSHOT.jar", "sha256": "b" * 64, "members": {"j/CacheProxy.class": "2" * 64}}]}))
        rows, wrong = readiness.check_outputs({"outputs": [{"path": "artifacts-fix.json", "archives": True}, {"path": "artifacts-parent.json", "archives": True}]}, out, self.dir)
        self.assertEqual((wrong, rows[0]["runtime"], "runtime" in rows[1], rows[0]["archives"][0]["name"]), ([], scope, False, "jcache-3.3.0-SNAPSHOT.jar"))

    def test_laid_resolves_rebuilt_inputs_from_held_door_trees_by_digest(self):
        payload = b"rebuilt-snapshot-bytes"
        sha = hashlib.sha256(payload).hexdigest()
        held_dir = self.dir / "held/io/vertx/vertx-core/5.1.0-SNAPSHOT"
        held_dir.mkdir(parents=True)
        (held_dir / "vertx-core-5.1.0-SNAPSHOT.jar").write_bytes(payload)
        jars, m2, dest = self.dir / "jars", self.dir / "empty-m2", self.dir / "laid"
        jars.mkdir()
        m2.mkdir()
        doc = {"schema": classpath.SCHEMA, "receipt": "r" * 64, "module": "mod", "exceptions": [],
               "sides": {"fix": [{"kind": "dependency", "file": "deps/vertx-core-5.1.0-SNAPSHOT.jar",
                                  "bundle": None, "sha256": sha}]},
               "classpath": {"fix": ["deps/vertx-core-5.1.0-SNAPSHOT.jar"]},
               "sha256": {"deps/vertx-core-5.1.0-SNAPSHOT.jar": sha}}
        with self.assertRaisesRegex(classpath.Problem, "the view holds no vertx-core-5.1.0-SNAPSHOT.jar"):
            classpath.laid(doc, jars, m2, dest)
        laid = classpath.laid(doc, jars, m2, dest, held=[self.dir / "held"])
        self.assertEqual(laid["bound"]["fix"][0]["sha256"], sha)
        self.assertEqual((dest / "deps/vertx-core-5.1.0-SNAPSHOT.jar").read_bytes(), payload)


if __name__ == "__main__":
    unittest.main()
