"""The attention ledger uses only synthetic identities and a private, temporary database."""
import contextlib
import io
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest import mock

from factory.base import person
from factory.older import sync
import review_attention as actions
import review_index as idx


class Attention(unittest.TestCase):
    def setUp(self):
        temp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = temp / "work"
        self.root.mkdir()
        self.state = temp / "state/llm-traces"
        self.enterContext(mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.state.parent)}))
        self.enterContext(mock.patch.object(person, "at_terminal", return_value=True))
        self.enterContext(mock.patch.multiple(sync, REPO=self.root, STATE=self.state))
        self.path = idx.file(self.root)
        self.refresh()

    def refresh(self, *, later=False, issue="masked", decision="masked", delivery=None, missing=False):
        observations = []
        for i in range(1, 4 if later else 3):
            if i == 1 and missing:
                continue
            sid = f"synthetic-{i}"
            target = idx.Target(idx.digest(sid), sid, "log", idx.digest(sid + "bytes"))
            hit = idx.Hit("public-ip", f"{i:032x}", None, issue if i == 1 else "masked", decision if i == 1 else "masked")
            observations.append((target, [hit]))
        with idx.connect(self.path, create=True) as db:
            idx.replace(db, idx.scope(self.root), "test", idx.now(), observations, {"missing": int(missing)},
                        idx.stamp(self.root, self.path), False, delivery or {}, set(),
                        {(idx.digest("synthetic-1"), idx.digest("synthetic-1bytes"))} if missing else set())

    def show(self, item="R1"):
        return idx.read(self.root, ident=item)["items"][0]

    def test_batch_undo_after_restart_redo_retry_and_shared_workspace(self):
        start = self.show()["first"]
        preview = actions.preview(self.path, "snooze", ["R2", "R1", "R1", "--until", "2099-04-06"])
        self.refresh(later=True)
        a = actions.apply(self.path, preview)
        self.assertEqual(actions.apply(self.path, preview), a)
        peer = self.root.parent / "peer"
        (peer / ".jj").mkdir(parents=True)
        (peer / ".jj/repo").write_text(str(self.root / ".jj/repo"))
        self.assertEqual(idx.file(peer), self.path)
        self.refresh(later=True)
        self.assertEqual(idx.read(peer, state="snoozed")["count"], 2)
        b = actions.apply(self.path, actions.preview(idx.file(peer), "undo", [a]))
        self.assertIsNone(self.show()["reminder"])
        c = actions.apply(self.path, actions.preview(self.path, "undo", [b]))
        for ident in ("R1", "R2"):
            item = self.show(ident)
            self.assertEqual((item["reminder"], item["first"]), ("2099-04-06", start))
            self.assertEqual([row["id"] for row in item["history"]], [c, b, a])
        self.assertFalse(self.show("R3")["history"])
        self.assertEqual(actions.apply(self.path, preview), a)

    def test_stale_or_interrupted_batch_changes_no_other_member(self):
        group = actions.preview(self.path, "reopen", ["R1", "R2"])
        actions.apply(self.path, actions.preview(self.path, "seen", ["R2"]))
        with self.assertRaisesRegex(idx.Missing, "R2"):
            actions.apply(self.path, group)
        self.assertEqual(self.show()["attention"], "open")
        # Interrupt between members. Both the action and the first member must roll back.
        group = actions.preview(self.path, "reopen", ["R1", "R2"])
        with idx.connect(self.path, write=True) as db:
            db.execute("""CREATE TRIGGER cut BEFORE INSERT ON action_items WHEN NEW.item=2
                          BEGIN SELECT RAISE(ABORT, 'interrupted'); END""")
        with self.assertRaises(sqlite3.DatabaseError):
            actions.apply(self.path, group)
        self.assertFalse(self.show()["history"])
        self.assertEqual(self.show("R2")["attention"], "seen")

    def test_cli_preview_holds_no_lock_and_asks_once(self):
        out = io.StringIO()
        def confirm(prompt):
            self.refresh(later=True)
            return "yes"
        with mock.patch.object(sync, "Operation", side_effect=AssertionError), contextlib.redirect_stdout(out), \
                mock.patch("builtins.input", side_effect=confirm) as ask:
            self.assertEqual(sync.locked("review", ["seen", "R2", "R1"]), 0)
            ask.assert_called_once()
        self.assertIn("R1", out.getvalue())
        self.assertIn("R2", out.getvalue())
        action = self.show()["history"][0]["id"]
        with mock.patch("builtins.input", side_effect=AssertionError), contextlib.redirect_stdout(out):
            self.assertEqual(sync.locked("review", ["retry", action]), 0)
        self.assertEqual(len(self.show()["history"]), 1)
        with mock.patch.object(person, "at_terminal", return_value=False), mock.patch("builtins.input", side_effect=AssertionError):
            with self.assertRaises(idx.Missing):
                actions.run(self.path, ["reopen", "R1"])

    def test_new_information_interrupts_attention_and_errors_remain_visible(self):
        def snooze():
            plan = actions.preview(self.path, "snooze", ["R1", "--until", "2099-04-06"])
            actions.apply(self.path, plan)
            self.assertFalse(self.show()["due"])
        snooze()
        self.refresh()
        self.assertFalse(self.show()["due"])
        self.refresh(issue="warning", decision="check")
        self.assertTrue(self.show()["due"])
        snooze()
        self.refresh(decision="restoration eligible")
        self.assertTrue(self.show()["due"])
        snooze()
        self.refresh(missing=True)
        self.assertTrue(self.show()["due"])
        self.refresh(issue="error", decision="check")
        snooze()
        self.assertEqual(idx.read(self.root)["items"][0]["id"], "R1")
        sha = idx.digest("synthetic-1bytes")
        self.refresh(issue="error", decision="check", delivery={(idx.digest("synthetic-1"), sha): ("published", sha)})
        self.assertTrue(self.show()["due"])
        self.assertEqual(self.show()["reminder"], "2099-04-06")

    def test_concurrent_confirmation_and_backup_keep_one_action_without_moving_any_other_file(self):
        from concurrent.futures import ThreadPoolExecutor
        plan = actions.preview(self.path, "snooze", ["R1", "--until", "2099-01-10"])
        before = self.show()
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(list(pool.map(lambda _: actions.apply(self.path, plan), range(2))),
                             [plan.action, plan.action])
        self.assertEqual(len(self.show()["history"]), 1)
        with mock.patch.object(idx, "now", return_value="2099-01-10T00:00:00+00:00"):
            self.assertTrue(self.show()["due"])
        backup = self.path.with_name("backup.sqlite")
        with contextlib.closing(sqlite3.connect(self.path)) as src, contextlib.closing(sqlite3.connect(backup)) as dest:
            src.backup(dest)
        backup.chmod(0o600)
        actions.apply(backup, actions.preview(backup, "undo", [plan.action]))
        with idx.connect(backup) as db:
            self.assertEqual(idx.schedule(db, 1)[0], before["attention"])
        self.assertEqual(self.show()["attention"], "snoozed")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_growth_and_an_unrelated_workspace_do_not_interrupt_a_reminder_or_make_undo_stale(self):
        pending = actions.preview(self.path, "snooze", ["R1", "--until", "2099-07-01"])
        self.assertEqual(pending.action, "A1")
        sid = "synthetic-1"
        def update(scope, name, held=False):
            observations = []
            if name:
                target = idx.Target(idx.digest(sid), None if held else sid, "log", idx.digest(name))
                observations.append((target, [idx.Hit("public-ip", f"{1:032x}", None, "masked", "masked")]))
            with idx.connect(self.path, create=True) as db:
                idx.replace(db, scope, "test", idx.now(), observations, {"missing": 1}, idx.stamp(self.root, self.path),
                            False, {}, {idx.digest(sid)} if held else set(), {(idx.digest("elsewhere"), idx.digest("bytes"))})
        update(idx.scope(self.root), "longer")
        action = actions.apply(self.path, pending)
        update("another", None)
        self.assertFalse(self.show()["due"])
        update(idx.scope(self.root), "longer still", held=True)
        self.assertFalse(self.show()["due"])
        actions.apply(self.path, actions.preview(self.path, "undo", [action]))
        self.assertIsNone(self.show()["reminder"])

    def test_a_changed_observation_rejects_the_whole_preview_and_an_undo_does_not_hide_new_evidence(self):
        action = actions.apply(self.path, actions.preview(self.path, "seen", ["R1"]))
        pending = actions.preview(self.path, "seen", ["R1", "R2"])
        self.refresh(issue="warning", decision="check")
        with self.assertRaisesRegex(idx.Missing, "R1"):
            actions.apply(self.path, pending)
        self.assertEqual(self.show("R2")["history"], [])
        actions.apply(self.path, actions.preview(self.path, "undo", [action]))
        self.assertTrue(self.show()["newEvidence"])

    def test_nonempty_refusal_today_and_past_dates_never_change_attention(self):
        with mock.patch("builtins.input", return_value="no"), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(actions.run(self.path, ["seen", "R1", "R2"]), 1)
        for day in (idx.now()[:10], "2000-01-01", "2099-02-30"):
            with self.assertRaises(idx.Missing):
                actions.preview(self.path, "snooze", ["R1", "R2", "--until", day])
        for item in ("R1", "R2"):
            self.assertEqual(self.show(item)["history"], [])
            self.assertEqual(self.show(item)["attention"], "open")

    def test_an_overtaken_action_cannot_be_undone_even_after_returning_to_the_same_schedule(self):
        first = actions.apply(self.path, actions.preview(self.path, "seen", ["R1", "R2"]))
        for verb in ("reopen", "seen"):
            actions.apply(self.path, actions.preview(self.path, verb, ["R2"]))
        self.assertEqual(self.show()["attention"], self.show("R2")["attention"])
        with self.assertRaisesRegex(idx.Missing, "R2"):
            actions.preview(self.path, "undo", [first])
        self.assertEqual(len(self.show()["history"]), 1)
