"""The offline comparison must stop before using a different reader or a stale procedure."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qualify
import reader_pins as pins


class Pins(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.dict(os.environ, TMPDIR=str(self.root)))
        self.enterContext(patch.object(pins, "ROOT", self.root))
        self.page = self.root / pins.SKILL / "pair.md"
        self.page.parent.mkdir(parents=True)
        self.page.write_text("Worker and reviewer")
        self.alias = self.root / pins.ALIAS
        self.alias.parent.mkdir(parents=True)
        target = "../../.claude/skills/pairs"
        self.alias.symlink_to(target)
        self.entries = {pins.ALIAS: ("120000", pins.git_objects.git_blob_id(target.encode(), 40)),
                        f"{pins.SKILL}/pair.md": ("100644", pins.git_objects.git_blob_id(self.page.read_bytes(), 40))}
        self.enterContext(patch.object(pins, "SOURCES", set(self.entries)))
        self.enterContext(patch.object(pins, "committed", return_value=self.entries))
        self.enterContext(patch.object(qualify.dispatch_bundle, "build", side_effect=lambda path: path.write_bytes(b"reader")))
        self.run_history = self.enterContext(patch.object(qualify, "history", return_value={}))
        self.files = {}
        for name in ("previous", "recovery", "user-itl", "protected-itl"):
            file = self.files[name] = self.root / name
            file.write_bytes(b"reader" if name == "recovery" else name.encode())
            file.chmod(0o700)

    def ask(self, *what):
        args = ["qualify", *what, "--rev", "c"*40]
        for name, path in self.files.items():
            args.extend(["--"+name, str(path)])
        with patch.object(sys, "argv", args), contextlib.redirect_stdout(io.StringIO()) as output:
            qualify.main()
        return output.getvalue()

    def pin(self):
        raw = self.ask("pins")
        self.assertNotIn(str(self.root), raw)
        self.run_history.assert_not_called()
        return hashlib.sha256(raw.encode()).hexdigest()

    def test_a_reader_mismatch_stops_before_the_first_history(self):
        digest = self.pin()
        for name in self.files:
            path = self.files[name]
            original = path.read_bytes()
            path.write_bytes(b"unexpected")
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.ask("history", "--expect", digest)
            path.write_bytes(original)
        self.run_history.assert_not_called()
        answer = json.loads(self.ask("history", "--expect", digest))
        self.assertEqual(answer["inventorySha256"], digest)
        self.run_history.assert_called_once()

    def test_shadows_copied_skills_and_changed_files_cannot_supply_a_pin(self):
        digest = self.pin()
        for name in ("AGENTS.md", "AGENTS.override.md"):
            shadow = self.root / name
            shadow.symlink_to("missing")
            with self.assertRaisesRegex(ValueError, "shadows"):
                self.ask("history", "--expect", digest)
            shadow.unlink()
        self.page.write_text("Earlier procedure")
        with self.assertRaisesRegex(ValueError, "source differs"):
            self.ask("history", "--expect", digest)
        self.page.write_text("Worker and reviewer")
        self.alias.unlink()
        self.alias.mkdir()
        (self.alias / "pair.md").write_bytes(self.page.read_bytes())
        with self.assertRaisesRegex(ValueError, "alias changed"):
            self.ask("history", "--expect", digest)
        self.run_history.assert_not_called()

    def test_input_replacement_during_a_rehearsal_withholds_the_result(self):
        digest = self.pin()
        def change(*_):
            self.files["user-itl"].write_bytes(b"newer")
            return {}
        self.run_history.side_effect = change
        with self.assertRaisesRegex(ValueError, "executable changed"):
            self.ask("burst", "--expect", digest)
        self.run_history.assert_called_once()
