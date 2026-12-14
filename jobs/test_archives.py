#!/usr/bin/env python3
"""An archive's identity at two levels (jobs/archives.py): what binds two builds of one revision, and what does not.

In process, on archives made here. `python3 jobs/test_archives.py`
"""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import archives  # noqa: E402

CLASSES = {"META-INF/MANIFEST.MF": b"Manifest-Version: 1.0\n", "g/": b"", "g/A.class": b"the class A", "g/a.properties": b"k=v\n"}


class TwoBuildsOfOneRevision(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="archives-test-"))
        self.addCleanup(shutil.rmtree, self.dir, True)

    def jar(self, name, entries=CLASSES, year=2026, reverse=False):
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(path, "w") as out:
            for entry in sorted(entries, reverse=reverse):
                out.writestr(zipfile.ZipInfo(entry, (year, 1, 2, 3, 4, 6)), entries[entry])
        return path

    def test_archive_probe_skips_launchers_and_follows_replaced_binaries(self):
        jar = self.jar("input.jar")
        driver = self.dir / "driver"
        driver.write_bytes(b"#!/bin/sh\nexit 1\n")
        driver.chmod(0o755)
        with mock.patch.dict(os.environ, {"JVMCONTRACT": str(driver)}), mock.patch("archives.subprocess.run") as run:
            self.assertEqual(archives.members(jar), archives._python_members(jar))
            run.assert_not_called()
            driver.write_bytes(b"compiled jvmcontract-archive-id/v1")
            run.return_value.returncode = 0
            run.return_value.stdout = b'{"schema":"old"}'
            self.assertEqual(archives.members(jar), archives._python_members(jar))
            run.assert_called_once()
            driver.write_bytes(b"")
            self.assertIsNone(archives._native(jar, False))
            run.assert_called_once()

    def test_the_same_entries_at_other_times_and_in_another_order_are_bound_at_the_level_of_entries(self):
        """VF-097 item 14: two builds of Kafka #24440 differed in 9 archives a side by their bytes, and in no member."""
        first, second = self.jar("one/m.jar"), self.jar("two/m.jar", year=2027, reverse=True)
        a, b = archives.identity(first), archives.identity(second)
        self.assertNotEqual(a["sha256"], b["sha256"])
        self.assertEqual((a["entries"], a["entries"]["count"]), (b["entries"], 4))
        self.assertEqual((archives.bound(a, b), archives.bound(a, a), archives.compare(first, second)["level"]), ("entries", "archive", "entries"))
        # The digest is the one Kafka #24440's record took by hand: the list of [name, SHA-256 of the bytes], by name.
        import hashlib
        by_hand = sorted((name, hashlib.sha256(data).hexdigest()) for name, data in CLASSES.items())
        self.assertEqual(a["entries"]["sha256"], hashlib.sha256(json.dumps(by_hand, separators=(",", ":")).encode()).hexdigest())

    def test_a_changed_class_an_added_resource_or_a_missing_one_is_not_bound_and_is_named(self):
        first = self.jar("one/m.jar")
        for name, entries, expected in (
                ("class", {**CLASSES, "g/A.class": b"another class A"}, {"added": [], "removed": [], "changed": ["g/A.class"]}),
                ("resource", {**CLASSES, "g/b.properties": b""}, {"added": ["g/b.properties"], "removed": [], "changed": []}),
                ("fewer", {k: v for k, v in CLASSES.items() if k != "g/a.properties"}, {"added": [], "removed": ["g/a.properties"], "changed": []})):
            result = archives.compare(first, self.jar(f"{name}/m.jar", entries))
            self.assertEqual((result["level"], result["differences"]), (None, expected), name)
        self.assertEqual(archives.said({"added": [], "removed": [], "changed": ["g/A.class"]}), "1 changed (g/A.class)")

    def test_a_record_with_no_entries_is_bound_by_its_bytes_or_not_at_all(self):
        first, second = archives.identity(self.jar("one/m.jar")), archives.identity(self.jar("two/m.jar", year=2027))
        bare = {"sha256": second["sha256"]}
        self.assertEqual((archives.bound(first, bare), archives.bound(bare, dict(bare)), archives.bound({}, {})), (None, "archive", None))
        # Every entry listed (`members`) is as good as their digest, and a record may carry either.
        listed = archives.identity(self.dir / "two/m.jar", with_members=True)
        self.assertEqual(archives.bound(first, {"sha256": listed["sha256"], "members": listed["members"]}), "entries")
        # A file that is no archive, or one that holds a name twice, has no entries to be bound by.
        (self.dir / "not.jar").write_text("not an archive\n")
        self.assertEqual((archives.entries(self.dir / "not.jar"), archives.identity(self.dir / "not.jar")["entries"]), (None, None))
        twice = self.dir / "twice.jar"
        with zipfile.ZipFile(twice, "w") as out, self.assertWarns(UserWarning):
            out.writestr("g/A.class", b"one")
            out.writestr("g/A.class", b"another")
        self.assertIn("holds g/A.class twice", archives.identity(twice)["unreadable"])
        with zipfile.ZipFile(twice, "w") as out, self.assertWarns(UserWarning):
            out.writestr("META-INF/LICENSE", b"one")
            out.writestr("META-INF/LICENSE", b"one")
        self.assertEqual(len(archives.members(twice)),1)
        self.assertTrue(archives.is_archive("x/Y.JAR") and archives.is_archive(Path("a.zip")) and not archives.is_archive("a.pom"))

    def inventory(self, name, folder, with_entries=True, **renamed):
        rows = []
        for jar in sorted((self.dir / folder).glob("*.jar")):
            read = archives.identity(jar)
            rows.append({"name": jar.name, "sha256": read["sha256"], **({"entries": read["entries"]} if with_entries else {})})
        path = self.dir / name
        path.write_text(json.dumps({"case": "made-up", "step": "fix", "jars": rows}))
        return path

    def bind(self, *args):
        said = io.StringIO()
        with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
            code = archives.main(["bind", *map(str, args)])
        return code, said.getvalue()

    def test_two_inventories_are_bound_archive_by_archive_and_each_says_at_which_level(self):
        self.jar("one/same.jar"), shutil.copy(self.dir / "one/same.jar", self.jar("two/x.jar").with_name("same.jar"))
        (self.dir / "two/x.jar").unlink()
        self.jar("one/rebuilt.jar"), self.jar("two/rebuilt.jar", year=2027)
        first, second = self.inventory("first.json", "one"), self.inventory("second.json", "two")
        code, said = self.bind(first, second)
        self.assertEqual(code, 0, said)
        self.assertIn("rebuilt.jar: bound at the level of the entries\nsame.jar: bound at the level of the archive\n"
                      "2 archive(s): 1 by their bytes, 1 by their entries, 0 not bound", said)
        # A deliberately changed class fails, and is named where both inventories list their entries.
        self.jar("two/rebuilt.jar", {**CLASSES, "g/A.class": b"tampered"}, year=2027)
        code, said = self.bind(first, self.inventory("tampered.json", "two"))
        self.assertEqual(code, 1)
        self.assertIn("rebuilt.jar: NOT BOUND: its entries differ (4 against 4 entries", said)
        code, said = self.bind(self.inventory("first-bare.json", "one", with_entries=False), self.inventory("tampered-bare.json", "two", with_entries=False),
                               "--first-files", self.dir / "one", "--second-files", self.dir / "two")
        self.assertEqual(code, 1)
        self.assertIn("rebuilt.jar: NOT BOUND: its entries differ: 1 changed (g/A.class)", said)

    def test_an_inventory_that_recorded_no_entries_is_read_from_its_files_or_bound_by_bytes_alone(self):
        self.jar("one/rebuilt.jar"), self.jar("two/rebuilt.jar", year=2027)
        first, second = self.inventory("first.json", "one", with_entries=False), self.inventory("second.json", "two", with_entries=False)
        code, said = self.bind(first, second)
        self.assertEqual(code, 1)
        self.assertIn("an inventory records no entries for it: nothing says its contents are the same", said)
        code, said = self.bind(first, second, "--first-files", self.dir / "one", "--second-files", self.dir / "two")
        self.assertEqual((code, "rebuilt.jar: bound at the level of the entries" in said), (0, True), said)
        # A file that is not the one the inventory names by its digest is not read in its place.
        self.jar("one/rebuilt.jar", {**CLASSES, "g/A.class": b"another"})
        code, said = self.bind(first, second, "--first-files", self.dir / "one", "--second-files", self.dir / "two")
        self.assertEqual(code, 1)
        self.assertIn("is not the file the inventory names", said)
        # An archive only one side has is not bound, and neither is an inventory that names one twice.
        self.jar("two/extra.jar")
        code, said = self.bind(self.inventory("first-again.json", "one"), self.inventory("more.json", "two"))
        self.assertEqual(code, 1)
        self.assertIn("extra.jar: NOT BOUND: only the second inventory has it", said)
        (self.dir / "twice.json").write_text(json.dumps({"jars": [{"name": "a.jar", "sha256": "1"}], "classpath": [{"path": "lib/a.jar", "sha256": "2"}]}))
        self.assertEqual(self.bind(self.dir / "twice.json", second)[0], 2)


if __name__ == "__main__":
    unittest.main()
