"""Offline managed clients at the shared CLI boundary. Default tests always select stand-ins."""
from contextlib import ExitStack, nullcontext, redirect_stdout
from io import BytesIO, StringIO
import json
import os
import signal
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, call, patch
import uuid

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from factory.base.problem import Problem
from factory import harness_trial
from factory.briefs import queue_settings
from factory.clients import agent_client as adapter, continuity, managed_worker as worker
from factory.clients.harness_standin import compactable
from factory.clients.trial_transport import OpenCode, Pi, pi_failure
from factory.harness_fixture import WorkerProvider
from factory.harness_trial import stop_on_eof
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
        for failure, outcome in [(dict(error=dict(statusCode=429), errorMessage="not logged in"), "error_quota"),
                                 (dict(status=401, error="quota"), "error_authentication"),
                                 (dict(errorMessage="private reply"), "error_provider")]:
            with self.assertRaises(continuity.ClientFailure) as caught:
                pi_failure(failure)
            self.assertEqual(caught.exception.subtype, outcome)
            self.assertNotIn("private", str(caught.exception))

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
            def interrupted(argv, request, timeout):
                yield dict(kind="prepared", reservation=request["reservation"])
                yield from data

            with (patch.dict(os.environ, self.env, clear=True), patch.object(worker.shutil, "which", return_value="/usr/bin/bwrap"),
                  patch.object(worker, "exchange", side_effect=interrupted) as launch, redirect_stdout(out)):
                self.assertEqual(adapter.main(command), 1)
                self.assertEqual(adapter.main(command), 1)
                self.assertEqual(launch.call_count, 1)
            ends = [row for row in map(json.loads, out.getvalue().splitlines()) if row["type"] == "result"]
            self.assertEqual(len(ends), 2)
            self.assertTrue(all(row["is_error"] for row in ends))

    def test_preflight_is_retryable_but_an_unacknowledged_delivery_is_not(self):
        command = ["run", "--client", "pi", "--session", self.sid, "--cwd", str(self.cwd), *self.plan, "hello"]
        with (patch.dict(os.environ, self.env, clear=True), patch.object(worker.shutil, "which", return_value="bwrap"),
              patch.object(worker, "exchange", side_effect=OSError) as launch, redirect_stdout(StringIO())):
            for _ in range(2):
                self.assertEqual(adapter.main(command), 1)
                self.assertIsNone(adapter.binding(self.sid, self.cwd))
                self.assertFalse((self.state / "offline" / self.sid).exists())
            self.assertEqual(launch.call_count, 2)
        rpc = Pi(None, Mock())
        rpc.verify = Mock()
        rpc.request = Mock(side_effect=TimeoutError)
        with self.assertRaises(TimeoutError):
            rpc.run("compact", "", timeout=127)
        rpc.request.assert_called_once_with("compact", timeout=127)

    def test_only_abandoned_preflights_are_reclaimed(self):
        folder = self.state / "offline"
        folder.mkdir(parents=True)
        legacy = folder / ".launch-old"
        legacy.mkdir()
        with ExitStack() as stack:
            def stage():
                sid = str(uuid.uuid4())
                lock = folder / (sid + ".lock")
                lock.touch()
                path = Path(stack.enter_context(worker.provisional(folder, sid)))
                (path / "profile").mkdir()
                return sid, path

            active, busy = stage()
            pending, reserved = stage()
            (self.state / (pending + ".json")).write_text('{"status":"pending"}')
            adopted, stored = stage()
            (folder / adopted).mkdir()
            _, unknown = stage()
            (unknown / ".owner").unlink()
            (unknown / ".owner").touch()
            _, abandoned = stage()
            with worker.exclusive(folder / (active + ".lock")):
                worker.reclaim_launches(folder)
                self.assertFalse(abandoned.exists())
                self.assertTrue(all(p.is_dir() for p in (busy, reserved, stored, legacy, unknown)))
            # SIGKILL releases the lock without running the host's directory cleanup.
            worker.reclaim_launches(folder)
            self.assertFalse(busy.exists())
            self.assertTrue(all(p.is_dir() for p in (reserved, stored, legacy, unknown)))

    def test_kill_between_first_intent_and_rename_is_provably_unstarted(self):
        folder = self.state / "offline"
        folder.mkdir(parents=True)
        path = self.state / (self.sid + ".json")
        store = folder / self.sid
        record = dict(schema=worker.SCHEMA, session=self.sid, client="pi", folder=str(self.cwd), queueEligible=False,
                      status="pending", operation="prompt", attempts=1, thread=str(uuid.uuid4()), attemptId=str(uuid.uuid4()))
        with ExitStack() as stack:
            with worker.claimed(folder, self.sid):
                stage = Path(stack.enter_context(worker.provisional(folder, self.sid)))
                # Stop at the rename. A killed process never runs its own exception handler.
                continuity.persist(stage / ".intent", record)
                os.link(stage / ".intent", path)
            with self.assertRaises(Problem):
                worker.reconcile("opencode", self.sid, self.cwd, self.state, adapter.now)
            self.assertTrue(path.exists())
            worker.reclaim_launches(folder)
            self.assertTrue(stage.exists())
            with patch.object(worker, "exchange") as launch:
                outcome = worker.reconcile("pi", self.sid, self.cwd, self.state, adapter.now)
                launch.assert_not_called()
            self.assertEqual(outcome["status"], "unstarted")
            self.assertFalse(path.exists() or store.exists() or stage.exists())

    def test_a_copy_of_the_intent_is_not_proof_and_a_rename_failure_rolls_back(self):
        folder = self.state / "offline"
        folder.mkdir(parents=True)
        path = self.state / (self.sid + ".json")
        store = folder / self.sid
        record = dict(status="pending", operation="prompt", attempts=1)
        with worker.claimed(folder, self.sid) as guard, worker.provisional(folder, self.sid) as scratch:
            stage = Path(scratch)
            with patch.object(os, "rename", side_effect=OSError), self.assertRaises(OSError):
                worker.admit_first(stage, store, path, record)
            self.assertFalse(path.exists() or store.exists())
            continuity.persist(path, record)
            self.assertFalse(worker.undo_preflight(folder, self.sid, guard, record))
            self.assertTrue(path.exists() and stage.exists())

    def interrupt_first_move(self):
        folder = self.state / "offline"
        folder.mkdir(parents=True, exist_ok=True)
        path = self.state / (self.sid + ".json")
        store = folder / self.sid
        record = dict(schema=worker.SCHEMA, session=self.sid, folder=str(self.cwd), status="pending",
                      attempts=1, operation="prompt", attemptId=str(uuid.uuid4()), thread=str(uuid.uuid4()),
                      instructionsSha256=sha256(self.doc.read_bytes()), build=worker.build_of("opencode", None),
                      **worker.plan("opencode", worker.MODEL, "low"))

        def stop_after_move(directory):
            if directory == folder and store.is_dir():
                raise KeyboardInterrupt

        with (worker.claimed(folder, self.sid), worker.provisional(folder, self.sid) as scratch,
              patch.object(worker, "sync_directory", side_effect=stop_after_move), self.assertRaises(KeyboardInterrupt)):
            worker.admit_first(Path(scratch), store, path, record)
        self.assertTrue((store / ".intent").samefile(path))
        self.assertTrue((store / ".owner").samefile(folder / (self.sid + ".lock")))
        return path, store

    def test_moved_first_store_can_be_reconciled_without_starting_a_client(self):
        path, store = self.interrupt_first_move()
        with patch.object(worker, "exchange") as launch:
            with self.assertRaises(Problem):
                worker.reconcile("pi", self.sid, self.cwd, self.state, adapter.now)
            self.assertTrue(store.exists() and path.exists())
            result = worker.reconcile("opencode", self.sid, self.cwd, self.state, adapter.now)
            self.assertEqual(result["status"], "unstarted")
            self.assertFalse(store.exists() or path.exists())
            self.assertEqual(list(store.parent.glob(".launch-*")), [])
            launch.assert_not_called()

    def test_moved_store_needs_both_original_links(self):
        for marker in (".intent", ".owner"):
            for copied in (False, True):
                self.sid = str(uuid.uuid4())
                path, store = self.interrupt_first_move()
                target = store / marker
                data = target.read_bytes()
                target.unlink()
                if copied:
                    target.write_bytes(data)
                with self.assertRaises(Problem):
                    worker.reconcile("opencode", self.sid, self.cwd, self.state, adapter.now)
                self.assertTrue(store.is_dir() and path.is_file())

    def test_matching_launch_recovers_a_moved_store_before_trying_again(self):
        path, store = self.interrupt_first_move()
        command = ["run", "--client", "opencode", "--session", self.sid, "--cwd", str(self.cwd), *self.plan]
        with (patch.dict(os.environ, self.env, clear=True), redirect_stdout(StringIO()),
              patch.object(worker.shutil, "which", return_value="bwrap"),
              patch.object(worker, "exchange", side_effect=OSError) as launch):
            self.assertEqual(adapter.main([*command, "--sandbox", "workspace-write", "wrong mode"]), 1)
            launch.assert_not_called()
            self.assertTrue(store.exists() and path.exists())
            self.assertEqual(adapter.main([*command, "fresh"]), 1)
            launch.assert_called_once()
            self.assertTrue(launch.call_args.args[1]["fresh"])
            self.assertFalse(store.exists() or path.exists())

    def test_interrupted_undo_preserves_the_evidence_for_another_reconcile(self):
        path, store = self.interrupt_first_move()
        with patch.object(worker, "sync_directory", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            worker.reconcile("opencode", self.sid, self.cwd, self.state, adapter.now)
        self.assertFalse(store.exists())
        stage, = store.parent.glob(".launch-*")
        self.assertTrue((stage / ".intent").samefile(path))
        self.assertEqual(worker.reconcile("opencode", self.sid, self.cwd, self.state, adapter.now)["status"], "unstarted")
        self.assertFalse(stage.exists() or path.exists())

    def test_a_stale_preflight_cannot_release_a_store_after_marker_removal(self):
        path, store = self.interrupt_first_move()
        with worker.provisional(store.parent, self.sid) as other:
            os.link(path, Path(other) / ".intent")
            (store / ".intent").unlink()
            with self.assertRaises(Problem):
                worker.reconcile("opencode", self.sid, self.cwd, self.state, adapter.now)
            self.assertTrue(store.exists() and path.exists())

    def first_worker(self, client, store, request, control, completed, sends):
        """Replay the actual host bytes through the worker's permission check and client send path."""
        output = StringIO()
        provider = Mock()

        class Sent(Exception):
            pass

        def simulated(command, binding, env, *, skills):
            binding.identify(dict(id="sample"), dict(count=0))
            session = Pi(None, binding) if client == "pi" else OpenCode(1, "", binding)
            session.verify, session.denied_skills = Mock(), ()

            def transmit(route, body=None, **options):
                sends.append((route, options["message"] if client == "pi" else body["text"]))
                self.assertEqual(control.tell(), len(b"deliver\n"))
                self.assertEqual(binding.record["pending"]["attempt"], request["attemptId"])
                if completed:
                    # Simulate terminal evidence written inside the worker, then lose the final pipe write.
                    binding.finish(dict(count=1), continuity.Observation(reply="Finished"))
                    continuity.persist(binding.path.with_suffix(".settled"),
                                       dict(reservation=request["reservation"], checkpoint=sha256(binding.path.read_bytes())))
                raise Sent

            session.send = session.http = transmit
            return nullcontext(session)

        with (patch("os.umask"), patch.object(harness_trial, "TREE", self.cwd),
              patch.object(harness_trial, "LAB", store), patch.object(harness_trial, "PROFILE", store / "profile"),
              patch.object(harness_trial.policy, "check_mounts"), patch.object(harness_trial, "configure", return_value={}),
              patch.object(harness_trial, "executable", return_value=([], request["build"])),
              patch.object(harness_trial, "stop_on_eof"), patch.object(harness_trial, client + "_worker", simulated),
              patch.object(sys, "stdin", Mock(buffer=control)), redirect_stdout(output)):
            if control.getvalue():
                with self.assertRaises(Sent):
                    harness_trial.managed(client, provider, None, request)
            else:
                with self.assertRaisesRegex(Problem, "offline dispatch withheld"):
                    harness_trial.managed(client, provider, None, request)
        self.assertEqual(json.loads(output.getvalue()), dict(kind="prepared", reservation=request["reservation"]))

    def first_launch(self, client, stop):
        command = ["run", "--client", client, "--session", self.sid, "--cwd", str(self.cwd), *self.plan, "count shapes"]
        public = self.state / (self.sid + ".json")
        store = self.state / "offline" / self.sid
        intent, owner = store / ".intent", store / ".owner"
        private = store / "bindings" / public.name
        receipt = private.with_suffix(".settled")
        permissions, sends, moved = [], [], []

        def interrupt(directory):
            if directory == store.parent and store.exists():
                self.assertTrue(intent.samefile(public))
                self.assertTrue(owner.samefile(store.with_suffix(".lock")))
                moved.append(public.read_bytes())
                if stop == "moved":
                    raise KeyboardInterrupt
            if directory == store and stop == "before permission":
                raise KeyboardInterrupt

        def exchange(argv, request, timeout):
            # The prepared response is predictable. Play the two directions separately,
            # checking the worker's actual response against the one fed to the host.
            self.assertTrue(request["fresh"])
            with tempfile.TemporaryFile() as control, tempfile.TemporaryFile() as response:
                response.write(json.dumps(dict(kind="prepared", reservation=request["reservation"])).encode() + b"\n")
                response.seek(0)
                child = Mock(stdin=control, stdout=response)
                child.poll.return_value = child.wait.return_value = 0
                write = os.write

                def observe(fd, raw):
                    if fd == control.fileno() and raw == b"deliver\n":
                        permissions.append((intent.exists(), owner.exists(), public.is_file()))
                    return write(fd, raw)

                try:
                    with patch.object(os, "write", observe):
                        yield from worker.exchange_stream(child, request, 2)
                finally:
                    control.seek(0)
                    self.assertEqual(json.loads(control.readline()), request)
                    self.assertEqual(continuity.digest(json.loads(public.read_bytes())), request["reservation"])
                    self.first_worker(client, store, request, BytesIO(control.read()), stop == "completed", sends)

        def recover():
            return worker.reconcile(client, self.sid, self.cwd, self.state, adapter.now)

        with (patch.dict(os.environ, self.env, clear=True), patch.object(worker.shutil, "which", return_value="bwrap"),
              patch("os.fsync"), redirect_stdout(StringIO()), patch.object(worker, "exchange", side_effect=exchange) as launch):
            with patch.object(worker, "sync_directory", interrupt):
                self.assertEqual(adapter.main(command), 1)
            launch.assert_called_once()
            pending = public.read_bytes()
            self.assertEqual(moved, [pending])
            record = json.loads(pending)
            self.assertEqual((record["attempts"], record["status"], record["promptSha256"]),
                             (1, "pending", sha256(b"count shapes")))
            self.assertNotIn("previous", record)
            permitted = stop in ("sent", "completed")
            self.assertEqual(permissions, [(False, False, True)] if permitted else [])
            route = "prompt" if client == "pi" else "session/sample/prompt"
            self.assertEqual(sends, [(route, "count shapes")] if permitted else [])
            launch.side_effect = AssertionError("repeated first launch")
            if stop == "moved":
                self.assertTrue(intent.samefile(public) and owner.samefile(store.with_suffix(".lock")))
                with self.assertRaises(Problem):
                    worker.reconcile("opencode" if client == "pi" else "pi", self.sid, self.cwd, self.state, adapter.now)
                for marker, original in ((intent, public), (owner, store.with_suffix(".lock"))):
                    marker.unlink()
                    with self.assertRaises(Problem):
                        recover()
                    os.link(original, marker)
                self.assertEqual(public.read_bytes(), pending)
                self.assertEqual(recover(), dict(client=client, session=self.sid, status="unstarted",
                                                 operation="prompt", recovered=True))
                self.assertFalse(public.exists() or store.exists())
                launch.assert_called_once()
                # A caller may explicitly try again. Stop that retry before its preflight.
                launch.side_effect = OSError
                self.assertEqual(adapter.main(command), 1)
                self.assertEqual(launch.call_count, 2)
                self.assertTrue(launch.call_args.args[1]["fresh"])
                self.assertNotEqual(launch.call_args.args[1]["attemptId"], record["attemptId"])
                return

            self.assertFalse(intent.exists() or owner.exists())
            self.assertEqual(adapter.main(command), 1)
            self.assertEqual(public.read_bytes(), pending)
            saved = private.read_bytes()
            if stop != "completed":
                self.assertFalse(receipt.exists())
                self.assertEqual(json.loads(saved)["state"], "pending" if permitted else "ready")
                for _ in range(2):
                    with self.assertRaises(Problem):
                        recover()
                    self.assertEqual(adapter.main(command), 1)
                    self.assertEqual((public.read_bytes(), private.read_bytes()), (pending, saved))
                launch.assert_called_once()
                return

            exact = json.loads(receipt.read_bytes())
            self.assertEqual(exact, dict(reservation=continuity.digest(record), checkpoint=sha256(saved)))
            for wrong in (dict(reservation=sha256(b"another launch")), dict(checkpoint=sha256(b"earlier checkpoint"))):
                continuity.persist(receipt, dict(exact, **wrong))
                with self.assertRaises(Problem):
                    recover()
                self.assertEqual(public.read_bytes(), pending)
            for wrong in (dict(attempt=str(uuid.uuid4())), dict(promptSha256=sha256(b"another prompt"))):
                stale = json.loads(saved)
                stale["last"].update(wrong)
                continuity.persist(private, stale)
                continuity.persist(receipt, dict(exact, checkpoint=sha256(private.read_bytes())))
                with self.assertRaises(Problem):
                    recover()
                self.assertEqual(public.read_bytes(), pending)
            private.write_bytes(saved)
            continuity.persist(receipt, exact)
            result = recover()
            self.assertEqual((result["status"], result["recovered"], result["thread"]), ("ready", True, record["thread"]))
            settled, identity = public.read_bytes(), public.stat()
            self.assertEqual(json.loads(settled), dict(record, status="ready", phase="settled",
                             checkpoint=sha256(saved), updated=json.loads(settled)["updated"]))
            self.assertEqual(recover(), dict(result, recovered=False))
            self.assertTrue(os.path.samestat(identity, public.stat()))
            self.assertEqual(public.read_bytes(), settled)
            launch.assert_called_once()

    # guards: esc-ea78203e17474a798b19df49d3ccd18b
    def test_pi_first_launch_with_original_links(self):
        self.first_launch("pi", "moved")

    # guards: esc-ea78203e17474a798b19df49d3ccd18b
    def test_pi_first_launch_without_links_before_permission(self):
        self.first_launch("pi", "before permission")

    # guards: esc-ea78203e17474a798b19df49d3ccd18b
    def test_pi_first_launch_after_send_without_receipt(self):
        self.first_launch("pi", "sent")

    # guards: esc-ea78203e17474a798b19df49d3ccd18b
    def test_pi_first_launch_with_lost_acknowledgement(self):
        self.first_launch("pi", "completed")

    # guards: esc-ea78203e17474a798b19df49d3ccd18b
    def test_opencode_first_launch_with_original_links(self):
        self.first_launch("opencode", "moved")

    # guards: esc-ea78203e17474a798b19df49d3ccd18b
    def test_opencode_first_launch_without_links_before_permission(self):
        self.first_launch("opencode", "before permission")

    # guards: esc-ea78203e17474a798b19df49d3ccd18b
    def test_opencode_first_launch_after_send_without_receipt(self):
        self.first_launch("opencode", "sent")

    # guards: esc-ea78203e17474a798b19df49d3ccd18b
    def test_opencode_first_launch_with_lost_acknowledgement(self):
        self.first_launch("opencode", "completed")

    def test_the_model_requires_the_current_failure_before_continuing(self):
        model = object.__new__(WorkerProvider)
        model.server = Mock(skills={}, denied=(), client="pi", document="digest", calls=["first", "result"],
                            request_data=dict(commands=["fail", "ok"]), attempt="local")
        failed = dict(role="tool", content="digest\nInspection failed as requested")
        good = dict(role="tool", content="digest")
        def respond(*messages):
            return model.respond("result", dict(messages=messages, tools=[dict(function=dict(name="bash"))]))[1]
        for latest in (good, dict(failed, role="user"), dict(failed, content="Inspection failed as requested")):
            with self.assertRaisesRegex(Problem, "wrong fixture tool result"):
                respond(failed, latest)
        self.assertEqual(respond(failed), "tool_calls")
        model.server.calls.append("result")
        self.assertEqual(respond(failed, good), "stop")
        model.server.calls = ["first", "result"]
        model.server.request_data["commands"] = ["fail+ok"]
        second = dict(good, tool_call_id="call_local_0_2")
        first = dict(failed, tool_call_id="call_local_0_1")
        self.assertEqual(respond(second, first), "stop")
        with self.assertRaisesRegex(Problem, "unmatched"):
            respond(second, second)

    def test_the_fixture_answers_both_requests_of_one_pi_compaction(self):
        ask = lambda text: dict(messages=[dict(role="user", content=[dict(type="text", text=text)])])
        history = ask("<conversation>\n[User]: # Conversation\n</conversation>\n\nThe messages above are")
        turn = ask("# Conversation\n[Tool result]: digest\n\n# Instructions\nThe messages above are")
        model = object.__new__(WorkerProvider)

        def compact(client, *requests):
            model.server = Mock(skills={}, denied=(), client=client, document="digest", summary="done", calls=[])
            replies = []
            for request in requests:
                self.assertNotEqual(model.server.stage, "idle", "refused by do_POST")
                model.server.stage = "idle"
                model.server.calls.append("compact")
                replies.append(model.respond("compact", request)[0]["content"])
            return replies, model.server.stage

        self.assertEqual([len(compact("pi", *r)[0]) for r in ([turn], [history, turn])], [1, 2])
        self.assertIn("done", compact("pi", history, turn)[0][1])
        self.assertEqual([compact("pi", *r)[1] for r in ([turn], [history, turn])], ["idle", "idle"])
        self.assertEqual(compact("pi", history)[1], "compact")  # the turn itself is still missing
        for client, requests in (("pi", [history, history]), ("pi", [history, ask("# Conversation\nnothing")]), ("opencode", [history])):
            with self.assertRaises(Problem):
                compact(client, *requests)

    def test_a_launch_waits_while_a_neighbour_clears_its_abandoned_preflight(self):
        folder = self.state / "offline"
        folder.mkdir(parents=True)
        (folder / (self.sid + ".lock")).touch()
        clearing, remove = threading.Event(), shutil.rmtree

        def slow(path, *args, **kwargs):
            clearing.set()
            time.sleep(.15)
            remove(path, *args, **kwargs)

        command = ["run", "--client", "pi", "--session", self.sid, "--cwd", str(self.cwd), *self.plan, "hello"]
        out = StringIO()
        with (worker.provisional(folder, self.sid) as abandoned, patch.dict(os.environ, self.env, clear=True),
              patch.object(worker.shutil, "which", return_value="bwrap"), patch.object(worker.shutil, "rmtree", slow),
              patch.object(worker, "exchange", side_effect=OSError) as launch, redirect_stdout(out)):
            # Sessions killed together also start again together, and each clears the folders of all.
            neighbour = threading.Thread(target=worker.reclaim_launches, args=(folder,))
            neighbour.start()
            self.assertTrue(clearing.wait(5))
            adapter.main(command)
            neighbour.join()
            self.assertNotIn("already in use", out.getvalue())
            launch.assert_called_once()
            self.assertFalse(Path(abandoned).exists())
            # A session at work is still refused at once.
            with worker.exclusive(folder / (self.sid + ".lock")):
                adapter.main(command)
            self.assertIn("already in use", out.getvalue())
            launch.assert_called_once()

    def test_stop_during_shutdown_cannot_interrupt_the_receipt(self):
        confirmed = False
        with patch("signal.signal") as install, patch("threading.Thread"):
            stop_on_eof(lambda: confirmed)
        handler = install.call_args.args[1]
        with self.assertRaises(KeyboardInterrupt):
            handler(signal.SIGINT, None)
        confirmed = True
        handler(signal.SIGINT, None)

    # guards: esc-ea78203e17474a798b19df49d3ccd18b
    def test_host_reuses_only_the_exact_terminal_failure_receipt(self):
        args = ["run", "--client", "opencode", "--session", self.sid, "--cwd", str(self.cwd), *self.plan]
        attempts = []

        def exchange(argv, request, timeout):
            attempts.append(request["thread"])
            yield dict(kind="prepared", reservation=request["reservation"])
            if len(attempts) in (4, 5):
                raise KeyboardInterrupt  # before the worker saved an intent of its own
            stamp = sha256(request["prompt"].encode())
            folder = self.state / "offline" / self.sid / "bindings"
            path = folder / (self.sid + ".json")
            if len(attempts) == 6:
                begun = dict(json.loads(path.read_bytes()), state="pending", pending=dict(attempt=request["attemptId"]))
                continuity.persist(path, begun)
            yield dict(kind="submitted", operation="prompt", sha256=stamp)
            if len(attempts) == 6:
                raise KeyboardInterrupt  # the old receipt must never release the new intent
            phase = ("cancelled", "failed", "settled")[len(attempts)-1]
            last = dict(operation="prompt", attempt=request["attemptId"], promptSha256=stamp, phase=phase)
            continuity.persist(path, dict(session=self.sid, trace=self.sid, client="opencode", state="ready",
                                          native=dict(id="test"), checkpoint=dict(count=len(attempts)), last=last))
            continuity.persist(path.with_suffix(".settled"), dict(reservation=request["reservation"],
                                                                  checkpoint=sha256(path.read_bytes())))
            if phase in ("cancelled", "settled"):
                raise KeyboardInterrupt
            yield dict(kind="error", subtype="error_provider", reason="model error")

        with (patch.dict(os.environ, self.env, clear=True), patch.object(worker.shutil, "which", return_value="bwrap"),
              patch.object(worker, "exchange", exchange), redirect_stdout(StringIO())):
            for phase in ("cancelled", "failed", "settled"):
                self.assertEqual(adapter.main([*args, "same"]), 1)
                bound = adapter.binding(self.sid, self.cwd)
                self.assertEqual((bound["status"], bound["phase"]), ("ready", phase))
            # A request that never began leaves the previous turn in place, also when the host died.
            self.assertEqual(adapter.main([*args, "same"]), 1)
            self.assertEqual(adapter.binding(self.sid, self.cwd), bound)
            with patch.object(worker, "release_after_error"):
                self.assertEqual(adapter.main([*args, "same"]), 1)
            self.assertEqual(adapter.binding(self.sid, self.cwd)["status"], "pending")
            found = [worker.reconcile("opencode", self.sid, self.cwd, self.state, adapter.now) for _ in range(2)]
            self.assertEqual([(f["status"], f["recovered"]) for f in found], [("unstarted", True), ("ready", False)])
            self.assertEqual(adapter.binding(self.sid, self.cwd), bound)
            self.assertEqual(adapter.main([*args, "same"]), 1)
            self.assertEqual(adapter.binding(self.sid, self.cwd)["status"], "pending")
            with self.assertRaises(Problem):
                worker.reconcile("opencode", self.sid, self.cwd, self.state, adapter.now)
            self.assertEqual(adapter.main([*args, "same"]), 1)
        self.assertEqual(attempts, [attempts[0]] * 6)

    # guards: esc-ea78203e17474a798b19df49d3ccd18b
    def test_managed_withdraws_only_before_the_first_send(self):
        request = dict(policy=2, skills={}, sandbox="read-only", build={}, session=self.sid, operation="prompt",
                       thread=str(uuid.uuid4()), attemptId=str(uuid.uuid4()), timeout=5, reservation="reservation",
                       prompt="inspect", fresh=False, commands=["ok"], instructionsSha256=sha256(self.doc.read_bytes()))
        self.enterContext(patch("os.umask"))
        self.enterContext(patch("os.fsync"))
        self.enterContext(patch.object(harness_trial, "TREE", self.cwd))
        self.enterContext(patch.object(harness_trial.policy, "check_mounts"))
        self.enterContext(patch.object(harness_trial, "configure", return_value={}))
        self.enterContext(patch.object(harness_trial, "executable", return_value=([], {})))
        self.enterContext(patch.object(harness_trial, "stop_on_eof"))
        self.enterContext(redirect_stdout(StringIO()))
        path = self.cwd / "binding.json"
        save = continuity.persist

        def interrupt_write(file, record):
            save(file, record)
            if record["state"] == "pending" and not sent:
                raise KeyboardInterrupt  # after rename, before the in-memory state changes

        for client in ("pi", "opencode"):
            for sent in (False, True):
                record = dict(client=client, native=dict(id="test"), state="ready", checkpoint=dict(count=1))
                save(path, record)
                before = path.read_bytes()
                binding = continuity.Binding(path, record)
                session = Pi(None, binding) if client == "pi" else OpenCode(1, "", binding)
                session.verify, session.cancel, session.denied_skills = Mock(), Mock(), ()
                send = session.send = session.http = Mock(side_effect=KeyboardInterrupt)
                with (self.subTest(client=client, sent=sent),
                      patch.object(sys, "stdin", Mock(buffer=BytesIO(b"deliver\n"))),
                      patch.object(continuity, "persist", interrupt_write),
                      patch.object(harness_trial, "locked", return_value=nullcontext(binding)),
                      patch.object(harness_trial, client + "_worker", return_value=nullcontext(session)),
                      self.assertRaises(KeyboardInterrupt)):
                    harness_trial.managed(client, Mock(), None, request)
                self.assertEqual(send.call_count, int(sent))
                self.assertEqual(session.cancel.call_count, int(sent))
                if sent:
                    self.assertEqual(json.loads(path.read_bytes())["pending"]["attempt"], request["attemptId"])
                else:
                    self.assertEqual(path.read_bytes(), before)

    def test_reconcile_lost_completion_once_without_starting_a_client(self):
        def lost(argv, request, timeout):
            yield dict(kind="prepared", reservation=request["reservation"])
            pending = adapter.binding(self.sid, self.cwd)
            self.assertEqual(pending["status"], "pending")
            self.assertEqual(continuity.digest(pending), request["reservation"])
            store = self.state / "offline" / self.sid
            (store / "profile").mkdir(exist_ok=True)
            (store / "bindings").mkdir(exist_ok=True)
            path = store / "bindings" / (self.sid + ".json")
            last = dict(operation=request["operation"], attempt=request["attemptId"],
                        promptSha256=sha256(request["prompt"].encode()))
            private = dict(session=self.sid, trace=self.sid, client=client, state="ready", last=last,
                           native=dict(id="private"), checkpoint=dict(count=1))
            continuity.persist(path, private)
            continuity.persist(path.with_suffix(".settled"),
                               dict(reservation=request["reservation"], checkpoint=sha256(path.read_bytes())))
            yield dict(kind="submitted", operation=request["operation"], sha256=last["promptSha256"])

        for client in ("pi", "opencode"):
            self.sid = str(uuid.uuid4())
            args = ["--client", client, "--session", self.sid, "--cwd", str(self.cwd)]
            with (patch.dict(os.environ, self.env, clear=True), patch.object(worker.shutil, "which", return_value="bwrap"),
                  patch.object(worker, "exchange", side_effect=lost) as launch, redirect_stdout(StringIO())):
                for n, action in enumerate([["run", *args, *self.plan, "same"], ["compact", *args],
                                            ["run", *args, *self.plan, "same"]], 1):
                    self.assertEqual(adapter.main(action), 1)
                    self.assertEqual(adapter.main(action), 1)
                    pending = adapter.binding(self.sid, self.cwd)
                    self.assertEqual(pending["attempts"], n)
                    path = self.state / (self.sid + ".json")
                    for change in (dict(promptSha256="other"), dict(attemptId=str(uuid.uuid4())), dict(folder="other")):
                        continuity.persist(path, dict(pending, **change))
                        with self.assertRaises(Problem):
                            worker.reconcile(client, self.sid, self.cwd, self.state, adapter.now)
                        self.assertEqual(adapter.binding(self.sid, self.cwd)["status"], "pending")
                    continuity.persist(path, pending)
                    out = StringIO()
                    with redirect_stdout(out):
                        self.assertEqual(adapter.main(["reconcile", *args]), 0)
                    self.assertTrue(json.loads(out.getvalue())["recovered"])
                    self.assertNotIn("private", out.getvalue())
                    bound = adapter.binding(self.sid, self.cwd)
                    self.assertEqual((bound["status"], bound["thread"]), ("ready", pending["thread"]))
                    self.assertFalse(worker.reconcile(client, self.sid, self.cwd, self.state, adapter.now)["recovered"])
                    with patch.object(worker, "exchange", side_effect=OSError):
                        self.assertEqual(adapter.main(["run", *args, *self.plan, "fail"]), 1)
                        self.assertEqual(adapter.binding(self.sid, self.cwd), bound)
                    self.assertEqual(launch.call_count, n)

    def test_standins_require_a_new_turn_before_another_compaction(self):
        for user in (dict(type="user"), dict(type="message", message=dict(role="user"))):
            history = [user, dict(type="compaction"), dict(type="idle")]
            self.assertFalse(compactable(history))
            self.assertTrue(compactable([*history, user]))

    def test_preflight_reports_the_scrubbed_parent_environment(self):
        self.doc.unlink()
        with patch.object(adapter, "root_of", return_value=self.cwd):
            for probe in (adapter.instructions, adapter.instructions_agy):
                names = probe(self.cwd)["environment"]["removed"]
                for name in ("OPENCODE", "OPENCODE_*", "PI_SESSION_*", "ANTIGRAVITY_*"):
                    self.assertIn(name, names)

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
        self.call("run", client, *self.plan, "--sandbox", "danger-full-access", "denied", code=1)
        self.assertFalse((self.state / "offline" / self.sid).exists())
        # Exercise explicit registration through both native interfaces while keeping other skills absent.
        source = Path(".claude/skills/brief/SKILL.md")
        (self.cwd / source.parent).mkdir(parents=True)
        shutil.copyfile(ROOT / source, self.cwd / source)
        (self.cwd / ".agents/skills").mkdir(parents=True)
        (self.cwd / ".agents/skills/brief").symlink_to("../../.claude/skills/brief")
        selected = ["--skill", "brief"]
        self.plan += selected
        text = "Inspect the document.\nSecond line – π\n"
        first = list(map(json.loads, self.call("run", client, *self.plan, "-", text=text).splitlines()))
        self.assertEqual([r["type"] for r in first], ["system", "assistant", "user", "assistant", "result"])
        self.assertEqual(first[2]["message"]["content"][0]["tool_use_id"], first[1]["message"]["content"][0]["id"])
        self.assertEqual(first[0]["subtype"], "init")
        self.assertEqual(first[1]["message"]["content"][0]["type"], "tool_use")
        self.assertEqual(first[-1]["subtype"], "success")
        self.assertIsNone(first[-1]["turn_cost_usd"])
        self.assertEqual(first[-1]["usage"]["input_tokens"], 4003)
        self.assertEqual(first[-1]["usage"]["output_tokens"], 203)
        self.assertEqual(first[-1]["reported_cost_usd"], 0)
        self.assertEqual(first[-1]["unpriced_calls"], 2)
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
        first_cut = json.loads(self.call("transcript", client, "--cut", "1"))
        self.assertEqual(first_cut["phase"], "running")
        self.assertNotIn("Second line", str(first_cut))
        self.call("run", wrong, *self.plan, "wrong", code=1)
        self.call("run", client, *self.plan, "--sandbox", "workspace-write", "changed access", code=1)
        self.call("run", client, *self.plan[:-2], "missing skill", code=1)
        self.call("compact", wrong, code=1)
        self.call("run", client, *self.plan, "stale", FEATURE_LOOP_REQUIRE_RESUME="different", code=1)
        self.assertEqual(public, json.loads(self.call("binding")))
        if client == "opencode":
            extra = self.call("run", client, *self.plan, "--require-thread", "Retain this exchange.")
            self.assertEqual(json.loads(extra.splitlines()[-1])["thread_id"], handle)
        compact = list(map(json.loads, self.call("compact", client, *selected).splitlines()))
        self.assertEqual([r["subtype"] for r in compact], ["init", "compact_boundary", "success"])
        if client == "opencode":
            cut = json.loads(self.call("transcript", client))
            self.assertEqual((cut["historyRecords"], cut["contextRecords"]), (9, 5))
        # The stock clients can refuse a second compaction. It must not leave a pending attempt behind.
        bound = json.loads(self.call("binding"))
        self.assertIn("already compacted", self.call("compact", client, *selected, code=1))
        self.assertEqual(json.loads(self.call("binding")), bound)
        final = list(map(json.loads, self.call("run", client, *self.plan, "--require-thread", "again").splitlines()))
        self.assertTrue(all(row["thread_id"] == handle for row in first + compact + final))
        self.assertEqual(final[-1]["subtype"], "success")
        self.assertNotEqual(first[1]["message"]["content"][0]["id"], final[1]["message"]["content"][0]["id"])
        transcript = json.loads(self.call("transcript", client))
        expected_cuts = 7 if client == "opencode" else 5
        self.assertEqual((transcript["cuts"], transcript["compactions"], transcript["phase"]), (expected_cuts, 1, "settled"))
        if client == "opencode":
            self.assertEqual((transcript["historyRecords"], transcript["contextRecords"]), (13, 9))
        self.assertEqual(first_cut["id"], json.loads(self.call("transcript", client, "--cut", "1"))["id"])
        # Now something precedes the latest turn. The stock Pi then sums up in two requests.
        self.call("compact", client, *selected)
        transcript = json.loads(self.call("transcript", client))
        self.assertEqual((transcript["cuts"], transcript["compactions"], transcript["phase"]), (expected_cuts + 1, 2, "settled"))
        if client == "opencode":
            self.assertEqual((transcript["historyRecords"], transcript["contextRecords"]), (14, 5))
        before = json.loads(self.call("binding"))
        self.assertEqual(before["attempts"], 5 if client == "opencode" else 4)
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
