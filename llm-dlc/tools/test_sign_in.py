#!/usr/bin/env python3
"""A login that has run out stops a run's loop for a person, and asks the watcher nothing.

On 2026-12-04 at 00:17Z Claude Code answered a finished cycle with "Failed to authenticate: this login reached its
time limit and cannot be renewed". The loop took it for an error after the turn's closing message, waited 900 s for
a verdict from a watcher that was logged out as well, went on, and failed again. The loop tests here run
feature-loop.sh for real, in a made-up jj repository, with stand-ins for both clients that say what each says.
Run: python3 llm-dlc/tools/test_sign_in.py
No model is called, and nothing touches this repository, ~/.claude or anybody's terminal."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import agent_client
import conductor
import single_run
import test_single_run as base

TOOLS = Path(__file__).resolve().parent
sys.path.append(str(TOOLS.parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

# What Claude Code said on 2026-12-04, as the loop's log kept it.
EXPIRED = ("Failed to authenticate: this login reached its time limit and cannot be renewed. Run `claude auth login` to "
           "sign in again, or use `claude setup-token` and set CLAUDE_CODE_OAUTH_TOKEN for unattended jobs")


def stream(*events: dict) -> Path:
    folder = Path(tempfile.mkdtemp(dir=os.environ.get("TMPDIR") or None))
    path = folder / "turn.jsonl"
    path.write_text("".join(json.dumps(e) + "\n" for e in events))
    return path


def says(text: str, **more) -> dict:
    return {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": text}], **more}}


def result(subtype: str, text: str, is_error: bool | None = None) -> dict:
    return {"type": "result", "subtype": subtype, "is_error": subtype != "success" if is_error is None else is_error, "result": text}


class TheWordsOfAClient(unittest.TestCase):
    def test_each_clients_form_is_read_and_an_agents_own_words_are_not(self):
        read = lambda *events: agent_client.turn_sign_in(stream(*events))
        # Claude Code, as on 2026-12-04: the agent had closed its turn, and the result is "success" with is_error.
        self.assertIn("Failed to authenticate", read(says("The work is committed."), says(EXPIRED, model="<synthetic>"),
                                                     result("success", EXPIRED, is_error=True)))
        # Codex: a turn that failed with a 401, as agent_client.py passes it on, under either subtype.
        gone = "unexpected status 401 Unauthorized: your refresh token has expired. Please log out and sign in again."
        self.assertIn("401 Unauthorized", read(result("error_during_execution", gone)))
        self.assertEqual(read(result(agent_client.SIGN_IN_SUBTYPE, "Not logged in. Run `codex login` to sign in.")),
                         "Not logged in. Run `codex login` to sign in.")
        # A client that died with no result, having said why itself.
        self.assertIn("OAuth token has expired", read(says("(the client reports: OAuth token has expired)")))
        self.assertIn("Please run /login", read(says("Invalid API key · Please run /login", model="<synthetic>")))
        # The controls. An agent that ends its turn well may write these very words; a quota is not a login; a turn
        # that was cut off with nothing said is not one either.
        self.assertIsNone(read(says("Tell the user to run `claude auth login`."), result("success", "Run `claude auth login` to sign in again.")))
        self.assertIsNone(read(says("Run `codex login`."), ), "the agent's words, with no result: a turn cut off")
        # A turn that was cancelled: its result's text is the agent's own last message, whatever its subtype says.
        closing = "Done: the filter now answers an anonymous request with 401 Unauthorized instead of a redirect."
        self.assertIsNone(read(says(closing), result("error_cancelled", closing)))
        # A client's report that the turn got over (it retried, and the model worked on) is not why a later kill ended it.
        retried = says("API Error: 401 Unauthorized (retrying)", model="<synthetic>")
        self.assertIsNone(read(retried, says("Carrying on with the work for another hour.")))
        self.assertIn("401 Unauthorized", read(says("Working."), retried), "the control: it was the last thing said")
        self.assertIsNone(read(result("error_during_execution", "You've hit your usage limit. Try again later.")))
        self.assertIsNone(read(result("error_during_execution", "Selected model is at capacity. Please try a different model.")))
        self.assertIsNone(agent_client.turn_sign_in("/nonexistent/turn.jsonl"))
        for words in ("authentication_error: invalid x-api-key", "Your access token could not be refreshed", "token_expired",
                      "the refresh token was already used", "HTTP status 401"):
            self.assertEqual(bool(agent_client.sign_in_words(words)), words != "Your access token could not be refreshed", words)

    @cost("tool")
    def test_the_command_the_loops_ask_with_answers_by_its_exit_status(self):
        ask = lambda path: subprocess.run([sys.executable, str(TOOLS / "agent_client.py"), "sign-in", str(path)], capture_output=True, text=True)
        out = ask(stream(result("success", EXPIRED, is_error=True)))
        self.assertEqual((out.returncode, out.stdout.strip()[:22]), (0, "Failed to authenticate"))
        out = ask(stream(result("success", "The work is done.")))
        self.assertEqual((out.returncode, out.stdout), (1, ""))


@cost("tool")
class ACodexTurn(unittest.TestCase):
    """agent_client.py gives a Codex turn that ended for want of a login a result of its own subtype."""

    def turn(self, mode: str) -> tuple[int, dict]:
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (tmp / "work").mkdir()
        env = {**{k: v for k, v in os.environ.items() if k not in agent_client.PARENT_MARKERS},
               "CODEX_HOME": str(tmp / "codex-home"), "AGENT_CLIENT_CODEX": str(TOOLS / "codex_standin.py"), "AGENT_CLIENT_STATE": str(tmp / "state"),
               "XDG_CACHE_HOME": str(tmp / "cache"), "CODEX_STANDIN_STATE": str(tmp / "codex"), "CODEX_STANDIN_MODES": mode}
        r = subprocess.run([sys.executable, str(TOOLS / "agent_client.py"), "run", "--client", "codex", "--session",
                            "0f0f0f0f-1111-4222-8333-444455556666", "--model", "claude-opus-5-5", "--effort", "high",
                            "--cwd", str(tmp / "work"), "Do the next piece."], cwd=tmp / "work", env=env, capture_output=True, text=True, timeout=60)
        events = [json.loads(line) for line in r.stdout.splitlines() if line.startswith("{")]
        return r.returncode, next(e for e in reversed(events) if e.get("type") == "result")

    @cost("tool")
    def test_a_turn_that_failed_for_its_login_and_a_client_that_is_not_logged_in_say_so_in_the_result(self):
        status, last = self.turn("signed-out")
        self.assertEqual((status, last["subtype"], last["is_error"]), (1, agent_client.SIGN_IN_SUBTYPE, True))
        self.assertIn("401 Unauthorized", last["result"])
        status, last = self.turn("not-logged-in")  # no turn started: the reason is on standard error alone
        self.assertEqual((status, last["subtype"]), (1, agent_client.SIGN_IN_SUBTYPE))
        self.assertIn("codex login", last["result"])
        status, last = self.turn("fail")  # the control: a quota is an error of the turn, as it was
        self.assertEqual((status, last["subtype"]), (1, "error_during_execution"))
        # A client that died at work, with a tool's own 401 in its log: no login was asked for, and none is reported.
        status, last = self.turn("died-at-work")
        self.assertEqual((status, last["subtype"]), (1, "error_no_result"), last["result"])
        # An error with a 401 that the client retried and got over, in a turn that then completed: the turn had a login.
        status, last = self.turn("got-over-a-401")
        self.assertNotEqual(last["subtype"], agent_client.SIGN_IN_SUBTYPE, last["result"])


# Claude Code's stand-in: one invocation is one turn, and STANDIN_STEPS says what each does, in order (the last
# again when used up): `commit` works and commits; `expired` works, commits, gives its closing message, and is then
# answered as on 2026-12-04; `refused` does nothing and is answered the same way (a compaction, a later cycle).
STANDIN = r'''#!/usr/bin/env python3
import json, os, re, subprocess, sys
from pathlib import Path

args = sys.argv[1:]
value = lambda flag: args[args.index(flag) + 1] if flag in args else None
prompt, session = value("-p"), value("--session-id") or value("--resume")
log = Path(os.environ["STANDIN_LOG"])
n = len(log.read_text().splitlines()) if log.exists() else 0
steps = os.environ["STANDIN_STEPS"].split(",")
step = steps[min(n, len(steps) - 1)]
with open(log, "a") as f:
    f.write(json.dumps({"args": args, "step": step}) + "\n")
emit = lambda event: print(json.dumps(event), flush=True)
projects = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "projects" / re.sub(r"[^A-Za-z0-9]", "-", os.getcwd())
projects.mkdir(parents=True, exist_ok=True)
with open(projects / (session + ".jsonl"), "a") as f:
    f.write("{}\n")
if step in ("commit", "expired") and prompt != "/compact":
    Path("work.txt").write_text("turn %d\n" % n)
    subprocess.run(["jj", "--quiet", "describe", "-m", "Made-up work, turn %d" % n], check=True)
    subprocess.run(["jj", "--quiet", "new"], check=True)
    emit({"type": "assistant", "session_id": session, "message": {"role": "assistant", "content": [{"type": "text", "text": "The made-up work is committed."}]}})
if step in ("expired", "refused"):
    said = os.environ["STANDIN_EXPIRED"]
    emit({"type": "assistant", "session_id": session, "message": {"role": "assistant", "model": "<synthetic>", "content": [{"type": "text", "text": said}]}})
    emit({"type": "result", "subtype": "success", "is_error": True, "result": said, "num_turns": 1, "duration_ms": 1,
          "total_cost_usd": 0.0, "session_id": session, "uuid": "standin-%d" % n})
    sys.exit(1)
if prompt == "/compact":
    emit({"type": "system", "subtype": "compact_boundary", "session_id": session})
emit({"type": "result", "subtype": "success", "result": "the stand-in's turn %d" % n, "num_turns": 1, "duration_ms": 1,
      "total_cost_usd": 0.5, "session_id": session, "uuid": "standin-%d" % n})
'''

# The made-up checkout, the stand-ins on PATH and the helpers of test_single_run.py's fixture, without its tests.
Fixture = type("Fixture", (unittest.TestCase,), {name: getattr(base.SingleRunTest, name) for name in (
    "setUp", "jj", "end", "tool", "start", "wait", "calls", "record", "run_dir", "codex", "codex_calls")})


@cost("tool")
class TheLoop(Fixture):
    def setUp(self):
        super().setUp()
        (self.tmp / "bin/claude").write_text(STANDIN)
        self.told = self.tmp / "told.txt"
        teller = self.tmp / "bin/tell-a-person"
        teller.write_text('#!/bin/sh\nprintf "%s\\n" "$2" >>"$1"\n')
        teller.chmod(0o755)
        # A person's own command, and nobody's terminal: the test never writes to a real tmux client.
        self.enterContext(mock.patch.dict(os.environ, {"STANDIN_EXPIRED": EXPIRED, "ITL_NOTIFY_TMUX": "off",
                                                       "ITL_NOTIFY_COMMAND": f"{teller} {self.told}"}))

    def ended(self, name="thing") -> dict:
        until = time.time() + 90
        while time.time() < until and single_run.Run(self.root, name).running():
            time.sleep(0.1)
        self.assertFalse(single_run.Run(self.root, name).running(), "the loop is still at work")
        return json.loads(self.tool("wait", name, "--timeout", 30)[1])

    @cost("tool")
    def test_an_expired_login_stops_the_loop_for_a_person_and_asks_the_watcher_nothing(self):
        """The event of 2026-12-04, in Claude Code's form: the cycle committed and closed, and then the login ran out."""
        began = time.time()
        self.start("--prompt", base.PROMPT, "--continue", base.CONTINUE, wait=600, STANDIN_STEPS="expired,commit")
        ended = self.ended()
        self.assertLess(time.time() - began, 120, "it did not wait the 600 s a watcher has for a verdict")
        self.assertEqual((ended["kind"], ended["event"]["status"]), ("ended", single_run.SIGN_IN_STATUS))
        self.assertTrue(ended["needs"].startswith("a person must sign in: the run thing stopped because the claude client's login no longer works"))
        self.assertIn("claude auth login", ended["needs"])
        self.assertIn("python3 llm-dlc/tools/single_run.py start thing", ended["needs"])
        self.assertIn("before anything else", ended["tellTheUser"])
        self.assertEqual(list(ended)[:2], ["kind", "needs"], "said first")
        kinds = [e["type"] for e in conductor.read_events(self.run_dir())]
        self.assertEqual(kinds, ["cycle-start", "sign-in", "ended"], "no question was put: the watcher may be signed out too")
        self.assertEqual(len(self.calls()), 1, "no compaction, no summary and no second cycle on a login that is gone")
        needs = ended["state"]["needs"]
        self.assertEqual((needs["kind"], needs["client"], needs["during"], needs["told"]), ("sign-in", "claude", "cycle 1", ["ITL_NOTIFY_COMMAND"]))
        self.assertIn("this login reached its time limit", needs["reason"])
        self.assertEqual(self.told.read_text().strip(), ended["needs"], "a person was told directly, in the same words")
        text = self.record()
        self.assertRegex(text, r"- cycle 1, \S+ \S+, `\w+`: Made-up work, turn 0")  # what the cycle committed is on record
        self.assertRegex(text, r"Stopped \S+ \S+: a person must sign in \(cycle 1\): Failed to authenticate: .*; session \S+ keeps what it had\.")
        # Wherever the run is read, that comes first.
        (self.root / "llm-dlc/loop-summaries/single-another").mkdir()
        (self.root / "llm-dlc/loop-summaries/single-another/watch.json").write_text(json.dumps({"name": "another", "loop": {"started": "2026-12-01T00:00:00Z"}}))
        rows = json.loads(self.tool("list")[1])
        self.assertEqual([(row["name"], list(row)[0]) for row in rows], [("thing", "needs"), ("another", "name")])
        self.assertTrue(single_run.summary(single_run.state(single_run.Run(self.root, "thing"))).splitlines()[1].startswith("- **a person must sign in"))
        self.assertEqual([(row["run"], row["kind"], row["client"]) for row in single_run.people_needed(self.root)], [("thing", "sign-in", "claude")])
        # A run that was landed as it is, or is gone with its folder, asks for nobody any more.
        kept = single_run.Run(self.root, "thing").read()
        self.assertIsNone(single_run.needs_now({**kept, "landed": "a-commit"}))
        self.assertIsNone(single_run.needs_now({**kept, "folder": str(self.tmp / "a-folder-that-is-gone")}))
        self.assertEqual(single_run.needs_now(kept)["kind"], "sign-in")
        # Signed in again: `start` continues the run, and nothing is left that asks for a person.
        self.start(wait=600, STANDIN_STEPS="expired,commit")
        self.wait(kind="question")
        self.assertEqual(single_run.people_needed(self.root), [])
        self.assertNotIn("needs", json.loads(self.tool("list")[1])[0])
        self.tool("answer", "thing", "stop", "--reason", "The made-up thing works.")
        self.wait(kind="ended")

    @cost("tool")
    def test_a_compaction_that_finds_the_login_gone_stops_the_loop_the_same_way(self):
        self.start("--prompt", base.PROMPT, "--cycles", 1, STANDIN_STEPS="commit,refused")
        ended = self.ended()
        self.assertEqual(ended["event"]["status"], single_run.SIGN_IN_STATUS)
        self.assertEqual(ended["state"]["needs"]["during"], "the compaction, cycle 1")
        self.assertEqual(len(self.calls()), 2, "the cycle and its compaction: no summary is asked of a client that is signed out")

    @cost("tool")
    def test_a_codex_login_that_ran_out_stops_the_loop_the_same_way(self):
        self.start("--prompt", base.PROMPT, "--continue", base.CONTINUE, "--client", "codex", wait=600,
                   **self.codex(CODEX_STANDIN_MODES="late-signed-out"))
        ended = self.ended()
        self.assertEqual(ended["event"]["status"], single_run.SIGN_IN_STATUS)
        self.assertIn("the codex client's login no longer works (unexpected status 401 Unauthorized", ended["needs"])
        self.assertIn("`codex login`", ended["needs"])
        self.assertEqual(self.codex_calls(), ["exec"], "one turn, and nothing after it")
        self.assertNotIn("run", [e["type"] for e in conductor.read_events(self.run_dir())])
        # And a client that is not logged in at all, before any turn: the same stop, from the first cycle.
        self.start("--prompt", base.PROMPT, "--client", "codex", "--cycles", 1, name="cold",
                   **self.codex(CODEX_STANDIN_MODES="not-logged-in", CODEX_STANDIN_STATE=str(self.tmp / "codex-cold")))
        cold = self.ended("cold")
        self.assertEqual(cold["event"]["status"], single_run.SIGN_IN_STATUS)
        self.assertIn("Not logged in", cold["needs"])


if __name__ == "__main__":
    unittest.main()
