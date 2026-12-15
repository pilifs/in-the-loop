"""Admission, reuse, isolation and delivery of tiny attached inputs."""
import copy
import hashlib
import json
import shutil
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import brief_artifacts as ba
import durable_brief
import single_run
import worker_view


class Attachments(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.source = self.root / "manual" / "sample.md"
        self.incoming = self.source.with_suffix(".artifacts")
        self.incoming.mkdir(parents=True)
        self.source.write_text("# Assignment\n")
        self.dest = self.root / "briefs/artifacts/sample"

    def document(self, meta):
        return durable_brief.build(
            root=Path(__file__).resolve().parents[2], brief_id="sample",
            body=self.source.read_text(), flat_settings={"kind": "product"}, origins={}, artifacts=meta,
        )

    def test_disabled_does_not_inspect_or_forward_attachments(self):
        (self.incoming / "notes.txt").symlink_to(self.source)
        disabled = ba.plan(self.source, "sample", text="never display this")
        doc = self.document(disabled)
        self.assertEqual(doc["body"], self.source.read_text())
        self.assertNotIn("never display", doc["raw"])
        self.assertEqual(ba.stage(self.root, self.source, disabled), [])
        self.assertFalse(self.dest.exists())
        with self.assertRaises(ba.Problem):
            ba.check(self.root, {**disabled, "pins": {}})
        with self.assertRaises(ba.Problem):
            ba.plan(self.source, "sample", enabled="false")

    def test_router_round_trip_content_pins_and_replays(self):
        data = self.incoming / "other" / "results.bin"
        data.parent.mkdir()
        data.write_bytes(b"\0\1\2")
        planned = ba.plan(self.source, "sample", True, "Read the experiment first.")
        self.assertFalse((self.incoming / "README.md").exists())
        with patch.object(ba.tempfile, "TemporaryDirectory", wraps=tempfile.TemporaryDirectory) as tmp:
            self.assertEqual(ba.stage(self.root, self.source, planned), [
                "briefs/artifacts/sample/README.md", "briefs/artifacts/sample/other/results.bin"])
        self.assertEqual(tmp.call_args.kwargs["dir"], self.dest.parent)
        router = self.dest / "README.md"
        self.assertIn("other/results.bin", router.read_text())
        first = router.stat()
        ba.stage(self.root, self.source, planned)
        self.assertEqual(first, router.stat())
        doc = self.document(planned)
        parsed = durable_brief.parse(doc["raw"])
        self.assertEqual(durable_brief.queue_metadata(parsed)["artifacts"], planned)
        self.assertIn("Read the experiment first.", parsed["body"])
        self.assertIn(planned["router"], parsed["body"])
        again = durable_brief.amend(parsed, expected=doc["definitionSha256"], actor="author",
                                    body="# Revised", reason="Clarify the objective")
        self.assertEqual(again["body"].count(ba.START), 1)
        self.assertEqual(ba.strip_section(again["body"]), "# Revised\n")
        disabled = durable_brief.amend(again, expected=again["definitionSha256"], actor="author",
                                       artifacts={"enabled": False}, reason="Remove help")
        self.assertNotIn("Read the experiment", durable_brief.render_definition_only(disabled))
        for current in (again, disabled):
            shared = durable_brief.to_shareable(current)
            durable_brief.parse(shared["raw"])
            for phrase in ("Read the experiment", planned["router"], "other/results.bin"):
                self.assertNotIn(phrase, shared["raw"])
        (self.dest / "other/results.bin").write_bytes(b"\0\1\3")
        with self.assertRaisesRegex(ba.Problem, "differ"):
            ba.check(self.root, planned)
        with self.assertRaisesRegex(ba.Problem, "differ"):
            ba.stage(self.root, self.source, planned)

    def test_invalid_names_links_and_changes_fail_before_installation(self):
        target = self.incoming / "readme.md"
        for make in (target.symlink_to, target.hardlink_to):
            make(self.source)
            with self.assertRaises(ba.Problem):
                ba.plan(self.source, "sample", True)
            target.unlink()
        from checkpoint import MAX_BLOB
        with target.open("wb") as f:
            f.truncate(MAX_BLOB + 1)
        with self.assertRaisesRegex(ba.Problem, "checkpoint limit"):
            ba.plan(self.source, "sample", True)
        target.unlink()
        target.symlink_to(self.root / "manual", target_is_directory=True)
        with self.assertRaisesRegex(ba.Problem, "link"):
            ba.plan(self.source, "sample", True)
        target.unlink()
        (self.incoming / "README.md").write_text("What to read.")
        pin = ba.plan(self.source, "sample", True)
        for key in ("/secret", "nested/../notes", "other\\target", ".intake.md", "a/.git/file"):
            bad = copy.deepcopy(pin)
            bad["pins"][key] = "b" * 64
            with self.assertRaises(ba.Problem):
                ba.check(self.root, bad)
        with self.assertRaises(ba.Problem):
            ba.check(self.root, {**pin, "router": "briefs/artifacts/../README.md"})
        target.write_text("unexpected new file")
        with self.assertRaisesRegex(ba.Problem, "changed"):
            ba.stage(self.root, self.source, pin)
        self.assertFalse(self.dest.exists())
        self.assertFalse(list(self.dest.parent.iterdir()))
        self.dest.symlink_to(self.incoming)
        with self.assertRaisesRegex(ba.Problem, "link"):
            ba.stage(self.root, self.source, pin)

    def test_pinned_revision_uses_git_objects_and_refuses_links(self):
        data = b"Read me."
        (self.incoming / "README.md").write_bytes(data)
        pin = ba.plan(self.source, "sample", True)
        revision = "a" * 40
        oid = "b" * 40
        listing = SimpleNamespace(returncode=0, stdout=f"100644 blob {oid} 8\t{pin['router']}\0".encode())
        with patch.object(ba.git_objects, "git", return_value=listing) as git, \
             patch.object(ba.git_objects, "blobs", return_value=[(oid, 8, data)]):
            ba.check(self.root, pin, revision=revision)
            self.assertIn(revision, git.call_args.args)
            listing.stdout = listing.stdout.replace(b"100644", b"120000")
            with self.assertRaises(ba.Problem):
                ba.check(self.root, pin, revision=revision)
            # A blob directly at the folder path itself must be rejected.
            folder_path = pin["router"].rsplit("/", 1)[0]
            listing.stdout = f"100644 blob {oid} 8\t{folder_path}\0".encode()
            with self.assertRaisesRegex(ba.Problem, "escapes"):
                ba.check(self.root, pin, revision=revision)

    def test_phase_requires_exact_inputs_before_work(self):
        (self.incoming / "README.md").write_text("Input")
        meta = ba.plan(self.source, "sample", True)
        ba.stage(self.root, self.source, meta)
        doc = self.document(meta)
        self.source.write_text(doc["raw"])
        record = {"definitionSha256": doc["definitionSha256"], "artifacts": meta}
        run = SimpleNamespace(root=self.root)
        args = SimpleNamespace(brief=self.source, queue_record=json.dumps(record))
        self.assertIn("First text", single_run.phase_template(run, args, "setup", "unused"))
        (self.dest / "README.md").write_text("Drift")
        with self.assertRaisesRegex(single_run.Problem, "differ"):
            single_run.phase_template(run, args, "setup", "unused")
        # Stale enabled launch record must be refused when admitted brief disabled attachments.
        self.source.write_text("# Assignment\n")
        disabled_doc = self.document({"enabled": False})
        self.source.write_text(disabled_doc["raw"])
        bad_record = {"definitionSha256": disabled_doc["definitionSha256"], "artifacts": meta}
        args_bad = SimpleNamespace(brief=self.source, queue_record=json.dumps(bad_record))
        with self.assertRaisesRegex(single_run.Problem, "match the admitted"):
            single_run.phase_template(run, args_bad, "setup", "unused")
        import brief_queue
        bad_entry = {"name": "sample", "copy": str(self.source.relative_to(self.root)),
                     "source": str(self.source), "durableBrief": {
                         "definitionSha256": disabled_doc["definitionSha256"], "artifacts": meta}}
        with self.assertRaisesRegex(brief_queue.Problem, "match the admitted"):
            brief_queue.prompt_files(self.root, bad_entry, {"prompt": "aspirational-product"})
        # Cross-filesystem-safe install copies from staged tree and leaves staged tree intact.
        staging_root = self.root / "staged"
        target_root = self.root / "installed"
        (self.dest / "README.md").write_text("Input")
        ba.stage(staging_root, self.source, meta)
        self.assertEqual(ba.install(staging_root, target_root, meta), ["briefs/artifacts/sample/README.md"])
        self.assertTrue((staging_root / meta["router"]).is_file())
        self.assertTrue((target_root / meta["router"]).is_file())

    def test_narrowed_worker_sees_only_explicit_assets(self):
        entry = {"name": "tiny", "project": "verification/projects/acme/demo/4/aa-bb",
                 "view": {"mode": "blind", "narrow": True}}
        hint = "briefs/artifacts/sample/hint.md"
        secret = "briefs/accepted/sample.md"
        for name in (hint, secret):
            path = self.root / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(name)
        with patch.object(worker_view, "git", return_value=SimpleNamespace(stdout="a" * 40)), \
             patch.object(worker_view, "blobs", return_value={}):
            hidden = worker_view.hidden(self.root, entry)
            self.assertIn("briefs", hidden["hide"])
            entry["view"]["assets"] = [{"path": hint, "sha256": hashlib.sha256(hint.encode()).hexdigest()}]
            view = worker_view.hidden(self.root, entry)
            visible = worker_view.patterns(self.root, view["hide"], view["keep"])
            self.assertTrue(any(hint.startswith(path) for path in visible))
            self.assertFalse(any(secret.startswith(path) for path in visible))
        # Simulate an earlier leg claiming the hidden file as its own. The
        # sparse set must still name just the approved file. If even a stale
        # copy remains on disk this view has not been enforced.
        with patch.object(worker_view, "adopt", return_value={}), \
             patch.object(worker_view, "own_changes", return_value=[secret]), \
             patch.object(worker_view, "search_ignore", return_value=False), \
             patch.object(worker_view, "_jj", return_value=SimpleNamespace(returncode=0)) as jj:
            self.assertFalse(worker_view.materialize(self.root, self.root, view)["enforced"])
            args = jj.call_args_list[0].args
            self.assertIn(hint, args)
            self.assertNotIn(secret, args)
            self.assertNotIn("briefs/artifacts", args)
            shutil.rmtree(self.root / "briefs/accepted")
            self.assertTrue(worker_view.materialize(self.root, self.root, view)["enforced"])
            (self.root / hint).write_text("different")
            self.assertFalse(worker_view.materialize(self.root, self.root, view)["enforced"])


if __name__ == "__main__":
    unittest.main()
