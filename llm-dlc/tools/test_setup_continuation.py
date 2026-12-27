"""A stopped setup with a real wait marker and a launch recorder, without a runner or writer."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from factory.briefs import brief_queue, queue_keeping, single_run, writer_runs
from factory.landing import writer_workspace
import run_common


class SetupContinuation(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.run = single_run.Run(self.root, "boot")
        self.run.update(session="made-up", folder=str(self.root), legs=[{}], memberGeneration=2,
                        queue={"phase": "setup"}, model="model", effort="medium", memory="none", verdictWait=1)
        self.marker = self.root / "verification/.state/setup-waits/single-boot.json"
        self.marker.parent.mkdir(parents=True)
        self.wait = dict(batch="prepare", rows={"pin": "one"}, leg=1, generation="2")
        self.marker.write_text(json.dumps(self.wait))
        self.args = single_run.build_parser().parse_args(["start", "boot", "--memory", "none", "--no-verification"])
        self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(patch.object(run_common, "nested_run_refusal", return_value=None))
        self.enterContext(patch.object(single_run.managed_recording, "select"))
        self.enterContext(patch.object(single_run, "ready_start_workspace", return_value=None))
        self.enterContext(patch.object(single_run, "change_id", return_value="base"))
        self.enterContext(patch.object(single_run, "start_client", return_value=("claude", {"model": "model"})))
        self.launch = self.enterContext(patch.object(run_common, "detached", return_value=4242))

    def test_local_continuation_needs_a_readable_settled_batch(self):
        original = self.run.path.read_bytes(), self.marker.read_bytes()
        retry = {"id": "one", "state": "superseded", "supersededBy": ["two"]}
        moving = {"jobs": [retry, {"id": "two", "state": "running"}]}
        settled = {"jobs": [retry, {"id": "two", "state": "collected"}, {"id": "other", "state": "running"}]}
        with patch.object(queue_keeping, "queue", side_effect=[None, moving, settled]):
            for why in ("queue.*single_run.py jobs boot", "still waits on 1.*two"):
                with self.assertRaisesRegex(single_run.Problem, why):
                    single_run._start(self.run, self.args)
                self.assertEqual((self.run.path.read_bytes(), self.marker.read_bytes()), original)
                self.launch.assert_not_called()
            self.assertEqual(single_run._start(self.run, self.args), 0)
        self.launch.assert_called_once()
        self.assertEqual(len(self.run.read()["legs"]), 2)

    def test_writer_registration_and_setup_landing_use_the_same_stop(self):
        from factory.older import sync
        self.args.queue_leg = True
        with (patch.object(writer_workspace, "configured", return_value=object()),
              patch.object(sync, "services"), patch.object(writer_runs, "register", return_value={"id": "c", "state": "queued"}) as register,
              patch.object(single_run, "unfinished_setup", return_value={"owed": True}) as finish,
              patch.object(queue_keeping, "queue", return_value=None) as queue):
            with self.assertRaisesRegex(single_run.Problem, "queue.*single_run.py jobs boot"):
                single_run.cmd_start(self.run, self.args)
            register.assert_not_called()
            reply = brief_queue.land_phase(self.root, {}, {"runs": {"setup": "boot"}}, "setup-land", True)
            self.assertEqual(reply["waiting"], "boot")
            self.assertEqual(reply["setupBatch"]["batch"], "prepare")
            self.assertIsNone(reply["setupBatch"]["left"])
            self.assertIn("single_run.py jobs boot", reply["next"])
            self.assertNotIn("None unsettled", reply["next"])
            finish.assert_not_called()
            queue.return_value = {"jobs": [{"id": "one", "state": "running"}]}
            with self.assertRaisesRegex(single_run.Problem, "still waits"):
                single_run.cmd_start(self.run, self.args)
            register.assert_not_called()
            queue.return_value = {"jobs": [{"id": "one", "state": "collected"}]}
            self.assertEqual(single_run.cmd_start(self.run, self.args), 0)
            register.assert_called_once()
            self.args.force = True
            queue.return_value = None
            self.assertEqual(single_run.cmd_start(self.run, self.args), 0)
            self.assertEqual((register.call_count, queue.call_count), (2, 4))
        self.launch.assert_not_called()

    def test_a_bad_reply_is_unknown_even_if_it_looks_empty(self):
        good = dict(schema=run_common.VIEW, jobs=[], idle=True)
        for reply in (subprocess.CompletedProcess([], 1, json.dumps(good)), subprocess.CompletedProcess([], 0, "{"),
                      subprocess.CompletedProcess([], 0, json.dumps({**good, "idle": None}))):
            with patch.object(run_common.subprocess, "run", return_value=reply):
                self.assertIsNone(single_run.setup_wait_gate(self.run)["left"])
        for reply in (OSError("offline"), {}, {"jobs": {}}, {"jobs": [None]}, {"jobs": [{"id": "another"}]},
                      {"jobs": [{"id": "one", "state": "running"}, {"id": "one", "state": "collected"}]},
                      {"jobs": [{"id": "one", "state": "superseded", "supersededBy": "two"}]},
                      {"jobs": [{"id": "one", "state": "finished", "heldBack": "false"}]},
                      {"jobs": [{"id": "one", "state": "queued"}], "drain": "false"},
                      {"jobs": [{"id": "one", "state": "waiting"}],
                       "readiness": [{"unanswered": "no", "wantedBy": ["one"]}]}):
            with self.subTest(reply=reply), patch.object(queue_keeping, "queue", side_effect=[reply]):
                with self.assertRaisesRegex(single_run.Problem, "queue"):
                    single_run._start(self.run, self.args)
        self.launch.assert_not_called()

    def test_only_current_waits_hold_and_human_decisions_still_pass(self):
        for status in ({"jobs": []}, {"jobs": [{"id": "one", "state": "held"}]},
                       {"jobs": [{"id": "one", "state": "blocked"}]},
                       {"jobs": [{"id": "one", "state": "waiting"}],
                        "readiness": [{"unanswered": True, "wantedBy": ["one"]}]},
                       {"jobs": [{"id": "one", "state": "queued"}], "drain": {"why": "held"}}):
            with patch.object(queue_keeping, "queue", return_value=status):
                self.assertIsNone(single_run.setup_wait_gate(self.run))
        with patch.object(queue_keeping, "queue", return_value=None) as queue:
            self.marker.unlink()
            self.assertIsNone(single_run.setup_wait_gate(self.run))
            for fields in ({"leg": 0}, {"generation": 1}, {"rows": {}}, {"batch": ""}):
                self.marker.write_text(json.dumps({**self.wait, **fields}))
                self.assertIsNone(single_run.setup_wait_gate(self.run))
            self.marker.write_text(json.dumps(self.wait))
            self.run.update(queue={"phase": "domain"})
            self.assertIsNone(single_run.setup_wait_gate(self.run))
            queue.assert_not_called()
            self.run.update(setup={"record": "setup.md"})
            self.args.force = True
            self.assertEqual(single_run._start(self.run, self.args), 0)
            queue.assert_not_called()
            self.launch.assert_called_once()

    def test_a_new_membership_does_not_inherit_an_earlier_queue_read(self):
        def replace(_):
            self.run.update(memberGeneration=3)
            self.marker.write_text(json.dumps({**self.wait, "generation": 3, "rows": {"pin": "next"}}))
            return {"jobs": [{"id": "one", "state": "collected"}]}

        with patch.object(queue_keeping, "queue", side_effect=replace):
            with self.assertRaisesRegex(single_run.Problem, "changed"):
                single_run._start(self.run, self.args)
        self.launch.assert_not_called()
        with patch.object(queue_keeping, "queue", return_value={"jobs": [{"id": "next", "state": "running"}]}):
            self.assertEqual(single_run.setup_wait_gate(self.run)["left"], 1)
        self.run.update(memberGeneration=4)
        with patch.object(queue_keeping, "queue", return_value=None) as queue:
            self.assertIsNone(single_run.setup_wait_gate(self.run))
            queue.assert_not_called()
