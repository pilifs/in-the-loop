"""Queue occurrences share one position, source locator and digest across readers."""
import unittest
from unittest.mock import patch

from loop_review import digest, lineage, round_capture, session_capture
import queue_state
from viewer_snapshot import watcher_history
from viewer_snapshot.snapshot_inventory import Audit


class Tree(dict):
    """Simulate a batch reader completing in a different order from the listing."""
    sha = "a" * 40

    def list_paths(self, *prefixes):
        return list(self)

    def read_many(self, paths):
        return {p: self[p] for p in reversed(paths) if self[p] is not None}


class QueueLineage(unittest.TestCase):
    def setUp(self):
        def line(action, **fields):
            return queue_state.row_bytes(dict(action=action, name="example", time="2026-12-07T22:15:00Z", **fields))

        add = line("add")
        hold = line("hold")
        self.start = line("start", run="turn", session="child")
        bind = line("transition", operations=[dict(event="bind-run", args=dict(record="worker"))])
        self.path = queue_state.journal_name(1, self.start)
        self.tree = Tree({self.path: self.start, queue_state.JOURNAL: b"\n" + add + hold + hold,
                          queue_state.journal_name(2, bind): bind})
        self.hashes = [digest(raw) for raw in (add, hold, hold, self.start, bind)]

    def test_frozen_lines_and_sorted_appends_share_the_same_positions(self):
        starts = session_capture.project(self.tree, self.tree.sha, 4)
        self.assertEqual(starts["eventSha256"], self.hashes[:4])
        start, = starts["starts"]
        first, launch = lineage.by_run(self.tree)["single-turn"]["events"]
        self.assertEqual(first["locator"], queue_state.JOURNAL + ":2")
        for row in start, launch:
            self.assertEqual((row["sequence"], row["locator"], row["sha256"]), (4, self.path, self.hashes[3]))
        with patch.object(round_capture, "LocalTree", return_value=self.tree):
            adds, bindings, _, ordinary = round_capture._journal(self.tree.sha)
        self.assertEqual(adds["example"][::2], (1, self.hashes[0]))
        self.assertEqual(bindings["worker"][::2], (5, self.hashes[4]))
        self.assertEqual(ordinary, {start["session"]})
        with self.assertRaisesRegex(ValueError, "prefix"):
            session_capture.project(self.tree, self.tree.sha, 6)

    def test_missing_or_invalid_bytes_cannot_renumber_a_later_event(self):
        for broken, disposition in ((None, "missing"), (self.start.rstrip(), "invalid")):
            self.tree[self.path] = broken
            with self.assertRaisesRegex(ValueError, "incomplete queue journal"):
                lineage.by_run(self.tree)
            with self.assertRaisesRegex(ValueError, "incomplete queue journal"):
                session_capture.project(self.tree, self.tree.sha)
            with patch.object(round_capture, "LocalTree", return_value=self.tree):
                with self.assertRaisesRegex(ValueError, "incomplete queue journal"):
                    round_capture._journal(self.tree.sha)
            audit = Audit()
            rows, (gap,) = watcher_history._journal(self.tree, audit)
            self.assertEqual(gap["path"], self.path)
            self.assertEqual([r["action"] for r in rows], ["add", "hold", "hold", "transition"])
            source, = (s for s in audit.inputs.values() if s["locator"] == self.path)
            self.assertEqual(source["disposition"], disposition)

    def test_only_an_absent_journal_allows_legacy_jobs_without_launches(self):
        self.assertEqual(lineage.by_run(Tree()), {})
        with self.assertRaisesRegex(ValueError, "no journal evidence"):
            session_capture.project(Tree(), Tree.sha)
        self.tree[queue_state.JOURNAL] += b"[]\n"
        with self.assertRaisesRegex(ValueError, "queue.jsonl:5"):
            lineage.by_run(self.tree)

    def test_duplicate_path_is_ambiguous_even_when_the_blob_is_identical(self):
        with patch.object(self.tree, "list_paths", return_value=[*self.tree, self.path]):
            with self.assertRaisesRegex(ValueError, "duplicate journal path"):
                lineage.by_run(self.tree)


if __name__ == "__main__":
    unittest.main()
