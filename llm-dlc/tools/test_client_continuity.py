"""Offline replays of synthetic OpenCode messages, durable events and Pi v3/RPC records."""
import json
import secrets
import tempfile
import time
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from factory.base.problem import Problem
from factory.clients import continuity, opencode_client as oc, opencode_messages as pages, pi_client as pi
from factory.clients.trial_transport import OpenCode, Pi, opencode_worker, reconcile
from cache_files import sha256


class MessageReplay(unittest.TestCase):
    def setUp(self):
        self.model = dict(id="local", providerID="fixture", variant="default")
        self.info = dict(id="ses_trial", projectID="p", location=dict(directory="/a"), agent="build",
                         time=dict(created=1), model=self.model)
        self.native = oc.identity(self.info, "/a")
        self.base = pages.verify(self.native, self.info, [], [])
        self.pending = dict(operation="prompt", message="msg_u", promptSha256=sha256(b"task"))
        self.info["time"]["busy"] = 2
        self.user = dict(id="msg_u", type="user", text="task")
        self.state = dict(status="running", input=dict(command="true"), metadata={})
        self.tool = dict(type="tool", name="shell", id="call", state=self.state)
        self.step = dict(type="assistant", id="msg_call", agent="build", model=self.model,
                         content=[self.tool], time=dict(created=3))
        self.reply = dict(type="assistant", id="msg_a", agent="build", model=self.model, finish="stop",
                          time=dict(created=5, completed=6), content=[dict(type="text", text="Done")])
        self.idle = dict(id="msg_end", type="idle", outcome="succeeded", time=dict(created=7))

    def read(self, *messages, **options):
        args = dict(info=self.info, messages=list(messages), inbox=[])
        return pages.observe(self.native, self.base, self.pending, **{**args, **options})

    def finish(self):
        self.info.update(outcome="succeeded", time=dict(created=1, busy=2, idle=7))

    def test_mutable_tool_extends_the_cut_but_cannot_replace_it(self):
        cut, running = self.read(self.user, self.step)
        self.assertEqual((cut["count"], running.call, running.command, running.finished), (1, "call", "true", False))
        self.state["metadata"] = {"shellID": "assigned later"}
        self.assertEqual(self.read(self.user, self.step, cut=cut)[0], cut)
        self.state.update(status="completed", metadata=dict(status="completed", exit=0))
        self.assertIsNone(self.read(self.user, self.step, cut=cut)[0])
        self.step.update(finish="tool-calls", time=dict(created=3, completed=4))
        self.assertIsNone(self.read(self.user, self.step, self.reply, cut=cut)[1].reply)
        self.finish()
        settled = [self.user, self.step, self.reply, self.idle]
        checkpoint, observation = self.read(*settled, cut=cut)
        self.assertEqual(observation, continuity.Observation("call", True, "Done", command="true"))
        self.assertEqual(checkpoint, pages.verify(self.native, self.info, settled, [], checkpoint))
        for item, change in [(self.tool, {"id": "other"}), (self.state, {"input": dict(command="false")}),
                             (self.step, {"id": "msg_other"}), (self.user, {"text": "different"}),
                             (self.state, {"metadata": dict(status="completed", exit=1)}),
                             (self.info["time"], {"busy": 3})]:
            with patch.dict(item, change), self.assertRaises(Problem):
                self.read(*settled, cut=cut)
        with self.assertRaisesRegex(Problem, "lost"):
            self.read(self.user, self.reply, self.idle, cut=cut)
        with self.assertRaisesRegex(Problem, "activity"):
            pages.verify(self.native, self.info, [self.user, self.reply, self.idle], [], checkpoint)

    def test_calls_of_one_message_can_all_still_be_streaming(self):
        """The chat protocol completes them together at the end of the message."""
        started = dict(self.state)
        waiting = dict(status="streaming", input="")
        calls = [dict(self.tool, id=name, state=dict(waiting)) for name in ("call", "b", "c")]
        self.step["content"] = calls
        args = self.user, self.step
        self.assertEqual(self.read(*args, managed=True), (None, continuity.Observation()))
        cut = None
        for i, tool in enumerate(calls, 1):
            tool["state"] = dict(started)
            cut, active = self.read(*args, cut=cut, managed=True)
            self.assertEqual([call for call, _ in active.running], ["call", "b", "c"][:i])
        calls[0]["state"] = dict(waiting)
        with self.assertRaises(Problem):
            self.read(*args, managed=True)

    def test_a_stop_is_told_from_a_failure_in_both_clients(self):
        result = lambda **state: pages.shell_result(dict(self.tool, state=state)).status
        self.assertEqual(result(status="error", input={}, error=dict(type="aborted", message="Tool execution interrupted")),
                         "cancelled")  # it had not begun
        self.assertEqual(result(status="error", input={}, error=dict(type="tool.execution", message="not allowed")), "failed")
        for ending, expected in (("Command aborted", "cancelled"), ("Operation aborted", "cancelled"),
                                 ("half a line\n\nCommand aborted", "cancelled"),
                                 ("Command aborted\n\nCommand exited with code 1", "failed")):
            message = dict(isError=True, content=[dict(type="text", text=ending)])
            self.assertEqual(pi.tool_status(message), expected)
            self.assertEqual(pi.tool_status(dict(message, isError=False)), "completed")

    # guards: esc-7cdd9a4125c14f88adbe77a7c7e4a98e
    def test_opencode_goes_on_by_itself_after_a_cut_an_empty_or_a_failed_step(self):
        """runner/llm.ts adds a message of its own. After a provider error runner/step.ts starts the step over or takes a new one."""
        def step(number, said, finish="stop", **fields):
            return dict(self.reply, id=f"msg_try{number}", finish=finish, content=[dict(type="text", text=said)], **fields)

        def added(number, kind):
            return dict(id=f"msg_added{number}", type="synthetic", text=pages.CONTINUED[kind], time=dict(created=5))

        self.finish()
        busy = step(1, "half", "error", error=dict(type="provider.unknown", message="overloaded", status=529))
        for rows, reply in (([step(1, " "), added(1, "empty"), step(2, "done")], "done"),
                            ([step(1, "one ", "length"), added(1, "length"), step(2, "two")], "one two"),
                            ([busy, step(2, "done")], "done")):
            for end in range(1, len(rows)):  # nothing counts as the end before the idle row
                seen = self.read(self.user, *rows[:end], managed=True, on_failure=self.fail)
                self.assertEqual(seen, (None, continuity.Observation()))
            self.assertEqual(self.read(self.user, *rows, self.idle, managed=True)[1].reply, reply)
        waiting = dict(self.reply, id="msg_try1", content=[], time=dict(created=5), finish=None,
                       retry=dict(attempt=2, at=6, error=busy["error"]))  # nothing had arrived, the same step starts over
        self.assertEqual(self.read(self.user, waiting, managed=True, on_failure=self.fail), (None, continuity.Observation()))
        self.assertEqual(self.read(self.user, step(1, "done"), self.idle, managed=True)[1].reply, "done")
        for rows in ([step(1, " "), added(1, "length"), step(2, "done")], [step(1, " "), step(2, "done")],
                     [step(1, "done"), added(1, "empty"), step(2, "more")],
                     [step(1, " "), dict(added(1, "empty"), text="Go on."), step(2, "done")]):
            with self.assertRaisesRegex(Problem, "unowned"):
                self.read(self.user, *rows, self.idle, managed=True)
        tries = [step(1, ""), added(1, "empty"), step(2, ""), added(2, "empty"), step(3, "")]
        with (patch.dict(self.idle, outcome="failed", error=dict(type="empty-response", message="still empty")),
              patch.dict(self.info, outcome="failed"), self.assertRaises(continuity.ClientFailure) as caught):
            self.read(self.user, *tries, self.idle, managed=True)
        self.assertEqual(caught.exception.subtype, "error_no_result")
        with self.assertRaises(continuity.ClientFailure):  # a filtered reply ends the turn without an error
            self.read(self.user, step(1, "I can", "content-filter"), self.idle, managed=True)

    def test_each_sibling_binds_its_input_and_a_refusal_can_have_no_command(self):
        second = dict(self.tool, id="other", state=dict(status="running", input=dict(command="false")))
        self.step["content"].append(second)
        args = self.user, self.step
        with self.assertRaises(Problem):
            self.read(*args)  # the original two-cycle trial
        cut, active = self.read(*args, managed=True)
        self.assertEqual(active.running, (("call", "true"), ("other", "false")))
        for obj, change in ((second, dict(id="call")), (second["state"], dict(input=dict(command="true")))):
            with patch.dict(obj, change), self.assertRaises(Problem):
                self.read(*args, cut=cut, managed=True)
        second["state"].update(status="error", error=dict(message="not allowed"))
        self.state.update(status="completed", metadata=dict(status="completed", exit=0))
        self.step.update(finish="tool-calls", time=dict(created=3, completed=4))
        self.finish()
        _, result = self.read(*args, self.reply, self.idle, cut=cut, managed=True)
        self.assertEqual(result.results, (continuity.ToolResult("call", "completed", 0),
                                         continuity.ToolResult("other", "failed")))
        second["state"]["input"] = {}
        with self.assertRaises(Problem):
            self.read(*args, self.reply, self.idle, cut=cut, managed=True)
        _, refused = self.read(*args, self.reply, self.idle, managed=True)
        self.assertEqual((refused.results, refused.reply), (result.results, "Done"))

    def test_a_new_day_and_a_staged_revert_before_the_prompt(self):
        day = dict(id="msg_day", type="system", text="Today's date is now: Fri Dec 25 2026",
                   metadata=dict(notice="instructions"))
        queued = dict(id="msg_u", type="user", sessionID="ses_trial")
        self.assertEqual(self.read(day, inbox=[queued]), (None, continuity.Observation()))
        self.assertEqual(self.read(day, self.user, self.step)[0]["count"], 2)
        self.finish()
        self.assertEqual(self.read(day, self.user, self.reply, self.idle)[1].reply, "Done")
        with self.assertRaisesRegex(Problem, "delivery"):
            self.read(dict(day, metadata={}), self.user, self.reply, self.idle)
        with self.assertRaisesRegex(Problem, "drop messages"):
            pages.verify(self.native, dict(self.info, revert=dict(messageID="msg_u")), [], [])

    def test_quiescence_is_not_a_reply_or_a_delivery(self):
        queued = dict(id="msg_u", type="user", sessionID="ses_trial")
        self.assertEqual(self.read(inbox=[queued]), (None, continuity.Observation()))
        with self.assertRaises(Problem):
            self.read(inbox=[dict(queued, id="msg_other")])
        self.finish()
        good = [self.user, self.reply, self.idle]
        for invalid in (good[1:], [self.user, self.idle], good+good, [*good, self.reply],
                        [self.user, dict(self.reply, finish="length"), self.idle],
                        [self.user, self.reply, dict(self.idle, outcome="interrupted")],
                        [self.user, dict(self.reply, model=dict(self.model, variant="other")), self.idle]):
            with self.assertRaises(Problem):
                self.read(*invalid)
        for kind in ("skill", "shell", "synthetic", "location-switched", "user", "model-switched", "agent-switched"):
            with self.assertRaises(Problem):
                self.read(self.user, dict(type=kind, id="msg_extra"), self.reply, self.idle)
        with self.assertRaises(Problem):
            self.read(*good, inbox=[queued])
        for change in (dict(outcome="failed"), dict(time=dict(created=1, busy=2, idle=3))):
            with self.assertRaises(Problem):
                self.read(*good, info=dict(self.info, **change))

    def test_compaction_has_its_own_message_and_terminal_marker(self):
        self.pending["operation"] = "compact"
        summary = dict(id="msg_u", type="compaction", reason="manual", status="completed", summary="Done")
        self.assertFalse(self.read(summary)[1].compacted)
        self.finish()
        self.assertTrue(self.read(summary, self.idle)[1].compacted)
        for change in (dict(reason="auto"), dict(id="msg_other"), dict(status="failed"), dict(summary="")):
            with self.assertRaises(Problem):
                self.read(dict(summary, **change), self.idle)

    def test_a_row_that_finishes_between_two_pages_is_read_again(self):
        # From a run of OpenCode 2.6.7: the compaction ended after the first page had left. It always offers another page.
        running = dict(id="msg_c", type="compaction", status="running")
        ended = [dict(running, status="completed"), dict(id="msg_i", type="idle")]
        rows = [running]

        def read(path, *, page):
            at = 0 if "order=asc" in path else [r["id"] for r in rows].index(path.rsplit("=", 1)[1]) + 1
            answer = rows[at:]
            rows[:] = ended
            return dict(data=answer, cursor={"next": answer[-1]["id"]} if answer else {})

        self.assertEqual(pages.pages(read, "message"), [running, ended[1]])
        rows[:] = [running]
        self.assertEqual(pages.settled(read, "message"), ended)

    def test_rereading_pages_requires_append_only_history_within_the_deadline(self):
        first = [dict(id="msg_one")]
        for changed in ([], [dict(id="msg_other")]):
            with patch.object(pages, "pages", side_effect=[first, changed]), self.assertRaisesRegex(Problem, "history changed"):
                pages.settled(None, "message")
        with (patch.object(pages.time, "monotonic", side_effect=[1, 2]),
              patch.object(pages, "pages", side_effect=[first, [*first, dict(id="msg_two")]]),
              self.assertRaises(continuity.ClientFailure) as failure):
            pages.settled(None, "message", deadline=2)
        self.assertEqual(failure.exception.subtype, "error_timeout")
        with patch.object(pages.time, "monotonic", side_effect=[1, 2]):
            seen = []
            def read(path, *, page):
                seen.append(path)
                return dict(data=first, cursor={"next": "next"})

            with self.assertRaises(continuity.ClientFailure):
                pages.pages(read, "message", deadline=2)
            self.assertEqual(len(seen), 1)

    def test_cursor_is_opaque_and_a_loop_is_an_error(self):
        calls = []

        def read(path, *, page):
            calls.append(path)
            return dict(data=[self.user], cursor={"next": "a/+"} if len(calls) == 1 else {})

        self.assertEqual(pages.pages(read, "message"), [self.user, self.user])
        self.assertEqual(calls, ["message?order=asc", "message?cursor=a%2F%2B"])
        with self.assertRaisesRegex(Problem, "pagination"):
            pages.pages(lambda *a, **kw: dict(data=[self.user], cursor={"next": "same"}), "message")


class Continuity(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.trace = str(uuid.uuid4())

    def lock(self, **options):
        given = dict(client="opencode", cwd=self.root, profile=self.root, build="synthetic")
        return continuity.locked(self.root, self.trace, **{**given, **options})

    def test_only_an_explicit_fresh_launch_can_create(self):
        with self.assertRaises(Problem), self.lock():
            self.fail()
        with self.lock(fresh=True) as bound:
            self.assertEqual(bound.path.stat().st_mode & 0o777, 0o600)
            with self.assertRaisesRegex(Problem, "already in use"), self.lock():
                self.fail()
        for options in ({}, {"fresh": True}):
            with self.assertRaises(Problem), self.lock(**options):
                self.fail()
        bound.path.write_bytes(b"{")
        with self.assertRaisesRegex(Problem, "invalid binding"), self.lock():
            self.fail()

    def test_retry_cannot_steal_a_pending_attempt(self):
        with self.lock(fresh=True) as bound:
            bound.identify({"id": "ses_a"}, {"seq": 2})
        other = self.root / "other"
        other.mkdir()
        for changed in (dict(build="other"), dict(cwd=other), dict(profile=other), dict(client="pi")):
            with self.assertRaisesRegex(Problem, "selection"), self.lock(**changed):
                self.fail()
        with self.lock() as bound:
            before = bound.path.read_bytes()
            with patch("factory.clients.continuity.os.fsync", side_effect=OSError("failed sync")):
                with self.assertRaises(OSError):
                    bound.begin("prompt", "never sent")
            self.assertEqual(bound.path.read_bytes(), before)
            self.assertFalse(list(self.root.glob(".pending-*")))
            first = bound.begin("prompt", "same")
            bound.finish({"seq": 7}, continuity.Observation(reply="done"))
            second = bound.begin("prompt", "same")
            self.assertNotEqual(first["message"], second["message"])
            self.assertNotEqual(first["attempt"], second["attempt"])
            self.assertEqual(first["promptSha256"], second["promptSha256"])
            self.assertEqual(json.loads(bound.path.read_bytes())["pending"], second)
            with self.assertRaises(Problem):
                bound.finish({"seq": 9}, continuity.Observation(call="call", reply="done"))
        with self.assertRaisesRegex(Problem, "reconciliation"), self.lock():
            self.fail()
        with self.lock(recover=second["attempt"]) as recovering:
            with self.assertRaisesRegex(Problem, "cannot start OpenCode"), opencode_worker([], recovering, {}):
                self.fail()
        settings = dict(client="opencode", cwd=self.root, profile=self.root, build="synthetic")
        with self.assertRaisesRegex(Problem, "wrong pending"):
            reconcile(self.root, self.trace, first["attempt"], **settings)
        with self.assertRaisesRegex(Problem, "no terminal evidence"):
            reconcile(self.root, self.trace, second["attempt"], **settings)
        bound.path.with_suffix(".terminal").write_text('{"bound":"stale"}')
        with self.assertRaisesRegex(Problem, "stale terminal"):
            reconcile(self.root, self.trace, second["attempt"], **settings)
        self.assertEqual(json.loads(bound.path.read_bytes())["pending"], second)

    def test_pi_prefix_cursor_and_selected_path_are_distinct_checks(self):
        path = self.root / "one.jsonl"
        state = dict(sessionId="custom", sessionFile=str(path))
        native = pi.identity(state, self.root)
        header = dict(type="session", version=3, id="custom", cwd=str(self.root), timestamp="2026-01-01")
        entries = [dict(id="a", parentId=None), dict(id="b", parentId="a")]
        live = dict(entries=entries, leafId="b")
        raw = "".join(json.dumps(row) + "\r\n" for row in [header, *entries]).encode()
        path.write_bytes(raw)
        checkpoint, added = pi.history(native, self.root, live=live)
        self.assertEqual((added, checkpoint["branch"]), (entries, ["a", "b"]))
        pi.history(native, self.root, checkpoint)
        for bad in (b"", raw[:-1], raw.replace(b"01-01", b"01-02"), raw + b'{"id":"c","parentId":"a"}\n'):
            path.write_bytes(bad)
            with self.assertRaises(Problem):
                pi.history(native, self.root, checkpoint)
        path.write_bytes(raw)
        for wrong in (dict(live, leafId="a"), dict(live, entries=entries[:-1]), dict(live, leafId="missing")):
            with self.assertRaises(Problem):
                pi.history(native, self.root, checkpoint, live=wrong)
        sibling = dict(id="c", parentId="a")
        path.write_bytes(raw + json.dumps(sibling).encode() + b"\n")
        with self.assertRaisesRegex(Problem, "changed branch before resume"):
            pi.history(native, self.root, checkpoint)
        with self.assertRaisesRegex(Problem, "branch"):
            pi.history(native, self.root, checkpoint, live=dict(entries=entries+[sibling], leafId="c"))
        path.unlink()
        with self.assertRaises(Problem):
            pi.history(native, self.root, checkpoint)

    def test_pi_needs_the_new_final_reply_after_settlement(self):
        prompt = dict(role="user", content="review")
        reply = dict(role="assistant", provider="fixture", model="local", stopReason="stop",
                     content=[dict(type="text", text="OK")])
        pending = dict(operation="prompt", promptSha256=sha256(b"review"))
        events = [dict(type="message_end", message=reply), dict(type="agent_end")]
        entries = [dict(type="message", message=m) for m in (prompt, reply)]
        self.assertIsNone(pi.observe(entries, pending, events).reply)
        events.append(dict(type="agent_settled", aborted=False))
        self.assertEqual(pi.observe(entries, pending, events).reply, "OK")
        for bad in (entries[:1], entries[1:], entries*2, entries+[dict(type="message", message=dict(reply, stopReason="length"))]):
            with self.assertRaises(Problem):
                pi.observe(bad, pending, events)
        events[-1]["aborted"] = True
        with self.assertRaises(Problem):
            pi.observe(entries, pending, events)

    def test_opencode_startup_is_bounded_and_matches_the_local_listener(self):
        def start(data, deadline=10):
            with tempfile.TemporaryFile() as stream:
                stream.write(data)
                stream.seek(0)
                return OpenCode.from_startup(stream, 9000, None, time.monotonic() + deadline)

        first = b"server listening on http://127.0.0.1:9000\r\n"
        value = secrets.token_urlsafe(32).encode()
        second = b"server password " + value + b"\n"
        self.assertEqual(start(first + second).port, 9000)
        for bad in (b"", first, second, second + first, first * 2 + second,
                    first.replace(b"9000", b"9001") + second, first + second[:-2] + b"\n", first + second[:-1]):
            with self.assertRaises(Problem) as error:
                start(bad)
            self.assertNotIn(value.decode(), str(error.exception))
        with self.assertRaisesRegex(Problem, "timeout"):
            start(first + second, deadline=-1)

    def test_pi_rpc_reads_utf8_across_chunks_and_splits_only_on_lf(self):
        stream = Pi(None, None)
        data = '{"type":"a","line":"x\u2028é"}\r\n{"type":"b"}\n'.encode()
        split = data.index(b"\xc3")+1
        with patch("factory.clients.trial_transport.select.select", return_value=([0], [], [])), \
                patch("factory.clients.trial_transport.os.read", side_effect=[data[:split], data[split:]]):
            from types import SimpleNamespace
            stream.child = SimpleNamespace(stdout=SimpleNamespace(fileno=lambda: 0))
            self.assertEqual(stream.read(float("inf")), {"type": "a", "line": "x\u2028é"})
            self.assertEqual(stream.read(float("inf")), {"type": "b"})

    def test_refuse_a_model_fallback_and_changed_native_creation_evidence(self):
        model = dict(provider="fixture", id="local")
        state = dict(model=model, thinkingLevel="off", isStreaming=False, isCompacting=False, pendingMessageCount=0)
        record = dict(provider="fixture", model="local")
        pi.check_state(state, record)
        for key, value in [("model", dict(model, id="other")), ("thinkingLevel", "low"), ("pendingMessageCount", 1)]:
            with self.assertRaises(Problem):
                pi.check_state(dict(state, **{key: value}), record)
        info = dict(id="ses_one", location=dict(directory=str(self.root)), projectID="project", time=dict(created=42),
                    model=dict(providerID="fixture", id="local"))
        original = oc.identity(info, self.root)
        named = dict(info["model"], variant="default")
        self.assertEqual(oc.identity(dict(info, model=named), self.root), original)
        with self.assertRaisesRegex(Problem, "model"):
            oc.identity(dict(info, model=dict(named, variant="high")), self.root)
        for changed in (dict(projectID="another"), dict(time=dict(created=43))):
            self.assertNotEqual(oc.identity(dict(info, **changed), self.root), original)
        for wrong in (dict(parentID="ses_other"), dict(model=dict(providerID="other", id="local"))):
            with self.assertRaises(Problem):
                oc.identity(dict(info, **wrong), self.root)

    def test_pi_prompt_follows_the_saved_system_message(self):
        def said(role, **data):
            return dict(type="message", message=dict(role=role, **data))

        call = dict(type="toolCall", id="c", name="bash", arguments=dict(command="true"))
        model = dict(provider="fixture", model="local")
        entries = [dict(type="model_change"), said("system", content="", sections={}), said("user", content="review"),
                   said("assistant", **model, content=[call], stopReason="toolUse"),
                   said("toolResult", toolCallId="c", isError=False),
                   said("assistant", **model, content=[dict(type="text", text="OK")], stopReason="stop")]
        events = [dict(type="tool_execution_start", toolCallId="c", toolName="bash", args=call["arguments"]),
                  dict(type="message_end", message=entries[-1]["message"]), dict(type="agent_settled", aborted=False)]
        pending = dict(operation="prompt", promptSha256=sha256(b"review"))
        self.assertEqual(pi.observe(entries, pending, events), continuity.Observation("c", True, "OK", command="true"))
        with patch.dict(entries[4]["message"], isError=True):
            with self.assertRaisesRegex(Problem, "failed Pi tool"):
                pi.observe(entries, pending, events)
            self.assertEqual(pi.observe(entries, pending, events, managed=True).results,
                             (continuity.ToolResult("c", "failed"),))
        # A shell started over RPC and an extension's message are not the prompt's.
        for extra in (said("bashExecution", command="true"), dict(type="custom_message", content="more")):
            with self.assertRaisesRegex(Problem, "unexpected Pi input"):
                pi.observe(entries[:3] + [extra] + entries[3:], pending, events)
        compaction = [dict(type="compaction", summary="so far")]
        with self.assertRaisesRegex(Problem, "automatic Pi"):
            pi.observe(entries + compaction, pending, events)
        with self.assertRaisesRegex(Problem, "automatic Pi"):
            pi.observe(entries, pending, [dict(type="compaction_start"), *events])
        self.assertTrue(pi.observe(compaction, dict(operation="compact"), []).compacted)
        with self.assertRaisesRegex(Problem, "compaction"):
            pi.observe(entries + compaction, dict(operation="compact"), [])

    def test_opencode_success_can_hide_a_failed_shell_or_a_cut_off_reply(self):
        pending = dict(operation="prompt", message="msg_a", promptSha256=sha256(b"review"))
        model = dict(id="local", providerID="fixture")

        def event(kind, **data):
            return dict(type="session."+kind, data=data)

        def answer(step, text, finish="stop"):
            return [event("step.started", assistantMessageID=step, model=model),
                    event("text.ended", assistantMessageID=step, text=text),
                    event("step.ended", assistantMessageID=step, finish=finish)]

        def turn(*steps):
            return [event("inbox.enqueued", inboxID="msg_a", item=dict(type="user", payload=dict(text="review"))),
                    event("execution.started"), event("inbox.delivered", inboxID="msg_a"), *steps,
                    event("execution.succeeded")]

        def shell(**metadata):
            key = dict(assistantMessageID="msg_b", id="c")
            return [event("step.started", assistantMessageID="msg_b", model=model),
                    event("tool.input.started", name="shell", **key), event("tool.called", input={}, **key),
                    event("tool.success", metadata=metadata, **key),
                    event("step.ended", assistantMessageID="msg_b", finish="tool-calls")]

        good = turn(*shell(status="completed", exit=0), *answer("msg_c", "OK"))
        self.assertEqual(oc.observe(good, pending), continuity.Observation("c", True, "OK"))
        for metadata in (dict(status="running", shellID="s"), dict(status="completed", exit=1),
                         dict(status="completed", signal="SIGKILL"), dict(status="completed", exit=False), {}):
            with self.assertRaisesRegex(Problem, "shell"):
                oc.observe(turn(*shell(**metadata), *answer("msg_c", "OK")), pending)
        cut = turn(*answer("msg_b", "First half,", "length"), event("synthetic", text="Continue"),
                   *answer("msg_c", " second half."))
        with self.assertRaisesRegex(Problem, "incomplete"):
            oc.observe(cut, pending)
        # The step limit ends an execution on a tool call: there is no final reply to take.
        self.assertIsNone(oc.observe(turn(*answer("msg_b", "Next,", "tool-calls")), pending).reply)
        for kind in oc.OUTSIDE:
            with self.assertRaisesRegex(Problem, "outside"):
                oc.observe(good[:3] + [event(kind)] + good[3:], pending)
        with self.assertRaisesRegex(Problem, "competing"):
            oc.observe([good[1], good[0], *good[2:]], pending)

    def test_opencode_reconciles_the_inbox_id_and_one_execution(self):
        native = dict(id="ses_a", project="p", directory=str(self.root))
        pending = dict(operation="prompt", message="msg_a", promptSha256=sha256(b"review"))
        events = []

        def emit(kind, **data):
            seq = len(events)
            events.append(dict(type="session."+kind, id="evt_"+str(seq), data=dict(sessionID="ses_a", **data),
                               durable=dict(aggregateID="ses_a", seq=seq, version=1)))

        emit("created", projectID="p", location={"directory": str(self.root)})
        old, _ = oc.history(native, events)
        emit("inbox.enqueued", inboxID="msg_a", item=dict(type="user", payload=dict(text="review")))
        emit("execution.started")
        emit("inbox.delivered", inboxID="msg_a")
        emit("step.started", assistantMessageID="msg_b", model=dict(id="local", providerID="fixture"))
        emit("text.ended", assistantMessageID="msg_b", text="new reply")
        emit("step.ended", assistantMessageID="msg_b", finish="stop")
        self.assertIsNone(oc.observe(events[1:], pending).reply)
        emit("execution.succeeded")
        _, suffix = oc.history(native, events, old)
        self.assertEqual(oc.observe(suffix, pending).reply, "new reply")
        for bad in (dict(pending, message="msg_c"), dict(pending, promptSha256=sha256(b"different"))):
            with self.assertRaises(Problem):
                oc.observe(suffix, bad)
        for bad in (suffix[1:], suffix+suffix, suffix+[dict(type="session.execution.failed", data={})]):
            with self.assertRaises(Problem):
                oc.observe(bad, pending)
        for bad in (events + events[-1:], [dict(events[0], id="evt_other"), *suffix],
                    events + [dict(events[-1], data=dict(sessionID="child"))]):
            with self.assertRaises(Problem):
                oc.history(native, bad, old)


if __name__ == "__main__":
    unittest.main()
