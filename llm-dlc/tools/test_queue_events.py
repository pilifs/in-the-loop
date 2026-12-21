"""Committed queue shards and isolated observers. No queue, journal or provider access."""
from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import git_objects
import queue_events as adapter
import queue_state as state
from factory_events import identity


class History:
    def __init__(self):
        self.rows = {}

    def read(self, *, sources):
        return [r for r in self.rows.values() if r["source"] == sources]

    def append_batches(self, events):
        added = []
        for row in events:
            ref = identity(row["source"], row["key"])
            if ref in self.rows:
                if self.rows[ref] != row:
                    raise ValueError("conflicting occurrence")
            else:
                self.rows[ref] = row
                added.append(ref)
        return added


def receipt(paths, name="a"):
    payload = dict(id=name*64, kind="CommitLanded", repository="fixture", state="accepted",
                   after=name*40, candidate=name*40, evidence=dict(changedPaths=paths))
    return dict(id=payload["id"], kind=payload["kind"], payload=payload)


def phase():
    entry = dict(state.new_entry("private-subject"), generation="private-generation")
    before = dict(entries=[deepcopy(entry)])
    with state.collecting() as operations:
        state.bind_run(entry, "domain", "private-run")
        state.transition(entry, "phase-start", "queue", "private-reason", phase="domain")
        state.transition(entry, "step-finished", "queue", "private-reason", step="domain-start")
    row, = state.audit_rows(before, dict(entries=[entry]), operations)
    return row


class QueueEvidence(unittest.TestCase):
    def setUp(self):
        self.history = History()
        self.authority = SimpleNamespace(root=Path("/unused"))
        self.files = {}
        self.git = self.enterContext(patch.object(adapter._Local, "_git_bytes", side_effect=self.read))

    def shard(self, row, revision="a", mode="100644"):
        data = row if isinstance(row, bytes) else state.row_bytes(row)
        path = state.journal_name(1800000000000000 + len(self.files), data)
        self.files[revision*40 + ":" + path] = mode, data
        return path

    def read(self, *args, input_bytes):
        chunks = []
        by_id = {git_objects.git_blob_id(raw, 40): raw for _, raw in self.files.values()}
        for name in input_bytes.decode().splitlines():
            if args[1] == "--batch":
                raw = by_id[name]
                chunks.append(f"{name} blob {len(raw)}\n".encode() + raw + b"\n")
            elif ":" not in name:
                chunks.append(f"{name} commit 1 \n".encode())
            elif name not in self.files:
                chunks.append(f"{name} missing\n".encode())
            else:
                mode, raw = self.files[name]
                chunks.append(f"{git_objects.git_blob_id(raw, 40)} blob {len(raw)} {mode}\n".encode())
        return b"".join(chunks)

    def test_replays_committed_transitions_and_observations_once_without_private_fields(self):
        path = self.shard(phase())
        observed = self.shard(dict(action="review-skipped", by="private-by", time="2026-12-01T00:00:00Z",
                                   name="private-subject", domainRun="private-run", why="private-message"), "b")
        records = [receipt([path]), receipt([observed], "b")]
        with state.collecting() as caller:
            first = adapter.observe(self.authority, records, self.history)
        self.assertEqual(caller, [])
        self.assertEqual(first, dict(added=2, checked=2, skipped=0, gaps=[]))
        self.assertEqual(self.git.call_count, 2)
        with patch.object(self.history, "append_batches", side_effect=AssertionError):
            self.assertEqual(adapter.observe(self.authority, records, self.history), dict(first, added=0))
        row, note = self.history.rows.values()
        self.assertEqual(row["kind"], "QueueTransitionRecorded")
        self.assertEqual(row["inputs"], [identity("writer/fixture", "a"*64)])
        self.assertEqual(row["data"]["before"], "queued")
        self.assertEqual(row["data"]["after"], "domain")
        self.assertEqual([op["event"] for op in row["data"]["operations"]], ["bind-run", "phase-start", "step-finished"])
        self.assertEqual(note["data"]["action"], "review-skipped")
        self.assertEqual(note["inputs"], [identity("writer/fixture", "b"*64)])
        self.assertNotIn("private", json.dumps(self.history.rows))
        row["data"]["after"] = "removed"
        mismatch = adapter.observe(self.authority, records, self.history)
        self.assertEqual((mismatch["checked"], len(mismatch["gaps"]), mismatch["added"]), (1, 1, 0))

    def test_disputed_transition_nonregular_file_and_wrong_bytes_preserve_valid_siblings(self):
        changed = phase()
        changed["operations"][0]["actor"] = "person"
        path = self.shard(phase())
        self.files["a"*40 + ":" + path] = "100644", state.row_bytes(changed)
        names = [path, self.shard(changed), self.shard(phase(), mode="120000"),
                 self.shard(b'{"action":"transition","action":"hold"}'),
                 self.shard(dict(action="review-skipped")), self.shard(dict(action="notes")), self.shard(phase())]
        answer = adapter.observe(self.authority, [receipt(names)], self.history)
        self.assertEqual((answer["added"], answer["checked"], answer["skipped"], len(answer["gaps"])), (1, 1, 6, 5))
        self.assertNotIn("private", json.dumps(answer))

    def test_hold_and_resume_preserve_order_and_ignore_unrelated_landings(self):
        self.assertFalse(adapter.observe(self.authority, [receipt(["README.md"])], self.history)["checked"])
        self.git.assert_not_called()
        paths, queue = [], {}
        for action in ("hold", "resume"):
            before = deepcopy(queue)
            with state.collecting() as changes:
                state.transition(queue, action, "person", "private-reason",
                                 record=dict(since="private-when", by="private-person") if action == "hold" else None)
            row, = state.audit_rows(before, queue, changes)
            paths.append(self.shard(row))
        paths.append(self.shard(dict(row, id="another/0")))
        answer = adapter.observe(self.authority, [receipt(list(reversed(paths)))], self.history)
        self.assertEqual((answer["added"], len(answer["gaps"])), (2, 1))
        self.assertEqual([r["data"]["after"] for r in self.history.rows.values()], ["held", "open"])
        self.assertNotIn("private", json.dumps(self.history.rows))

    def test_missing_commit_and_unreadable_page_are_gaps_without_a_fallback(self):
        name = self.shard(phase())
        records = [receipt([name], "b")]
        answer = adapter.observe(self.authority, records, self.history)
        self.assertEqual((answer["checked"], answer["skipped"]), (0, 1))
        self.git.side_effect = OSError("private diagnostic")
        answer = adapter.observe(self.authority, records, self.history)
        self.assertEqual(len(answer["gaps"]), 1)
        self.assertNotIn("private", json.dumps(answer))
        self.assertFalse(self.history.rows)
