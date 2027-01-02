"""The disposable producer layout, with no checkout history, callback or client process."""
from contextlib import closing
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from uuid import UUID

from itl_jsonl import ReadGap, read_jsonl
from itl_session_sources import discover
from itl_session_types import session_handle


def line(**fields):
    return (json.dumps(fields) + "\n").encode()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def prompt(tree):
    return line(type="user", cwd=str(tree), message=dict(role="user", content="invented private prompt"))


SID, HELPER, DENIED, AGY = (str(UUID(int=i)) for i in range(1, 5))


class Sources(unittest.TestCase):
    def setUp(self):
        self.top = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.a, self.b = self.top / "checkout", self.top / "other"
        self.home = self.top / "producer"
        for tree in (self.a, self.b):
            tree.mkdir()
            self.claude(tree).mkdir(parents=True)
        self.codex = self.home / "codex/sessions/2026/12/01"
        self.codex.mkdir(parents=True)
        self.options = dict(repository="invented-project", worktrees=[self.a, self.b], policy="rules-v1",
                            retention_days={"claude": 30, "codex": "unknown"}, excluded={DENIED})

    def claude(self, tree):
        return self.home / "claude/projects" / re.sub("[^A-Za-z0-9]", "-", str(tree))

    def rollout(self, sid, tree, prefix="demo", **extra):
        payload = dict(id=sid, cwd=str(tree), **extra)
        return write(self.codex / f"rollout-{prefix}-{sid}.jsonl", line(type="session_meta", payload=payload))

    def scan(self, **changes):
        return discover(self.top, **{**self.options, **changes})

    def test_two_worktrees_quiet_root_and_no_authority_from_hints(self):
        quiet = write(self.claude(self.a) / "quiet.jsonl", prompt(self.a))
        write(self.claude(self.a) / "quiet/subagents/child.jsonl", prompt(self.a))
        write(self.claude(self.b) / quiet.name, prompt(self.b))
        self.rollout(SID, self.a)
        self.rollout(HELPER, self.a, source={"subagent": {}})
        self.rollout(str(UUID(int=8)), self.a / ".scratch")
        self.rollout(str(UUID(int=9)), self.top / "elsewhere")
        denied = self.rollout(DENIED, self.a)
        denied.write_bytes(b"not even valid metadata")
        write(self.claude(self.b) / (DENIED + ".jsonl"), prompt(self.a))
        result = self.scan()
        self.assertTrue(result.complete)
        self.assertEqual(result.gaps, (("codex", "unknown-retention"),))
        self.assertEqual(result.excluded, 2)
        self.assertEqual(len(result.roots), 3)
        self.assertEqual(len({r.stream for r in result.roots}), 3)
        self.assertEqual(len({r.worktree for r in result.roots}), 2)
        for hint in (denied, quiet, self.top.parent, {"id": DENIED}, self.top / "missing"):
            self.assertEqual(self.scan(hint=hint, worktrees=[self.b, self.a]), result)
        self.assertTrue({r.stream for r in result.roots}.isdisjoint(
            r.stream for r in self.scan(repository="another").roots))
        for private in (str(self.top), "quiet", SID, DENIED, "invented", "rules-v1"):
            self.assertNotIn(private, json.dumps(asdict(result)) + repr(result))

    def test_reader_boundary_append_truncate_equal_length_rewrite_and_replace(self):
        path = write(self.claude(self.a) / "quiet.jsonl", prompt(self.a))
        prior = reading = None
        message = prompt(self.a)
        for generation, data in enumerate((message * 2, message, message.replace(b"private", b"PRIVATE"), message)):
            if generation == 3:
                path.rename(path.with_suffix(".old"))
            path.write_bytes(data)
            result = self.scan(previous=prior)
            root, = result.roots
            self.assertEqual(root.generation, generation)
            self.assertEqual(root.sha256, sha256(data).hexdigest())
            args = dict(stream=root.source, generation=generation, policy="rules-v1")
            if reading:
                with self.assertRaisesRegex(ReadGap, "different-generation"):
                    read_jsonl("claude", "quiet", data, previous=reading, **args)
            reading = read_jsonl("claude", "quiet", data, **args)
            self.assertEqual((reading.stream, reading.policy), (root.stream, root.policy))
            path.write_bytes(data + prompt(self.a))
            prior = self.scan(previous=result)
            self.assertEqual(prior.roots[0].generation, generation)
            self.assertEqual(self.scan(previous=prior, hint=path), prior)
            # Return to the original size before the same-length rewrite.
            if generation == 1:
                path.write_bytes(data)
                prior = result
        changed = self.scan(previous=prior, policy="rules-v2")
        self.assertNotEqual(changed.roots[0].policy, prior.roots[0].policy)
        self.assertEqual(changed.roots[0].stream, prior.roots[0].stream)

    def test_exclusion_withdraws_across_trees_even_after_rotation(self):
        paths = [write(self.claude(t) / "quiet.jsonl", prompt(t)) for t in (self.a, self.b)]
        before = self.scan()
        paths[0].rename(paths[0].with_suffix(".old"))
        write(paths[0], prompt(self.a))
        after = self.scan(excluded={"quiet"}, previous=before, hint=paths[0])
        self.assertEqual((after.roots, after.excluded, after.complete), ((), 2, True))
        returned = self.scan(previous=after)
        self.assertTrue(all(r.generation == 1 for r in returned.roots))
        for invalid in ("quiet", {"quiet": True}, [None], None, ["quiet.jsonl"]):
            with self.assertRaisesRegex(ValueError, "invalid discovery inputs"):
                self.scan(excluded=invalid)

    def test_unknown_retention_is_neither_disabled_nor_proof_of_expiry(self):
        path = self.rollout(SID, self.b)
        before = self.scan(retention_days={"codex": "cleanup-off"})
        self.assertEqual(before.roots[0].retention_days, "cleanup-off")
        self.assertIsNone(self.scan().roots[0].retention_days)
        path.rename(path.with_suffix(".old"))
        missing = self.scan(previous=before)
        self.assertFalse(missing.complete)
        self.assertIn(("codex", "missing-source"), missing.gaps)
        self.assertEqual(self.scan(previous=missing), missing)
        self.rollout(SID, self.b)
        self.assertEqual(self.scan(previous=missing).roots[0].generation, 1)
        off = self.scan(previous=before, retention_days={"codex": "logging-off"})
        self.assertEqual((off.complete, off.roots, off.logging_off), (True, (), ("codex",)))
        self.assertEqual(self.scan(previous=off).roots[0].generation, 1)

    def test_case_variant_exclusion_and_first_read_of_an_old_file(self):
        sid = str(UUID(int=0xabcdef))
        path = self.rollout(sid, self.a)
        os.utime(path, (1, 1))
        first = self.scan()
        self.assertEqual(len(first.roots), 1)
        self.assertEqual(first, self.scan())
        denied = self.scan(excluded=[sid.upper()], previous=first, hint=path)
        self.assertEqual((denied.complete, denied.excluded, denied.roots), (True, 1, ()))

    def test_same_length_mutation_during_read_is_a_gap(self):
        path = self.rollout(SID, self.a)
        original = Path.read_bytes

        def swap(source):
            data = original(source)
            if source == path:
                source.write_bytes(data.replace(b"cwd", b"bad"))
                os.utime(source, ns=(1, 1))
            return data

        with patch.object(Path, "read_bytes", swap):
            result = self.scan()
        self.assertFalse(result.roots)
        self.assertIn(("codex", "changed-input"), result.gaps)

    def test_bad_neighbor_does_not_hide_a_root_or_reset_its_generation(self):
        self.claude(self.a).rename(self.top / "gone")
        path = write(self.claude(self.b) / "quiet.jsonl", prompt(self.b))
        before = self.scan()
        self.assertFalse(before.complete)
        self.assertEqual(len(before.roots), 1)
        path.write_bytes(prompt(self.b).replace(b"private", b"PRIVATE"))
        self.assertEqual(self.scan(previous=before).roots[0].generation, 1)

    def test_conflicting_owners_and_duplicate_rollouts_do_not_pick_a_winner(self):
        a, b = self.top / "tree-a", self.top / "tree_a"
        a.mkdir()
        b.mkdir()
        write(self.claude(a) / "quiet.jsonl", line(type="user"))
        self.assertEqual(self.scan(worktrees=[a, b]).gaps[0], ("claude", "ambiguous-owner"))
        alone = self.scan(worktrees=[a])
        self.assertFalse(alone.roots)
        self.assertIn(("claude", "unknown-owner"), alone.gaps)
        moved = self.rollout(HELPER, self.a)
        moved.write_bytes(moved.read_bytes() + line(type="turn_context", payload=dict(cwd=str(self.b))))
        write(self.claude(self.a) / "other.jsonl", line(type="user", cwd=str(self.b)))
        self.rollout(SID, self.b)
        self.rollout(SID, self.b, prefix="copy")
        result = self.scan()
        self.assertFalse(result.roots)
        self.assertIn(("codex", "ambiguous-session"), result.gaps)
        self.assertIn(("codex", "ambiguous-owner"), result.gaps)
        self.assertIn(("claude", "ambiguous-owner"), result.gaps)

    def test_indirection_late_helper_and_missing_store_are_visible(self):
        path = self.rollout(SID, self.a)
        path.write_bytes(path.read_bytes() + line(type="event_msg", payload=dict(parent_thread_id=HELPER)))
        link = self.claude(self.a) / "quiet.jsonl"
        link.symlink_to(path)
        self.claude(self.b).rename(self.top / "gone")
        result = self.scan(hint=link)
        self.assertFalse(result.roots)
        self.assertFalse(result.complete)
        self.assertIn(("claude", "indirect-input"), result.gaps)
        self.assertIn(("claude", "unavailable-inventory"), result.gaps)
        self.assertIn(("codex", "uncertain-root"), result.gaps)
        self.assertNotIn(str(self.top), repr(result))

    def test_antigravity_checks_both_parent_tables_and_exclusion_before_companion(self):
        home = self.home / "agy"
        home.mkdir()
        with closing(sqlite3.connect(home / "conversation_summaries.db")) as db:
            db.execute("CREATE TABLE conversation_summaries(conversation_id, workspace_uris, parent_conversation_id)")
            db.execute("CREATE TABLE conversation_parents(conversation_id, parent_id)")
            folder = self.a / "sub folder"
            folder.mkdir()
            for sid in (SID, HELPER, DENIED, AGY):
                db.execute("INSERT INTO conversation_summaries VALUES(?,?,?)",
                           (sid, "[]" if sid == DENIED else json.dumps([folder.as_uri()]),
                            AGY if sid == HELPER else None))
            db.execute("INSERT INTO conversation_parents VALUES(?,?)", (SID, AGY))
            db.commit()
        path = write(home / "brain" / AGY / ".system_generated/logs/transcript_full.jsonl",
                     line(step_index=0, type="USER_INPUT", content="invented"))
        result = self.scan(retention_days={"agy": 14}, hint=DENIED)
        self.assertEqual((result.excluded, result.gaps), (1, ()))
        root, = result.roots
        self.assertEqual(root.session, session_handle("agy", AGY))
        neighbor = self.scan(retention_days={"agy": 14}, excluded=())
        self.assertEqual(neighbor.gaps, (("agy", "unknown-owner"),))
        self.assertEqual(neighbor.roots, result.roots)
        path.rename(path.with_suffix(".old"))
        self.assertEqual(self.scan(retention_days={"agy": 14}).gaps, (("agy", "unavailable-input"),))
