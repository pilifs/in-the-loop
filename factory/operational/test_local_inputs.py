"""Read-only local invalidation checks in an isolated checkout and runner state."""
from __future__ import annotations

import json
import os
from pathlib import Path
import select
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory.operational import database, local_inputs as inputs
from records import layout
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Inputs(unittest.TestCase):
    def setUp(self):
        self.top = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.root, self.store = self.top / "repo", self.top / "shared"
        self.root.mkdir()
        self.store.mkdir()
        self.enterContext(patch.dict(os.environ, VERIFY_MACHINE_CONFIG="", VERIFY_CONFIG="",
                                    VERIFY_REPO_STORE=str(self.store), VERIFY_READINESS_DIR=str(self.top / "readiness")))
        self.git("init", "-q")
        self.folder = self.root / "verification"
        self.folder.mkdir()
        self.ticket = "20261224-a-job"
        self.file = self.root / layout.job_rel(self.ticket, "shards")
        self.receipt = self.root / layout.result_rel(self.ticket, "shards") / "result.json"
        self.file.parent.mkdir(parents=True)
        self.receipt.parent.mkdir(parents=True)
        self.file.write_text("job")
        self.receipt.write_text("result")
        self.line = self.commit("initial")
        self.git("update-ref", "HEAD", self.line)
        self.pipe = inputs._pipeline(self.root)
        self.state = self.folder / ".state"

    def git(self, *args):
        return subprocess.check_output(["git", "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid", *args],
                                       cwd=self.root, text=True).strip()

    def commit(self, message):
        self.git("add", "verification")
        return self.git("commit-tree", self.git("write-tree"), "-m", message)

    @cost("tool")
    def test_queue_order_and_only_the_first_head_that_can_own_a_receipt(self):
        unchanged = self.commit("unrelated edit")
        extra = self.root / layout.result_rel("other") / "result.json"
        extra.parent.mkdir()
        extra.write_text("first")
        second = self.commit("only one additional tree")
        same = self.commit("same result elsewhere")
        extra.write_text("another")
        third = self.commit("competing side head")
        supply = {self.line: "", unchanged: "a", second: "b", same: "c", third: "d"}
        with patch.object(self.pipe, "result_heads", return_value=supply) as sides, \
                patch.object(self.pipe, "queue_revs", return_value=[self.line, second]) as queue:
            before = inputs.probe(self.root)
            self.assertEqual(before.heads, (self.line, second))
            self.assertEqual(before.sides, tuple(supply))
            self.assertEqual(list(before.changes.items()), [(self.line, ""), (second, "b"), (third, "d")])
            sides.return_value = {self.line: "", second: "b", third: "d"}
            self.assertEqual(before.stamp, inputs.probe(self.root).stamp)
            for order in ({self.line: "", third: "d", second: "b"},
                          {self.line: "", same: "c", third: "d"}, {self.line: "", second: "new", third: "d"}):
                sides.return_value = order
                self.assertNotEqual(before.stamp, inputs.probe(self.root).stamp)
            sides.return_value = supply
            queue.return_value = [self.line, unchanged]
            moved = inputs.probe(self.root)
            self.assertNotEqual(before.stamp, moved.stamp)
            self.assertEqual(before.fixed_inputs, moved.fixed_inputs)
            sides.return_value = {self.line: "", second: "changed", third: "d"}
            self.assertNotEqual(before.fixed_inputs, inputs.probe(self.root).fixed_inputs)
            sides.return_value = supply
            queue.return_value = [second, self.line]
            primary = inputs.probe(self.root)
            self.assertNotEqual(before.stamp, primary.stamp)
            self.assertNotEqual(before.fixed_inputs, primary.fixed_inputs)

    @cost("tool")
    def test_a_head_without_a_results_folder_does_not_bring_in_all_the_others(self):
        bare = self.git("commit-tree", self.git("hash-object", "-w", "-t", "tree", os.devnull), "-m", "no results")
        same = self.commit("unrelated edit")
        self.assertEqual(inputs._owners(self.root, {self.line: "", same: "a", bare: "b"}), [(self.line, ""), (bare, "b")])
        # Nothing can be compared with a first head that has no results.
        self.assertEqual(inputs._owners(self.root, {bare: "b", self.line: "", same: "a"}),
                         [(bare, "b"), (self.line, ""), (same, "a")])

    @cost("tool")
    def test_receipt_membership_uses_an_exact_pair_of_immutable_trees(self):
        other = self.root / layout.result_rel("other") / "result.json"
        other.parent.mkdir(parents=True)
        other.write_text("a new receipt")
        side = self.commit("additional")
        facts = {}
        heads = {self.line: "", side: "s"}
        self.assertEqual(inputs._owners(self.root, heads, facts=facts), list(heads.items()))
        self.assertEqual(list(facts.values()), [True])
        with patch.object(inputs, "_additional", wraps=inputs._additional) as compared:
            self.assertEqual(inputs._owners(self.root, heads, facts=facts), list(heads.items()))
            compared.assert_not_called()
            self.assertEqual(inputs._owners(self.root, {side: "", self.line: "s"}, facts=facts), [(side, "")])
            compared.assert_called_once()
        self.assertEqual(list(facts.values()), [False])

    @cost("tool")
    def test_in_place_edits_new_shards_indexes_and_no_scan_while_unchanged(self):
        paths = inputs.watch(self.root)
        self.assertTrue(all(p.parent.is_dir() for p in paths))
        self.assertIn(self.store / self.pipe.COLLECT_THROUGH, paths)
        self.assertFalse(self.state.exists())
        before = inputs.probe(self.root)
        with inputs.Tracker(self.root) as tracker:
            self.assertEqual(tracker.probe().stamp, before.stamp)
            with patch.object(inputs, "_inventory", wraps=inputs._inventory) as scan:
                (self.root / "notes").touch()
                (self.receipt.parent / "unrelated").touch()
                self.assertEqual(tracker.probe().stamp, before.stamp)
                scan.assert_not_called()
            old = before.stamp
            for path in (self.file, self.receipt, self.receipt.parent.parent / "index.json",
                         self.root / layout.job_rel("20261225-next", "shards"),
                         self.root / "verification/readiness/receipts/key.json"):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("new")
                self.assertTrue(select.select([tracker.fd], [], [], 0.2)[0])
                current = tracker.probe().stamp
                self.assertNotEqual(old, current)
                self.assertEqual(inputs.probe(self.root).stamp, current)
                old = current
            self.receipt.unlink()
            self.assertNotEqual(old, tracker.probe().stamp)
        self.assertIsNone(tracker.fd)
        # An exhausted watch quota still allows a fresh metadata check.
        with patch.object(inputs.ctypes, "CDLL") as libc, inputs.Tracker(self.root) as fallback:
            libc.return_value.inotify_init1.return_value = -1
            old = fallback.probe().stamp
            self.file.write_text("edited")
            self.assertNotEqual(fallback.probe().stamp, old)
            self.assertIsNone(fallback.fd)

    @cost("tool")
    def test_an_accepted_brief_at_either_place_is_an_input_and_a_private_note_is_none(self):
        folders = [row for row in inputs._inputs(self.pipe)[4] if row[1] == "briefs"]
        watched = set()

        def look():
            watched.clear()
            return inputs._inventory(folders, lambda folder, name: watched.add((folder, name)))

        seen = [look()]
        self.assertEqual(watched, {(self.root, "briefs"), (self.root, "planning")})
        for folder in ("briefs", "planning"):
            for name, counts in (("accepted/a.md", True), ("inbox/manual/a.md", False)):
                path = self.root / folder / name
                path.parent.mkdir(parents=True)
                path.write_text("new")
                seen.append(look())
                self.assertEqual(seen[-1] != seen[-2], counts, path)
        self.assertEqual(watched, {(self.root / folder / "accepted", None) for folder in ("briefs", "planning")})

    @cost("tool")
    def test_transient_state_remote_spool_and_liveness_are_checked_at_each_probe(self):
        other = self.top / "other"
        state = other / "verification/.state"
        (self.store / "verification-runner.lock").write_text(f"pid {os.getpid()}, {other}")
        with inputs.Tracker(self.root) as tracker:
            before = tracker.probe()
            self.assertEqual(before.state, self.state)
            with patch.object(inputs, "_pid", return_value=None):
                self.assertNotEqual(before.stamp, tracker.probe().stamp)
            for path in (self.pipe.drain_file(self.state), self.pipe.permits_file(self.state),
                         self.store / self.pipe.COLLECT_THROUGH, self.state / "scheduling.json",
                         self.state / "claims" / self.ticket, self.state / "results" / self.ticket / "result.json",
                         state / "results" / self.ticket / "result.json", state / "scheduling.json"):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(dict(pid=os.getpid())))
                after = tracker.probe()
                self.assertNotEqual(before.stamp, after.stamp)
                self.assertNotEqual(before.fixed_inputs, after.fixed_inputs)
                if path.name == "scheduling.json":
                    path.write_text(json.dumps(dict(pid=os.getpid(), jobs={})))
                    replaced = tracker.probe()
                    self.assertNotEqual(after.stamp, replaced.stamp)
                    self.assertEqual(after.fixed_inputs, replaced.fixed_inputs)
                    after = replaced
                before = after
        self.assertFalse((self.store / "recorded-trees-cache.json").exists())

    @cost("tool")
    def test_unavailable_heads_and_unsafe_inputs_are_not_empty_observations(self):
        with patch.object(self.pipe, "queue_revs", side_effect=RuntimeError("private")), \
                self.assertRaisesRegex(database.Error, "^local-unavailable$"):
            inputs.probe(self.root)
        self.receipt.unlink()
        self.receipt.symlink_to(self.file)
        with self.assertRaisesRegex(database.Error, "^local-unavailable$"):
            inputs.probe(self.root)


if __name__ == "__main__":
    unittest.main()
