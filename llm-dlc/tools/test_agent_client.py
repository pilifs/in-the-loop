#!/usr/bin/env python3
"""Tests for agent_client.py, the client boundary of a loop's turn, over a stand-in for Codex (codex_standin.py):
what a turn is started with, the stream it prints, the binding of a loop's session to Codex's thread, how each
way a turn can end is told, compaction through the app server, and the
check that Codex is given this checkout's instructions. Run: python3 llm-dlc/tools/test_agent_client.py"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
from factory.base import processes  # noqa: E402
from factory.clients import agent_client  # noqa: E402
from factory.clients import agy_client  # noqa: E402
from factory.clients import codex_standin  # noqa: E402

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from child_processes import ends_with, running, until  # noqa: E402

STANDIN = Path(codex_standin.__file__)


def price_of(path, prices=None):
    """What all model calls in a client's log cost, as the session metrics price them."""
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    reader = agent_client.agy_transcript if agent_client.agy_transcript.looks_like_agy(rows) else __import__("codex_rollout")
    return agent_client._price(reader.claude_view(rows), prices)


class Resolving(unittest.TestCase):
    def test_the_test_runner_guards_every_client_that_can_be_started_live(self):
        # lib/tools/test_costs.py puts these first on each test's PATH. A guard's name also empties AGENT_CLIENT_NAME there.
        from test_costs import GUARDS
        guards = {p.name for p in GUARDS.iterdir() if p.is_file() and os.access(p, os.X_OK)}
        self.assertEqual(set(agent_client.CLIENTS) - guards, set(), "give the new client a guard, a copy of the others")

    """Which model a client runs for the model a brief names."""

    def test_the_operators_equivalences_give_codex_its_model_and_claude_keeps_its_own(self):
        self.assertEqual(agent_client.resolve("codex", "claude-fable-5-2"), "gpt-6.3-astra")
        self.assertEqual(agent_client.resolve("codex", "claude-opus-5-6"), "gpt-6.2-sol")
        self.assertEqual(agent_client.resolve("codex", "claude-opus-5-5"), "gpt-6.2-sol")  # runs that already name it
        self.assertEqual(agent_client.resolve("codex", "gpt-6.1-terra"), "gpt-6.1-terra")
        self.assertEqual(agent_client.resolve("claude", "claude-opus-5-6"), "claude-opus-5-6")

    def test_a_model_nobody_mapped_is_refused_before_a_turn_and_says_what_is_mapped(self):
        for model in ("claude-sonnet-5-6", "claude-fable-5-1"):
            with self.assertRaises(agent_client.Problem) as e:
                agent_client.resolve("codex", model)
            self.assertIn("claude-fable-5-2, claude-opus-5-6", str(e.exception))
        with self.assertRaises(agent_client.Problem):
            agent_client.resolve("claude", "gpt-6.2-sol")
        with self.assertRaises(agent_client.Problem):
            agent_client.resolve("gemini", "claude-opus-5-6")

    def test_a_plan_carries_the_effort_asked_for_and_what_the_model_stands_for(self):
        self.assertEqual(agent_client.plan("codex", "claude-opus-5-6", "high"),
                         {"client": "codex", "model": "gpt-6.2-sol", "effort": "high", "for": "claude-opus-5-6"})
        self.assertEqual(agent_client.plan("claude", "claude-opus-5-6", "low"), {"client": "claude", "model": "claude-opus-5-6", "effort": "low"})
        with self.assertRaises(agent_client.Problem):
            agent_client.plan("codex", "claude-opus-5-6", "extreme")

    def test_codex_token_counts_are_given_under_the_keys_the_loops_read(self):
        self.assertEqual(agent_client.usage_of({"input_tokens": 1000, "cached_input_tokens": 600, "cache_write_input_tokens": 5,
                                                "output_tokens": 40, "reasoning_output_tokens": 7}),
                         {"input_tokens": 400, "cache_read_input_tokens": 600, "cache_creation_input_tokens": 5,
                          "output_tokens": 40, "reasoning_output_tokens": 7})

    def test_a_turns_tokens_are_the_rise_of_the_threads_total_and_a_count_that_fell_is_the_turns(self):
        first = {"input_tokens": 1000, "cached_input_tokens": 600, "cache_write_input_tokens": 0, "output_tokens": 40, "reasoning_output_tokens": 7}
        later = {"input_tokens": 2500, "cached_input_tokens": 1900, "cache_write_input_tokens": 0, "output_tokens": 90, "reasoning_output_tokens": 7}
        self.assertEqual(agent_client.turn_tokens(first, None), (first, first))
        own, total = agent_client.turn_tokens(later, first)
        self.assertEqual((own["input_tokens"], own["cached_input_tokens"], own["output_tokens"], total), (1500, 1300, 50, later))
        self.assertEqual(agent_client.turn_tokens(first, later)[0], first)

    def test_an_event_of_codex_becomes_what_the_loops_read_and_most_become_nothing(self):
        t = agent_client.translate
        self.assertEqual(t({"type": "turn.started"}, "s"), [])
        self.assertEqual(t({"type": "item.completed", "item": {"type": "reasoning", "text": "thinking"}}, "s"), [])
        said = t({"type": "item.completed", "item": {"type": "agent_message", "text": "Done."}}, "s")
        self.assertEqual(said[0]["message"]["content"], [{"type": "text", "text": "Done."}])
        ran = t({"type": "item.started", "item": {"id": "i1", "type": "command_execution", "command": "ls"}}, "s")
        self.assertEqual((ran[0]["message"]["content"][0]["name"], ran[0]["message"]["content"][0]["input"]), ("Bash", {"command": "ls"}))
        self.assertEqual(t({"type": "item.completed", "item": {"id": "i1", "type": "command_execution", "command": "ls"}}, "s"), [])
        patched = t({"type": "item.completed", "item": {"type": "file_change", "changes": [{"path": "a.py"}, {"path": "b.py"}]}}, "s")
        self.assertEqual(patched[0]["message"]["content"][0]["input"]["file_path"], "a.py, b.py")
        # a compaction is no event of the stream (CLI 0.169 prints none): it is read from the thread's log
        self.assertEqual(t({"type": "item.completed", "item": {"type": "context_compaction"}}, "s"), [])

    def test_a_compaction_is_read_from_the_threads_log_once_and_only_if_it_is_this_turns(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "rollout-x.jsonl"
            line = lambda stamp, size: json.dumps({"timestamp": stamp, "type": "compacted", "payload": {
                "latest_token_usage_record": {"usage": {"total_tokens": size}}}}) + "\n"
            log.write_text(line("2000-01-01T00:00:00.000Z", 1))  # an earlier turn's, already in the log
            with mock.patch.object(agent_client, "rollout_of", return_value=log):
                seen = agent_client.Compactions("made-up-thread")
                self.assertEqual(seen.new("s"), [])
                with open(log, "a") as f:
                    f.write(json.dumps({"timestamp": "2999-01-01T00:00:00.000Z", "type": "response_item",
                                        "payload": {"text": 'a tool printed "compacted"'}}) + "\n")
                    f.write(line("2999-01-01T00:00:01.000Z", 500000) + line("2999-01-01T00:00:02.000Z", 2)[:40])  # the last half written
                self.assertEqual([(e["subtype"], e["session_id"], e["compact_metadata"]) for e in seen.new("s")],
                                 [("compact_boundary", "s", {"trigger": "auto", "pre_tokens": 500000})])
                self.assertEqual(seen.new("s"), [])
                with open(log, "a") as f:
                    f.write(line("2999-01-01T00:00:02.000Z", 2)[40:])
                self.assertEqual([e["compact_metadata"]["pre_tokens"] for e in seen.new("s")], [2])
            # a thread with no log yet (a new one's first moments, or a client that keeps none here): nothing, and no error
            with mock.patch.object(agent_client, "rollout_of", return_value=None):
                self.assertEqual(agent_client.Compactions(None).new("s"), [])


class HowATurnEnds(unittest.TestCase):
    """Endings that no recorded turn had. What real turns showed is replayed (replays/turns)."""
    GONE = "unexpected status 401 Unauthorized: your refresh token has expired. Please log out and sign in again."

    def turn(self, client="codex"):
        return agent_client.Turn("s", Path("/work"), Path("/work/attempts/1.jsonl"), client)

    def test_codex_a_login_that_ran_out_is_told_from_an_error_of_the_turn_and_from_a_401_that_is_not_the_clients(self):
        failed = lambda message: {"type": "turn.failed", "error": {"message": message}}
        worked = {"type": "item.completed", "item": {"type": "agent_message", "text": "The filter is in place."}}
        for why, events, stderr, ending in (
                ("the login ran out", [failed(self.GONE)], "", (agent_client.SIGN_IN_SUBTYPE, self.GONE)),
                ("a quota is an error of the turn", [failed("You've hit your usage limit.")], "", ("error_during_execution", "You've hit your usage limit.")),
                ("not logged in: no turn starts, and only standard error says why", [], "warning\n\nNot logged in. Run `codex login`.\n",
                 (agent_client.SIGN_IN_SUBTYPE, "Not logged in. Run `codex login`.")),
                ("the 401 is far above the end", [], "401 Unauthorized\n" + "later\n" * 8, ("error_no_result", None)),
                ("the client died at work, and the 401 may be a tool's", [worked], "401 Unauthorized", ("error_no_result", None)),
                ("the client got over it", [{"type": "error", "message": self.GONE}, worked, {"type": "turn.completed"}], "",
                 ("error_during_execution", self.GONE)),
                ("it failed after it had got over it", [{"type": "error", "message": self.GONE}, {"type": "turn.completed"}, failed(self.GONE)], "",
                 (agent_client.SIGN_IN_SUBTYPE, self.GONE))):
            with self.subTest(why):
                turn = self.turn()
                for event in events:
                    turn.hear(event)
                subtype, text = turn.ending(1, turn.last_text or "", stderr)
                self.assertEqual((subtype, text), (ending[0], ending[1] or "the client exited with status 1 and no result: its events and stderr are in /work/attempts"))

    def test_finish_detects_a_login_error_on_stderr_and_propagates_the_exit(self):
        turn = self.turn("agy")
        turn.stderr = Path(self.enterContext(tempfile.TemporaryDirectory())) / "turn.stderr"
        turn.stderr.write_text("Not logged in. Run agy login.\n")
        results, observed = [], []
        with mock.patch.object(turn.log, "measure", return_value=(None, None)), contextlib.redirect_stderr(io.StringIO()) as shown, mock.patch.object(
                agent_client, "emit", results.append):
            status = agent_client.finish(turn, "m", 7, "", mismatch=None, cancelled=[],
                                         observe=lambda *args: observed.append(args))
            self.assertEqual((status, results[-1]["subtype"]), (7, agent_client.SIGN_IN_SUBTYPE))
            self.assertEqual(observed, [("finished", 7, agent_client.SIGN_IN_SUBTYPE)])
            self.assertTrue(results[-1]["is_error"])
            self.assertIn("Not logged in", results[-1]["result"])
            self.assertIn("agent_client.py: the client is not signed in: Not logged in", shown.getvalue())  # and tells whoever started it
            turn.ended = True
            with mock.patch.object(Path, "read_text") as read:
                self.assertEqual(agent_client.finish(turn, "m", 0, "done", mismatch=None, cancelled=[],
                                                     observe=lambda *args: None), 0)
                read.assert_not_called()
            self.assertEqual(results[-1]["subtype"], "success")

    def test_a_count_that_the_client_leaves_out_is_none_of_its_tokens(self):
        nothing = dict.fromkeys(("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens", "reasoning_output_tokens"), 0)
        turn = self.turn()
        turn.hear({"type": "turn.completed"})
        self.assertEqual((turn.usage, turn.totals), (nothing, dict.fromkeys(agent_client.TOKEN_KEYS, 0)))
        self.assertEqual(agy_client.agy_usage_of({}), nothing)

    def test_antigravitys_counts_and_tools_are_given_under_claude_codes_names(self):
        own, total = agy_client.agy_turn_tokens({"input_tokens": 50, "cache_read_tokens": 7, "output_tokens": 5, "thinking_tokens": 2},
                                                {"input_tokens": 20})
        self.assertEqual(agy_client.agy_usage_of(own), {"input_tokens": 30, "cache_read_input_tokens": 7, "cache_creation_input_tokens": 0,
                                                        "output_tokens": 5, "reasoning_output_tokens": 2})
        self.assertEqual(agy_client.agy_turn_tokens({"input_tokens": 50}, {"input_tokens": 80})[0]["input_tokens"], 50)  # a count that fell
        self.assertEqual(agy_client.agy_turn_tokens({"input_tokens": 50}, {"input_tokens": 50})[0]["input_tokens"], 0)
        for theirs, given, ours, field in (("run_command", {"CommandLine": "ls"}, "Bash", "command"), ("replace_file_content", {"TargetFile": "ls"}, "Edit", "file_path"),
                                           ("write_to_file", {"TargetFile": "ls"}, "Write", "file_path"), ("view_file", {"AbsolutePath": "ls"}, "Read", "file_path"),
                                           ("browser", {"query": "ls"}, "browser", "query")):
            self.assertEqual(agy_client._agy_tool_norm(theirs, given), (ours, {**given, field: "ls"}))

        said = []
        client = SimpleNamespace(**{**vars(agent_client), "emit": said.append})
        turn = self.turn("agy")
        step = {"step_type": "checkpoint", "state": "DONE", "usage": {"input_tokens": 57}}
        agy_client._read_agy_stream(client, [{"event": "step_update", "step_update": step}], turn.attempt,
                                    "s", turn.cwd, "m", "high", 1, None, None, turn, lambda *_: None)
        self.assertEqual((said[0]["subtype"], said[0]["compact_metadata"]["reported_input_tokens"]), ("compact_boundary", 57))

    def test_another_thread_and_a_stop_say_so_whatever_the_client_said(self):
        turn = self.turn()
        turn.hear({"type": "turn.failed", "error": {"message": self.GONE}})
        self.assertEqual(turn.ending(1, "", mismatch="another thread", cancelled=True), ("error_mismatched_thread", "another thread"))
        self.assertEqual(turn.ending(1, "Half done.", cancelled=True), ("error_cancelled", "Half done."))
        self.assertEqual(turn.ending(1, "", cancelled=True), ("error_cancelled", "the turn was cancelled before it ended"))

    def test_antigravity_a_refused_tool_fails_a_turn_without_an_answer_and_is_only_reported_in_one_that_recovers(self):
        refused = {"event": "step_update", "step_update": {"step_index": 1, "step_type": "tool", "state": "ERROR", "tool_name": "run_command", "tool_info": {
            "parameters": {"CommandLine": "sync.py commit"}, "error": {"message": "auto-denied: headless mode cannot prompt"}}}}
        for response, error in (("", "tool permission denied: "), ("Done another way.", None)):
            with self.subTest(response):
                turn, said = self.turn("agy"), []
                client = SimpleNamespace(**{**vars(agent_client), "emit": said.append})
                stopped, final = agy_client._read_agy_stream(client, [refused, {"event": "result", "result": {"status": "SUCCESS", "response": response}}],
                                                             turn.attempt, "s", Path("/work"), "m", "high", 1, None, None, turn, lambda *_: None)
                self.assertEqual((stopped, final, turn.ended, turn.items), (None, response, True, 1))
                self.assertTrue(turn.error.startswith(error) if error else turn.error is None, turn.error)
                self.assertIn("(the client reports: Bash (sync.py commit): auto-denied: headless mode cannot prompt)", json.dumps(said[-1]))
        turn = self.turn("agy")
        agy_client._read_agy_stream(client, [{"event": "result", "result": {"status": "ERROR", "error": self.GONE}}], turn.attempt, "s", Path("/work"),
                                    "m", "high", 1, None, None, turn, lambda *_: None)
        self.assertEqual(turn.ending(1, ""), (agent_client.SIGN_IN_SUBTYPE, self.GONE))


class TurnAccounting(unittest.TestCase):
    """Provider records in a disposable conversation, deliberately stamped in one millisecond."""

    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.path = Path(work.name) / "conversation.jsonl"
        for name in ("rollout_of", "agy_log_of"):
            self.enterContext(mock.patch.object(agent_client, name, side_effect=lambda _: self.path if self.path.exists() else None))
        # A fixed test rate of $1 per million input tokens and nothing for the rest.
        pricing = dict(models={"fixture": dict(input=1, output=0, cache_read=0, cache_write_5m=0, cache_write_1h=0)})
        self.prices = self.path.with_suffix(".prices")
        self.prices.write_text(json.dumps(pricing))

    def add(self, *rows):
        with self.path.open("a") as f:
            for row in rows:
                stamp = "2026-12-20T10:00:00.123Z"
                f.write(json.dumps(dict(row, timestamp=stamp, created_at=stamp)) + "\n")

    @staticmethod
    def call(client, i):
        usage = dict(input_tokens=1000, output_tokens=100)
        if client == "agy":
            return dict(type="PLANNER_RESPONSE", step_index=i, model="fixture-high", source="MODEL", **usage)
        return dict(type="token_usage_record", payload=dict(response_id=str(i), usage=usage))

    def begin(self, client, i):
        if client == "agy":
            self.add(dict(type="USER_INPUT", step_index=i - 1, source="USER_EXPLICIT"))
        else:
            if not self.path.exists():
                self.add(dict(type="session_meta", payload=dict(id="fixture")))
            self.add(dict(type="event_msg", payload=dict(type="task_started", turn_id=str(i))))
            if i == 1:
                self.add(dict(type="turn_context", payload=dict(turn_id=str(i), model="fixture")))

    def end(self, client, i):
        if client == "codex":
            self.add(dict(type="event_msg", payload=dict(type="task_complete", turn_id=str(i))))

    def test_adjacent_turns_and_compaction_count_only_their_own_calls_and_tools(self):
        from datetime import datetime
        start = datetime.fromisoformat("2026-12-20T10:00:00Z").timestamp()
        for client in ("codex", "agy"):
            with self.subTest(client=client):
                self.path.unlink(missing_ok=True)
                charges = []
                for i in (1, 3, 5):
                    with mock.patch("time.time", return_value=start):
                        turn = agent_client.TurnLog(client, "fixture" if i > 1 else None, compact=i == 5)
                    if i < 5:
                        self.begin(client, i)
                    call = self.call(client, i)
                    if i == 1 and client == "agy":
                        call.update(tool_calls=[dict(name="run_command", args={"CommandLine": "pytest -q"})])
                        self.add(call, dict(type="GENERIC", source="MODEL", step_index=2,
                                            content="Completed At: 2026-12-20T10:00:01.123Z\nDone"))
                    elif i == 1:
                        item = dict(type="CommandExecution", id="test", command=["pytest -q"], exit_code=0)
                        self.add(call, dict(type="event_msg", payload=dict(type="item_completed", item=item,
                                      started_at_ms=int(start * 1000) + 123, completed_at_ms=int(start * 1000) + 1123)))
                    else:
                        self.add(call)
                    if i == 5:
                        self.add(dict(type="CHECKPOINT", source="SYSTEM", step_index=6) if client == "agy"
                                 else dict(type="compacted", payload={}))
                    else:
                        self.end(client, i)
                    # Use the very same clock range, even for the compaction. Only the first turn ran a tool.
                    with mock.patch("time.time", return_value=start + 2):
                        cost, split = turn.measure("fixture", self.prices)
                    if i == 1:
                        self.assertEqual(split["testsSeconds"], 1.0)
                    else:
                        self.assertIsNone(split)
                    charges.append(cost)
                self.assertEqual(charges, [0.001] * 3)
                self.assertEqual(sum(charges), price_of(self.path, self.prices))

    def test_ambiguous_new_usage_never_becomes_a_partial_or_duplicate_charge(self):
        for client in ("codex", "agy"):
            for problem in ("empty", "late", "out-of-order", "copied", "duplicate", "missing", "truncated", "replaced",
                            "rewritten", "partial", "unpriced"):
                with self.subTest(client=client, problem=problem):
                    self.path.unlink(missing_ok=True)
                    self.begin(client, 1)
                    self.add(self.call(client, 1))
                    self.end(client, 1)
                    if problem == "missing":
                        self.path.unlink()
                    turn = agent_client.TurnLog(client, "fixture")
                    if problem == "late":
                        self.add(self.call(client, 2))
                    if problem == "copied":
                        self.begin(client, 1)
                    if problem == "truncated":
                        self.path.write_bytes(b"")
                    if problem == "rewritten":
                        self.path.write_bytes(self.path.read_bytes().replace(b"1000", b"2000"))
                    if problem == "replaced":
                        copy = self.path.with_suffix(".new")
                        copy.write_bytes(self.path.read_bytes())
                        copy.replace(self.path)
                    self.begin(client, 3)
                    if problem != "empty":
                        self.add(self.call(client, 3))
                    if problem == "duplicate":
                        self.add(self.call(client, 1))
                    if problem == "out-of-order":
                        delayed = self.call(client, 2)
                        if client == "codex":
                            delayed["payload"]["turn_id"] = "1"
                        self.add(delayed)
                    if problem == "unpriced":
                        if client == "codex":
                            self.add(dict(type="turn_context", payload=dict(model="other")), self.call(client, 4))
                        else:
                            self.add(dict(self.call(client, 4), model="other"))
                    self.end(client, 3)
                    if problem == "partial":
                        with self.path.open("a") as f:
                            f.write("{")
                    self.assertIsNone(turn.measure("fixture", self.prices)[0])
                    self.assertIsNone(turn.measure("different", self.prices)[0])


    def test_delayed_usage_without_a_turn_id_cannot_exceed_the_completed_turn_or_change_the_cache_price(self):
        self.begin("codex", 1)
        self.add(self.call("codex", 1))
        self.end("codex", 1)
        turn = agent_client.TurnLog("codex", "fixture")
        self.begin("codex", 3)
        self.add(self.call("codex", 3))
        # Complete JSON lines ending mid-task cannot establish the whole charge.
        self.assertIsNone(turn.measure("fixture", self.prices)[0])
        # Ordinary usage records can have a response ID and no turn ID. The
        # second call could be late. Bound the total by the client stream.
        self.add(self.call("codex", 4))
        self.end("codex", 3)
        for tokens, expected in ((1000, None), (2000, .002), (3000, .002)):
            # A manual compaction can also have raised the thread totals since the last turn.
            usage = dict(input_tokens=tokens, cache_read_input_tokens=0, output_tokens=200)
            self.assertEqual(turn.measure("fixture", self.prices, usage=usage)[0], expected)

        for client in ("codex", "agy"):
            for field, amount in (("read", -100), ("write", True), ("read", 1500)):
                with self.subTest(client=client, field=field, amount=amount):
                    self.path.unlink()
                    turn = agent_client.TurnLog(client, None)
                    self.begin(client, 1)
                    call = self.call(client, 1)
                    if client == "agy":
                        # agy's inputs exclude cache reads.
                        call[f"cache_{field}_tokens"] = amount
                    else:
                        call["payload"]["usage"]["cached_input_tokens" if field == "read" else
                                                 "cache_write_input_tokens"] = amount
                    self.add(call)
                    self.end(client, 1)
                    expected = .001 if client == "agy" and amount == 1500 else None
                    self.assertEqual(turn.measure("fixture", self.prices)[0], expected)

    def test_agy_requires_advancing_prompt_and_response_positions(self):
        for prompt, replies in ((0, [4]), (3, [6, 4]), (3, [4, 6])):
            with self.subTest(prompt=prompt, replies=replies):
                self.path.unlink(missing_ok=True)
                self.begin("agy", 1)
                self.add(self.call("agy", 1))
                turn = agent_client.TurnLog("agy", "fixture")
                self.begin("agy", prompt + 1)
                self.add(*(self.call("agy", i) for i in replies))
                self.assertEqual(turn.measure("fixture", self.prices)[0], .002 if replies == [4, 6] else None)

    def test_optional_null_counts_follow_the_adapter_without_hiding_missing_usage(self):
        for client in ("codex", "agy"):
            for missing in (None, "input_tokens", "output_tokens", "usage"):
                with self.subTest(client=client, missing=missing):
                    self.path.unlink(missing_ok=True)
                    turn = agent_client.TurnLog(client, None)
                    self.begin(client, 1)
                    call = self.call(client, 1)
                    counts = call if client == "agy" else call["payload"]["usage"]
                    if client == "agy":
                        counts.update(cache_read_tokens=None, cache_write_tokens=None)
                    else:
                        counts.update(cached_input_tokens=None, cache_write_input_tokens=None)
                    if missing == "usage":
                        if client == "codex":
                            call["payload"]["usage"] = None
                        else:
                            del counts["input_tokens"]
                    elif missing:
                        counts[missing] = None
                    self.add(call)
                    self.end(client, 1)
                    self.assertEqual(turn.measure("fixture", self.prices)[0], None if missing else .001)

    def test_nullable_events_and_cache_splits_must_agree_with_the_turn(self):
        for hits in (None, 0, 800):
            with self.subTest(hits=hits):
                self.path.unlink(missing_ok=True)
                turn = agent_client.TurnLog("codex", None)
                self.add(dict(type="session_meta", payload=dict(id="fixture")),
                         dict(type="event_msg", payload=None))
                self.begin("codex", 1)
                call = self.call("codex", 1)
                call["payload"]["usage"]["cached_input_tokens"] = hits
                self.add(call)
                self.end("codex", 1)
                for reported in (0, 800):
                    usage = dict(input_tokens=1000 - reported, cache_read_input_tokens=reported, output_tokens=100)
                    expected = (.0002 if hits else .001) if (hits or 0) == reported else None
                    self.assertEqual(turn.measure("fixture", self.prices, usage=usage)[0], expected)

                # A compaction can add tokens. Explicit counts still
                # suffice, but a missing count could hide the extra hits.
                larger = dict(input_tokens=1000, cache_read_input_tokens=800, output_tokens=100)
                expected = None if hits is None else .0002 if hits else .001
                self.assertEqual(turn.measure("fixture", self.prices, usage=larger)[0], expected)

        for writes in (None, 0, 5):
            self.path.unlink(missing_ok=True)
            turn = agent_client.TurnLog("codex", None)
            self.begin("codex", 1)
            call = self.call("codex", 1)
            counts = call["payload"]["usage"]
            counts.update(cached_input_tokens=600, cache_write_input_tokens=writes)
            self.add(call)
            self.end("codex", 1)
            exact = agent_client.usage_of(counts)
            self.assertEqual(turn.measure("fixture", self.prices, usage=exact)[0], .000395 if writes else .0004)
            mismatch = agent_client.usage_of(dict(counts, cache_write_input_tokens=0 if writes else 5))
            self.assertIsNone(turn.measure("fixture", self.prices, usage=mismatch)[0])
            larger = agent_client.usage_of(dict(counts, cache_write_input_tokens=5, input_tokens=1100))
            expected = None if writes is None else .000395 if writes else .0004
            self.assertEqual(turn.measure("fixture", self.prices, usage=larger)[0], expected)

    def test_agy_cached_tokens_are_separate_from_fresh_input(self):
        for hits in (None, 800):
            self.path.unlink(missing_ok=True)
            turn = agent_client.TurnLog("agy", None)
            self.begin("agy", 1)
            self.add(dict(self.call("agy", 1), cache_read_tokens=hits))
            usage = dict(input_tokens=1000, cache_read_input_tokens=hits or 0, output_tokens=100)
            self.assertEqual(turn.measure("fixture", self.prices, usage=usage)[0], .001)
            for mismatch in (dict(input_tokens=200), dict(cache_read_input_tokens=0 if hits else 800),
                             dict(output_tokens=99)):
                self.assertIsNone(turn.measure("fixture", self.prices, usage=dict(usage, **mismatch))[0])

    def test_a_malformed_prior_line_prevents_attribution_even_without_a_record_marker(self):
        for client in ("agy", "codex"):
            self.path.unlink(missing_ok=True)
            self.begin(client, 1)
            self.add(self.call(client, 1))
            self.end(client, 1)
            with self.path.open("a") as f:
                f.write('{"type":"unknown"\n')
            turn = agent_client.TurnLog(client, "fixture")
            self.begin(client, 3)
            self.add(self.call(client, 3))
            self.end(client, 3)
            self.assertIsNone(turn.measure("fixture", self.prices)[0])


class CodexsOwnEffortAndCompaction(unittest.TestCase):
    """What only a Codex run can be given: ultra effort, and a compaction point of its own (600k tokens here)."""

    def test_ultra_is_an_effort_of_codex_alone(self):
        self.assertEqual(agent_client.plan("codex", "gpt-6.2-astra", "ultra")["effort"], "ultra")
        with self.assertRaisesRegex(agent_client.Problem, "Codex's alone"):
            agent_client.plan("claude", "claude-fable-5-2", "ultra")
        with self.assertRaisesRegex(agent_client.Problem, "not an effort"):
            agent_client.plan("codex", "gpt-6.2-astra", "mega")

    def test_a_compaction_point_is_read_as_a_person_writes_it_and_given_with_every_turn(self):
        self.assertEqual([agent_client.tokens(v) for v in ("600k", "600000", "0.6M", "1M", None, "")],
                         [600000, 600000, 600000, 1000000, None, None])
        for bad in ("lots", "600 tokens", "12"):
            with self.assertRaises(agent_client.Problem, msg=bad):
                agent_client.tokens(bad)
        cwd = Path(tempfile.gettempdir())
        first = agent_client.codex_argv("gpt-6.2-astra", "ultra", Path("last.md"), None, cwd, "auto", "x", 600000)
        resumed = agent_client.codex_argv("gpt-6.2-astra", "ultra", Path("last.md"), "thread-1", cwd, "auto", "x", 600000)
        for argv in (first, resumed):  # `exec resume` keeps no setting of the turn before
            self.assertIn("model_auto_compact_token_limit=600000", argv)
            self.assertIn('model_reasoning_effort="ultra"', argv)
        for thread in (None, "thread-1"):
            owned = agent_client.codex_argv("gpt-6.2-astra", "max", Path("last.md"), thread, cwd,
                                            "auto", "x", no_subagents=True)
            self.assertIn("features.multi_agent=false", owned)
            self.assertIn("features.multi_agent_v2=false", owned)
        with mock.patch.object(agent_client, "binding", return_value=None), \
                mock.patch.object(agent_client.subprocess, "Popen", side_effect=AssertionError("new thread")):
            with self.assertRaisesRegex(agent_client.Problem, "no bound thread"):
                agent_client.cmd_run("test", "gpt-6.2-astra", "max", cwd, "auto", "Continue",
                                     no_subagents=True, require_thread=True)
            with self.assertRaisesRegex(agent_client.Problem, "no bound conversation"):
                agent_client.cmd_run_agy("test", "gemini-4-neon", "high", cwd, "auto", "Continue",
                                         require_thread=True)
            with mock.patch.dict(os.environ, FEATURE_LOOP_REQUIRE_RESUME="original"):
                with self.assertRaisesRegex(agent_client.Problem, "original domain conversation"):
                    agent_client.cmd_compact("test", cwd, 5)
                self.assertNotIn("FEATURE_LOOP_REQUIRE_RESUME", agent_client.child_env()[0])
        plain = agent_client.codex_argv("gpt-6.2-astra", "max", Path("last.md"), None, cwd, "auto", "x")
        self.assertEqual([x for x in plain if "auto_compact" in x], [], "without one, the machine's own setting stands")

    def test_external_cargo_build_dir_is_added_to_codex_writable_roots(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            cargo_home = base / "cargo-home"
            build_root = base / "cargo-targets"
            cargo_home.mkdir()
            build_root.mkdir()
            (cargo_home / "config.toml").write_text(
                f'[build]\nbuild-dir = "{build_root}/{{workspace-path-hash}}"\n',
                encoding="utf-8",
            )
            env = {k: v for k, v in os.environ.items() if k not in ("CARGO_BUILD_BUILD_DIR", "CARGO_TARGET_DIR")}
            env["CARGO_HOME"] = str(cargo_home)
            with mock.patch.dict(os.environ, env, clear=True):
                self.assertEqual(agent_client.cargo_writable_dirs(), [build_root.resolve()])
                argv = agent_client.codex_argv("gpt-6.2-sol", "low", Path("last.md"), None, base, "auto", "x")
                roots_arg = next(s for s in argv if s.startswith("sandbox_workspace_write.writable_roots="))
                roots = json.loads(roots_arg.split("=", 1)[1])
                self.assertIn(str(agent_client.TRACE_STATE), roots)
                self.assertIn(str(build_root.resolve()), roots)
                readonly = agent_client.codex_argv("gpt-6.2-sol", "low", Path("last.md"), None, base, "read-only", "x")
                self.assertEqual([s for s in readonly if "writable_roots" in s], [])
            # Missing, relative, and root/home paths are ignored.
            (cargo_home / "config.toml").write_text(
                '[build]\nbuild-dir = "/no-such-dir-itl/{workspace-path-hash}"\ntarget-dir = "target"\n',
                encoding="utf-8",
            )
            with mock.patch.dict(os.environ, {**env, "CARGO_BUILD_BUILD_DIR": "/{workspace-path-hash}"}, clear=True):
                self.assertEqual(agent_client.cargo_writable_dirs(), [])


class ManagedJournal(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.root = self.base / "worker"
        self.root.mkdir()
        git = self.root / ".git"
        git.touch()  # a linked worktree
        info = git.stat()
        import hashlib
        stream = hashlib.sha256(os.fsencode(self.root) + info.st_dev.to_bytes(8, "little")
                                + info.st_ino.to_bytes(8, "little")).hexdigest()
        parent = self.base / "itl"
        parent.mkdir(mode=0o700)
        self.journal = parent / stream
        self.journal.mkdir(mode=0o700)
        self.cli = str(self.base / "itl-pinned")
        self.env = dict(XDG_STATE_HOME=str(self.base), XDG_CACHE_HOME=str(self.base), HOME=str(self.base),
                        AGENT_CLIENT_STATE=str(self.base / "client"), AGENT_CLIENT_ITL_JOURNAL_WRITE=self.cli,
                        ITL_EVENT_CLI=self.cli, ITL_EVENT_LEG="leg", ITL_EVENT_INVOCATION="inv", ITL_EVENT_START="pin")

    def test_launch_policy_reports_final_configuration_and_no_arguments(self):
        from client_events import launch_policy, journal_access
        def policy(settings):
            with mock.patch.dict(os.environ, AGENT_CLIENT_CODEX_SETTINGS=settings):
                argv = agent_client.codex_argv("fixture", "high", self.root, None, self.root, "auto",
                                               "private prompt", journal=self.journal)
            return launch_policy("codex", argv, "auto", True, self.journal)
        self.assertEqual(policy(""), dict(requested="auto", sandbox="workspace-write", approval="on-request",
                                          journalRequested=True, journalGranted=True))
        self.assertFalse(policy("sandbox_workspace_write.writable_roots=[]")["journalGranted"])
        self.assertEqual(journal_access(policy("sandbox_workspace_write.writable_roots=[]")), "missing")
        self.assertEqual(journal_access(policy("")), "granted")
        result = policy('sandbox_mode="danger-full-access"\napproval_policy="never"\nother="private"')
        self.assertEqual((result["sandbox"], result["approval"], result["journalGranted"]),
                         ("danger-full-access", "never", False))
        self.assertEqual(journal_access(result), "not-needed")
        self.assertEqual(policy('approval_policy="private"')["approval"], "unknown")
        self.assertNotIn("private", json.dumps(result))
        agy = ["agy", "-p", "--settings", "--settings", json.dumps(dict(enableTerminalSandbox=True,
               toolPermission="proceed-in-sandbox", permissions=dict(allow=[f"write_file({self.journal})"])))]
        self.assertTrue(launch_policy("agy", agy, "workspace-write", True, self.journal)["journalGranted"])

    def test_a_pinned_recorder_cannot_grant_a_sibling_or_redirected_directory(self):
        sibling = self.journal.with_name("b" * 64)
        sibling.mkdir(mode=0o700)
        with mock.patch.object(subprocess, "run") as query:
            def locate():
                return agent_client._managed_journal(self.root, self.cli, self.env)
            query.return_value.stdout = str(sibling) + "\n"
            with self.assertRaises(ValueError):
                locate()
            query.return_value.stdout = str(self.journal) + "\n"
            self.assertEqual(locate(), self.journal)
            self.journal.chmod(0o755)
            with self.assertRaises(ValueError):
                locate()
            self.journal.rmdir()
            with self.assertRaises((OSError, ValueError)):
                locate()
            self.journal.symlink_to(sibling)
            with self.assertRaises(ValueError):
                locate()

    # guards: esc-95d734901aed48228fef9c49e6f937f6
    def test_only_a_confirmed_managed_write_turn_gets_the_opted_in_directory(self):
        import client_events

        def launch(client, sandbox, *, resume=False, failed=False, **overrides):
            def select(env, *_):
                if failed:
                    raise ValueError("rejected binding")
                env["ITL_EVENT_INPUT"] = "selection"
                return mock.Mock(attempt="a" * 32)
            prior = dict(client=client, thread=str(uuid.uuid4())) if resume else None
            with (mock.patch.dict(os.environ, dict(self.env, **overrides), clear=True),
                  mock.patch.object(client_events, "Recording", side_effect=select),
                  mock.patch.object(agent_client, "resume_binding", return_value=prior),
                  mock.patch.object(agent_client, "root_of", return_value=self.root),
                  mock.patch.object(agent_client, "cargo_writable_dirs", return_value=[]),
                  mock.patch.object(subprocess, "run", return_value=mock.Mock(stdout=str(self.journal) + "\n")),
                  mock.patch.object(subprocess, "Popen", side_effect=OSError("stop before launch")) as child,
                  mock.patch.object(sys, "stderr")):
                invoke = agent_client.cmd_run if client == "codex" else agent_client.cmd_run_agy
                model = "gpt-6.2-sol" if client == "codex" else "gemini-4-carbon"
                with self.assertRaisesRegex(agent_client.Problem, "could not start"):
                    invoke("pilot", model, "high", self.root, sandbox, "test")
                child.assert_called_once()
                child.call_args.kwargs["stderr"].close()
                self.assertNotIn("AGENT_CLIENT_ITL_JOURNAL_WRITE", child.call_args.kwargs["env"])
                self.assertNotIn("ITL_EVENT_LEG", child.call_args.kwargs["env"])
                argv = child.call_args.args[0]
                if client == "agy":
                    permissions = json.loads(argv[argv.index("--settings") + 1])["permissions"]
                    return f"write_file({self.journal})" in permissions["allow"]
                roots = next((s.split("=", 1)[1] for s in argv if s.startswith("sandbox_workspace_write.writable_roots=")), "[]")
                return str(self.journal) in json.loads(roots)

        for client in ("codex", "agy"):
            for resume in (True, False):
                self.assertTrue(launch(client, "workspace-write", resume=resume))
            self.assertEqual(launch(client, "auto"), client == "codex")
            self.assertFalse(launch(client, "read-only"))
            self.assertFalse(launch(client, "workspace-write", failed=True, ITL_EVENT_INPUT="stale"))
            for key in ("AGENT_CLIENT_ITL_JOURNAL_WRITE", "ITL_EVENT_LEG", "ITL_EVENT_START", "ITL_EVENT_INVOCATION"):
                self.assertFalse(launch(client, "workspace-write", **{key: ""}))
            self.assertFalse(launch(client, "workspace-write", AGENT_CLIENT_ITL_JOURNAL_WRITE="/other"))


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.cwd = self.base / "work"
        self.cwd.mkdir()
        self.log = self.base / "codex.jsonl"
        self.session = str(uuid.uuid4())
        self.env = {**{k: v for k, v in os.environ.items() if k not in agent_client.PARENT_MARKERS
                       and not k.startswith("AGENT_CLIENT_")},
                    "CODEX_HOME": str(self.base / "codex-home"), "AGENT_CLIENT_CODEX": str(STANDIN), "AGENT_CLIENT_STATE": str(self.base / "state"),
                    "XDG_CACHE_HOME": str(self.base / "cache"),
                    "CODEX_STANDIN_STATE": str(self.base / "codex"), "CODEX_STANDIN_LOG": str(self.log)}

    def tearDown(self):
        self.tmp.cleanup()

    def client(self, *args: str, **env) -> tuple[int, list[dict], str]:
        r = subprocess.run([sys.executable, str(TOOLS / "agent_client.py"), *args], cwd=self.cwd, env={**self.env, **env},
                           capture_output=True, text=True, timeout=60)
        return r.returncode, [json.loads(line) for line in r.stdout.splitlines() if line.startswith("{")], r.stderr

    def turn(self, prompt: str = "Do the next piece.", **env) -> tuple[int, list[dict], str]:
        return self.client("run", "--client", "codex", "--session", self.session, "--model", "claude-opus-5-6",
                           "--effort", "high", "--cwd", str(self.cwd), prompt, **env)

    def logged(self) -> list[dict]:
        return [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []

    def calls(self) -> list[dict]:
        """How the stand-in was called, call by call (what its app server was asked is in `asked`)."""
        return [entry for entry in self.logged() if "argv" in entry]

    def asked(self) -> list[tuple[str, str | None]]:
        """What the stand-in's app server was asked, in order: each request's method and the thread it named."""
        return [(entry["method"], entry["thread"]) for entry in self.logged() if "method" in entry]


    def binding(self) -> dict | None:
        with mock.patch.dict(os.environ, {"AGENT_CLIENT_STATE": self.env["AGENT_CLIENT_STATE"]}):
            return agent_client.binding(self.session, self.cwd)


class ATurn(Fixture):
    @cost("tool")
    def test_opted_in_client_separates_selection_dispatch_binding_and_tool_outcomes(self):
        import client_events
        from itl_events import identity
        recorder = self.base / "itl"
        recorder.write_text(f"""#!{sys.executable}
import sys, json
assert sys.argv[1:] == ['events', 'append']
with open('observed', 'a') as out:
    for row in json.load(sys.stdin):
        print(json.dumps(row), file=out)
print(json.dumps(dict(added=[])))
""")
        recorder.chmod(0o700)
        args = dict(ITL_EVENT_CLI=str(recorder), ITL_EVENT_INVOCATION="1" * 32,
                    ITL_EVENT_RUN="run-1", ITL_EVENT_PHASE="domain", ITL_EVENT_INPUT="2" * 32)
        code, _, err = self.turn("private request", AGENT_CLIENT_CODEX=str(self.base / "absent"), **args)
        self.assertEqual(code, 2, err)
        code, events, err = self.turn("private request", **args)
        self.assertEqual(code, 0, err)
        thread = events[0]["thread_id"]
        code, _, err = self.turn("private retry", CODEX_STANDIN_MODES="mismatch", **args)
        self.assertEqual(code, 1, err)
        code, _, err = self.turn("private retry", CODEX_STANDIN_MODES="truncated", **args)
        self.assertEqual(code, 1, err)
        raw = (self.cwd / "observed").read_text()
        for text in ["private", "stand-in", "bash", str(self.base)]:
            self.assertNotIn(text, raw)
        rows = [json.loads(line) for line in raw.splitlines()]
        for row in rows:
            row["id"] = identity(row["source"], row["key"])
        self.assertEqual(rows[0]["inputs"], ["1" * 32, "2" * 32])
        missing, first, mismatch, truncated = client_events.turns(rows)
        self.assertEqual(missing["result"]["outcome"], "LaunchFailed")
        self.assertIsNone(missing["supplied"])
        self.assertEqual(missing["number"], first["number"])
        self.assertNotEqual(missing["attempt"], first["attempt"])
        self.assertEqual(first["thread"], thread)
        self.assertEqual(first["result"]["outcome"], "success")
        tool, = first["tools"]
        self.assertTrue(tool["start"] and tool["finish"])
        self.assertEqual(tool["exit"], 0)
        self.assertEqual(mismatch["resume"], thread)
        self.assertIsNone(mismatch["thread"])
        self.assertEqual(mismatch["result"]["outcome"], "error_mismatched_thread")
        self.assertEqual(truncated["thread"], thread)
        self.assertEqual(truncated["result"]["outcome"], "error_no_result")
        self.assertEqual(truncated["result"]["exit"], 0)

    @cost("tool")
    def test_unavailable_history_keeps_the_client_result_and_the_existing_stream(self):
        code, events, err = self.turn(ITL_EVENT_CLI=str(self.base / "missing"), ITL_EVENT_INVOCATION="1" * 32)
        self.assertEqual(code, 0)
        self.assertEqual(events[-1]["subtype"], "success")
        self.assertIn("ITL selection unavailable", err)

    def test_stalled_selection_cannot_pass_the_parent_turn_to_the_child(self):
        import hashlib
        import client_events
        from types import SimpleNamespace
        env = dict(ITL_EVENT_CLI="/unused", ITL_EVENT_INVOCATION="step", ITL_EVENT_START="pin",
                   ITL_EVENT_INPUT="parent")
        given = dict(model="local", effort="high", resumed=None, started="now",
                     prompt={"sha256": hashlib.sha256(b"test").hexdigest()})
        turn = SimpleNamespace(client="codex", cwd=self.cwd, session=self.session)
        with mock.patch.dict(os.environ, env), mock.patch("sys.stderr.write") as warning, \
                mock.patch("subprocess.run", side_effect=subprocess.TimeoutExpired("private", 5)) as cli:
            observe = agent_client.event_observer(env, turn, 1, given, ["codex", "test"])
            observe("supplied")
            observe("finished", 0, "success")
        cli.assert_called_once()
        self.assertEqual(cli.call_args.kwargs["timeout"], client_events.factory_launch.OBSERVER_TIMEOUT)
        self.assertEqual(json.loads(cli.call_args.kwargs["input"])[0]["inputs"], ["step", "parent"])
        self.assertNotIn("ITL_EVENT_INPUT", env)
        self.assertEqual(env["ITL_EVENT_START"], "pin")
        self.assertIn("ITL selection unavailable", str(warning.call_args_list))
        self.assertNotIn("private", str(warning.call_args_list))

    def test_ambiguous_tool_ids_are_never_linked_to_the_next_command(self):
        import client_events
        rows = []
        store = mock.Mock()
        store.append.side_effect = lambda batch: rows.extend(batch)
        with mock.patch.object(client_events.Events, "launched", return_value=(store, "1" * 32)):
            capture = client_events.Recording({}, self.cwd, self.session, 1, dict(
                model="local", effort="high", resumed=None, prompt={"sha256": "0" * 64}, started="now"))
            capture.supplied()
            for state in ("started", "started", "completed", "started", "completed", "completed"):
                capture.item("item." + state, {"id": "a", "type": "command_execution", "command": "private"})
            capture.finished(0, "success")
        rows.append(client_events.event(client_events.SOURCE, "new", "FutureRecord", {}, inputs=["1" * 32]))
        seen, = client_events.turns([dict(r, id=client_events.identity(r["source"], r["key"])) for r in rows])
        self.assertEqual(len(seen["tools"]), 6)
        self.assertFalse(any(t["start"] and t["finish"] for t in seen["tools"]))
        self.assertNotIn("private", json.dumps(rows))

    def test_second_thread_stops_observation_with_the_last_buffered_tools(self):
        import hashlib
        import client_events
        store = mock.Mock()
        batches = []
        store.append.side_effect = lambda rows: batches.append(list(rows))
        env = dict(ITL_EVENT_CLI="observer", ITL_EVENT_INVOCATION="step")
        turn = agent_client.Turn(self.session, self.cwd, self.base / "attempt", client="codex")
        given = dict(model="local", effort="high", resumed=None, started="now",
                     prompt={"sha256": hashlib.sha256(b"test").hexdigest()})
        with (mock.patch.object(client_events.Events, "launched", return_value=(store, "step")),
              mock.patch("sys.stderr.write") as warn):
            observe = agent_client.event_observer(env, turn, 1, given, ["codex", "test"])
            observe("supplied")
            observe("binding", "first")
            for i in range(129):
                observe("item", "item.started", dict(type="command_execution", id=str(i)))
            observe("binding", "private-other")
            observe("finished", 0, "success")
        self.assertEqual(list(map(len, batches)), [1, 1, 1, 128, 2])
        self.assertNotIn("private-other", str((batches, warn.call_args_list)))
        rows = [dict(r, id=client_events.identity(r["source"], r["key"])) for batch in batches for r in batch]
        report, = client_events.turns(rows)
        self.assertEqual(report["thread"], "first")
        self.assertEqual(len(report["tools"]), 129)
        self.assertIsNone(report["result"])
        self.assertEqual(report["interruption"]["stage"], "init")
        self.assertEqual(rows[-1]["inputs"], [report["binding"]])

    def test_a_long_turn_flushes_tool_events_in_groups_and_leaves_open_actions_visible(self):
        import client_events
        rows, sizes = [], []
        def append(batch):
            sizes.append(len(batch))
            rows.extend(batch)
        store = mock.Mock()
        store.append.side_effect = append
        with mock.patch.object(client_events.Events, "launched", return_value=(store, "1" * 32)):
            recording = client_events.Recording({}, self.cwd, self.session, 1, dict(
                model="local", effort="high", resumed=None, prompt={"sha256": "0" * 64}, started="now"))
        recording.supplied()
        recording.binding("confirmed")
        for index in range(65):
            tool = dict(id=str(index), type="command_execution")
            recording.item("item.started", tool)
            if index != 0:
                recording.item("item.completed", dict(tool, status="completed", exit_code=0))
        recording.finished(1, "error_during_execution")
        self.assertEqual(sizes, [1, 1, 1, 128, 2])
        seen, = client_events.turns([dict(r, id=client_events.identity(r["source"], r["key"])) for r in rows])
        self.assertEqual(len(seen["tools"]), 65)
        self.assertIsNone(seen["tools"][0]["finish"])
        self.assertTrue(all(t["finish"] for t in seen["tools"][1:]))
        self.assertEqual(seen["result"]["exit"], 1)

    @cost("tool")
    def test_the_first_turn_starts_a_thread_with_the_model_the_effort_and_the_checkouts_instructions(self):
        code, events, err = self.turn("Do the first piece.", CLAUDE_CODE_SESSION_ID="11111111-1111-4111-8111-111111111111", CLAUDECODE="1",
                                      RUN_STREAMS_WATCHER="the-watcher", LOOP_CONDUCTOR="made-up", FEATURE_LOOP_RECORD_AS="made-up",
                                      TMPDIR="/tmp")
        self.assertEqual(code, 0, err)
        argv = self.calls()[0]["argv"]
        self.assertEqual(argv[:2], ["exec", "--json"])
        self.assertNotIn("resume", argv)
        self.assertEqual(argv[argv.index("-m") + 1], "gpt-6.2-sol")  # Sol 6.2 for the brief's Opus 5.6
        self.assertIn('model_reasoning_effort="high"', argv)  # never the machine's own default
        roots = json.loads(next(arg.split("=", 1)[1] for arg in argv if arg.startswith("sandbox_workspace_write.writable_roots=")))
        self.assertIn("/srv/in-the-loop", roots)
        self.assertIn(str(agent_client.TRACE_STATE), roots)
        self.assertIn('project_doc_fallback_filenames=["CLAUDE.md"]', argv)
        # the workspace-write sandbox, and nobody is there to answer a request to leave it: Codex's own review does
        # with the network open in it, as a Claude Code worker has it (the user's word, 2026-11-19)
        for setting in ('sandbox_mode="workspace-write"', 'approval_policy="on-request"', 'approvals_reviewer="auto_review"',
                        "sandbox_workspace_write.network_access=true"):
            self.assertIn(setting, argv)
        self.assertEqual((argv[argv.index("-C") + 1], argv[-1]), (str(self.cwd), "Do the first piece."))
        # a rehearsal's own settings come after them, and a role that only reads is given neither the network nor a way out
        given = agent_client.codex_argv("gpt-6.2-sol", "low", Path("last.md"), None, self.cwd, "auto", "x")
        self.assertNotIn("model_auto_compact_token_limit=40000", given)
        with mock.patch.dict(os.environ, {"AGENT_CLIENT_CODEX_SETTINGS": "model_auto_compact_token_limit=40000\n"}):
            given = agent_client.codex_argv("gpt-6.2-sol", "low", Path("last.md"), None, self.cwd, "auto", "x")
        self.assertGreater(given.index("model_auto_compact_token_limit=40000"), given.index("sandbox_workspace_write.network_access=true"))
        reading = agent_client.codex_argv("gpt-6.2-sol", "low", Path("last.md"), None, self.cwd, "read-only", "x")
        self.assertEqual([x for x in reading if "network_access" in x or "approvals_reviewer" in x], [])
        # the stream is the one the loops read from Claude Code
        self.assertEqual([e["type"] for e in events], ["system", "assistant", "assistant", "assistant", "result"])
        self.assertEqual((events[0]["subtype"], events[0]["session_id"], events[0]["client"]), ("init", self.session, "codex"))
        self.assertEqual(events[2]["message"]["content"][0]["name"], "Bash")
        result = events[-1]
        self.assertEqual((result["subtype"], result["is_error"], result["session_id"]), ("success", False, self.session))
        self.assertIn("the stand-in's report of turn 1 (ok); it was told: Do the first piece.", result["result"])
        self.assertIsNone(result["total_cost_usd"])  # tokens are known, dollars are not
        self.assertEqual((result["usage"]["input_tokens"], result["usage"]["cache_read_input_tokens"]), (400, 600))
        # the session is bound to the thread Codex named, and the watcher that started it is kept, not passed on
        bound = self.binding()
        self.assertEqual((bound["client"], bound["thread"], bound["model"], bound["effort"], bound["attempts"]),
                         ("codex", events[0]["thread_id"], "gpt-6.2-sol", "high", 1))
        self.assertEqual(bound["parent"], {"client": "claude", "session": "11111111-1111-4111-8111-111111111111"})
        self.assertEqual(self.calls()[0]["identity"], [])
        # nor is anything of the run that started it, and its temporary files have a folder of the session's own, on disk
        self.assertEqual(self.calls()[0]["run"], [])
        self.assertEqual(self.calls()[0]["tmp"], str(self.base / "cache/in-the-loop/agent-tmp" / self.session))
        self.assertTrue(Path(self.calls()[0]["tmp"]).is_dir())
        self.assertTrue(Path(result["attempt"]).is_file())
        given = json.loads(Path(result["attempt"]).with_suffix(".given.json").read_text())
        self.assertEqual(given["prompt"], {"sha256": __import__("hashlib").sha256(b"Do the first piece.").hexdigest(), "chars": 19})

    @cost("tool")
    def test_a_later_turn_resumes_that_exact_thread_and_each_attempt_keeps_its_own_files(self):
        self.turn()
        thread = self.binding()["thread"]
        code, _, err = self.turn("Do not resume a replacement", FEATURE_LOOP_REQUIRE_RESUME=str(uuid.uuid4()))
        self.assertEqual(code, 2)
        self.assertIn("original domain conversation", err)
        self.assertEqual(len(self.calls()), 1)
        code, events, err = self.turn("Go on.", FEATURE_LOOP_REQUIRE_RESUME=thread)
        self.assertEqual(code, 0, err)
        argv = self.calls()[1]["argv"]
        self.assertEqual(argv[:3], ["exec", "resume", "--json"])
        self.assertEqual(argv[-2:], [thread, "Go on."])
        self.assertNotIn("-C", argv)  # a resumed thread keeps its folder
        # and not its sandbox or its approvals: a resumed turn that is not given them again is read-only
        for setting in ('sandbox_mode="workspace-write"', 'approval_policy="on-request"', 'approvals_reviewer="auto_review"'):
            self.assertIn(setting, argv)
        self.assertEqual([a for a in argv if "writable_roots" in a],
                         [a for a in self.calls()[0]["argv"] if "writable_roots" in a])
        self.assertEqual([a for a in argv if "sandbox_mode" in a or "approv" in a],
                         [a for a in self.calls()[0]["argv"] if "sandbox_mode" in a or "approv" in a])
        self.assertEqual(self.calls()[1]["cwd"], str(self.cwd))
        self.assertIn("report of turn 2", events[-1]["result"])
        self.assertEqual((self.binding()["thread"], self.binding()["attempts"]), (thread, 2))
        # Codex reports the thread's running total when a turn ends: the turn's own tokens are the rise
        usage = events[-1]["usage"]
        self.assertEqual((usage["input_tokens"], usage["cache_read_input_tokens"], usage["output_tokens"]), (400, 600, 40))
        self.assertEqual((self.binding()["tokens"]["input_tokens"], self.binding()["tokens"]["output_tokens"]), (2000, 80))
        attempts = sorted(p.name for p in (self.base / "state" / "attempts" / self.session).glob("*.jsonl"))
        self.assertEqual([a[:4] for a in attempts], ["001-", "002-"])
        self.assertEqual(self.client("exists", "--client", "codex", "--session", self.session, "--cwd", str(self.cwd))[0], 0)
        r = subprocess.run([sys.executable, str(TOOLS / "agent_client.py"), "thread", "--session", self.session, "--cwd", str(self.cwd)],
                           env=self.env, capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, thread))  # what a loop writes into its record
        self.assertEqual(self.client("thread", "--session", str(uuid.uuid4()), "--cwd", str(self.cwd))[0], 1)
        self.assertEqual(self.client("exists", "--client", "codex", "--session", str(uuid.uuid4()), "--cwd", str(self.cwd))[0], 1)

    @cost("tool")
    def test_a_client_that_resumes_another_thread_ends_the_turn_and_changes_nothing(self):
        self.turn()
        before = self.binding()
        code, events, err = self.turn(CODEX_STANDIN_MODES="ok,mismatch")
        self.assertEqual(code, 1)
        self.assertEqual(events[-1]["subtype"], "error_mismatched_thread")
        self.assertIn(f"is bound to {before['thread']}", events[-1]["result"])
        self.assertEqual(self.binding()["thread"], before["thread"])

    @cost("tool")
    def test_a_turn_that_fails_says_what_the_client_said_and_leaves_its_attempt_to_read(self):
        code, events, err = self.turn(CODEX_STANDIN_MODES="fail")
        self.assertNotEqual(code, 0)
        result = events[-1]
        self.assertEqual((result["subtype"], result["is_error"]), ("error_during_execution", True))
        self.assertIn("usage limit", result["result"])
        self.assertIn("usage limit", err)
        self.assertIn("turn.failed", Path(result["attempt"]).read_text())
        self.assertIsNotNone(self.binding())  # the thread exists: the next turn resumes it

    @cost("tool")
    def test_a_stream_that_ends_with_no_result_is_an_error_whatever_the_exit_status(self):
        code, events, err = self.turn(CODEX_STANDIN_MODES="truncated")
        self.assertNotEqual(code, 0)
        self.assertEqual(events[-1]["subtype"], "error_no_result")
        self.assertIn("no result", err)
        self.assertEqual([e["type"] for e in events], ["system", "result"])  # the broken lines are not the stream's
        self.assertIn("not an event at all", Path(events[-1]["attempt"]).read_text())  # but they are kept

    @cost("tool")
    def test_a_turn_that_is_stopped_takes_the_client_with_it_and_says_it_was_cancelled(self):
        said = self.base / "said"
        with said.open("w") as out:
            p = ends_with(self, subprocess.Popen(
                [sys.executable, str(TOOLS / "agent_client.py"), "run", "--client", "codex", "--session", self.session,
                 "--model", "claude-opus-5-6", "--effort", "high", "--cwd", str(self.cwd), "Wait."],
                cwd=self.cwd, env={**self.env, "CODEX_STANDIN_MODES": "hang"}, stdout=out, start_new_session=True))
        until(lambda: said.read_text().endswith("\n"), p)
        self.assertEqual(json.loads(said.read_text().splitlines()[0])["subtype"], "init")  # the thread is started and bound
        alive = running(p)
        self.assertEqual((p.pid in alive, len(alive)), (True, 2), "the turn and its client")
        p.send_signal(signal.SIGTERM)
        self.assertEqual(p.wait(timeout=30), 128 + signal.SIGTERM)
        self.assertEqual(json.loads(said.read_text().splitlines()[-1])["subtype"], "error_cancelled")
        self.assertEqual(running(p), [], "the turn waits for its client's end")
        self.assertIsNotNone(self.binding())

    @cost("tool")
    def test_a_turn_whose_reader_is_gone_is_stopped_and_still_reaches_its_record(self):
        # 2026-12-21: a stop closed the stream's reader first, the result then raised BrokenPipeError, and neither the
        # turn's finish record nor its exit status (120 instead of 143) said that it had been stopped.
        code = ("import os, signal, sys\n"
                "from factory.clients import agent_client\n"
                "stops = []\n"
                "signal.signal(signal.SIGTERM, lambda signum, _: stops.append(signum))\n"
                "reader, writer = os.pipe()\n"
                "os.dup2(writer, 1); os.close(writer); os.close(reader)\n"
                "before = len(os.listdir('/proc/self/fd'))\n"
                "for n in range(2): agent_client.emit({'n': n})\n"
                "assert len(os.listdir('/proc/self/fd')) == before\n"
                "sys.exit(128 + stops[0] if stops == [signal.SIGTERM] else 1)\n")
        ran = subprocess.run([sys.executable, "-c", code], cwd=TOOLS, capture_output=True, text=True, timeout=30)
        self.assertEqual((ran.returncode, ran.stderr), (128 + signal.SIGTERM, ""))

    @cost("tool")
    def test_a_thread_that_compacts_itself_in_a_turn_is_told_as_claude_codes_is(self):
        # Codex prints nothing for it: the adapter reads it from the thread's log, with the context's size
        home = str(self.base / "codex-home")
        code, events, _ = self.turn(CODEX_STANDIN_MODES="compacts", CODEX_HOME=home, AGENT_CLIENT_HOOKS="off")
        self.assertEqual(code, 0)
        boundary = [e for e in events if e.get("subtype") == "compact_boundary"]
        self.assertEqual([(b["compact_metadata"]["trigger"], b["compact_metadata"]["pre_tokens"]) for b in boundary], [("auto", 123456)])
        self.assertLess(events.index(boundary[0]), len(events) - 1)  # in the turn, before its result
        # the next turn of the thread does not tell of that one again, and tells of its own
        code, events, _ = self.turn("Go on.", CODEX_HOME=home, AGENT_CLIENT_HOOKS="off")
        self.assertEqual((code, [e for e in events if e.get("subtype") == "compact_boundary"]), (0, []))
        code, events, _ = self.turn("Go on.", CODEX_STANDIN_MODES="compacts", CODEX_HOME=home, AGENT_CLIENT_HOOKS="off")
        self.assertEqual(len([e for e in events if e.get("subtype") == "compact_boundary"]), 1)

    @cost("tool")
    def test_a_session_keeps_its_client_and_a_turn_needs_a_text_and_a_session_id(self):
        self.assertEqual(self.client("run", "--client", "claude", "--session", self.session, "--model", "claude-opus-5-6",
                                     "--effort", "high", "x")[0], 2)
        self.assertEqual(self.turn("   ")[0], 2)
        self.assertEqual(self.client("run", "--client", "codex", "--session", "not-an-id", "--model", "claude-opus-5-6",
                                     "--effort", "high", "x")[0], 2)
        code, _, err = self.client("run", "--client", "codex", "--session", self.session, "--model", "claude-sonnet-5-6",
                                   "--effort", "high", "x")
        self.assertEqual(code, 2)
        self.assertIn("no Codex model stands for claude-sonnet-5-6", err)
        self.assertEqual(self.calls(), [])


class TheBinding(unittest.TestCase):
    """What a session may be used for when its binding is damaged or its last turn has no recorded end. In process, and
    nothing here may start a client."""

    def setUp(self):
        self.cwd = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.dict(os.environ, {"AGENT_CLIENT_STATE": str(self.cwd / "state")}))
        for name in ("FEATURE_LOOP_REQUIRE_RESUME", "AGENT_CLIENT_CODEX", "AGENT_CLIENT_AGY"):
            os.environ.pop(name, None)
        self.popen = self.enterContext(mock.patch.object(agent_client.subprocess, "Popen", side_effect=AssertionError("a client was started")))
        self.enterContext(mock.patch.object(agent_client, "in_sight", return_value=None))  # it looks at every process here
        self.session = str(uuid.uuid4())
        self.path = self.cwd / "state" / f"{self.session}.json"
        self.path.parent.mkdir()
        self.me = processes.identity()
        self.ended = {**self.me, "started": self.me["started"] - 1}  # its number was given out again

    def ask(self, command, client="codex", *more):
        out, err = io.StringIO(), io.StringIO()
        named = [] if command in ("binding", "thread") else ["--client", client]
        turn = ["--model", "claude-opus-5-6", "--effort", "high", "Go on."] if command == "run" else []
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = agent_client.main([command, *named, "--session", self.session, "--cwd", str(self.cwd), *more, *turn])
        return code, out.getvalue(), err.getvalue()

    def bound(self, client="codex", **fields):
        self.path.write_text(json.dumps({"client": client, "thread": "t", "attempts": 2, "attempt": "kept/002.jsonl",
                                         "last": {"ended": "earlier", "exit": 0, "result": True}, **fields}))
        return self.path.read_bytes()

    # guards: esc-950f3a695cb74196a88dea4d1cf83875
    def test_a_damaged_binding_is_an_error_everywhere_and_never_a_new_conversation(self):
        whole = self.bound()
        for name, data in (("cut off", whole[:20]), ("empty", b""), ("no object", b"[]"), ("no thread", b'{"client": "codex"}'),
                           ("no text", b"\xff\xfe"), ("a folder", None), ("a dead link", "link")):
            self.path.unlink()
            if data is None:
                self.path.mkdir()
            elif data == "link":
                self.path.symlink_to("nowhere")
            else:
                self.path.write_bytes(data)
            with self.subTest(name), self.assertRaisesRegex(agent_client.Problem, "is damaged"):
                agent_client.binding(self.session, self.cwd)
            if isinstance(data, bytes):
                self.assertEqual(self.path.read_bytes(), data, "it is left as evidence")
            if data is None:
                self.path.rmdir()
                self.path.touch()
        self.path.unlink()
        self.path.write_text("{cut")
        for client in ("codex", "agy"):
            for command in ("run", "exists", "thread", "binding", "reconcile", *(["compact"] if client == "codex" else [])):
                with self.subTest(client=client, command=command):
                    code, out, err = self.ask(command, client)
                    self.assertEqual((code, out, self.path.read_text()), (2, "", "{cut"))
                    self.assertIn("is damaged", err)
        self.assertFalse((self.cwd / "state/attempts").exists())
        self.path.unlink()  # never bound: only this is no session
        self.assertEqual([self.ask(command)[0] for command in ("exists", "thread")], [1, 1])

    def test_a_binding_damaged_during_a_turn_stays_unusable_after_it(self):
        self.path.write_text("{cut")
        agent_client.bind(self.session, self.cwd, attempts=3, last={"ended": "now"})
        with self.assertRaisesRegex(agent_client.Problem, "is damaged"):
            agent_client.binding(self.session, self.cwd)

    # guards: esc-8fb31e026f804e918f05b18816822b1a
    def test_while_a_process_of_an_open_turn_may_run_nothing_else_uses_the_conversation(self):
        elsewhere = {**self.ended, "host": "another"}
        for name, pending in (("host", dict(host=self.me, client=self.ended)), ("client", dict(host=self.ended, client=self.me)),
                              ("client", dict(host=self.ended, client=elsewhere)), ("host", dict(host={"pid": 1}, client=None))):
            for client in ("codex", "agy"):
                before = self.bound(client, pending=pending)
                for command in ("run", "reconcile", *(["compact"] if client == "codex" else [])):
                    with self.subTest(name, client=client, command=command):
                        code, out, err = self.ask(command, client)
                        self.assertEqual((code, out), (2, ""))
                        self.assertIn(f"turn 2 of session {self.session} may still be running: its {name}", err)
                        self.assertEqual(self.path.read_bytes(), before)

    # guards: esc-8fb31e026f804e918f05b18816822b1a
    def test_a_missed_end_is_recorded_once_and_without_a_launch(self):
        for client in ("codex", "agy"):
            before = {**self.me, "boot": "earlier"}  # no process outlives a restart of the machine, also none that nobody noted
            for host, theirs in ((self.ended, self.ended), (self.ended, before), (before, "starting"), (before, None)):
                with self.subTest(client, host=host, theirs=theirs):
                    self.bound(client, pending=dict(host=host, client=theirs))
                    code, out, err = self.ask("reconcile", client)
                    self.assertEqual((code, json.loads(out)), (0, dict(client=client, session=self.session, thread="t", status="ready", recovered=True)))
                    self.assertIn("the end of turn 2", err)
                    now = json.loads(self.path.read_text())
                    self.assertNotIn("pending", now)
                    self.assertEqual((now["thread"], now["last"]), ("t", dict(ended=None, exit=None, result=None, missed="kept/002.jsonl")))
                    kept = self.path.read_bytes()
                    code, out, err = self.ask("reconcile", client)
                    self.assertEqual((code, json.loads(out)["recovered"], err, self.path.read_bytes()), (0, False, "", kept))
        self.assertEqual(self.ask("reconcile", "codex")[0], 2, "another client's session")

    def test_a_turn_is_marked_before_its_client_starts_and_not_after_that_failed(self):
        def start(*_, **__):  # the mark is there before any client is, or a host killed right now would leave none
            self.marks.append(json.loads(self.path.read_text()))
            raise FileNotFoundError(2, "No such file")
        self.marks, self.popen.side_effect = [], start
        for client in ("codex", "agy"):
            with self.subTest(client):
                self.bound(client)
                code, _, err = self.ask("run", client)
                self.assertEqual(code, 2)
                self.assertIn("could not start", err)
                self.assertEqual((self.marks[-1]["pending"], self.marks[-1]["attempts"]), (dict(host=self.me, client="starting"), 3))
                self.assertEqual(self.ask("exists", client)[0], 0)
                self.assertNotIn("pending", json.loads(self.path.read_text()))

    def killed(self, step):
        """Patches that end the launcher at STEP, as a kill would: nothing that it would do afterwards happens. Its own process
        is one that has ended, and a client counts in `clients` once the system was asked for it."""
        class Killed(BaseException):
            pass

        def popen(argv, **__):
            if Path(argv[0]).name not in ("codex", "agy"):  # a helper that is asked on the way to a launch
                raise FileNotFoundError(2, "No such file")
            if step == "marked":
                raise Killed
            self.clients += 1
            if step == "started":
                raise Killed
            return mock.Mock(pid=os.getpid())

        def identity(pid=None):
            if pid and step == "looked up":
                raise Killed
            return self.ended
        real = os.replace

        def replace(source, target):
            if step == "half noted" and self.clients:
                raise Killed
            real(source, target)
        self.popen.side_effect = popen
        return Killed, (mock.patch.object(agent_client.processes, "identity", identity), mock.patch.object(agent_client.os, "replace", replace))

    def killed_at_each_step(self, first):
        for client in ("codex", "agy"):
            for step in ("marked", "started", "looked up", "half noted"):
                with self.subTest(client, step=step), contextlib.ExitStack() as patched:
                    self.session, self.clients = str(uuid.uuid4()), 0
                    self.path = self.path.with_name(f"{self.session}.json")
                    if not first:
                        self.bound(client)
                    stop, patches = self.killed(step)
                    for patch in patches:
                        patched.enter_context(patch)
                    with self.assertRaises(stop):
                        self.ask("run", client)
                    patched.close()
                    mark = agent_client.first_turn(self.session, self.cwd) if first else self.path
                    kept, clients = mark.read_bytes(), self.clients
                    self.assertEqual(json.loads(kept)["pending"], dict(host=self.ended, client="starting"))
                    for command in ("run", "reconcile", *(["exists"] if first else ["compact"] if client == "codex" else []), "run"):
                        code, out, err = self.ask(command, client)
                        self.assertEqual((code, out, mark.read_bytes(), self.clients), (2, "", kept, clients))
                        self.assertIn("nobody noted whether that client runs", err)
                        self.assertIn(f"reconcile --client {client} --session {self.session} --no-client-runs", err)

    # guards: esc-64b3da3c19ee40e2b984b3e2185ec8f2
    def test_a_launcher_killed_while_it_starts_the_client_holds_a_first_turn(self):
        self.killed_at_each_step(first=True)

    # guards: esc-64b3da3c19ee40e2b984b3e2185ec8f2
    def test_a_launcher_killed_while_it_starts_the_client_holds_a_later_turn(self):
        self.killed_at_each_step(first=False)

    # guards: esc-64b3da3c19ee40e2b984b3e2185ec8f2
    def test_only_a_person_who_looked_settles_a_start_that_nobody_saw(self):
        for client in ("codex", "agy"):
            for first in (True, False):
                for theirs in ("starting", None):  # None: a mark from before 2027-01-01
                    with self.subTest(client, first=first, theirs=theirs):
                        def mark(host):
                            if first:
                                return self.lost(client, pending=dict(host=host, client=theirs))
                            agent_client.first_turn(self.session, self.cwd).unlink(missing_ok=True)
                            self.bound(client, pending=dict(host=host, client=theirs))
                            return self.path
                        path = mark(self.me)
                        self.assertIn("its host, process", self.ask("reconcile", client, "--no-client-runs")[2])
                        path = mark(self.ended)
                        kept = path.read_bytes()
                        code, out, err = self.ask("reconcile", client)
                        self.assertEqual((code, out, path.read_bytes()), (2, "", kept))
                        with mock.patch.object(agent_client, "in_sight", return_value=77):
                            code, out, err = self.ask("reconcile", client, "--no-client-runs")
                        self.assertEqual((code, out, path.read_bytes()), (2, "", kept))
                        self.assertIn("Process 77 was started for it", err)
                        code, out, err = self.ask("reconcile", client, "--no-client-runs")
                        self.assertEqual((code, json.loads(out)["status"], json.loads(out)["recovered"]), (0, "absent" if first else "ready", True))
                        self.assertIn("was missed", err)
                        with self.assertRaisesRegex(AssertionError, "a client was started"):  # and only now may a turn start
                            self.ask("run", client)
        for theirs, why in ((self.me, "its client, process"), ("ended", "is damaged")):  # neither is a matter of anybody's word
            self.bound(pending=dict(host=self.ended, client=theirs))
            self.assertIn(why, self.ask("reconcile", "codex", "--no-client-runs")[2])

    def test_a_compaction_is_marked_and_holds_the_conversation_like_a_turn(self):
        last = {"ended": "earlier", "exit": 0, "result": True}
        for client, why in ((self.me, "a compaction of session .* may still be running: its client"), ("starting", "a compaction of session .* nobody noted")):
            self.bound(pending=dict(host=self.ended, client=client, compaction="kept/002.compact.jsonl"))
            kept = self.path.read_bytes()
            for command in ("run", "compact", "reconcile"):
                with self.subTest(why, command=command):
                    code, _, err = self.ask(command)
                    self.assertEqual((code, self.path.read_bytes()), (2, kept))
                    self.assertRegex(err, why)
        for client, more in ((self.ended, ()), ("starting", ("--no-client-runs",))):
            self.bound(pending=dict(host=self.ended, client=client, compaction="kept/002.compact.jsonl"))
            code, out, err = self.ask("reconcile", "codex", *more)
            self.assertEqual((code, json.loads(out)["recovered"]), (0, True))
            self.assertIn("the end of a compaction", err)
            now = json.loads(self.path.read_text())
            self.assertEqual((now["last"], now["attempts"], "pending" in now), (last, 2, False), "the last turn keeps its own end")
        self.bound(pending=dict(host=self.ended, client=self.ended, compaction=3))
        self.assertIn("is damaged", self.ask("run")[2])

        def start(*_, **__):
            marks.append(json.loads(self.path.read_text())["pending"])
            raise FileNotFoundError(2, "No such file")
        marks, self.popen.side_effect = [], start
        self.bound()
        self.assertIn("could not start the app server", self.ask("compact")[2])
        self.assertEqual((marks[-1]["host"], marks[-1]["client"]), (self.me, "starting"))
        self.assertRegex(marks[-1]["compaction"], r"/002-.*\.compact\.jsonl$")
        self.assertNotIn("pending", json.loads(self.path.read_text()))

    def test_a_command_that_was_overtaken_starts_nothing_and_changes_nothing(self):
        alone, lost = agent_client.alone, dict(host=self.ended, client=self.ended)
        self.enterContext(mock.patch.object(agent_client, "root_of", return_value=self.cwd))  # it asks jj
        theirs = dict(attempts=3, pending=dict(host=self.me, client="starting"))

        @contextlib.contextmanager
        def late(session, cwd):  # the other command took the session after this one had looked at it
            kept.append(self.bound(**theirs))
            with alone(session, cwd):
                yield
        for name, before, commands in (("ready", {}, ("run", "compact")), ("a missed end", dict(pending=lost), ("run", "compact", "reconcile")),
                                       ("a missed compaction", dict(pending=dict(lost, compaction="kept/002.compact.jsonl")), ("run", "compact", "reconcile")),
                                       ("no conversation yet", None, ("run",))):
            for command in commands:
                with self.subTest(name, command=command), mock.patch.object(agent_client, "alone", late):
                    kept = []
                    self.path.unlink(missing_ok=True) if before is None else self.bound(**before)
                    code, _, err = self.ask(command)
                    self.assertEqual((code, [self.path.read_bytes()]), (2, kept))
                    self.assertIn("another command has used session", err)
                    self.assertFalse(agent_client.first_turn(self.session, self.cwd).exists())
        self.popen.assert_not_called()

    # guards: esc-f915007f730a4762b1e4163713a832cf
    def test_a_command_is_overtaken_as_well_if_the_other_one_has_finished_in_the_same_second(self):
        alone = agent_client.alone
        self.enterContext(mock.patch.object(agent_client, "root_of", return_value=self.cwd))  # it asks jj
        self.enterContext(mock.patch.object(agent_client, "now", return_value="this second"))

        @contextlib.contextmanager
        def late(session, cwd):  # a whole compaction passes between the look of this command and its claim
            with mock.patch.object(agent_client, "alone", alone):
                agent_client.claim(session, cwd, agent_client.binding(session, cwd), pending=dict(host=self.me, client="starting", compaction="kept/002.compact.jsonl"))
            left.append(agent_client.bind(session, cwd, compacted="this second", pending=None))
            with alone(session, cwd):
                yield
        for command in ("compact", "run"):
            with self.subTest(command), mock.patch.object(agent_client, "alone", late):
                left = []
                self.bound(updated="this second", compacted="this second", session=self.session)
                before = json.loads(self.path.read_text())
                code, _, err = self.ask(command)
                self.assertEqual((code, json.loads(self.path.read_text())), (2, left[0]))
                self.assertIn("another command has used session", err)
                self.assertEqual({**left[0], "claims": None}, {**before, "claims": None}, "only the counter tells")
        self.popen.assert_not_called()

    def test_a_client_that_cannot_be_given_its_text_leaves_nothing_behind(self):
        for error in (ValueError("embedded null byte"), OSError(7, "Argument list too long")):
            def popen(argv, error=error, **__):
                raise error if Path(argv[0]).name in ("codex", "agy") else FileNotFoundError(2, "No such file")
            self.popen.side_effect = popen
            for client in ("codex", "agy"):
                with self.subTest(client, error=error):
                    self.path.unlink(missing_ok=True)
                    self.assertRegex(self.ask("run", client)[2], "could not start .*(null byte|too long)")
                    self.assertEqual(self.ask("exists", client)[0], 1)
                    self.bound(client)
                    self.assertRegex(self.ask("run", client)[2], "could not start .*(null byte|too long)")
                    self.assertNotIn("pending", json.loads(self.path.read_text()))

    def lost(self, client="codex", said="", **fields):
        """A first turn whose host was killed before its thread was bound. SAID is what the client had sent."""
        self.path.unlink(missing_ok=True)
        first = agent_client.first_turn(self.session, self.cwd)
        first.parent.mkdir(parents=True, exist_ok=True)
        attempt = first.with_name("001.jsonl")
        attempt.write_text(said)
        first.write_text(json.dumps({"client": client, "model": "m", "effort": "high", "attempts": 1, "attempt": str(attempt), "started": "then",
                                     "pending": dict(host=self.ended, client=self.ended), **fields}))
        return first

    # guards: esc-f8b1e6b78ea04a8384a470a42ee2d3e3
    def test_a_lost_first_turn_holds_its_session_until_it_is_reconciled(self):
        for client in ("codex", "agy"):
            for pending, why in ((dict(host=self.ended, client=self.me), "its client, process"), (dict(host=self.me, client="starting"), "its host, process"),
                                 (dict(host=self.ended, client=self.ended), "reconcile --client"), (dict(host={**self.me, "boot": "earlier"}, client="starting"), "reconcile --client")):
                first = self.lost(client, pending=pending)
                kept = first.read_bytes()
                for command in ("run", "exists"):
                    with self.subTest(client=client, why=why, command=command):
                        code, out, err = self.ask(command, client)
                        self.assertEqual((code, out, first.read_bytes()), (2, "", kept))
                        self.assertIn(why, err)
                if "process" in why:
                    code, _, err = self.ask("reconcile", client)
                    self.assertEqual((code, first.read_bytes()), (2, kept))
                    self.assertIn(why, err)
            self.assertEqual(self.ask("reconcile", "agy" if client == "codex" else "codex")[0], 2, "another client's turn")
            first.write_text("{cut")
            for command in ("run", "exists", "reconcile"):
                self.assertIn("is damaged", self.ask(command, client)[2])
        self.popen.assert_not_called()

    # guards: esc-493826d1720e4ec6a4b029efccdade39
    def test_a_malformed_mark_of_an_open_turn_holds_its_session_with_a_reason(self):
        """Of a mark that nobody can read it is unknown whether a client is at work, for a first turn and for a later one."""
        marks = ("text", [], {}, dict(host="x"), dict(host=None, client=self.ended), dict(client=self.ended), dict(host=self.ended, client=3),
                 dict(host=self.ended, client={}), dict(host=dict(self.ended, pid="1")))
        for pending in marks:
            for first in (True, False):
                path = self.lost(pending=pending) if first else self.path
                if not first:
                    agent_client.first_turn(self.session, self.cwd).unlink()
                    self.bound(pending=pending)
                kept = path.read_bytes()
                for command in ("run", "exists", "reconcile"):
                    with self.subTest(pending=pending, first=first, command=command):
                        code, out, err = self.ask(command)
                        self.assertEqual((code, out, path.read_bytes()), (2, "", kept))
                        self.assertIn("is damaged", err)
        first = self.lost()
        whole = json.loads(first.read_text())
        for wrong in (dict(whole, client=1), dict(whole, client=""), dict(whole, attempt=1), None):
            first.unlink()
            first.symlink_to("nowhere") if wrong is None else first.write_text(json.dumps(wrong))
            for command in ("run", "exists", "reconcile"):
                with self.subTest(wrong=wrong, command=command):
                    code, out, err = self.ask(command)
                    self.assertEqual((code, out), (2, ""))
                    self.assertIn("is damaged", err)
        self.popen.assert_not_called()

    # guards: esc-f8b1e6b78ea04a8384a470a42ee2d3e3
    def test_reconcile_finds_the_conversation_of_a_lost_first_turn_or_frees_the_session(self):
        named = dict(codex=dict(type="thread.started", thread_id="t"), agy=dict(event="init", init=dict(conversation_id="t")))
        late = dict(codex=named["codex"], agy=dict(event="result", result=dict(conversation_id="t")))
        other = dict(codex=dict(type="turn.started"), agy=dict(event="step_update", step_update=dict(conversation_id="child")))
        for client in ("codex", "agy"):
            for events, thread in (([other], None), ([], None), ([named], "t"), ([other, late], "t")):
                with self.subTest(client, thread=thread, events=len(events)):
                    first = self.lost(client, "{cut\n[1]\n" + "".join(json.dumps(e[client]) + "\n" for e in events))
                    code, out, err = self.ask("reconcile", client)
                    self.assertEqual((code, json.loads(out)), (0, dict(client=client, session=self.session, thread=thread, recovered=True,
                                                                       status="ready" if thread else "absent")))
                    self.assertIn("the end of the first turn", err)
                    self.assertFalse(first.exists())
                    if thread:
                        bound = json.loads(self.path.read_text())
                        self.assertEqual({k: bound.get(k) for k in ("client", "thread", "model", "attempts", "started", "pending")},
                                         dict(client=client, thread="t", model="m", attempts=1, started="then", pending=None))
                        self.assertEqual(bound["last"]["missed"], str(first.with_name("001.jsonl")))
                    else:
                        self.assertTrue(first.with_name("001.missed.json").exists(), "kept as evidence")
                        self.assertEqual(self.ask("exists", client)[0], 1)
                        with self.assertRaisesRegex(AssertionError, "a client was started"):  # and only now may a turn start
                            self.ask("run", client)

    # guards: esc-f8b1e6b78ea04a8384a470a42ee2d3e3
    def test_the_first_turn_is_on_record_before_its_client_starts_and_only_one_can_win(self):
        seen, starts = [], []

        def start(argv, **__):
            if Path(argv[0]).name != client:  # a helper that is asked on the way to a launch
                raise FileNotFoundError(2, "No such file")
            starts.append(client)
            self.assertEqual(len(starts), len(set(starts)), "a second client was started")
            first = agent_client.first_turn(self.session, self.cwd)
            seen.append(json.loads(first.read_text()))
            with mock.patch.object(agent_client, "unnamed", return_value=None):  # the other one looked just before this record was made
                seen.append(self.ask("run", client))
            self.assertEqual(json.loads(first.read_text()), seen[-2])
            raise FileNotFoundError(2, "No such file")
        self.popen.side_effect = start
        for client in ("codex", "agy"):
            with self.subTest(client):
                self.assertIn("could not start", self.ask("run", client)[2])
                self.assertEqual((seen[-2]["client"], seen[-2]["pending"], seen[-2]["attempts"]), (client, dict(host=self.me, client="starting"), 1))
                self.assertEqual(seen[-1][0], 2)
                self.assertIn("another first turn", seen[-1][2])
                self.assertEqual(self.ask("exists", client)[0], 1, "a client that could not start leaves nothing behind")
        self.assertEqual(starts, ["codex", "agy"])

    def test_only_an_ended_process_is_gone(self):
        for who, gone in ((self.me, False), (self.ended, True), ({**self.me, "boot": "earlier"}, True),
                          ({**self.ended, "host": "another", "boot": "earlier"}, False), ({**self.ended, "space": 1}, False),
                          ({**self.me, "pid": 2**22 + 1}, True), ({}, False), ({**self.me, "pid": "?"}, False)):
            with self.subTest(who):
                self.assertIs(processes.gone(who), gone)
        for who, again in ((self.me, False), (self.ended, False), ({**self.me, "boot": "earlier"}, True), ({"pid": 1}, False), (None, False),
                           ({**self.me, "host": "another", "boot": "earlier"}, False), ({**self.me, "boot": ""}, False)):
            with self.subTest(restarted=who):
                self.assertIs(processes.restarted(who), again)


class AfterATurn(Fixture):
    """What the checkout's hooks do for a session is done by the adapter for a turn it ran: a fresh workspace is
    not a project Codex trusts, so its own hooks are not loaded there."""

    def setUp(self):
        super().setUp()
        tools = self.cwd / "llm-dlc" / "tools"
        tools.mkdir(parents=True)
        self.hooks = self.base / "hooks.jsonl"
        # sync.py's stand-in: it writes down which hook it was run as, what it was given and for which session
        (tools / "sync.py").write_text(
            "import json, os, sys\n"
            f"open({str(self.hooks)!r}, 'a').write(json.dumps({{'hook': sys.argv[1], 'payload': json.load(sys.stdin), 'cwd': os.getcwd(),\n"
            "    'thread': os.environ.get('CODEX_THREAD_ID'), 'claude': os.environ.get('CLAUDE_CODE_SESSION_ID')}) + '\\n')\n")
        self.env["CODEX_HOME"] = str(self.base / "codex-home")
        subprocess.run(["jj", "--quiet", "git", "init", str(self.cwd)], check=True, capture_output=True,
                       env={**self.env, "JJ_USER": "Made Up", "JJ_EMAIL": "made@up.invalid", "JJ_CONFIG": os.devnull})

    def ran(self) -> list[dict]:
        return [json.loads(line) for line in self.hooks.read_text().splitlines()] if self.hooks.exists() else []

    @cost("tool")
    def test_the_end_of_a_turn_runs_the_stop_hook_with_the_payload_codex_gives_one(self):
        code, events, err = self.turn(CLAUDE_CODE_SESSION_ID="11111111-1111-4111-8111-111111111111", JJ_CONFIG=os.devnull)
        self.assertEqual(code, 0, err)
        thread = self.binding()["thread"]
        (ran,) = self.ran()
        self.assertEqual((ran["hook"], ran["payload"]["hook_event_name"], ran["payload"]["session_id"], ran["thread"], ran["claude"]),
                         ("hook", "Stop", thread, thread, None))
        self.assertEqual(Path(ran["payload"]["transcript_path"]).name, f"rollout-2026-01-01T00-00-00-{thread}.jsonl")
        self.assertEqual(Path(ran["cwd"]), self.cwd)
        self.assertEqual(events[-1]["subtype"], "success")  # the hooks come before the result: the turn is over when they are
        self.assertFalse(Path(events[-1]["attempt"]).with_suffix(".hooks.log").exists())  # a hook with nothing to say leaves no file

    @cost("tool")
    def test_a_commit_made_without_sync_gets_the_commit_hook_and_a_hook_that_fails_stops_nothing(self):
        env = {"JJ_USER": "Made Up", "JJ_EMAIL": "made@up.invalid", "JJ_CONFIG": os.devnull}
        code, events, err = self.turn(CODEX_STANDIN_MODES="commit", **env)
        self.assertEqual(code, 0, err)
        self.assertEqual([(r["hook"], r["payload"]["hook_event_name"]) for r in self.ran()], [("hook-commit", "PostToolUse"), ("hook", "Stop")])
        self.assertIn("jj commit", self.ran()[0]["payload"]["tool_input"]["command"])
        self.assertEqual(self.ran()[0]["payload"]["tool_name"], "Bash")
        # a hook that fails is written beside the attempt, and the turn's result is its own
        (self.cwd / "llm-dlc/tools/sync.py").write_text("import sys\nprint('made-up failure', file=sys.stderr)\nsys.exit(3)\n")
        code, events, err = self.turn("Go on.", **env)
        self.assertEqual((code, events[-1]["subtype"]), (0, "success"))
        self.assertIn("made-up failure", Path(events[-1]["attempt"]).with_suffix(".hooks.log").read_text())
        # and with the hooks turned off, or no log of the thread to give them, nothing is run
        self.hooks.unlink()
        (self.cwd / "llm-dlc/tools/sync.py").write_text("raise SystemExit('not to be run')\n")
        self.assertEqual(self.turn("Go on.", AGENT_CLIENT_HOOKS="off", **env)[0], 0)
        self.assertFalse(Path(self.turn("Go on.", AGENT_CLIENT_HOOKS="off", **env)[1][-1]["attempt"]).with_suffix(".hooks.log").exists())


class HookFiles(unittest.TestCase):
    def test_codex_is_given_the_two_hook_commands_claude_code_is(self):
        repo = TOOLS.parent.parent
        claude = json.loads((repo / ".claude" / "settings.json").read_text())["hooks"]
        codex = json.loads((repo / ".codex" / "hooks.json").read_text())["hooks"]
        def ends(hooks, event):
            commands = [h["command"] for group in hooks[event] for h in group["hooks"]]
            return [cmd.rsplit("sync.py", 1)[1] for cmd in commands if "native_session.py" not in cmd]
        self.assertEqual((ends(codex, "Stop"), ends(codex, "PostToolUse")), (ends(claude, "Stop"), ends(claude, "PostToolUse")))
        self.assertEqual(ends(codex, "PostToolUse"), ['" hook-commit'])
        self.assertEqual([g["matcher"] for g in codex["PostToolUse"]
                          if any("sync.py" in h["command"] for h in g["hooks"])], ["^Bash$"])  # a shell command, as Codex names the tool
        # the adapter reads a command as the hook does, so the two never disagree on what a plain commit is
        from factory.older import sync
        self.assertEqual(agent_client.PLAIN_COMMIT.pattern, sync.PLAIN_COMMIT.pattern)


class Compacting(Fixture):
    @cost("tool")
    def test_a_compaction_is_asked_of_the_app_server_for_the_sessions_thread_and_waited_for(self):
        self.turn()
        thread = self.binding()["thread"]
        code, events, err = self.client("compact", "--client", "codex", "--session", self.session, "--cwd", str(self.cwd))
        self.assertEqual(code, 0, err)
        self.assertEqual(self.calls()[1]["argv"], ["app-server"])
        self.assertEqual((self.base / "codex" / "compacted").read_text().split(), [thread])
        self.assertEqual([(e["type"], e.get("subtype")) for e in events],
                         [("system", "init"), ("system", "compact_boundary"), ("result", "success")])
        self.assertEqual(events[1]["compact_metadata"]["trigger"], "manual")  # the loop asked: it is not a stuck session's
        self.assertIn("compacted", self.binding())
        # the thread goes on afterwards
        self.assertIn("report of turn 2", self.turn("Go on.")[1][-1]["result"])

    @cost("tool")
    def test_a_compaction_that_is_refused_or_has_no_thread_says_so(self):
        code, _, err = self.client("compact", "--client", "codex", "--session", self.session, "--cwd", str(self.cwd))
        self.assertEqual(code, 2)
        self.assertIn("no Codex thread", err)
        self.turn()
        code, events, err = self.client("compact", "--client", "codex", "--session", self.session, "--cwd", str(self.cwd),
                                        CODEX_STANDIN_COMPACT="fail")
        self.assertEqual(code, 1)
        self.assertEqual(events[-1]["subtype"], "error_during_execution")
        self.assertIn("not confirmed", err)


class InstructionSources(unittest.TestCase):
    # guards: esc-4fff77ff516b4b49ac58d979228c8077
    def test_agy_needs_the_shared_instructions_and_their_notes(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        (root / ".agents").mkdir()
        (root / ".agents/hooks.json").write_text('{"example": {}}')
        (root / "GEMINI.md").write_text("Read CLAUDE.md and llm-dlc/operating-notes.md")
        shared, notes = root / "CLAUDE.md", root / "llm-dlc/operating-notes.md"
        notes.parent.mkdir()
        notes.write_text("Private note")
        self.enterContext(mock.patch.object(agent_client, "root_of", return_value=root))
        self.enterContext(mock.patch.object(agy_client, "guard_problem", return_value=None))
        self.enterContext(mock.patch.object(agent_client.subprocess, "run", side_effect=AssertionError("started a client")))

        def check(expected):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                code = agent_client.main(["instructions", "--client", "agy", "--cwd", str(root)])
            self.assertEqual(code, int(bool(expected)))
            self.assertNotIn("Private", out.getvalue())
            result = json.loads(out.getvalue())
            self.assertEqual(result["client"], "agy")
            if expected:
                self.assertIn(expected, " ".join(result["problems"]))
                return
            self.assertEqual(result["verification"], "sources-only")
            self.assertNotIn("delivered", result)
            paths = [Path(row["path"]) for row in result["sources"]]
            self.assertCountEqual(paths, [root/"GEMINI.md", root/".agents/hooks.json", shared, notes])
            for path, row in zip(paths, result["sources"]):
                self.assertEqual(row["sha256"], hashlib.sha256(path.read_bytes()).hexdigest())

        check("CLAUDE.md")
        shared.write_text(" ")
        check("empty")
        shared.write_text("Private instructions for llm-dlc/operating-notes.md")
        check(None)
        notes.unlink()
        check("missing")
        with mock.patch("shutil.which", return_value="agy"):
            self.assertIn("operating-notes.md", " ".join(agent_client.agy_ready(root)))

    # guards: esc-ffc78cbb67e24af39b40cfd9692a168b
    def test_claude_sources_cannot_claim_codex_prompt_delivery(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        text = "Read llm-dlc/operating-notes.md before choosing a command.\n"
        (root / "CLAUDE.md").write_text(text)
        (root / "llm-dlc").mkdir()
        notes = root / "llm-dlc/operating-notes.md"
        notes.write_text("Local advice")
        self.enterContext(mock.patch.object(agent_client, "root_of", return_value=root))
        render = self.enterContext(mock.patch.object(agent_client.subprocess, "run",
                                                     return_value=SimpleNamespace(stdout=text, returncode=0)))

        def check(client, expected=0):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                code = agent_client.main(["instructions", "--client", client, "--cwd", str(root)])
            self.assertEqual(code, expected)
            result = json.loads(out.getvalue())
            self.assertEqual(result["client"], client)
            self.assertNotIn("Local advice", out.getvalue())
            self.assertNotIn("Private wording", out.getvalue())
            return result

        codex = check("codex")
        self.assertEqual(codex["delivered"], {"first": True, "last": True})
        self.assertIs(codex["projectTextMatches"], True)
        render.assert_called_once()
        render.reset_mock()
        claude = check("claude")
        self.assertEqual(claude["sources"], codex["sources"])
        self.assertEqual(claude["verification"], "sources-only")
        self.assertNotIn("delivered", claude)
        self.assertNotIn("projectTextMatches", claude)
        skill = root / ".claude/skills/pairs/SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("---\ndisable-model-invocation: true\n---\nPrivate wording")
        settings = root / ".claude/settings.json"
        settings.write_text('{"hooks":{}}')
        found = check("claude")
        self.assertEqual(found["skills"], {"pairs": {"userOnly": True}})
        self.assertEqual({Path(s["path"]) for s in found["sources"]}, {root/"CLAUDE.md", notes, skill, settings})
        self.assertTrue(all(len(s["sha256"]) == 64 for s in found["sources"]))
        for invalid in ("Private wording", "[]"):
            settings.write_text(invalid)
            self.assertTrue(check("claude", 1)["problems"])
        settings.unlink()
        notes.unlink()
        self.assertIn("missing", check("claude", 1)["problems"][0])
        (root / "CLAUDE.md").write_text("")
        self.assertIn("empty", check("claude", 1)["problems"][0])
        (root / "CLAUDE.md").unlink()
        self.assertTrue(check("claude", 1)["problems"])
        render.assert_not_called()


class TheInstructions(Fixture):
    """Whether Codex is given the checkout's own CLAUDE.md: rendered by the client, compared here, never printed."""

    def check(self, **env) -> tuple[int, dict]:
        r = subprocess.run([sys.executable, str(TOOLS / "agent_client.py"), "instructions", "--client", "codex", "--cwd", str(self.cwd)],
                           cwd=self.cwd, env={**self.env, **env}, capture_output=True, text=True, timeout=60)
        return r.returncode, json.loads(r.stdout)

    def write_instructions(self, lines: int = 12) -> str:
        text = "\n".join(f"- A made-up rule of this checkout, number {i}, long enough to be a marker." for i in range(lines)) + "\n"
        (self.cwd / "CLAUDE.md").write_text(text)
        return text

    @cost("tool")
    def test_the_live_file_is_found_in_what_the_client_would_be_given(self):
        self.write_instructions()
        code, out = self.check()
        self.assertEqual((code, out["problems"], out["delivered"]), (0, [], {"first": True, "last": True}))
        self.assertEqual(out["sources"][0]["path"], str(self.cwd / "CLAUDE.md"))
        self.assertEqual(len(out["sources"][0]["sha256"]), 64)
        self.assertIn("RUN_STREAMS_*", out["environment"]["removed"])
        # a file of notes the instructions point at is one more source, and one they do not name is a problem
        (self.cwd / "llm-dlc").mkdir()
        (self.cwd / "llm-dlc/operating-notes.md").write_text("# Notes\n")
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("llm-dlc/operating-notes.md is there and CLAUDE.md does not name it", out["problems"][0])
        with open(self.cwd / "CLAUDE.md", "a") as f:
            f.write("- Before a merge or a test run, read llm-dlc/operating-notes.md, which holds the rules of practice.\n")
        code, out = self.check()
        self.assertEqual((code, [Path(x["path"]).name for x in out["sources"]]), (0, ["CLAUDE.md", "operating-notes.md"]))
        self.assertNotIn("made-up rule", json.dumps(out))  # digests and pass or fail, never the text

    @cost("tool")
    def test_a_file_that_shadows_it_a_client_that_skips_it_and_one_too_long_are_each_a_problem(self):
        text = self.write_instructions()
        (self.cwd / "AGENTS.md").write_text("another set of instructions\n")
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("AGENTS.md shadows CLAUDE.md", out["problems"][0])
        (self.cwd / "AGENTS.md").unlink()
        cut = self.base / "cut.txt"
        cut.write_text(text[: len(text) // 2])  # the client's prompt holds the start and not the end
        code, out = self.check(CODEX_STANDIN_PROMPT=str(cut))
        self.assertEqual((code, out["delivered"]), (1, {"first": True, "last": False}))
        self.assertIn("does not hold CLAUDE.md's last line", out["problems"][0])
        self.write_instructions(lines=600)
        code, out = self.check()
        self.assertIn("over Codex's budget", " ".join(out["problems"]))
        (self.cwd / "CLAUDE.md").unlink()
        self.assertEqual(self.check()[0], 1)

    @cost("tool")
    def test_each_skill_is_one_source_both_clients_reach_and_a_user_only_skill_is_so_for_both(self):
        self.write_instructions()
        for name, head in (("work", ""), ("publish", "disable-model-invocation: true\n")):
            (self.cwd / ".claude/skills" / name).mkdir(parents=True)
            (self.cwd / ".claude/skills" / name / "SKILL.md").write_text(f"---\nname: {name}\n{head}---\n\n# {name}\n")
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertEqual(sorted(p.split(" has no")[0] for p in out["problems"] if "no relative link" in p), ["the skill publish", "the skill work"])
        self.assertIn("the skill publish is for the user alone to start in SKILL.md, and its agents/openai.yaml says otherwise",
                      " ".join(out["problems"]))
        (self.cwd / ".agents/skills").mkdir(parents=True)
        for name in ("work", "publish"):
            os.symlink(f"../../.claude/skills/{name}", self.cwd / ".agents/skills" / name)
        (self.cwd / ".claude/skills/publish/agents").mkdir()
        (self.cwd / ".claude/skills/publish/agents/openai.yaml").write_text("policy:\n  allow_implicit_invocation: false\n")
        code, out = self.check()
        self.assertEqual((code, out["problems"]), (0, []))
        self.assertEqual(out["skills"], {"publish": {"linked": True, "userOnly": True}, "work": {"linked": True, "userOnly": False}})
        self.assertEqual(len(out["sources"]), 3)  # the instructions and each skill, by path and digest
        # where the client's prompt lists its skills, a user-only one must not be among them
        listed = self.base / "listed.txt"
        listed.write_text((self.cwd / "CLAUDE.md").read_text() + "- work: x (file: r1/work/SKILL.md)\n- publish: y (file: r1/publish/SKILL.md)\n")
        code, out = self.check(CODEX_STANDIN_PROMPT=str(listed))
        self.assertEqual(code, 1)
        self.assertIn("the skill publish is offered to Codex's work turns", out["problems"][0])

    def test_a_skill_may_be_the_users_alone_in_codex_only_when_it_says_so(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        skill = root / ".claude/skills/run"
        (skill / "agents").mkdir(parents=True)
        (skill / "SKILL.md").write_text("---\nname: run\n---\n\n# run\n")
        (root / ".agents/skills").mkdir(parents=True)
        os.symlink("../../.claude/skills/run", root / ".agents/skills/run")
        (skill / "agents/openai.yaml").write_text("policy:\n  allow_implicit_invocation: false\n")
        problems: list[str] = []
        agent_client.skills(root, "", problems, [])
        self.assertIn("the two clients would differ", " ".join(problems))  # an undeclared difference is a problem
        (skill / "agents/openai.yaml").write_text("# person-only-for-codex: a watcher reloads it\npolicy:\n  allow_implicit_invocation: false\n")
        problems = []
        found = agent_client.skills(root, "- run: x (file: r1/run/SKILL.md)\n", problems, [])
        self.assertEqual(found["run"].get("codexUserOnly"), True)
        self.assertIn("the skill run is offered to Codex's work turns", " ".join(problems))  # listed: Codex would offer it
        problems = []
        agent_client.skills(root, "- other: x (file: r1/other/SKILL.md)\n", problems, [])
        self.assertEqual(problems, [])

    def test_this_checkouts_own_skills_are_linked_and_its_user_only_skills_say_so_for_codex(self):
        root = TOOLS.parents[1]
        problems: list[str] = []
        found = agent_client.skills(root, "", problems, [])
        self.assertEqual(problems, [])
        self.assertEqual(sorted(name for name, s in found.items() if s["userOnly"]), ["publish", "review-findings"])
        # The run skill is the user's alone to start in Codex (VF-045); Claude Code keeps model invocation.
        self.assertEqual(sorted(name for name, s in found.items() if s.get("codexUserOnly")), ["orchestrate-run"])
        self.assertTrue(all(s["linked"] for s in found.values()), found)

    def test_this_checkouts_instructions_send_no_work_turn_to_a_skill_only_a_person_starts(self):
        # Codex is given CLAUDE.md whole, and the check below it reads a skill's page named there as that skill
        # offered to a work turn, which refuses every Codex run at its start (2026-11-27: a link to the run skill's
        # page, added to CLAUDE.md and found by this check only after the commit).
        root = TOOLS.parents[1]
        found = agent_client.skills(root, "", [], [])
        given = (root / "CLAUDE.md").read_text()
        for name, skill in found.items():
            if skill["userOnly"] or skill.get("codexUserOnly"):
                self.assertNotIn(f"/{name}/SKILL.md", given, f"CLAUDE.md names the page of {name}, which only a person starts")
        self.assertFalse(any((root / name).exists() for name in agent_client.SHADOWS), "an AGENTS.md would shadow CLAUDE.md for Codex")


if __name__ == "__main__":
    unittest.main()
