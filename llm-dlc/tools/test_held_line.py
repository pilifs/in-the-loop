"""A kept result in an unpublished collector batch. All inputs and repositories are stand-ins."""
import json
from pathlib import Path
import sys
from unittest import mock

from factory.landing import commit_writer as writer, held_line
from factory.services import writer_recovery, writer_gc
import held_results
import test_checkpoint

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Replacement(test_checkpoint.Sandbox):
    def setUp(self):
        super().setUp()
        self.writer = writer.Authority(self.root)
        self.base = self.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id")
        self.writer.initialize(self.base, "local")
        self.writer.call("update-ref", "refs/remotes/origin/develop", self.base)
        self.case = "verification/experiments/example/runs/local"
        self.job = "20261222-123456-one"
        self.shard = "verification/results/2026/12/22/"
        index = {"results": [{"id": self.job}, {"id": "other"}]}
        self.inventory = Path(self.tmp.name) / "selection.json"
        self.inventory.write_text(json.dumps({"case": self.case, "job": self.job, "real": ["private-marker"]}))
        self.hold = {"id": "H1", "state": held_results.KEPT, "case": self.case, "decided": {}}
        self.enterContext(mock.patch.object(held_results, "holds", return_value=[self.hold]))
        self.title = "Job results · 2 passed, 1 failed"
        self.body = f"Outputs applied for 2 of the 3 job(s). {self.job}: passed: Applied 1 output(s). Other job."
        self.first = self.commit(self.title + "\n\n" + self.body, {
            self.case + "/output": "private-marker",
            self.shard + self.job + "/result.json": json.dumps(
                {"id": self.job, "status": "passed", "outputs": [{"path": self.case + "/output"}]}),
            self.shard + "other/result.json": json.dumps(
                {"id": "other", "status": "passed", "outputs": [{"path": "unchanged"}]}),
            self.shard + "index.json": json.dumps(index, indent=2) + "\n",
            "unchanged": "same\n",
        })
        self.admit(self.first)
        change = self.jj("log", "--no-graph", "-r", self.first, "-T", "change_id")
        manifest = {"commits": [{"change_id": change, "summary": self.title, "body": self.body}]}
        self.old = self.commit("Later", {"llm-dlc/traces/test/manifest.json": json.dumps(manifest, ensure_ascii=False)})
        self.admit(self.old)

    def admit(self, candidate):
        request = self.writer.request(candidate, self.writer.ref(writer.LINE), candidate)
        return self.writer.admit(request["attempt"], lambda *_: {"bindings": []})

    def run_isolation(self, apply=None, collection=None):
        return held_line.isolate(self.writer, "H1", self.inventory, self.old, self.base, apply, collection=collection)

    @cost("tool")
    def test_only_a_pinned_replacement_while_paused_then_refuse_even_a_clean_tree_with_an_old_parent(self):
        a = self.writer
        plan = self.run_isolation()
        new = plan["after"]
        self.assertEqual(a.ref(writer.LINE), self.old)
        self.assertEqual((plan["removed"], plan["outgoing"]), (2, 2))
        with self.assertRaisesRegex(writer.WriterError, "pause"):
            self.run_isolation(new)
        a.set_mode("paused")
        collection = plan["mapping"][self.first]
        with self.assertRaisesRegex(writer.WriterError, "independent"):
            self.run_isolation(new, self.first)
        with self.assertRaisesRegex(writer.WriterError, "differs"):
            self.run_isolation(self.old, collection)
        receipt = self.run_isolation(new, collection)
        self.assertEqual(a.ref(held_line.SAVED + receipt["journal"]), self.old)
        self.assertEqual(a.ref(writer.LINE), new)
        self.assertEqual(a.checked_parent(new), plan["mapping"][self.first])
        from viewer_export import ledger_reader
        snapshot = ledger_reader.read_authority_snapshot(self.root)
        self.assertEqual((snapshot.mode, snapshot.line_sha), ("paused", new))
        self.assertEqual(a.checked_parent(plan["mapping"][self.first]), self.base)
        self.assertEqual(a.call("show", f"{new}:unchanged"), b"same\n")
        self.assertEqual(json.loads(a.call("show", f"{new}:{self.shard}index.json"))["results"], [{"id": "other"}])
        self.assertNotIn(self.job.encode(), a.call("show", f"{new}:llm-dlc/traces/test/manifest.json"))
        with a.ledger() as ledger:
            self.assertEqual(a.reconcile(ledger)["indexed"], 0)
        self.assertFalse(a.ancestor(self.first, new))
        writer_gc.descriptors(a, writer_recovery.refs(a))
        a.set_mode("active")
        create = ("-c", "user.name=Example", "-c", "user.email=a@example.invalid", "commit-tree", new + "^{tree}", "-p", new)
        merge = a.call(*create, "-p", self.old, "-m", "old parent").decode().strip()
        reply = self.admit(merge)
        self.assertEqual(reply["state"], "blocked")
        self.assertIn("private history", reply["reason"])
        self.assertEqual(a.ref(writer.LINE), new)
        reapplied = a.call(*create[:-3], self.old + "^{tree}", "-p", new, "-m", "recollect").decode().strip()
        self.assertIn("retained collection", self.admit(reapplied)["reason"])
        forward = a.call(*create, "-m", "forward").decode().strip()
        self.assertEqual(self.admit(forward)["state"], "accepted")

    @cost("tool")
    def test_markers_in_deleted_versions_or_messages_refuse_the_preview(self):
        for text, files in [("another", {"later": "private-marker"}), ("private-marker", {})]:
            self.admit(self.commit(text, files))
            self.old = self.commit("last", {"later": "safe"})
            self.admit(self.old)
            with self.assertRaisesRegex(writer.WriterError, "private identifier"):
                self.run_isolation()
            self.assertEqual(self.writer.ref(writer.LINE), self.old)

    @cost("tool")
    def test_no_authority_for_a_different_collection_or_a_partial_hold(self):
        self.inventory.write_text(json.dumps({"case": self.case, "job": "other", "real": []}))
        with self.assertRaisesRegex(writer.WriterError, "own exactly"):
            self.run_isolation()
        self.hold["decided"] = {"mayGo": ["anything"]}
        with self.assertRaisesRegex(writer.WriterError, "whole"):
            self.run_isolation()
        self.hold.update(case="other/directory", decided={})
        with self.assertRaisesRegex(writer.WriterError, "inventory"):
            self.run_isolation()
        self.assertEqual(self.writer.ref(writer.LINE), self.old)
