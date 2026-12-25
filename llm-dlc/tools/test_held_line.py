"""A kept result in an unpublished collector batch. All inputs and repositories are stand-ins."""
import json
from pathlib import Path
import sys
from unittest import mock

from factory.landing import commit_writer as writer, held_line
from factory.services import writer_recovery, writer_gc
from factory.older import sync
import checkpoint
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
        with self.assertRaisesRegex(writer.WriterError, "private history"):
            self.admit(merge)
        self.assertEqual(a.ref(writer.LINE), new)
        reapplied = a.call(*create[:-3], self.old + "^{tree}", "-p", new, "-m", "recollect").decode().strip()
        self.assertIn("retained collection", self.admit(reapplied)["reason"])
        forward = a.call(*create, "-m", "forward").decode().strip()
        self.assertEqual(self.admit(forward)["state"], "accepted")

    @cost("tool")
    def test_visible_retired_commits_and_copied_messages_are_excluded_even_after_another_pause(self):
        a = self.writer
        prior = a.ref(writer.JOURNAL)
        plan = self.run_isolation()
        new = plan["after"]
        a.set_mode("paused")
        self.run_isolation(new, plan["mapping"][self.first])
        with a.lock():
            step = a.record.step()
            step._catch_up(prior)
            self.assertEqual(json.loads(step.objects[-1][1].partition(b"\n\n")[2])["data"]["line"], new)
        a.set_mode("active")
        a.set_mode("paused")
        a.set_mode("active")
        a.call("update-ref", "refs/heads/replacement", new)
        self.jj("git", "import")
        self.assertEqual(self.jj("log", "-r", self.old, "--no-graph", "-T", "commit_id"), self.old)
        both = f"{self.old} | {new} | {self.first}"
        self.assertEqual(self.jj("log", "-r", sync.session_revisions(both), "--no-graph", "-T", "commit_id"), new)
        self.jj("new", new)
        copied = self.commit("innocent summary", {"note": self.body})
        self.assertIn("retained collection", self.admit(copied)["reason"])
        self.assertTrue(checkpoint.held_back(sync.services(), [], copied, self.base))
        self.assertFalse(checkpoint.held_back(sync.services(), [], new, self.base))
        self.jj("new", new)
        waiting = dict(self.hold, id="H9", state=held_results.WAITS, case=self.case + "-later", decided=None)
        other = self.commit("Independent experiment", {waiting["case"] + "/output": "waiting"})
        with mock.patch.object(held_results, "holds", return_value=[self.hold, waiting]):
            self.assertEqual(self.admit(other)["state"], "accepted")
            places = checkpoint.placements(sync.services(), other, [new])
            why = checkpoint.held_back(sync.services(), places, other, new)
            self.assertEqual(len(why), 1)
            self.assertIn("H9", why[0])

    @cost("tool")
    def test_result_pin_keeps_its_digest_and_reads_the_replacement(self):
        import immutable
        import result_inputs
        a = self.writer
        plan = self.run_isolation()
        a.set_mode("paused")
        self.run_isolation(plan["after"], plan["mapping"][self.first])
        raw = b'{"outputs":[]}'
        pin = {"canonicalCommit": self.first, "job": "other", "receiptSha256": immutable.digest(raw)}
        with mock.patch.object(result_inputs, "receipt", return_value=("other", raw)) as read:
            commit, _, _ = result_inputs.verified(a, pin)
            self.assertEqual(commit, plan["mapping"][self.first])
            read.assert_called_once_with(a, commit, "other")
            with self.assertRaisesRegex(ValueError, "digest"):
                result_inputs.verified(a, dict(pin, receiptSha256="different"))

    @cost("tool")
    def test_mapped_metrics_and_stage_identity_follow_the_current_line(self):
        import writer_projections
        import writer_reviews
        from factory.landing import writer_workspace
        import held_back
        a = self.writer
        plan = self.run_isolation()
        a.set_mode("paused")
        self.run_isolation(plan["after"], plan["mapping"][self.first])
        a.set_mode("active")
        self.assertEqual(held_back.jobs(self.root, self.root / "spool", [self.job, "other"]), {self.job})
        self.assertTrue(held_results.before_landing(self.root, [self.case + "/output"]))
        with self.assertRaisesRegex(writer.WriterError, "private history"):
            a.request("stale-work", plan["after"], self.old, prepared=True)
        mapped = writer_workspace.current_receipt(a, {"after": self.old})
        self.assertEqual(mapped["after"], plan["after"])
        with a.ledger() as ledger:
            ledger.db.execute("INSERT INTO views VALUES (?,?,?)", ("projection/metrics", 1, json.dumps({"input": self.old})))
            scope = writer_projections.metric_scope(a, ledger, plan["mapping"][self.first], plan["after"])
            self.assertEqual(scope, {"state": "covered", "revision": plan["after"]})
        cmd = dict(kind="PrepareReview", state="completed", id="check", aggregate="review/case",
                   answer={"revision": self.old}, payload={"source": self.old})
        evidence = dict(kind="ReviewEvidenceAvailable", aggregate="review/case", case="case", revision=self.first)
        with mock.patch.object(a, "receipt", return_value=None) as receipt:
            self.assertFalse(writer_reviews.covers(a, cmd, evidence, plan["after"]))
            receipt.assert_called_once_with("review/check")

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
