#!/usr/bin/env python3
"""Tests for feature-loop.sh by itself, the loop under a run: what it does when a session compacts with no commit,
how it treats its systemd scope, that it runs from a copy of its script, what it refuses, and a
compaction before the first cycle that fails or is interrupted.
Run: python3 llm-dlc/tools/test_feature_loop.py
The script is run for real in a made-up jj repository, with a stand-in `claude` on PATH that plays a session: it
commits, or it compacts and waits to be told to go on. No model is called and nothing touches this repository or
~/.claude. test_single_run.py tests the same script through single_run.py, the tool that starts it."""
from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import unittest
from pathlib import Path

from factory import copies
from factory.briefs import conductor

TOOLS = Path(__file__).resolve().parent
sys.path.append(str(TOOLS.parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))

FIRST = "Do the made-up work, and say when it is done."
CONTINUE = "Go on with the made-up work."
PARENT = "0f0f0f0f-1111-4222-8333-444455556666"

# The stand-in: one invocation is one turn. It appends its arguments to $STANDIN_LOG and prints stream-json.
STANDIN = r'''#!/usr/bin/env python3
import json, os, re, subprocess, sys, time
from pathlib import Path

args = sys.argv[1:]
if os.environ.get("STANDIN_CHECK_EVENTS"):
    assert not any(k.startswith("ITL_EVENT_") for k in os.environ)
prompt, mode = args[args.index("-p") + 1], os.environ.get("STANDIN_MODE", "commit")
emit = lambda event: print(json.dumps(event), flush=True)
if prompt == "/compact" and os.environ.get("STANDIN_COMPACT") == "hang":  # under way, and waits to be interrupted
    with open(os.environ["STANDIN_LOG"], "a") as f:
        f.write(json.dumps({"args": args, "cwd": os.getcwd()}) + "\n")
    time.sleep(120)
refused = Path(os.environ["STANDIN_LOG"] + ".compaction-refused")
if prompt == "/compact" and os.environ.get("STANDIN_COMPACT") == "fail-once" and not refused.exists():
    refused.write_text("refused\n")  # the first compaction asked for fails as a client's error does, and no later one
    with open(os.environ["STANDIN_LOG"], "a") as f:
        f.write(json.dumps({"args": args, "cwd": os.getcwd()}) + "\n")
    emit({"type": "result", "subtype": "error_during_execution", "is_error": True, "result": "the made-up client could not compact",
          "num_turns": 1, "duration_ms": 1, "total_cost_usd": 0})
    sys.exit(1)

def commit():
    Path("work.txt").write_text("done at %s\n" % time.time())
    subprocess.run(["jj", "--quiet", "describe", "-m", "Do a piece of the made-up work"], check=True)
    subprocess.run(["jj", "--quiet", "new"], check=True)

if prompt.startswith(("Do the made-up work", "Go on with the made-up work")):
    if mode == "commit":
        commit()
    elif mode == "compact":
        emit({"type": "system", "subtype": "compact_boundary", "compact_metadata": {"trigger": "auto", "pre_tokens": 600000}})
        until = time.time() + float(os.environ.get("STANDIN_WAIT", 20))
        while time.time() < until and not Path(os.environ["STANDIN_GO"]).exists():
            time.sleep(0.1)
        if Path(os.environ["STANDIN_GO"]).exists():
            commit()
with open(os.environ["STANDIN_LOG"], "a") as f:
    f.write(json.dumps({"args": args, "cwd": os.getcwd(), "turn": os.environ.get("ITL_JOB_TURN"),
                        "watcher": any(k.startswith("FEATURE_LOOP_") for k in os.environ)}) + "\n")
emit({"type": "result", "subtype": "success", "result": "the stand-in's reply", "num_turns": 1, "duration_ms": 1,
      "total_cost_usd": 0})
'''


class LoopHistory(unittest.TestCase):
    @cost("tool")
    def test_after_mid_turn_silence_the_display_accepts_more_work_before_eof(self):
        import select

        # Keep the producer's pipe open until the watch says to continue.
        # Ending the stream earlier would withdraw the question instead.
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        folder = root / "llm-dlc/loop-summaries/single-demo"
        folder.mkdir(parents=True)
        (root / "jj").write_text("#!/bin/sh\necho first invented 1\n")
        (root / "jj").chmod(0o700)
        env = dict(PATH=f"{root}:{os.environ['PATH']}", HOME=str(root), PYTHONPATH=str(TOOLS),
                   PYTHONDONTWRITEBYTECODE="1", LOOP_CONDUCTOR=str(folder), FEATURE_LOOP_CONDUCTOR_WAIT="0",
                   LOOP_WATCH_BASE="first", LOOP_WATCH_NOTES=str(root / "notes"), LOOP_WATCH_MARK=str(root / "mark"))
        command = ["timeout", "15", "bash", "-c", 'source "$1" && show_progress', "fixture", str(TOOLS / "loop-common.sh")]
        with subprocess.Popen(command, cwd=root, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0) as display:
            display.stdin.write(b'{"type":"system","subtype":"compact_boundary","compact_metadata":{"trigger":"auto"}}\n')
            output = b""
            while b"the turn goes on" not in output:
                self.assertTrue(select.select([display.stdout], [], [], 5)[0], output)
                chunk = display.stdout.read(4096)
                self.assertTrue(chunk, output)
                output += chunk
            tail, _ = display.communicate(
                b'{"type":"assistant","message":{"content":[{"type":"text","text":"work after settlement"}]}}\n',
                timeout=5)
            self.assertEqual(display.returncode, 0)
        self.assertIn(b"says: work after settlement", tail)
        self.assertIn("no verdict came from the conductor", (root / "notes").read_text())
        self.assertFalse((root / "mark").exists())
        self.assertEqual([e["type"] for e in conductor.read_events(folder)], ["compaction"])

    def test_provisional_claude_totals_coalesce_and_only_confirmed_stdout_supplies_tools(self):
        from unittest.mock import patch
        import loop_events as loop
        import client_events as client
        import evidence_tags
        from test_factory_events import History
        observed, resume = threading.Event(), threading.Event()
        history = History(None)
        step, leg = "a"*32, "b"*32
        source = client.CLAUDE
        selection, = history.append([client.event(source, step + "/selection", "ContextSelected",
            dict(attempt=step, invocation=step, legBinding=leg, session="s", run="r", promptSha256="p"),
            inputs=[step, leg])])

        def send(rows):
            history.append(rows)
            if not observed.is_set():
                observed.set()
                resume.wait(2)

        with tempfile.TemporaryDirectory() as home, patch.object(loop.factory_launch, "destination") as destination:
            destination.return_value.append.side_effect = send
            marker = Path(home) / "feature-loop-observation.test"
            marker.touch(mode=0o600)
            marker.write_text(" ".join(["c"*32, step, leg, selection]))
            watcher = loop.ClaudeProgress(marker, "/fixture", False)
            opened = dict(type="assistant", message=dict(content=[dict(type="tool_use", input="private")]))
            finished = dict(type="user", message=dict(content=[dict(type="tool_result", content="private")]))
            watcher.see(dict(opened, parent_tool_use_id="private"))
            watcher.see(dict(type="result", parent_tool_use_id="private"))
            self.assertIsNone(watcher.thread)
            watcher.see(opened)
            try:
                self.assertTrue(observed.wait(1))
                live, = client.turns(history.rows.values())
                self.assertEqual(live["streamStatus"], "awaiting-verification")
                self.assertEqual(live["progress"]["started"], 1)
                self.assertEqual(live["tools"], [])
                watcher.see(finished)
                watcher.see(dict(type="result", result="private"))
                watcher.see(dict(type="system", subtype="task_notification", summary="private"))
                for _ in range(100):
                    watcher.see(opened)
                    watcher.see(finished)
                watcher.see(dict(type="result"))
                self.assertEqual(destination.return_value.append.call_count, 1)
            finally:
                resume.set()
                watcher.close(True)

        rows = list(history.rows.values())
        self.assertNotIn("private", json.dumps(rows))
        self.assertLessEqual(len(rows), 4)
        last = rows[-1]
        self.assertEqual(evidence_tags._default(last), "claude-progress")
        self.assertTrue(last["data"]["eof"])
        self.assertEqual([last["data"][key] for key in ("started", "finished", "results")], [101, 101, 2])
        for altered in (dict(last, data=dict(last["data"], started=True)),
                        dict(last, inputs=[selection, step, "c"*32])):
            gaps = []
            client.turns([*rows[:-1], altered], on_gap=gaps.append)
            self.assertEqual(gaps, [altered])
        root, = history.append([client.event(client.STREAM, step, "TurnObserved",
            dict(basis="stdout", turns=[dict(resultLine=2), dict(resultLine=9)]), inputs=[step])])
        history.rows[root]["stdout"] = step
        supplied = client.event(source, step + "/argv", "ContextSupplied", dict(attempt=step, promptSha256="p"),
                                inputs=[selection, root])
        shown, = client.turns([*history.rows.values(), dict(supplied, id=loop.identity(source, supplied["key"]))])
        self.assertEqual((shown["streamStatus"], shown["tools"], shown["progress"]["comparison"]),
                         ("verified", [], "mismatch"))
        for index in range(101):
            opened, = history.append([client.event(client.STREAM, f"{step}/{index}/1", "ToolStarted",
                                                   dict(tool="file_read"), inputs=[root])])
            closed, = history.append([client.event(client.STREAM, f"{step}/{index}/2", "ToolFinished",
                                                   dict(tool="file_read"), inputs=[root, opened])])
            history.rows[opened]["stdout"] = history.rows[closed]["stdout"] = step
        history.append([supplied])
        final, = client.turns(history.rows.values())
        self.assertEqual((len(final["tools"]), final["progress"]["comparison"]), (101, "match"))

    def test_claude_progress_lost_or_interrupted_does_not_hide_a_result(self):
        from unittest.mock import patch
        import loop_events as loop
        from test_factory_events import History
        step, leg = "a"*32, "b"*32
        with tempfile.TemporaryDirectory() as home, patch.object(loop.factory_launch, "destination") as target:
            marker = Path(home) / "feature-loop-observation.test"
            marker.touch(mode=0o600)
            marker.write_text(" ".join(["c"*32, step, leg, loop.identity(loop.SOURCE, step)]))
            watcher = loop.ClaudeProgress(marker, "/fixture", True)
            journal = History(None)
            target.return_value = journal
            watcher.see({"type": "assistant", "message": {"content": [{"type": "tool_use"}]}})
            watcher.close(False)
            sample, = journal.rows.values()
            self.assertFalse(sample["data"]["eof"])
            self.assertEqual(sample["inputs"][0], loop.identity(loop.CLAUDE, step + "/selection"))
            target.side_effect = TimeoutError
            dropped = loop.ClaudeProgress(marker, "/fixture", True)
            dropped.see(dict(type="result"))
            with patch("sys.stderr"):
                dropped.close(True)
            self.assertTrue(dropped.failed)
            target.side_effect = None
            progress = loop.Progress(marker, "/fixture", True)
            progress.result(dict(subtype="success"), None)
            self.assertEqual(list(journal.rows.values())[-1]["kind"], "CompactionResult")
            # A normal result followed immediately by EOF coalesces into one append.
            coalesced = History(None)
            target.return_value = coalesced
            single = loop.ClaudeProgress(marker, "/fixture", True)
            # Keep this assertion independent of scheduler latency between calls.
            single.RESULT_COALESCE = 10
            single.see(dict(type="result"))
            single.close(True)
            row, = coalesced.rows.values()
            self.assertEqual((row["data"]["results"], row["data"]["eof"]), (1, True))
            # A result on an open stream (e.g., awaiting a background task) still flushes before EOF.
            from types import SimpleNamespace
            woken = threading.Event()
            open_journal = History(None)
            def record_open(rows):
                open_journal.append(rows)
                woken.set()
            target.return_value = SimpleNamespace(append=record_open)
            open_stream = loop.ClaudeProgress(marker, "/fixture", True)
            try:
                open_stream.see(dict(type="result"))
                self.assertTrue(woken.wait(1))
                first, = open_journal.rows.values()
                self.assertEqual((first["data"]["results"], first["data"]["eof"]), (1, False))
            finally:
                open_stream.close(True)

    def test_each_result_and_consumed_verdict_follow_just_the_original_selection(self):
        from unittest.mock import patch
        import loop_events as loop
        import client_events
        from test_factory_events import History
        inv, session, leg, selection = (ch*32 for ch in "abcd")
        turn = dict(selection=selection, invocation=inv, itlSession=session, legBinding=leg,
                    client="claude", cycle=1, purpose="cycle")
        journal = History(Path("."))
        with tempfile.TemporaryDirectory() as home, patch.object(loop.factory_launch, "destination", return_value=journal):
            path = Path(home) / "feature-loop-observation.test"
            path.touch(mode=0o600)
            env = dict(ITL_EVENT_SESSION=session, ITL_EVENT_LOOP_KIND="cycle", ITL_EVENT_LOOP_CYCLE="1",
                       ITL_EVENT_LOOP_MARKER=str(path))
            loop.notify(env, journal, inv, leg, "claude", selection)
            progress = loop.Progress(path, "/fixture", False)
            progress.result(dict(parent_tool_use_id="private", subtype="success", num_turns=42), dict(turnUsd=1))
            progress.result(dict(subtype="success", num_turns=4, duration_ms=200, result="private",
                                 total_cost_usd=100), dict(turnUsd=0.25))
            progress.result(dict(subtype="error_failure", num_turns=True, duration_ms=-1,
                                 total_cost_usd=101), dict(turnUsd=float("nan")))
            progress.close()
            with patch.object(client_events, "active_leg"):
                loop.compaction_policy(journal, leg, session, 0, "claude", "completed")
            for name in ("prior.turn", "private.turn"):
                conductor.append_event(Path(home), type="run", needsVerdict=True,
                                       cycle=1, turn=name, session=session)
            loop.cycle_decision(journal, leg, session, 1, Path(home), "private.turn", inv, selection,
                                "continue", "watcher", True)
            with self.assertRaises(ValueError):
                loop.cycle_decision(journal, leg, session, 1, Path(home), "missing.turn", inv, selection,
                                    "continue", "watcher", True)
        rows = list(journal.rows.values())
        self.assertNotIn("private", json.dumps(rows))
        legs = {leg: {}}
        loop.attach(rows, legs, [turn], None)
        first, second = legs[leg]["results"]
        self.assertEqual((first["ordinal"], first["steps"], first["durationMs"], first["turnUsd"]), (1, 4, 200, 0.25))
        self.assertEqual((second["ordinal"], second["steps"], second["durationMs"], second["turnUsd"],
                          second["outcome"]), (2, None, None, None, "failed"))
        decision, = legs[leg]["cycleDecisions"]
        self.assertEqual((decision["selection"], decision["decision"], decision["question"]), (selection, "continue", 2))
        self.assertEqual(legs[leg]["compactionPolicy"][0]["outcome"], "completed")
        rows[0]["inputs"][1] = "f"*32
        rows[1]["data"]["turnUsd"] = True
        rows[2]["data"]["outcome"] = "skipped-auto"
        rows[3]["data"]["cycle"] = 2
        gaps, legs = [], {leg: {}, "f"*32: {}}
        loop.attach(rows, legs, [turn], gaps.append)
        self.assertEqual(gaps, rows)
        self.assertFalse(legs[leg])

    def test_no_watch_question_and_a_missing_observer_never_invent_a_verdict(self):
        from unittest.mock import patch
        import loop_events as loop
        import client_events
        from test_factory_events import History
        inv, session, leg, selection = (ch*32 for ch in "abcd")
        turn = dict(selection=selection, invocation=inv, itlSession=session, legBinding=leg,
                    client="agy", cycle=2, purpose="cycle")
        journal = History(Path("."))
        with patch.object(client_events, "active_leg"):
            loop.compaction_policy(journal, leg, session, 0, "agy", "skipped-auto")
            with self.assertRaises(ValueError):
                loop.compaction_policy(journal, leg, session, 0, "claude", "skipped-auto")
            with self.assertRaises(ValueError):
                loop.compaction_policy(journal, leg, session, 1, "claude", "skipped-fresh")
        with patch.object(loop.factory_launch, "destination", return_value=journal), \
                patch.dict(os.environ, {"FEATURE_LOOP_EVENT_CLI": "/fixture", "FEATURE_LOOP_EVENT_BINDING": leg}, clear=True):
            loop._observe("decision", session, "2", "unused.turn", inv, selection, "not-asked", "count", "yes")
            with self.assertRaises(ValueError):
                loop._observe("decision", session, "2", "unused.turn", inv, selection, "continue", "count", "yes")
            with self.assertRaises(ValueError):
                loop._observe("decision", session, "2", "unused.turn", inv, selection, "not-asked", "count", "maybe")
            with self.assertRaises(ValueError):
                loop._observe("decision", session, "2", "unused.turn", inv, selection, "continue", "watcher", "yes")
            with self.assertRaises(ValueError):
                loop._observe("decision", session, "2", "unused.turn", inv, selection, "stop", "timeout", "no")
            fallback = History(Path("."))
            with patch.object(loop.factory_launch, "destination", return_value=fallback):
                loop._observe("decision", session, "2", "unused.turn", inv, selection, "stop", "unavailable", "no")
            row, = fallback.rows.values()
            self.assertEqual(row["data"], dict(cycle=2, decision="stop", basis="unavailable",
                                               committed=False, question=None))
        legs = {leg: {}}
        loop.attach(journal.rows.values(), legs, [turn], None)
        policy, = legs[leg]["compactionPolicy"]
        self.assertEqual((policy["requested"], policy["outcome"]), ("compact-first", "skipped-auto"))
        decision, = legs[leg]["cycleDecisions"]
        self.assertEqual((decision["decision"], decision["question"]), ("not-asked", None))
        with tempfile.TemporaryDirectory() as home, patch("sys.stderr"):
            observer = loop.Progress(Path(home) / "missing", "/fixture", False)
            observer.result(dict(subtype="success"), None)
            self.assertTrue(observer.disabled)


@cost("tool")
class TheLoop(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.root = self.tmp / "checkout"
        tools = self.root / "llm-dlc/tools"
        tools.mkdir(parents=True)
        for name in ("feature-loop.sh", "loop-common.sh", "conductor.py", "run_common.py", "session_costs.py"):
            shutil.copy(TOOLS / name, tools / name)
        copies.bring(self.root)
        (self.root / ".gitignore").write_text("llm-dlc/loop-summaries/\n")
        bin = self.tmp / "bin"
        bin.mkdir()
        (bin / "claude").write_text(STANDIN)
        (bin / "claude").chmod(0o755)
        self.log, self.go = self.tmp / "standin.jsonl", self.tmp / "go"
        self.run_dir = self.root / "llm-dlc/loop-summaries/single-made-up"
        self.run_dir.mkdir(parents=True)
        (self.run_dir / "first.md").write_text(FIRST + "\n")
        (self.run_dir / "continue.md").write_text(CONTINUE + "\n")
        # Run inside a loop, the tests would otherwise inherit its run.
        mine = {k: v for k, v in os.environ.items()
                if not k.startswith(("FEATURE_LOOP_", "LOOP_WATCH_", "RUN_STREAMS_", "PROVE_LOOP_")) and k != "IN_THE_LOOP_MODE"}
        self.env = {**mine, "PATH": f"{bin}:{os.environ['PATH']}", "CLAUDE_CONFIG_DIR": str(self.tmp / "claude-config"),
                    "STANDIN_LOG": str(self.log), "STANDIN_GO": str(self.go), "XDG_RUNTIME_DIR": str(self.tmp),
                    "LOOP_CONDUCTOR": str(self.run_dir), "FEATURE_LOOP_RECORD_AS": "single-made-up",
                    "FEATURE_LOOP_FIRST": str(self.run_dir / "first.md"), "FEATURE_LOOP_CONTINUE": str(self.run_dir / "continue.md"),
                    "FEATURE_LOOP_UNCAPPED": "1", "FEATURE_LOOP_JUDGE_WAIT": "1",
                    "JJ_USER": "Made Up", "JJ_EMAIL": "made@up.invalid", "JJ_CONFIG": os.devnull}
        subprocess.run(["jj", "--quiet", "git", "init", str(self.root)], env=self.env, check=True, capture_output=True)
        subprocess.run(["jj", "--quiet", "describe", "-m", "The made-up checkout"], cwd=self.root, env=self.env, check=True)
        subprocess.run(["jj", "--quiet", "new"], cwd=self.root, env=self.env, check=True)

    def loop(self, *args, mode="commit", without=(), **env):
        kept = {k: v for k, v in self.env.items() if k not in without}
        return subprocess.run([str(self.root / "llm-dlc/tools/feature-loop.sh"), *(args or ("single-agent", "1"))], cwd=self.root,
                              env={**kept, "STANDIN_MODE": mode, **env}, capture_output=True, text=True, timeout=120)

    def calls(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []

    def texts(self):
        """The texts the session's work turns were given, in order."""
        given = [c["args"][c["args"].index("-p") + 1] for c in self.calls()]
        return [t for t in given if t.startswith(("Do the", "Go on"))]

    def events(self, kind):
        return [e for e in conductor.read_events(self.run_dir) if e.get("type") == kind]

    def record(self):
        return sorted((self.root / "llm-dlc/loop-summaries").glob("*-single-made-up.md"))[-1].read_text()

    def decide_when_asked(self, verdict, reason):
        """Answer the loop's first question from another thread, as a watcher waiting on it would."""
        def answer():
            until = time.time() + 60
            while time.time() < until:
                event = conductor.pending(self.run_dir)
                if event is not None and event.get("needsVerdict"):
                    self.asked = event
                    # As `single_run.py answer` does. The stand-in has no hook, and just goes on.
                    stop = (lambda: conductor.publish_locked(self.run_dir, "stop")) if verdict == "stop" else None
                    conductor.cmd_decide(self.run_dir, event["n"], verdict, reason, first=stop)
                    self.go.write_text("go\n")
                    return
                time.sleep(0.1)
        thread = threading.Thread(target=answer, daemon=True)
        thread.start()
        return thread

    # guards: esc-950f3a695cb74196a88dea4d1cf83875
    @cost("tool")
    def test_a_damaged_binding_stops_the_loop_before_a_turn(self):
        session = "5c0d9f3e-1111-4222-8333-944445555666"
        bound = self.root / "llm-dlc/loop-summaries/agent-sessions" / f"{session}.json"
        bound.parent.mkdir(parents=True)
        bound.write_text("{cut")
        shutil.copy(TOOLS / "agent_client.py", self.root / "llm-dlc/tools/agent_client.py")
        for client in ("codex", "agy"):
            with self.subTest(client):
                ran = self.loop(FEATURE_LOOP_CLIENT=client, FEATURE_LOOP_SESSION=session, AGENT_CLIENT_STATE=str(bound.parent),
                                AGENT_CLIENT_CODEX="/no/client", AGENT_CLIENT_AGY="/no/client")
                self.assertEqual(ran.returncode, 1, ran.stdout + ran.stderr)
                self.assertIn("is damaged", ran.stderr)
                self.assertIn(f"cannot go on with {client}", ran.stderr)
                self.assertNotIn("the first turn starts one", ran.stdout)
        self.assertEqual([p.name for p in bound.parent.iterdir()], [bound.name])

    @cost("tool")
    def test_a_lost_acknowledgement_never_replays_a_relative_count(self):
        # The process taking commands exits normally. Only the separate
        # acknowledgement fails, after the shell has changed its count.
        tool = self.root / "build/orchestration/runs/conductor.py"
        source = tool.read_text()
        tool.write_text(source.replace("    args = p.parse_args(argv)",
                                       '    if "--ack" in argv: return 1\n    args = p.parse_args(argv)'))
        with conductor.command_lock(self.run_dir):
            for line in ("stop", "+1"):
                conductor.publish_locked(self.run_dir, line)
        first = self.loop()
        self.assertEqual(first.returncode, 1, first.stdout)
        self.assertIn("1 cycle(s) to run", first.stdout)
        self.assertFalse(self.calls())
        pending, = self.run_dir.glob("commands.0.*.pending")
        self.assertEqual(pending.read_text(), "stop\n+1\n")
        tool.write_text(source)
        again = self.loop()
        self.assertEqual(again.returncode, 1)
        self.assertIn("no acknowledgement", again.stderr)
        self.assertFalse(self.calls())

    @cost("tool")
    def test_whitespace_only_command_batch_acknowledges_remaining_count_before_cycle_one(self):
        # A whitespace-only commands file before cycle 1 must still acknowledge
        # the initialized cycle count rather than failing --ack with empty remaining.
        (self.run_dir / "commands").write_text("\n")
        result = self.loop("single-agent", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        applied, = self.run_dir.glob("commands.0.*.applied-1")
        self.assertEqual(applied.read_text(), "\n")

    @cost("tool")
    def test_a_fresh_home_supplies_loop_scratch_without_runtime_settings(self):
        home = self.tmp / "fresh"
        home.mkdir()
        result = self.loop(without=("TMPDIR", "XDG_RUNTIME_DIR"), HOME=str(home))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.texts(), [FIRST])
        self.assertEqual(len(self.calls()), 3)
        scratch = home / ".cache/in-the-loop"
        self.assertTrue(scratch.is_dir())
        self.assertFalse(list(scratch.glob("feature-loop*")))

    @cost("tool")
    def test_unwrapped_cycle_compaction_and_summary_have_no_parent_observer(self):
        result = self.loop(ITL_EVENT_CLI="/ignored", ITL_EVENT_LEGS="",
                           ITL_EVENT_LEG="old", ITL_EVENT_INVOCATION="old", STANDIN_CHECK_EVENTS="1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.texts(), [FIRST])
        self.assertEqual(len(self.calls()), 3)

    @cost("tool")
    def test_optional_recording_can_drop_out_before_a_turn_or_its_summary(self):
        # On the cycle the recorder cannot write a start. By the summary
        # the binary itself is gone. Neither failure may stop the client.
        tools = self.root / "llm-dlc/tools"
        (tools / "claude_events.py").symlink_to(TOOLS / "claude_events.py")
        cli = self.tmp / "itl"
        cli.write_text('''#!/usr/bin/env python3
import os, sys
if sys.argv[1] == "help":
    print("--events-if-available")
    sys.exit(0)
assert sys.argv[1:5] == ["run", "--events-if-available", "--tools", "claude"]
assert os.environ["ITL_EVENT_LEG"] == "binding"
assert os.environ["ITL_EVENT_ATTEMPTS"] == "1"
assert os.environ["ITL_EVENT_ATTEMPT_ROSTER"] == "/chosen"
os.unlink(sys.argv[0])
args = sys.argv[sys.argv.index("--") + 1:]
os.execvpe(args[0], args, {k:v for k,v in os.environ.items() if not k.startswith("ITL_EVENT_")})
''')
        cli.chmod(0o700)
        standin = self.tmp / "bin/claude"
        standin.write_text(STANDIN.replace('args = sys.argv[1:]', '''
assert not any(k.startswith("ITL_EVENT_") for k in os.environ)
args = sys.argv[1:]
'''))
        r = self.loop(FEATURE_LOOP_EVENT_CLI=str(cli), FEATURE_LOOP_EVENT_BINDING="binding",
                      FEATURE_LOOP_EVENT_ATTEMPTS="1", FEATURE_LOOP_EVENT_ROSTER="/chosen",
                      ITL_EVENT_INVOCATION="watcher", ITL_EVENT_CLI="watcher")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(cli.exists())
        self.assertEqual(self.texts(), [FIRST])
        self.assertEqual(len(self.calls()), 3)
        self.assertIn("the stand-in's reply", self.record())
        self.assertFalse(list(self.tmp.glob("feature-loop-invocation.*")))

    @cost("tool")
    def test_a_compaction_with_no_commit_goes_on_when_the_watcher_says_so(self):
        thread = self.decide_when_asked("continue", "two test files green since the cycle began")
        r = self.loop(mode="compact")
        thread.join(5)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((self.asked["type"], self.asked["cycle"], self.asked["tokens"]), ("compaction", "1", 600000))
        self.assertEqual((self.asked["compactFirst"], self.asked["topLevelToolCalls"]), ("not-requested", 0))
        self.assertIn("during the cycle", self.asked["question"])
        self.assertIsNone(self.asked.get("item"))
        self.assertTrue(self.asked["transcript"].endswith(".jsonl"))
        record = self.record()
        self.assertIn("- cycle 1, ", record)
        self.assertIn("  - compacted with no commit at 600000 tokens; the conductor let the turn go on: two test files "
                      "green since the cycle began", record)

    @cost("tool")
    def test_a_compaction_with_no_commit_ends_the_loop_when_the_watcher_says_stop(self):
        thread = self.decide_when_asked("stop", "the same assertion has failed five times")
        r = self.loop(mode="compact")
        thread.join(5)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(self.asked["takesStop"])
        self.assertIn("  - compacted with no commit at 600000 tokens, and the conductor said stop: the same assertion has "
                      "failed five times", self.record())
        self.assertEqual(len(self.calls()), 3)  # the turn ended by itself. The compact and the summary followed it
        self.assertEqual(self.events("run"), [])

    @cost("timing", "real-time FEATURE_LOOP_CONDUCTOR_WAIT=1 deadline polling on live feature-loop.sh (~12-18 s); "
          "no longer checks live conductor verdict-timeout continuation in feature-loop.sh by default")
    def test_without_a_verdict_in_time_the_turn_goes_on(self):
        def later():  # the stand-in commits once the question's deadline is behind it
            until = time.time() + 60
            while time.time() < until:
                asked = [e for e in conductor.read_events(self.run_dir) if e.get("needsVerdict")]
                if asked and time.time() > asked[0]["deadline"] + 1.5:
                    self.go.write_text("go\n")
                    return
                time.sleep(0.1)
        thread = threading.Thread(target=later, daemon=True)
        thread.start()
        r = self.loop(mode="compact", FEATURE_LOOP_CONDUCTOR_WAIT="1")
        thread.join(5)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("  - compacted with no commit at 600000 tokens; no verdict came from the conductor in 1 s, and the "
                      "turn went on", self.record())

    @cost("tool")
    def test_a_turn_that_ends_by_itself_takes_its_question_back(self):
        self.go.write_text("go\n")  # the stand-in commits straight after it compacts: nobody answers, nobody needs to
        r = self.loop(mode="compact")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        (asked,), (withdrawn,) = self.events("compaction"), self.events("withdrawn")
        self.assertEqual((asked["needsVerdict"], withdrawn["event"]), (True, asked["n"]))
        self.assertNotIn("conductor", self.record())

    def capped(self, held: str):
        """The loop started where it must contain itself, with stand-ins for systemd: the scope of its name is
        active, and holds one process running `held`. systemd-run records what it was given and exits."""
        bin, cgroup = self.tmp / "bin", self.tmp / "cgroup" / "scope"
        cgroup.mkdir(parents=True, exist_ok=True)
        (bin / "systemctl").write_text(textwrap.dedent(f"""\
            #!/usr/bin/env bash
            echo "$*" >>{self.tmp}/systemctl.log
            case "$2" in
              is-active) [[ ! -e {self.tmp}/stopped ]] ;;
              show) echo /scope ;;
              stop) touch {self.tmp}/stopped ;;
            esac
        """))
        (bin / "systemd-run").write_text(f"#!/usr/bin/env bash\necho \"$*\" >{self.tmp}/systemd-run.log\n")
        for name in ("systemctl", "systemd-run"):
            (bin / name).chmod(0o755)
        left = subprocess.Popen(["bash", "-c", held], cwd=self.tmp)
        self.addCleanup(lambda: (left.kill(), left.wait()))
        (cgroup / "cgroup.procs").write_text(f"{left.pid}\n")
        return self.loop(without=("FEATURE_LOOP_UNCAPPED",), FEATURE_LOOP_MEMORY_MAX="64M",
                         FEATURE_LOOP_CGROUP_ROOT=str(self.tmp / "cgroup"))

    @cost("tool")
    def test_a_scope_holding_only_what_an_ended_loop_left_is_stopped_and_one_at_work_is_not(self):
        # A daemon the last leg left (2026-11-26: a dirmngr held a setup's scope for eight hours): stopped, and on.
        r = self.capped("exec -a 'dirmngr --daemon' sleep 60")
        self.assertIn("holds only what an ended loop left (1 process(es)): stopping it before the loop starts", r.stdout + r.stderr)
        self.assertIn("--user stop feature-loop-single-made-up.scope", (self.tmp / "systemctl.log").read_text())
        self.assertIn("--unit=feature-loop-single-made-up", (self.tmp / "systemd-run.log").read_text())
        # A loop at work (it runs from a private copy, feature-loop.XXXXXX): refused, and the scope is left alone.
        (self.tmp / "stopped").unlink()
        (self.tmp / "systemd-run.log").unlink()
        r = self.capped("exec -a 'bash /made/up/feature-loop.Ab12Cd single-agent' sleep 60")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("is a loop or an agent at work", r.stdout + r.stderr)
        self.assertFalse((self.tmp / "stopped").exists())
        self.assertFalse((self.tmp / "systemd-run.log").exists())

    @cost("tool")
    def test_a_loop_started_inside_another_loops_scope_is_refused(self):
        cgroup = self.tmp / "cgroup-file"
        cgroup.write_text("0::/user.slice/user@1001.service/app.slice/feature-loop-single-made-up-outer.scope\n")
        r = self.loop(without=("FEATURE_LOOP_UNCAPPED", "IN_THE_LOOP_NESTED_RUN"), FEATURE_LOOP_CGROUP_FILE=str(cgroup))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("would start inside the running loop feature-loop-single-made-up-outer.scope", r.stdout + r.stderr)
        self.assertEqual(self.calls(), [])  # no client was started

    def interrupted(self, **env):
        """The loop, interrupted (as `single_run.py stop --now` does it: the whole group) once the stand-in has been
        called: its exit status and what it printed. The loop is started with interrupts at their default, as
        single_run.py starts it: a test run begun with `&` in a script ignores them, and so would the loop."""
        p = subprocess.Popen([str(self.root / "llm-dlc/tools/feature-loop.sh"), "single-agent", "1"], cwd=self.root,
                             env={**self.env, "STANDIN_MODE": "commit", **env}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, start_new_session=True, preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))  # noqa: PLW1509  It only resets a signal.
        until = time.time() + 60
        while time.time() < until and not self.calls():
            time.sleep(0.05)
        os.killpg(p.pid, signal.SIGINT)
        out, _ = p.communicate(timeout=60)
        return p.returncode, out

    @cost("tool")
    def test_a_compaction_before_the_first_cycle_that_is_interrupted_or_fails_is_said(self):
        # Reviewed 2026-12-06: the loop's trap named the cycle, which has no number before the first one (`cycle: unbound
        # variable`, status 1, the record cut short).
        project = self.tmp / "claude-config/projects" / re.sub(r"[^A-Za-z0-9]", "-", str(self.root))
        project.mkdir(parents=True, exist_ok=True)
        (project / f"{PARENT}.jsonl").write_text("{}\n")
        continued = {"FEATURE_LOOP_SESSION": PARENT, "FEATURE_LOOP_COMPACT_FIRST": "1"}
        status, out = self.interrupted(**continued, STANDIN_COMPACT="hang")
        self.assertEqual(status, 130, out)
        self.assertNotIn("unbound variable", out)
        self.assertRegex(self.record().strip().splitlines()[-1], r"^Interrupted \S+ \S+ before cycle 1\.$")
        self.log.unlink()
        # A compaction that fails is said, and the first text is not lost to it.
        r = self.loop(**continued, STANDIN_COMPACT="fail-once")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        given = [c["args"][c["args"].index("-p") + 1] for c in self.calls()]
        self.assertEqual(given[:3], ["/compact", FIRST, "/compact"])
        (told,) = self.events("compaction")
        self.assertEqual((told["when"], told["session"], told["ok"]), ("before-first-cycle", PARENT, "no"))
        self.assertIn("the made-up client could not compact", told["failure"])
        self.assertRegex(self.record(), r"- before cycle 1, \S+ \S+: the continued session was to be compacted first, and the "
                                        r"compaction did not end well: ")

    @cost("tool")
    def test_the_loop_runs_from_a_copy_of_its_script(self):
        marker = self.tmp / "ran-the-new-text"
        script = self.root / "llm-dlc/tools/feature-loop.sh"

        def rewrite():  # what a landing between two cycles may do
            until = time.time() + 60
            while time.time() < until and not self.events("cycle-start"):
                time.sleep(0.05)
            script.write_text(f"#!/usr/bin/env bash\ntouch {marker}\nexit 7\n" + script.read_text())
        thread = threading.Thread(target=rewrite, daemon=True)
        thread.start()
        from factory.briefs.single_run import proof_guidance
        rule = proof_guidance({"phase": "domain", "kind": "product", "settings": {"proofMode": "single-parent"}})
        self.assertEqual(rule.split("\n\n")[0], "I trust you to carry this brief through in your own session. Choose how to break "
                               "down the work and which step to take next. Use another cycle when you need one. "
                               "Submit builds, jobs or tests when needed, and use their results to guide your next decision.")
        self.assertIn("summarize the outcome and its evidence in your closing message", rule)
        r = self.loop("single-agent", "2", FEATURE_LOOP_PROOF_GUIDANCE=rule, FEATURE_LOOP_SINGLE_PARENT="1")
        thread.join(5)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.texts(), [text + "\n\n" + rule for text in (FIRST, CONTINUE)])
        for call in self.calls():
            args = call["args"]
            self.assertEqual(args[args.index("--disallowedTools") + 1:][:2], ["Agent", "Task"])
        self.assertFalse(marker.exists())

    @cost("tool")
    def test_a_kind_of_loop_that_is_retired_and_a_run_without_its_caller_start_nothing(self):
        for kind in ("features", "prove-change", "llm-dlc/loops/made-up.md"):
            r = self.loop(kind)
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertIn(f"'{kind}' is not a loop this script runs any more", r.stderr)
            self.assertIn("llm-dlc/retired.md", r.stderr)
        r = self.loop(without=("FEATURE_LOOP_FIRST",))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("single-agent takes its run from FEATURE_LOOP_FIRST; start it with llm-dlc/tools/single_run.py", r.stderr)
        self.assertEqual(self.loop("single-agent", "soon").returncode, 2)  # a count that is no count
        self.assertEqual(self.calls(), [])
        self.assertEqual(list((self.root / "llm-dlc/loop-summaries").glob("*.md")), [])  # and no record of a run


if __name__ == "__main__":
    unittest.main()
