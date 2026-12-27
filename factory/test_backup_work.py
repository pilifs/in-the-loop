"""Audit the copied work journal without opening a checkout named by the archive."""
from contextlib import redirect_stderr
from datetime import timedelta
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.services import backup
from factory.test_backup import NOON, ledger, named, share


class WorkCopies(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.copy = self.tmp / "copy"
        self.repos = self.copy / "itl/repositories"
        self.one, self.two = self.repos / ("a" * 32), self.repos / ("b" * 32)
        self.root = self.tmp / "moved"
        self.root.mkdir()
        (self.copy / "writer").mkdir(parents=True)
        ledger(self.tmp, self.copy / "writer")
        for folder in (self.one, self.two):
            share(folder, "abc")
            self.at(folder, self.tmp / folder.name / ".git")
        self.checked = []
        self.calls = self.enterContext(patch.object(backup.subprocess, "run", side_effect=self.answer))
        self.warnings = self.enterContext(redirect_stderr(io.StringIO()))

    def at(self, folder, path):
        path.mkdir(parents=True)
        meta = path.stat()
        (folder / "home").write_text(json.dumps(dict(path=str(path), inode=meta.st_ino, device=meta.st_dev)))

    def answer(self, words, **kwargs):
        if words[0] == "git":
            self.assertEqual(words[1:3], ["bundle", "verify"])
            return subprocess.CompletedProcess(words, 0, "", "")
        self.assertEqual(words[:3], ["itl", "work", "verify"])
        view = Path(words[3])
        extracted = Path(kwargs["env"]["XDG_STATE_HOME"])
        self.assertTrue(extracted.is_relative_to(self.tmp))
        self.assertEqual(view, extracted / "itl/repositories")
        self.assertEqual(Path(kwargs["cwd"]), extracted)
        label = json.loads((view / "backup.json").read_bytes())
        name = label["id"]
        self.checked.append(name)
        original = self.repos / name
        ends = backup.confirmed(original)
        self.assertEqual(label, dict(id=name, head=ends["head"], end=ends["events"]))
        for path in [original / "ends", *original.glob("events*"), *original.glob("pack-*")]:
            copied = view / name / path.name
            self.assertEqual(copied.stat().st_nlink, 1)
            self.assertEqual(copied.read_bytes(), path.read_bytes())
        reply = dict(head=label["head"]["sha256"], entries=label["head"]["next"], packs=len(ends.get("packs", ())), rows=1)
        return subprocess.CompletedProcess(words, 0, json.dumps(reply), "")

    def test_moved_absent_and_reused_directories_cannot_choose_the_journal(self):
        before = {p: p.read_bytes() for p in self.repos.rglob("*") if p.is_file()}
        self.assertEqual(backup.unreadable(self.root, self.copy), [])
        old = self.tmp / self.one.name / ".git"
        old.rename(self.root / ".git")
        self.assertEqual(backup.unreadable(self.root, self.copy), [])
        self.assertIn("moved", self.warnings.getvalue())
        (self.root / ".git").rename(self.tmp / "away")
        self.assertEqual(backup.unreadable(self.root, self.copy), [])
        self.assertIn("absent", self.warnings.getvalue())
        self.assertFalse(old.exists())
        old.mkdir()
        self.assertEqual(backup.unreadable(self.root, self.copy), [])
        self.assertIn("different", self.warnings.getvalue())
        self.assertEqual(self.checked, [self.one.name, self.two.name] * 4)
        self.assertEqual({p: p.read_bytes() for p in self.repos.rglob("*") if p.is_file()}, before)

    def test_an_access_error_is_distinct_from_missing_metadata_or_a_missing_tool(self):
        original = Path.lstat
        recorded = self.tmp / self.one.name / ".git"

        def denied(path):
            if path == recorded:
                raise PermissionError("denied")
            return original(path)

        with patch.object(Path, "lstat", denied):
            self.assertEqual(backup.unreadable(self.root, self.copy), [])
        self.assertIn("denied", self.warnings.getvalue())
        (self.one / "home").unlink()
        self.assertIn("home", " ".join(backup.unreadable(self.root, self.copy)))
        self.assertEqual(self.checked, [self.one.name, self.two.name] * 2)
        (self.one / "home").write_text("{}")
        self.assertIn("home", " ".join(backup.unreadable(self.root, self.copy)))
        self.calls.side_effect = FileNotFoundError("missing tool")
        problems = " ".join(backup.unreadable(self.root, self.copy))
        self.assertIn("missing tool", problems)
        self.assertIn("writer's refs", problems)

    def test_broken_bytes_and_an_unconfirmed_answer_keep_the_other_checks(self):
        def broken(words, **kwargs):
            result = self.answer(words, **kwargs)
            if words[0] == "itl" and self.checked[-1] == self.one.name:
                return subprocess.CompletedProcess(words, 2, "", "damaged journal")
            return result

        self.calls.side_effect = broken
        problems = " ".join(backup.unreadable(self.root, self.copy))
        self.assertIn("aaaaaaaa", problems)
        self.assertIn("damaged journal", problems)
        self.assertEqual(self.checked, [self.one.name, self.two.name])
        self.calls.side_effect = lambda *a, **k: subprocess.CompletedProcess([], 0, '{"head":"another"}', "")
        self.assertEqual(len(backup.unreadable(self.root, self.copy)), 2)
        self.calls.side_effect = self.answer
        (self.one / "ends").unlink()
        self.assertIn("ends", " ".join(backup.unreadable(self.root, self.copy)))
        self.assertEqual(self.checked[-1], self.two.name)

    def test_a_legacy_journal_or_existing_label_is_never_guessed_or_replaced(self):
        (self.one / "journal").mkdir()
        self.assertIn("legacy work journal", " ".join(backup.unreadable(self.root, self.copy)))
        self.assertEqual(self.checked, [self.two.name])
        file = self.repos / "backup.json"
        file.write_text("keep")
        self.assertTrue(backup.unreadable(self.root, self.copy))
        self.assertEqual(file.read_text(), "keep")
        self.assertEqual(self.checked, [self.two.name])

    def test_a_missing_checkout_can_rotate_but_a_failed_replay_protects_the_last_copy(self):
        place = self.tmp / "disk"
        place.mkdir()
        (self.tmp / self.one.name / ".git").rmdir()
        with (patch.object(backup, "writer", ledger), patch.object(backup, "spare", return_value=set()) as rotate):
            _, problems = backup.save(self.root, self.copy / "itl", [place], NOON)
            self.assertEqual(problems, [])
            rotate.assert_called_once()
            prior = backup.previous([place])
            self.assertEqual(prior, place / named(0))
            saved = prior.read_bytes()
            self.calls.side_effect = lambda *a, **k: subprocess.CompletedProcess([], 0, "{}", "")
            _, problems = backup.save(self.root, self.copy / "itl", [place], NOON + timedelta(days=1))
            self.assertEqual(len(problems), 2)
            rotate.assert_called_once()
            self.assertTrue((place / named(1, ".problem")).is_file())
            self.assertEqual(backup.previous([place]), prior)
            self.assertEqual(prior.read_bytes(), saved)
