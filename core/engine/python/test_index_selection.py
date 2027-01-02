"""The index may use only the frozen, invented roots approved by the current scan."""
from contextlib import closing
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from uuid import UUID

from itl_jsonl import ReadGap
from itl_session_index import refresh_selection
from itl_session_sources import discover
from itl_session_types import session_handle
from test_antigravity import image
from test_index_attempts import DATA, LINK
from test_session_sources import line, write


class SelectedIndex(unittest.TestCase):
    def setUp(self):
        self.project = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.tree = self.project / "private-checkout"
        self.tree.mkdir()
        self.store = self.project / "producer"
        self.sid = str(UUID(int=151))
        self.start = line(type="session_meta", payload=dict(id=self.sid, cwd=str(self.tree)))
        self.path = self.rollout(self.sid, self.start)
        self.db = self.enterContext(closing(sqlite3.connect(":memory:")))

    def rollout(self, sid, data):
        return write(self.store / "codex/sessions/2026/12/01" / f"rollout-test-{sid}.jsonl", data)

    def scan(self, **changes):
        defaults = dict(repository="private-repository", worktrees=[self.tree], policy="private-policy",
                        retention_days={"codex": None}, excluded=[])
        return discover(self.project, **{**defaults, **changes})

    def check(self, selection, inputs, **changes):
        opts = {"policy": "private-policy", **changes}
        current = refresh_selection(self.db, selection, inputs, **opts)
        with closing(sqlite3.connect(":memory:")) as clean:
            self.assertEqual(current, refresh_selection(clean, selection, inputs, **opts))
        return current

    def test_selected_generation_policy_and_exact_launcher_cut_change_together(self):
        selection = self.scan()
        root, = selection.roots
        inputs = {root.stream: (self.sid, self.start)}
        first = self.check(selection, inputs)
        self.assertEqual(first["selection"]["gaps"], [["codex", "unknown-retention"]])
        source = first["sources"][root.stream]
        self.assertEqual(source["generation"], 0)
        self.assertEqual(source["policy"], root.policy)
        self.assertEqual(source["snapshot"]["session"], root.session)
        pin = replace(LINK, thread=root.session, stream=root.stream, cut=source["lineage"]["cut"])
        args = dict(launcher=DATA, bindings=[pin])
        bound = self.check(selection, inputs, **args)
        self.assertEqual(bound["launcher"]["attempts"][0]["state"], "bound")
        changed = self.scan(previous=selection, policy="different")
        with self.assertRaisesRegex(ReadGap, "different-selection"):
            refresh_selection(self.db, changed, inputs, policy="private-policy")
        result = self.check(changed, inputs, policy="different", **args)
        self.assertEqual(result["launcher"]["attempts"][0]["state"], "unavailable")
        self.assertNotIn("private-", " ".join(self.db.iterdump()))
        self.assertNotIn(self.sid, json.dumps(result))

    def test_incomplete_scan_keeps_old_state_but_explicit_exclusion_withdraws_it(self):
        initial = self.scan()
        root, = initial.roots
        inputs = {root.stream: (self.sid, self.start)}
        first = self.check(initial, inputs)
        before = self.db.total_changes
        self.path.rename(self.project / "outside")
        missing = self.scan(previous=initial)
        self.assertEqual(missing.missing, (("codex", root.session, root.stream),))
        with self.assertRaisesRegex(ReadGap, "incomplete-selection"):
            refresh_selection(self.db, missing, {}, policy="private-policy")
        self.assertEqual(self.db.total_changes, before)
        self.assertEqual(self.db.execute("SELECT pin FROM sources").fetchone()[0], first["sources"][root.stream]["pin"])
        self.path.write_bytes(self.start)
        denied = self.scan(previous=missing, excluded=[self.sid], hint=self.path)
        self.assertTrue(denied.complete)
        with self.assertRaisesRegex(ReadGap, "different-selection"):
            refresh_selection(self.db, denied, inputs, policy="private-policy")
        with self.assertRaisesRegex(ReadGap, "unselected-report"):
            self.check(denied, {}, launcher=DATA, reports=[dict(session=root.session)])
        self.assertEqual(self.check(denied, {})["sources"], {})
        restored = self.scan(previous=denied)
        later = self.check(restored, inputs)
        self.assertGreater(later["sources"][root.stream]["generation"], 0)
        self.assertNotEqual(later["sources"][root.stream]["pin"], first["sources"][root.stream]["pin"])

    def test_a_same_length_tail_change_or_wrong_session_cannot_reuse_the_cut(self):
        data = self.start + b"tail"
        self.path.write_bytes(data)
        chosen = self.scan()
        root, = chosen.roots
        prior = self.check(chosen, {root.stream: (self.sid, data)})
        self.assertEqual(prior["sources"][root.stream]["pending_bytes"], 4)
        before = self.db.total_changes
        for inputs in ({}, {root.stream: (self.sid, self.start + b"fail")},
                       {root.stream: ("other", data)}, {root.stream: (self.sid, self.start)}):
            with self.assertRaises(ReadGap):
                refresh_selection(self.db, chosen, inputs, policy="private-policy")
        self.assertEqual(self.db.total_changes, before)
        self.path.write_bytes(self.start)
        truncated = self.scan(previous=chosen)
        fresh = self.check(truncated, {root.stream: (self.sid, self.start)})
        self.assertEqual(fresh["sources"][root.stream]["generation"], 1)

    def test_reordering_pinned_reports_is_a_no_op_and_failure_rolls_back_all_views(self):
        other = str(UUID(int=169))
        data = line(type="session_meta", payload=dict(id=other, cwd=str(self.tree)))
        self.rollout(other, data)
        selected = self.scan()
        pairs = {session_handle("codex", sid): (sid, body) for sid, body in ((self.sid, self.start), (other, data))}
        inputs = {r.stream: pairs[r.session] for r in selected.roots}
        reports = [dict(schema="itl-tools/v1", session=r.session, head="f"*64, invocations=[])
                   for r in selected.roots]
        first = self.check(selected, inputs, launcher=DATA, reports=reports)
        before = self.db.total_changes
        self.assertEqual(self.check(selected, inputs, launcher=DATA, reports=reports[::-1]), first)
        self.assertEqual(self.db.total_changes, before)
        off = self.scan(previous=selected, retention_days={"codex": "logging-off"})
        self.db.execute("""CREATE TEMP TRIGGER stop BEFORE INSERT ON projections WHEN NEW.name='selection'
                        BEGIN SELECT RAISE(ABORT, 'interrupted'); END""")
        with self.assertRaisesRegex(sqlite3.IntegrityError, "interrupted"):
            self.check(off, {})
        self.db.execute("DROP TRIGGER stop")
        before = self.db.total_changes
        self.assertEqual(self.check(selected, inputs, launcher=DATA, reports=reports), first)
        self.assertEqual(self.db.total_changes, before)
        withdrawn = self.check(off, {})
        self.assertEqual(withdrawn["sources"], {})
        self.assertEqual(withdrawn["selection"]["logging_off"], ["codex"])
        self.assertNotIn("launcher", withdrawn)

    def test_a_selected_antigravity_companion_alone_cannot_supply_steps(self):
        sid = str(UUID(int=72))
        home = self.store / "agy"
        home.mkdir()
        with closing(sqlite3.connect(home / "conversation_summaries.db")) as db:
            db.execute("CREATE TABLE conversation_summaries(conversation_id, workspace_uris, parent_conversation_id)")
            db.execute("CREATE TABLE conversation_parents(conversation_id, parent_id)")
            db.execute("INSERT INTO conversation_summaries VALUES(?,?,NULL)", (sid, json.dumps([self.tree.as_uri()])))
            db.commit()
        step = dict(step_index=7, conversation_id=sid, kind="checkpoint")
        data = line(**step)
        write(home / "brain" / sid / ".system_generated/logs/transcript_full.jsonl", data)
        selection = self.scan(retention_days={"agy": 14})
        root, = selection.roots
        inputs = {root.stream: (sid, data)}
        with self.assertRaisesRegex(ReadGap, "different-selection"):
            self.check(selection, inputs)
        steps = image(step, dict(step, step_index=9))
        result = self.check(selection, inputs, databases={root.stream: steps})
        agy = result["sources"][root.stream]
        self.assertEqual(agy["generation"], 0)
        self.assertEqual(agy["database_sha256"], sha256(steps).hexdigest())
        self.assertEqual(agy["companion"]["gaps"], [dict(why="missing-step", step=9, line=None)])
        self.assertNotIn("accounting", agy)
