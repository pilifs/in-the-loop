"""Exercise the actual Pairs operations on a disposable journal model, checkout and writer."""
from dataclasses import replace
from functools import cache
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.python import itl_work as itl
from factory import run, test_pairs_desk as desk
from factory.base import pairing
from factory.base.problem import Problem
from factory.landing.writer_ledger import Ledger
from factory.services import pair_evidence, pair_finish, pair_moves, pairs


class Journal:
    """Minimal ITL event and value fixture. A query can race a write even at the same event count."""

    def __init__(self):
        self.names, self.rows, self.queues = {}, [], {}
        self.version = 0

    def status(self):
        return dict(head=f"{self.version:064x}", seq=len(self.rows))

    def value(self, name):
        return self.names.get(name, (None, 0))

    def show(self, identity):
        return next((r for r in self.rows if r["event"]["id"] == identity), None)

    def events(self, newest=False, limit=None, **keys):
        found = [r for r in self.rows if all(r["event"].get(k, r["event"]["data"].get(k)) == v
                                              for k, v in keys.items())]
        return iter((found[::-1] if newest else found)[:limit])

    def answer(self, q):
        if "value" in q:
            value, generation = self.value(q["value"])
            return dict(name=q["value"], value=value, generation=generation)
        if "show" in q:
            return self.show(q["show"])
        if "status" in q:
            return dict(paused=False, events=len(self.rows))
        query = q["list"]
        if "consumer" in query:
            return dict(events=self.queues.get(query["consumer"], []))
        return dict(events=list(self.events(newest=query["newest"], limit=query["limit"], **query["keys"])))

    def ask(self, *questions):
        return dict(**self.status(), answers=[self.answer(q) for q in questions])

    def apply(self, *changes, expect=None, **kwargs):
        if expect and expect != self.status()["head"]:
            raise itl.Refused("headMoved", "changed")
        for change in changes:
            if "record" in change:
                self.rows.append(dict(seq=len(self.rows)+1, recorded=dict(at=1), event=change["record"]))
            elif "put" in change:
                put = change["put"]
                assert self.value(put["name"])[1] == put["expect"]
                self.names[put["name"]] = (put["value"], put["expect"] + 1)
            else:
                check = change["check"]
                if "name" in check:
                    assert self.value(check["name"])[1] == check["generation"]
                else:
                    assert not any(r["seq"] > check["after"] for r in self.events(**check["keys"]))
        self.version += 1


@cache
def ledger_image(indexed):
    """Build the schema once. Each test gets a private copy of the closed database."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "events.sqlite"
        with Ledger(path) as ledger:
            if indexed:
                ledger.advance(None, desk.DESCRIPTOR, dict(id="accepted", kind="CommitLanded", after=desk.MERGE), [])
        return path.read_bytes()


class Finish(unittest.TestCase):
    def room(self, name, path):
        return pairs.Pairs(path, work=self.work, actor=itl.agent("codex", name))

    def setUp(self):
        self.top = self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.dict(os.environ, XDG_STATE_HOME=str(self.top / "state")))
        common = self.top / "common"
        (common / "itl").mkdir(parents=True)
        (common / "itl/repository").write_text("1"*32)
        self.enterContext(patch.object(pairing, "common_dir", return_value=common))
        self.enterContext(patch.object(pairing, "location", side_effect=lambda path: path.name))
        self.enterContext(patch.object(pair_moves, "ready"))
        self.work = Journal()
        self.file = self.top / "report"
        self.file.write_text("review")
        self.writer = desk.authority()
        self.writer.directory = self.top / "writer"
        self.ledger = self.writer.directory / "events.sqlite"
        self.writer.directory.mkdir()
        self.ledger.write_bytes(ledger_image(True))
        self.enterContext(patch.object(pair_evidence, "LocalAuthority", return_value=self.writer))
        self.enterContext(patch.object(pair_moves, "available"))
        self.enterContext(patch.object(pair_moves, "verify_scope"))
        self.enterContext(patch.object(pair_moves, "line", return_value=desk.TIP))
        self.enterContext(patch.object(pair_moves.landing, "is_ancestor", return_value=True))
        self.disk = self.enterContext(patch.object(pair_finish, "clean_on_disk", return_value=True))
        self.files = {}
        self.snapshots = self.enterContext(patch.object(pair_moves, "inspect", side_effect=self.inspect))
        self.moves = self.enterContext(patch.object(pair_moves, "jj", side_effect=self.move))
        pair_moves.ready.side_effect = self.inspect
        self.worker, self.reviewer = self.editor("Bee", "worker"), self.editor("Fir", "reviewer")
        self.report(self.worker)
        self.report(self.reviewer)

    def editor(self, name, role):
        path = self.root / name
        path.mkdir()
        self.files[path] = pair_moves.Snapshot("a"*40, "change", desk.REV, False)
        room = self.room(name, path)
        room.identity = room.join(name, role, "wood", "trees")
        room.state = "handoff" if role == "worker" else "reviewed"
        return room

    def report(self, room, *, phase="phase", base=desk.BASE, rev=desk.REV):
        room.status(room.state, phase, rev, base, self.file)
        room.boundary(*room.current(), "stop", None)

    def inspect(self, root, *args, **kw):
        return self.files[root]

    def move(self, root, *args, **kw):
        self.assertEqual(args[0], "new")
        self.files[root] = pair_moves.Snapshot("b"*40, "next", desk.TIP, False)

    def finish(self, who=None, *, apply=True, rev=desk.REV, assignment=None):
        room = who or self.worker
        return pair_finish.Finish(room, assignment or room.identity, rev).run(apply)

    def test_preview_both_roles_merge_and_old_close_after_name_reuse(self):
        w, r = self.worker, self.reviewer
        head = w.work.status()["head"]
        before = self.finish(apply=False)
        self.assertEqual((before["state"], before["inclusion"]), ("ready", "accepted"), before)
        self.assertEqual(w.work.status()["head"], head)
        self.snapshots.assert_called_once_with(w.root, snapshot=False)
        self.moves.assert_not_called()
        done = self.finish()
        self.assertEqual((done["workspace"], done["state"]), ("moved", "closed"), done)
        self.assertEqual(r.current()[0].id, r.identity)
        self.writer.receipt.return_value = None
        self.files[r.root] = replace(self.files[r.root], parent=desk.TIP)
        other = self.finish(r)
        self.assertEqual((other["workspace"], other["state"], other["inclusion"]),
                         ("current", "closed", "indirect"), other)
        current = w.join("Bee", "worker", "wood", "second")
        self.assertEqual(self.finish()["state"], "already-closed")
        self.assertEqual(w.current()[0].id, current)
        self.assertFalse(self.finish(rev=desk.TIP)["closed"])
        self.assertEqual(self.moves.call_count, 1)

    def test_requires_exact_owner_stop_unambiguous_review_and_completed_advice(self):
        w, r = self.worker, self.reviewer
        with self.assertRaises(Problem):
            self.finish(rev=desk.REV[:12])
        self.assertFalse(self.finish(assignment=r.identity)["closed"])
        self.report(r, base="f"*40)
        self.assertIn("phase", self.finish()["message"])
        self.report(r)
        w.status("handoff", "phase", desk.REV, desk.BASE, self.file)
        self.assertIn("stop", self.finish()["message"])
        w.boundary(*w.current(), "handoff", None)
        self.assertIn("stop", self.finish()["message"])
        w.boundary(*w.current(), "stop", None)
        for stage in ("held", "inbox"):
            with patch.dict(self.work.queues, {pairs.address(stage, w.identity): [object()]}):
                previous = self.work.status()
                self.assertIn("advice", self.finish()["message"])
                self.assertEqual(previous, self.work.status())
        w.status("working", "again")
        self.report(w)
        self.assertIn("resumed", self.finish()["message"])
        self.report(r)
        replacement = self.room("new", w.root)
        replacement.join("Bee", "worker", "wood", "trees", replace=w.identity)
        self.assertFalse(self.finish()["closed"])
        self.assertFalse(self.finish(replacement, assignment=w.identity)["closed"])
        self.moves.assert_not_called()

    def test_dirty_unlanded_missing_ledger_and_contradiction_stop_before_sync(self):
        w = self.worker
        clean = self.files[w.root]
        self.files[w.root] = replace(clean, dirty=True)
        self.assertIn("uncommitted", self.finish()["message"])
        self.files[w.root] = clean
        self.writer.receipt.return_value = None
        self.writer.ancestor.return_value = False
        self.assertFalse(self.finish()["closed"])
        self.writer.ancestor.return_value = True
        self.writer.receipt.return_value = dict(desk.receipt(), state="broken")
        self.assertFalse(self.finish()["closed"])
        self.writer.receipt.return_value = desk.receipt()
        with patch.object(self.writer, "mode", return_value={"mode": "paused"}):
            self.assertIn("Writer", self.finish()["message"])
        self.ledger.unlink()
        self.assertIn("ledger", self.finish()["message"])
        self.assertFalse(self.ledger.exists())
        self.moves.assert_not_called()

    # guards: esc-c37dfdc42abd4a6b8a13d27f821d8462
    def test_unindexed_landing_never_reads_as_zero_pending(self):
        self.ledger.write_bytes(ledger_image(False))
        for apply in (False, True):
            answer = self.finish(apply=apply)
            self.assertEqual(answer["state"], "stopped", answer)
            self.assertIn("cursor", answer["message"])
            self.assertNotIn("pending", answer)
        self.writer.receipt.return_value = None
        with Ledger(self.ledger) as ledger:
            ledger.advance(None, desk.BASE, dict(id="old", kind="CommitLanded", after=desk.BASE), [])
            self.assertIn("cursor", self.finish()["message"])
            ledger.advance(desk.BASE, desk.DESCRIPTOR, dict(id="new", kind="CommitLanded", after=desk.MERGE), [])
        self.moves.assert_not_called()
        self.assertEqual(self.finish(apply=False)["state"], "ready")

    # guards: esc-7cac9fcdbbb643f8910cb7856396eca8
    def test_merge_follow_up_blocks_even_when_the_incoming_commit_has_no_deliveries(self):
        with Ledger(self.ledger) as ledger:
            ledger.insert_event(dict(id="merge", kind="CommitLanded", after=desk.MERGE), ["one", "two"])
            self.assertFalse(ledger.lookup(commit=desk.REV, deliveries=True))
        for apply in (False, True):
            result = self.finish(apply=apply)
            self.assertEqual((result["state"], result["pending"]), ("stopped", 2), result)
            self.assertIn(desk.MERGE, result["message"])
        self.moves.assert_not_called()
        with Ledger(self.ledger) as ledger:
            ledger.db.execute("UPDATE deliveries SET state='done' WHERE event='merge'")
        self.assertEqual(self.finish(apply=False)["state"], "ready")
        with Ledger(self.ledger) as ledger:
            ledger.insert_event(dict(id="incoming", kind="CommitLanded", after=desk.REV), ["one"])
        self.writer.receipt.return_value = dict(desk.receipt(), candidate=desk.REV, after=desk.REV,
            evidence=dict(desk.receipt()["evidence"], candidate=desk.REV))
        direct = self.finish()
        self.assertEqual((direct["pending"], direct["followUpCommits"]), (1, [desk.REV]))
        self.moves.assert_not_called()

    def test_both_editors_can_finish_while_the_writer_owns_the_projection(self):
        # A landed branch can have deliveries on its incoming revision and its merge.
        with Ledger(self.ledger) as ledger:
            ledger.insert_event(dict(id="incoming", kind="CommitLanded", after=desk.REV), ["metrics"])
            ledger.insert_event(dict(id="merge", kind="CommitLanded", after=desk.MERGE), ["metrics", "notify"])
            ledger.db.execute("UPDATE deliveries SET due=4102444800 WHERE consumer='metrics'")
        blocked = self.finish()
        self.assertEqual((blocked["state"], blocked["pending"]), ("stopped", 1))
        self.moves.assert_not_called()
        with Ledger(self.ledger) as ledger:
            ledger.db.execute("UPDATE deliveries SET state='done' WHERE consumer='notify'")
        for state in ("pending", "leased", "waiting", "retry", "blocked"):
            with Ledger(self.ledger) as ledger:
                ledger.db.execute("UPDATE deliveries SET state=? WHERE consumer='metrics'", (state,))
            result = self.finish(apply=False)
            self.assertEqual((result["state"], result["pending"]), ("ready", 0), result)
            self.assertNotIn("metrics", json.dumps(result))
        for editor in (self.worker, self.reviewer):
            with patch.object(pairs, "Pairs", return_value=editor):
                out = []
                code = run.run(["pairs", "finish", editor.identity, desk.REV, "--apply"], out=out.append)
                self.assertEqual(code, 0, out)
                self.assertNotIn("metrics", "".join(out))
                self.assertTrue(self.finish(editor)["closed"])
        with Ledger(self.ledger, readonly=True) as ledger:
            for event in ("incoming", "merge"):
                row, = ledger.lookup(event=event, consumer="metrics", deliveries=True)
                self.assertEqual((row["state"], row["due"]), ("blocked", 4102444800))

    def test_a_replayed_parent_needs_the_actual_writer_mapping_for_both_seats(self):
        from factory.base.refs import JOURNAL
        receipt = desk.receipt()
        receipt.update(schema="itl-commit-writer/v1", parents=[desk.BASE], tree="f"*40, phase=None,
                       pairReplay=dict(version=1, original=desk.REV, request="1"*64))
        receipt["evidence"]["tree"] = receipt["tree"]
        self.writer.receipt.return_value = receipt
        self.writer.ref = lambda name: desk.DESCRIPTOR if name == JOURNAL else None
        self.writer.ancestor.side_effect = lambda old, new: old != desk.REV
        pair_moves.landing.is_ancestor.side_effect = lambda root, old, new: old != desk.REV
        self.assertEqual(self.finish(apply=False)["state"], "ready")
        receipt["pairReplay"]["original"] = desk.TIP
        self.assertEqual(self.finish()["state"], "stopped")
        self.moves.assert_not_called()
        receipt["pairReplay"]["original"] = desk.REV
        for seat in (self.worker, self.reviewer):
            self.assertEqual(self.finish(seat)["state"], "closed")

    def test_interruption_after_workspace_move_and_after_successful_close(self):
        w = self.worker
        def interrupted(*args, **kw):
            self.move(*args, **kw)
            raise OSError("interrupted")
        self.moves.side_effect = interrupted
        self.assertEqual(self.finish()["workspace"], "unconfirmed")
        self.assertTrue(w.work.value("pairs/moving/Bee")[0])
        real = w.close
        def lost(**options):
            real(**options)
            raise itl.Unrecorded("lost reply")
        with patch.object(w, "close", side_effect=lost):
            recovered = self.finish()
        self.assertTrue(recovered["reconciled"], recovered)
        self.assertEqual(recovered["state"], "already-closed", recovered)
        self.assertEqual(self.moves.call_count, 1)
        self.assertEqual(len(list(w.work.events(kind="PairMoveChecked"))), 1)

    def test_peer_change_during_sync_and_between_final_check_and_close(self):
        w, r = self.worker, self.reviewer
        def amend(*args, **kw):
            self.move(*args, **kw)
            r.status("working", "again")
        self.moves.side_effect = amend
        answer = self.finish()
        self.assertEqual((answer["workspace"], answer["closed"]), ("moved", False), answer)
        self.assertEqual(w.current()[0].id, w.identity)
        self.report(r)
        advanced = "f"*40
        def advance(root, *args):
            self.writer.look.return_value = {desk.LINE: (advanced, None), desk.JOURNAL: (desk.DESCRIPTOR, dict(after=advanced))}
            return self.files[root]
        with patch.object(pair_moves, "ready", side_effect=advance):
            self.assertIn("Line changed", self.finish()["message"])
        self.writer.look.return_value = desk.authority().look.return_value
        original = w.work.apply
        def race(*changes, **kwargs):
            original(r.record("PairHandoff", "f"*32, dict(member=r.identity, state="working", phase="other"), [r.identity]))
            return original(*changes, **kwargs)
        with patch.object(w.work, "apply", side_effect=race):
            answer = self.finish()
        self.assertFalse(answer["closed"], answer)
        self.assertEqual(w.current()[0].id, w.identity)
        self.assertEqual(self.moves.call_count, 1)

    def test_cli_explains_stopped_clean_and_synced_without_advancing_a_boundary(self):
        w = self.worker
        def invoke(*options):
            result = []
            with patch.object(pairs, "Pairs", return_value=w):
                rc = run.run(["pairs", "finish", w.identity, desk.REV, "--json", *options], out=result.append)
            return rc, json.loads(result[0])
        head = self.work.status()
        self.disk.return_value = False
        rc, result = invoke()
        self.assertEqual((rc, result["state"]), (3, "stopped"))
        self.disk.return_value = True
        rc, result = invoke()
        self.assertEqual((rc, result["state"]), (0, "ready"))
        self.assertEqual(head, self.work.status())
        with patch.object(pair_finish, "follow_up", return_value=[{"state": "waiting"}]):
            rc, result = invoke("--apply")
            self.assertEqual((rc, result["pending"]), (3, 1))
        self.moves.assert_not_called()
        self.assertEqual(invoke("--apply")[1]["state"], "closed")
        self.assertEqual(len(list(self.work.events(kind="PairBoundary", member=w.identity))), 1)

    def test_report_changes_after_intent_before_jj_then_reconcile_without_a_second_move(self):
        w, r = self.worker, self.reviewer
        real = self.work.apply
        def amend(*changes, **kwargs):
            real(*changes, **kwargs)
            if any(c.get("record", {}).get("kind") == "PairMove" for c in changes):
                r.status("working", "again")
        with patch.object(self.work, "apply", side_effect=amend):
            interrupted = self.finish()
        self.assertEqual(interrupted["workspace"], "unconfirmed")
        self.assertFalse(interrupted["closed"])
        self.report(r)
        result = self.finish()
        self.assertEqual((result["workspace"], result["closed"]), ("unchanged", False), result)
        self.assertFalse(w.work.value("pairs/moving/Bee")[0])
        self.moves.assert_not_called()
        self.assertTrue(self.finish()["closed"])
        self.assertEqual(self.moves.call_count, 1)

    def test_moving_partner_newer_revision_and_unlanded_parent(self):
        w, r = self.worker, self.reviewer
        with patch.dict(self.work.names, {"pairs/moving/Fir": ("f"*32, 1)}):
            self.assertIn("move", self.finish()["message"])
        self.report(w, rev=desk.TIP)
        self.assertFalse(self.finish()["closed"])
        self.report(w)
        self.report(r)
        pair_moves.landing.is_ancestor.return_value = False
        self.assertIn("unlanded", self.finish()["message"])
        self.moves.assert_not_called()
