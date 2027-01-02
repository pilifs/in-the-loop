#!/usr/bin/env python3
"""Tests for a single agent's run: single_run.py, the watcher's tools, and feature-loop.sh's `single-agent` loop,
run for real in a made-up jj repository with a stand-in `claude` on PATH that records how it was called and plays
a session: it commits, does nothing, or waits to be told to go on.
Run: python3 llm-dlc/tools/test_single_run.py
No model is called and nothing touches this repository or ~/.claude: the loop's scripts are copied into a
temporary directory, and CLAUDE_CONFIG_DIR points beside it."""
from __future__ import annotations

import contextlib
import hashlib
import io
import itertools
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from factory.briefs import conductor
import decisions
from factory import copies
from factory.briefs import single_run
import trace_publisher

TOOLS = Path(__file__).resolve().parent
CODEX_STANDIN = str(TOOLS.parents[1] / "build/orchestration/clients/codex_standin.py")
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from child_processes import ends_with, until  # noqa: E402

PARENT = "0f0f0f0f-1111-4222-8333-444455556666"
PROMPT = "Make the made-up thing work, and say when it does."
CONTINUE = "Go on with the made-up thing."
def a_call(**usage) -> dict:
    """One line of a made-up Claude Code transcript: a model call of the session itself, with its usage and no text."""
    return {"type": "assistant", "timestamp": "2026-12-03T06:27:00.000Z", "message": {"model": "claude-fable-5-2", "content": [], "usage": usage}}


# The stand-in: one invocation is one turn. It appends its arguments to $STANDIN_LOG and prints stream-json.
STANDIN = r'''#!/usr/bin/env python3
import json, os, re, subprocess, sys, time
from pathlib import Path

args = sys.argv[1:]
value = lambda flag: args[args.index(flag) + 1] if flag in args else None
prompt = value("-p")
projects = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "projects" / re.sub(r"[^A-Za-z0-9]", "-", os.getcwd())
emit = lambda event: print(json.dumps(event), flush=True)
call = {"args": args, "cwd": os.getcwd()}
log = Path(os.environ["STANDIN_LOG"])
work = prompt != "/compact" and not prompt.startswith(("The feature loop is ending", "This conversation goes on"))
turns = sum(1 for line in log.read_text().splitlines() if json.loads(line).get("work")) if log.exists() else 0
invocation = len(log.read_text().splitlines()) if log.exists() else 0
modes = os.environ.get("STANDIN_MODES", "commit").split(",")
mode = modes[min(turns, len(modes) - 1)]
session = value("--session-id") or value("--resume")
if work:
    call["work"] = True
    def told():  # after each tool call, as the client does it: the hooks it was given, and what they say
        for group in json.loads(value("--settings") or "{}").get("hooks", {}).get("PostToolUse", []):
            for hook in group["hooks"]:
                r = subprocess.run(hook["command"], shell=True, input="{}", stdout=subprocess.PIPE, text=True, check=True)
                if r.stdout:
                    call.setdefault("told", []).append(json.loads(r.stdout)["reason"])
        return "told" in call
    if mode == "wait":
        until = time.time() + 30
        while time.time() < until and not Path(os.environ["STANDIN_GO"]).exists() and not told():
            time.sleep(0.1)
    if mode in ("commit", "wait", "stale"):
        Path("work.txt").write_text("turn %d at %s\n" % (turns + 1, time.time()))
        subprocess.run(["jj", "--quiet", "describe", "-m", "Made-up work, turn %d" % (turns + 1)], check=True)
        subprocess.run(["jj", "--quiet", "new"], check=True)
    if mode == "stale":
        # another session, in a workspace of its own, puts a commit under this turn's at the same moment: the
        # files this workspace should have change, and jj here refuses every command until it is brought up to date
        other = Path(os.environ["STANDIN_OTHER"])
        if not other.exists():
            subprocess.run(["jj", "--quiet", "workspace", "add", "--name", "other", "-r", "default@--", str(other)], check=True)
        (other / "other.txt").write_text("another session's file\n")
        subprocess.run(["jj", "--quiet", "describe", "-m", "Another session's commit"], cwd=other, check=True)
        subprocess.run(["jj", "--quiet", "rebase", "-s", "default@-", "-d", "other@"], cwd=other, check=True)
    elif mode == "leave":
        Path("left.txt").write_text("not committed\n")
projects.mkdir(parents=True, exist_ok=True)
with open(projects / (session + ".jsonl"), "a") as f:
    f.write("{}\n")
signed_out = Path(os.environ["STANDIN_LOG"] + ".signed-out")
if prompt == "/compact" and os.environ.get("STANDIN_COMPACT") == "signed-out-once" and not signed_out.exists():
    # The first compaction asked for is answered as on 2026-12-04, when the client's login had run out; no later one is.
    signed_out.write_text("once\n")
    with open(log, "a") as f:
        f.write(json.dumps(call) + "\n")
    emit({"type": "result", "subtype": "success", "is_error": True, "num_turns": 1, "duration_ms": 1, "total_cost_usd": 0, "session_id": session,
          "result": "Failed to authenticate: this login reached its time limit and cannot be renewed"})
    sys.exit(1)
# what the session's shell sees of the run that started it
call["run"] = sorted(k for k in os.environ if k.startswith(("RUN_STREAMS_", "FEATURE_LOOP_", "LOOP_WATCH_", "PROVE_LOOP_", "ITL_EVENT_"))
                     or k == "LOOP_CONDUCTOR")
with open(log, "a") as f:
    f.write(json.dumps(call) + "\n")
# As Claude Code reports it: the session's running total. STANDIN_TOTALS gives one for each invocation, in order.
given = [float(x) for x in os.environ.get("STANDIN_TOTALS", "").split(",") if x]
total = given[min(invocation, len(given) - 1)] if given else 0.5 * (invocation + 1)  # every turn costs $0.50
emit({"type": "result", "subtype": "success", "result": "the stand-in's report of turn %d (%s)" % (turns + 1, mode),
      "num_turns": 1, "duration_ms": 1, "total_cost_usd": total, "session_id": session, "uuid": "standin-%d" % invocation})
'''


class LoopEnvironment(unittest.TestCase):
    def test_open_direction_survives_a_results_claim_and_a_waiting_brief(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        run = single_run.Run(root, "north-r123")
        brief = root / ("a" * 64)
        brief.write_text("## Direction and progress\nTry a new reader.\n\n<!-- durable-brief:definition:start -->\n")
        results = root / "llm-dlc/loops/north-results.md"
        results.parent.mkdir(parents=True)
        queue = dict(phase="domain", entry="north", kind="product", settings={"ending": "open"})
        run.update(folder=str(root), brief=str(brief), queue=queue, cycleCosts={"0.1": 0})
        self.enterContext(mock.patch.object(single_run.run_common, "commits", return_value=[]))
        for key, value in (("uncommitted", []), ("waiting_behind", ["other"]), ("queue_counts", {})):
            self.enterContext(mock.patch.object(single_run, key, return_value=value))
        self.assertEqual(single_run.assessment(run, {"cycle": 1})["flags"], [])
        for claim in ("## Stopping point: Reached", "## Stopping point\nReached"):
            results.write_text("## Direction and progress\nIgnore this.\n" + claim)
            cycle = single_run.assessment(run, {"cycle": 1})
            self.assertEqual(cycle["ending"], "open")
            self.assertEqual(cycle["flags"], ["agent-declared-stop"])
            self.assertEqual(cycle["direction"]["text"], "Try a new reader.")
            self.assertIsNone(cycle["stoppingPoint"])
            self.assertEqual(cycle["waitingBehind"], ["other"])
            self.assertIn("two consecutive cycles", cycle["hint"])
            for phrase in ("stopping point", "This cycle made no commit", "when the outcome is reached"):
                self.assertNotIn(phrase, cycle["hint"])
        brief.write_text("## Stopping point\nDone.\n")
        self.assertIsNone(single_run.stopping_point(root, str(brief), ending="open"))
        results.write_text("Write it so:\n\n```md\n## Stopping point\nReached\n```\n")
        self.assertEqual(single_run.open_flags(root, "north"), [], "an example declares nothing")
        (root / "north.md").write_text("## Stopping point\nDone.\n")
        self.assertEqual(single_run.stopping_point(root, "north.md"), {"from": "north.md", "text": "Done."}, "and is no later word than the brief's")
        results.write_text("It cuts at `<!-- durable-brief:definition:start -->`.\n\n## Stopping point\nReached")
        run.update(brief="north.md", queue={})
        bounded = single_run.assessment(run, {"cycle": 1})
        self.assertEqual(bounded["stoppingPoint"], {"from": "llm-dlc/loops/north-results.md", "text": "Reached"})
        self.assertNotIn("flags", bounded)
        self.assertIn("when the stopping point is reached", bounded["hint"])

    def test_an_assessment_reads_its_turn_once_and_books_it_only_if_it_was_read_to_the_end(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(single_run.run_common, "commits", return_value=[]))
        for name, value in (("uncommitted", []), ("waiting_behind", []), ("queue_counts", {})):
            self.enterContext(mock.patch.object(single_run, name, return_value=value))
        run, turn, looks = single_run.Run(root, "fixture"), root / "a.turn", []
        said, real = "One\u2028two.", io.open
        own = {"type": "assistant", "message": {"content": [{"type": "text", "text": said}]}}
        result = {"type": "result", "session_id": PARENT, "client": "codex", "total_cost_usd": 1.5, "result": "at capacity"}

        def looked(file, *args, **more):
            stream = real(file, *args, **more)
            looks.extend([file] if str(file) == str(turn) else [])
            if not looks or not fails:
                return stream
            with stream:  # one line, and then nothing more can be read
                return contextlib.nullcontext(itertools.chain([next(stream)], broken()))

        def broken():
            raise OSError("Input/output error")
            yield
        self.enterContext(mock.patch.dict(os.environ, AGENT_CLIENT_STATE=str(root / "state")))
        self.enterContext(mock.patch("io.open", looked)), self.enterContext(mock.patch("builtins.open", looked))
        run.update(folder=str(root), session="made-up", legs=[{}])
        for events, fails, cost, report in (([own, result], True, None, ""), ([own, result], False, 1.5, said),
                                            ([own, result], False, 1.5, said), ([result], False, 1.5, "")):  # these two with a saved cost
            with real(turn, "w") as out:
                out.writelines(json.dumps(e, ensure_ascii=False) + "\n" for e in events)
            looks.clear()
            cycle = single_run.assessment(run, {"cycle": 1, "turn": str(turn), "clientError": "at capacity"})
            self.assertEqual((cycle["cost"], cycle["report"], len(looks)), (cost, report, 1))
            self.assertEqual((run.dir / "turns.jsonl").exists() or (root / "state").exists(), not fails)
            self.assertIn("the report is the agent's own" if report else "the agent left no closing message of its own", cycle["hint"])
        asked = run.update(cycleCosts={})
        run.update(legs=[{}, {}], cycleCosts={"2.1": 3.0})  # started again since the question was read, and that start's cycle is booked
        self.assertEqual((single_run.assessment(run, {"cycle": 1, "turn": str(turn)}, asked)["cost"], run.read()["cycleCosts"]), (1.5, {"1.1": 1.5, "2.1": 3.0}))

    def test_open_messages_keep_ownership_and_ask_for_the_next_direction(self):
        queue = dict(phase="domain", kind="product", settings={"proofMode": "single-parent"})
        args = single_run.build_parser().parse_args(["start", "north", "--prompt", "Work."])
        for ending in ("open", "bounded"):
            queue["settings"]["ending"] = ending
            opened = single_run.open_domain(queue)
            guidance = single_run.proof_guidance(queue)
            self.assertIn("your own session", guidance)
            self.assertIn("first blocker", guidance)
            _, given = single_run.start_texts(None, args, {}, True, open_ended=opened)
            message = given or single_run.DEFAULT_CONTINUE
            for text in (guidance, message):
                self.assertEqual("next direction" in text, opened)
            self.assertEqual("If the outcome is reached" in message, not opened)
            self.assertEqual("stopping point" in guidance, not opened)
        setattr(args, "continue", "Use this.")
        self.assertEqual(single_run.start_texts(None, args, {}, True, open_ended=True)[1], "Use this.\n")

    def test_only_the_selected_observation_is_given_to_the_loop(self):
        import signal
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(signal, "signal"), \
                mock.patch.object(single_run.subprocess, "Popen") as launch:
            run = single_run.Run(Path(tmp), "fixture")
            launch.return_value.wait.return_value = 0
            for setting, selected in (("", None), ("/failed", None), ("/chosen", ("/chosen", "new"))):
                run.update(folder=tmp, session="test", model="model", effort="medium", memory="none",
                           verdictWait=1, legs=[{}])
                with mock.patch.dict(os.environ, ITL_EVENT_CLI="/parent", ITL_EVENT_LEGS=setting, XDG_CACHE_HOME=tmp,
                                     ITL_EVENT_LEG="previous", ITL_EVENT_INPUT="old", ITL_EVENT_INVOCATION="old",
                                     ITL_EVENT_ATTEMPTS="1", ITL_EVENT_ATTEMPT_ROSTER="/stale"):
                    self.assertEqual(single_run._locked_loop(run, selected), 0)
                env = launch.call_args.kwargs["env"]
                self.assertFalse(any(k.startswith("ITL_EVENT_") for k in env))
                self.assertEqual(env["ITL_HOOKS"], "off")
                self.assertEqual(env["TMPDIR"], str(Path(tmp) / "in-the-loop/agent-tmp/fixture"))  # whatever the watcher has
                self.assertTrue(Path(env["TMPDIR"]).is_dir())
                self.assertEqual((env.get("FEATURE_LOOP_EVENT_CLI"), env.get("FEATURE_LOOP_EVENT_BINDING")),
                                 selected or (None, None))
                self.assertNotIn("FEATURE_LOOP_EVENT_ATTEMPTS", env)
                self.assertNotIn("FEATURE_LOOP_EVENT_ROSTER", env)
            self.assertEqual(launch.call_count, 3)
            with mock.patch.dict(os.environ, ITL_EVENT_LEGS="/chosen", ITL_EVENT_ATTEMPTS="1", XDG_CACHE_HOME=tmp,
                                 ITL_EVENT_ATTEMPT_ROSTER="/private", ITL_EVENT_INVOCATION=""):
                self.assertEqual(single_run._locked_loop(run, ("/chosen", "new")), 0)
            env = launch.call_args.kwargs["env"]
            self.assertEqual(env["FEATURE_LOOP_EVENT_ATTEMPTS"], "1")
            self.assertEqual(env["FEATURE_LOOP_EVENT_ROSTER"], "/private")


class AStateThatCannotBeRead(unittest.TestCase):
    """The run's watch.json was cut off. Nothing writes over it, and nobody takes it for a run that isn't there."""
    CUT = '{"session": "made-up", "legs":'

    def setUp(self):
        root = self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.dict(os.environ, {"XDG_CACHE_HOME": str(root), single_run.run_common.NESTED_RUN_OK: "allow"}))
        self.fixture = single_run.Run(root, "fixture")
        self.fixture.update(folder=str(root), session="made-up", model="model", effort="medium", memory="none", verdictWait=1, legs=[{}])

    def cut(self):
        self.fixture.path.write_text(self.CUT)

    def refused(self):
        return self.assertRaisesRegex(single_run.Problem, "can't be read: llm-dlc/loop-summaries/single-fixture/watch.json .* tell the user")

    def tearDown(self):
        self.assertEqual(self.fixture.path.read_text(), self.CUT)

    def test_a_start_is_refused_before_it_reserves_or_starts_anything(self):
        args = single_run.build_parser().parse_args(["start", "fixture", "--memory", "none", "--no-verification", "--queue-record", "{}"])
        for name, value in (("start_client", ("claude", {"model": "model"})), ("change_id", "base"), ("ready_start_workspace", None)):
            self.enterContext(mock.patch.object(single_run, name, return_value=value))
        reserve = self.enterContext(mock.patch.object(single_run.queue_keeping, "require_clear_keeper"))
        select = self.enterContext(mock.patch.object(single_run.managed_recording, "select"))
        launch = self.enterContext(mock.patch.object(single_run.run_common, "detached", return_value=4242))
        live = self.fixture.update(loop={"pid": os.getpid()})
        with contextlib.redirect_stdout(io.StringIO()) as said:
            with mock.patch.object(self.fixture, "read", side_effect=[live, {}]):  # a second look could miss the loop
                self.assertEqual(single_run._start(self.fixture, args), 0)
            self.assertIn("already under way", said.getvalue())
            self.fixture.update(loop=None)
            self.assertEqual(single_run._start(self.fixture, args), 0)
        self.assertEqual((self.fixture.read()["loop"]["pid"], len(self.fixture.read()["legs"]), launch.call_count), (4242, 2, 1))
        update = self.fixture.update
        with mock.patch.object(self.fixture, "update", lambda **fields: (update(**fields), self.cut())), \
                mock.patch.object(self.fixture, "running", return_value=False), self.refused():
            single_run._start(self.fixture, args)  # cut off after the leg was recorded, right before its loop starts
        select.reset_mock()
        for start in (single_run.cmd_start, single_run._start):
            with self.subTest(start.__name__), self.refused():
                start(self.fixture, args)
        self.assertEqual((launch.call_count, select.call_count, reserve.call_count), (1, 0, 0))

    def test_the_watcher_hears_of_the_end_all_the_same(self):
        with mock.patch("signal.signal"), mock.patch.object(single_run.subprocess, "Popen") as launch:
            launch.return_value.wait.side_effect = lambda: (self.cut(), 1)[1]
            self.assertEqual(single_run._locked_loop(self.fixture), 1)
        said = single_run.next_thing(self.fixture, 60)
        self.assertEqual((said["kind"], said["event"]["status"], "state" in said), ("ended", 1, False))
        for text in (said["problem"], said["event"]["note"]):
            self.assertIn("single-fixture/watch.json", text)
        with self.refused():  # and then why there is nothing more to say, not that there is no such run
            single_run.next_thing(self.fixture, 60)

    def test_a_summary_that_was_not_saved_is_not_shown(self):
        self.cut()
        with mock.patch.object(single_run, "next_thing", return_value={"kind": "summary"}), mock.patch.object(single_run, "state", return_value={}), \
                contextlib.redirect_stdout(io.StringIO()) as said, self.refused():
            single_run.cmd_wait(self.fixture, 1, 0)
        self.assertEqual(said.getvalue(), "")

    def test_no_command_takes_it_for_a_run_that_is_not_there_or_not_under_way(self):
        self.cut()
        self.enterContext(mock.patch.object(single_run, "build_parser", return_value=single_run.build_parser()))
        for words in ("status", "wait", "stop", "cycles +1", "land", "scratch", "answer continue --question 1.1 --reason x"):
            command, *rest = words.split()
            with self.subTest(command), contextlib.redirect_stderr(io.StringIO()) as said:
                self.assertEqual(single_run.main([command, "fixture", *rest], root=self.root), 1)
                self.assertIn("the run's state can't be read: ", said.getvalue())

    def test_the_writer_gets_the_end_of_the_leg_and_no_leg_of_an_unknown_state_is_clean(self):
        from factory.briefs import writer_runs
        released = self.enterContext(mock.patch.object(writer_runs, "release_host_budget"))
        polls = self.enterContext(mock.patch.object(writer_runs, "writer_polls"))
        for damage, asked, outcome in ((None, None, "clean"), (None, {"leg": 1}, "stopped"), (self.cut, {"leg": 1}, "failed")):
            self.fixture.update(stopAsked=asked)
            if damage:
                damage()
            ledger = mock.MagicMock(**{"selected.return_value": {"command": "it"}, "command.return_value": {
                "aggregate": "run/fixture", "state": "started", "payload": {"run": "fixture", "leg": "1", "memberGeneration": 0}}})
            ledger.fact.side_effect = lambda repo, kind, aggregate, cause, payload, effects: {"id": "receipt", **payload}
            authority = mock.MagicMock(**{"ledger.return_value.__enter__.return_value": ledger})
            with self.subTest(outcome), contextlib.redirect_stderr(io.StringIO()) as said:
                receipt = writer_runs.ended(authority, self.fixture, "it", 0)
                self.assertEqual((receipt["outcome"], polls.from_end.call_args.args[1]), (outcome, receipt))
                ledger.answer.assert_called_once_with("it", "completed", receipt)
                self.assertEqual("single-fixture/watch.json" in said.getvalue(), bool(damage))
        self.assertEqual(released.call_count, 3)


class ControllerEnd(unittest.TestCase):
    def test_wait_rechecks_the_same_leg_before_reporting_a_missing_end(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(single_run, "state", return_value={}):
            run = single_run.Run(Path(tmp), "fixture")
            loop = dict(started=conductor.now(), pid=os.getpid())
            run.update(loop=loop)
            running = run.running

            def finishing():
                run.update(loop=dict(loop, ended=conductor.now(), status=0))
                return running()

            with mock.patch.object(run, "running", finishing):
                self.assertIsNone(single_run.next_thing(run, 60))
            self.assertNotIn("told", run.read())
            conductor.append_event(run.dir, type="run", needsVerdict=True, deadline=time.time() + 300)
            event = conductor.append_event(run.dir, type="ended", status=0)
            self.assertEqual(single_run.next_thing(run, 60)["event"], event)
            self.assertEqual(single_run.next_thing(run, 60)["kind"], "not-running")

    def test_wait_does_not_report_a_new_leg_gone_and_reports_actual_death_once(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(single_run, "state", return_value={}):
            run = single_run.Run(Path(tmp), "fixture")
            run.update(loop=dict(started="first", pid=11))

            def restarted():
                run.update(loop=dict(started="second", pid=12))
                return False

            with mock.patch.object(run, "running", restarted):
                self.assertIsNone(single_run.next_thing(run, 60))
            with mock.patch.object(single_run.run_common, "alive", return_value=False):
                self.assertIn("process is gone", single_run.next_thing(run, 60)["note"])
                self.assertEqual(single_run.next_thing(run, 60)["kind"], "not-running")

    def test_cycle_zero_is_scoped_to_its_controller_even_after_interrupted_delivery(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = single_run.Run(Path(tmp), "fixture")
            first = run.update(loop=dict(started="one", pid=os.getpid()), legs=[{}])
            with contextlib.redirect_stdout(io.StringIO()):
                single_run.cmd_cycles(run, "=0")
            self.assertEqual(run.read()["stopAsked"]["leg"], 1)
            run.update(loop=dict(started="one", ended="now"))
            single_run.prepare_leg_files(run, False, "prompt", "continue")
            archived, = run.dir.glob("commands.1.*.unconfirmed")
            self.assertEqual(archived.read_text(), "=0\n")
            run.update(loop=dict(started="two", pid=os.getpid()), legs=[{}, {}], stopAsked=None)
            with self.assertRaisesRegex(single_run.Problem, "leg changed"):
                single_run.queue_command(run, first, "stop", stop={"now": False})
            self.assertIsNone(run.read()["stopAsked"])
            self.assertFalse((run.dir / "commands").exists())

    def test_stop_accepts_new_metadata_only_for_the_same_controller(self):
        from factory.briefs import writer_runs
        from factory.landing import writer_workspace
        with tempfile.TemporaryDirectory() as tmp:
            run = single_run.Run(Path(tmp), "fixture")
            run.update(loop=dict(started="one", pid=os.getpid()), legs=[{}])

            def reconcile(_authority, target, *, expected_launch):
                self.assertIsNone(expected_launch)
                target.update(loop=dict(started="one", pid=os.getpid(), reconciled=True))
                return "started"

            with mock.patch.object(writer_workspace, "configured", return_value="authority"), \
                    mock.patch.object(writer_runs, "stop", side_effect=reconcile), \
                    mock.patch.object(single_run.decided, "save", side_effect=OSError("disk full")), \
                    contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(single_run.cmd_stop(run, False), 0)
            self.assertEqual((run.dir / "commands").read_text(), "stop\n")
            self.assertEqual(run.read()["stopAsked"]["leg"], 1)

    def test_writer_reconciliation_must_not_redirect_a_stop_to_a_successor(self):
        from factory.briefs import writer_runs
        from factory.landing import writer_workspace
        for now in (False, True):
            for change in ("new leg", "new launch", "reused pid", "completed"):
                with self.subTest(now=now, change=change), tempfile.TemporaryDirectory() as tmp:
                    run = single_run.Run(Path(tmp), "fixture")
                    loop = dict(started="one", pid=os.getpid(), launchIntent="first", processIdentity={"boot": "one"})
                    run.update(loop=loop, legs=[{}], launchIntent="first")

                    def reconcile(_authority, target, *, expected_launch):
                        self.assertEqual(expected_launch, "first")
                        if change == "new leg":
                            target.update(legs=[{}, {}], loop=dict(loop, started="two"))
                        if change == "new launch":
                            target.update(launchIntent="next")
                        return "completed" if change == "completed" else "started"

                    live = {"boot": "other"} if change == "reused pid" else loop["processIdentity"]
                    with mock.patch.object(writer_workspace, "configured", return_value="authority"), \
                            mock.patch.object(writer_runs, "stop", side_effect=reconcile), \
                            mock.patch.object(writer_runs, "process_identity", return_value=live), \
                            mock.patch.object(os, "killpg") as signal_group, contextlib.redirect_stdout(io.StringIO()):
                        if change == "completed":
                            self.assertEqual(single_run.cmd_stop(run, now), 0)
                        else:
                            with self.assertRaises(single_run.Problem):
                                single_run.cmd_stop(run, now)
                        signal_group.assert_not_called()
                    self.assertIsNone(run.read().get("stopAsked"))
                    self.assertFalse((run.dir / "commands").exists())

    def test_a_stop_says_whether_the_agent_knows_and_the_watcher_hears_of_a_turn_that_goes_on(self):
        looks, blind, told = ("cycle-start", {"takesStop": "yes"}), ("cycle-start", {}), ("stop-given", {})
        for events, client, line, agent, late in (
                ([looks], "claude", "stop", "is told after its next tool call", True),
                ([looks, told], "claude", "stop", "was told at", True),
                ([looks, told, ("decided", {}), looks], "claude", "stop", "is told after its next tool call", True),
                ([blind], "claude", "stop", "can't be told during its turn: its loop is older", True),
                ([blind], "codex", "stop", "can't be told during its turn: codex takes no such text", True),
                ([looks, ("run", {})], "claude", "stop", "has ended its turn", False),
                ([looks], "claude", "=0", "the cycle ends by itself", False)):
            with self.subTest(events=events, client=client, line=line), tempfile.TemporaryDirectory() as tmp, \
                    mock.patch.object(single_run, "state", return_value={"cycle": {}}):
                run = single_run.Run(Path(tmp), "fixture")
                run.update(client=client, loop=dict(started=conductor.now(), pid=os.getpid()), legs=[{}])
                for kind, more in events:
                    conductor.append_event(run.dir, type=kind, **more)
                how = {"now": False, **({} if line == "stop" else {"by": "cycles 0"})}
                says = lambda: (single_run.stopping(run, run.read()) or {}).get("agent")
                single_run.queue_command(run, run.read(), line, stop=how)
                self.assertIn(agent, says())
                for minutes, said in ((29, False), (31, late), (32, False)):
                    with mock.patch.object(single_run.run_common, "now", return_value=time.time() + 60 * minutes):
                        self.assertEqual((single_run.next_thing(run, 1e9) or {}).get("kind") == "stop-overdue", said, minutes)
                first = run.read()["stopAsked"]
                with mock.patch.object(conductor, "now", return_value="later"):
                    single_run.queue_command(run, run.read(), line, stop=how)
                self.assertEqual(run.read()["stopAsked"] == first, line == "stop", "a stop that stands keeps its time")
                run.update(loop={**run.read()["loop"], "ended": conductor.now()})
                self.assertIn("was told at" if "was" in agent else "was not told", says())
                run.update(loop={k: v for k, v in run.read()["loop"].items() if k != "ended"})
                single_run.queue_command(run, run.read(), "+1")
                self.assertIsNone(says(), "taken back")

    def test_stop_as_the_answer_to_a_compaction_stops_the_run_as_the_command_does(self):
        for told in (True, False):
            with self.subTest(told=told), tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as said:
                run = single_run.Run(Path(tmp), "fixture")
                run.update(loop=dict(started=conductor.now(), pid=os.getpid()), legs=[{}])
                conductor.append_event(run.dir, type="cycle-start", takesStop="yes")
                asked = conductor.append_event(run.dir, type="compaction", needsVerdict=True, takesStop=told, deadline=time.time() + 60)
                if told:
                    with contextlib.redirect_stderr(io.StringIO()):  # the raw command can't leave the stop for the agent
                        self.assertEqual(conductor.main(["decide", str(run.dir), str(asked["n"]), "stop", "--reason", "made up"]), 2)
                self.assertEqual(single_run.cmd_answer(run, "stop", "it goes round in circles", "high", f"1.{asked['n']}"), 0)
                self.assertEqual(conductor.read_verdict(run.dir, asked["n"])["verdict"], "stop")
                self.assertEqual((run.dir / conductor.STOP).exists(), told)
                self.assertEqual((run.read().get("stopAsked") or {}).get("reason"), "it goes round in circles" if told else None)
                self.assertEqual("is told after its next tool call" in said.getvalue(), told)

    def test_stop_now_copies_the_scratch_before_it_interrupts(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as said:
            run, done = single_run.Run(Path(tmp), "fixture"), []
            run.update(loop=dict(started=conductor.now(), pid=os.getpid()), legs=[{}])
            with mock.patch.object(single_run.scratch_copy, "now", lambda *args: done.append(args) or "made up: no copy"), \
                    mock.patch.object(os, "killpg", lambda *args: done.append("interrupted")):
                self.assertEqual(single_run.cmd_stop(run, True), 0)
            self.assertEqual(done, [(run.dir, "before stop --now"), "interrupted"])
            self.assertEqual(said.getvalue().splitlines()[0], "made up: no copy", "a copy that failed is said, and holds nothing up")

    def test_a_stop_stands_at_the_next_compactions_until_a_later_command_takes_it_back(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            run, other = (single_run.Run(Path(tmp), name) for name in ("fixture", "unrelated"))
            for one in (run, other):
                one.update(loop=dict(started=conductor.now(), pid=os.getpid()), legs=[{}])
                conductor.append_event(one.dir, type="cycle-start", takesStop="yes")
            untouched = lambda: {path.name: path.read_bytes() for path in other.dir.iterdir()}
            before = untouched()

            def answer(word):
                n = conductor.append_event(run.dir, type="compaction", needsVerdict=True, takesStop=True, deadline=time.time() + 60)["n"]
                with mock.patch.object(conductor, "now", return_value="later"):
                    self.assertEqual(single_run.cmd_answer(run, word, "made up", "high", f"1.{n}"), 0)
                return n, (run.dir / conductor.STOP).exists(), run.read()["stopAsked"]

            single_run.cmd_stop(run, False, "the user's")
            asked = run.read()["stopAsked"]
            self.assertEqual(answer("continue")[1:], (True, asked), "the turn may go on to its next tool call, and is told there")
            last, left, again = answer("stop")
            self.assertEqual((left, again["at"], again["by"]), (True, asked["at"], asked["by"]), "the same stop")
            single_run.cmd_cycles(run, "+1")  # the user decides otherwise
            self.assertEqual(answer("continue")[1:], (False, None))
            with contextlib.redirect_stderr(io.StringIO()):  # an answer that was given before is not given again
                self.assertEqual(single_run.cmd_answer(run, "stop", "late", "high", f"1.{last}"), 2)
            self.assertEqual(((run.dir / conductor.STOP).exists(), run.read()["stopAsked"]), (False, None))
            self.assertEqual((run.dir / "commands").read_text(), "stop\nstop\n+1\n")
            self.assertEqual(untouched(), before)

    # guards: esc-50ca2868970747d18093c00997b2590b
    def test_only_a_command_that_allows_another_cycle_takes_a_stop_from_the_agent_and_the_record(self):
        told, ends = "The run ends then, and its agent is told after its next tool call", "The run ends then, and its agent is not told: the cycle ends by itself"
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as said, mock.patch.object(single_run.decided, "save"):
            run = single_run.Run(Path(tmp), "fixture")
            run.update(loop=dict(started=conductor.now(), pid=os.getpid()), legs=[{}])
            conductor.append_event(run.dir, type="cycle-start", takesStop="yes")
            for line, note, record, says in (
                    ("stop", True, "the user's", ""), ("+0", True, "the user's", told), ("0", True, "the user's", told), ("-1", True, "the user's", told),
                    ("+1", False, None, ""), ("00", False, "cycles 0", ends), ("+0", False, "cycles 0", ends), ("stop", True, "the user's", "")):
                with self.subTest(line=line, note=note), mock.patch.object(conductor, "now", return_value=f"at {line}"):
                    single_run.cmd_stop(run, False, "the user's") if line == "stop" else single_run.cmd_cycles(run, line)
                    stands = run.read().get("stopAsked") or {}
                    self.assertEqual((run.dir / conductor.STOP).exists(), note)
                    self.assertEqual(stands.get("reason") or stands.get("by"), record)
                    self.assertEqual(stands.get("at") == "at stop", note, "a stop that stands keeps its time")
                    if line != "stop":
                        last = said.getvalue().splitlines()[-1]
                        self.assertEqual(last.partition("ends). ")[2], says)

    def test_work_that_is_only_in_scratch_is_said_wherever_the_run_is_judged_or_landed(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        run = single_run.Run(root, "fixture")
        run.update(folder=str(root), workspace="made-up", cycleCosts={"0.1": 0}, loop={}, legs=[])
        for name, value in (("uncommitted", []), ("waiting_behind", []), ("queue_counts", {"unknown": True}), ("messages", [])):
            self.enterContext(mock.patch.object(single_run, name, return_value=value))
        self.enterContext(mock.patch.object(single_run.run_common, "commits", return_value=[]))
        order = []
        self.enterContext(mock.patch.object(single_run.landing, "land", lambda *args, **more: order.append("landed") or {}))
        self.enterContext(mock.patch.object(single_run.scratch_copy, "now", lambda *args: order.append("copied")))
        commit = self.enterContext(mock.patch.object(single_run.scratch_newer, "last_commit", return_value={"commit": "c"}))

        def says():
            with contextlib.redirect_stdout(io.StringIO()) as out:
                single_run.cmd_land(run)
            state, cycle = single_run.state(run), single_run.assessment(run, {"cycle": 1})
            fingerprints.append(single_run.summary_fingerprint(state))
            return [part.count("dev (1,200 lines, changed ") for part in (single_run.summary(state), cycle["hint"], cycle.get("scratch", ""), out.getvalue())]
        row, fingerprints = {"folder": "dev", "lines": 1200, "files": 3, "changed": "2026-12-25T10:00:00Z"}, []
        copied = dict(type="scratch-copy", when="the end of cycle 1", copy="a" * 40, files=9, changed=9, leftOut=0, since="c")
        conductor.append_event(run.dir, **copied, newer=[])
        self.assertEqual(says(), [0, 0, 0, 0])
        conductor.append_event(run.dir, **copied, newer=[row])
        self.assertEqual((says(), order), ([1, 1, 1, 1], ["copied", "landed"] * 2), "compared before the landing moves the last commit")
        self.assertEqual(single_run.state(run)["scratch"]["newer"], [row])
        self.assertNotEqual(*fingerprints, "a summary that is due says it")
        run.update(queue={"entry": "one"})
        self.assertEqual(says(), [1, 1, 1, 0], "`brief_queue.py next` says it of its own runs")
        commit.return_value = {"commit": "another"}
        self.assertEqual(says(), [0, 0, 0, 0])

    def test_an_answer_that_comes_too_late_stops_nothing(self):
        watcher = lambda run, n: single_run.cmd_answer(run, "stop", "too late", "high", f"1.{n}")
        direct = lambda run, n: conductor.main(["decide", str(run.dir), str(n), "stop", "--reason", "too late"])
        cases = ((watcher, "another answer"), (watcher, "the turn ended"), (watcher, "the next leg asks"),
                 (direct, "another answer"), (direct, "the next leg asks"))
        for (answer, late), at in itertools.product(cases, ("read_events", "command_lock")):
            with self.subTest(late=late, direct=answer is direct, at=at), tempfile.TemporaryDirectory() as tmp, \
                    contextlib.redirect_stderr(io.StringIO()):
                run = single_run.Run(Path(tmp), "fixture")
                run.update(loop=dict(started=conductor.now(), pid=os.getpid()), legs=[{}])
                ask = lambda: conductor.append_event(run.dir, type="compaction", needsVerdict=True, takesStop=answer is watcher, deadline=time.time() + 60)["n"]
                n, real = ask(), getattr(conductor, at)

                def meanwhile(directory):  # right after the question was read, or right before the lock
                    patched.stop()
                    found = real(directory)
                    if late == "another answer":
                        conductor.verdict_path(run.dir, n).write_text('{"verdict": "continue"}')
                    elif late == "the turn ended":
                        conductor.append_event(run.dir, type="withdrawn", event=n)
                    else:
                        single_run.prepare_leg_files(run, False, "", "")
                        run.update(legs=[{}, {}])
                        self.assertEqual(ask(), n, "with the number that the leg before has used")
                    return found
                patched = mock.patch.object(conductor, at, meanwhile)
                patched.start()
                self.addCleanup(patched.stop)
                try:
                    self.assertEqual(answer(run, n), 2)
                except single_run.Problem as no:  # it had closed before the watcher's own look
                    self.assertIn("no longer open" if late == "the turn ended" else "asked no question", str(no))
                self.assertNotEqual((conductor.read_verdict(run.dir, n) or {}).get("verdict"), "stop")
                self.assertFalse((run.dir / conductor.STOP).exists() or (run.dir / conductor.COMMANDS).exists())
                self.assertIsNone(run.read().get("stopAsked"))

    def test_a_watcher_who_comes_second_is_told_which_answer_counts(self):
        run = single_run.Run(Path(self.enterContext(tempfile.TemporaryDirectory())), "fixture")
        answer = lambda verdict: single_run.cmd_answer(run, verdict, "made up", "high", "0.1")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            conductor.append_event(run.dir, type="run", needsVerdict=True, deadline=time.time() + 60)
            self.assertEqual((answer("stop"), answer("continue")), (0, 2))
            conductor.append_event(run.dir, type="ended")
            self.assertEqual(answer("continue"), 2)
            self.assertEqual(err.getvalue(), "event 1 already has its verdict: stop\n" * 2)

    def test_an_answer_names_its_question_and_no_other_gets_it(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        run = single_run.Run(root, "fixture")
        run.update(loop=dict(started=conductor.now(), pid=os.getpid()), legs=[{}])
        ask = lambda seconds=60, kind="compaction": conductor.append_event(run.dir, type=kind, cycle=7, needsVerdict=True, deadline=time.time() + seconds)
        shown = lambda: single_run.next_thing(run, 1e9)["answer"]
        verdict = lambda n: (conductor.read_verdict(run.dir, n) or {}).get("verdict")
        self.enterContext(mock.patch.object(single_run, "build_parser", return_value=single_run.build_parser()))  # once, it takes 10 ms

        def says(command):
            """What a watcher hears who runs the command as it is printed."""
            words = shlex.split(command.partition(" [")[0].replace("continue|stop", "stop").replace("TEXT", "'made up'"))
            with contextlib.redirect_stdout(io.StringIO()) as said, contextlib.redirect_stderr(said):
                return single_run.main(words[2:], root=root), said.getvalue()
        ask()
        first = shown()
        self.assertIn(" --question 1.1 ", first)
        status, said = says("python3 single_run.py answer fixture stop --reason TEXT")  # as it was before a question had a number
        self.assertEqual((status, verdict(1)), (1, None))
        self.assertRegex(said, r"say which question you answer. Open is question 1.1 \(compaction, cycle 7\), asked at \S+Z: `single_run.py wait fixture` shows it")
        self.assertEqual((says(said.splitlines()[-1])[0], verdict(1)), (0, "stop"), "it prints the command that works")
        self.assertEqual(says(first), (2, "event 1 already has its verdict: stop\n"))

        ask(seconds=-1), ask()
        for number, why in (("1.2", "no longer open"), ("1.9", "asked no question"), ("3", "asked no question"), ("1.x", "asked no question")):
            status, said = says(first.replace("1.1", number))
            self.assertEqual((status, verdict(2), verdict(3)), (1, None, None), said)
            self.assertRegex(said, f"{why}.*Open is question 1.3 .*: `single_run.py wait fixture` shows it$")
        third = shown()
        conductor.append_event(run.dir, type="withdrawn", event=3)
        self.assertRegex(says(third)[1], "no longer open: the loop went on without an answer$")

        single_run.prepare_leg_files(run, False, "", "")  # the run is started again, and counts its events from 1
        run.update(legs=[{}, {}])
        ask(kind="run")
        self.assertRegex(says(first)[1], r"asked no question 1.1 since it was last started. Open is question 2.1 \(run, ")
        self.assertIsNone(verdict(1))
        with contextlib.redirect_stdout(io.StringIO()) as said:
            single_run.cmd_stop(run, False)
        self.assertEqual((says(said.getvalue().splitlines()[-1].partition("now: ")[2])[0], verdict(1)), (0, "stop"), "so does `stop`")

    def test_a_question_and_its_number_come_from_the_same_start_of_the_run(self):
        def refused(run):
            with self.assertRaises(single_run.Problem) as no:
                single_run.cmd_answer(run, "stop", "made up", "high")
            return str(no.exception)

        def stopped(run):
            with contextlib.redirect_stdout(io.StringIO()) as said:
                single_run.cmd_stop(run, False)
            return said.getvalue()
        root = self.enterContext(tempfile.TemporaryDirectory())
        early, late = True, False  # the run is started again right before the look at its questions, or right after it
        for place, kind, when, shown in (("wait", "compaction", early, lambda run: single_run.next_thing(run, 1e9)["answer"]),
                                         ("answer", "run", late, refused), ("stop", "run", late, stopped),
                                         ("status", "run", early, lambda run: json.dumps(single_run.state(run, jobs=False)["question"]))):
            with self.subTest(place):
                run = single_run.Run(Path(root), place)
                run.update(folder=root, loop=dict(started=conductor.now(), pid=os.getpid()), legs=[{}])
                ask = lambda: conductor.append_event(run.dir, type=kind, needsVerdict=True, deadline=time.time() + 60)
                conductor.append_event(run.dir, type="scratch-copy")
                ask()  # 1.2
                real = conductor.pending

                def started_again(directory):
                    patched.stop()
                    found = real(directory)
                    single_run.prepare_leg_files(run, False, "", "")
                    run.update(legs=[{}, {}])
                    ask()  # 2.1
                    return real(directory) if when is early else found
                patched = mock.patch.object(conductor, "pending", started_again)
                patched.start()
                self.addCleanup(patched.stop)
                self.assertEqual(set(re.findall(r"\b[12]\.[12]\b", shown(run))), {"2.1"})

    def test_an_assessment_is_shown_and_saved_only_while_its_question_is_open(self):
        mine, theirs = {"of": "the question that was open"}, {"of": "the watcher who was faster"}
        for meanwhile, kept in (("nothing", mine), ("another answer", theirs), ("the next start asks", theirs)):
            with self.subTest(meanwhile), tempfile.TemporaryDirectory() as tmp:
                run = single_run.Run(Path(tmp), "fixture")
                run.update(loop=dict(started=conductor.now(), pid=os.getpid()), legs=[{}])
                ask = lambda: conductor.append_event(run.dir, type="run", needsVerdict=True, deadline=time.time() + 60)
                ask()

                def slow(run, event, data):
                    self.assertEqual(data["legs"], [{}], "the record that was read with the question")
                    if meanwhile == "another answer":
                        conductor.verdict_path(run.dir, 1).write_text('{"verdict": "continue"}')
                    elif meanwhile == "the next start asks":
                        single_run.prepare_leg_files(run, False, "", "")
                        run.update(legs=[{}, {}])
                        ask()
                    if kept is theirs:
                        conductor.keep_assessment(run.dir, 1, theirs)
                    return mine
                with mock.patch.object(single_run, "assessment", slow):
                    shown = single_run.next_thing(run, 1e9)
                self.assertEqual(shown and shown["cycle"], mine if kept is mine else None, "otherwise `wait` looks again")
                self.assertEqual(json.loads(conductor.assessment_path(run.dir, 1).read_text()), kept)

    def test_a_summary_with_nothing_new_leaves_the_queue_its_look(self):
        run, now, looks = single_run.Run(Path(self.enterContext(tempfile.TemporaryDirectory())), "fixture"), [0], []
        clock = mock.Mock(monotonic=lambda: now[0], sleep=lambda seconds: now.append(now.pop() + seconds))

        def wait(kind, back=None, timeout=0):
            """What `wait` says to a run where this KIND of thing is always due, and when it looked at the queue meanwhile."""
            now[:], looks[:] = [0], []
            with mock.patch.multiple(single_run, time=clock, next_thing=lambda *_: {"kind": kind}, state=lambda _: {}, summary=lambda _: "news",
                                     keeps_queue=lambda _: True, reconcile_capacity=lambda _: None), \
                    mock.patch.object(single_run.queue_keeping, "tend", lambda _: looks.append(now[0]) or back), \
                    contextlib.redirect_stdout(io.StringIO()) as said:
                single_run.cmd_wait(run, 1, timeout)
            return said.getvalue().strip(), list(looks)
        self.assertEqual(wait("summary"), ("news", []))  # the first one is new
        said, looked = wait("summary", timeout=90)
        self.assertEqual((json.loads(said)["kind"], looked), ("nothing", [0, 30, 60, 90]))
        said, looked = wait("summary", back={"kind": "attention"})
        self.assertEqual((json.loads(said)["kind"], looked), ("attention", [0]), "in the same pass")
        for kind in ("question", "ended", "stop-overdue"):
            said, looked = wait(kind, back={"kind": "attention"})
            self.assertEqual((json.loads(said)["kind"], looked), (kind, []), "these come before the queue")

    def test_wait_uses_the_latest_end_even_when_it_arrives_after_the_first_poll(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(single_run, "state", return_value={}):
            run = single_run.Run(Path(tmp), "fixture")
            run.update(loop=dict(started="one", pid=os.getpid()))

            def finish():
                conductor.append_event(run.dir, type="ended", status=1)
                conductor.append_event(run.dir, type="ended", status=0)
                return False

            with mock.patch.object(run, "running", finish):
                self.assertEqual(single_run.next_thing(run, 60)["event"]["status"], 0)


def admit_in_fixture(checkout, run, workspace, message, *, attempts):
    """Give the run and queue tests a real, clean merge in their disposable repository.

    These checkouts have no canonical writer. The tests exercise the handover and restart,
    while writer tests exercise admission, conflicts and recovery.
    """
    checkout.assertEqual(run.root, checkout.root)
    single_run.landing.commit_pending_decisions(run)
    # Another run may already have a decision in @. Keep that draft off the merge and on disk.
    checkout.jj("new", "--no-edit", "@-", f"{workspace}@-", "-m", message[0])
    merge = single_run.landing.commit_id(
        run.root, f"(heads(all()) & children(@-) & children({workspace}@-)) ~ working_copies()")
    conflicts = checkout.jj("log", "--no-graph", "-r", f"{merge} & conflicts()", "-T", "commit_id")
    checkout.assertFalse(conflicts.strip(), "the fixture only models clean merges")
    dirty = set(checkout.jj("diff", "--name-only").splitlines())
    if dirty:
        changed = checkout.jj("diff", "--from", "@-", "--to", merge, "--name-only").splitlines()
        checkout.assertFalse(dirty.intersection(changed), "the fixture only models disjoint drafts")
    checkout.jj("rebase", "-r", "@", "-d", merge)
    checkout.assertEqual(single_run.landing.commit_id(run.root, "@-"), merge)
    single_run.landing.timing.note_landed("merged")
    return {"landed": "merged", "commit": merge}


@cost("tool")
class CycleBoundary(unittest.TestCase):
    """Use the loop's actual end of cycle, without starting a client, run or workspace."""

    LOOP = r'''
set -uo pipefail
source llm-dlc/tools/loop-common.sh
eval "$(grep '^CYCLE_RULE=' llm-dlc/tools/feature-loop.sh)"
LOOP_CONDUCTOR=$1 STATE=$1/state SUMMARY=$1/summary SESSION_ID=fixture CLIENT=claude
JUDGE_WAIT=0 UNWATCHED=2 unwatched=0 stop_asked= failure= client_error=
cycle_selection=selection cycle_invocation=turn
log() { :; }
note() { echo "$*" >>"$SUMMARY"; }
stamp() { echo now; }
jj() { echo made-up; }
apply_commands() { :; }
tell() { echo "$*"; }
observe_loop() { echo "observe $1"; }
compact_session() { echo compact; echo compacted >"$LOOP_CONDUCTOR/context"; }
summarize() { echo summary; }
'''

    def shell(self, script):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (folder / "context").write_text("uncompacted")
        return folder, subprocess.run(["bash", "-c", self.LOOP + script, "fixture", str(folder)], cwd=TOOLS.parents[1],
                                      capture_output=True, text=True, timeout=15)

    @cost("tool")
    def test_idle_timeout_records_the_decision_then_preserves_context_and_refuses_a_late_answer(self):
        folder, result = self.shell("""cycle=1 before=a after=a; echo '1 inf' >"$STATE"; finish_cycle; exit 42""")
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
        self.assertEqual(result.stdout.splitlines(), ["decided cycle=1 session=fixture decision=stop basis=timeout committed=no left=inf unwatched=1",
                                 "observe decision"])
        self.assertEqual((folder / "context").read_text(), "uncompacted")
        self.assertIn("cycle 1 made no commit, and no verdict came", (folder / "summary").read_text())
        event, = conductor.read_events(folder)
        self.assertEqual((event["type"], event["cycle"], event["commit"]), ("run", 1, "none"))
        run = mock.Mock(dir=folder)
        run.read.return_value = {"legs": [{}]}
        with self.assertRaisesRegex(single_run.Problem, "no longer open"):
            single_run.cmd_answer(run, "continue", "too late", "high", f"1.{event['n']}")
        self.assertIsNone(conductor.read_verdict(folder, event["n"]))

    def ends(self, cases):
        """What each of CASES does, up to the status the loop ends with. Only the conductor's reply is scripted: starting it for
        every cycle would take these tests over the limit of the quick checks (lib/tools/quick_tests.py)."""
        return self.shell(r'''
JUDGE_WAIT=9
exec 3>&1
python3() {
  [[ "$1" == *conductor.py ]] || { command python3 "$@"; return; }
  echo "asked ${*:4:5} ${*:13:1}" >&3
  printf '%b\n' "$reply"; [[ "$reply" != *lost ]]
}
note() { [[ -z "$*" ]] || echo "$*"; }
tell() { echo "$4 $5 $8"; }
observe_loop() { :; }
left() { echo "$cycle $1" >"$STATE"; stop_asked=${2-}; }
try() {  # a name, then what is special about each cycle
  echo "== $1"; shift
  (cycle=0; for special; do cycle=$((cycle + 1)); left inf; before=a after=b; eval "$special"; finish_cycle; done; exit 42)
  echo "status $?"
}
''' + cases)[1].stdout.splitlines()

    ASKED = "asked run --answers continue,stop --wait 9 commit="

    @cost("tool")
    def test_committed_timeouts_compact_before_a_normal_stop_at_the_limit(self):
        self.assertEqual(self.ends(r'''
try silent 'reply=none; observe_loop() { echo "observe $1"; }' 'reply=none'
try counted 'left 0; CLIENT=agy'
'''), [
            "== silent",
            self.ASKED + "made-up", "  - decided to continue: no verdict came from the watcher in 9s, and the cycle committed, so the run goes on as a loop nobody watches does",
            "decision=continue basis=timeout unwatched=1", "observe decision", "compact", "observe compact",
            self.ASKED + "made-up", "  - decided to stop: no verdict came from the watcher after 2 cycle(s) in a row, so nothing watches the run",
            "decision=stop basis=timeout unwatched=2", "observe decision", "compact", "observe compact", "summary",
            "Ended now after 2 cycle(s): the run was ended there (no verdict came from the watcher after 2 cycle(s) in a row, so nothing watches the run).", "status 0",
            "== counted",
            "decision=not-asked basis=count unwatched=0", "summary", "Ended now after 1 cycle(s).", "status 0"])

    @cost("tool")
    def test_an_answer_and_a_command_each_end_the_run_normally(self):
        self.assertEqual(self.ends(r'''
try answered 'after=a reply="continue\tkeep\tgoing"' 'reply="stop\tdone"'
try commanded 'apply_commands() { left 0 1; }'
'''), [
            "== answered",
            self.ASKED + "none", "  - decided to continue: the watcher: keep\tgoing", "decision=continue basis=watcher unwatched=0", "compact",
            self.ASKED + "made-up", "  - decided to stop: the watcher: done", "decision=stop basis=watcher unwatched=0", "compact", "summary",
            "Ended now after 2 cycle(s): the run was ended there (the watcher: done).", "status 0",
            "== commanded",
            "decision=stop basis=asked unwatched=0", "compact", "summary", "Ended now after 1 cycle(s).", "status 0"])

    @cost("tool")
    def test_a_failed_question_compaction_or_rule_never_passes_for_an_answer(self):
        self.assertEqual(self.ends(r'''
try unavailable 'reply="continue\tlost"; compact_session() { echo compact; apply_commands() { left 0; }; }'
try uncompacted 'reply="stop\tdone"; compact_session() { failure=full; }'
try undecided 'reply="continue\tgo" UNWATCHED=unreadable'
try empty 'reply=none CYCLE_RULE='
try malformed 'reply=none CYCLE_RULE="print(42)"'
'''), [
            "== unavailable",
            self.ASKED + "made-up", "  - decided to continue: no verdict came from the watcher in 9s, and the cycle committed, so the run goes on as a loop nobody watches does",
            "decision=continue basis=unavailable unwatched=1", "compact", "summary", "Ended now after 1 cycle(s).", "status 0",
            "== uncompacted",
            self.ASKED + "made-up", "  - decided to stop: the watcher: done", "decision=stop basis=watcher unwatched=0", "summary",
            "Stopped now: the compaction after cycle 1 did not end well: full; session fixture needs attention.", "status 1",
            "== undecided",
            self.ASKED + "made-up", "Stopped now: the rule for the end of cycle 1 failed; session fixture needs attention.", "status 1",
            "== empty",
            self.ASKED + "made-up", "Stopped now: the rule for the end of cycle 1 failed; session fixture needs attention.", "status 1",
            "== malformed",
            self.ASKED + "made-up", "Stopped now: the rule for the end of cycle 1 failed; session fixture needs attention.", "status 1"])


class SingleRunFixture(unittest.TestCase):
    """A temporary checkout and stand-in clients shared by loop tests."""

    def prepare_run(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.root = self.tmp / "checkout"
        tools = self.root / "llm-dlc/tools"
        tools.mkdir(parents=True)
        for name in ("feature-loop.sh", "loop-common.sh", "conductor.py", "agent_client.py", "unstale.py", "session_costs.py"):
            shutil.copy(TOOLS / name, tools / name)
        copies.bring(self.root)
        # These loops wait on the agent alone. A missing pipeline would
        # correctly raise a watcher alert before the first agent question.
        (self.root / "jobs").mkdir()
        (self.root / "jobs/pipeline.py").write_text(
            "import json, sys\n"
            "assert sys.argv[1:] == ['view']\n"
            "print(json.dumps({'schema': 'itl-job-lifecycle/v1', 'idle': True, 'jobs': [], "
            "'runner': {'atWork': False}, 'readiness': []}))\n")
        (self.root / ".gitignore").write_text("llm-dlc/loop-summaries/\n__pycache__/\n")
        # the checkout's instructions, which a Codex run is checked to be given whole before it starts
        (self.root / "CLAUDE.md").write_text("".join(f"- A made-up rule of this checkout, number {i}, long enough to be a marker.\n" for i in range(8)))
        (self.root / "notes").mkdir()
        (self.root / "notes/brief.md").write_text("# The made-up thing\n\nIt should work.\n")
        bin = self.tmp / "bin"
        bin.mkdir()
        (bin / "claude").write_text(STANDIN)
        (bin / "claude").chmod(0o755)
        self.config = self.tmp / "claude-config"
        (self.config / "projects/-somewhere-else").mkdir(parents=True)
        (self.config / "projects/-somewhere-else" / f"{PARENT}.jsonl").write_text("{}\n")
        self.log, self.go = self.tmp / "standin.jsonl", self.tmp / "go"
        env = {"PATH": f"{bin}:{os.environ['PATH']}", "CLAUDE_CONFIG_DIR": str(self.config), "STANDIN_LOG": str(self.log),
               "STANDIN_GO": str(self.go), "XDG_STATE_HOME": str(self.tmp / "state"), "XDG_CACHE_HOME": str(self.tmp / "cache"), "XDG_RUNTIME_DIR": str(self.tmp),
               "JJ_USER": "Made Up", "JJ_EMAIL": "made@up.invalid", "JJ_CONFIG": os.devnull}
        patched = mock.patch.dict(os.environ, env)
        patched.start()
        self.addCleanup(patched.stop)
        # Run inside a loop, the tests would otherwise inherit its run.
        for key in [k for k in os.environ if k.startswith(("RUN_STREAMS_", "FEATURE_LOOP_", "STANDIN_MODES"))] + ["LOOP_CONDUCTOR", "TMUX", "TMUX_PANE", "IN_THE_LOOP_MODE"]:
            os.environ.pop(key, None)
        self.jj("git", "init", str(self.root), cwd=self.tmp)
        self.jj("describe", "-m", "The made-up checkout")
        self.jj("new")
        from functools import partial
        self.enterContext(mock.patch.object(single_run.landing, "land", partial(admit_in_fixture, self)))
        self.addCleanup(self.end)

    def jj(self, *args, cwd=None):
        return subprocess.run(["jj", "--quiet", *args], cwd=cwd or self.root, check=True, capture_output=True, text=True).stdout

    def end(self):
        """No loop outlives its test."""
        for path in (self.root / "llm-dlc/loop-summaries").glob("single-*/watch.json"):
            pid = (json.loads(path.read_text()).get("loop") or {}).get("pid")
            if pid and single_run.run_common.alive(pid):
                with contextlib.suppress(OSError):
                    os.killpg(int(pid), 9)

    def tool(self, *args, ok=True):
        """A command of single_run.py on the made-up checkout: (exit status, what it printed, what it said was wrong). An answer
        names the open question, as in the command that `wait` prints."""
        if args[0] == "answer" and (asked := conductor.pending((run := single_run.Run(self.root, args[1])).dir)):
            args += ("--question", single_run.question_number(run.read(), asked))
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = single_run.main([str(a) for a in args], root=self.root)
        if ok:
            self.assertEqual(status, 0, err.getvalue() + out.getvalue())
        return status, out.getvalue(), err.getvalue()

    def start(self, *args, name="thing", modes="commit", wait=30, **env):
        with mock.patch.dict(os.environ, {"STANDIN_MODES": modes, **env}):
            return json.loads(self.tool("start", name, "--memory", "none", "--no-verification", "--verdict-wait", wait, *args)[1])

    def wait(self, name="thing", kind=None):
        """What `wait` gives next, as data. With `kind`, the next thing of that kind."""
        until = time.time() + 90
        # Poll short stand-in cycles more often. Keep the real deadlines and other modules' clocks.
        with mock.patch.object(single_run, "time", wraps=time) as clock:
            clock.sleep.side_effect = lambda delay: time.sleep(min(delay, 0.05))
            while time.time() < until:
                thing = json.loads(self.tool("wait", name, "--timeout", 60, ok=False)[1])
                if kind is None or thing.get("kind") == kind:
                    return thing
                self.assertNotIn(thing.get("kind"), ("ended", "not-running"), thing)
        self.fail(f"no {kind} came")

    def under_way(self, name="thing", cycle=1):
        """Wait until the loop has started this cycle: its turn is then the stand-in's, which may be waiting."""
        until = time.time() + 60
        while time.time() < until:
            if any(e.get("type") == "cycle-start" and e.get("cycle") == cycle for e in conductor.read_events(self.run_dir(name))):
                return
            time.sleep(0.1)
        self.fail(f"cycle {cycle} did not start")

    def calls(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []

    def prompts(self):
        return [c["args"][c["args"].index("-p") + 1] for c in self.calls()]

    def record(self, name="thing", folder=None):
        return sorted(((folder or self.root) / "llm-dlc/loop-summaries").glob(f"*-single-{name}.md"))[-1].read_text()

    def run_dir(self, name="thing"):
        return self.root / "llm-dlc/loop-summaries" / f"single-{name}"

    def codex(self, **more):
        self.codex_log = self.tmp / "codex.jsonl"
        return {"AGENT_CLIENT_CODEX": CODEX_STANDIN, "CODEX_HOME": str(self.tmp / "codex-home"), "CODEX_STANDIN_STATE": str(self.tmp / "codex"),
                "CODEX_STANDIN_LOG": str(self.codex_log), **more}

    def codex_logged(self, log=None):
        """The stand-in's log: how it was called (`argv`) and, between those, what its app server was asked (`method`)."""
        return [json.loads(line) for line in (log or self.codex_log).read_text().splitlines()]

    def codex_argv(self, log=None):
        return [entry["argv"] for entry in self.codex_logged(log) if "argv" in entry]

    def codex_calls(self):
        """What the stand-in was run for, the check of the instructions before the run (`debug prompt-input`) left out."""
        calls = [json.loads(line).get("argv") for line in self.codex_log.read_text().splitlines()]
        return [argv[0] for argv in calls if argv and argv[0] != "debug"]


class SingleRunTest(SingleRunFixture):
    def setUp(self):
        self.prepare_run()

    @cost("tool")
    def test_the_first_cycle_takes_the_prompt_every_later_one_the_continue_message_and_the_watcher_ends_the_run(self):
        started = self.start("--prompt", PROMPT, "--continue", CONTINUE,
                             ITL_EVENT_LEGS="", ITL_EVENT_INVOCATION="stale", ITL_EVENT_INPUT="parent")
        self.assertEqual((started["firstCycleTakes"], started["continueMessage"], started["newSession"]), ("the prompt", CONTINUE, True))
        first = self.wait()
        self.assertEqual((first["kind"], first["event"]["type"], first["cycle"]["cycle"]), ("question", "run", 1))
        self.assertIn("the stand-in's report of turn 1", first["cycle"]["report"])
        self.assertEqual(len(first["cycle"]["commits"]), 1)
        self.assertIn("Made-up work, turn 1", first["cycle"]["commits"][0])
        self.assertEqual((first["cycle"]["nextCycleTakes"], first["cycle"]["cost"]), (CONTINUE, 0.5))
        self.assertIn("single_run.py answer thing continue|stop", first["answer"])
        self.tool("answer", "thing", "continue", "--reason", "The thing does not work yet.")
        second = self.wait()
        self.assertEqual((second["event"]["type"], second["cycle"]["cycle"]), ("run", 2))
        self.assertEqual(second["cycle"]["cost"], 0.5, "the cycle's own turn: the session's running total, less what it was "
                         "before that turn (the compaction between the two cycles is a turn of its own, and not the cycle's)")
        self.tool("answer", "thing", "stop", "--reason", "The thing works.")
        ended = self.wait(kind="ended")
        # The verdict names what the watcher was shown, and who judged.
        n, judged = second["event"]["n"], json.loads((self.run_dir() / f"verdict-{second['event']['n']}.json").read_text())
        shown = (self.run_dir() / f"assessment-{n}.json").read_bytes()
        self.assertEqual((json.loads(shown), judged["assessment"]), (second["cycle"], hashlib.sha256(shown).hexdigest()))
        self.assertTrue(judged["by"]["kind"])
        self.assertEqual((ended["event"]["status"], ended["state"]["running"]), (0, False))
        self.assertEqual(len(ended["state"]["commits"]), 2)
        self.assertEqual(self.prompts()[:4], [PROMPT, "/compact", CONTINUE, "/compact"])
        self.assertTrue(self.prompts()[4].startswith("The feature loop is ending after 2 cycle(s)"))
        # It asks for the check of the run's own commits. The full one took 21 to 39 minutes in five runs at once (2026-12-23).
        self.assertRegex(self.prompts()[4], r"`python3 llm-dlc/tools/sync.py check --from [k-z]{32}`")
        self.assertNotIn("sync.py check`", self.prompts()[4])
        session = started["session"]
        self.assertIn("--session-id", self.calls()[0]["args"])
        self.assertEqual([c["args"][c["args"].index("--resume") + 1] for c in self.calls()[1:]], [session] * 4)
        text = self.record()
        self.assertIn(f"> {PROMPT}", text)
        self.assertIn(f"> {CONTINUE}", text)
        self.assertIn("decided to continue: the watcher: The thing does not work yet.", text)
        self.assertRegex(text, r"Ended \S+ \S+ after 2 cycle\(s\): the run was ended there \(the watcher: The thing works\.\)")
        # each answer is a decision the user can review
        made = decisions.fold(decisions.read("single-thing", self.root / "llm-dlc/decisions")).values()
        self.assertEqual(sorted((d["decision"]["option"], d["decision"]["rationale"]) for d in made),
                         [("continue", "The thing does not work yet."), ("stop", "The thing works.")])
        self.assertTrue(all("single-agent run" in d["asked"]["question"] for d in made))
        self.assertEqual(json.loads(self.tool("wait", "thing", "--timeout", 1)[1])["kind"], "not-running")
        # the agent's shell holds nothing of the loop or the run: a test it ran of these scripts would ask the real watcher
        self.assertEqual([c["run"] for c in self.calls()], [[]] * len(self.calls()))

    @cost("tool")
    def test_a_message_a_person_sets_while_a_cycle_runs_is_what_the_next_cycle_takes_and_a_watcher_sets_none(self):
        self.start("--prompt", PROMPT, modes="wait,commit")
        self.assertEqual(json.loads(self.tool("message", "thing")[1])["continueMessage"], single_run.DEFAULT_CONTINUE)
        self.under_way()
        # from a session's shell, the watcher's included: refused, and the message stays as it is
        status, _, err = self.tool("message", "thing", "Do something else.", ok=False)
        self.assertEqual(status, 1)
        self.assertIn("a person's to change, from their own terminal", err)
        self.assertIn("end it", err)
        with mock.patch.dict(os.environ, {"CLAUDECODE": "1"}), mock.patch.object(sys.stdin, "isatty", lambda: True, create=True):
            self.assertFalse(single_run.person_at_terminal())
        with mock.patch.object(single_run, "person_at_terminal", lambda: True):
            said = self.tool("message", "thing", "Now the tests.")[1]
        self.assertIn("is not interrupted", said)
        self.go.write_text("go\n")
        first = self.wait()
        self.assertEqual(first["cycle"]["nextCycleTakes"], "Now the tests.")
        self.assertIn("never yours", first["cycle"]["hint"])
        self.assertNotIn("--message", first["answer"])
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):  # an answer carries no message
            single_run.main(["answer", "thing", "continue", "--reason", "Half is left.", "--message", "Mine."], root=self.root)
        self.tool("answer", "thing", "continue", "--reason", "The tests are left.")
        self.wait()
        self.tool("answer", "thing", "stop", "--reason", "Done.")
        self.wait(kind="ended")
        work = [p for p in self.prompts() if p != "/compact" and not p.startswith("The feature loop is ending")]
        self.assertEqual(work, [PROMPT, "Now the tests."])
        self.assertIn("from cycle 2 the continue message is: Now the tests.", self.record())
        history = json.loads(self.tool("message", "thing")[1])["history"]
        self.assertEqual([(h["text"], h["set"]) for h in history],
                         [(single_run.DEFAULT_CONTINUE, "at the start"), ("Now the tests.", "by a person, from their terminal")])
        # nor does a restart change it: the run goes on with the message as it stands
        status, _, err = self.tool("start", "thing", "--continue", "Mine.", "--memory", "none", ok=False)
        self.assertEqual(status, 1)
        self.assertIn("a person changes from their own terminal", err)

    def verbatim_cycles(self, client):
        from factory.briefs import brief_queue as queue
        first = "  Read {brief}.\n## Continue message\nPreserve this.  \n\n"
        cont = "Go on with {brief}.\r\nNo final newline  "
        entry = dict(name="thing", source="notes/brief.md")
        settings = dict(queue.DEFAULTS, kind="product", proofMode="single-parent", prompt="verbatim",
                        first=first, ending="open" if client == "codex" else "bounded", **{"continue": cont})
        expected = [text.replace("{brief}", "`notes/brief.md`") for text in (first, cont)]
        with mock.patch.object(Path, "home", return_value=self.tmp):
            paths = queue.prompt_files(self.root, entry, settings)
        self.assertEqual([p.read_bytes() for p in paths], [t.encode() for t in expected])
        record = queue.ran_with(entry, settings, settings, {}, "domain")
        log = self.tmp / "codex.jsonl"
        self.start("--prompt-file", paths[0], "--continue-file", paths[1], "--client", client,
                   "--brief", entry["source"], "--cycles", 2, "--queue-record", json.dumps(record),
                   CODEX_HOME=str(self.tmp / "codex-home"), AGENT_CLIENT_CODEX=CODEX_STANDIN,
                   CODEX_STANDIN_STATE=str(self.tmp / "codex"), CODEX_STANDIN_LOG=str(log), CODEX_STANDIN_MODES="commit")
        self.wait(kind="question")
        self.tool("answer", "thing", "continue", "--reason", "More to do.")
        self.wait(kind="ended")
        if client == "codex":
            calls = [c["argv"] for c in self.codex_logged(log) if c.get("argv", [None])[0] == "exec"]
            self.assertEqual([a[-1] for a in calls[:2]], expected)
            for args in calls:
                self.assertNotIn("features.multi_agent=false", args)
                self.assertNotIn("features.multi_agent_v2=false", args)
        else:
            calls = [c["args"] for c in self.calls() if c.get("work")]
            self.assertEqual([a[a.index("-p")+1] for a in calls], expected)
            for args in calls:
                self.assertNotIn("--disallowedTools", args)

    @cost("tool")
    def test_verbatim_codex_cycles(self):
        self.verbatim_cycles("codex")

    @cost("tool")
    def test_verbatim_claude_cycles(self):
        self.verbatim_cycles("claude")

    @cost("tool")
    def test_a_brief_is_named_after_the_text_of_every_cycle_and_nothing_else_is_added(self):
        self.jj("describe", "-m", "The brief")
        self.jj("new")
        started = self.start("--prompt", PROMPT, "--continue", CONTINUE, "--brief", self.root / "notes/brief.md", "--cycles", 2)
        self.assertEqual((started["brief"], started["cycles"]), ("notes/brief.md", 2))
        self.wait()
        self.tool("answer", "thing", "continue", "--reason", "More to do.")
        ended = self.wait(kind="ended")  # the second cycle is the count's last: nothing is asked after it
        self.assertEqual(ended["event"]["status"], 0)
        named = "\n\nThe brief for this work is `notes/brief.md`. Read it in full first, even if you have read it before: what you remember of it may be a summary."
        work = [p for p in self.prompts() if p != "/compact" and not p.startswith("The feature loop is ending")]
        self.assertEqual(work, [PROMPT + named, CONTINUE + named])
        self.assertRegex(self.record(), r"Ended \S+ \S+ after 2 cycle\(s\)\.")

    @cost("tool")
    def test_a_cycle_with_no_commit_is_the_watchers_to_judge_and_may_go_on(self):
        self.start("--prompt", PROMPT, "--continue", CONTINUE, modes="leave,commit")
        first = self.wait()
        self.assertEqual((first["cycle"]["commits"], first["cycle"]["uncommitted"]), ([], ["left.txt"]))
        self.assertIn("made no commit", first["cycle"]["hint"])
        self.assertIn("left files uncommitted", first["cycle"]["hint"])
        self.tool("answer", "thing", "continue", "--reason", "It says it will commit next.", "--confidence", "medium")
        second = self.wait()
        self.assertEqual((second["cycle"]["cycle"], len(second["cycle"]["commits"])), (2, 1))
        self.assertNotIn("made no commit", second["cycle"]["hint"])
        self.tool("answer", "thing", "stop", "--reason", "Committed.")
        self.assertEqual(self.wait(kind="ended")["event"]["status"], 0)
        text = self.record()
        self.assertRegex(text, r"- cycle 1, \S+ \S+: no commit\n  - decided to continue: the watcher: It says it will commit next\.")
        made = decisions.fold(decisions.read("single-thing", self.root / "llm-dlc/decisions")).values()
        self.assertEqual(sorted(d["decision"]["confidence"]["level"] for d in made), ["high", "medium"])

    @cost("timing", "real-time --verdict-wait 2 timeout on a live background loop (~9-18 s); "
          "no longer checks live verdict-wait expiration stopping an idle cycle before compaction by default")
    def test_a_cycle_with_no_commit_and_no_verdict_ends_the_run_before_its_compact(self):
        self.start("--prompt", PROMPT, "--continue", CONTINUE, modes="idle", wait=2)
        # nobody answers: the loop's wait runs out, and a cycle with no commit and no verdict is a session to look at
        until = time.time() + 60
        while time.time() < until and single_run.Run(self.root, "thing").running():
            time.sleep(0.2)
        ended = self.wait(kind="ended")
        self.assertEqual(ended["event"]["status"], 1)
        self.assertRegex(self.record(), r"Stopped \S+ \S+: cycle 1 made no commit, and no verdict came from the watcher")
        self.assertEqual(self.prompts(), [PROMPT], "stopped before the compact: the session keeps its context")
        status, _, err = self.tool("answer", "thing", "stop", "--reason", "Too late.", ok=False)
        self.assertEqual(status, 1)
        self.assertIn("no question", err)

    @cost("timing", "real-time --verdict-wait 1 across two live loop cycles (~12-33 s); "
          "no longer checks live unwatched consecutive-cycle stop behavior by default")
    def test_with_no_watcher_a_run_that_commits_goes_on_and_ends_after_as_many_cycles_unanswered_as_it_is_given(self):
        self.start("--prompt", PROMPT, "--continue", CONTINUE, wait=1, FEATURE_LOOP_UNWATCHED="2")
        until = time.time() + 90
        while time.time() < until and single_run.Run(self.root, "thing").running():
            time.sleep(0.3)
        state = json.loads(self.tool("status", "thing")[1])
        self.assertEqual((state["running"], state["status"], len(state["commits"])), (False, 0, 2))
        text = self.record()
        self.assertIn("decided to continue: no verdict came from the watcher in 1s, and the cycle committed", text)
        self.assertIn("the run was ended there (no verdict came from the watcher after 2 cycle(s) in a row", text)
        self.assertEqual(self.wait(kind="ended")["event"]["status"], 0)

    @cost("tool")
    def test_a_run_that_has_stopped_is_continued_in_its_session_and_a_stop_ends_it_after_the_cycle_under_way(self):
        started = self.start("--prompt", PROMPT, "--continue", CONTINUE, modes="wait")
        self.under_way()
        self.assertEqual(self.tool("start", "thing")[1].split(":")[0], "the run thing is already under way (pid %d)" % started["pid"])
        self.assertIn("Its agent is told after its next tool call", self.tool("stop", "thing")[1])
        ended = self.wait(kind="ended")  # with no question: the stop was applied before one was asked
        self.assertEqual((ended["event"]["status"], len(ended["state"]["commits"])), (0, 1))
        self.assertEqual([c.get("told") for c in self.calls()], [[conductor.STOPPING], None, None], "the compaction and the summary are left alone")
        self.assertIn("a stop was asked during the cycle, and the agent was told", self.record())
        self.assertEqual(list(self.tmp.glob("feature-loop.*")), [])
        events = conductor.read_events(self.run_dir())
        self.assertEqual([e["type"] for e in events], ["cycle-start", "stop-given", "decided", "ended"])
        self.assertEqual((events[2]["decision"], events[2]["basis"]), ("stop", "asked"))    # someone's word, and not the count
        # The loop took the command and its file is gone, and the status is a run's that ended by itself: that a
        # stop was asked of this leg is in the run's own state, for whoever reads how it ended.
        self.assertFalse(any((self.run_dir() / name).exists() for name in ("commands", "commands.taken")))
        applied, = self.run_dir().glob("commands.1.*.applied-0")
        self.assertEqual(applied.read_text(), "stop\n")
        asked = json.loads((self.run_dir() / "watch.json").read_text())["stopAsked"]
        self.assertEqual((asked["now"], asked["leg"], bool(asked["at"]), bool(asked["by"]["kind"])), (False, 1, True, True))
        status, _, err = self.tool("start", "thing", "--session", PARENT, ok=False)
        self.assertEqual(status, 1)
        self.assertIn("has its session", err)
        again = self.start(modes="commit")
        self.assertEqual((again["session"], again["firstCycleTakes"], again["newSession"]), (started["session"], "the continue message", False))
        self.assertIsNone(json.loads((self.run_dir() / "watch.json").read_text())["stopAsked"], "asked of the leg before, not of this one")
        aside, = self.run_dir().glob("leg-1.*.events.jsonl")
        self.assertEqual([json.loads(line) for line in aside.read_text().splitlines()], events, "what the leg before said is kept")
        self.wait()
        self.tool("answer", "thing", "stop", "--reason", "Enough.")
        ended = self.wait(kind="ended")
        self.assertEqual((ended["state"]["legs"], len(ended["state"]["commits"])), (2, 2))
        work = [c for c in self.calls() if c.get("work")]
        self.assertEqual([c["args"][c["args"].index("-p") + 1] for c in work], [PROMPT, CONTINUE])
        self.assertIn("--resume", work[1]["args"])

    @cost("tool")
    def test_a_run_in_a_workspace_of_its_own_is_made_from_the_lines_last_commit_and_landed_afterwards(self):
        (self.root / "notes/later.md").write_text("not committed\n")
        status, _, err = self.tool("start", "thing", "--prompt", PROMPT, "--workspace", "apart", "--brief", self.root / "notes/later.md",
                                   "--memory", "none", ok=False)
        self.assertEqual(status, 1)
        self.assertIn("is not committed as it stands", err)
        (self.root / "notes/later.md").unlink()
        from test_landing import FAKE_SYNC
        (self.root / "llm-dlc/tools/sync.py").write_text(FAKE_SYNC)
        self.enterContext(mock.patch.dict(os.environ, {"STATUSES": str(self.tmp)}))
        self.jj("describe", "-m", "The brief")
        self.jj("new")
        started = self.start("--prompt", PROMPT, "--workspace", "apart", "--brief", "notes/brief.md")
        folder = self.tmp / "checkout-apart"
        self.assertEqual((started["folder"], started["workspace"], started["brief"]), (str(folder), "apart", "notes/brief.md"))
        self.assertIn("locked Retain run workspace apart",
                      subprocess.check_output(["git", "worktree", "list", "--porcelain"], cwd=self.root, text=True))
        self.assertIn("workspaceMade", started)
        first = self.wait()
        self.assertEqual(len(first["cycle"]["commits"]), 1)
        self.assertEqual(self.tool("land", "thing", ok=False)[0], 1, "not while the run is under way")
        self.tool("answer", "thing", "stop", "--reason", "Done.")
        self.wait(kind="ended")
        self.assertTrue(all(c["cwd"] == str(folder) for c in self.calls()))
        self.assertFalse((self.root / "work.txt").exists())
        self.assertIn("Made-up work, turn 1", self.record(folder=folder))
        landed = json.loads(self.tool("land", "thing")[1])
        self.assertIn("merged", landed["landed"])
        self.assertTrue((self.root / "work.txt").exists())
        self.assertIn("Made-up work, turn 1", self.jj("log", "--no-graph", "-r", "parents(@-)", "-T", "description"))
        self.assertIn("Done.", self.jj("file", "show", "-r", "@-", "llm-dlc/decisions/single-thing.jsonl"))
        # What the watcher collects while the run is stopped is committed on the line; a restart brings the workspace
        # onto the line, so the agent sees it (VF-070, item 7).
        (self.root / "result.json").write_text("{}\n")
        self.jj("commit", "-m", "Record verification results")
        again = self.start()
        self.assertIn("moved onto", again["workspaceOntoLine"])
        self.assertTrue((folder / "result.json").exists())
        self.wait()
        self.tool("answer", "thing", "stop", "--reason", "Done.")
        self.wait(kind="ended")

    @cost("tool")
    def test_a_working_copy_another_session_left_stale_after_a_turn_is_recovered_and_the_run_goes_on(self):
        # 2026-11-23 21:15: a turn ended well, jj then said "The working copy is stale", and the run ended with
        # status 1 before its verdict.
        self.start("--prompt", PROMPT, "--continue", CONTINUE, modes="stale,commit", STANDIN_OTHER=str(self.tmp / "other"))
        first = self.wait()
        self.assertEqual(first["cycle"]["cycle"], 1)
        self.assertIn("Made-up work, turn 1", " ".join(first["cycle"]["commits"]))
        log = (self.run_dir() / "loop.log").read_text()
        self.assertIn("the working copy is stale", log)
        self.assertIn("ran jj workspace update-stale", log)
        self.tool("answer", "thing", "continue", "--reason", "It goes on.")
        second = self.wait()
        self.assertEqual(second["cycle"]["cycle"], 2)
        self.tool("answer", "thing", "stop", "--reason", "Done.")
        self.assertEqual(self.wait(kind="ended")["event"]["status"], 0)
        self.assertRegex(self.record(), r"- \S+ \S+: the working copy was stale after another session's jj operation, "
                                        r"and unstale\.py recovered it")
        self.assertEqual((self.root / "other.txt").read_text(), "another session's file\n")

    @cost("tool")
    def test_a_stale_working_copy_that_unstale_cannot_recover_still_ends_the_run_for_a_person(self):
        (self.root / "llm-dlc/tools/unstale.py").write_text("import sys\nprint('two copies with edits of their own')\nsys.exit(1)\n")
        self.start("--prompt", PROMPT, "--continue", CONTINUE, modes="stale", STANDIN_OTHER=str(self.tmp / "other"))
        ended = self.wait(kind="ended")
        self.assertEqual(ended["event"]["status"], 1)
        log = (self.run_dir() / "loop.log").read_text()
        self.assertIn("two copies with edits of their own", log)
        self.assertIn("unstale.py could not recover the working copy; it needs a person", log)

    @cost("tool")
    def test_a_last_cycle_whose_turn_failed_ends_the_run_needing_attention_and_not_as_done(self):
        # One cycle, so no question is put to the watcher and the count ends the run: before 2026-11-19 a turn that
        # had failed there was logged, compacted over and summarized, and the run ended with status 0.
        self.start("--prompt", PROMPT, "--client", "codex", "--cycles", 1, **self.codex(CODEX_STANDIN_MODES="fail"))
        ended = self.wait(kind="ended")
        self.assertEqual((ended["event"]["status"], ended["state"]["running"]), (1, False))
        self.assertIn("a turn or a compaction did not end well", ended["event"]["note"])
        text = self.record()
        self.assertRegex(text, r"Stopped \S+ \S+: the turn of cycle 1 did not end well: the client reported error_\w+: "
                               r".*usage limit.*; session \S+ needs attention\.")
        self.assertNotIn("Ended ", text)
        self.assertEqual(self.codex_calls(), ["exec"])  # no compaction and no summary over a turn that failed
        # a turn that was cut off leaves no result at all, and is no cycle's work either
        self.start("--prompt", PROMPT, "--client", "codex", "--cycles", 1, name="cut", **self.codex(CODEX_STANDIN_MODES="truncated",
                   CODEX_STANDIN_STATE=str(self.tmp / "codex-cut")))
        ended = self.wait("cut", kind="ended")
        self.assertEqual(ended["event"]["status"], 1)
        self.assertRegex(self.record("cut"), r"Stopped \S+ \S+: the turn of cycle 1 did not end well: the client ")

    @cost("tool")
    def test_a_client_error_after_the_turns_closing_message_ends_the_cycle_as_a_cycle_does_for_the_watchers_verdict(self):
        # 2026-12-03 00:59Z: a fourth cycle had committed and written its closing summary when Codex reported "Selected
        # model is at capacity". The loop stopped as if the turn had failed, and the session was started again.
        (self.root / "notes/brief.md").write_text("# The made-up thing\n\nIt should work.\n\n## Stopping point\n\nWhen the thing works on the two "
                                                  "made-up inputs. Polish is not part of it.\n\n## After it\n\nNothing.\n")
        queue = self.root / "llm-dlc/loop-summaries/queue.json"
        queue.parent.mkdir(parents=True, exist_ok=True)
        queue.write_text(json.dumps({"defaults": {}, "entries": [
            {"name": "thing", "state": "domain", "runs": {"domain": "thing"}}, {"name": "next-brief", "state": "queued", "runs": {}},
            {"name": "gone", "state": "removed", "runs": {}}, {"name": "one-more", "state": "queued", "runs": {}}]}))
        self.start("--prompt", PROMPT, "--continue", CONTINUE, "--client", "codex", "--brief", "notes/brief.md",
                   **self.codex(CODEX_STANDIN_MODES="late-error,idle"))
        first = self.wait()
        self.assertEqual((first["kind"], first["event"]["type"]), ("question", "run"))
        cycle = first["cycle"]
        self.assertIn("Selected model is at capacity", cycle["clientError"])
        self.assertIn("the stand-in's report of turn 1 (late-error)", cycle["report"])  # the agent's words, not the client's error
        self.assertEqual(len(cycle["commits"]), 1)
        # What the verdict is weighed against: the brief's stopping point, and the briefs that wait behind the run.
        self.assertEqual(cycle["stoppingPoint"], {"from": "notes/brief.md",
                                                  "text": "When the thing works on the two made-up inputs. Polish is not part of it."})
        self.assertEqual(cycle["waitingBehind"], ["next-brief", "one-more"])
        for said in ("The client reported an error after this cycle's closing message", "The run states its stopping point (notes/brief.md)",
                     "2 brief(s) wait behind this run (next-brief, one-more)"):
            self.assertIn(said, cycle["hint"])
        self.tool("answer", "thing", "stop", "--reason", "The stopping point is reached.")
        ended = self.wait(kind="ended")
        self.assertEqual(ended["event"]["status"], 0)
        text = self.record()
        self.assertIn("after the turn's closing message the client reported error_during_execution: Selected model is at capacity", text)
        self.assertIn("Made-up work by the stand-in, turn 1", text)
        self.assertIn("Ended ", text)
        self.assertNotIn("Stopped ", text)
        # An error that comes while the agent still has a call out is a turn that failed, commit or no commit.
        self.start("--prompt", PROMPT, "--client", "codex", "--cycles", 1, name="cut",
                   **self.codex(CODEX_STANDIN_MODES="cut-short", CODEX_STANDIN_STATE=str(self.tmp / "codex-cut")))
        ended = self.wait("cut", kind="ended")
        self.assertEqual(ended["event"]["status"], 1)
        self.assertRegex(self.record("cut"), r"Stopped \S+ \S+: the turn of cycle 1 did not end well, after its commit \w+: the client reported "
                                             r"error_during_execution: .*at capacity")

    @cost("tool")
    def test_a_stopping_point_is_read_from_the_results_page_then_the_brief_and_a_run_knows_what_waits_behind_it(self):
        folder = self.tmp / "elsewhere"
        (folder / "llm-dlc/loops").mkdir(parents=True)
        (folder / "notes").mkdir()
        brief = folder / "notes/a-brief.md"
        brief.write_text("# A brief\n\nNo word of where it stops.\n")
        self.assertIsNone(single_run.stopping_point(folder, "notes/a-brief.md"))
        self.assertIsNone(single_run.stopping_point(folder, None))
        brief.write_text("# A brief\n\n### stopping point\n\nThe six replays pass.\n\n#### Not part of it\n\nA seventh.\n\n### After\n\nMore.\n")
        self.assertEqual(single_run.stopping_point(folder, "notes/a-brief.md"),
                         {"from": "notes/a-brief.md", "text": "The six replays pass.\n\n#### Not part of it\n\nA seventh."})
        # The results page is the later word, which the agent writes as it works.
        (folder / "llm-dlc/loops/a-brief-results.md").write_text("# Results\n\n## Stopping point\n\nFive replays pass; the sixth needs the user.\n\n## Done\n")
        self.assertEqual(single_run.stopping_point(folder, str(brief)),
                         {"from": "llm-dlc/loops/a-brief-results.md", "text": "Five replays pass; the sixth needs the user."})
        (folder / "llm-dlc/loop-summaries").mkdir()
        (folder / "llm-dlc/loop-summaries/queue.json").write_text(json.dumps({"entries": [
            {"name": "a", "state": "setup", "runs": {"setup": "a-setup"}}, {"name": "b", "state": "queued"}]}))
        self.assertEqual((single_run.waiting_behind(folder, "a-setup"), single_run.waiting_behind(folder, "b"), single_run.waiting_behind(self.tmp, "a")),
                         (["b"], None, None))

    @cost("tool")
    def test_a_compaction_that_fails_is_not_a_normal_end_and_a_turn_that_ends_well_with_no_commit_still_is(self):
        self.start("--prompt", PROMPT, "--client", "codex", "--cycles", 1,
                   **self.codex(CODEX_STANDIN_MODES="commit", CODEX_STANDIN_COMPACT="fail"))
        ended = self.wait(kind="ended")
        self.assertEqual(ended["event"]["status"], 1)
        text = self.record()
        self.assertRegex(text, r"Stopped \S+ \S+: the compaction after cycle 1 did not end well: .*; session \S+ needs attention\.")
        self.assertIn("Made-up work by the stand-in, turn 1", text)  # the cycle's commit is in the record
        self.assertIn("## Summary", text)                             # and the run that was ending gets its summary
        # the count's last cycle ended well and made no commit: the run ends as it always did
        self.start("--prompt", PROMPT, "--client", "codex", "--cycles", 1, name="quiet",
                   **self.codex(CODEX_STANDIN_MODES="idle", CODEX_STANDIN_STATE=str(self.tmp / "codex-quiet")))
        ended = self.wait("quiet", kind="ended")
        self.assertEqual(ended["event"]["status"], 0)
        self.assertRegex(self.record("quiet"), r"- cycle 1, \S+ \S+: no commit\n(.|\n)*Ended \S+ \S+ after 1 cycle\(s\)\.")

    @cost("tool")
    def test_a_restart_keeps_the_leg_befores_limits_and_says_so(self):
        started = self.start("--prompt", PROMPT, "--cycles", 1)
        self.assertNotIn("keptFromTheLegBefore", started)
        self.assertEqual(self.wait(kind="ended")["event"]["status"], 0)
        # a landing of this leg is not one of the next: the queue lands a run only while its mark is empty
        single_run.Run(self.root, "thing").update(landed="made-up landing of the leg before")
        # a bare restart: the count of cycles and the queue left alone are the leg before's, not the defaults
        with mock.patch.dict(os.environ, {"STANDIN_MODES": "commit"}):
            again = json.loads(self.tool("start", "thing", "--memory", "none", "--verdict-wait", 30)[1])
        self.assertFalse(single_run.Run(self.root, "thing").read().get("landed"))
        self.assertEqual((again["cycles"], again["verificationQueue"]), (1, "off"))
        self.assertEqual(len(again["keptFromTheLegBefore"]), 2)
        self.assertIn("--cycles 0 removes the limit", again["keptFromTheLegBefore"][0])
        self.assertIn("--verification turns it on", again["keptFromTheLegBefore"][1])
        self.assertEqual(self.wait(kind="ended")["event"]["status"], 0)  # one cycle more, and it ended by its count
        self.assertRegex(self.record(), r"Ended \S+ \S+ after 1 cycle\(s\)\.")
        # a limit given anew is the leg's own, and 0 removes it
        with mock.patch.dict(os.environ, {"STANDIN_MODES": "commit", "STANDIN_GO": str(self.go)}):
            free = json.loads(self.tool("start", "thing", "--memory", "none", "--verdict-wait", 30, "--cycles", 0, "--no-verification")[1])
        self.assertEqual((free["cycles"], "keptFromTheLegBefore" in free), ("no limit", False))
        self.tool("stop", "thing", "--now")

    @cost("tool")
    def test_a_codex_run_starts_only_with_the_checkouts_instructions_and_restarts_only_with_its_thread(self):
        codex = self.codex(CODEX_STANDIN_MODES="commit")
        # what Codex reads first when it is there: the run would be given other instructions than this checkout's
        (self.root / "AGENTS.md").write_text("Other instructions.\n")
        with mock.patch.dict(os.environ, codex):
            status, _, err = self.tool("start", "thing", "--prompt", PROMPT, "--client", "codex", "--memory", "none", "--no-verification", ok=False)
        self.assertEqual(status, 1)
        self.assertIn("AGENTS.md shadows CLAUDE.md", err)
        self.assertFalse((self.run_dir() / "watch.json").exists() and json.loads((self.run_dir() / "watch.json").read_text()).get("loop"))
        (self.root / "AGENTS.md").unlink()
        started = self.start("--prompt", PROMPT, "--client", "codex", "--cycles", 1, **codex)
        self.assertEqual(self.wait(kind="ended")["event"]["status"], 0)
        binding = self.root / "llm-dlc/loop-summaries/agent-sessions" / f"{started['session']}.json"
        thread = json.loads(binding.read_text())["thread"]
        # the folder no longer says which thread the run had: a new one would be told to go on with work it never saw
        kept = binding.read_text()
        binding.unlink()
        with mock.patch.dict(os.environ, codex):
            status, _, err = self.tool("start", "thing", "--memory", "none", ok=False)
        self.assertEqual(status, 1)
        self.assertIn(f"had a Codex thread ({thread})", err)
        self.assertEqual(self.codex_calls().count("exec"), 2)  # the one cycle and its summary: nothing since
        binding.write_text(kept)
        with mock.patch.dict(os.environ, codex):
            again = json.loads(self.tool("start", "thing", "--memory", "none")[1])
        self.assertEqual((again["cycles"], again["firstCycleTakes"]), (1, "the continue message"))
        self.assertEqual(self.wait(kind="ended")["event"]["status"], 0)

    @cost("tool")
    def test_a_run_that_continues_a_session_is_charged_its_own_turns_and_the_log_gives_both_figures(self):
        """Claude Code ends a turn with the session's running total (session 2dca147d read $408.83 at the end of one
        run and $494.04, $500.46 and $514.33 in the next, whose own share was about $105). A run that continues a
        session is charged the rise, from its first turn on, and loop.log and the run's record say so turn by turn."""
        given = [380.03, 400.0, 408.83, 494.04, 496.0, 500.46, 510.0, 514.33]  # one for each turn the session takes, in order
        totals = ",".join(str(x) for x in given)
        earlier = self.start("--prompt", PROMPT, "--cycles", 1, name="earlier", STANDIN_TOTALS=totals)
        self.assertEqual(self.wait("earlier", kind="ended")["event"]["status"], 0)
        took = len(self.calls())  # the cycle, its compaction and the summary
        before, cycle = given[took - 1], given[took]
        self.assertEqual(json.loads(self.tool("status", "earlier")[1])["spent"], before)
        self.start("--prompt", PROMPT, "--continue", CONTINUE, "--session", earlier["session"], name="later", STANDIN_TOTALS=totals)
        first = self.wait("later")
        self.assertEqual((first["event"]["type"], first["cycle"]["cycle"]), ("run", 1))
        self.assertEqual(first["cycle"]["cost"], round(cycle - before, 4), "the rise, and not the session's total or nothing")
        log = (self.run_dir("later") / "loop.log").read_text()
        self.assertIn(f"${cycle - before:.2f} this turn, session ${cycle:.2f}", log)
        self.tool("answer", "later", "continue", "--reason", "The thing does not work yet.")
        self.wait("later", kind="question")
        self.tool("answer", "later", "stop", "--reason", "The thing works.")
        self.wait("later", kind="ended")
        state = json.loads(self.tool("status", "later")[1])
        last = given[min(len(self.calls()), len(given)) - 1]
        self.assertEqual(state["spent"], round(last - before, 2), "every turn of the run, each once: what the run itself cost")
        self.assertEqual((state["turnCosts"]["turns"], state["turnCosts"]["unknownTurns"]), (len(self.calls()) - took, 0))
        self.assertEqual(state["turnCosts"]["sessions"], {earlier["session"]: last})
        rows = single_run.session_costs.rows_of(single_run.session_costs.journal_path(self.run_dir("later")))
        self.assertEqual({r["kind"] for r in rows}, {"cycle", "compact", "summary"})
        self.assertEqual(sorted(r["cycle"] for r in rows if r["kind"] == "cycle"), ["1", "2"])
        said = single_run.summary(single_run.state(single_run.Run(self.root, "later")))
        self.assertIn(f"- spend: ${last - before:.2f} for this run's own {len(rows)} turn(s) (session {earlier['session'][:8]} stands at ${last:.2f}", said)

    @cost("tool")
    def test_a_codex_runs_turns_each_cost_what_they_report_and_the_log_gives_both_figures(self):
        """The Codex binding prices each turn by itself. Read as a running total, as Claude Code's figure is, the
        second cycle of verification-intake-fast-follow-10 came out at nought (its turns read $75.81, $0.61, $17.66)."""
        # The binding prices a turn from the thread's log, with the checkout's own price list and readers.
        for name in ("codex_rollout.py", "metrics.py"):
            shutil.copy(TOOLS / name, self.root / "llm-dlc/tools" / name)
        (self.root / "llm-dlc/pricing.json").write_text(json.dumps({"models": {"gpt-6.2-sol": {
            "input": 2, "output": 10, "cache_read": 0.1, "cache_write_5m": 2.5, "cache_write_1h": 5}}}))
        codex = self.codex(CODEX_STANDIN_MODES="commit", CODEX_HOME=str(self.tmp / "codex-home"),
                           CODEX_STANDIN_USAGE="200000,10000")  # at $2 and $10 a million tokens, $0.50 a turn
        self.start("--prompt", PROMPT, "--continue", CONTINUE, "--client", "codex", "--model", "claude-opus-5-6", **codex)
        first = self.wait()
        self.assertEqual(first["cycle"]["cost"], 0.5)
        self.tool("answer", "thing", "continue", "--reason", "The thing does not work yet.")
        second = self.wait(kind="question")
        self.assertEqual(second["cycle"]["cost"], 0.5, "the turn's own cost, and not what is left of it after the turn before")
        self.tool("answer", "thing", "stop", "--reason", "The thing works.")
        self.wait(kind="ended")
        log = (self.run_dir() / "loop.log").read_text()
        self.assertIn("$0.50 this turn, session $0.50", log)
        self.assertIn("$0.50 this turn, session $1.00", log)
        state = json.loads(self.tool("status", "thing")[1])
        priced = [r for r in single_run.session_costs.rows_of(single_run.session_costs.journal_path(self.run_dir())) if r["turnUsd"] is not None]
        self.assertEqual(([r["basis"] for r in priced], state["spent"]), (["client-turn"] * len(priced), 0.5 * len(priced)))
        self.assertGreaterEqual(len(priced), 3, "two cycles and the summary")

    @cost("tool")
    def test_a_run_given_to_codex_takes_the_same_texts_keeps_its_own_thread_and_compacts_between_cycles(self):
        codex_log = self.tmp / "codex.jsonl"
        codex = {"CODEX_HOME": str(self.tmp / "codex-home"),
                 "AGENT_CLIENT_CODEX": CODEX_STANDIN, "CODEX_STANDIN_STATE": str(self.tmp / "codex"),
                 "CODEX_STANDIN_LOG": str(codex_log), "CODEX_STANDIN_MODES": "commit"}
        started = self.start("--prompt", PROMPT, "--continue", CONTINUE, "--client", "codex", "--model", "claude-opus-5-6", **codex)
        self.assertEqual((started["client"], started["model"], started["runs"], started["effort"]),
                         ("codex", "claude-opus-5-6", "gpt-6.2-sol", "high"))
        first = self.wait()
        self.assertEqual((first["kind"], first["event"]["type"], first["cycle"]["cycle"]), ("question", "run", 1))
        self.assertIn(f"the stand-in's report of turn 1 (commit); it was told: {PROMPT}", first["cycle"]["report"])
        self.assertEqual(len(first["cycle"]["commits"]), 1)
        self.assertIn("Made-up work by the stand-in, turn 1", first["cycle"]["commits"][0])
        self.assertIsNone(first["cycle"]["cost"])  # Codex reports tokens: the dollars are not known, and not nought
        self.assertIsNone(json.loads(self.tool("status", "thing")[1])["spent"])  # nor is the run's spend
        self.tool("answer", "thing", "continue", "--reason", "The thing does not work yet.")
        second = self.wait(kind="question")
        self.assertEqual(second["cycle"]["cycle"], 2)
        self.assertIn(f"report of turn 2 (commit); it was told: {CONTINUE}", second["cycle"]["report"])
        self.tool("answer", "thing", "stop", "--reason", "The thing works.")
        self.assertEqual(self.wait(kind="ended")["kind"], "ended")
        calls = [entry for entry in self.codex_logged(codex_log) if "argv" in entry]
        # before anything of the run: the check that Codex is given the checkout's instructions in the agent's folder
        self.assertEqual(calls[0]["argv"][:2], ["debug", "prompt-input"])
        calls = calls[1:]
        work = [c["argv"] for c in calls if c["argv"][0] == "exec"]
        # the first turn starts a thread with the user's prompt, word for word, on the model that stands for Opus 5.6
        self.assertNotIn("resume", work[0])
        self.assertEqual((work[0][-1], work[0][work[0].index("-m") + 1]), (PROMPT, "gpt-6.2-sol"))
        self.assertIn('model_reasoning_effort="high"', work[0])
        thread = json.loads((self.root / "llm-dlc/loop-summaries/agent-sessions" / f"{started['session']}.json").read_text())["thread"]
        # between the cycles the thread is compacted by the client, not sent the word /compact
        self.assertEqual([c["argv"][0] for c in calls][:3], ["exec", "app-server", "exec"])
        self.assertEqual((self.tmp / "codex" / "compacted").read_text().split()[0], thread)
        self.assertNotIn("/compact", [argv[-1] for argv in work])
        # every later turn resumes that thread, and the second cycle takes the continue message as it is
        self.assertTrue(all(argv[1] == "resume" and argv[-2] == thread for argv in work[1:]))
        self.assertEqual(work[1][-1], CONTINUE)
        # nothing of the run or of the session that started it reaches the worker, and Claude Code ran no turn
        self.assertEqual([(c["identity"], c["run"]) for c in calls], [([], [])] * len(calls))
        self.assertEqual(self.calls(), [])
        text = self.record()
        self.assertIn("The session's turns are carried by codex, which runs gpt-6.2-sol for the claude-opus-5-6 this loop asks for.", text)
        # and names the thread Codex gave the session, under which its trace is: the published record finds the run by it
        self.assertIn(f"Codex thread {thread} carries session {started['session']}.", text)
        self.assertEqual(trace_publisher.record_session(text), thread)
        self.assertRegex(text, r"Ended \S+ \S+ after 2 cycle\(s\): the run was ended there \(the watcher: The thing works\.\)")
        self.assertEqual(json.loads(self.tool("status", "thing")[1])["client"], "codex")
        # a run keeps its client
        status, _, err = self.tool("start", "thing", "--client", "claude", ok=False)
        self.assertEqual(status, 1)
        self.assertIn("keeps the client it started with", err)
        status, _, err = self.tool("start", "other", "--prompt", PROMPT, "--client", "codex", "--model", "claude-sonnet-5-6", ok=False)
        self.assertIn("no Codex model stands for claude-sonnet-5-6", err)

    @cost("tool")
    def test_a_setup_phase_runs_the_templates_texts_on_opus_and_puts_its_notes_into_every_copy_of_the_brief(self):
        (self.root / "llm-dlc/loops").mkdir(parents=True)
        shutil.copy(TOOLS.parent / "loops/setup-agent-template.md", self.root / "llm-dlc/loops/setup-agent-template.md")
        for args, why in ((("setup", "prep"), "for a brief: --brief FILE"),
                          (("setup", "prep", "--brief", "notes/brief.md", "--prompt", PROMPT), "texts are llm-dlc/loops/setup-agent-template.md's"),
                          (("notes", "prep"), "is not a setup run")):
            status, _, err = self.tool(*args, ok=False)
            self.assertEqual(status, 1, args)
            self.assertIn(why, err, args)
        with mock.patch.dict(os.environ, {"STANDIN_MODES": "commit"}):
            started = json.loads(self.tool("setup", "prep", "--brief", self.root / "notes/brief.md", "--memory", "none",
                                           "--no-verification", "--verdict-wait", 30)[1])
        self.assertEqual((started["client"], started["model"], started["effort"]), ("claude", "claude-opus-5-6", "high"))
        self.assertEqual(started["setup"], {"brief": "notes/brief.md", "record": "llm-dlc/loops/brief-setup.md"})
        self.wait("prep")
        first = self.prompts()[0]
        expected, resume = single_run.setup_texts((self.root / single_run.SETUP_TEMPLATE).read_text(),
                                                  **started["setup"])
        self.assertIn(expected.strip(), first)
        self.assertEqual((self.run_dir("prep") / "continue.md").read_text(), resume)
        self.assertIn("claude-opus-5-6", self.calls()[0]["args"])
        self.tool("answer", "prep", "stop", "--reason", "Only its jobs are left.")
        self.wait("prep", kind="ended")
        status, _, err = self.tool("setup", "prep", "--record", "elsewhere.md", ok=False)  # continued, never re-set up
        self.assertIn("only continues it", err)
        status, _, err = self.tool("notes", "prep", ok=False)
        self.assertIn("has not written it", err)
        record = self.root / "llm-dlc/loops/brief-setup.md"
        # The free-form notes of setups before 2026-11-28 are not a record: with those alone, nothing is handed over.
        record.write_text("# Setup\n\nDetail.\n\n## Setup Agent Notes\n\n- Everything is ready, trust me.\n")
        status, _, err = self.tool("notes", "prep", ok=False)
        self.assertEqual(status, 1)
        self.assertIn("has the free-form `## Setup Agent Notes` of setups before 2026-11-28 and no `## Setup record`", err)
        self.assertEqual((self.root / "notes/brief.md").read_text(), "# The made-up thing\n\nIt should work.\n")
        whole = "## Setup record\n\n" + "\n\n".join(f"### {title}\n\n- Everything is cached." for title in single_run.SETUP_SECTIONS)
        record.write_text("# Setup\n\nDetail.\n\n" + whole.replace("### What was withheld, and why\n\n- Everything is cached.\n\n", "") + "\n")
        status, _, err = self.tool("notes", "prep", ok=False)
        self.assertIn("lacks, or has empty: What was withheld, and why. It is written whole by `python3 jobs/setup.py record REQUEST --into llm-dlc/loops/brief-setup.md`", err)
        record.write_text("# Setup\n\nDetail.\n\n" + whole + "\n")
        original = self.tmp / "original-brief.md"
        original.write_text("# The made-up thing\n\nIt should work.\n")
        out = json.loads(self.tool("notes", "prep", "--to", original)[1])
        self.assertEqual(out["changed"], [str(self.root / "notes/brief.md"), str(original)])
        self.assertEqual(out["next"], "commit notes/brief.md with `sync.py commit --only`")
        for path in (self.root / "notes/brief.md", original):
            self.assertEqual(path.read_text(), "# The made-up thing\n\nIt should work.\n\n" + whole + "\n")
        self.assertEqual(json.loads(self.tool("notes", "prep", "--to", original)[1])["changed"], [], "a second time changes nothing")
        record.write_text("# Setup\n\n" + whole.replace("Everything is cached", "Now verified too") + "\n")
        self.tool("notes", "prep")
        self.assertIn("- Now verified too.", (self.root / "notes/brief.md").read_text())
        self.assertNotIn("Everything is cached", (self.root / "notes/brief.md").read_text(), "replaced, not added again")
        # A setup run may be given texts of its own (the queue gives an entry's so), filled in as the template's are.
        with mock.patch.dict(os.environ, {"STANDIN_MODES": "commit"}):
            own = json.loads(self.tool("setup", "prep-own", "--brief", self.root / "notes/brief.md", "--memory", "none", "--no-verification",
                                       "--verdict-wait", 30, "--prompt", "Set up {brief} through jobs, and write {record}.",
                                       "--cycles", 1)[1])
        self.assertIn("notes/brief.md", own["continueMessage"])  # the template's, since none was given
        self.wait("prep-own", kind="ended")
        self.assertTrue(any(p.startswith("Set up `notes/brief.md` through jobs, and write llm-dlc/loops/brief-setup.md.") for p in self.prompts()),
                        self.prompts())

    @cost("tool")
    def test_with_compact_first_a_continued_session_is_compacted_before_the_first_text_and_without_it_nothing_changes(self):
        # A session of this checkout that an earlier run left near its compaction point (a made-up transcript).
        log = single_run.run_common.transcript(self.root, PARENT)
        log.parent.mkdir(parents=True)
        log.write_text(json.dumps(a_call(input_tokens=12, cache_read_input_tokens=580_000, cache_creation_input_tokens=4_000, output_tokens=1_679)) + "\n")
        self.assertEqual(single_run.session_context(self.root, "claude", PARENT)["contextTokens"], 585_691)
        started = self.start("--prompt", PROMPT, "--session", PARENT, "--compact-first", "--cycles", 1)
        self.assertIn("compacted before this leg's first text", started["compactFirst"])
        self.assertEqual(self.wait(kind="ended")["event"]["status"], 0)
        self.assertEqual(self.prompts()[:3], ["/compact", PROMPT, "/compact"], "the compaction comes first, and the first text follows it")
        first = self.calls()[0]["args"]
        self.assertEqual((first[first.index("--resume") + 1], "--session-id" in first), (PARENT, False), "the session it continues")
        told = [e for e in conductor.read_events(self.run_dir()) if e.get("type") == "compaction"]
        self.assertEqual([(e["when"], e["ok"], e["session"], e.get("needsVerdict")) for e in told], [("before-first-cycle", "yes", PARENT, None)],
                         "the watcher is told, and asked nothing")
        self.assertRegex(self.record(), r"- before cycle 1, \S+ \S+: the continued session was compacted first")
        run = json.loads((self.run_dir() / "watch.json").read_text())
        self.assertEqual((run["compactFirst"], run["legs"][0]["compactFirst"]), (True, True))
        # This leg's alone: the run continued later starts its cycle as any does.
        self.log.unlink()
        self.assertNotIn("compactFirst", self.start("--cycles", 1))
        self.wait(kind="ended")
        self.assertEqual(self.prompts()[:2], [single_run.DEFAULT_CONTINUE, "/compact"])
        self.assertFalse(json.loads((self.run_dir() / "watch.json").read_text())["compactFirst"])
        # Without the flag nothing changes: the first text is the first thing the continued session is sent.
        self.log.unlink()
        self.assertNotIn("compactFirst", self.start("--prompt", PROMPT, "--session", PARENT, "--cycles", 1, name="plain"))
        self.wait("plain", kind="ended")
        self.assertEqual(self.prompts()[:2], [PROMPT, "/compact"])
        self.assertEqual([e for e in conductor.read_events(self.run_dir("plain")) if e.get("type") == "compaction"], [])
        # A new session has nothing to compact.
        status, _, err = self.tool("start", "fresh", "--prompt", PROMPT, "--compact-first", "--memory", "none", ok=False)
        self.assertEqual(status, 1)
        self.assertIn("this run starts a new session, which has nothing to compact", err)

    @cost("tool")
    def test_what_cannot_start_says_why_and_starts_nothing(self):
        for args, why in ((("start", "thing"), "needs its first text"),
                          (("start", "Thing", "--prompt", PROMPT), "lower-case letters"),
                          (("start", "thing", "--prompt", PROMPT, "--prompt-file", "x"), "not both"),
                          (("start", "thing", "--prompt", " "), "the text is empty"),
                          (("start", "thing", "--prompt", PROMPT, "--session", PARENT), "no session"),
                          (("start", "thing", "--prompt", PROMPT, "--brief", "nowhere.md"), "no brief at"),
                          (("start", "thing", "--prompt", PROMPT, "--cycles", "-1"), "1 or more"),
                          (("status", "thing"), "no run thing here"),
                          (("message", "thing"), "no run thing here")):
            status, _, err = self.tool(*args, "--memory", "none", ok=False) if args[0] == "start" else self.tool(*args, ok=False)
            self.assertEqual(status, 1, args)
            self.assertIn(why, err, args)
        self.assertFalse(self.run_dir().exists())
        self.assertEqual(self.calls(), [])
        self.assertEqual(json.loads(self.tool("list")[1]), [])


class TheContextOfASession(unittest.TestCase):
    """How large a session's context is now, read from the usage counts of its log (made-up logs, read in process)."""

    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.folder = self.tmp / "checkout"
        self.enterContext(mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.tmp / "claude"), "CODEX_HOME": str(self.tmp / "codex"),
                                                       "AGENT_CLIENT_STATE": str(self.tmp / "bindings")}))
        self.log = single_run.run_common.transcript(self.folder, PARENT)
        self.log.parent.mkdir(parents=True)

    def add(self, *entries, path=None):
        with open(path or self.log, "a") as f:
            f.write("".join(json.dumps(e) + "\n" for e in entries))

    def context(self, client="claude"):
        return single_run.session_context(self.folder, client, PARENT)

    def test_a_claude_sessions_context_is_what_its_last_model_call_read_and_wrote_unless_it_was_compacted_since(self):
        self.assertEqual(self.context()["contextTokens"], None)
        self.assertIn("no log of the session", self.context()["basis"])
        self.add({"type": "user", "message": {"role": "user", "content": "made-up words"}})
        self.assertEqual((self.context()["contextTokens"], self.context()["basis"]), (None, "its log holds no model call's usage"))
        self.add(a_call(input_tokens=10, cache_read_input_tokens=400_000, cache_creation_input_tokens=5_000, output_tokens=1_000))
        self.assertEqual(self.context(), {"contextTokens": 406_010, "basis": "the usage of its last model call"})
        # What follows a model call without being one says nothing new: a tool's result that happens to hold the
        # words, a subagent's call, the client's own note with every count at zero, a line that is no JSON.
        self.add({"type": "user", "message": {"content": [{"type": "tool_result", "content": 'a file that says "compact_boundary" and "usage"'}]}},
                 {**a_call(input_tokens=7, output_tokens=7), "isSidechain": True},
                 a_call(input_tokens=0, output_tokens=0), {"type": "assistant", "message": "not a message"})
        with open(self.log, "a") as f:
            f.write('{"usage": cut off\n')
        self.assertEqual(self.context()["contextTokens"], 406_010)
        self.add(a_call(input_tokens=20, cache_read_input_tokens=580_000, cache_creation_input_tokens=4_000, output_tokens=1_671))
        self.assertEqual(self.context()["contextTokens"], 585_691, "the last call, not the largest")
        # Compacted since: what is left is the compaction's summary, and no line gives its size.
        self.add({"type": "system", "subtype": "compact_boundary", "compactMetadata": {"trigger": "manual", "preTokens": 585_691}},
                 {"type": "user", "isCompactSummary": True, "message": {"content": "a made-up summary"}})
        self.assertEqual(self.context(), {"contextTokens": None, "compactedSince": True, "basis": "compacted after its last model call"})
        self.add(a_call(input_tokens=30, cache_creation_input_tokens=40_000, output_tokens=500))
        self.assertEqual(self.context()["contextTokens"], 40_530, "and once it has worked again, that call's")

    def test_a_damaged_binding_leaves_the_context_and_the_record_unknown_and_is_no_missing_session(self):
        from factory.briefs import brief_records
        bound = self.tmp / "bindings" / f"{PARENT}.json"
        bound.parent.mkdir()
        self.folder.mkdir()
        for client in ("codex", "agy"):
            bound.write_text(json.dumps({"client": client, "thread": "t"}))
            self.assertTrue(single_run.has_session(self.folder, client, PARENT))
            self.assertIs(brief_records._session_binding_info(self.folder, None, client, PARENT)["availableOnHost"], True)
            bound.write_text("{cut")
            self.assertEqual(self.context(client)["contextTokens"], None)
            self.assertIn("could not be read", self.context(client)["basis"])
            self.assertIs(brief_records._session_binding_info(self.folder, None, client, PARENT)["availableOnHost"], False)
            with self.assertRaisesRegex(single_run.Problem, "is damaged"):  # False would let the queue start afresh
                single_run.has_session(self.folder, client, PARENT)

    def near(self, client):
        """What a domain start and a review do with the session at 450,000 tokens."""
        from factory.briefs import brief_queue
        s = dict(client=client, handover="compact", handoverCompactAt="450k", reviewClient=client, reviewHandover="compact", reviewCompactAt="450k")
        return [h["did"] for h in (brief_queue.handover(self.folder, s, PARENT), brief_queue.review_handover(self.folder, s, self.folder, PARENT))]

    def test_a_childs_compaction_hides_no_large_session(self):
        boundary = {"type": "system", "subtype": "compact_boundary"}
        self.add(a_call(input_tokens=500, cache_read_input_tokens=589_000, output_tokens=500), {**boundary, "isSidechain": True})
        self.assertEqual((self.context()["contextTokens"], self.near("claude")), (590_000, ["compact-first"] * 2))
        self.add(boundary, {**boundary, "isSidechain": True})
        self.assertEqual((self.context()["contextTokens"], self.near("claude")), (None, ["nothing"] * 2), "its own compaction ends the look")

    def test_a_long_log_is_read_from_its_end_a_block_at_a_time(self):
        lines = [json.dumps({"n": n, "words": "x" * (n * 7 % 50)}) for n in range(200)]
        self.log.write_text("\n".join(lines) + "\n\n")
        for block in (1, 7, 64, 1 << 20):
            self.assertEqual([line.decode() for line in single_run.lines_from_the_end(self.log, block)], lines[::-1], block)
        self.log.write_text("")
        self.assertEqual(list(single_run.lines_from_the_end(self.log)), [])

    def test_a_codex_sessions_context_is_its_threads_last_usage_record(self):
        thread = "1b1b1b1b-2222-4333-8444-555566667777"
        self.assertIsNone(self.context("codex")["contextTokens"], "no thread is bound to the session here")
        (self.tmp / "bindings").mkdir()
        (self.tmp / "bindings" / f"{PARENT}.json").write_text(json.dumps({"session": PARENT, "thread": thread}))
        self.assertIn("no log of the session", self.context("codex")["basis"])
        rollout = self.tmp / "codex/sessions/2026/12/03" / f"rollout-2026-12-03T06-00-00-{thread}.jsonl"
        rollout.parent.mkdir(parents=True)
        self.add({"type": "token_usage_record", "payload": {"response_id": "r1", "usage": {"input_tokens": 100_000, "output_tokens": 2_000, "total_tokens": 102_000}}},
                 {"type": "token_usage_record", "payload": {"response_id": "r2", "usage": {"input_tokens": 470_000, "output_tokens": 3_000}}}, path=rollout)
        self.assertEqual(self.context("codex"), {"contextTokens": 473_000, "basis": "the usage of its last model call"})
        for size, total, read, written in ((584_000, "584000", 583_000, 1_000), (584_000, -5, 583_000, 1_000), (584_000, True, 583_000, 1_000),
                                           (584_000, 584_000, 1, 1), (473_000, "584000", -1, 1_000), (473_000, None, None, 1_000)):
            with self.subTest(total=total, read=read):  # a record with nothing usable leaves the one before it
                kept = rollout.read_text()
                self.add({"type": "token_usage_record", "payload": {"usage": {"total_tokens": total, "input_tokens": read, "output_tokens": written}}}, path=rollout)
                self.assertEqual((self.context("codex")["contextTokens"], self.near("codex")), (size, ["compact-first"] * 2))
                rollout.write_text(kept)
        self.add({"type": "compacted", "payload": {"latest_token_usage_record": {"usage": {"total_tokens": 473_000}}}}, path=rollout)
        self.assertEqual(self.context("codex")["compactedSince"], True)


class TheRecordAndTheSummary(unittest.TestCase):
    def test_a_summary_says_where_the_cycle_the_commits_the_spend_and_the_queue_stand(self):
        s = {"name": "thing", "running": True, "elapsed": "1 h 05 min",
             "cycle": {"cycle": 3, "began": conductor.now(), "state": "running", "toolCalls": 41, "lastOutput": "2 min ago"},
             "question": None, "commits": ["abcd1234 One", "efgh5678 Two"], "spent": 12.5, "cycleCosts": {"1.1": 5.0, "1.2": 7.5},
             "jobs": {"pending": 1, "running": 0, "finished": 0}, "messagesSet": 2, "messageSet": "2026-11-18T10:22:00Z",
             "continueMessage": "Now the\ntests."}
        text = single_run.summary(s)
        self.assertIn("single-agent run thing · 1 h 05 min", text)
        self.assertIn("- cycle 3 running, 0 min in: 41 tool calls, last output 2 min ago", text)
        self.assertIn("- commits this run: 2, the last: efgh5678 Two", text)
        self.assertIn("- spend: $12.50 over 2 cycle(s) that have ended", text)
        self.assertIn("- job queue: 1 can start, 0 running, 0 back and not collected", text)
        # A queue nobody could read is said to be unknown, and is not the quiet of an empty one.
        unread = single_run.summary({**s, "jobs": {"pending": None, "running": None, "finished": None, "unknown": True}})
        self.assertIn("- the job queue could not be read", unread)
        self.assertIn("unknown, not empty", unread)
        self.assertIn("- the continue message was last set 2026-11-18T10:22:00Z: Now the tests.", text)
        quiet = single_run.summary({**s, "running": False, "cycle": None, "commits": [], "cycleCosts": {}, "messagesSet": 1,
                                    "jobs": {"pending": 0, "running": 0, "finished": 0}, "question": {"type": "run", "number": "1.4"}})
        self.assertIn("· not running", quiet)
        self.assertIn("question 1.4 is open (run)", quiet)
        self.assertNotIn("spend", quiet)

    def test_a_text_comes_from_the_command_line_or_a_file_and_a_run_has_a_plain_name(self):
        self.assertEqual(single_run.text_of("  Go on. \n", None, "--continue"), "Go on.\n")
        self.assertIsNone(single_run.text_of(None, None, "--continue"))
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "text.md").write_text("Two\nlines.\n\n")
            self.assertEqual(single_run.text_of(None, str(Path(tmp) / "text.md"), "--prompt-file"), "Two\nlines.\n")
            with self.assertRaisesRegex(single_run.Problem, "can't be read"):
                single_run.text_of(None, str(Path(tmp) / "none.md"), "--prompt-file")
            run = single_run.Run(Path(tmp), "a-run-2")
            self.assertEqual((run.loop, run.dir), ("single-a-run-2", Path(tmp) / "llm-dlc/loop-summaries/single-a-run-2"))
            self.assertTrue(single_run.set_message(run, "One.\n", "at the start"))
            self.assertFalse(single_run.set_message(run, "One.\n", "again"))
            self.assertEqual([m["text"] for m in single_run.messages(run)], ["One."])
        for bad in ("", "Has Capitals", "has space", "-leading", "x" * 49, "a/b"):
            with self.assertRaises(single_run.Problem):
                single_run.Run(Path("/nowhere"), bad)



class TheSetupPhase(unittest.TestCase):
    TEMPLATE = (TOOLS.parent / "loops/setup-agent-template.md").read_text()

    def test_the_template_gives_two_texts_with_the_brief_and_the_record_filled_in(self):
        record = single_run.setup_record("llm-dlc/loops/spring-briefs.md")
        self.assertEqual(record, "llm-dlc/loops/spring-briefs-setup.md")
        first, cont = single_run.setup_texts(self.TEMPLATE, "llm-dlc/loops/spring-briefs.md", record)
        for text in (first, cont):
            self.assertIn("SETUP AGENT", text)
            self.assertIn("`llm-dlc/loops/spring-briefs.md`", text)
            self.assertNotIn("{", text)
            self.assertIn("`llm-dlc/loops/spring-briefs-setup.md`", text)
            self.assertIn(single_run.SETUP_RECORD, text)
            self.assertIn("jobs/setup.py record", text)
        self.assertNotIn("# Setup agent template", first, "the template's explanation is not a text")
        self.assertIn("Do not look for a way around it", first)
        with self.assertRaisesRegex(single_run.Problem, "needs two sections"):
            single_run.setup_texts("## First text\n\nOnly one.\n", "b.md", "r.md")

    def test_the_notes_are_their_section_alone_and_go_into_a_brief_once(self):
        record = "# Setup\n\n## Revisions\n\nx\n\n## Setup Agent Notes\n\n- ready\n\n### Gaps\n\n- one\n\n## Afterwards\n\ny\n"
        notes = single_run.notes_of(record)
        self.assertEqual(notes, "## Setup Agent Notes\n\n- ready\n\n### Gaps\n\n- one")
        self.assertIsNone(single_run.notes_of("# Setup\n\n## Setup agent notes, lower case\n"))
        brief = "# Brief\n\nBody.\n\n[link]: https://example.invalid\n"
        once = single_run.with_notes(brief, notes)
        self.assertEqual(once, brief.rstrip() + "\n\n" + notes + "\n")
        self.assertEqual(single_run.with_notes(once, notes), once)
        again = single_run.with_notes(once, notes.replace("ready", "all ready"))
        self.assertEqual(again.count(single_run.SETUP_NOTES), 1)
        self.assertIn("- all ready", again)

    def test_a_setup_record_is_read_by_its_five_sections_and_one_that_lacks_any_is_said(self):
        """The record `jobs/setup.py record` writes: the notes step takes the whole section, and says which of its
        five sections is missing or empty rather than hand a domain agent a record with a hole in it."""
        body = "".join(f"### {title}\n\n- something\n\n" for title in single_run.SETUP_SECTIONS)
        record = f"# Setup\n\nWhat the agent did.\n\n## Setup Agent Notes\n\n- older prose\n\n{single_run.SETUP_RECORD}\n\nWritten by a command.\n\n{body}## Afterwards\n\ny\n"
        notes = single_run.notes_of(record)
        self.assertTrue(notes.startswith(single_run.SETUP_RECORD) and notes.endswith("- something") and "Afterwards" not in notes and "older prose" not in notes)
        self.assertEqual(single_run.record_gaps(notes), [])
        cut = notes.replace("### What was withheld, and why\n\n- something\n\n", "").replace("### The judgment calls, and by whom\n\n- something", "### The judgment calls, and by whom\n")
        self.assertEqual(single_run.record_gaps(cut), ["What was withheld, and why", "The judgment calls, and by whom"])
        self.assertEqual(single_run.record_gaps("## Setup Agent Notes\n\n- free prose\n"), [])       # an older record had no fixed sections
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            run = single_run.Run(folder, "setup-test")
            run.update(setup={"record": "case.md"}, folder=directory, workspace="setup-work")
            (folder / "case.md").write_text(cut)
            with mock.patch.object(single_run.landing, "land") as land, contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(single_run.cmd_land(run), 0)
                self.assertEqual(json.loads(out.getvalue())["unfinished"], run.name)
                land.assert_not_called()
            (folder / "case.md").write_text(record)
            self.assertIsNone(single_run.unfinished_setup(run))
        # A brief that carries the older notes takes the record in their place, once.
        brief = "# Brief\n\nBody.\n\n## Setup Agent Notes\n\n- from an earlier setup\n"
        once = single_run.with_notes(brief, notes)
        self.assertEqual((once.count(single_run.SETUP_RECORD), "from an earlier setup" in once, single_run.with_notes(once, notes) == once), (1, False, True))
        # What jobs/setup.py writes is what this reads: the two name the same heading and the same five sections.
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "jobs"))
        import setup as job_setup
        self.assertEqual((job_setup.HEADING, tuple(title for _, title in job_setup.SECTIONS)), (single_run.SETUP_RECORD, single_run.SETUP_SECTIONS))

class NestedStarts(unittest.TestCase):
    """VF-045: `start` (and so `setup`) refuses inside a running loop, before it touches anything."""

    def test_start_inside_a_running_loop_is_refused_before_anything_is_written(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        with mock.patch.object(single_run.run_common, "nested_run_refusal", return_value="refused: made-up loop"), \
                contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(single_run.main(["--root", str(root), "start", "made-up", "--prompt", "work"]), 1)
        self.assertIn("refused: made-up loop", err.getvalue())
        self.assertFalse((root / "llm-dlc" / "loop-summaries" / "single-made-up").exists())


class Refusals(unittest.TestCase):
    def test_a_shared_helper_refuses_in_words_too(self):
        with tempfile.TemporaryDirectory() as root, contextlib.redirect_stderr(io.StringIO()) as err, \
                mock.patch.object(single_run, "cmd_stop", side_effect=single_run.run_common.Problem("the queue is held")):
            self.assertEqual(single_run.main(["--root", root, "stop", "made-up"]), 1)
        self.assertEqual(err.getvalue(), "single_run.py: the queue is held\n")


class AfterItsWorkspaceIsGone(unittest.TestCase):
    def test_a_run_still_says_what_is_on_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = single_run.Run(Path(tmp), "made-up")
            run.dir.mkdir(parents=True)
            (run.dir / "watch.json").write_text(json.dumps({"folder": tmp + "/gone", "workspace": "gone", "base": "0" * 40, "landed": "1" * 40,
                                                            "loop": {"ended": "2026-12-01T10:00:00Z"}, "legs": [{}]}))
            said = single_run.state(run, jobs=False)
        self.assertEqual((said["landed"], said["commits"], said["workspaceGone"], said["running"]), ("1" * 40, [], True, False))


class HungWaits(unittest.TestCase):
    """`unhang` ends a run's wait loop whose pgrep pattern matches only itself (VF-069), and nothing else."""

    def test_a_wait_is_hung_when_only_it_matches_its_pattern_and_it_is_old_enough(self):
        procs = {
            1: {"ppid": 0, "age": 5000, "cmd": "claude -p You are the SETUP AGENT"},
            10: {"ppid": 1, "age": 2000, "cmd": "/bin/bash -c until ! pgrep -f 'python3 llm-dlc/tools/sync.py commit' >/dev/null; do sleep 10; done"},
            11: {"ppid": 1, "age": 2000, "cmd": "/bin/bash -c until ! pgrep -f 'case_job.sh O.. dryrun' >/dev/null && [ 9 -ge 52 ]; do sleep 20; done"},
            12: {"ppid": 1, "age": 2000, "cmd": "/bin/bash -c while pgrep -f \"made-up-build\" >/dev/null; do sleep 5; done"},
            13: {"ppid": 1, "age": 100, "cmd": "bash made-up-build --long"},
            14: {"ppid": 1, "age": 60, "cmd": "/bin/bash -c until ! pgrep -f 'review show' >/dev/null; do sleep 15; done"},
            15: {"ppid": 1, "age": 2000, "cmd": "/bin/bash -c sleep 600"},
            16: {"ppid": 1, "age": 2000, "cmd": "/bin/bash -c source snap.sh && eval 'until ! pgrep -f '\"'\"'review show'\"'\"' "
                                                 ">/dev/null; do sleep 15; done'"},  # as Claude Code runs it
        }
        found = single_run.hung_waits(procs, set(procs), 600)
        self.assertEqual([f["pid"] for f in found], [10, 11, 16],
                         "12 waits on a build that runs, 14 is younger than the limit, 1 and 15 are no waits")
        self.assertEqual((found[1]["patterns"], found[2]["patterns"]), (["case_job.sh O.. dryrun"], ["review show"]))

    def test_unhang_writes_down_what_it_ends_before_it_does(self):
        run = single_run.Run(Path(self.enterContext(tempfile.TemporaryDirectory())), "made-up")
        run.update(session="s")
        self.enterContext(mock.patch.object(single_run, "processes", return_value={}))
        self.enterContext(mock.patch.object(single_run, "hung_waits", return_value=[{"pid": pid, "cmd": "made up"} for pid in (7, 8, 9)]))
        rows = lambda: [(r["pid"], r.get("ending"), r.get("ended")) for r in map(json.loads, (run.dir / "unhang.jsonl").read_text().splitlines())]
        with mock.patch.object(single_run.os, "kill", side_effect=[None, ProcessLookupError, KeyboardInterrupt]), contextlib.suppress(KeyboardInterrupt):
            single_run.cmd_unhang(run, 0, dry_run=False)
        self.assertEqual(rows(), [(7, True, None), (7, None, True), (8, True, None), (8, None, False), (9, True, None)], "9 is known, though nobody could say how it went")
        with mock.patch.object(single_run.os, "kill") as kill, contextlib.redirect_stdout(io.StringIO()):
            single_run.cmd_unhang(run, 0, dry_run=True)
        self.assertEqual((kill.call_count, len(rows())), (0, 5))

    @cost("tool")
    def test_unhang_ends_only_the_hung_wait_of_the_run(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        target = f"made-up-target-{os.getpid()}-{time.time_ns()}"
        start = lambda script: ends_with(self, subprocess.Popen(["bash", "-c", script], start_new_session=True))
        waiting = start(f"exec -a '{target}-here' sleep 60")  # what the second wait waits for
        until(lambda: Path(f"/proc/{waiting.pid}/cmdline").read_text().startswith(target), waiting)  # `exec` leaves it nameless for a moment
        hung = start(f"until ! pgrep -f '{target}-gone' >/dev/null; do sleep 1; done")
        working = start(f"until ! pgrep -f '{target}-here' >/dev/null; do sleep 1; done")
        asleep = lambda: {p["ppid"] for p in single_run.processes().values() if p["cmd"] == "sleep 1"}
        until(lambda: {hung.pid, working.pid} <= asleep(), hung, working)  # each has looked once
        run = single_run.Run(root, "made-up")
        run.dir.mkdir(parents=True)
        run.update(loop={"pid": os.getpid()})  # the test stands in for the run's loop: the waits are below it
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(single_run.cmd_unhang(run, 0, dry_run=False), 0)
        report = json.loads(out.getvalue())
        self.assertEqual(report["ended"], [hung.pid], report)
        self.assertIsNotNone(hung.wait(timeout=10))
        self.assertIsNone(working.poll(), "a wait whose command still runs is left alone")
        self.assertIsNone(waiting.poll())
        self.assertIn(f'"pid": {hung.pid}', (run.dir / "unhang.jsonl").read_text())


    def test_a_wait_on_a_batch_is_hung_when_every_job_left_in_it_is_held(self):
        """The two waits of 2026-12-02 (`pipeline.py wait --batch ... --timeout 7000`) that kept a finished run's
        cycle open: `unhang --dry-run` found nothing, since neither is a pgrep loop."""
        procs = {
            1: {"ppid": 0, "age": 9000, "cmd": "claude -p You are the DOMAIN AGENT"},
            20: {"ppid": 1, "age": 4000, "cmd": "/bin/bash -c cd /w && python3 jobs/pipeline.py wait --batch landed-tests --timeout 7000"},
            21: {"ppid": 20, "age": 4000, "cmd": "python3 jobs/pipeline.py wait --batch landed-tests --timeout 7000"},
            22: {"ppid": 1, "age": 4000, "cmd": "python3 verification/pipeline.py wait --rev HEAD --batch=replay-disk --timeout 7000 --json"},
            23: {"ppid": 1, "age": 4000, "cmd": "python3 jobs/pipeline.py wait --batch at-work --timeout 7000"},
            24: {"ppid": 1, "age": 30, "cmd": "python3 jobs/pipeline.py wait --batch landed-tests --timeout 7000"},
            25: {"ppid": 1, "age": 4000, "cmd": "python3 jobs/pipeline.py wait 20261202-101500-a-job --timeout 7000"},
            26: {"ppid": 1, "age": 4000, "cmd": "python3 jobs/pipeline.py batch landed-tests"},
        }
        asked = []

        def held(batch, rev, cwd):
            asked.append((batch, rev))
            return {"landed-tests": {"batch": batch, "rows": [{"row": "S31", "job": "j1", "state": "blocked", "why": "readiness 0d0d was withheld at the fetch stage"}]},
                    "replay-disk": {"batch": batch, "rows": [{"row": "disk", "job": "j2", "state": "held", "why": "it needs job format level 3 (resources.disk)"}]}}.get(batch)
        found = single_run.held_batch_waits(procs, set(procs), 600, held)
        self.assertEqual([(f["pid"], f["kind"], f["batch"]) for f in found], [(21, "batch-wait", "landed-tests"), (22, "batch-wait", "replay-disk")],
                         "20 is the shell around 21, 23's batch is at work, 24 is younger than the limit, 25 waits for a job and 26 is no wait")
        self.assertEqual(found[1]["held"], [{"row": "disk", "job": "j2", "state": "held", "why": "it needs job format level 3 (resources.disk)"}])
        self.assertEqual(asked, [("landed-tests", None), ("replay-disk", "HEAD"), ("at-work", None)])      # each batch once, at the revision its wait named
        self.assertEqual(single_run.hung_waits(procs, set(procs), 600), [])

    @cost("tool")
    def test_unhang_ends_a_wait_on_a_batch_the_pipeline_of_the_runs_folder_says_is_held_and_leaves_one_at_work(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        # The run's folder, with a stand-in for its pipeline: a wait with --timeout 0 answers as the real one does
        # (exit 5 and the rows of a held batch, exit 3 for one at work), and any other wait says so in a file and stays open.
        (root / "jobs").mkdir()
        (root / "jobs/pipeline.py").write_text(
            "import json, sys, time\n"
            "batch = sys.argv[sys.argv.index('--batch') + 1]\n"
            "if sys.argv[sys.argv.index('--timeout') + 1] != '0':\n"
            "    open(batch, 'w').close()\n"
            "    time.sleep(120)\n"
            "held = batch == 'held-batch'\n"
            "print(json.dumps({'outcome': 'held' if held else 'timeout', 'rows': [\n"
            "    {'row': 'newer', 'job': 'j-newer', 'state': 'held', 'held': 'it needs job format level 3 (resources.disk)', 'why': 'it needs job format level 3'},\n"
            "    {'row': 'withheld', 'job': 'j-withheld', 'state': 'blocked', 'held': None, 'why': 'readiness 0d0d was withheld at the fetch stage'},\n"
            "    {'row': 'done', 'job': 'j-done', 'state': 'collected', 'held': None, 'why': None}]}))\n"
            "sys.exit(5 if held else 3)\n")
        waits = {name: ends_with(self, subprocess.Popen([sys.executable, "jobs/pipeline.py", "wait", "--batch", name, "--timeout", "7000"], cwd=root))
                 for name in ("held-batch", "at-work")}
        until(lambda: all((root / name).exists() for name in waits), *waits.values())
        run = single_run.Run(root, "made-up")
        run.dir.mkdir(parents=True)
        run.update(loop={"pid": os.getpid()}, folder=str(root))  # the test stands in for the run's loop: the waits are below it
        gap = unittest.mock.patch.object(single_run, "BATCH_PROBE_GAP", 0.3)       # a batch is asked twice before its wait is ended
        gap.start()
        self.addCleanup(gap.stop)

        def unhang(dry_run):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(single_run.cmd_unhang(run, 0, dry_run=dry_run), 0)
            return json.loads(out.getvalue())
        named = unhang(True)
        self.assertEqual(([(f["pid"], f["batch"]) for f in named["hung"]], named["ended"]), ([(waits["held-batch"].pid, "held-batch")], []), named)
        self.assertEqual(named["hung"][0]["held"], [
            {"row": "newer", "job": "j-newer", "state": "held", "why": "it needs job format level 3 (resources.disk)"},
            {"row": "withheld", "job": "j-withheld", "state": "blocked", "why": "readiness 0d0d was withheld at the fetch stage"}])
        self.assertIsNone(waits["held-batch"].poll(), "a dry run names it and ends nothing")
        self.assertEqual(unhang(False)["ended"], [waits["held-batch"].pid])
        self.assertIsNotNone(waits["held-batch"].wait(timeout=10))
        self.assertIsNone(waits["at-work"].poll(), "a wait on a batch with a job that can still run is left alone")
        self.assertIn('"kind": "batch-wait"', (run.dir / "unhang.jsonl").read_text())


class BriefNamed(unittest.TestCase):
    def test_a_writer_retained_brief_is_named_by_its_absolute_path_for_a_run_in_a_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            held = root / ".git/itl-writer-v1/run-inputs" / ("ab" * 32)
            held.parent.mkdir(parents=True)
            held.write_text("# A made-up approved brief\n")
            (root / "briefs").mkdir()
            (root / "briefs/plain.md").write_text("# A made-up brief in the checkout\n")
            run = mock.Mock(root=root)
            with mock.patch.object(single_run.run_common, "workspaces", return_value={"elsewhere": root / "missing"}) as seen:
                self.assertEqual(single_run.brief_named(run, str(held), "elsewhere"), str(held.resolve()))
                seen.assert_not_called()
                with self.assertRaisesRegex(single_run.Problem, "is not in the workspace elsewhere"):
                    single_run.brief_named(run, str(root / "briefs/plain.md"), "elsewhere")

    def test_only_non_symlink_retained_run_inputs_are_exempt_under_git_and_jj(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "repo"
            outside = base / "outside.md"
            outside.write_text("# Outside file\n")
            inputs = root / ".git/itl-writer-v1/run-inputs"
            inputs.mkdir(parents=True)
            (root / ".git/config").write_text("[core]\n")
            (root / ".git/itl-writer-v1/events.sqlite").write_text("sqlite\n")
            (inputs / "not-a-sha256").write_text("bad\n")
            (inputs / ("cd" * 32)).symlink_to(outside)
            (root / ".jj/repo").mkdir(parents=True)
            (root / ".jj/repo/store").write_text("jj\n")
            (root / "briefs").mkdir()
            (root / "briefs/escape.md").symlink_to(root / ".git/config")
            run = mock.Mock(root=root)
            with mock.patch.object(single_run.run_common, "workspaces", return_value={"worker": base / "worker"}):
                for bad in (
                    root / ".git/config",
                    root / ".git/itl-writer-v1/events.sqlite",
                    inputs / "not-a-sha256",
                    inputs / ("cd" * 32),
                    root / ".jj/repo/store",
                    root / "briefs/escape.md",
                ):
                    with self.subTest(bad=bad), self.assertRaisesRegex(single_run.Problem, "repository metadata"):
                        single_run.brief_named(run, str(bad), "worker")
                # An ordinary file genuinely outside the checkout is still allowed.
                self.assertEqual(single_run.brief_named(run, str(outside), "worker"), str(outside.resolve()))

    # guards: esc-2fc6754b0209407a8d814bdc8f407851
    def test_recovery_names_only_the_gone_workspace_and_preserves_its_quoted_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            place = root / "a neighbour's workspace"
            known = {"lost": place}
            run = mock.Mock(root=root)

            def advice():
                with mock.patch.object(single_run.run_common, "workspaces", return_value=known), self.assertRaises(single_run.Problem) as error:
                    single_run.workspace_folder(run, "lost")
                return [shlex.split(cmd) for cmd in re.findall(r"`([^`]+)`", str(error.exception))]

            self.assertEqual(advice(), [
                ["git", "worktree", "unlock", str(place)],
                ["git", "worktree", "remove", str(place)],
                ["jj", "workspace", "forget", "lost"],
            ])
            place.touch()
            self.assertEqual(advice(), [])
            known["lost"] = None
            self.assertEqual(advice(), [])

    def test_workspace_folder_refuses_root_commit_and_cleans_up_invalid_new_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "repo"
            root.mkdir()
            run = mock.Mock(root=root)
            with self.assertRaisesRegex(single_run.Problem, "empty root commit"):
                single_run.workspace_folder(run, "early-setup-deadbeef", single_run.run_common.JJ_ROOT_COMMIT)

            calls = []

            def fake_jj(where, *args, snapshot=True):
                calls.append((where, args))
                if args[:2] == ("workspace", "add"):
                    Path(args[-1]).mkdir(parents=True, exist_ok=True)
                    return subprocess.CompletedProcess(args, 0, "", "")
                if args[:2] == ("workspace", "root"):
                    return subprocess.CompletedProcess(args, 0, f"{base / 'repo-early-setup-deadbeef'}\n", "")
                if args[:2] == ("workspace", "forget"):
                    return subprocess.CompletedProcess(args, 0, "", "")
                if args[:2] == ("log", "--no-graph"):
                    return subprocess.CompletedProcess(args, 0, single_run.run_common.JJ_ROOT_COMMIT + "\n", "")
                raise AssertionError(f"unexpected jj call {args}")

            with mock.patch.object(single_run.run_common, "workspaces", return_value={"default": root}), \
                    mock.patch.object(single_run.run_common, "jj", side_effect=fake_jj):
                with self.assertRaisesRegex(single_run.Problem, "empty root commit"):
                    single_run.workspace_folder(run, "early-setup-deadbeef", "a" * 40)
            self.assertFalse((base / "repo-early-setup-deadbeef").exists())
            self.assertTrue(any(args[:2] == ("workspace", "forget") for _, args in calls))

    def test_setup_wait_gate_and_summary_chatter_suppression(self):
        import argparse
        import io
        # 1. setup-agent-template.md explicitly tells the setup of a brief with no routing file to omit routingIndex.
        tpl = (TOOLS.parent / "loops/setup-agent-template.md").read_text()
        self.assertIn("Most briefs have none: simply omit `routingIndex` without logging a judgment call", tpl)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run = single_run.Run(root, "s-setup")
            run.update(session="sess-1", setup={"record": "r.md"}, folder=str(root), legs=[{"started": "2026-12-15T00:00:00Z"}])
            marker = root / "verification/.state/setup-waits/single-s-setup.json"
            marker.parent.mkdir(parents=True)
            marker.write_text(json.dumps({"batch": "b-tasks", "phase": "tasks", "leg": 1, "rows": {"c1": "job-1", "c2": "job-2"}}))

            running_status = {"jobs": [
                {"id": "job-1", "state": "running"},
                {"id": "job-2", "state": "queued"},
            ]}
            held_status = {"jobs": [
                {"id": "job-1", "state": "blocked", "why": "missing input"},
                {"id": "job-2", "state": "held", "why": "needs newer runner"},
            ]}
            settled_status = {"jobs": [
                {"id": "job-1", "state": "collected", "result": {"status": "passed"}},
                {"id": "job-2", "state": "collected", "result": {"status": "passed"}},
            ]}

            # 2. setup_wait_gate blocks a premature continue in _start unless --force is given.
            with mock.patch("factory.briefs.queue_keeping.queue", return_value=running_status):
                gate = single_run.setup_wait_gate(run)
                self.assertIsNotNone(gate)
                self.assertEqual(gate["left"], 2)
                args = argparse.Namespace(force=False, workspace=None, brief=None)
                with self.assertRaisesRegex(single_run.Problem, "still waits on 2 unsettled job\\(s\\) in batch b-tasks"):
                    single_run._start(run, args)
            for status in (held_status, settled_status):
                with mock.patch("factory.briefs.queue_keeping.queue", return_value=status):
                    self.assertIsNone(single_run.setup_wait_gate(run))

            # 3. summary_fingerprint ignores elapsed-time changes and cmd_wait suppresses elapsed-only chatter.
            s1 = {"name": "s-setup", "running": True, "elapsed": "10 min",
                  "cycle": {"cycle": 1, "began": "2026-12-15T00:00:00Z", "state": "running", "toolCalls": 5, "lastOutput": "1 min ago"},
                  "question": None, "commits": [], "spent": 1.2, "turnCosts": {"turns": 2, "unknownTurns": 0, "usd": 1.2, "sessions": {}},
                  "jobs": {"pending": 0, "running": 2, "finished": 0}, "messagesSet": 1, "messageSet": None}
            s2_clock_only = {**s1, "elapsed": "20 min", "cycle": {**s1["cycle"], "lastOutput": "11 min ago"}}
            s3_progress = {**s2_clock_only, "cycle": {**s2_clock_only["cycle"], "toolCalls": 6}}
            self.assertEqual(single_run.summary_fingerprint(s1), single_run.summary_fingerprint(s2_clock_only))
            self.assertNotEqual(single_run.summary_fingerprint(s1), single_run.summary_fingerprint(s3_progress))

            run.update(lastSummary={"time": 0, "fingerprint": single_run.summary_fingerprint(s1)})
            out_buf = io.StringIO()
            with mock.patch.object(single_run, "next_thing", return_value={"kind": "summary"}), \
                    mock.patch.object(single_run, "state", return_value=s2_clock_only), \
                    mock.patch.object(single_run, "keeps_queue", return_value=False), \
                    mock.patch("sys.stdout", out_buf):
                code = single_run.cmd_wait(run, interval=1, timeout=0)
            self.assertEqual(code, 3)
            self.assertIn('"kind": "nothing"', out_buf.getvalue())

            out_buf2 = io.StringIO()
            with mock.patch.object(single_run, "next_thing", return_value={"kind": "summary"}), \
                    mock.patch.object(single_run, "state", return_value=s3_progress), \
                    mock.patch.object(single_run, "keeps_queue", return_value=False), \
                    mock.patch("sys.stdout", out_buf2):
                code2 = single_run.cmd_wait(run, interval=1, timeout=0)
            self.assertEqual(code2, 0)
            self.assertIn("6 tool calls", out_buf2.getvalue())

    # guards: esc-32a9bcd5969d46519d8e8411ee6a08fb
    def test_a_setup_agent_on_any_client_marks_the_batch_it_waits_for(self):
        """VF-151: the first setups on Antigravity waited for their jobs and left no mark, since the commands of a Codex or
        Antigravity agent don't get the loop's variables. The watcher then waited for the whole queue, or for nothing."""
        import setup
        row = {"current": "job-1", "history": []}
        out = {"idle": False, "jobs": [{"id": "job-1", "state": "running"}, {"id": "another-brief", "state": "running"}]}
        settled = {**out, "jobs": [{"id": "job-1", "state": "collected", "result": {"status": "passed"}}, out["jobs"][1]]}
        with tempfile.TemporaryDirectory() as tmp, mock.patch("signal.signal"), \
                mock.patch.object(single_run.subprocess, "Popen") as launch, \
                mock.patch.object(setup.batch, "read_map", return_value={"batch": "made-up", "title": "made-up", "rows": {"case": row}}), \
                mock.patch.object(setup, "queue_view", return_value=out), mock.patch.object(setup, "ROOT", Path(tmp) / "workspace"), \
                mock.patch.dict(os.environ, XDG_CACHE_HOME=tmp), mock.patch.object(single_run, "keeps_queue", return_value=False), \
                mock.patch.object(single_run, "reconcile_capacity"), mock.patch.object(single_run.time, "sleep"):
            state = setup.ROOT / "verification/.state"

            def a_leg(name, client, **fields):
                def agent(command, *, cwd, env, stdin):
                    with mock.patch.dict(os.environ, env, clear=True):
                        given = env if client == "claude" else single_run.agent_client.child_env()[0]
                    self.assertEqual("FEATURE_LOOP_RECORD_AS" in given, client == "claude")
                    with mock.patch.dict(os.environ, given, clear=True):
                        self.assertEqual(setup.setup_wait({"batch": "made-up"}, "request.json", "tasks", 0)[0], 3)
                    return mock.Mock(**{"wait.return_value": 0})
                launch.side_effect = agent
                run = single_run.Run(Path(tmp), name)
                run.update(folder=str(setup.ROOT), session="test", client=client, model="model", effort="medium", memory="none",
                           verdictWait=1, legs=[*(run.read().get("legs") or []), {}], **fields)
                self.assertEqual(single_run._locked_loop(run), 0)
                return run

            for client in ("claude", "codex", "agy"):
                with self.subTest(client):
                    for leg in (1, 2):
                        run = a_leg(f"s-{client}", client, setup={"record": "r.md"}, memberGeneration=3)
                        with mock.patch.object(single_run.queue_keeping, "queue", return_value=out):
                            self.assertEqual((single_run.setup_wait_gate(run)["left"], single_run.setup_wait_gate(run)["leg"]), (1, leg))
                            with self.assertRaisesRegex(single_run.Problem, "still waits on 1 unsettled job"):
                                single_run._start(run, mock.Mock(force=False))
                            # Somebody else's wait in this workspace, with the loop gone, doesn't take the mark over.
                            with mock.patch.dict(row, current="another-setup"):
                                setup.setup_wait({"batch": "made-up"}, "request.json", "tasks", 0)
                            self.assertEqual(single_run.setup_wait_gate(run)["jobs"][0]["job"], "job-1")
                        # It returns once its own batch has settled, with another brief's job still out.
                        with mock.patch.object(single_run.queue_keeping, "queue", side_effect=[out, settled]) as looked, \
                                contextlib.redirect_stdout(io.StringIO()) as said:
                            self.assertEqual(single_run.cmd_jobs(run, 3600), 0)
                        self.assertEqual((looked.call_count, json.loads(said.getvalue())["left"]), (2, 0))

            shutil.rmtree(state / "setup-waits")  # the domain agent works in the same workspace afterwards
            a_leg("domain", "agy", queue={"phase": "domain"})
            self.assertFalse((state / "setup-waits").exists())

    def test_setup_wait_gate_does_not_wait_on_a_job_nothing_will_settle(self):
        """A row whose job the queue cannot find, or that waits for an answer the user owes, never settles by itself:
        the gate that counted it waited for ever, and the setup agent was never continued to withhold the case."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run = single_run.Run(root, "s-setup")
            run.update(session="sess-1", setup={"record": "r.md"}, folder=str(root), legs=[{"started": "2026-12-15T00:00:00Z"}])
            marker = root / "verification/.state/setup-waits/single-s-setup.json"
            marker.parent.mkdir(parents=True)
            marker.write_text(json.dumps({"batch": "b-tasks", "phase": "tasks", "leg": 1, "rows": {"c1": "job-1", "c2": "job-gone", "c3": "job-3"}}))
            stuck = {"jobs": [{"id": "job-1", "state": "collected", "result": {"status": "passed"}},
                              {"id": "job-3", "state": "waiting", "why": "its readiness waits for a source"}],
                     "readiness": [{"unanswered": True, "wantedBy": ["job-3"]}]}
            with mock.patch("factory.briefs.queue_keeping.queue", return_value=stuck):
                self.assertIsNone(single_run.setup_wait_gate(run))
            # A job that can still run holds the gate as before.
            moving = {**stuck, "readiness": []}
            with mock.patch("factory.briefs.queue_keeping.queue", return_value=moving):
                self.assertEqual(single_run.setup_wait_gate(run)["left"], 2)


if __name__ == "__main__":
    unittest.main()
