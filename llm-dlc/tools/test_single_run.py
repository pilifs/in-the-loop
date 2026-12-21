#!/usr/bin/env python3
"""Tests for a single agent's run: single_run.py, the watcher's tools, and feature-loop.sh's `single-agent` loop,
run for real in a made-up jj repository with a stand-in `claude` on PATH that records how it was called and plays
a session: it commits, does nothing, forks, or waits to be told to go on.
Run: python3 llm-dlc/tools/test_single_run.py
No model is called and nothing touches this repository or ~/.claude: the loop's scripts are copied into a
temporary directory, and CLAUDE_CONFIG_DIR points beside it."""
from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import conductor
import decisions
import loop_stats
import single_run

TOOLS = Path(__file__).resolve().parent
sys.path.append(str(TOOLS.parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

PARENT = "0f0f0f0f-1111-4222-8333-444455556666"
PROMPT = "Make the made-up thing work, and say when it does."
CONTINUE = "Go on with the made-up thing."
# The four rules for each case that a brief author is given (VF-075), each by the words that carry it. Both texts of
# the generation template hold all four: a later cycle starts after a compaction, with the continue message alone.
CASE_RULES = {
    "a second observation that changes one input": ("`Variation`", "exactly one input", "each revision", "the reversal"),
    "the order, wherever the behaviour defines one": ("produces an order", '"either order"', "as sets"),
    "the cheapest observation that shows the change": ("cheapest observation", "public call", "database",
                                                       "child process", "technical notes"),
    "a prediction for each defect that remains": ("`Remaining defect`", "still looks wrong", "newly wrong where the parent was right",
                                                  "observation of its own"),
}


def missing_case_rules(text: str) -> dict[str, list[str]]:
    """The case rules a text handed to a brief author does not carry, each with the words of it that are missing."""
    flat = " ".join(text.split())
    lacking = {rule: [words for words in carried if words not in flat] for rule, carried in CASE_RULES.items()}
    return {rule: words for rule, words in lacking.items() if words}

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
if "--fork-session" in args:
    call["parentVisible"] = (projects / (value("--resume") + ".jsonl")).is_file()
if work:
    call["work"] = True
    if mode == "wait":
        until = time.time() + 30
        while time.time() < until and not Path(os.environ["STANDIN_GO"]).exists():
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
        for key, value in (("uncommitted", []), ("waiting_behind", ["other"]), ("staged_round", None), ("queue_counts", {})):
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
        run.update(brief="north.md", queue={})
        bounded = single_run.assessment(run, {"cycle": 1})
        self.assertEqual(bounded["stoppingPoint"], {"from": "llm-dlc/loops/north-results.md", "text": "Reached"})
        self.assertNotIn("flags", bounded)
        self.assertIn("when the stopping point is reached", bounded["hint"])

    def test_open_messages_keep_ownership_and_ask_for_the_next_direction(self):
        import round_handoff
        queue = dict(phase="domain", kind="product", settings={"proofMode": "single-parent"})
        args = single_run.build_parser().parse_args(["start", "north", "--prompt", "Work."])
        entry = dict(name="north", rounds={"one": {}}, awaiting=dict(round="one", settled=dict(
            byOutcome={}, summary="summary", results="results", sealSha256="a"*64)))
        for ending in ("open", "bounded"):
            queue["settings"]["ending"] = ending
            opened = single_run.open_domain(queue)
            guidance = single_run.proof_guidance(queue)
            self.assertIn("your own session", guidance)
            self.assertIn("first blocker", guidance)
            _, given = single_run.start_texts(None, args, {}, True, open_ended=opened)
            message = given or single_run.DEFAULT_CONTINUE
            resume = round_handoff.resume_text(None, Path("."), entry, message, open_ended=opened)
            for text in (guidance, message, resume):
                self.assertEqual("next direction" in text, opened)
            self.assertEqual("If the outcome is reached" in message, not opened)
            self.assertEqual("stopping point" in guidance, not opened)
            self.assertEqual("stopping point" in resume, not opened)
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
                with mock.patch.dict(os.environ, ITL_EVENT_CLI="/parent", ITL_EVENT_LEGS=setting,
                                     ITL_EVENT_LEG="previous", ITL_EVENT_INPUT="old", ITL_EVENT_INVOCATION="old",
                                     ITL_EVENT_ATTEMPTS="1", ITL_EVENT_ATTEMPT_ROSTER="/stale"):
                    self.assertEqual(single_run._locked_loop(run, selected), 0)
                env = launch.call_args.kwargs["env"]
                self.assertFalse(any(k.startswith("ITL_EVENT_") for k in env))
                self.assertEqual((env.get("FEATURE_LOOP_EVENT_CLI"), env.get("FEATURE_LOOP_EVENT_BINDING")),
                                 selected or (None, None))
                self.assertNotIn("FEATURE_LOOP_EVENT_ATTEMPTS", env)
                self.assertNotIn("FEATURE_LOOP_EVENT_ROSTER", env)
            self.assertEqual(launch.call_count, 3)
            with mock.patch.dict(os.environ, ITL_EVENT_LEGS="/chosen", ITL_EVENT_ATTEMPTS="1",
                                 ITL_EVENT_ATTEMPT_ROSTER="/private", ITL_EVENT_INVOCATION=""):
                self.assertEqual(single_run._locked_loop(run, ("/chosen", "new")), 0)
            env = launch.call_args.kwargs["env"]
            self.assertEqual(env["FEATURE_LOOP_EVENT_ATTEMPTS"], "1")
            self.assertEqual(env["FEATURE_LOOP_EVENT_ROSTER"], "/private")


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
            single_run.prepare_leg_files(run, False, "prompt", "continue", {})
            archived, = run.dir.glob("commands.1.*.unconfirmed")
            self.assertEqual(archived.read_text(), "=0\n")
            run.update(loop=dict(started="two", pid=os.getpid()), legs=[{}, {}], stopAsked=None)
            with self.assertRaisesRegex(single_run.Problem, "leg changed"):
                single_run.queue_command(run, first, "stop", stop={"now": False})
            self.assertIsNone(run.read()["stopAsked"])
            self.assertFalse((run.dir / "commands").exists())

    def test_stop_accepts_new_metadata_only_for_the_same_controller(self):
        import writer_runs
        import writer_workspace
        with tempfile.TemporaryDirectory() as tmp:
            run = single_run.Run(Path(tmp), "fixture")
            run.update(loop=dict(started="one", pid=os.getpid()), legs=[{}])

            def reconcile(_authority, target, *, expected_launch):
                self.assertIsNone(expected_launch)
                target.update(loop=dict(started="one", pid=os.getpid(), reconciled=True))
                return "started"

            with mock.patch.object(writer_workspace, "configured", return_value="authority"), \
                    mock.patch.object(writer_runs, "stop", side_effect=reconcile), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(single_run.cmd_stop(run, False), 0)
            self.assertEqual((run.dir / "commands").read_text(), "stop\n")
            self.assertEqual(run.read()["stopAsked"]["leg"], 1)

    def test_writer_reconciliation_must_not_redirect_a_stop_to_a_successor(self):
        import writer_runs
        import writer_workspace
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


@cost("tool")
class SingleRunTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.root = self.tmp / "checkout"
        tools = self.root / "llm-dlc/tools"
        tools.mkdir(parents=True)
        for name in ("feature-loop.sh", "loop-common.sh", "conductor.py", "agent_client.py", "unstale.py", "session_costs.py"):
            shutil.copy(TOOLS / name, tools / name)
        # These loops wait on the agent alone. A missing pipeline would
        # correctly raise a watcher alert before the first agent question.
        (self.root / "jobs").mkdir()
        (self.root / "jobs/pipeline.py").write_text(
            "import json, sys\n"
            "assert sys.argv[1:] == ['view']\n"
            "print(json.dumps({'schema': 'itl-job-lifecycle/v1', 'idle': True, 'jobs': [], "
            "'runner': {'atWork': False}, 'readiness': []}))\n")
        (self.root / ".gitignore").write_text("llm-dlc/loop-summaries/\n")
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
        """A command of single_run.py on the made-up checkout: (exit status, what it printed, what it said was wrong)."""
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
        self.assertEqual((ended["event"]["status"], ended["state"]["running"]), (0, False))
        self.assertEqual(len(ended["state"]["commits"]), 2)
        self.assertEqual(self.prompts()[:4], [PROMPT, "/compact", CONTINUE, "/compact"])
        self.assertTrue(self.prompts()[4].startswith("The feature loop is ending after 2 cycle(s)"))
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
        import brief_queue as queue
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
                   CODEX_HOME=str(self.tmp / "codex-home"), AGENT_CLIENT_CODEX=str(TOOLS / "codex_standin.py"),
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

    @cost("tool")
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

    @cost("tool")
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
        self.assertIn("ends after its cycle under way", self.tool("stop", "thing")[1])
        self.go.write_text("go\n")
        ended = self.wait(kind="ended")  # with no question: the stop was applied before one was asked
        self.assertEqual((ended["event"]["status"], len(ended["state"]["commits"])), (0, 1))
        self.assertEqual([e["type"] for e in conductor.read_events(self.run_dir())], ["cycle-start", "ended"])
        # The loop took the command and its file is gone, and the status is a run's that ended by itself: that a
        # stop was asked of this leg is in the run's own state, for whoever reads how it ended.
        self.assertFalse(any((self.run_dir() / name).exists() for name in ("commands", "commands.taken")))
        applied, = self.run_dir().glob("commands.1.*.applied-0")
        self.assertEqual(applied.read_text(), "stop\n")
        asked = json.loads((self.run_dir() / "watch.json").read_text())["stopAsked"]
        self.assertEqual((asked["now"], asked["leg"], bool(asked["at"])), (False, 1, True))
        status, _, err = self.tool("start", "thing", "--fork", PARENT, ok=False)
        self.assertEqual(status, 1)
        self.assertIn("has its session", err)
        again = self.start(modes="commit")
        self.assertEqual((again["session"], again["firstCycleTakes"], again["newSession"]), (started["session"], "the continue message", False))
        self.assertIsNone(json.loads((self.run_dir() / "watch.json").read_text())["stopAsked"], "asked of the leg before, not of this one")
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
    def test_a_fork_starts_the_run_from_a_copy_of_another_session_which_is_left_as_it_was(self):
        started = self.start("--prompt", PROMPT, "--fork", PARENT)
        self.assertEqual(started["forkOf"], PARENT)
        self.wait()
        self.tool("answer", "thing", "stop", "--reason", "Done.")
        self.wait(kind="ended")
        fork, first = self.calls()[:2]
        self.assertTrue(fork["parentVisible"])
        self.assertEqual(fork["args"][fork["args"].index("--resume") + 1], PARENT)
        self.assertEqual(fork["args"][fork["args"].index("--session-id") + 1], started["session"])
        self.assertEqual(fork["args"][fork["args"].index("--tools") + 1], "")
        self.assertTrue(fork["args"][fork["args"].index("-p") + 1].startswith(loop_stats.FORK_SINGLE))
        self.assertEqual((first["args"][first["args"].index("-p") + 1], first["args"][first["args"].index("--resume") + 1]),
                         (PROMPT, started["session"]))
        project = self.config / "projects" / str(self.root).replace("/", "-").replace(".", "-")
        self.assertFalse((project / f"{PARENT}.jsonl").exists(), "the parent's copy is removed after the one turn")
        self.assertIn(f"was forked from session {PARENT}", self.record())

    @cost("tool")
    def test_a_fork_asked_to_compact_first_compacts_its_copy_before_the_first_text_and_a_later_leg_does_neither_again(self):
        # The user, 2026-12-06: a family's proving session starts as a fork of the session its cases come from,
        # compacted before its first case. Until then --compact-first was refused for a fork.
        parent = self.config / "projects/-somewhere-else" / f"{PARENT}.jsonl"
        parent.write_text(json.dumps(a_call(input_tokens=12, cache_read_input_tokens=580_000, output_tokens=1_679)) + "\n")
        before = (parent.read_bytes(), parent.stat().st_mtime_ns, parent.stat().st_ino)
        started = self.start("--prompt", PROMPT, "--continue", CONTINUE, "--fork", PARENT, "--compact-first", "--cycles", 1)
        session = started["session"]
        self.assertEqual((started["forkOf"], started["newSession"]), (PARENT, True))
        self.assertIn(f"the fork's copy of session {PARENT} is compacted straight after the fork, before the run's first text", started["compactFirst"])
        self.assertIn(f"session {PARENT} itself is not touched", started["compactFirst"])
        self.assertEqual(self.wait(kind="ended")["event"]["status"], 0)
        # In this order and with nothing between: the fork, the compaction of the copy, the run's first text.
        fork, compact, first = [c["args"] for c in self.calls()[:3]]
        self.assertEqual(("--fork-session" in fork, fork[fork.index("--resume") + 1], fork[fork.index("--session-id") + 1]), (True, PARENT, session))
        self.assertEqual((compact[compact.index("-p") + 1], compact[compact.index("--resume") + 1], "--fork-session" in compact),
                         ("/compact", session, False), "the copy is compacted, by its own id, and never the session it was made from")
        self.assertEqual((first[first.index("-p") + 1], first[first.index("--resume") + 1]), (PROMPT, session))
        self.assertEqual(self.prompts()[1:4], ["/compact", PROMPT, "/compact"])
        self.assertEqual(sum("--fork-session" in c["args"] for c in self.calls()), 1)
        self.assertEqual([c["args"][c["args"].index("--resume") + 1] for c in self.calls()[1:]], [session] * (len(self.calls()) - 1))
        # The session forked is as it was, byte for byte and never written, and no copy of it is left where the fork runs.
        self.assertEqual((parent.read_bytes(), parent.stat().st_mtime_ns, parent.stat().st_ino), before)
        project = single_run.run_common.transcript(self.root, session).parent
        self.assertEqual(sorted(p.name for p in project.iterdir()), [f"{session}.jsonl"])
        # The record and the event say it in a fork's own words, so that a reader tells it from a handover's compaction.
        told = [e for e in conductor.read_events(self.run_dir()) if e.get("type") == "compaction"]
        self.assertEqual([(e["when"], e["of"], e["forkOf"], e["session"], e["ok"], e.get("needsVerdict")) for e in told],
                         [("before-first-cycle", "fork", PARENT, session, "yes", None)])
        text = self.record()
        self.assertIn(f"Session {session} was forked from session {PARENT}.", text)
        self.assertRegex(text, rf"- before cycle 1, \S+ \S+: the copy of session {PARENT} that this session began as was compacted before "
                               rf"the run's first text; session {PARENT} itself was not touched")
        self.assertNotIn("near its compaction point", text.split("## Commits")[1])
        run = json.loads((self.run_dir() / "watch.json").read_text())
        self.assertEqual((run["fork"], run["compactFirst"], run["forkCompact"], run["legs"][0]["compactFirst"]), (PARENT, True, True, True))
        self.assertEqual(run["forkOwes"], {"compaction": False, "firstText": False}, "compacted, and its first text answered: nothing is owed")
        # A later leg of the run continues the fork: it is not forked again, and its first text follows no compaction.
        self.log.unlink()
        again = self.start("--cycles", 1)
        self.assertEqual((again["session"], again["forkOf"], "compactFirst" in again), (session, None, False))
        self.assertEqual(self.wait(kind="ended")["event"]["status"], 0)
        self.assertEqual(self.prompts()[:2], [CONTINUE, "/compact"])
        self.assertEqual([("--fork-session" in c["args"], c["args"][c["args"].index("--resume") + 1]) for c in self.calls()],
                         [(False, session)] * len(self.calls()))
        self.assertEqual((parent.read_bytes(), parent.stat().st_mtime_ns, parent.stat().st_ino), before)

    @cost("tool")
    def test_a_codex_run_forks_its_parents_thread_compacts_the_copy_then_takes_its_first_text_and_the_parent_is_as_it_was(self):
        # The parent: a Codex run of this checkout, which leaves the binding of its session to its thread here.
        codex = self.codex(CODEX_STANDIN_MODES="commit", CODEX_HOME=str(self.tmp / "codex-home"))
        parent = self.start("--prompt", "The parent's own work.", "--client", "codex", "--cycles", 1, name="parent", **codex)["session"]
        self.assertEqual(self.wait("parent", kind="ended")["event"]["status"], 0)
        binding = self.root / "llm-dlc/loop-summaries/agent-sessions" / f"{parent}.json"
        thread = json.loads(binding.read_text())["thread"]
        theirs = [binding, self.tmp / "codex" / f"thread-{thread}",
                  self.tmp / "codex-home/sessions/2026/01/01" / f"rollout-2026-01-01T00-00-00-{thread}.jsonl"]
        before = [(p.read_bytes(), p.stat().st_mtime_ns, p.stat().st_ino) for p in theirs]
        compacted = (self.tmp / "codex" / "compacted").read_text().split()
        since = len(self.codex_logged())
        # The fork: a run in a workspace of its own, as a family's proving session is, whose parent is bound elsewhere.
        self.assertEqual(single_run.fork_source(self.root, "codex", parent), self.root)
        started = self.start("--prompt", PROMPT, "--continue", CONTINUE, "--client", "codex", "--fork", parent, "--compact-first",
                             "--workspace", "apart", "--cycles", 1, name="forked", **codex)
        folder = self.tmp / "checkout-apart"
        session = started["session"]
        self.assertEqual((started["forkOf"], started["forkFolder"], started["folder"]), (parent, str(self.root), str(folder)))
        self.assertIn("its thread and its binding are only read", started["compactFirst"])
        self.assertEqual(self.wait("forked", kind="ended")["event"]["status"], 0)
        mine = json.loads((folder / "llm-dlc/loop-summaries/agent-sessions" / f"{session}.json").read_text())
        self.assertNotEqual(mine["thread"], thread)
        self.assertEqual((mine["forkOf"]["session"], mine["forkOf"]["thread"], mine["forkOf"]["folder"]), (parent, thread, str(self.root)))
        # In this order and with nothing between: the fork of the parent's thread, the compaction of the copy, and
        # the run's first text, which goes to the copy.
        order = self.codex_order(since)
        self.assertEqual(order[:3], [("thread/fork", thread), ("thread/compact/start", mine["thread"]), ("exec", mine["thread"], PROMPT)])
        # The copy was asked for with the run's model and effort and what every turn is given, not left to the machine's
        # defaults: its compaction runs before any turn could say so.
        (asked,) = [entry for entry in self.codex_logged()[since:] if entry.get("method") == "thread/fork"]
        self.assertEqual((asked["model"], asked["config"]["model_reasoning_effort"], asked["config"]["project_doc_fallback_filenames"]),
                         ("gpt-6.3-astra", "high", ["CLAUDE.md"]))
        self.assertEqual([step[0] for step in order].count("thread/fork"), 1)
        self.assertNotIn(thread, [step[1] for step in order[1:]], "nothing after the fork names the parent's thread")
        self.assertEqual((self.tmp / "codex" / "compacted").read_text().split()[:len(compacted) + 1], [*compacted, mine["thread"]])
        # The parent's binding, its thread and its thread's log are as they were, byte for byte, and were not written.
        self.assertEqual([(p.read_bytes(), p.stat().st_mtime_ns, p.stat().st_ino) for p in theirs], before)
        self.assertEqual(self.calls(), [], "and Claude Code ran no turn")
        told = [e for e in conductor.read_events(self.run_dir("forked")) if e.get("type") == "compaction"]
        self.assertEqual([(e["when"], e["of"], e["forkOf"], e["session"], e["ok"]) for e in told], [("before-first-cycle", "fork", parent, session, "yes")])
        text = self.record("forked", folder=folder)
        self.assertIn(f"Session {session} was forked from session {parent}.", text)
        self.assertEqual(loop_stats.record_session(text), mine["thread"], "the record names the copy's thread, under which its trace is")
        self.assertRegex(text, rf"- before cycle 1, \S+ \S+: the copy of session {parent} that this session began as was compacted before "
                               rf"the run's first text; session {parent} itself was not touched")
        run = json.loads((self.run_dir("forked") / "watch.json").read_text())
        self.assertEqual((run["fork"], run["forkFolder"], run["compactFirst"], run["forkCompact"]), (parent, str(self.root), True, True))
        # A later leg of the run resumes the copy: no fork, and no compaction before its text.
        since = len(self.codex_logged())
        again = self.start("--cycles", 1, name="forked", **codex)
        self.assertEqual((again["session"], "compactFirst" in again), (session, False))
        self.assertEqual(self.wait("forked", kind="ended")["event"]["status"], 0)
        order = self.codex_order(since)
        self.assertEqual(order[0], ("exec", mine["thread"], CONTINUE))
        self.assertNotIn("thread/fork", [step[0] for step in order])
        self.assertEqual([(p.read_bytes(), p.stat().st_mtime_ns, p.stat().st_ino) for p in theirs], before)

    @cost("tool")
    def test_a_fork_that_failed_is_made_by_the_next_leg_and_its_copy_is_compacted_then_as_asked_at_the_start(self):
        # --compact-first is a leg's own for a session that is continued. For a fork it belongs to the fork: a leg that
        # ended before the copy was made leaves the next leg to make it, and the copy is compacted before any text.
        codex = self.codex(CODEX_STANDIN_MODES="commit")
        parent = self.start("--prompt", "The parent's own work.", "--client", "codex", "--cycles", 1, name="parent", **codex)["session"]
        self.assertEqual(self.wait("parent", kind="ended")["event"]["status"], 0)
        thread = json.loads((self.root / "llm-dlc/loop-summaries/agent-sessions" / f"{parent}.json").read_text())["thread"]
        since = len(self.codex_logged())
        started = self.start("--prompt", PROMPT, "--continue", CONTINUE, "--client", "codex", "--fork", parent, "--compact-first",
                             "--cycles", 1, name="forked", **{**codex, "CODEX_STANDIN_FORK": "fail"})
        ended = self.wait("forked", kind="ended")
        self.assertEqual(ended["event"]["status"], 1)
        self.assertRegex(self.record("forked"), rf"Stopped \S+ \S+: the fork of session {parent} failed\.")
        self.assertEqual(self.codex_order(since), [("thread/fork", thread)], "no text was sent to anything")
        self.assertFalse(single_run.has_session(self.root, "codex", started["session"]))
        since = len(self.codex_logged())
        # Neither --compact-first nor a text this time, as a queue restarts a run: the copy is still owed the run's
        # first text, which says which checkout is its own, and does not begin on the continue message.
        again = self.start("--cycles", 1, name="forked", **codex)
        self.assertEqual(again["firstCycleTakes"], "the prompt")
        self.assertIn(f"the fork's copy of session {parent} is compacted straight after the fork", again["compactFirst"])
        self.assertEqual(self.wait("forked", kind="ended")["event"]["status"], 0)
        copy = json.loads((self.root / "llm-dlc/loop-summaries/agent-sessions" / f"{started['session']}.json").read_text())["thread"]
        self.assertEqual(self.codex_order(since)[:3], [("thread/fork", thread), ("thread/compact/start", copy), ("exec", copy, PROMPT)])
        run = json.loads((self.run_dir("forked") / "watch.json").read_text())
        self.assertEqual([leg.get("compactFirst") for leg in run["legs"]], [True, True])

    def owes(self, name="thing"):
        return json.loads((self.run_dir(name) / "watch.json").read_text()).get("forkOwes")

    def codex_session(self, session="0e0e0e0e-1111-4222-8333-444455556666", thread="0a0a0a0a-1111-4222-8333-444455556666"):
        """A Codex session of this checkout, bound to a thread of the stand-in's, with no run made for it: what a fork
        starts from. Returns the session and the thread."""
        sessions = self.root / "llm-dlc/loop-summaries/agent-sessions"
        sessions.mkdir(parents=True, exist_ok=True)
        (sessions / f"{session}.json").write_text(json.dumps({"client": "codex", "thread": thread, "session": session}))
        (self.tmp / "codex").mkdir(exist_ok=True)
        (self.tmp / "codex" / f"thread-{thread}").write_text("1")
        return session, thread

    @cost("tool")
    def test_a_login_lost_at_the_copys_compaction_leaves_the_next_leg_to_compact_the_copy_and_give_it_the_first_text(self):
        # Reviewed 2026-12-06: what a fork's copy was still owed was read off whether the session existed. The copy
        # exists from the fork on, so a leg that ended at its compaction was followed by one that sent the copy the
        # continue message, uncompacted, and the run's first text, which says which checkout is the copy's, never came.
        started = self.start("--prompt", PROMPT, "--continue", CONTINUE, "--fork", PARENT, "--compact-first", "--cycles", 1,
                             STANDIN_COMPACT="signed-out-once", ITL_NOTIFY="off")
        session = started["session"]
        self.assertEqual(self.wait(kind="ended")["event"]["status"], single_run.SIGN_IN_STATUS)
        self.assertEqual(self.prompts()[1:], ["/compact"], "the fork, and the compaction that found the login gone: no text")
        self.assertTrue(single_run.has_session(self.root, "claude", session), "the copy stands")
        self.assertEqual(self.owes(), {"compaction": True, "firstText": True})
        # Signed in again, the run is started as its record says to: with no text and no flag.
        self.log.unlink()
        again = self.start("--cycles", 1)
        self.assertEqual((again["session"], again["firstCycleTakes"]), (session, "the prompt"))
        self.assertIn(f"the copy of session {PARENT} that an earlier leg made is compacted before the run's first text", again["compactFirst"])
        self.assertEqual(self.wait(kind="ended")["event"]["status"], 0)
        self.assertEqual(self.prompts()[:3], ["/compact", PROMPT, "/compact"], "the copy is compacted, then given the first text")
        self.assertNotIn(CONTINUE, self.prompts())
        self.assertEqual([("--fork-session" in c["args"], c["args"][c["args"].index("--resume") + 1]) for c in self.calls()],
                         [(False, session)] * len(self.calls()), "the copy is not made again")
        told = [e for e in conductor.read_events(self.run_dir()) if e.get("type") in ("compaction", "first-text")]
        self.assertEqual([(e["type"], e.get("of"), e["forkOf"], e["session"], e.get("ok")) for e in told],
                         [("compaction", "fork", PARENT, session, "yes"), ("first-text", None, PARENT, session, None)])
        self.assertRegex(self.record(), rf"- before cycle 1, \S+ \S+: the copy of session {PARENT} that this session began as was compacted "
                                        rf"before the run's first text")
        self.assertEqual(self.owes(), {"compaction": False, "firstText": False})
        # With its first cycle answered the run goes on as any run does: the continue message, and no compaction first.
        self.log.unlink()
        later = self.start("--cycles", 1)
        self.assertEqual((later["firstCycleTakes"], "compactFirst" in later), ("the continue message", False))
        self.assertEqual(self.wait(kind="ended")["event"]["status"], 0)
        self.assertEqual(self.prompts()[:2], [CONTINUE, "/compact"])
        self.assertEqual([e for e in conductor.read_events(self.run_dir()) if e.get("type") in ("compaction", "first-text")], [])

    @cost("tool")
    def test_a_codex_login_lost_at_the_copys_compaction_leaves_the_next_leg_to_compact_the_copy_and_give_it_the_first_text(self):
        parent, thread = self.codex_session()
        codex = self.codex(CODEX_STANDIN_MODES="commit")
        started = self.start("--prompt", PROMPT, "--continue", CONTINUE, "--client", "codex", "--fork", parent, "--compact-first",
                             "--cycles", 1, name="forked", ITL_NOTIFY="off", **{**codex, "CODEX_STANDIN_COMPACT": "signed-out-once"})
        self.assertEqual(self.wait("forked", kind="ended")["event"]["status"], single_run.SIGN_IN_STATUS)
        copy = json.loads((self.root / "llm-dlc/loop-summaries/agent-sessions" / f"{started['session']}.json").read_text())["thread"]
        self.assertEqual(self.codex_order(), [("thread/fork", thread), ("thread/compact/start", copy)], "the copy is made and bound; no text")
        self.assertEqual(self.owes("forked"), {"compaction": True, "firstText": True})
        since = len(self.codex_logged())
        again = self.start("--cycles", 1, name="forked", **codex)
        self.assertEqual(again["firstCycleTakes"], "the prompt")
        self.assertIn("that an earlier leg made is compacted before the run's first text", again["compactFirst"])
        self.assertEqual(self.wait("forked", kind="ended")["event"]["status"], 0)
        # The copy stands, so it is not forked again: it is compacted by the loop's own compaction, and then given the
        # run's first text, never the continue message first.
        self.assertEqual(self.codex_order(since)[:3], [("thread/resume", copy), ("thread/compact/start", copy), ("exec", copy, PROMPT)])
        self.assertNotIn(("exec", copy, CONTINUE), self.codex_order())
        self.assertEqual(self.owes("forked"), {"compaction": False, "firstText": False})
        self.assertEqual([leg["first"] for leg in json.loads((self.run_dir("forked") / "watch.json").read_text())["legs"]], ["the prompt"] * 2)

    @cost("tool")
    def test_a_run_interrupted_during_its_forks_compaction_ends_as_interrupted_and_the_next_leg_does_what_is_left(self):
        parent, thread = self.codex_session()
        codex = self.codex(CODEX_STANDIN_MODES="commit")
        started = self.start("--prompt", PROMPT, "--continue", CONTINUE, "--client", "codex", "--fork", parent, "--compact-first",
                             "--cycles", 1, name="forked", **{**codex, "CODEX_STANDIN_COMPACT": "hang"})
        until = time.time() + 40
        while time.time() < until and not (self.tmp / "codex" / "hanging").exists():
            time.sleep(0.05)
        self.assertTrue((self.tmp / "codex" / "hanging").exists(), "the copy's compaction is under way")
        self.tool("stop", "forked", "--now")
        # Before 2026-12-06 the loop's trap named a cycle that had no number yet: `cycle: unbound variable`, status 1,
        # and a record with no last line.
        self.assertEqual(self.wait("forked", kind="ended")["event"]["status"], 130)
        self.assertNotIn("unbound variable", (self.run_dir("forked") / "loop.log").read_text())
        self.assertRegex(self.record("forked").strip().splitlines()[-1], r"^Interrupted \S+ \S+ before cycle 1\.$")
        copy = json.loads((self.root / "llm-dlc/loop-summaries/agent-sessions" / f"{started['session']}.json").read_text())["thread"]
        self.assertEqual(self.owes("forked"), {"compaction": True, "firstText": True})
        since = len(self.codex_logged())
        again = self.start("--cycles", 1, name="forked", **codex)
        self.assertEqual(again["firstCycleTakes"], "the prompt")
        self.assertEqual(self.wait("forked", kind="ended")["event"]["status"], 0)
        self.assertEqual(self.codex_order(since)[:3], [("thread/resume", copy), ("thread/compact/start", copy), ("exec", copy, PROMPT)])
        self.assertEqual(self.owes("forked"), {"compaction": False, "firstText": False})

    @cost("tool")
    def test_a_fork_is_made_on_the_parents_own_client_and_a_codex_fork_needs_the_parents_binding_in_a_workspace(self):
        codex, other = "0c0c0c0c-1111-4222-8333-444455556666", "0d0d0d0d-1111-4222-8333-444455556666"
        # A Codex session of another workspace of this repository: its binding is found there, and nowhere for another id.
        self.jj("workspace", "add", "--name", "beside", str(self.tmp / "checkout-beside"))
        sessions = self.tmp / "checkout-beside/llm-dlc/loop-summaries/agent-sessions"
        sessions.mkdir(parents=True)
        (sessions / f"{codex}.json").write_text(json.dumps({"client": "codex", "thread": "a-made-up-thread", "session": codex}))
        self.assertEqual(single_run.fork_source(self.root, "codex", codex), self.tmp / "checkout-beside")
        self.assertIsNone(single_run.fork_source(self.root, "codex", other))
        self.assertIsNone(single_run.fork_source(self.root, "claude", codex), "found for the other client alone: no source")
        log = single_run.run_common.transcript(self.root, other)
        log.parent.mkdir(parents=True)
        log.write_text("{}\n")
        self.assertEqual(single_run.fork_source(self.root, "claude", other), self.root)
        for args, why in (
                # each refusal in its own words: no binding anywhere, and a session that is the other client's
                (("--client", "codex", "--fork", other.replace("d", "e")), "no Codex session 0e0e0e0e-1111-4222-8333-444455556666 to fork: no "
                                                                         "workspace of this repository has a binding of it"),
                (("--client", "codex", "--fork", PARENT), "is a Claude Code conversation, and a Codex session cannot start as a fork of one: "
                                                          "a fork is made on the parent's own client"),
                (("--fork", codex), "is a Codex session, and a Claude Code session cannot start as a fork of one: a fork is made on the "
                                    "parent's own client"),
                (("--compact-first",), "this run starts a new session, which has nothing to compact (give --session ID or --fork ID"),
                (("--client", "codex", "--compact-first"), "this run starts a new session, which has nothing to compact")):
            # The stand-in throughout: a Codex start that gets past these refusals asks the client whether it is given
            # the checkout's instructions, and no test asks this machine's own Codex anything.
            with mock.patch.dict(os.environ, self.codex()):
                status, _, err = self.tool("start", "thing", "--prompt", PROMPT, "--memory", "none", *args, ok=False)
            self.assertEqual(status, 1, args)
            self.assertIn(why, err, args)
        self.assertFalse(self.run_dir().exists())
        self.assertEqual(self.calls(), [])
        self.assertEqual([argv[0] for argv in self.codex_argv()], ["debug"], "the one check of the instructions, and no turn")

    def codex(self, **more):
        self.codex_log = self.tmp / "codex.jsonl"
        return {"AGENT_CLIENT_CODEX": str(TOOLS / "codex_standin.py"), "CODEX_HOME": str(self.tmp / "codex-home"), "CODEX_STANDIN_STATE": str(self.tmp / "codex"),
                "CODEX_STANDIN_LOG": str(self.codex_log), **more}

    def codex_logged(self, log=None):
        """The stand-in's log: how it was called (`argv`) and, between those, what its app server was asked (`method`)."""
        return [json.loads(line) for line in (log or self.codex_log).read_text().splitlines()]

    def codex_argv(self, log=None):
        return [entry["argv"] for entry in self.codex_logged(log) if "argv" in entry]

    def codex_calls(self):
        """What the stand-in was run for, the check of the instructions before the run (`debug prompt-input`) left out.
        It reads the log by itself: test_sign_in.py takes this method alone for a fixture of its own."""
        calls = [json.loads(line).get("argv") for line in self.codex_log.read_text().splitlines()]
        return [argv[0] for argv in calls if argv and argv[0] != "debug"]

    def codex_order(self, since=0):
        """What Codex was asked, in order, from the log's line SINCE on: each turn as (`exec`, the thread it resumed or
        None, its text), and each request to the app server as (its method, the thread it named). The check of the
        instructions, the app server's start and the opening of its connection are left out."""
        order = []
        for entry in self.codex_logged()[since:]:
            if entry.get("method") not in (None, "initialize", "initialized"):
                order.append((entry["method"], entry["thread"]))
            elif entry.get("argv", [None])[0] == "exec":
                argv = entry["argv"]
                order.append(("exec", argv[-2] if argv[1] == "resume" else None, argv[-1]))
        return order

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
        self.start("--prompt", PROMPT, "--continue", CONTINUE, "--client", "codex", "--model", "claude-opus-5-5", **codex)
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
                 "AGENT_CLIENT_CODEX": str(TOOLS / "codex_standin.py"), "CODEX_STANDIN_STATE": str(self.tmp / "codex"),
                 "CODEX_STANDIN_LOG": str(codex_log), "CODEX_STANDIN_MODES": "commit"}
        started = self.start("--prompt", PROMPT, "--continue", CONTINUE, "--client", "codex", "--model", "claude-opus-5-5", **codex)
        self.assertEqual((started["client"], started["model"], started["runs"], started["effort"]),
                         ("codex", "claude-opus-5-5", "gpt-6.2-sol", "high"))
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
        # the first turn starts a thread with the user's prompt, word for word, on the model that stands for Opus 5.5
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
        self.assertIn("The session's turns are carried by codex, which runs gpt-6.2-sol for the claude-opus-5-5 this loop asks for.", text)
        # and names the thread Codex gave the session, under which its trace is: the statistics and the published
        # record find the run by it (loop_stats.record_session)
        self.assertIn(f"Codex thread {thread} carries session {started['session']}.", text)
        self.assertEqual(loop_stats.record_session(text), thread)
        self.assertRegex(text, r"Ended \S+ \S+ after 2 cycle\(s\): the run was ended there \(the watcher: The thing works\.\)")
        self.assertEqual(json.loads(self.tool("status", "thing")[1])["client"], "codex")
        # a run keeps its client, and a Codex session is not a fork of a Claude Code conversation
        status, _, err = self.tool("start", "thing", "--client", "claude", ok=False)
        self.assertEqual(status, 1)
        self.assertIn("keeps the client it started with", err)
        status, _, err = self.tool("start", "other", "--prompt", PROMPT, "--client", "codex", "--fork", PARENT, ok=False)
        self.assertIn("cannot start as a fork", err)
        status, _, err = self.tool("start", "other", "--prompt", PROMPT, "--client", "codex", "--model", "claude-sonnet-5-5", ok=False)
        self.assertIn("no Codex model stands for claude-sonnet-5-5", err)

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
        self.assertEqual((started["client"], started["model"], started["effort"]), ("claude", "claude-opus-5-5", "high"))
        self.assertEqual(started["setup"], {"brief": "notes/brief.md", "record": "llm-dlc/loops/brief-setup.md"})
        self.wait("prep")
        first = self.prompts()[0]
        self.assertTrue(first.startswith("You are the SETUP AGENT for `notes/brief.md`."), first[:80])
        self.assertIn("`llm-dlc/loops/brief-setup.md`", first)
        self.assertNotIn("{", first)
        self.assertIn("claude-opus-5-5", self.calls()[0]["args"])
        self.assertTrue((self.run_dir("prep") / "continue.md").read_text().startswith("Continue as the SETUP AGENT"))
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
    def test_a_generation_phase_runs_the_brief_author_on_astra_at_ultra_compacting_at_600k(self):
        (self.root / "llm-dlc/loops").mkdir(parents=True)
        for name in ("brief-generation-template.md", "brief-generation-handoff.md"):
            shutil.copy(TOOLS.parent / "loops" / name, self.root / "llm-dlc/loops" / name)
        (self.root / "notes/prs.md").write_text("- [PR](https://github.com/made/up/pull/1)\n")
        for args, why in ((("generate", "gen"), "--input FILE --output FILE"),
                          (("generate", "gen", "--input", "notes/prs.md", "--output", "x.txt"), "a Markdown file in the checkout"),
                          (("generate", "gen", "--input", "notes/prs.md", "--output", "/elsewhere/b.md"), "written in the checkout"),
                          (("generate", "gen", "--input", "notes/prs.md", "--output", "b.md", "--prompt", PROMPT),
                           "texts are llm-dlc/loops/brief-generation-template.md's"),
                          (("generate", "gen", "--input", "notes/prs.md", "--output", "b.md", "--compact-at", "lots"),
                           "--compact-at: not a count of tokens")):
            # The stand-in from the first refusal on: the last one is only reached past the check that Codex would be
            # given the checkout's instructions, which asks the client (until 2026-12-04 this machine's own Codex).
            with mock.patch.dict(os.environ, self.codex(CODEX_STANDIN_MODES="commit")):
                status, _, err = self.tool(*args, ok=False)
            self.assertEqual(status, 1, args)
            self.assertIn(why, err, args)
        with mock.patch.dict(os.environ, self.codex(CODEX_STANDIN_MODES="commit")):
            started = json.loads(self.tool("generate", "gen", "--input", "notes/prs.md", "--output", "llm-dlc/loops/prs-brief.md",
                                           "--memory", "none", "--no-verification", "--verdict-wait", 30)[1])
            self.assertEqual((started["client"], started["model"], started["effort"], started["compactAt"]),
                             ("codex", "gpt-6.3-astra", "ultra", "600k"))
            self.assertEqual(started["generate"], {"input": "notes/prs.md", "output": "llm-dlc/loops/prs-brief.md",
                                                   "record": "llm-dlc/loops/prs-brief-generation.md"})
            self.assertIsNone(started["brief"], "the brief does not exist yet: the texts name the handoff")
            self.wait("gen")
            self.tool("answer", "gen", "stop", "--reason", "The brief is complete.")
            self.wait("gen", kind="ended")
        work = [argv for argv in self.codex_argv() if argv[0] == "exec"]
        self.assertIn('model_reasoning_effort="ultra"', work[0])
        self.assertIn("model_auto_compact_token_limit=600000", work[0])
        first = work[0][-1]
        self.assertTrue(first.startswith("You are the BRIEF AUTHOR for the pull requests listed in `notes/prs.md`."), first[:90])
        for named in ("`llm-dlc/loops/brief-generation-handoff.md`", "`llm-dlc/loops/prs-brief.md`",
                      "`llm-dlc/loops/prs-brief-generation.md`", "The brief is complete"):
            self.assertIn(named, first)
        self.assertNotIn("{", first)
        self.assertEqual(missing_case_rules(first), {}, "the text Codex was started with holds the four case rules (VF-075)")
        self.assertTrue((self.run_dir("gen") / "continue.md").read_text().startswith("Continue writing the brief `llm-dlc/loops/prs-brief.md`"))
        self.assertEqual(missing_case_rules((self.run_dir("gen") / "continue.md").read_text()), {},
                         "and so does the message every later cycle is given")
        status, _, err = self.tool("generate", "gen", "--input", "notes/prs.md", ok=False)  # continued, never re-generated
        self.assertIn("only continues it", err)
        status, _, err = self.tool("generate", "thing2", "--input", "notes/prs.md", "--output", "b.md", "--client", "claude", ok=False)
        self.assertIn("Codex's alone", err, "a Claude Code brief author is given an effort of its own")

    @cost("tool")
    def test_a_planning_generation_gives_the_planner_its_own_texts_on_the_same_model(self):
        # The user, 2026-12-04: a handoff that is not a list of pull requests is planned from, with texts forked from
        # the pull-request author's and the same model.
        (self.root / "llm-dlc/loops").mkdir(parents=True)
        for name in (single_run.PLANNING_TEMPLATE, single_run.PLANNING_HANDOFF):
            shutil.copy(TOOLS.parents[1] / name, self.root / name)
        (self.root / "notes/handoff.md").write_text("# Where proofs stopped\n\nResearch notes that name no pull request.\n")
        with mock.patch.dict(os.environ, self.codex(CODEX_STANDIN_MODES="commit")):
            started = json.loads(self.tool("generate", "plan", "--input", "notes/handoff.md", "--output", "llm-dlc/loops/handoff-brief.md",
                                           "--kind", "product-planning", "--memory", "none", "--no-verification", "--verdict-wait", 30)[1])
            self.assertEqual((started["client"], started["model"], started["effort"], started["compactAt"]),
                             ("codex", "gpt-6.3-astra", "ultra", "600k"))
            self.assertEqual(started["generate"], {"input": "notes/handoff.md", "output": "llm-dlc/loops/handoff-brief.md",
                                                   "record": "llm-dlc/loops/handoff-brief-generation.md", "kind": "product-planning"})
            self.wait("plan")
            self.tool("answer", "plan", "stop", "--reason", "The brief is complete.")
            self.wait("plan", kind="ended")
        first = [argv for argv in self.codex_argv() if argv[0] == "exec"][0][-1]
        self.assertIn("PLANNER", first)
        self.assertIn("The brief is complete", first)
        for text in (first, (self.run_dir("plan") / "continue.md").read_text()):
            for named in ("notes/handoff.md", single_run.PLANNING_HANDOFF, "llm-dlc/loops/handoff-brief.md",
                          "llm-dlc/loops/handoff-brief-generation.md"):
                self.assertIn(f"`{named}`", text)
            self.assertNotIn("{", text)
            self.assertNotIn(single_run.GENERATE_HANDOFF, text)
            self.assertNotIn("handoff-brief.routing.json", text)
            self.assertNotIn("handoff-brief.earlier-work.json", text)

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
                          (("start", "thing", "--prompt", PROMPT, "--session", PARENT, "--fork", PARENT), "give one of them"),
                          (("start", "thing", "--prompt", PROMPT, "--session", PARENT), "no session"),
                          (("start", "thing", "--prompt", PROMPT, "--fork", PARENT.replace("0", "1")), "no transcript"),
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
        self.add({"type": "compacted", "payload": {"latest_token_usage_record": {"usage": {"total_tokens": 473_000}}}}, path=rollout)
        self.assertEqual(self.context("codex")["compactedSince"], True)


class TheRecordAndTheSummary(unittest.TestCase):
    RECORD = """# Feature loop: single-thing

Started 2026-11-18 10:00:00 UTC, no limit on cycles, session 0f0f0f0f-1111-4222-8333-444455556666, claude-fable-5-2 at high effort, after change abc.

> Make the made-up thing work.

Every later cycle takes the run's continue message as it stands when the cycle starts, and after each cycle a watcher outside the session decides whether there is another. The message at the start:

> Go on.

## Commits

- cycle 1, 2026-11-18 10:10:00, `abcdefgh`: Made-up work
  - decided to continue: the watcher: more to do
- cycle 2, 2026-11-18 10:20:00: no commit
  - decided to stop: the watcher: it decided the work was done

Ended 2026-11-18 10:21:00 after 2 cycle(s): the run was ended there (the watcher: it decided the work was done).
"""

    def test_the_loop_statistics_read_a_runs_record_and_count_every_text_it_sent_as_a_cycle(self):
        record = loop_stats.parse_record("2026-11-18-100000-single-thing", self.RECORD)
        self.assertTrue(record["single"])
        self.assertEqual((record["loop"], record["instruction"]), ("single-thing", "Make the made-up thing work."))
        self.assertEqual((record["cycles"][1]["decision"], sorted(record["cycles"])), ("continue", [1]))
        self.assertEqual(record["end"]["reason"], "watcher ended it", "not what the watcher's own words happen to say")
        other = self.RECORD.replace("Every later cycle takes the run's continue message", "Each cycle takes")
        self.assertFalse(loop_stats.parse_record("x", other)["single"])
        self.assertEqual(loop_stats._role({"kind": "prompt", "text": loop_stats.FORK_SINGLE + ": you are now"}), ("fork", None))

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
                                    "jobs": {"pending": 0, "running": 0, "finished": 0}, "question": {"type": "run", "n": 4}})
        self.assertIn("· not running", quiet)
        self.assertIn("a question is open (run, event 4)", quiet)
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

class TheGenerationPhase(unittest.TestCase):
    TEMPLATE = (TOOLS.parent / "loops/brief-generation-template.md").read_text()

    def test_the_template_gives_two_texts_with_the_input_the_brief_the_record_and_the_handoff_filled_in(self):
        self.assertEqual(single_run.generation_record("llm-dlc/loops/prs-brief.md"), "llm-dlc/loops/prs-brief-generation.md")
        fills = {"input": "`in.md`", "output": "`out.md`", "record": "`rec.md`", "routing": "`out.routing.json`",
                 "lookup": "`out.earlier-work.json`", "handoff": f"`{single_run.GENERATE_HANDOFF}`"}
        first, cont = single_run.template_texts(self.TEMPLATE, fills, single_run.GENERATE_TEMPLATE)
        for text in (first, cont):
            self.assertNotIn("{", text)
            for value in fills.values():
                self.assertIn(value, text)
        self.assertNotIn("# Brief generation template", first, "the template's explanation is not a text")
        self.assertIn("`Setup record` section", first, "the author leaves the setup record to the setup phase")
        self.assertTrue((TOOLS.parent / "loops/brief-generation-handoff.md").read_text().startswith(
            "# Generate a verification brief from a Java pull request"), "the user's handoff, as they wrote it")
        with self.assertRaisesRegex(single_run.Problem, "brief-generation-template.md needs two sections"):
            single_run.template_texts("## First text\n\nOnly one.\n", fills, single_run.GENERATE_TEMPLATE)
        self.assertEqual(single_run.setup_texts("## First text\n\nFor {brief}, {record}.\n\n## Continue message\n\nOn {brief}.\n",
                                                "b.md", "r.md"), ("For `b.md`, r.md.\n", "On `b.md`.\n"),
                         "the setup texts are filled as before")

    def test_each_template_section_is_unique_and_nonempty(self):
        template = "# Guide\n## First text\nBegin.\n## Continue message\nResume.\n"
        self.assertEqual(single_run.template_texts(template, {}), ("Begin.\n", "Resume.\n"))
        for heading, body in (("First text", "Begin."), ("Continue message", "Resume.")):
            with self.subTest(heading=heading), self.assertRaisesRegex(single_run.Problem, "exactly once"):
                single_run.template_texts(template + f"## {heading}\nReplacement.\n", {})
            with self.subTest(heading=heading), self.assertRaisesRegex(single_run.Problem, "empty"):
                single_run.template_texts(template.replace(body, "  "), {})

    def test_both_texts_give_the_brief_author_the_four_rules_for_each_case(self):
        """VF-075. Six generated briefs misread and missed nothing, but dropped or blurred the second observation
        that changes one input, accepted "either order" where the code defines one, and reached for heavier
        observations than needed. The rules are tested in the texts as `generate` renders them, not in the file."""
        fills = {"input": "`in.md`", "output": "`out.md`", "record": "`rec.md`", "routing": "`out.routing.json`",
                 "lookup": "`out.earlier-work.json`", "handoff": f"`{single_run.GENERATE_HANDOFF}`"}
        first, cont = single_run.template_texts(self.TEMPLATE, fills, single_run.GENERATE_TEMPLATE)
        for name, text in (("first text", first), ("continue message", cont)):
            self.assertEqual(missing_case_rules(text), {}, f"the {name} lacks a case rule, or the words that carry it")
            self.assertIn("four rules", text, f"the {name}'s check before the cycle ends covers the rules")
            for word in ("watcher", "single-agent", "multi-agent"):  # VF-072, item 4: the texts name no run skill
                self.assertNotIn(word, text.lower(), name)
        rules = first.split("four rules")[1].split("\n\n")[0]
        self.assertEqual(sum(line.startswith("- **") for line in rules.splitlines()), 4, "the first text lists them, one each")
        # The control: the helper tells a text without the rules from one with them, rule by rule.
        self.assertEqual(set(missing_case_rules("Give one case section per distinct pull request, in input order.")), set(CASE_RULES))
        without_reversal = first.replace("the reversal", "another order")
        self.assertEqual(missing_case_rules(without_reversal), {"a second observation that changes one input": ["the reversal"]})


class NestedStarts(unittest.TestCase):
    """VF-045: `start` (and so `setup` and `generate`) refuses inside a running loop, before it touches anything."""

    def test_start_inside_a_running_loop_is_refused_before_anything_is_written(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        with mock.patch.object(single_run.run_common, "nested_run_refusal", return_value="refused: made-up loop"), \
                contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(single_run.main(["--root", str(root), "start", "made-up", "--prompt", "work"]), 1)
        self.assertIn("refused: made-up loop", err.getvalue())
        self.assertFalse((root / "llm-dlc" / "loop-summaries" / "single-made-up").exists())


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

    @cost("tool")
    def test_unhang_ends_only_the_hung_wait_of_the_run(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        target = f"made-up-target-{os.getpid()}-{time.time_ns()}"
        hung = subprocess.Popen(["bash", "-c", f"until ! pgrep -f '{target}-gone' >/dev/null; do sleep 1; done"])
        waiting = subprocess.Popen(["bash", "-c", f"exec -a '{target}-here' sleep 60"])  # what the second wait waits for
        working = subprocess.Popen(["bash", "-c", f"until ! pgrep -f '{target}-here' >/dev/null; do sleep 1; done"])
        for p in (hung, waiting, working):
            self.addCleanup(lambda p=p: (p.kill(), p.wait()))
        run = single_run.Run(root, "made-up")
        run.dir.mkdir(parents=True)
        run.update(loop={"pid": os.getpid()})  # the test stands in for the run's loop: the waits are below it
        time.sleep(0.5)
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
        # (exit 5 and the rows of a held batch, exit 3 for one at work), and any other wait stays open.
        (root / "jobs").mkdir()
        (root / "jobs/pipeline.py").write_text(
            "import json, sys, time\n"
            "batch = sys.argv[sys.argv.index('--batch') + 1]\n"
            "if sys.argv[sys.argv.index('--timeout') + 1] != '0':\n"
            "    time.sleep(120)\n"
            "held = batch == 'held-batch'\n"
            "print(json.dumps({'outcome': 'held' if held else 'timeout', 'rows': [\n"
            "    {'row': 'newer', 'job': 'j-newer', 'state': 'held', 'held': 'it needs job format level 3 (resources.disk)', 'why': 'it needs job format level 3'},\n"
            "    {'row': 'withheld', 'job': 'j-withheld', 'state': 'blocked', 'held': None, 'why': 'readiness 0d0d was withheld at the fetch stage'},\n"
            "    {'row': 'done', 'job': 'j-done', 'state': 'collected', 'held': None, 'why': None}]}))\n"
            "sys.exit(5 if held else 3)\n")
        waits = {name: subprocess.Popen([sys.executable, "jobs/pipeline.py", "wait", "--batch", name, "--timeout", "7000"], cwd=root) for name in ("held-batch", "at-work")}
        for p in waits.values():
            self.addCleanup(lambda p=p: (p.kill(), p.wait()))
        run = single_run.Run(root, "made-up")
        run.dir.mkdir(parents=True)
        run.update(loop={"pid": os.getpid()}, folder=str(root))  # the test stands in for the run's loop: the waits are below it
        gap = unittest.mock.patch.object(single_run, "BATCH_PROBE_GAP", 0.3)       # a batch is asked twice before its wait is ended
        gap.start()
        self.addCleanup(gap.stop)
        time.sleep(0.5)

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

    def test_setup_wait_gate_families_stand_and_summary_chatter_suppression(self):
        import argparse
        import families
        import io
        # 1. setup-agent-template.md explicitly tells Brief Workflow (pull-requests) setups to omit routingIndex.
        tpl = (TOOLS.parent / "loops/setup-agent-template.md").read_text()
        self.assertIn("Hand-written and Brief Workflow (`pull-requests`) briefs do not have a `.routing.json` sibling", tpl)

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

            # 2. families.stand reports `jobs` while setup jobs wait, `watcher` when all held, `landing` once settled.
            api = mock.Mock()
            api.effective.return_value = {"kind": "pull-requests"}
            api.steps_of.return_value = ("setup-start", "setup-land", "notes")
            api.run_state.return_value = "stopped"
            entry = {"name": "b-brief", "done": ["setup-start"], "runs": {"setup": "s-setup"}}
            with mock.patch("queue_keeping.queue", return_value=running_status):
                self.assertEqual(families.stand(root, {}, entry, api), "jobs")
                # 3. setup_wait_gate blocks premature continue in _start unless --force is given.
                gate = single_run.setup_wait_gate(run)
                self.assertIsNotNone(gate)
                self.assertEqual(gate["left"], 2)
                args = argparse.Namespace(force=False, workspace=None, brief=None)
                with self.assertRaisesRegex(single_run.Problem, "still waits on 2 unsettled job\\(s\\) in batch b-tasks"):
                    single_run._start(run, args)
            with mock.patch("queue_keeping.queue", return_value=held_status):
                self.assertEqual(families.stand(root, {}, entry, api), "watcher")
                self.assertIsNone(single_run.setup_wait_gate(run))
            with mock.patch("queue_keeping.queue", return_value=settled_status):
                self.assertEqual(families.stand(root, {}, entry, api), "landing")
                self.assertIsNone(single_run.setup_wait_gate(run))

            # 4. summary_fingerprint ignores elapsed-time changes and cmd_wait suppresses elapsed-only chatter.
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

    def test_setup_wait_gate_does_not_wait_on_a_job_nothing_will_settle(self):
        """A row whose job the queue cannot find, or that waits for an answer the user owes, never settles by itself:
        the gate that counted it waited for ever, and the setup agent was never continued to withhold the case."""
        import families
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run = single_run.Run(root, "s-setup")
            run.update(session="sess-1", setup={"record": "r.md"}, folder=str(root), legs=[{"started": "2026-12-15T00:00:00Z"}])
            marker = root / "verification/.state/setup-waits/single-s-setup.json"
            marker.parent.mkdir(parents=True)
            marker.write_text(json.dumps({"batch": "b-tasks", "phase": "tasks", "leg": 1, "rows": {"c1": "job-1", "c2": "job-gone", "c3": "job-3"}}))
            api = mock.Mock()
            api.effective.return_value = {"kind": "pull-requests"}
            api.steps_of.return_value = ("setup-start", "setup-land", "notes")
            api.run_state.return_value = "stopped"
            entry = {"name": "b-brief", "done": ["setup-start"], "runs": {"setup": "s-setup"}}
            stuck = {"jobs": [{"id": "job-1", "state": "collected", "result": {"status": "passed"}},
                              {"id": "job-3", "state": "waiting", "why": "its readiness waits for a source"}],
                     "readiness": [{"unanswered": True, "wantedBy": ["job-3"]}]}
            with mock.patch("queue_keeping.queue", return_value=stuck):
                self.assertIsNone(single_run.setup_wait_gate(run))
                self.assertEqual(families.stand(root, {}, entry, api), "watcher")
            # A job that can still run holds the gate as before.
            moving = {**stuck, "readiness": []}
            with mock.patch("queue_keeping.queue", return_value=moving):
                self.assertEqual(single_run.setup_wait_gate(run)["left"], 2)
                self.assertEqual(families.stand(root, {}, entry, api), "jobs")


if __name__ == "__main__":
    unittest.main()
