"""Managed capture and the writer's private landing observations."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import ROOT
from factory.landing import commit_origin, landing_relay
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Managed(unittest.TestCase):
    def test_worker_start_is_an_action_pointer_for_the_exact_launch(self):
        pin = dict(version=1, basis="worker-start", client="opencode", offset=8, journal="a"*64, head="b"*64,
                   session="c"*32, launch="d"*32, attempt="e"*32, call="f"*32)
        for change in (dict(client="codex"), dict(attempt=None), dict(offset=True), dict(tool="extra"), dict(turn="a"*32)):
            self.assertEqual(commit_origin.checked(pin | change), commit_origin.gap("invalid-observation"))
        env = dict(ITL_EVENT_CLI="/outside/itl", ITL_EVENT_START="1"*64, ITL_EVENT_SESSION=pin["session"],
                   ITL_EVENT_INVOCATION=pin["launch"], ITL_EVENT_INPUT=pin["call"])
        actor = dict(kind="unknown")
        with (patch.dict(os.environ, env, clear=True), patch.object(commit_origin.shutil,"which",return_value="/outside/itl"),
              patch.object(commit_origin.subprocess,"run",return_value=Mock(returncode=0,stdout=json.dumps(pin).encode()))):
            self.assertEqual(commit_origin.observe(ROOT,actor),pin)
            self.assertEqual(commit_origin.observe(ROOT,dict(kind="service")),commit_origin.gap("service"))
            os.environ["ITL_EVENT_INPUT"] = "1"*32
            self.assertEqual(commit_origin.observe(ROOT,actor),commit_origin.gap("invalid-observation"))

    def test_managed_capture_never_upgrades_an_attempt_to_a_call(self):
        caller = dict(version=1, basis="managed-attempt", client="codex", gap="turn-unavailable", offset=12,
                      journal="1" * 64, head="2" * 64, session="3" * 32, launch="4" * 32, start="5" * 64,
                      wrapper_session="6" * 32, attempt="7" * 32, selection="8" * 32, supplied="9" * 32, binding="a" * 32)
        for change in (dict(call="b" * 32), dict(turn="b" * 32), dict(offset=True), dict(gap="unavailable"),
                       dict(client="claude"), dict(start="short"), dict(attempt="private"), dict(label="private")):
            self.assertEqual(commit_origin.checked(caller | change), commit_origin.gap("invalid-observation"))
        env = {name: caller[field] for field, name in commit_origin.MANAGED.items()}
        env.update(ITL_EVENT_CLI="/trusted/launcher", ITL_HOOKS="off")
        actor = dict(kind="agent", client="codex")
        root = Path(__file__).resolve().parents[1]
        with (patch.dict(os.environ, env, clear=True), patch.object(commit_origin.shutil, "which", return_value="/trusted/itl"),
              patch.object(commit_origin.subprocess, "run") as run):
            run.return_value.returncode = 0
            run.return_value.stdout = json.dumps(caller).encode()
            self.assertEqual(commit_origin.observe(root, actor), caller)
            self.assertEqual(run.call_args.args[0], ["/trusted/itl", "events", "origin"])
            os.environ["ITL_EVENT_INPUT"] = "b" * 32
            self.assertEqual(commit_origin.observe(root, actor), commit_origin.gap("invalid-observation"))
            del os.environ["ITL_EVENT_INPUT"]
            self.assertEqual(commit_origin.observe(root, actor), commit_origin.gap("managed"))
            self.assertEqual(run.call_count, 2)
            os.environ.clear()
            os.environ["ITL_HOOKS"] = "off"
            self.assertEqual(commit_origin.observe(root, actor), commit_origin.gap("excluded"))


class Relay(unittest.TestCase):
    def test_the_relay_preserves_input_scope_across_batches(self):
        work = Mock()
        before, outside, now = ("1" * 40, "2" * 40, "3" * 40)
        work.ask.return_value = {"answers": [{"recorded": {"by": landing_relay.RECORDER}}, None]}
        row = dict(kind="CommitLanded", version=1, inputs=[before, outside], data=dict(submission="one"),
                   actor={"kind": "unknown"}, origin={"note": "private"})
        landing_relay.publish(work, [(now, row)], 7)
        change, cursor = work.apply.call_args.args
        self.assertEqual(change["record"]["inputs"], ["landing-record/" + before, {"in": "landing-record", "id": outside}])
        self.assertNotIn("private", str(change))
        self.assertNotIn("consumers", change["record"])
        self.assertEqual(cursor["put"], dict(name=landing_relay.CURSOR, value=now, expect=7))

    @cost("tool")
    def test_prepared_commit_and_lost_reply_relay_outside_the_writer_lock(self):
        from factory.landing import commit_writer, landing_record, writer_effects
        from engine.python import itl_work

        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, dict(HOME=str(root), PATH=os.defpath, GIT_CONFIG_NOSYSTEM="1"), clear=True))
        subprocess.run(["git", "init", "-q", "--template=", str(root)], check=True)
        writer = commit_writer.Authority(root)
        base = writer.descriptor({"name": "base"})
        candidate = writer.descriptor({"name": "candidate"}, [base])
        writer.initialize(base, "test")
        work = Mock()
        self.enterContext(patch.object(landing_relay.shutil, "which", return_value="/fixture/itl"))
        self.enterContext(patch.object(itl_work, "Work", return_value=work))
        # An idle writer with no record has nothing to retry.
        marker = writer.directory.parent / "itl/repository"
        marker.parent.mkdir(exist_ok=True)
        marker.touch()
        work.value.return_value = None, 0
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            landing_relay.deliver(writer, maintenance=True)
        self.assertEqual(errors.getvalue(), "")
        marker.unlink()
        work.reset_mock()
        # No journal, then no reviewed declarations. Neither gets installed.
        writer.request("private", base, candidate, prepared=True, origin={"secret": "private words"})
        work.value.assert_not_called()
        marker.touch()
        work._call.return_value = {"kinds": []}
        landing_relay.deliver(writer)
        work.apply.assert_not_called()
        declarations = tomllib.loads((ROOT / ".itl/events/landings.toml").read_text())
        declarations["LandingRefused"]["facts"]["reason"].sort()
        work._call.return_value = {"kinds": [dict(kind=k, **declarations[k]) for k in landing_record.KINDS]}
        holders = []
        work.apply.side_effect = lambda *a, **k: holders.append(writer._holder)
        writer.request("second", base, candidate, prepared=True)
        first = work.apply.call_args.args
        self.assertEqual([row["record"]["kind"] for row in first[:-1]], ["LandingRecordStarted", "CommitPrepared", "CommitPrepared"])
        self.assertNotIn("private words", str(first))
        self.assertEqual(holders, [None])
        work.value.return_value = writer.ref(landing_record.CHAIN), 1
        work.apply.side_effect = TimeoutError("private diagnostic")
        request = writer.request("direct", base, candidate)
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            result = writer.admit(request["attempt"], Mock(side_effect=ValueError("private refusal")))
        self.assertEqual(result["state"], "blocked")
        self.assertIn("relay pending", errors.getvalue())
        self.assertNotIn("private", errors.getvalue())
        lost = work.apply.call_args
        self.assertNotIn("private refusal", str(lost))
        self.assertNotIn("process", lost.args[0]["record"]["data"])
        work.apply.side_effect = None
        with patch.object(writer_effects, "_due_consumers", return_value=set()):
            self.assertEqual(writer_effects.maintenance(None, writer), [])
        self.assertEqual(work.apply.call_args, lost)
        self.assertEqual(work.apply.call_count, 3)
        # Simulate a cold journal with more than one page still to deliver.
        work.value.return_value = None, 0
        with patch.object(landing_relay, "BATCH", 2):
            landing_relay.deliver(writer)
            self.assertEqual(work.apply.call_count, 3)
            landing_relay.deliver(writer, maintenance=True)
            self.assertEqual(work.apply.call_args.args[:2], first[:2])
        work.value.return_value = "f" * 40, 8
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            landing_relay.deliver(writer)
        self.assertEqual(work.apply.call_count, 4)
        self.assertIn("relay pending", errors.getvalue())
