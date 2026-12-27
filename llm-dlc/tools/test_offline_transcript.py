"""Run the worker transports against synthetic memory-only replies, reopening the files between operations."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
import os
import sqlite3
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import uuid

from factory.base.problem import Problem
from factory.base.refs import WriterError
from factory.clients import agent_client, continuity, managed_worker, offline_transcript as transcript, offline_usage, pi_client
from factory.clients import harness_standin as scripted
from factory.clients.trial_transport import Pi, OpenCode
from factory.older.sync_commands import writer
from cache_files import sha256
from capture_store import CaptureStore, ProviderPrefix
import capture_store
import client_events
import metrics
import redactor
import pi_transcript
import opencode_transcript
import trace_cut


def lines(entries):
    return b"".join(json.dumps(entry).encode() + b"\n" for entry in entries)


def text(value):
    return dict(type="text", text=value)


class Conversation(unittest.TestCase):
    def setUp(self):
        # Test the bytes and reopen each checkpoint without waiting on real disk barriers.
        self.enterContext(patch("os.fsync", return_value=None))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cwd = Path(tmp.name).resolve()
        self.state = self.cwd / "state"
        self.trace = str(uuid.uuid4())
        self.store = self.state / "offline" / self.trace
        self.path = self.store / "bindings" / (self.trace + ".json")
        self.path.parent.mkdir(parents=True)
        self.host = self.state / (self.trace + ".json")
        self.file = self.store / "profile/sessions/pi.jsonl"
        self.file.parent.mkdir(parents=True)
        self.entries = []
        self.info = dict(id="ses_private", projectID="p", location=dict(directory="/lab/a"),
                         model=dict(providerID="fixture", id="local"), time=dict(created=1))
        self.header = dict(type="session", version=3, id="pi:private", cwd="/lab/a", timestamp="now")

    def initialize(self, client):
        self.client = client
        self.public = dict(schema=managed_worker.SCHEMA, client=client, session=self.trace, folder=str(self.cwd),
                           queueEligible=False, build={}, thread=str(uuid.uuid4()), instructionsSha256="doc",
                           policy=2, sandbox="read-only", skills={})
        build = continuity.digest([{}, self.public["thread"], "doc", 2, "read-only", {}])
        continuity.persist(self.path, dict(session=self.trace, trace=self.trace, client=client, state="creating",
            provider="fixture", model="local", cwd="/lab/a", profile="/lab/profile", build=build))

    def inspect(self, number=None):
        return transcript.describe(self.client, self.trace, self.cwd, self.state, number)

    def prepare_capture(self, client):
        self.initialize(client)
        self.enterContext(patch.dict(os.environ, ITL_ORIGINALS_OFF="", ITL_ORIGINALS_RESERVE="0",
                                     ITL_ORIGINALS_HOME=str(self.cwd / "archive")))
        self.archive = self.cwd / "archive/trace-cuts"
        self.redact = redactor.Redactor(([], "fixtureuser"), {}, (bytes(range(32)).hex(), [], []))

    def seal(self, number=None, **options):
        prefix = transcript.provider_prefix(self.client, self.trace, self.cwd, self.state, number)
        return CaptureStore(self.archive).capture(prefix.source, self.trace, prefix.stream, self.redact,
                                                  prefix=prefix, **options)

    def check_incremental(self, client):
        self.prepare_capture(client)
        copies = []
        for op, prompt, checkpoints in (("prompt", "first", (1, 2)), ("compact", "", (3,)),
                                        ("prompt", "again", (4, 5))):
            self.operation(op, prompt)
            for n in checkpoints:
                cut, state, plain = self.seal(n)
                self.assertEqual(cut["provider"]["checkpoint"], self.inspect(n)["id"])
                self.assertEqual((cut["lines"], cut["sourceEnd"]), (len(plain.splitlines()), self.inspect(n)["bytes"]))
                self.assertEqual(cut["lines"], [2, 4, 5, 7, 9][n - 1])
                self.assertEqual(state["pendingSourceBytes"], 0)
                if copies:
                    last, _, before = copies[-1]
                    self.assertTrue(plain.startswith(before))
                    self.assertEqual(state["segmentsReused"], last["lines"])
                    self.assertEqual(cut["segments"][:last["lines"]], last["segments"])
                copies.append((cut, state, plain))
        latest, work, data = copies[-1]
        self.assertEqual(self.seal(1)[1]["cutId"], copies[0][1]["cutId"])
        same, warm, again = self.seal()
        self.assertEqual((same, again), (latest, data))
        self.assertEqual((warm["recordsNormalized"], warm["recordsRedacted"]), (0, 0))
        fresh, audit, plain = self.seal(full=True)
        self.assertEqual((fresh, audit["cutId"], plain), (latest, work["cutId"], data))
        self.assertEqual(sum(json.loads(line).get("subtype") == "compact_boundary" for line in data.splitlines()), 1)
        self.assertNotIn(b"omit-", data)
        # Restore immutable prefixes even with no native source or running process.
        transcript.source(self.store, json.loads(self.path.read_bytes())).unlink()
        for cut, state, plain in copies:
            restored = CaptureStore(self.archive).restore(self.trace, cut["sha256"], state["cutId"])
            self.assertEqual(restored, (cut, plain))

    def test_opencode_incremental_capture_and_restore(self):
        self.check_incremental("opencode")

    def test_pi_incremental_capture_and_restore(self):
        self.check_incremental("pi")

    def test_a_running_tool_can_be_captured_before_its_result(self):
        self.prepare_capture("pi")
        early = []
        self.on_running = lambda: early.append(self.writer_command("--client", "pi"))
        self.operation("prompt", "capture the running boundary")
        first, = early
        self.assertEqual((first["lines"], first["provider"]["number"]), (2, 1))
        self.assertEqual(first["provider"]["checkpoint"], self.inspect(1)["id"])
        settled = self.writer_command("--client", "pi")
        self.assertEqual((settled["segmentsReused"], settled["lines"]), (2, 4))
        self.assertEqual(self.writer_command("--client", "pi", "--cut", "1")["cutId"], first["cutId"])

    def redaction_case(self, client):
        self.prepare_capture(client)
        # Each value is new for this test, including the one in private reasoning.
        labels = ["prompt", "command", "tool-output", "reply", "summary"]
        if client == "pi":
            labels.append("diagnostic")  # OpenCode's checks refuse a step that has an error
        examples = {label: label + " " + "sk" + "-" + uuid.uuid4().hex for label in labels}
        hidden = "not-for-capture-" + uuid.uuid4().hex
        self.examples = examples
        self.hidden = hidden
        self.operation("prompt", examples["prompt"])
        self.operation("compact")
        cut, state, plain = self.seal()
        self.assertEqual(cut["lines"], 5)
        self.assertEqual(state["recordsRedacted"], 5)
        self.assertFalse(hidden.encode() in plain)
        self.assertTrue(all((label + " ").encode() in plain for label in labels))
        self.assertFalse(any(value.encode() in plain for value in examples.values()))
        rows = [json.loads(line) for line in plain.splitlines()]
        self.assertTrue(rows[2]["message"]["content"][0]["content"].startswith("tool-output "))
        if client == "pi":
            self.assertTrue(rows[3]["error"].startswith("diagnostic "))
        self.assertTrue(rows[4]["summary"].startswith("summary "))
        for path in self.archive.rglob("*"):
            if path.is_file():
                data = path.read_bytes()
                self.assertFalse(any(value.split()[1].encode() in data for value in examples.values()))
                self.assertFalse(hidden.encode() in data)

    def test_opencode_private_capture_redacts_every_text_field(self):
        self.redaction_case("opencode")

    def test_pi_private_capture_redacts_every_text_field(self):
        self.redaction_case("pi")

    def test_a_failed_opencode_step_keeps_its_redacted_message_without_the_response(self):
        self.prepare_capture("opencode")
        secret, body = "sk" + "-" + uuid.uuid4().hex, "not-for-capture-" + uuid.uuid4().hex
        # The pinned release's own form (packages/schema/src/session-message.ts and session-error.ts).
        error = dict(type="provider.unknown", message="failed with " + secret, status=500, response=dict(body=body))
        step = dict(type="assistant", id="msg_1", agent="build", content=[], finish="error", error=error,
                    model=dict(providerID="fixture", id="local"), time=dict(created=5, completed=6))
        raw = lines(opencode_transcript.project([step], self.trace))
        file = self.cwd / "failed.jsonl"
        file.write_bytes(raw)
        prefix = ProviderPrefix(file, self.trace, "failed", "opencode", len(raw), sha256(raw), "0" * 64, 1, "0" * 64,
                                lambda rows, cursor: opencode_transcript.capture_rows(rows, self.trace, cursor), lambda: None)
        _, _, plain = CaptureStore(self.archive).capture(file, self.trace, "failed", self.redact, prefix=prefix)
        self.assertTrue(json.loads(plain)["error"].startswith("failed with "))
        self.assertFalse(secret.encode() in plain or body.encode() in raw)

    def test_pi_converts_only_new_entries_including_an_edit_on_a_side_branch(self):
        self.prepare_capture("pi")
        secret = "sk" + "-" + uuid.uuid4().hex
        opaque = "private-" + uuid.uuid4().hex
        record = dict(trace=self.trace, native=dict(id=self.header["id"]), cwd="/lab/a")
        def seal(entries, full=False):
            data = lines([self.header, *entries])
            self.file.write_bytes(data)
            prefix = ProviderPrefix(self.file, self.trace, "branch", "pi", len(data), sha256(data), sha256(data),
                                    len(entries), "0" * 64, lambda rows, cursor:
                                    pi_transcript.capture_rows(rows, record, entries[-1]["id"], cursor), lambda: None)
            return CaptureStore(self.archive).capture(self.file, self.trace, "branch", self.redact, prefix=prefix, full=full)

        entries = [dict(type="message", id=opaque, parentId=None, message=dict(role="user", content="original")),
                   dict(type="message", id="a", parentId=opaque, message=dict(role="assistant", content=[text("answer")]))]
        first, _, original = seal(entries)
        entries.extend([
            dict(type="message", id="sys", parentId=opaque, message=dict(role="system", content="omit-prompt")),
            dict(type="branch_summary", id="b", parentId="sys", fromId="a", summary="earlier " + secret),
            dict(type="context_edit", id="e", parentId="b", targetId=opaque,
                 replacement=dict(content=[text("replacement " + secret)])),
            dict(type="message", id="tail", parentId="e", message=dict(role="user", content="later"))])
        with patch.object(pi_transcript, "convert", wraps=pi_transcript.convert) as convert:
            latest, work, data = seal(entries)
        self.assertNotIn("a", [c.args[0]["id"] for c in convert.call_args_list])
        self.assertTrue(data.startswith(original))
        self.assertEqual((work["recordsNormalized"], work["segmentsReused"]), (4, 2))
        self.assertEqual(latest["segments"][:2], first["segments"])
        self.assertFalse(any(value in data.decode() or value in json.dumps(work)
                             for value in (secret, opaque, "omit-prompt")))
        rows = [json.loads(line) for line in data.splitlines()]
        self.assertEqual(len(rows), 5)
        self.assertTrue(rows[2]["summary"].startswith("earlier "))
        self.assertEqual(rows[3]["subtype"], "context_edit")
        self.assertTrue(rows[3]["replacement"].startswith("replacement "))
        self.assertEqual(rows[3]["targetUuid"], rows[0]["uuid"])
        self.assertEqual(rows[4]["parentUuid"], rows[2]["uuid"])
        cold, _, fresh = seal(entries, full=True)
        self.assertEqual((latest, data), (cold, fresh))

    def writer_command(self, *args, code=0):
        out, err = StringIO(), StringIO()
        services, authority = Mock(), Mock(root=self.cwd)
        services.repo.REPO = self.cwd
        services.state.Redactor.return_value = self.redact
        services.state.full_audit.return_value = False
        authority.ref.return_value = "7" * 40
        with (patch.object(writer, "Authority", return_value=authority),
              patch.dict(os.environ, AGENT_CLIENT_STATE=str(self.state)),
              redirect_stdout(out), redirect_stderr(err)):
            actual = writer.run(services, ["capture", self.trace, *args])
        self.assertEqual(actual, code)
        services.traces.transcript_of.assert_not_called()
        services.traces.transcripts_of.assert_not_called()
        services.traces.seal_transcripts.assert_not_called()
        if code:
            self.assertFalse(out.getvalue())
            return err.getvalue()
        if "--verify" in args:
            services.state.Redactor.assert_not_called()
        else:
            services.state.Redactor.assert_called_once_with(at=authority.ref.return_value)
        self.assertFalse(err.getvalue())
        result = json.loads(out.getvalue())
        self.assertEqual(result["session"], self.trace)
        receipt, = result["cuts"]
        self.assertIs(receipt["verified"], True)
        return receipt

    def test_explicit_writer_capture_and_readback_without_registration_or_source(self):
        self.prepare_capture("opencode")
        secret = "sk" + "-" + uuid.uuid4().hex
        self.operation("prompt", "test request " + secret)
        args = ["--client", self.client]
        with patch.object(capture_store, "register_activity") as register:
            opening = self.writer_command(*args, "--cut", "1")
            end = self.writer_command(*args)
            self.assertEqual((opening["lines"], end["lines"], end["segmentsReused"]), (2, 4, 2))
            self.assertEqual(end["provider"]["checkpoint"], self.inspect()["id"])
            self.assertFalse(secret in json.dumps([opening, end]))
            register.assert_not_called()
        self.path.unlink()
        self.host.unlink()
        self.path.with_suffix(".opencode.jsonl").unlink()
        check = ["--verify", opening["cutId"], opening["sha256"]]
        restored = self.writer_command(*args, *check)
        self.assertTrue(all(opening[k] == v for k, v in restored.items()))
        self.writer_command("--client", "pi", *check, code=1)
        self.writer_command(*args, "--verify", end["cutId"], opening["sha256"], code=1)
        self.writer_command(*args, "--pending", code=1)
        self.writer_command("--cut", "1", code=1)

    def test_a_torn_pi_tail_or_interrupted_seal_cannot_duplicate_a_record(self):
        self.prepare_capture("pi")
        self.operation("prompt", "first")
        args = ["--client", "pi"]
        before = self.writer_command(*args)
        self.operation("compact")
        complete = self.file.read_bytes()
        self.file.write_bytes(complete[:-2])
        self.writer_command(*args, code=1)
        self.assertEqual(self.writer_command(*args, "--cut", "2")["cutId"], before["cutId"])
        self.file.write_bytes(complete + b'{"text":"\xe2')
        save = capture_store.save
        def interrupted(path, *values, **options):
            if path.name == "state.json":
                raise InterruptedError("synthetic interruption")
            return save(path, *values, **options)
        with patch.object(capture_store, "save", side_effect=interrupted):
            self.writer_command(*args, code=1)
        recovered = self.writer_command(*args)
        self.assertEqual((recovered["lines"], recovered["segmentsReused"]), (5, 4))
        self.assertEqual(recovered["sourceEnd"], len(complete))
        self.assertEqual(self.writer_command(*args)["cutId"], recovered["cutId"])
        self.assertEqual(self.seal(full=True)[1]["cutId"], recovered["cutId"])
        self.file.write_bytes(complete)
        self.operation("prompt", "resume")
        self.assertEqual(self.writer_command(*args)["lines"], 9)

    def test_missing_or_mutated_source_and_gaps_never_fall_back_to_a_different_reader(self):
        self.prepare_capture("pi")
        self.operation("prompt", "first")
        args = ["--client", "pi"]
        self.writer_command("--client", "opencode", code=1)
        self.writer_command(*args, "--cut", "0", code=1)
        internal = json.loads(self.path.read_bytes())
        continuity.persist(self.path, dict(internal, transcriptGap=True))
        continuity.persist(self.host, dict(self.public, checkpoint=sha256(self.path.read_bytes())))
        self.assertIn("(offline transcript has a gap)", self.writer_command(*args, code=1))
        early = self.writer_command(*args, "--cut", "1")
        self.assertEqual(early["lines"], 2)
        self.file.write_bytes(self.file.read_bytes().replace(b"first", b"other"))
        self.writer_command(*args, "--cut", "1", code=1)
        # Even a parser diagnostic containing sensitive data must stay off stderr.
        synthetic = "sk" + "-" + uuid.uuid4().hex
        with patch.object(transcript, "provider_prefix", side_effect=ValueError(synthetic)):
            self.assertFalse(synthetic in self.writer_command(*args, code=1))

    examples = {}
    hidden = "omit-reasoning"
    fault = None
    twice = False
    first_fails = False
    siblings = False
    endings = dict(shell=dict(status="completed", exit=17), signal=dict(status="completed", signal="SIGKILL"),
                   lost=dict(status="completed", killed=True), background=dict(status="running", shellID="sh_fixture"))

    def operation(self, operation, prompt="", *, attempt=None):
        # Each invocation starts with just the persisted binding, not the previous transport object.
        binding = continuity.Binding(self.path, json.loads(self.path.read_bytes()))
        recorder = transcript.Recorder(binding)
        attempt = attempt or str(uuid.uuid4())
        self.public.update(status="pending", operation=operation, attemptId=attempt, promptSha256=sha256(prompt.encode()))
        continuity.persist(self.host, self.public)

        def started(cut, observation):
            self.assertEqual(self.inspect()["phase"], "running")
            self.assertEqual(observation.command, self.examples.get("command", "inspect"))
            if self.siblings:
                self.started.append(observation.call)
                return
            at = json.loads(self.path.read_bytes())
            _, view = transcript.replay(self.store, at)
            self.assertEqual(view.history[-1]["message"]["content"][0]["type"], "tool_use")
            if getattr(self, "on_running", None):
                self.on_running()
            if self.fault == "late-stop":
                # The answer is durable by the time the client processes the stop.
                def drain():
                    if self.client == "pi":
                        while True:
                            event = session.read(0)
                            session.events.append(event)
                            if event["type"] == "agent_settled":
                                break
                session.stop = drain
                session.cancel(recorder)
                raise KeyboardInterrupt

        if self.client == "opencode":
            session = self.open_code(binding)
        else:
            session = self.pi(binding)
        with (patch.object(pi_client, "read_session", side_effect=lambda native: self.file.read_bytes()),
              patch("factory.clients.trial_transport.time.sleep")):
            try:
                observed = session.run(operation, prompt, on_tool=started, authorize=lambda: attempt, transcript=recorder)
            except (continuity.ClientFailure, KeyboardInterrupt) as exc:
                if binding.record["state"] == "ready":
                    receipt = dict(reservation=continuity.digest(self.public), checkpoint=sha256(self.path.read_bytes()))
                    continuity.persist(self.path.with_suffix(".settled"), receipt)
                    managed_worker.release_after_error(self.store, self.host, self.public, lambda: "now",
                                                       stopped=isinstance(exc, KeyboardInterrupt))
                    self.public = json.loads(self.host.read_bytes())
                raise
        self.assertFalse(recorder.gap)
        self.assertEqual(observed.compacted, operation == "compact")
        self.public.update(status="ready", checkpoint=sha256(self.path.read_bytes()))
        continuity.persist(self.host, self.public)
        report = self.inspect()
        self.assertEqual(report["phase"], "settled")
        self.assertEqual([dict(status=r.status, exit_code=r.exit_code) for r in observed.results],
                         report["tool_results"])

    def open_code(self, binding):
        session = OpenCode(1, "", binding)
        def http(path, body=None, **options):
            if body is None or path == "session":
                return self.info
            mid = body["id"]
            self.info["time"]["busy"] = len(self.entries) + 2
            if path.endswith("/compact"):
                self.entries.append(dict(id=mid, type="compaction", summary=self.examples.get("summary", "remember this"), status="completed",
                                         reason="manual", credentialID="omit-profile", model=self.info["model"],
                                         **self.counts(3)))
            else:
                self.entries.append(dict(id=mid, type="user", text=body["text"], time=dict(created=2)))
                tool = dict(type="tool", id="call-" + mid, name="shell",
                            state=dict(status="running", input=dict(command=self.examples.get("command", "inspect"))))
                self.entries.append(dict(id=mid+"a", type="assistant", agent="build", model=self.info["model"], time=dict(created=3),
                                         content=[dict(type="reasoning", text=self.hidden), tool]))
            return dict(id=mid, sessionID=self.info["id"])

        def snapshot(native, **options):
            if binding.record.get("pending"):
                last = self.entries[-1]
                if self.fault == "no-step":
                    self.entries.pop()
                    last = self.entries[-1]
                elif self.fault == "early":
                    last.update(content=[text("partial")], finish="error", **self.counts(1))
                elif last["type"] == "assistant":
                    tool = last["content"][-1]
                    if not getattr(session, "shown", False):
                        session.shown = True
                        if self.siblings:
                            last["content"].append(dict(tool, id=tool["id"]+"_b", state=dict(status="streaming")))
                        return dict(messages=deepcopy(self.entries), inbox=[], info=self.info)
                    if self.siblings and not getattr(session, "second", False):
                        session.second = True
                        a = last["content"][1]
                        tool["state"] = deepcopy(a["state"])
                        a["state"].update(status="completed", metadata=dict(status="completed", exit=17),
                                          content=[text(self.examples["tool-output"])])
                        last["content"].append(dict(a, id=a["id"]+"_c", state=dict(status="streaming")))
                        return dict(messages=deepcopy(self.entries), inbox=[], info=self.info)
                    if self.siblings and not getattr(session, "third", False):
                        session.third = True
                        tool["state"] = deepcopy(last["content"][2]["state"])
                        return dict(messages=deepcopy(self.entries), inbox=[], info=self.info)
                    if self.siblings:
                        last["content"][2]["state"].update(status="error", metadata=dict(interrupted=True),
                                                           error=dict(message=self.examples["diagnostic"]))
                    if self.twice and not getattr(session, "second", False):
                        session.second = True
                        next_step = deepcopy(last)
                        next_step["id"] += "_next"
                        next_step["content"][-1]["id"] += "_next"
                        tool["state"].update(status="completed", content=[text("first result")],
                                             metadata=dict(status="completed", exit=17 if self.first_fails else 0))
                        last.update(time=dict(created=3, completed=4), finish="tool-calls", **self.counts(4))
                        self.entries.append(next_step)
                        return dict(messages=deepcopy(self.entries), inbox=[], info=self.info)
                    tool["state"].update(status="completed", content=[text(self.examples.get("tool-output", "output"))],
                                         metadata=self.endings.get(self.fault, dict(status="completed", exit=0)))
                    last.update(time=dict(created=3, completed=4), finish="tool-calls", **self.counts(1))
                    self.entries.append(dict(type="assistant", id=last["id"]+"b", model=self.info["model"],
                                             finish="stop", time=dict(created=5, completed=6),
                                             content=[text(self.examples.get("reply", "reply"))], **self.counts(2)))
                end = len(self.entries) + 2
                outcome = "interrupted" if self.fault == "late-compact" else "succeeded"
                if self.fault == "length":
                    self.entries[-1].update(finish="length")
                if self.fault in ("early", "late", "abort", "foreign"):
                    outcome = "interrupted" if self.fault == "abort" else "failed"
                    self.entries[-1].update(finish="error", error=dict(message=self.examples["diagnostic"],
                                                                        status=self.examples.get("status", 429)))
                    if self.fault == "foreign":
                        self.entries[-1]["model"] = dict(providerID="fixture", id="other")
                self.entries.append(dict(type="idle", id=last["id"]+"i", outcome=outcome, time=dict(created=end)))
                self.info["time"]["idle"] = end
                self.info["outcome"] = outcome
            return dict(messages=deepcopy(self.entries), inbox=[], info=self.info)

        session.http, session.snapshot = http, snapshot
        return session

    def pi(self, binding):
        session = Pi(None, binding)
        pending = []
        def add(kind, **fields):
            parent = self.entries[-1]["id"] if self.entries else None
            e = dict(type=kind, id="pi"+str(len(self.entries)), parentId=parent, timestamp=1000*len(self.entries), **fields)
            self.entries.append(e)
            with self.file.open("ab") as out:
                out.write(lines([e] if parent else [self.header, e]))

        def request(command, **kwargs):
            if command == "get_state":
                return dict(sessionId=self.header["id"], sessionFile="/lab/profile/sessions/pi.jsonl", isStreaming=False,
                            pendingMessageCount=0, isCompacting=False, thinkingLevel="off", model=dict(provider="fixture", id="local"))
            if command == "compact":
                if self.fault == "refused":
                    raise continuity.ClientFailure("error_provider", "compaction refused")
                add("compaction", firstKeptEntryId=self.entries[-1]["id"], summary=self.examples.get("summary", "remember this"),
                    systemMessage=dict(role="system", content="omit-instructions"), **self.counts(3))
                return {}
            self.assertEqual(command, "get_entries")
            if self.siblings and pending and pending[0]["type"] == "tool_execution_start":
                # Both sibling starts arrive inside the RPC for the first snapshot.
                while pending[0]["type"] == "tool_execution_start":
                    session.events.append(pending.pop(0))
            return dict(entries=deepcopy(self.entries), leafId=self.entries[-1]["id"] if self.entries else None)

        def send(command, message):
            self.assertEqual(command, "prompt")
            if not self.entries:
                add("message", message=dict(role="system", content="omit-instructions"))
            add("message", message=dict(role="user", content=[text(message)]))
            call = dict(type="toolCall", name="bash", id="private"+str(len(self.entries)),
                        arguments=dict(command=self.examples.get("command", "inspect")))
            base = dict(role="assistant", provider="fixture", model="local")
            if self.fault != "early":
                calls = [call]
                if self.siblings:
                    calls.extend(dict(call, id=call["id"]+suffix) for suffix in ("_b", "_c"))
                add("message", message=dict(base, stopReason="toolUse", content=[*calls, dict(type="thinking", thinking=self.hidden)],
                                            **self.counts(1)))
            final = dict(base, stopReason="stop", content=[text(self.examples.get("reply", "reply"))],
                         errorMessage=self.examples.get("diagnostic"), **self.counts(2))
            pending.extend([dict(type="response", id="r", command="prompt", success=True, data=dict(disposition="started")),
                            dict(type="tool_execution_start", toolName="bash", args=call["arguments"], toolCallId=call["id"]),
                            dict(type="message_end", message=final), dict(type="agent_settled", aborted=self.fault == "abort")])
            if self.fault == "early":
                pending.pop(1)
                final.update(content=[text("partial")], **self.counts(1))
            if self.twice:
                pending.insert(2, dict(pending[1], toolCallId=call["id"] + "_next"))
            if self.siblings:
                pending[2:2] = [dict(pending[1], toolCallId=c["id"]) for c in calls[1:]] + [
                    dict(type="tool_execution_end", toolCallId=c["id"], isError=c != calls[2]) for c in reversed(calls)]
            if self.fault in ("early", "late", "shell_then_error", "abort", "foreign"):
                final.update(stopReason="aborted" if self.fault == "abort" else "error")
                if "status" in self.examples:
                    final["status"] = self.examples["status"]
                if self.fault == "foreign":
                    final["model"] = "other"
            if self.fault == "length":
                final.update(stopReason="length")
            return "r"

        def read(deadline):
            event = pending.pop(0)
            if event["type"] == "tool_execution_start" and event["toolCallId"].endswith("_next"):
                previous = self.entries[-1]["message"]
                add("message", message=dict(role="toolResult", toolCallId=previous["content"][0]["id"],
                                            content=[text("first result")], isError=self.first_fails))
                step = deepcopy(previous)
                step["content"][0]["id"] = event["toolCallId"]
                step.update(**self.counts(4))
                add("message", message=step)
            if event["type"] == "message_end":
                if self.siblings:
                    calls = self.entries[-1]["message"]["content"]
                    for call, result, failed in zip(calls, [self.examples["tool-output"], "Command aborted", "OK"],
                                                    [True, True, False]):
                        add("message", message=dict(role="toolResult", toolCallId=call["id"],
                                                    content=[text(result)], isError=failed))
                elif self.fault != "early":
                    add("message", message=dict(role="toolResult", toolCallId=self.entries[-1]["message"]["content"][0]["id"],
                                                content=[text(self.examples.get("tool-output", "output"))],
                                                isError=self.fault in ("shell", "shell_then_error")))
                add("message", message=event["message"])
            return event
        session.request, session.send, session.read = request, send, read
        return session

    def grouped_commands(self, client):
        self.prepare_capture(client)
        self.started = []
        self.siblings = True
        marker = "sk" + "-" + uuid.uuid4().hex
        self.examples = {"tool-output": "failed " + marker, "diagnostic": "cancelled " + marker}
        self.operation("prompt", "one step")
        self.assertEqual(len(set(self.started)), 3)
        self.assertEqual(len(self.started), 3)
        report = self.inspect()
        self.assertEqual((report["turn"]["total_tokens"], report["turn"]["steps"]), (57, 2))
        statuses = ["failed", "cancelled", "completed"]
        self.assertEqual([r["status"] for r in report["tool_results"]], statuses)
        self.assertEqual(report["cuts"], 4 if client == "opencode" else 2)
        prev = b""
        for number in range(1, report["cuts"]+1):
            current = self.seal(number)[2]
            self.assertTrue(current.startswith(prev))
            self.assertNotIn(marker.encode(), current)
            prev = current
        self.assertEqual(prev, self.seal(full=True)[2])
        if client == "opencode":
            self.assertEqual(self.inspect(2)["tool_results"], [dict(status="failed", exit_code=17)])
        rows = list(map(json.loads, prev.splitlines()))
        self.assertEqual(offline_usage.summarize(rows, offline_usage.prices())["steps"], 2)
        self.assertEqual(len(metrics.read_transcript(rows, None, str)["calls"]), 2)
        args = client, self.trace, self.cwd, self.state
        saved = transcript.event_stream(*args)
        self.assertFalse(marker in saved)
        events = list(map(json.loads, saved.splitlines()))
        self.assertEqual([e["call"] for e in events if e["type"] == "tool_start"], [1, 2, 3])
        self.assertEqual({e["call"]: e["status"] for e in events if e["type"] == "tool_end"},
                         dict(enumerate(statuses, 1)))
        self.siblings = False
        self.operation("compact")
        self.operation("prompt", "resume")
        self.assertEqual(transcript.event_stream(*args, report["cuts"]), saved)
        self.assertEqual(self.inspect()["totals"]["total_tokens"], 9*19)

    def test_interrupted_opencode_siblings_keep_the_finished_and_cancelled_results(self):
        self.initialize("opencode")
        self.siblings, self.started, self.fault = True, [], "abort"
        self.examples = {"tool-output": "failure", "diagnostic": "stopped"}
        with self.assertRaises(continuity.ClientFailure):
            self.operation("prompt", "abort")
        self.assertEqual(self.inspect()["phase"], "cancelled")
        self.assertEqual([t["status"] for t in self.inspect()["tool_results"]], ["failed", "cancelled", "completed"])
        self.assertEqual(json.loads(self.path.read_bytes())["state"], "ready")
        self.fault, self.siblings = None, False
        self.operation("prompt", "after the stop")

    def test_opencode_extends_a_message_without_rewriting_earlier_tools(self):
        self.grouped_commands("opencode")

    def test_pi_reads_sibling_starts_during_get_entries_and_reversed_ends(self):
        self.grouped_commands("pi")

    def two_commands(self, client):
        self.prepare_capture(client)
        self.twice = True
        self.operation("prompt", "two checks")
        self.assertEqual(self.inspect()["cuts"], 3)
        self.assertEqual(self.inspect()["turn"]["total_tokens"], 7 * 19)
        self.fault = "shell"
        secret = "sk" + "-" + uuid.uuid4().hex
        self.examples = {"tool-output": "second result " + secret, "reply": "after the failure"}
        self.operation("prompt", "second one fails")
        report = self.inspect()
        self.assertEqual((report["phase"], report["cuts"]), ("settled", 6))
        self.assertEqual(report["totals"]["total_tokens"], 14 * 19)
        self.assertEqual([t["status"] for t in report["tool_results"]], ["completed", "failed"])
        if client == "opencode":
            self.assertEqual([t["exit_code"] for t in report["tool_results"]], [0, 17])
        self.assertEqual([len(self.inspect(i)["tool_results"]) for i in range(1, 7)], [0, 1, 2, 0, 1, 2])
        before = self.seal(4)[2]
        middle = self.seal(5)[2]
        complete = self.seal(6)[2]
        self.assertTrue(middle.startswith(before) and complete.startswith(middle))
        self.assertEqual(complete, self.seal(full=True)[2])
        self.assertIn(b"first result", middle[len(before):])
        self.assertIn(b"second result", complete[len(middle):])
        self.assertIn(b"after the failure", complete[len(middle):])
        self.assertFalse(secret.encode() in complete)
        rows = list(map(json.loads, complete[len(middle):].splitlines()))
        self.assertTrue(rows[0]["message"]["content"][0]["is_error"])
        saved = transcript.event_stream(client, self.trace, self.cwd, self.state)
        self.assertFalse(secret in saved)
        self.assertEqual([e["status"] for e in map(json.loads, saved.splitlines()) if e["type"] == "tool_end"],
                         ["completed", "completed", "completed", "failed"])
        self.assertEqual(json.loads(saved.splitlines()[-1])["phase"], "settled")
        self.first_fails = True
        for fault, last in [(None, "completed"), ("shell", "failed")]:
            self.fault = fault
            self.operation("prompt", "continue after a failure")
            self.assertEqual([t["status"] for t in self.inspect()["tool_results"]], ["failed", last])
        self.assertEqual(self.inspect(6), dict(report, cuts=12))

    def command_failure(self, client, fault):
        self.prepare_capture(client)
        self.fault = fault
        self.operation("prompt", "inspect")
        checkpoint = self.inspect()
        code = 17 if (client, fault) == ("opencode", "shell") else None
        self.assertEqual(checkpoint["tool_results"], [dict(status="failed", exit_code=code)])
        self.assertTrue(managed_worker.ready(self.public, self.state, self.cwd, self.trace))
        self.fault = None
        self.operation("compact")
        self.operation("prompt", "resume")
        self.assertEqual(self.inspect()["tool_results"][0]["status"], "completed")
        self.assertEqual(self.inspect(2), dict(checkpoint, cuts=5))
        self.assertEqual(self.seal()[2], self.seal(full=True)[2])

    def test_two_commands_and_a_failed_second_result_in_pi(self):
        self.two_commands("pi")

    def test_two_commands_and_a_failed_second_result_in_opencode(self):
        self.two_commands("opencode")

    def worker_delivery(self, client, *, failed=False, fallback=False):
        """The host and observer run normally. Only the transport and journal are stand-ins."""
        self.initialize(client)
        self.public.update(managed_worker.plan(client, managed_worker.MODEL, "low"), attempts=1)
        self.operation("prompt", "previous")
        self.examples = {"command": managed_worker.CHECK, "reply": "private reply", "tool-output": "private output"}
        self.twice = True
        self.fault = "shell" if failed else None
        args = SimpleNamespace(client=client, session=self.trace, command="run", skill=[], archive=None,
                               sandbox="auto", offline_commands="ok,fail" if failed else "ok,ok",
                               model=managed_worker.MODEL, effort="low", require_thread=True, compact_at=None)
        prompt = "private prompt"
        rows, starts, durable = [], [], []

        def event_id(row):
            return client_events.identity(row["source"], row["key"])

        def observer(*args, **kwargs):
            observe = agent_client.event_observer(*args, **kwargs)
            def record(method, *values):
                result = observe(method, *values)
                if method == "item" and values[0] == "item.started":
                    durable.append(result)
            return record

        def exchange(argv, request, timeout):
            yield dict(kind="prepared", reservation=request["reservation"])
            yield dict(kind="submitted", sha256=sha256(prompt.encode()), operation="prompt")
            self.public = json.loads(self.host.read_bytes())
            self.assertEqual(self.public["attemptId"], request["attemptId"])
            self.assertEqual(rows[0]["data"]["attempt"], uuid.UUID(request["attemptId"]).hex)
            try:
                self.operation("prompt", prompt, attempt=request["attemptId"])
            except continuity.ClientFailure:
                self.assertTrue(failed)
            for step in json.loads(self.path.read_bytes())["transcript"][-3:-1]:
                starts.append(step["workerCall"])
                yield dict(kind="tool", id=starts[-1])
                self.assertEqual(rows[-1]["kind"], "ToolStarted")
                self.assertEqual(durable[-1], event_id(rows[-1]))
                self.assertEqual(rows[-1]["data"]["workerCall"], starts[-1])
            if failed:
                yield dict(kind="error", subtype="error_provider", reason="failed command")
                return
            receipt = dict(reservation=request["reservation"], checkpoint=self.public["checkpoint"])
            continuity.persist(self.path.with_suffix(".settled"), receipt)
            yield dict(kind="completed", build={}, tools=starts, operation="prompt", compacted=False, reply="ok",
                       results=[dict(status="completed", exit_code=None)] * len(starts), checkpoint=self.public["checkpoint"])

        cli = str(self.cwd / "itl")
        launch = dict(ITL_EVENT_CLI=cli, ITL_EVENT_INVOCATION="1" * 32, ITL_EVENT_SESSION="2" * 32,
                      ITL_EVENT_START="3" * 64)
        with (patch.dict(os.environ, launch, clear=True),
              patch.object(managed_worker.shutil, "which", return_value="/bin/bwrap"),
              patch.object(managed_worker, "instructions", return_value=dict(problems=[], sources=[dict(sha256="doc")])),
              patch.object(managed_worker, "build_of", return_value={}),
              patch.object(managed_worker, "command_for", return_value=[]),
              patch.object(managed_worker, "exchange", exchange),
              patch.object(client_events.Events, "append", side_effect=rows.extend),
              patch.object(client_events.subprocess, "run") as send):
            code = managed_worker.run(args, self.cwd, self.state, prompt, emit=Mock(), observer=observer,
                                      resume=lambda *_: self.public,
                                      attempt_path=lambda *_: self.cwd / "attempt", now=lambda: "now")
        self.assertEqual(code, int(failed))
        if not failed:
            from factory.briefs import session_costs
            results, closing = session_costs.turn_end(self.cwd / "attempt")
            self.assertEqual((len(results), closing), (1, "ok"))
        self.assertEqual(rows[-1]["kind"], "ClientAttempt")
        if fallback:
            send.assert_not_called()
            self.assertEqual([row["kind"] for row in rows[-3:-1]], ["ToolFinished"] * 2)
            return
        send.assert_called_once()
        self.assertEqual(send.call_args.args, ([cli, "events", "worker-checkpoint"],))
        self.assertEqual(send.call_args.kwargs["cwd"], self.cwd)
        wire = send.call_args.kwargs["input"].decode()
        self.assertFalse(any(value in wire for value in ("private", prompt, self.trace, self.public["attemptId"],
                                                       self.public["thread"], cli, managed_worker.CHECK)))
        first, second, terminal = json.loads(self.path.read_bytes())["transcript"][-3:]
        attempt = rows[0]["data"]["attempt"]
        links = []
        for step, start, finish in zip((first, second), rows[-5:-3], rows[-3:-1], strict=True):
            self.assertEqual(finish["kind"], "ToolFinished")
            self.assertIn(event_id(start), finish["inputs"])
            links.append(dict(call=step["workerCall"], running=step["id"], start=event_id(start), finish=event_id(finish)))
        stream = transcript.event_stream(client, self.trace, self.cwd, self.state, last_turn=True)
        self.assertEqual(json.loads(wire), dict(client=client, attempt=attempt, checkpoint=terminal["id"],
                                                stream=stream, tools=links))

    def test_pi_worker_checkpoint_joins_durable_starts_and_results(self):
        self.worker_delivery("pi")

    def test_opencode_worker_checkpoint_keeps_verified_failed_commands(self):
        self.worker_delivery("opencode", failed=True)

    def test_worker_fallback_finishes_never_seal_a_checkpoint(self):
        with patch.object(transcript, "result_fields", return_value={}):
            self.worker_delivery("pi", fallback=True)

    def test_worker_checkpoint_rejects_reassigned_calls_and_changed_delivery(self):
        self.initialize("pi")
        self.twice = True
        self.examples = {"command": managed_worker.CHECK}
        self.public.update(commands=["ok", "ok"], attempts=1)
        self.operation("prompt", "fixture")
        private = json.loads(self.path.read_bytes())
        running = private["transcript"][:-1]
        tools = {step["workerCall"]: dict(start=str(i)*32, finish=str(i+2)*32, status="completed", exit=None)
                 for i, step in enumerate(running, 1)}
        args = self.client, self.trace, self.cwd, self.state
        expected = dict(number=1, attempt=self.public["attemptId"], prompt=self.public["promptSha256"],
                        thread=self.public["thread"], commands=self.public["commands"], tools=tools)
        receipt = transcript.worker_checkpoint(*args, **expected)
        for change in (dict(number=2), dict(attempt=str(uuid.uuid4())), dict(commands=["ok", "fail"]),
                       dict(tools=dict(reversed(tools.items())))):
            with self.assertRaises(Problem):
                transcript.worker_checkpoint(*args, **dict(expected, **change))
        for change in (dict(status="failed"), dict(finish=None), dict(finish="1"*32)):
            with patch.dict(next(iter(tools.values())), change), self.assertRaises(Problem):
                transcript.worker_checkpoint(*args, **expected)
        export = transcript.event_stream
        def advance(*args, **kwargs):
            result = export(*args, **kwargs)
            continuity.persist(self.host, dict(self.public, attempts=2))
            return result
        with patch.object(transcript, "event_stream", advance), self.assertRaises(Problem):
            transcript.worker_checkpoint(*args, **expected)

        # Even a self-consistent older chain cannot substitute ordinals for exact calls.
        for field in ("streamCall", "sha256", "legacy"):
            record = deepcopy(private)
            first, second, _ = record["transcript"]
            if field == "legacy":
                for step in (first, second):
                    del step["workerCall"], step["streamCall"]
            else:
                first[field] = second[field]
            prior = None
            for step in record["transcript"]:
                del step["id"]
                prior = step["id"] = transcript.identifier(record, prior, step)
            continuity.persist(self.path, record)
            continuity.persist(self.host, dict(self.public, checkpoint=sha256(self.path.read_bytes())))
            self.assertEqual(export(*args, last_turn=True).splitlines()[1:], receipt["stream"].splitlines()[1:])
            with self.assertRaises(Problem):
                transcript.worker_checkpoint(*args, **expected)

    def failed_attempt(self, client, fault):
        self.prepare_capture(client)
        self.operation("prompt", "first")
        before = json.loads(self.path.read_bytes())["checkpoint"]
        secret = "sk" + "-" + uuid.uuid4().hex
        self.examples = {"diagnostic": "attempt failed " + secret, "tool-output": "command wrote " + secret,
                         "reply": "partial answer " + secret}
        self.fault = fault
        with self.assertRaises(Problem):
            self.operation("prompt", "second")
        last = json.loads(self.path.read_bytes())
        unresolved = fault in ("foreign", "lost", "background")
        self.assertEqual(last["state"], "pending" if unresolved else "ready")
        self.assertEqual(last["checkpoint"] == before, unresolved)
        self.assertEqual(managed_worker.ready(self.public, self.state, self.cwd, self.trace), not unresolved)
        report = self.inspect()
        if fault == "foreign":
            self.assertEqual((report["cuts"], report["phase"]), (3, "running"))
            return
        self.assertEqual(report["phase"], "cancelled" if fault == "abort" else "failed")
        self.assertEqual(report["turn"]["total_tokens"], 19 if fault == "early" else 57)
        self.assertEqual(report["totals"]["total_tokens"], report["turn"]["total_tokens"] + 57)
        self.assertEqual(report["turn"]["usage"], transcript.result_fields(
            client, self.trace, self.cwd, self.state, self.public["attemptId"])["usage"])
        old = self.seal(report["cuts"]-1)[2]
        cut, _, data = self.seal()
        self.assertEqual((cut, data), self.seal(full=True)[::2])
        self.assertTrue(data.startswith(old))
        self.assertFalse(secret.encode() in data)
        self.assertIn(b"partial", data[len(old):])
        rows = [json.loads(line) for line in data[len(old):].splitlines()]
        if fault not in self.endings:
            self.assertIn(b"attempt failed", data)
        if fault != "early":
            self.assertIn(b"command wrote", data)
            block = rows[0]["message"]["content"][0]
            self.assertEqual(block["is_error"], fault == "lost")
        self.assertEqual(self.inspect(), report)
        if not unresolved:
            self.assertEqual(last["last"]["phase"], report["phase"])
            self.examples, self.fault = {}, None
            self.operation("prompt", "continue")
            self.assertTrue(self.seal()[2].startswith(data))
            self.assertEqual(self.inspect()["totals"]["total_tokens"], report["totals"]["total_tokens"] + 57)
            stream = transcript.event_stream(client, self.trace, self.cwd, self.state)
            phases = [e["phase"] for e in map(json.loads, stream.splitlines()) if e["type"] == "turn_end"]
            self.assertEqual(phases, ["settled", report["phase"], "settled"])

    def role_failures(self, client):
        from factory.harness_roles import outcome
        self.initialize(client)
        original = self.public["thread"]
        for fault, status, subtype in (("early", 401, "error_authentication"), ("early", 429, "error_quota"),
                                       ("early", 503, "error_provider"), ("length", None, "error_no_result"),
                                       ("empty", None, "error_no_result"), ("abort", None, "error_cancelled")):
            self.fault = fault
            self.examples = dict(status=status, diagnostic="fixture", reply="" if fault == "empty" else "partial")
            with self.assertRaises(continuity.ClientFailure) as failed:
                self.operation("prompt", "check")
            self.assertEqual(failed.exception.subtype, subtype)
            self.assertIsNone(self.inspect()["contextTokens"])
            path = self.cwd / "last"
            path.write_bytes(lines([dict(type="result", subtype=subtype, is_error=True, result=str(failed.exception))]))
            self.assertEqual(outcome(path)[1], "sign-in" if status == 401 else "stopped")
            self.assertEqual(self.public["thread"], original)
            self.fault, self.examples = None, {}
            self.operation("prompt", "explicit continuation")
            self.assertEqual(self.inspect()["contextTokens"], 38)  # final model call, not the 57-token turn
        self.operation("compact")
        self.assertIsNone(self.inspect()["contextTokens"])
        self.assertTrue(self.inspect()["compactedSince"])

    def test_pi_role_failure_does_not_finish_the_phase(self):
        self.role_failures("pi")

    def test_opencode_role_failure_does_not_finish_the_phase(self):
        self.role_failures("opencode")

    def test_final_resume_checks_the_pinned_pi_branch_and_profile_before_launch(self):
        from factory import harness_roles as roles
        self.initialize("pi")
        self.enterContext(patch.dict(os.environ, AGENT_CLIENT_STATE=str(self.state)))
        (self.cwd / "CLAUDE.md").write_text("fixture")
        plan = managed_worker.plan("pi", managed_worker.MODEL, "low", sandbox="workspace-write")
        build = managed_worker.build_of("pi", None)
        self.public.update(plan, build=build, attempts=1, instructionsSha256=sha256(b"fixture"))
        private = json.loads(self.path.read_bytes())
        private["build"] = continuity.digest([build, self.public["thread"], sha256(b"fixture"), 2, "workspace-write", {}])
        continuity.persist(self.path, private)
        self.operation("prompt", "domain")
        args = self.cwd, self.state, self.trace
        saved = roles.binding(*args, plan)
        with patch.object(agent_client, "main") as launch:
            for change in (dict(client="opencode"), dict(sandbox="read-only"), dict(billingProfile="other")):
                with self.assertRaises(Problem):
                    roles.exercise_turn(self.cwd, self.state, dict(plan, **change), self.trace, "final", saved)
            with self.assertRaises(Problem):
                roles.binding(self.cwd, self.cwd / "moved", self.trace, plan)
            for key in ("checkpoint", "identity", "thread"):
                with self.assertRaises(Problem):
                    roles.exercise_turn(self.cwd, self.state, plan, self.trace, "final", dict(saved, **{key: "old"}))
            private = json.loads(self.path.read_bytes())
            private["checkpoint"]["leaf"] = self.entries[0]["id"]
            continuity.persist(self.path, private)
            continuity.persist(self.host, dict(self.public, checkpoint=sha256(self.path.read_bytes())))
            with self.assertRaises(Problem):
                roles.exercise_turn(self.cwd, self.state, plan, self.trace, "final", saved)
        launch.assert_not_called()

    def test_empty_reply_does_not_prevent_the_next_prompt(self):
        self.initialize("pi")
        self.examples = {"reply": "  "}
        for i in range(2):
            with self.assertRaisesRegex(continuity.ClientFailure, "empty"):
                self.operation("prompt", "no answer")
            self.assertEqual(self.inspect()["phase"], "failed")
        self.examples = {}
        self.operation("compact")
        self.operation("prompt", "next")
        self.assertEqual(self.inspect()["totals"]["total_tokens"], 12 * 19)

    def test_empty_opencode_reply_and_no_step_have_terminal_checkpoints(self):
        self.initialize("opencode")
        self.examples = {"reply": "  "}
        for fault, steps in ((None, 2), ("no-step", 0)):
            self.fault = fault
            with self.assertRaises(continuity.ClientFailure):
                self.operation("prompt", "missing reply")
            report = self.inspect()
            self.assertEqual((report["phase"], report["turn"]["steps"]), ("failed", steps))
            self.assertFalse(report["gap"])
        self.fault, self.examples = None, {}
        self.operation("prompt", "again")
        self.assertEqual(self.inspect()["totals"]["steps"], 4)

    def late_stop(self, client):
        self.initialize(client)
        self.fault = "late-stop"
        with self.assertRaises(KeyboardInterrupt):
            self.operation("prompt", "complete before stop")
        final = self.inspect()
        self.assertEqual((final["phase"], final["cuts"], final["turn"]["total_tokens"]), ("settled", 2, 57))
        self.assertEqual(final["tool_results"][0]["status"], "completed")
        self.assertTrue(managed_worker.ready(self.public, self.state, self.cwd, self.trace))
        self.fault = None
        self.operation("prompt", "next")
        self.assertEqual(self.inspect(2), dict(final, cuts=4))
        self.assertEqual(self.inspect()["totals"]["total_tokens"], 114)

    def test_stop_reaches_opencode_after_settlement(self):
        self.late_stop("opencode")

    def test_stop_reaches_pi_after_settlement(self):
        self.late_stop("pi")

    def test_stop_reaches_opencode_after_the_summary_before_idle(self):
        self.initialize("opencode")
        self.operation("prompt", "first")
        self.fault = "late-compact"
        self.operation("compact")
        self.assertEqual(self.inspect()["compactions"], 1)
        self.fault = None
        self.operation("prompt", "after summary")

    def check_stopped_compaction(self, pending, phase, before):
        self.public.update(checkpoint=sha256(self.path.read_bytes()), operation="compact",
                           attemptId=pending["attempt"], promptSha256=pending["promptSha256"])
        continuity.persist(self.host, self.public)
        report = self.inspect()
        self.assertEqual((report["phase"], report["cuts"], report["gap"]), (phase, before["cuts"] + 1, False))
        if phase == "settled":
            # The saved summary is one model call with counts(3).
            self.assertEqual((report["turn"]["steps"], report["turn"]["total_tokens"]), (1, 57))
            self.assertEqual(report["totals"]["total_tokens"], before["totals"]["total_tokens"] + 57)
        else:
            self.assertEqual((report["turn"]["steps"], report["sha256"], report["totals"]),
                             (0, before["sha256"], before["totals"]))

    # guards: esc-9d66ef9c7d87491fa16471ba3343b4ce
    def test_pi_compact_response_can_follow_abort_or_precede_it(self):
        self.initialize("pi")
        self.operation("prompt", "first")
        for late, phase in [(False, "cancelled"), (True, "cancelled"), (True, "failed"), (True, "settled")]:
            before = self.inspect()
            saved = phase == "settled"
            binding = continuity.Binding(self.path, json.loads(self.path.read_bytes()))
            pending = binding.begin("compact")
            session = self.pi(binding)
            if saved:
                session.request("compact")
            answer = dict(type="response", id="compact", command="compact", success=saved)
            abort = dict(type="response", id="abort", command="abort", success=True)
            responses = [abort, answer] if late else [answer, abort]
            if phase == "failed":
                # The compact RPC can answer late even when Pi has already announced a refusal.
                responses.insert(0, dict(type="compaction_end", reason="manual", aborted=False, errorMessage="refused"))
            for command in ("get_state", "get_entries"):
                responses.append(dict(type="response", id=command, command=command, success=True,
                                      data=session.request(command)))
            session.read = Mock(side_effect=[KeyboardInterrupt, *responses])
            session.send = lambda command: command
            session.request = Pi.request.__get__(session)
            with self.assertRaises(KeyboardInterrupt):
                session.request("compact")
            with patch.object(pi_client, "read_session", side_effect=lambda native: self.file.read_bytes()):
                session.cancel(transcript.Recorder(binding))
            self.assertEqual(binding.record["state"], "ready")
            self.check_stopped_compaction(pending, phase, before)
        self.operation("prompt", "after summary")
        report = self.inspect()
        self.assertEqual((report["compactions"], report["totals"]["total_tokens"]), (1, 3 * 57))

    def test_pi_compaction_without_a_proven_end_stays_pending(self):
        self.initialize("pi")
        self.operation("prompt", "first")
        ready = self.path.read_bytes()
        for confirmed, succeeded in [(False, False), (True, True)]:
            # Pi did not confirm the stop, or it reported a summary that its history lacks.
            self.path.write_bytes(ready)
            binding = continuity.Binding(self.path, json.loads(ready))
            binding.begin("compact")
            pending = self.path.read_bytes()
            session, recorder = self.pi(binding), transcript.Recorder(binding)
            session.stop = lambda: None
            session.abort_confirmed, session.compact_succeeded = confirmed, succeeded
            with (patch.object(pi_client, "read_session", side_effect=lambda native: self.file.read_bytes()),
                  self.assertRaisesRegex(Problem, "ambiguous Pi compaction")):
                session.cancel(recorder)
            self.assertEqual((self.path.read_bytes(), recorder.gap), (pending, False))

    def test_refused_pi_compaction_keeps_the_prefix_and_can_be_retried(self):
        self.prepare_capture("pi")
        self.operation("prompt", "first")
        previous = self.inspect()
        self.fault = "refused"
        with self.assertRaises(continuity.ClientFailure):
            self.operation("compact")
        failed = self.inspect()
        self.assertEqual((failed["phase"], failed["sha256"]), ("failed", previous["sha256"]))
        self.assertEqual(failed["turn"]["steps"], 0)
        self.assertEqual(self.seal(2)[2], self.seal(3)[2])
        self.fault = None
        self.operation("compact")
        self.operation("prompt", "after summary")
        self.assertEqual(self.inspect()["compactions"], 1)
        self.assertEqual(self.inspect()["totals"]["total_tokens"], 9 * 19)

    def unsent_request(self, client, *, after_save=False):
        self.initialize(client)
        self.operation("prompt", "first")
        first = self.inspect()
        self.assertEqual((first["phase"], first["totals"]["total_tokens"]), ("settled", 57))
        previous = self.path.read_bytes()
        original = json.loads(previous)
        binding = continuity.Binding(self.path, deepcopy(original))
        session = self.open_code(binding) if client == "opencode" else self.pi(binding)
        transport = "http" if client == "opencode" else "send"
        attempt = str(uuid.uuid4())
        # persist returns before Binding.save updates memory. Once begin returns,
        # both copies are pending but the transport has yet to send the prompt.
        owner, name = (binding, "begin") if after_save else (continuity, "persist")
        save = getattr(owner, name)

        def stopped(*args, **kwargs):
            save(*args, **kwargs)
            raise KeyboardInterrupt

        with (patch.object(owner, name, stopped), self.assertRaises(KeyboardInterrupt),
              patch.object(session, transport, wraps=getattr(session, transport)) as calls,
              patch.object(pi_client, "read_session", side_effect=lambda native: self.file.read_bytes())):
            session.run("prompt", "second", authorize=lambda: attempt, on_tool=lambda *unused: None)
        self.assertFalse(session.sent)
        self.assertNotIn("prompt", [c.args[0].rsplit("/", 1)[-1] for c in calls.call_args_list])
        saved = json.loads(self.path.read_bytes())
        self.assertEqual(saved["state"], "pending")
        self.assertEqual(saved["pending"]["operation"], "prompt")
        self.assertEqual(saved["pending"]["attempt"], attempt)
        self.assertEqual(saved["pending"]["promptSha256"], sha256(b"second"))
        self.assertEqual(binding.record, saved if after_save else original)
        binding.withdraw()
        self.assertEqual(self.path.read_bytes(), previous)
        self.assertEqual(binding.record, original)
        self.assertEqual(self.inspect(), first)
        self.operation("prompt", "second")
        second = self.inspect()
        self.assertEqual((second["phase"], second["cuts"]), ("settled", first["cuts"] + 2))
        self.assertEqual((second["turn"]["total_tokens"], second["totals"]["total_tokens"]), (57, 114))

    # guards: esc-ea78203e17474a798b19df49d3ccd18b
    def test_opencode_takes_back_an_intent_that_was_never_sent(self):
        self.unsent_request("opencode")

    # guards: esc-ea78203e17474a798b19df49d3ccd18b
    def test_pi_takes_back_an_intent_that_was_never_sent(self):
        self.unsent_request("pi")

    def test_opencode_withdraws_the_saved_request_before_sending(self):
        self.unsent_request("opencode", after_save=True)

    def test_pi_withdraws_the_saved_request_before_sending(self):
        self.unsent_request("pi", after_save=True)

    # guards: esc-9d66ef9c7d87491fa16471ba3343b4ce
    def test_a_stop_does_not_rename_a_compaction_that_pi_had_refused(self):
        self.initialize("pi")
        self.operation("prompt", "first")
        before = self.inspect()
        binding = continuity.Binding(self.path, json.loads(self.path.read_bytes()))
        pending = binding.begin("compact")
        session, recorder = self.pi(binding), transcript.Recorder(binding)
        session.events.append(dict(type="compaction_end", reason="manual", aborted=False, errorMessage="refused"))
        session.stop = lambda: setattr(session, "abort_confirmed", True)
        with patch.object(pi_client, "read_session", side_effect=lambda native: self.file.read_bytes()):
            _, live = session.final_entries()
            # The stop strikes between the saved checkpoint and the binding's own end.
            recorder(binding.record["checkpoint"], live, active=False, failure="failed")
            session.cancel(recorder)
        self.assertFalse(recorder.gap)
        self.assertEqual((binding.record["state"], binding.record["last"]["phase"]), ("ready", "failed"))
        self.assertEqual([c["phase"] for c in binding.record["transcript"]], ["running", "settled", "failed"])
        self.check_stopped_compaction(pending, "failed", before)
        self.operation("prompt", "after refusal")
        self.assertEqual(self.inspect()["totals"]["total_tokens"], 2 * 57)

    def test_failed_before_tool_opencode(self):
        self.failed_attempt("opencode", "early")

    def test_failed_before_tool_pi(self):
        self.failed_attempt("pi", "early")

    def test_failed_after_tool_opencode(self):
        self.failed_attempt("opencode", "late")

    def test_failed_after_tool_pi(self):
        self.failed_attempt("pi", "late")

    def test_cancelled_opencode(self):
        self.failed_attempt("opencode", "abort")

    def test_cancelled_pi(self):
        self.failed_attempt("pi", "abort")

    def test_command_failed_opencode(self):
        self.command_failure("opencode", "shell")

    def test_command_ended_by_a_signal_opencode(self):
        self.command_failure("opencode", "signal")

    def test_command_whose_process_was_lost_opencode(self):
        self.failed_attempt("opencode", "lost")

    def test_command_moved_to_the_background_opencode(self):
        self.failed_attempt("opencode", "background")

    def test_command_failed_pi(self):
        self.command_failure("pi", "shell")

    def test_wrong_model_after_error_opencode(self):
        self.failed_attempt("opencode", "foreign")

    def test_wrong_model_after_error_pi(self):
        self.failed_attempt("pi", "foreign")

    def exercise(self, client):
        self.initialize(client)
        self.operation("prompt", "first private prompt")
        first = self.inspect(1)
        self.assertEqual((first["historyRecords"], self.inspect()["historyRecords"]), (2, 4))
        self.operation("compact")
        self.operation("prompt", "second private prompt")
        self.assertEqual((self.inspect()["cuts"], self.inspect()["compactions"]), (5, 1))
        self.assertEqual(self.inspect(1)["id"], first["id"])
        record = json.loads(self.path.read_bytes())
        _, view = transcript.replay(self.store, record)
        self.assertEqual(len(view.history), 9)
        for n in range(1, 6):
            _, earlier = transcript.replay(self.store, record, n)
            self.assertEqual(earlier.history, view.history[:len(earlier.history)])
        self.assertIn("first private prompt", str(view.history))
        self.assertNotIn("first private prompt", str(view.context))
        self.assertIn("second private prompt", str(view.context))
        self.assertIn("remember this", str(view.context))
        self.assertNotIn("remember this", str(view.history))
        self.assertNotIn("omit-", str(view))
        self.assertEqual(len({r["uuid"] for r in view.history}), 9)
        self.assertTrue(all(r["sessionId"] == self.trace for r in view.history))
        self.assertEqual(view.history[1]["message"]["content"][0]["id"],
                         view.history[2]["message"]["content"][0]["tool_use_id"])
        normalized, count = trace_cut.normalize(view.history)
        self.assertEqual(count, len(view.history))
        self.assertEqual(normalized[4]["subtype"], "compact_boundary")
        out = StringIO()
        with patch.dict(os.environ, AGENT_CLIENT_STATE=str(self.state)), redirect_stdout(out):
            self.assertEqual(agent_client.main(["transcript", "--client", client, "--session", self.trace,
                                                "--cut", "1", "--cwd", str(self.cwd)]), 0)
        self.assertEqual(json.loads(out.getvalue())["id"], first["id"])
        self.assertNotIn("private", out.getvalue())
        path = transcript.source(self.store, record)
        raw = path.read_bytes()
        with path.open("ab") as stream:
            stream.write(b'{"unfinished"')
        self.assertEqual(self.inspect(1)["id"], first["id"])
        path.write_bytes(raw[:first["bytes"]])
        with self.assertRaises(Problem):
            self.inspect()
        self.assertEqual(self.inspect(1)["id"], first["id"])
        path.write_bytes(b" " + raw[1:])
        with self.assertRaises(Problem):
            self.inspect(1)

    def test_opencode_reopens_running_and_settled_cuts(self):
        self.exercise("opencode")

    def counts(self, n):
        if self.client == "opencode":
            return dict(tokens=dict(input=11*n, output=2*n, reasoning=n, cache=dict(read=5*n, write=0)), cost=n/10)
        return dict(usage=dict(input=11*n, output=3*n, reasoning=n, cacheRead=5*n, cacheWrite=0,
                               totalTokens=19*n, cost=dict(total=n/10, totalFromProvider=True)))

    def accounting(self, client):
        self.prepare_capture(client)
        expected = dict(input_tokens=33, output_tokens=9, reasoning_output_tokens=3,
                        cache_read_input_tokens=15, cache_creation_input_tokens=0)
        for i, op in enumerate(("prompt", "compact", "prompt"), 1):
            self.operation(op, "again" if op == "prompt" else "")
            report = self.inspect()
            self.assertEqual(report["turn"]["usage"], expected)
            self.assertEqual(report["totals"]["total_tokens"], i*57)
            self.assertAlmostEqual(report["totals"]["reported_cost_usd"], 0.3*i)
            self.assertIsNone(report["totals"]["estimated_cost_usd"])
            args = client, self.trace, self.cwd, self.state
            fields = transcript.result_fields(*args, self.public["attemptId"])
            self.assertEqual(fields["usage"], expected)
            if client == "pi":
                self.assertAlmostEqual(fields["turn_cost_usd"], .3)
            else:
                self.assertIsNone(fields["turn_cost_usd"])
            self.assertIsNone(transcript.result_fields(*args, "previous")["usage"])
        for n in (1, 2, 2, 4, 5, 3, 1, 5):
            report = self.inspect(n)
            sealed, _, raw = self.seal(n)
            rows = [json.loads(line) for line in raw.splitlines()]
            self.assertEqual(sealed, self.seal(n, full=True)[0])
            running = n in (1, 4)
            self.assertEqual(offline_usage.summarize(rows, offline_usage.prices(), running=running), report["totals"])
            if running:
                self.assertEqual(report["turn"]["usage"]["input_tokens"], 11 if client == "pi" else None)
                self.assertIsNone(report["turn"]["cost_usd"])
        self.assertEqual(report["totals"]["steps"], 5)

    def test_pi_turn_and_session_costs_across_restarts(self):
        self.accounting("pi")

    def test_opencode_turn_and_session_costs_across_restarts(self):
        self.accounting("opencode")

    def test_offline_stream_counts_overlapping_checkpoints_once_and_drops_all_text(self):
        self.initialize("pi")
        marker = "sk" + "-" + uuid.uuid4().hex
        self.examples = {k: marker for k in ("command", "tool-output", "reply", "summary", "diagnostic")}
        self.operation("prompt", marker)
        args = self.client, self.trace, self.cwd, self.state
        early = transcript.event_stream(*args, 1)
        self.operation("compact")
        self.fault = "shell_then_error"
        with self.assertRaises(Problem):
            self.operation("prompt", marker)
        self.assertEqual(early, transcript.event_stream(*args, 1))
        self.assertEqual(json.loads(early.splitlines()[-1])["phase"], "running")
        result = transcript.event_stream(*args)
        self.assertEqual(result, transcript.event_stream(*args, 5))
        self.assertFalse(any(name in result for name in (self.trace, marker, self.header["id"], "private")))
        header, payload = result.split("\n", 1)
        self.assertEqual(json.loads(header)["sha256"], sha256(payload.encode()))
        events = list(map(json.loads, payload.splitlines()))
        self.assertEqual([e["phase"] for e in events if e["type"] == "turn_end"], ["settled", "settled", "failed"])
        self.assertEqual([e["status"] for e in events if e["type"] == "tool_end"], ["completed", "failed"])
        self.assertEqual([e["usage"]["input_tokens"] for e in events if e["type"] == "turn_start"], [33, 33, 33])
        # A turn keeps its digest in every export, so ITL can refuse to count it for a second invocation.
        turns = [e["turn"] for e in events if e["type"] == "turn_start"]
        self.assertEqual((len(set(turns)), json.loads(early.splitlines()[1])["turn"]), (3, turns[0]))
        for cut, turn in ((2, 0), (3, 1), (5, 2)):
            head, *rest = map(json.loads, transcript.event_stream(*args, cut, last_turn=True).splitlines())
            start = events.index(next(e for e in events if e.get("turn") == turns[turn]))
            self.assertEqual((head["turns"], rest), (1, events[start:start + len(rest)]))
            self.assertEqual(rest[-1]["type"], "turn_end")
        self.file.write_bytes(self.file.read_bytes()[:-1])
        with self.assertRaises(Problem):
            transcript.event_stream(*args)

    def test_pre_usage_opencode_store_needs_the_exact_bound_message_digest(self):
        self.initialize("opencode")
        self.operation("prompt", "fixture")
        rec = json.loads(self.path.read_bytes())
        file = transcript.source(self.store, rec)
        old = [json.loads(line) for line in file.read_bytes().splitlines()]
        self.assertEqual(old[2]["message"]["content"][0].pop("exit_code"), 0)
        for row in old:
            for field in ("usageKind", "usageModel", "usageFor", "usage"):
                row.pop(field, None)
            row.get("message", {}).pop("usage", None)
        raw = b"".join(json.dumps(r, sort_keys=True, separators=(",", ":")).encode() + b"\n" for r in old)
        file.write_bytes(raw)
        previous = None
        for i, cut in enumerate(rec["transcript"]):
            prefix = raw if i else b"".join(raw.splitlines(keepends=True)[:2])
            cut.pop("usageVersion")
            cut.pop("id")
            cut.update(bytes=len(prefix), sha256=sha256(prefix))
            previous = cut["id"] = transcript.identifier(rec, previous, cut)
        def total():
            return offline_usage.summarize(transcript.replay(self.store, rec)[1].history, offline_usage.prices())
        self.assertIsNone(total()["total_tokens"])
        db = self.store / "profile/data/opencode/opencode.db"
        db.parent.mkdir(parents=True)
        con = sqlite3.connect(db)
        self.addCleanup(con.close)
        con.execute("create table session_message (session_id, id, seq, type, data)")
        con.execute("create table session_part (session_id, message_id, ordinal, data)")
        for pos, entry in enumerate(deepcopy(self.entries)):
            mid, kind = entry.pop("id"), entry.pop("type")
            sid = rec["native"]["id"]
            if kind == "assistant":
                for n, part in enumerate(entry["content"]):
                    con.execute("insert into session_part values (?, ?, ?, ?)", (sid, mid, n, json.dumps(part)))
                entry["content"] = []
            con.execute("insert into session_message values (?, ?, ?, ?, ?)", (sid, mid, pos, kind, json.dumps(entry)))
        con.commit()
        self.assertEqual(total()["total_tokens"], 57)
        self.assertIsNone(transcript.replay(self.store, rec, 1)[1].history[-1]["message"]["usage"]["output_tokens"])
        con.execute("update session_part set data='{}'")
        con.commit()
        self.assertIsNone(total()["total_tokens"])
        self.assertEqual(file.read_bytes(), raw)
        # Resuming an older binding preserves every verified byte, even if
        # today's adapter would have stored the successful exit status.
        current = rec["transcript"][-1]
        opencode_transcript.append(file, self.trace, rec["checkpoint"], self.entries, current, active=False)
        self.assertEqual(file.read_bytes(), raw)

    def test_pi_totals_cover_retries_tool_usage_branches_compaction_and_warming_once(self):
        self.initialize("pi")
        record = dict(trace=self.trace, native=dict(id=self.header["id"]), cwd="/lab/a")
        entries = []
        def add(kind, name, parent=None, **data):
            entries.append(dict(type=kind, id=name, parentId=parent, timestamp="2026-12-24T00:00:00Z", **data))
        add("message", "question", message=dict(role="user", content="question"))
        for name, n in (("a", 1), ("retry", 2)):
            add("message", name, "question", message=dict(role="assistant", responseId="same", **self.counts(n),
                content=[text(name)], stopReason="error" if n == 1 else "stop"))
        add("message", "tool", "retry", message=dict(role="toolResult", toolCallId="t", content="out", isError=False,
                                                      **self.counts(4)))
        add("branch_summary", "other", "question", summary="returned", **self.counts(8))
        add("usage", "warm", "other", **self.counts(16))
        add("compaction", "compact", "warm", firstKeptEntryId="other", summary="summary", **self.counts(32))
        add("context_edit", "edit", "compact", targetId="question", replacement=dict(content="changed"))
        view = pi_transcript.read(lines([self.header, *entries]), record, "edit")
        self.assertFalse(any(r.get("subtype") == "usage" for r in view.context))
        totals = offline_usage.summarize(view.history*2, offline_usage.prices())
        self.assertEqual((totals["steps"], totals["total_tokens"]), (6, 63*19))
        calls = metrics.read_transcript(view.history, None, str)["calls"]
        aggregate = metrics.tally(calls)
        self.assertEqual((aggregate["api_calls"], aggregate["thinking_tokens"]), (6, 63))
        self.assertIsNone(aggregate["usd"])
        with self.assertRaisesRegex(Problem, "fork"):
            pi_transcript.read(lines([dict(self.header, parentSession="prior"), *entries]), record, "edit")

    def test_usage_is_nullable_and_list_prices_need_a_match(self):
        self.initialize("pi")
        source = dict(role="assistant", model="local", provider="fixture", content=[text("ok")], **self.counts(1))
        prices = dict(models={"fixture/local": dict(input=1, output=2, cache_read=0.2, cache_write_5m=2, cache_write_1h=3)})
        def summarize(counts, **more):
            entry = dict(id="a", type="message", timestamp="2026-12-24T00:00:00Z", message=dict(source, usage=counts, **more))
            row = pi_transcript.convert(entry, self.trace, None)
            return offline_usage.summarize([row], prices)
        raw = source["usage"]
        self.assertEqual(summarize(raw)["estimated_cost_usd"], 18e-6)
        self.assertIsNone(summarize(raw, responseModel="other")["estimated_cost_usd"])
        self.assertIsNone(summarize(raw, provider="other")["estimated_cost_usd"])
        self.assertIsNone(summarize(dict(raw, cacheRead=None))["usage"]["cache_read_input_tokens"])
        self.assertIsNone(summarize(dict(raw, reasoning=None))["usage"]["reasoning_output_tokens"])
        self.assertIsNone(summarize(dict(raw, cacheWrite=3))["estimated_cost_usd"])
        self.assertEqual(summarize(dict(raw, cacheWrite=3, cacheWrite1h=2, totalTokens=22))["estimated_cost_usd"], 26e-6)
        self.assertIsNone(summarize(dict(raw, input=True))["total_tokens"])
        self.assertTrue(summarize(dict(raw, totalTokens=1))["issues"])
        blank = dict(input=0, output=0, cacheRead=0, cacheWrite=0, totalTokens=0, cost=dict(total=0))
        self.assertIsNone(summarize(blank)["total_tokens"])
        self.assertIsNone(summarize(blank)["cost_usd"])

    def test_unknown_steps_keep_known_amounts_across_session_and_rollup(self):
        self.initialize("pi")
        stamp = "2026-12-24T00:00:00Z"
        def assistant(n):
            return pi_transcript.convert(dict(id=str(n), type="message", timestamp=stamp,
                message=dict(role="assistant", model="local", provider="fixture", content=[text("test")],
                             **self.counts(n))), self.trace, None)

        rows = [assistant(1), assistant(2), assistant(0)]
        pricing = offline_usage.prices()
        totals = offline_usage.summarize(rows, pricing)
        self.assertIsNone(totals["total_tokens"])
        self.assertEqual((totals["steps_without_usage"], totals["incomplete_steps"]), (1, 1))
        self.assertEqual((totals["known_usage"]["input_tokens"], totals["known_usage"]["output_tokens"]), (33, 9))
        old = [dict(type="assistant", timestamp=stamp, message=dict(id="legacy", model="claude-opus-5-6",
                    role="assistant", content="ok", usage=dict(input_tokens=50, output_tokens=10)))]
        def session(name, records):
            manifest = dict(session_id=name)
            return manifest, metrics.session(manifest, records, [], pricing, str)
        before = session("legacy", old)
        after = session("pi", rows)
        all_work = metrics.rollup([before, after], pricing)["totals"]
        self.assertEqual(all_work["input_tokens"], 83)
        self.assertEqual(all_work["missing_counts"]["input_tokens"], 1)
        self.assertEqual(all_work["usd"], before[1]["totals"]["usd"])
        self.assertEqual(all_work["unpriced_calls"], 3)
        self.assertIsNone(after[1]["totals"]["usd"])

    def test_pi_reopens_running_and_settled_cuts(self):
        self.exercise("pi")

    def test_foreign_or_rewritten_checkpoints_never_select_a_transcript(self):
        self.initialize("opencode")
        self.operation("prompt", "hello")
        with self.assertRaises(Problem):
            transcript.describe("pi", self.trace, self.cwd, self.state)
        with self.assertRaises(Problem):
            transcript.describe(self.client, self.trace, self.state, self.state)
        for n in (0, -1, 3):
            with self.assertRaises(Problem):
                self.inspect(n)
        changed = json.loads(self.path.read_bytes())
        changed["transcript"][0]["bytes"] += 1
        with self.assertRaisesRegex(Problem, "inconsistent"):
            transcript.replay(self.store, changed)
        changed = json.loads(self.path.read_bytes())
        changed["native"]["id"] = "ses_other"
        with self.assertRaisesRegex(Problem, "inconsistent"):
            transcript.replay(self.store, changed)
        continuity.persist(self.host, dict(self.public, thread=str(uuid.uuid4())))
        with self.assertRaises(Problem):
            self.inspect(1)

    def test_exact_duplicate_and_torn_append_keep_the_first_cut_unchanged(self):
        self.initialize("opencode")
        self.operation("prompt", "first")
        record = json.loads(self.path.read_bytes())
        path = transcript.source(self.store, record)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        raw = path.read_bytes()
        self.assertNotIn(b"omit-", raw)
        original, final = record["transcript"]
        # Replay the same verified terminal snapshot after an interrupted source append.
        record.update(pending=record["last"], state="pending", transcript=[original])
        binding = continuity.Binding(self.path, record)
        path.write_bytes(raw[:-7])
        for _ in range(2):
            answer = transcript.capture(binding, record["checkpoint"], self.entries, active=False)
            self.assertEqual(answer, final)
            self.assertEqual(path.read_bytes(), raw)
        self.assertEqual(len(binding.record["transcript"]), 2)
        changed = deepcopy(self.entries)
        changed[-2]["content"] = [text("changed")]
        with self.assertRaises(Problem):
            transcript.capture(binding, record["checkpoint"], changed, active=False)
        self.assertEqual(path.read_bytes(), raw)
        path.write_bytes(raw[:-1] + b"?")
        with self.assertRaisesRegex(Problem, "changed OpenCode transcript prefix"):
            opencode_transcript.append(path, self.trace, record["checkpoint"], self.entries, original, active=False)
        self.assertEqual(path.read_bytes()[-1:], b"?")

    def test_capture_failure_does_not_dispatch_again_or_claim_a_complete_cut(self):
        self.initialize("opencode")
        self.operation("prompt", "first")
        binding = continuity.Binding(self.path, json.loads(self.path.read_bytes()))
        saved = self.inspect()["id"]
        pending = binding.begin("compact")
        recorder = transcript.Recorder(binding)
        with patch.object(opencode_transcript, "append", side_effect=OSError) as append:
            recorder({"count": 10}, [], active=False)
            recorder({"count": 10}, [], active=False)
        self.assertEqual(append.call_count, 1)
        self.assertTrue(recorder.gap)
        self.assertEqual(pending, binding.record["pending"])
        binding.finish(dict(count=10), continuity.Observation(compacted=True))
        with self.assertRaisesRegex(Problem, "gap"):
            transcript.replay(self.store, binding.record)
        old, _ = transcript.replay(self.store, binding.record, 2)
        self.assertEqual(old["id"], saved)

    def test_pi_branch_relative_edits_and_retained_tail(self):
        record = dict(trace=self.trace, native=dict(id=self.header["id"]), cwd="/lab/a")
        entries = [
            dict(type="message", id="sys", parentId=None, message=dict(role="system", content="old rules")),
            dict(type="message", id="u", parentId="sys", message=dict(role="user", content="old question")),
            dict(type="message", id="a", parentId="u", message=dict(role="assistant", content=[text("discarded A")])),
            dict(type="branch_summary", id="b", parentId="u", fromId="a", summary="branch B summary"),
            dict(type="message", id="kept", parentId="b", message=dict(role="assistant", content=[text("answer")])),
            dict(type="compaction", id="c", parentId="kept", summary="condensed", firstKeptEntryId="kept",
                 systemMessage=dict(role="system", content="new rules", tools=["bash"])),
            dict(type="context_edit", id="e", parentId="c", targetId="kept", replacement=dict(content="edited")),
            dict(type="context_edit", id="drop", parentId="e", targetId="kept", replacement=None),
        ]
        raw = lines([self.header, *entries])
        def view(leaf):
            return pi_transcript.read(raw, record, leaf)
        self.assertIn("discarded A", str(view("drop").history))
        self.assertIn("discarded A", str(view("a").context))
        self.assertNotIn("discarded A", str(view("b").context))
        self.assertIn("branch B summary", str(view("b").context))
        self.assertNotIn("branch B summary", str(view("c").context))
        self.assertIn("answer", str(view("c").context))
        self.assertNotIn("answer", str(view("e").context))
        self.assertIn("edited", str(view("e").context))
        self.assertNotIn("edited", str(view("drop").context))
        self.assertNotEqual(view("b").context[0]["sha256"], view("c").context[0]["sha256"])
        self.assertNotIn("new rules", str(view("c")))
        entries[5]["firstKeptEntryId"] = "c"
        none = pi_transcript.read(lines([self.header, *entries]), record, "c")
        self.assertNotIn("answer", str(none.context))
        entries[5]["firstKeptEntryId"] = "a"
        with self.assertRaisesRegex(Problem, "retained range"):
            pi_transcript.read(lines([self.header, *entries]), record, "c")
        with self.assertRaisesRegex(Problem, "unknown Pi leaf"):
            view("missing")

    def test_pi_edits_replace_the_content_of_any_role(self):
        # session-manager.ts of the pinned release: a replacement is {"content": text or blocks}, or null.
        record = dict(trace=self.trace, native=dict(id=self.header["id"]), cwd="/lab/a")
        call = dict(type="toolCall", id="call", name="bash", arguments=dict(command="inspect"))
        entries = [
            dict(type="message", id="u", parentId=None, message=dict(role="user", content=[text("original")])),
            dict(type="message", id="a", parentId="u", message=dict(role="assistant", content=[text("original"), call])),
            dict(type="message", id="r", parentId="a", message=dict(role="toolResult", toolCallId="call",
                                                                     content=[text("original")], isError=False))]
        for target in entries:
            for content in ("edited", [text("edited")]):
                change = dict(type="context_edit", id="e", parentId="r", targetId=target["id"], replacement=dict(content=content))
                view = pi_transcript.read(lines([self.header, *entries, change]), record, "e")
                self.assertEqual((str(view.context).count("original"), str(view.context).count("edited")), (2, 1))
                self.assertEqual((str(view.history).count("original"), str(view.history).count("edited")), (3, 0))

    def test_pi_context_has_only_the_newest_summary(self):
        record = dict(trace=self.trace, native=dict(id=self.header["id"]), cwd="/lab/a")
        user = lambda name, parent: dict(type="message", id=name, parentId=parent, message=dict(role="user", content=name))
        entries = [
            user("early", None), user("kept", "early"),
            dict(type="compaction", id="c1", parentId="kept", summary="older summary", firstKeptEntryId="kept",
                 systemMessage=dict(role="system", content="old rules")),
            user("later", "c1"),
            dict(type="compaction", id="c2", parentId="later", summary="newest summary", firstKeptEntryId="kept")]
        view = pi_transcript.read(lines([self.header, *entries]), record, "c2")
        self.assertEqual([r.get("summary") or r["message"]["content"] for r in view.context], ["newest summary", "kept", "later"])
        self.assertEqual(sum(r.get("subtype") == "compact_boundary" for r in view.history), 2)
        entries.append(dict(type="custom_message", id="x", parentId="c2", customType="other", content="from an extension"))
        with self.assertRaisesRegex(Problem, "unsupported Pi"):
            pi_transcript.read(lines([self.header, *entries]), record, "x")

    def test_scripted_opencode_keeps_the_latest_exchange_across_compaction_and_restart(self):
        # Each execute opens the saved session afresh. Inspect what goes to
        # the model as well as the independent reader's projection of it.
        self.enterContext(patch.object(scripted, "STORE", self.cwd / "fixture.json"))
        scripted.save(dict(info=self.info, messages=[], inbox=[]))
        requests = []

        def model(messages):
            requests.append(deepcopy(messages))
            last = messages[-1]["content"]
            if last.startswith("Summarize the conversation"):
                return dict(content="## Work State\nsummary-" + str(len(requests)))
            if messages[-1]["role"] == "tool":
                return dict(content="reply-" + last)
            return dict(tool_calls=[dict(id="call-" + last, function=dict(name="shell",
                         arguments=json.dumps(dict(command="inspect-" + last))))])

        def shell(args, **identity):
            return dict(role="tool", content="output-" + args["command"])

        self.enterContext(patch.object(scripted, "model", model))
        self.enterContext(patch.object(scripted, "shell", shell))
        scripted.execute(dict(id="msg_one", text="older"), False)
        single, kept = scripted.opencode_context(scripted.snapshot()["messages"], True)
        self.assertIsNone(kept)
        self.assertIn("reply-output-inspect-older", str(single))
        scripted.execute(dict(id="msg_two", text="latest"), False)
        scripted.execute(dict(id="msg_c", text=""), True)
        compacted = scripted.snapshot()["messages"]
        self.assertEqual(compacted[-2].get("metadata", {}).get("keepID"), "msg_two")
        # The summary covers the kept exchange too. OpenCode leaves it out only if the request would not fit.
        self.assertIn("reply-output-inspect-older", str(requests[-1]))
        self.assertIn("reply-output-inspect-latest", str(requests[-1]))
        scripted.execute(dict(id="msg_three", text="resume"), False)
        request = str(requests[-2])
        saved = scripted.snapshot()["messages"]
        self.assertEqual(saved[:len(compacted)], compacted)
        view = opencode_transcript.read(lines(opencode_transcript.project(saved, self.trace)), self.trace)
        self.assertEqual((len(view.history), len(view.context)), (13, 9))
        for content in (request, str(view.context)):
            self.assertIn("summary-5", content)
            self.assertIn("reply-output-inspect-latest", content)
            self.assertIn("resume", content)
            self.assertNotIn("older", content)
        scripted.execute(dict(id="msg_c2"), True)
        self.assertIn("reply-output-inspect-latest", str(requests[-1]))
        self.assertIn("reply-output-inspect-resume", str(requests[-1]))
        scripted.execute(dict(id="msg_four", text="next"), False)
        self.assertIn("reply-output-inspect-resume", str(requests[-2]))
        self.assertNotIn("latest", str(requests[-2]))
        self.assertNotIn("summary-5", str(requests[-2]))
        with self.assertRaisesRegex(Problem, "missing retained"):
            scripted.opencode_context([dict(type="compaction", status="completed", summary="ok",
                                            metadata=dict(keepID="missing"))], False)

    # guards: esc-7cdd9a4125c14f88adbe77a7c7e4a98e
    def test_opencode_projection_keeps_replies_across_continuation_notices(self):
        # Ownership is checked before projection. Give the user and the notice identical invented text.
        self.client = "opencode"
        prompt = dict(id="u", type="user", text="Continue.")
        notice = dict(prompt, id="n", type="synthetic")
        answer = dict(id="a2", type="assistant", model=self.info["model"], content=[text("done")],
                      finish="stop", **self.counts(2))
        for content, finish in [([], "stop"), ([text("part")], "length")]:
            with self.subTest(finish=finish):
                first = dict(answer, id="a1", content=content, finish=finish, **self.counts(1))
                rows = opencode_transcript.project([prompt, first, notice, answer], self.trace)
                self.assertEqual([(row["type"], row["message"]["content"]) for row in rows],
                                 [("user", "Continue."), ("assistant", content), ("assistant", [text("done")])])
                self.assertEqual(rows[1]["message"].get("stop_reason"), "length" if finish == "length" else None)
                self.assertEqual(rows[2]["parentUuid"], rows[1]["uuid"])
                self.assertEqual([r["message"]["usage"]["input_tokens"] for r in rows[1:]], [11, 22])
        with self.assertRaisesRegex(ValueError, "unsupported OpenCode transcript message"):
            opencode_transcript.project([prompt, dict(notice, type="unknown"), answer], self.trace)

    def test_opencode_context_keeps_the_messages_beside_the_summary(self):
        # With two exchanges, OpenCode keeps the newest one word for word and refers to its first message.
        reply = lambda name: dict(id=name, type="assistant", content=[text(name)], time=dict(created=2, completed=3))
        idle = lambda name: dict(id=name, type="idle")
        compact = dict(id="c", type="compaction", status="completed", summary="condensed", time=dict(created=4))
        before = [dict(id="u1", type="user", text="u1"), reply("a1"), idle("i1"), dict(id="u2", type="user", text="u2"), reply("a2"), idle("i2")]
        after = [idle("i3"), dict(id="u3", type="user", text="u3")]

        def view(metadata):
            rows = opencode_transcript.project([*before, dict(compact, **metadata), *after], self.trace)
            found = opencode_transcript.read(lines(rows), self.trace)
            self.assertEqual(len(found.history), 6)
            self.assertFalse(any("condensed" in str(r) or "kept" in r for r in found.history))
            return [r.get("summary") or opencode_transcript.tr.text(r["message"]["content"]) for r in found.context]

        self.assertEqual(view({}), ["condensed", "u3"])
        self.assertEqual(view(dict(metadata=dict(keepID="u2"))), ["condensed", "u2", "a2", "u3"])
        self.assertEqual(view(dict(metadata=dict(keepID="a2"))), ["condensed", "a2", "u3"])
        for wrong in ("missing", "c"):
            with self.assertRaisesRegex(Problem, "retained range"):
                view(dict(metadata=dict(keepID=wrong)))

    def test_pi_rpc_ahead_of_disk_cannot_create_a_cut(self):
        self.initialize("pi")
        binding = continuity.Binding(self.path, json.loads(self.path.read_bytes()))
        binding.identify(dict(id=self.header["id"], file=str(self.file)), None)
        binding.begin("prompt", "test")
        user = dict(type="message", id="u", parentId=None, message=dict(role="user", content="test"))
        self.file.write_bytes(lines([self.header]))
        live = dict(entries=[user], leafId="u")
        with self.assertRaisesRegex(Problem, "disk and RPC disagree"):
            transcript.capture(binding, {}, live, active=True)
        self.assertNotIn("transcript", binding.record)
        self.file.write_bytes(lines([self.header, user])[:-1])
        with self.assertRaisesRegex(Problem, "partial"):
            transcript.capture(binding, {}, live, active=True)
        self.assertNotIn("transcript", binding.record)


if __name__ == "__main__":
    unittest.main()
