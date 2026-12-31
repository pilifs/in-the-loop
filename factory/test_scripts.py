"""Rehearse every side effect on stand-ins. Never contact a remote or the watcher."""
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import ROOT, commands, run  # noqa: E402,F401
from factory.services import checkpoint_scripts as runner, claim_review  # noqa: E402
import script_targets  # noqa: E402
import toolchains  # noqa: E402

BASE, TIP = "a" * 40, "b" * 40


class Scripts(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.entries = toolchains.read(ROOT)["scripts"]
        self.span = runner.Range(self.root, BASE, TIP, self.root, self.root)
        self.enterContext(patch.object(runner.subprocess, "run", side_effect=AssertionError("unexpected process")))

    def test_manifest_and_cli_refuse_bypasses(self):
        for target, field, value in (("preflight", "parallel", ["quick"]), ("quick", "action", "checkpoint"),
                                     ("quick", "tools", ["unknown"]), ("checkpoint", "requires", "quick"),
                                     ("quick", "run", "arbitrary"), ("preflight", "parallel", ["checkpoint"])):
            with self.subTest(target=target), self.assertRaises(ValueError):
                spec = {**self.entries, target: dict(self.entries[target], **{field: value})}
                script_targets.validate(spec, toolchains.read(ROOT)["tools"])
        with patch.object(runner, "execute", side_effect=AssertionError):
            for args in (["checkpoint"], ["checkpoint", "--dry-run", "--publish"], ["quick", "--publish"]):
                self.assertNotEqual(run.run(["scripts", "run", *args], err=lambda _: None), 0)
            lines = []
            self.assertEqual(run.run(["scripts", "run", "checkpoint", "--dry-run", "--json"], out=lines.append), 0)
            self.assertEqual({row["action"] for row in json.loads(lines[0])["checks"]}, script_targets.CHECKS)

    def standins(self):
        self.enterContext(patch.object(Path, "home", return_value=self.root))
        self.enterContext(patch.object(runner.publication_guard, "protected", return_value=False))
        self.enterContext(patch.object(runner.checkpoint, "altered_view", return_value=[]))
        self.enterContext(patch.object(runner, "git", return_value="false"))
        self.enterContext(patch.object(runner, "line_review"))
        self.enterContext(patch.object(runner, "commit", side_effect=lambda _, ref: TIP if ref == runner.LINE else BASE))
        self.remote = self.enterContext(patch.object(runner, "remote", return_value=BASE))
        self.output = self.enterContext(patch.object(runner, "output", return_value=""))

    def test_parallel_checks_publish_only_the_tested_revision(self):
        self.standins()
        gate = threading.Barrier(5, timeout=2)

        def check(span, action):
            self.assertEqual((span.base, span.revision), (BASE, TIP))
            gate.wait()
            return True, action

        with patch.object(runner, "check", check):
            report = runner.execute(self.root, script_targets.plan(self.entries, "preflight"))
            self.assertTrue(report["ok"])
            self.output.assert_not_called()
            self.remote.side_effect = [BASE, BASE, TIP]
            report = runner.execute(self.root, script_targets.plan(self.entries, "checkpoint"))
            self.assertTrue(report["published"])
            self.assertEqual(self.output.call_args.args[1][-4:], [runner.SYNC, "checkpoint", "--rev", TIP])
            self.assertEqual(self.output.call_count, 1)
            self.remote.side_effect = [BASE, BASE, BASE]
            with self.assertRaisesRegex(runner.Stopped, "unconfirmed"):
                runner.execute(self.root, script_targets.plan(self.entries, "checkpoint"))

    def test_failed_checks_movement_and_stop_file_prevent_publication(self):
        self.standins()
        plan = script_targets.plan(self.entries, "checkpoint")
        for failed in script_targets.CHECKS:
            def check(span, action, bad=failed):
                if action == bad:
                    raise ValueError("private detail")
                return True, ""
            with patch.object(runner, "check", check):
                report = runner.execute(self.root, plan)
            self.assertFalse(report["ok"])
            self.assertNotIn("private detail", str(report))
            self.assertEqual(len(report["results"]), 5)
        with patch.object(runner, "check", return_value=(True, "")):
            with patch.object(runner, "commit", side_effect=[BASE, TIP, BASE, BASE]), self.assertRaisesRegex(runner.Stopped, "line changed"):
                runner.execute(self.root, plan)
            self.remote.side_effect = [BASE, TIP]
            with self.assertRaisesRegex(runner.Stopped, "Develop changed"):
                runner.execute(self.root, plan)
            with patch.object(runner.publication_guard, "protected", return_value=True), patch.object(runner, "public_target", return_value=None):
                with self.assertRaisesRegex(runner.Stopped, "public selection"):
                    runner.execute(self.root, plan)
            flag = self.root / ".cache/in-the-loop/writer-tmp/NO-PUSH"
            flag.parent.mkdir(parents=True)
            flag.touch()
            with self.assertRaisesRegex(runner.Stopped, "NO-PUSH"):
                runner.execute(self.root, plan)
        self.output.assert_not_called()

    def test_receipts_require_clean_first_pass_and_same_range(self):
        record = dict(schema="test-run/v1", result="clean-pass", scope="changed-quick", tree=TIP, endTree=TIP,
                      treeVerified=True, quickSelection=dict(request=dict(bases=[BASE], policy="ordinary")),
                      replaySummary=dict(complete=True, counts=dict(matched=1)))
        self.assertTrue(runner.clean_run(record, BASE, TIP))
        for fields in (dict(result="verified-retry"), dict(tree=BASE), dict(endTree=BASE), dict(scope="full-default"),
                       dict(replaySummary={}), dict(quickSelection={}), dict(replaySummary=dict(complete=True, counts=dict(changed=1)))):
            self.assertFalse(runner.clean_run({**record, **fields}, BASE, TIP))
        receipt = dict(schema="itl-checkpoint/v1", remote="origin", bookmark="develop", before=BASE, after=TIP)
        with patch.object(runner, "output", return_value=json.dumps(receipt)) as output:
            self.assertTrue(runner.check(self.span, "checkpoint-dry-run")[0])
            self.assertIn("--dry-run", output.call_args.args[1])
            output.return_value = json.dumps(dict(receipt, after=BASE))
            self.assertFalse(runner.check(self.span, "checkpoint-dry-run")[0])
            output.return_value = json.dumps(dict(checkpoint=dict(state="blocked")))
            self.assertFalse(runner.check(self.span, "redaction-impact")[0])
            self.assertIn(TIP, output.call_args.args[1])
        with patch.object(runner.checkpoint, "placements", return_value=[]) as places, \
             patch.object(runner.checkpoint, "held_back", return_value=["private detail"]):
            self.assertEqual(runner.check(self.span, "held-results"), (False, "1 blocking issues"))
            places.assert_called_once_with(self.span.services, TIP, [BASE], strict=True)

    # guards: esc-47b3d063ffb042048db16353e34d7f1c
    def test_rehearsal_selects_one_standalone_receipt(self):
        receipt = dict(schema="itl-checkpoint/v1", remote="origin", bookmark="develop", before=BASE, after=TIP)
        good = json.dumps(receipt, indent=1)
        other = json.dumps({"progress": 1})
        item = dict(name="rehearse", action="checkpoint-dry-run")
        with patch.object(runner, "output") as output:
            for prefix in ("", "note: {pending}", other, "{bad json}", "   " + other):
                with self.subTest(prefix=prefix):
                    output.return_value = f"{prefix}\n{good}\ndry run complete\n{other}\n"
                    self.assertTrue(runner.result(self.span, item)["ok"])
            for text in ("", other, good[:-1], good + " trailing", good + "\n" + good,
                         "note: " + good, json.dumps({"nested": receipt}, indent=1),
                         json.dumps([receipt], indent=1),
                         *(json.dumps(dict(receipt, **{field: "wrong"})) for field in receipt)):
                with self.subTest(text=text):
                    output.return_value = text
                    self.assertFalse(runner.result(self.span, item)["ok"])

    def test_quick_scratch_uses_supplied_directory_or_private_cache(self):
        with patch.object(Path, "home", return_value=self.root), patch.dict(os.environ, clear=True), \
                patch.object(runner.default_run, "tree_of", return_value=(TIP, TIP)), \
                patch.object(runner, "git", return_value=TIP), patch.object(runner.subprocess, "run") as invoke:
            invoke.return_value.returncode = 1
            for supplied in (None, "", str(self.root / "assigned")):
                if supplied is not None:
                    os.environ["TMPDIR"] = supplied
                with self.assertRaisesRegex(runner.Stopped, "preview failed"):
                    runner.quick(self.span)
                log = Path(invoke.call_args.kwargs["stdout"].name)
                self.assertEqual(log.parent.parent, Path(supplied) if supplied else self.root / ".cache/in-the-loop")
                self.assertTrue(log.is_file())
                self.assertEqual(os.environ.get("TMPDIR"), supplied)

    # guards: esc-77e6454e1f9149d4858b1a3bf48418db
    def test_an_older_summary_passes_only_if_it_was_read_by_hand_and_is_already_public(self):
        path = "verification/experiments/proof-01-fixture/runs/a/b/"
        rows = {path + "summary.json": TIP, path + "raw/other-current.json": BASE}
        verdict, reviewed = '{"verdict":"violation"}', self.root / "reviewed"

        def review(listed, public, summary='{"rows": []}'):
            reviewed.write_text("other/current\n" + listed)
            with patch.object(claim_review, "tree", side_effect=[rows, public]), \
                 patch.object(claim_review.git_objects, "blobs", return_value=[(TIP, None, summary), (BASE, None, verdict)]):
                return claim_review.review(self.root, BASE, TIP, reviewed)

        listed = f"unread:{path}summary.json\n"
        self.assertEqual(review(listed, rows), (True, "1 claims, 0 unreviewed, 1 older summaries read by hand"))
        for case in (("", rows), (listed, {}), (listed, {path + "summary.json": BASE}), (path + "summary.json\n", rows)):
            with self.subTest(case=case), self.assertRaises(claim_review.OlderSummary):
                review(*case)
        with self.assertRaises(KeyError):    # an unknown layout is never taken for the older one
            review(listed, rows, '{"other": []}')

    def test_claim_inventory_and_line_review_fail_closed(self):
        path = "verification/experiments/proof-01-fixture/runs/a/b/"
        rows = {path + "result.json": TIP, path + "raw/other-current.json": BASE}
        raw = json.dumps(dict(answers=dict(case=dict(parent=dict(jvm=dict(false=True)), current=dict(strict=dict(verdict="refuted"))))))
        data = [(TIP, None, raw), (BASE, None, '{"verdict":"violation"}')]
        reviewed = self.root / "reviewed"
        reviewed.write_text("case\n")
        with patch.object(claim_review, "tree", return_value=rows), patch.object(claim_review.git_objects, "blobs", return_value=data):
            self.assertFalse(claim_review.review(self.root, BASE, TIP, reviewed)[0])
            reviewed.write_text("case\nother/current\n")
            self.assertTrue(claim_review.review(self.root, BASE, TIP, reviewed)[0])
            rows[path + "unread"] = TIP
            with self.assertRaises(ValueError):
                claim_review.review(self.root, BASE, TIP, reviewed)
        with patch.object(runner, "git", return_value=TIP + " Direct change"):
            (self.root / "land-queue.txt").write_text("")
            direct = self.root / "line-read.txt"
            direct.write_text("")
            with self.assertRaisesRegex(runner.Stopped, "unreviewed"):
                runner.line_review(self.span)
            direct.write_text(TIP + "\n")
            runner.line_review(self.span)
