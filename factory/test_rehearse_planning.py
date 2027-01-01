"""The cutover of the planning data and the split of its code, with made-up drafts and the real intake."""
import contextlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from factory.base import layout  # noqa: E402
from factory.briefs import brief_inbox, brief_intake  # noqa: E402
from factory.services import rehearse_move, rehearse_planning as planning  # noqa: E402
from cost_tier import cost  # noqa: E402

INIT = "# A package\n"


class OneProcess(planning.Checkout):
    """Patch the two lines of the switch here, where the rehearsal starts the code of two copies. SWITCHED leaves some of them out."""

    def __init__(self, folder, switched=("INBOX", "ACCEPTED")):
        super().__init__(folder, folder, folder)
        self.switched = switched

    def ask(self, when, *steps):
        scope = {"there": self.root, "asked": json.loads(json.dumps(steps))}
        with contextlib.ExitStack() as stack:
            if when == "after" and "INBOX" in self.switched:
                stack.enter_context(patch.object(brief_inbox, "INBOX", Path(planning.NEW)))
            if when == "after" and "ACCEPTED" in self.switched:
                stack.enter_context(patch.object(brief_intake, "ACCEPTED", "planning/accepted"))
            exec(planning.STEPS, scope)
        self.said = json.loads(json.dumps(scope["say"]))
        return self.said


class Data(unittest.TestCase):
    def checkout(self, **options):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        loops = root / "llm-dlc/loops"
        loops.mkdir(parents=True)
        for path in (ROOT / "llm-dlc/loops").iterdir():
            if any(path.match(pattern) for pattern in planning.INPUTS):
                (loops / path.name).write_bytes(path.read_bytes())
        (root / ".gitignore").write_bytes((ROOT / ".gitignore").read_bytes())
        # Called here and not through the helper, so that the estimate of the test tiers sees a process.
        subprocess.run(["git", "init", "-q", "--template=", root], check=True, capture_output=True)
        rehearse_move.commit(root, "Made up")
        return OneProcess(root, **options)

    def wrong(self, at):
        return [name for name, answer in planning.trial(at).items() if answer is not True]

    @cost("tool")
    def test_the_cutover_and_the_way_back_keep_every_approval(self):
        self.assertEqual(self.wrong(self.checkout()), [])

    @cost("tool")
    def test_half_a_switch_is_noticed(self):
        """A draft keeps its preview when it is carried over alone. Only the new destination asks for another review."""
        self.assertEqual(self.wrong(self.checkout(switched=("INBOX",))), ["a preview from before the cutover is stale"])

    @cost("tool")
    def test_a_private_draft_that_git_would_add_is_noticed(self):
        at = self.checkout()
        rules = at.root / ".gitignore"
        rules.write_text("".join(line for line in rules.read_text().splitlines(True) if not line.startswith("/planning/inbox/")))
        rehearse_move.commit(at.root, "Forget the new inbox")
        self.assertIn("Git sees no draft in the new inbox", self.wrong(at))

    def test_code_that_decides_its_places_in_another_way_is_refused(self):
        made = planning.switched(ROOT)
        self.assertEqual(len(made), 2)
        for (path, text), (_, old, new) in zip(made.items(), planning.SWITCH, strict=True):
            self.assertEqual(text.replace(new, old), path.read_text())
        # Once the code has moved, the old name holds a forward and the switch is made behind it.
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for path, old, _ in planning.SWITCH:
            for at, text in ((path, "# a forward"), (layout.planned(path), old)):
                (root / at).parent.mkdir(parents=True, exist_ok=True)
                (root / at).write_text(text)
        made = planning.switched(root)
        self.assertEqual({path.relative_to(root).as_posix(): text for path, text in made.items()},
                         {layout.planned(path): new for path, _, new in planning.SWITCH})
        for path, text in made.items():
            path.write_text(text)
        with self.assertRaisesRegex(ValueError, "before the cutover"):
            planning.switched(root)

    def test_a_draft_of_the_same_name_in_the_other_inbox_stops_the_carrying(self):
        at = planning.Checkout(Path(self.enterContext(tempfile.TemporaryDirectory())), None, None)
        at.draft(planning.OLD, "auto", "first")
        at.draft(planning.OLD, "manual", "same", note="old")
        at.draft(planning.NEW, "manual", "same", note="late drop")
        files = {path: path.read_text() for path in at.root.rglob("*.md")}
        with self.assertRaisesRegex(ValueError, "manual/same.intake.md, .*manual/same.md"):
            at.carry(planning.OLD, planning.NEW)
        self.assertEqual({path: path.read_text() for path in at.root.rglob("*.md")}, files)


class Code(unittest.TestCase):
    def test_each_row_names_a_file_and_the_rest_of_the_folder_stays_split(self):
        rows = {old: new for old, new in layout.PLANNED.items() if new.startswith("planning/")}
        self.assertEqual({path.rpartition("/")[0] for path in rows.values()}, {"planning/briefs", "planning/intake"})
        self.assertEqual([old for old, new in rows.items() if not any((ROOT / path).is_file() for path in (old, new))], [])
        self.assertIsNone(layout.planned("factory/briefs/brief_queue.py"))

    @cost("tool")
    def test_a_part_of_a_folder_moves_and_leaves_the_rest(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        (root / "factory/briefs").mkdir(parents=True)
        for name in ("__init__", "brief_inbox", "brief_read", "brief_queue"):
            (root / f"factory/briefs/{name}.py").write_text(INIT)
        (root / "factory/older.py").write_text('A = "factory/briefs/brief_inbox.py"\nB = "factory/briefs/brief_queue.py"\n')
        subprocess.run(["git", "init", "-q", "--template=", root], check=True, capture_output=True)
        rehearse_move.commit(root, "Before")
        part = rehearse_move.chosen(root, "factory/briefs", "planning/intake")
        self.assertEqual(rehearse_move.by_hand(root, "factory/briefs", part), ["factory/older.py (1)"])
        self.assertEqual(rehearse_move.move(root, "factory/briefs", "planning/intake"),
                         {"factory/briefs/brief_inbox.py": "planning/intake/brief_inbox.py"})
        self.assertEqual((root / "planning/intake/brief_inbox.py").read_text(), INIT)
        self.assertIn("Moved to planning/intake/brief_inbox.py.", (root / "factory/briefs/brief_inbox.py").read_text())
        for name in ("__init__", "brief_read", "brief_queue"):
            self.assertEqual((root / f"factory/briefs/{name}.py").read_text(), INIT)
        self.assertFalse((root / "planning/briefs").exists())
        # The next rehearsal has to find the moved code, and not only the old name.
        moved = rehearse_move.commit(root, "One part moved")
        copy = Path(self.enterContext(tempfile.TemporaryDirectory()))
        rehearse_move.export(root, moved, copy)
        self.assertEqual((copy / "planning/intake/brief_inbox.py").read_text(), INIT)


if __name__ == "__main__":
    unittest.main()
