"""Offline managed clients at the shared CLI boundary. Default tests always select stand-ins."""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, call, patch
import uuid

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from factory.base.problem import Problem
from factory.briefs import queue_settings
from factory.clients import agent_client as adapter, continuity, managed_worker as worker
from factory.clients.trial_transport import OpenCode, Pi
from cache_files import sha256
import client_events
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Managed(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        base = Path(scratch.name).resolve()
        self.cwd = base / "workspace"
        self.cwd.mkdir()
        self.doc = self.cwd / "CLAUDE.md"
        self.doc.write_text("First line.\n\nA private instruction.\nLast line.\n")
        self.state = base / "state"
        self.sid = str(uuid.uuid4())
        self.env = dict(AGENT_CLIENT_STATE=str(self.state), HOME=str(base), PATH=os.defpath,
                        TMPDIR=str(base), ITL_UNDER_TEST="1")
        self.plan = ["--model", "fixture/local", "--effort", "low"]

    def test_offline_selection_does_not_admit_queue_roles_or_fallbacks(self):
        self.assertEqual(set(adapter.CLIENTS), {"claude", "codex", "agy"})
        for client in ("opencode", "pi"):
            selected = adapter.plan(client, "fixture/local", "low")
            self.assertEqual(selected["provider"], "fixture")
            self.assertFalse(selected["queueEligible"])
            self.assertEqual(selected["billingProfile"], "offline")
            self.assertEqual(selected.get("variant", selected.get("thinking")), "default" if client == "opencode" else "off")
            for key in ("client", "reviewClient", "setupClient"):
                with self.assertRaises(Problem):
                    queue_settings.checked({key: client})
            for model, level in (("fixture/local", "high"), ("gpt-6", "low"), ("local", "low"),
                                 ("claude-opus-5-6", "low"), ("auto", "low")):
                with self.assertRaises(Problem):
                    adapter.plan(client, model, level)
            with self.assertRaisesRegex(Problem, "wrong stock archive"):
                worker.build_of(client, self.doc)

    def test_static_preflight_refuses_shadows_without_printing_the_text(self):
        status = worker.instructions("pi", self.cwd)
        self.assertEqual(status["problems"], [])
        self.assertNotIn("private instruction", json.dumps(status))
        for name in ("AGENTS.md", "AGENTS.override.md"):
            (self.cwd / name).touch()
            self.assertTrue(worker.instructions("opencode", self.cwd)["problems"])
            (self.cwd / name).unlink()
        self.doc.unlink()
        self.assertTrue(worker.instructions("pi", self.cwd)["problems"])

    def test_observer_only_joins_matching_transport_digests(self):
        for client, via in worker.VIA.items():
            store, rows = Mock(), []
            store.append.side_effect = lambda batch: rows.extend(batch)
            turn = adapter.Turn(self.sid, self.cwd, self.state, client=client)
            text = "private payload\nwith a final newline\n"
            stamp = sha256(text.encode())
            given = dict(model=worker.MODEL, client=client, effort="low", resumed=None,
                         prompt={"sha256": stamp}, started="now")
            env = dict(ITL_EVENT_CLI="observer", ITL_EVENT_INVOCATION="1" * 32)
            with patch.object(client_events.Events, "launched", return_value=(store, "1" * 32)):
                observe = adapter.event_observer(env, turn, 1, given, None, prompt=text)
                observe("policy", client, [], "read-only", False, None)
                observe("supplied", via, stamp)
                observe("binding", str(uuid.uuid4()))
                observe("finished", 0, "success")
            self.assertNotIn("private payload", str(rows))
            self.assertNotIn(rows[0]["source"], client_events.CLIENTS)
            events = [dict(r, id=client_events.identity(r["source"], r["key"])) for r in rows]
            result, = client_events.turns(events)
            self.assertEqual((result["client"], result["via"], result["promptSha256"]), (client, via, stamp))
            self.assertFalse(result["policy"]["journalGranted"])
            self.assertEqual(result["result"]["outcome"], "success")
            external = [
                dict(source="jobs/direct", kind="JobSubmitted", version=1, inputs=[result["selection"]], id="j", data={}),
                dict(source="capture", kind="SessionCaptured", version=1, inputs=[result["result"]["event"]], id="c",
                     data=dict(session=self.sid, bytes=0, lines=0, generation=1, sha256=stamp, sourceEnd=0))]
            observed, = client_events.turns(events + external)
            self.assertEqual((observed["submissions"], observed["captures"]), ([], []))
            delivered = next(r for r in events if r["kind"] == "ContextSupplied")
            for key, value in (("via", "argv"), ("promptSha256", sha256(text.strip().encode()))):
                with patch.dict(delivered["data"], {key: value}):
                    with self.assertRaisesRegex(ValueError, "invalid client observation"):
                        client_events.turns(events)
                    gaps = []
                    wrong, = client_events.turns(events, on_gap=gaps.append)
                    self.assertEqual(gaps, [delivered])
                    self.assertIsNone(wrong["supplied"])
                    self.assertIsNone(wrong["result"])

    def test_client_errors_have_distinct_outcomes_and_no_payload(self):
        path = self.cwd / "stream"
        for status, subtype in [(401, "error_authentication"), (429, "error_quota"), (500, "error_provider")]:
            with self.assertRaises(continuity.ClientFailure) as failure:
                continuity.failed_request(dict(status=status, message="private text"))
            self.assertEqual(failure.exception.subtype, subtype)
            self.assertNotIn("private text", str(failure.exception))
            path.write_text(json.dumps(dict(type="result", subtype=subtype, result=str(failure.exception))))
            self.assertEqual(bool(adapter.turn_sign_in(path)), status == 401)
        # OpenCode names the kind. Neither the status nor the wording has to give it away.
        for kind, status, subtype in [("provider.auth", 403, "error_authentication"), ("provider.quota", 402, "error_quota"),
                                      ("provider.go-limit", None, "error_quota"), ("compaction.unavailable", None, "error_provider"),
                                      ("Private text", None, "error_provider")]:
            with self.assertRaises(continuity.ClientFailure) as failure:
                continuity.failed_request(dict(type=kind, status=status, message="private text"))
            self.assertEqual(failure.exception.subtype, subtype)
            self.assertNotIn("rivate text", str(failure.exception))
            self.assertEqual("compaction.unavailable" in str(failure.exception), kind == "compaction.unavailable")

    def test_cancel_only_the_bound_attempt_and_decline_pi_dialogs(self):
        binding = Mock(record=dict(native=dict(id="ses_a"), pending=dict(message="msg_x")))
        server = OpenCode(1, "", binding)
        server.http = Mock(side_effect=[Problem("already delivered"), None])
        server.stop()
        self.assertEqual(server.http.call_args_list, [
            call("session/ses_a/inbox/msg_x", method="DELETE", timeout=1),
            call("session/ses_a/interrupt?resume=false", method="POST", discard=True, timeout=1)])
        child = Mock()
        rpc = Pi(child, binding)
        rpc.buffer = b'{"type":"extension_ui_request","id":"ui"}\r\n'
        rpc.read(0)
        self.assertEqual(json.loads(child.stdin.write.call_args.args[0]),
                         dict(type="extension_ui_response", id="ui", cancelled=True))
        rpc.send = Mock(side_effect=["a", "b", "c"])
        rpc.read = Mock(side_effect=[dict(type="response", id="b"), dict(type="response", id="c")])
        rpc.stop()
        self.assertEqual(rpc.send.call_args_list, [call("clear_queue"), call("abort_retry"), call("abort")])
        self.assertEqual(rpc.read.call_count, 2)

    def test_ambiguous_delivery_produces_one_error_and_blocks_another_launch(self):
        command = ["run", "--client", "pi", "--session", self.sid, "--cwd", str(self.cwd), *self.plan, "hello"]
        submitted = dict(kind="submitted", operation="prompt", sha256=sha256(b"hello"))
        for data in ([submitted], [dict(submitted, sha256="wrong")], [submitted, submitted],
                     [dict(kind="error", subtype="success", reason="wrong")]):
            command[4] = str(uuid.uuid4())
            out = StringIO()
            with (patch.dict(os.environ, self.env, clear=True), patch.object(worker.shutil, "which", return_value="/usr/bin/bwrap"),
                  patch.object(worker, "exchange", return_value=iter(data)) as launch, redirect_stdout(out)):
                self.assertEqual(adapter.main(command), 1)
                self.assertEqual(adapter.main(command), 1)
                self.assertEqual(launch.call_count, 1)
            ends = [row for row in map(json.loads, out.getvalue().splitlines()) if row["type"] == "result"]
            self.assertEqual(len(ends), 2)
            self.assertTrue(all(row["is_error"] for row in ends))

    def test_an_unencodable_prompt_leaves_the_session_unused(self):
        command = ["run", "--client", "pi", "--session", self.sid, "--cwd", str(self.cwd), *self.plan, "bad \udcff byte"]
        with (patch.dict(os.environ, self.env, clear=True), patch.object(worker.shutil, "which", return_value="/usr/bin/bwrap"),
              patch.object(worker, "exchange") as launch, redirect_stdout(StringIO())):
            self.assertEqual(adapter.main(command), 1)
            self.assertIsNone(adapter.binding(self.sid, self.cwd))
        launch.assert_not_called()

    def call(self, cmd, client=None, *args, code=0, text=None, **env):
        argv = [sys.executable, ROOT / "llm-dlc/tools/agent_client.py", cmd, "--session", self.sid, "--cwd", self.cwd]
        if client:
            argv += ["--client", client]
        result = subprocess.run([*argv, *args], env={**self.env, **env}, input=text, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, code, (result.stderr, result.stdout))
        return result.stdout

    def exercise(self, client):
        if not shutil.which("bwrap"):
            self.skipTest("requires bubblewrap")
        wrong = "pi" if client == "opencode" else "opencode"
        self.call("run", client, *self.plan, "--require-thread", "no new session", code=1)
        self.call("run", client, *self.plan, "--sandbox", "workspace-write", "denied", code=1)
        self.assertFalse((self.state / "offline" / self.sid).exists())
        text = "Inspect the document.\nSecond line – π\n"
        first = list(map(json.loads, self.call("run", client, *self.plan, "-", text=text).splitlines()))
        self.assertEqual([r["type"] for r in first], ["system", "assistant", "assistant", "result"])
        self.assertEqual(first[0]["subtype"], "init")
        self.assertEqual(first[1]["message"]["content"][0]["type"], "tool_use")
        self.assertEqual(first[-1]["subtype"], "success")
        self.assertIsNone(first[-1]["turn_cost_usd"])
        self.call("exists", client)
        self.call("exists", wrong, code=1)
        public = json.loads(self.call("binding"))
        handle = self.call("thread").strip()
        self.assertEqual(handle, public["thread"])
        self.assertEqual((public["client"], public["status"], public["attempts"]), (client, "ready", 1))
        self.assertFalse(worker.ready(public, self.state, self.cwd, str(uuid.uuid4())))
        self.assertNotIn("private instruction", str(public))
        self.assertNotIn("ses_fixture", str(first))
        self.assertNotIn("pi:custom", str(first))
        self.assertEqual([json.loads(line) for line in Path(public["attempt"]).read_bytes().splitlines()], first)
        given = json.loads(Path(public["attempt"]).with_suffix(".given.json").read_bytes())
        self.assertEqual(given["prompt"]["sha256"], sha256(text.encode()))
        self.assertNotIn("Second line", str(given))
        self.call("run", wrong, *self.plan, "wrong", code=1)
        self.call("compact", wrong, code=1)
        self.call("run", client, *self.plan, "stale", FEATURE_LOOP_REQUIRE_RESUME="different", code=1)
        self.assertEqual(public, json.loads(self.call("binding")))
        compact = list(map(json.loads, self.call("compact", client).splitlines()))
        self.assertEqual([r["subtype"] for r in compact], ["init", "compact_boundary", "success"])
        # The stock clients can refuse a second compaction. It must not leave a pending attempt behind.
        bound = json.loads(self.call("binding"))
        self.assertIn("already compacted", self.call("compact", client, code=1))
        self.assertEqual(json.loads(self.call("binding")), bound)
        final = list(map(json.loads, self.call("run", client, *self.plan, "--require-thread", "again").splitlines()))
        self.assertTrue(all(row["thread_id"] == handle for row in first + compact + final))
        self.assertEqual(final[-1]["subtype"], "success")
        self.assertNotEqual(first[1]["message"]["content"][0]["id"], final[1]["message"]["content"][0]["id"])
        before = json.loads(self.call("binding"))
        self.assertEqual(before["attempts"], 3)
        raw = self.doc.read_bytes()
        self.doc.write_text("changed")
        self.call("run", client, *self.plan, "changed", code=1)
        self.assertEqual(json.loads(self.call("binding")), before)
        self.doc.write_bytes(raw)
        (self.state / "offline" / self.sid / "bindings" / (self.sid + ".json")).unlink()
        self.call("exists", client, code=1)
        self.call("run", client, *self.plan, "missing", code=1)
        self.assertEqual(json.loads(self.call("binding")), before)

    @cost("tool")
    def test_opencode_managed_lifecycle(self):
        self.exercise("opencode")

    @cost("tool")
    def test_pi_managed_lifecycle(self):
        self.exercise("pi")


if __name__ == "__main__":
    unittest.main()
