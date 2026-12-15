"""A small in-process queue and writer, with a single handover and failure cuts."""
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
import writer_ledger
import writer_runs
import tempfile
import unittest
from unittest.mock import patch

import brief_queue as q
import brief_intake as intake
import brief_inbox as inbox
import durable_brief as db
import intake_delivery as delivery
import queue_history
import queue_state as state
import writer_workspace


class Intake(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        loops = self.root / q.LOOPS
        loops.mkdir(parents=True)
        for pattern in ("brief-kinds.json", "*template.md", "domain-prompt-*.md"):
            for path in (q.REPO / q.LOOPS).glob(pattern):
                (loops / path.name).write_bytes(path.read_bytes())
        self.file = self.root / inbox.INBOX / "manual/sample.md"
        self.file.parent.mkdir(parents=True)
        self.file.write_text("# Example\n\n## Stopping point\nA passing test.\n")
        self.commit = self.enterContext(patch.object(q, "commit"))
        self.verify = self.enterContext(patch.object(delivery, "verify", return_value="a"*40))
        self.parser = q.queue_parser()

    def args(self, *options, name="sample", operation="preview"):
        return self.parser.parse_args(["intake", operation, name, *options])

    def preview(self, args):
        return intake.prepare(q, self.root, state.read(self.root), args)[0]

    def approve(self, args):
        args.confirm = self.preview(args)["preview"]
        return delivery.apply(q, self.root, args, intake.prepare)

    def test_interactive_default_pins_the_actual_plan_and_private_note(self):
        self.file.with_suffix(".intake.md").write_text("private advice")
        args = self.args("--set", "client=codex", "--set", "model=gpt-6.3-astra", "--set", "effort=max")
        view = self.preview(args)
        self.assertEqual(view["origins"]["model"], "review override")
        self.assertIsNone(view["phases"]["setup"])
        self.assertNotIn("private advice", str(view))
        self.assertFalse((self.root / q.QUEUE).exists())
        self.assertFalse((self.root / view["copy"]).exists())
        args.automatic = view["preview"]
        with self.assertRaisesRegex(q.Problem, "automatic"):
            delivery.apply(q, self.root, args, intake.prepare)
        args.automatic = None
        self.approve(args)
        self.assertTrue(delivery.apply(q, self.root, args, intake.prepare)["alreadyAdmitted"])
        self.commit.assert_called_once()
        data = q.read(self.root)
        entry, = data["entries"]
        self.assertFalse(entry["intake"]["pending"])
        self.assertEqual(q.effective(data, entry), view["settings"])
        self.assertNotIn("private advice", (self.root / view["copy"]).read_text())
        self.assertNotIn(b"private advice", state.journal_bytes(self.root))
        self.assertEqual(queue_history.replay(state.journal_rows(self.root), data)["differences"], [])
        (self.root / q.KINDS).unlink()
        self.assertEqual(q.effective(q.read(self.root), entry), view["settings"])

    def test_stale_review_of_notes_or_same_size_file_refuses_admission(self):
        self.file.with_suffix(".artifacts").mkdir()
        f = self.file.with_suffix(".artifacts") / "data.txt"
        f.write_text("one")
        args = self.args("--artifacts", "yes")
        for path in (f, self.file.with_suffix(".intake.md"), self.file):
            args.confirm = self.preview(args)["preview"]
            path.write_text("two")
            with self.assertRaisesRegex(q.Problem, "stale"):
                delivery.apply(q, self.root, args, intake.prepare)
        self.assertFalse((self.root / q.QUEUE).exists())
        self.commit.assert_not_called()

    def test_automatic_drop_wakes_once_beside_malformed_file(self):
        auto = self.file.parent.parent / "auto"
        auto.mkdir()
        (auto / "empty.md").touch()
        self.file.rename(auto / self.file.name)
        with patch.object(inbox, "QUIET_SECONDS", 0):
            self.assertEqual(len(q.watch_look(self.root)["flags"]["intake"]["submissions"]), 2)
            self.assertIsNone(inbox.notice(self.root))
            args = self.args("--reason", "Ready to execute as product work")
            args.automatic = self.preview(args)["preview"]
            delivery.apply(q, self.root, args, intake.prepare)
            self.assertEqual(len(inbox.inventory(self.root, q.read(self.root))), 1)
        self.assertEqual(len(q.read(self.root)["entries"]), 1)

    def test_admission_crash_does_not_start_or_duplicate(self):
        args = self.args()
        self.commit.side_effect = RuntimeError("power cut")
        with self.assertRaisesRegex(RuntimeError, "power cut"):
            self.approve(args)
        data = q.read(self.root)
        entry, = data["entries"]
        self.assertEqual(q.step(self.root, data, entry, {}, "domain-start", False)["waitingFor"], "intake")
        first = state.journal_bytes(self.root)
        self.commit.side_effect = None
        self.file.unlink()
        delivery.finish(q, self.root, "sample")
        self.assertEqual(first, state.journal_bytes(self.root))
        self.assertTrue(delivery.finish(q, self.root, "sample")["alreadyAdmitted"])

    def test_update_moves_once_and_cannot_replay_over_another_revision(self):
        self.approve(self.args())
        other = self.file.with_name("other.md")
        other.write_text("# Another objective\n")
        self.approve(self.args(name="other"))
        stale = self.args("--set", "cycles=3", "--reason", "shorter", operation="update")
        stale.confirm = self.preview(stale)["preview"]
        args = self.args("--after", "other", "--set", "cycles=2", "--reason", "short experiment", operation="update")
        self.approve(args)
        with self.assertRaisesRegex(q.Problem, "stale"):
            delivery.apply(q, self.root, stale, intake.prepare)
        data = q.read(self.root)
        self.assertEqual([e["name"] for e in data["entries"]], ["other", "sample"])
        entry = data["entries"][1]
        self.assertEqual(entry["durableBrief"]["revision"], 2)
        self.assertEqual(q.effective(data, entry)["cycles"], "2")
        self.assertEqual(queue_history.replay(state.journal_rows(self.root), data)["differences"], [])
        self.file.rename(self.file.with_name("third.md"))
        with self.assertRaisesRegex(q.Problem, "already belongs"):
            self.preview(self.args(name="third"))

    def test_order_cannot_change_between_preview_and_confirmation(self):
        self.approve(self.args())
        self.file.with_name("beta.md").write_text("# Later work")
        self.file.with_name("gamma.md").write_text("# Expedited")
        args = self.args(name="beta")
        args.confirm = self.preview(args)["preview"]
        self.approve(self.args(name="gamma"))
        with self.assertRaisesRegex(q.Problem, "stale"):
            delivery.apply(q, self.root, args, intake.prepare)

    def test_writer_selection_replaced_and_launch_reservation_wins(self):
        # Exercise production custody and SQL generations without running a client or creating a repo.
        folder = self.root / "writer"
        authority = SimpleNamespace(directory=folder, lock=nullcontext,
                                    baseline=lambda: {"repository": "local"},
                                    ledger=lambda: writer_ledger.Ledger(folder / "ledger.sqlite"))
        self.enterContext(patch.object(writer_workspace, "configured", return_value=authority))
        self.approve(self.args())
        old = q.read(self.root)["entries"][0]["approvedBrief"]
        body = self.root / "new.md"
        body.write_text("# Revised instructions")
        self.approve(self.args("--body", str(body), "--reason", "New evidence", operation="update"))
        updated = q.read(self.root)["entries"][0]["approvedBrief"]
        self.assertNotEqual(old["digest"], updated["digest"])
        self.assertIn("Revised instructions", writer_runs.brief_file(authority, updated).read_text())
        self.assertIn("Example", writer_runs.brief_file(authority, old).read_text())
        with authority.ledger() as ledger:
            chosen = ledger.selected("brief/sample")
            self.assertEqual(chosen["generation"], 2)
            self.assertEqual(ledger.command(chosen["command"])["payload"], updated)
            with ledger.transaction():
                ledger.issue("local", "start", "ContinueRun", "run/sample",
                             {"entry": "sample", "memberGeneration": 0}, [])
                ledger.answer("start", "launching", {})
        with self.assertRaisesRegex(q.Problem, "launch reservation"):
            self.approve(self.args("--set", "cycles=4", "--reason", "later", operation="update"))
        self.assertEqual(q.read(self.root)["entries"][0]["approvedBrief"], updated)

    def test_generated_brief_inherits_locked_plan_and_router(self):
        self.file.write_text("Plan the next steps.\n")
        folder = self.file.with_suffix(".artifacts")
        folder.mkdir()
        (folder / "guide.md").write_text("Use examples.")
        self.approve(self.args("--set", "generateKind=product-planning",
                               "--set", "generate=gpt-6.3-astra", "--artifacts", "yes"))
        data = q.read(self.root)
        parent, = data["entries"]
        (self.root / parent["brief"]).write_text("# Commissioned work\n")
        q.written_brief(self.root, data, parent)
        child = data["entries"][1]
        self.assertEqual(child["settingsBy"], "durable")
        self.assertEqual(child["settings"]["generate"], "none")
        self.assertEqual(child["durableBrief"]["artifacts"], parent["durableBrief"]["artifacts"])
        self.assertEqual(child["settings"]["model"], parent["settings"]["model"])

    def test_explicit_legacy_amendment_leaves_source_untouched(self):
        raw = self.file.read_bytes()
        old = self.root / "legacy.md"
        old.write_bytes(raw)
        q.add(self.root, old)
        self.approve(self.args("--set", "cycles=4", "--reason", "bound it", name="legacy", operation="update"))
        e, = q.read(self.root)["entries"]
        self.assertEqual(e["settingsBy"], "durable")
        self.assertEqual(old.read_bytes(), raw)
        self.assertEqual(e["settings"]["cycles"], "4")

    def test_attachment_router_at_launch_and_after_update(self):
        folder = self.file.with_suffix(".artifacts")
        folder.mkdir()
        (folder / "inputs.txt").write_text("source")
        self.approve(self.args("--artifacts", "yes", "--artifact-note", "See inputs."))
        self.approve(self.args("--set", "cycles=1", "--reason", "one cycle", operation="update"))
        data = q.read(self.root)
        e, = data["entries"]
        s, origins = q.resolved(data, e)
        ran = q.ran_with(e, s, s, origins, "domain")
        self.assertIn("inputs.txt", ran["artifacts"]["pins"])
        self.assertTrue((self.root / ran["artifacts"]["router"]).is_file())
        self.assertIn("See inputs.", db.read_admitted(self.root/e["copy"], ran["definitionSha256"])["body"])
        self.approve(self.args("--artifacts", "no", "--reason", "unneeded", operation="update"))
        self.assertFalse(q.read(self.root)["entries"][0]["durableBrief"]["artifacts"]["enabled"])
        self.approve(self.args("--artifacts", "yes", "--reason", "restore", operation="update"))
        self.assertTrue(q.read(self.root)["entries"][0]["durableBrief"]["artifacts"]["enabled"])
        # A single scoped snapshot must include files larger than jj's usual 1 MiB.
        files = [e["copy"], ran["artifacts"]["router"]]
        with patch.object(q.run_common, "jj", return_value=SimpleNamespace(returncode=0, stdout="\n".join(files))) as jj:
            self.assertEqual(q.changed(self.root, files), files)
            self.assertIn("snapshot.max-new-file-size=16MiB", jj.call_args.args)
            jj.assert_called_once()


if __name__ == "__main__":
    unittest.main()
