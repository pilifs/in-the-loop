"""Turns with the stand-ins of this checkout. No live client can be reached from here."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import signal
import sys
import subprocess
import tempfile
import time
import unittest
from unittest.mock import Mock, patch
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "lib/tools"))
from child_processes import ends_with, until  # noqa: E402
from cost_tier import cost  # noqa: E402

from engine.python import itl_plugins  # noqa: E402
from factory.areas import load  # noqa: E402
from factory.base import processes  # noqa: E402
from factory.clients import agent_client, harness_execution as execution, harness_plan, harness_rehearsal  # noqa: E402

session_costs = load("factory.briefs.session_costs")
REQUEST = {"codex": ("claude-opus-5-6", "high"), "agy": ("claude-opus-5-6", "high"),
           "opencode": ("fixture/local", "low"), "pi": ("fixture/local", "low")}


def result(subtype="success", **more):
    return json.dumps(dict(type="result", subtype=subtype, is_error=subtype != "success", **more))


class Declared(unittest.TestCase):
    """What a client lacks is refused before anything runs for it."""

    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_a_missing_ability_is_refused_and_nothing_stands_in_for_it(self):
        lacking = dict(claude=("start", "resume", "inspect", "settle", "compact", "recover"), codex=(), agy=("compact",), opencode=(), pi=())
        self.assertEqual(set(lacking), set(agent_client.ADAPTERS))
        given = dict(verify=(), start=("s", "Do it.", "m", "high"), resume=("s", "t", "Go on.", "m", "high"), inspect=("s",), settle=("s",), compact=("s", "t"), recover=("s",))
        for client, missing in lacking.items():
            rehearsal = execution.Rehearsal(client, self.base / client)
            self.assertEqual(execution.ABILITIES[client], set(given) - set(missing))
            with patch.object(execution.subprocess, "run", side_effect=AssertionError), patch.object(execution, "Attempt", side_effect=AssertionError):
                for name in missing:
                    with self.subTest(client=client, operation=name), self.assertRaisesRegex(execution.HarnessError, f"{client} has no {name}"):
                        getattr(rehearsal, name)(*given[name])
            self.assertEqual(rehearsal.launches(), 0)

    def test_a_turn_is_planned_with_the_catalog_that_was_given(self):
        chosen = Mock(wraps=itl_plugins.load(ROOT))
        rehearsal = execution.Rehearsal("codex", self.base / "one", catalog=chosen)
        with (patch.object(itl_plugins, "load", side_effect=AssertionError("another catalog was read")),
              patch.object(execution, "Attempt") as attempt):
            rehearsal.start(str(uuid.uuid4()), "Do it.", *REQUEST["codex"])
        attempt.assert_called_once()
        chosen.explain.assert_called_once()

    def test_waiting_for_an_event_passes_over_a_line_that_was_cut_off(self):
        said = 'print("{cut")\nprint("[1]")\nprint(\'{"type": "result"}\')'
        turn = execution.Attempt([sys.executable, "-c", said], self.base, {})
        self.assertTrue(turn.saw(lambda event: event["type"] == "result"))
        began = time.monotonic()
        with patch.object(turn._reader, "is_alive", return_value=True):  # as it still is when it says that the stream ended
            self.assertFalse(turn.saw(lambda event: event["type"] == "other"))
        self.assertLess(time.monotonic() - began, 10)
        self.assertEqual(turn.finish()["unreadable"], 2)

    def test_no_setting_of_the_caller_or_the_machine_leads_to_a_live_client(self):
        live = dict(AGENT_CLIENT_CODEX="/live/codex", AGENT_CLIENT_AGY="/live/agy", PATH="/live", CODEX_HOME="/live/home",
                    ITL_EVENT_CLI="/live/itl", CLAUDE_CODE_SESSION_ID="parent")
        with patch.dict(os.environ, live):
            env = execution.Rehearsal("codex", self.base / "one").env
        self.assertNotIn("/live", json.dumps(env))
        self.assertNotIn("CLAUDE_CODE_SESSION_ID", env)
        for name in ("CODEX", "AGY"):
            self.assertEqual(Path(env[f"AGENT_CLIENT_{name}"]).parent, ROOT / "factory/clients")
        for extra in ({"AGENT_CLIENT_CODEX": "/live/codex"}, {"PATH": "/live"}):
            with self.assertRaisesRegex(execution.HarnessError, "no setting of a stand-in"):
                execution.Rehearsal("codex", self.base / "two", extra=extra)
        for inside in (ROOT / "scratch", ROOT, ROOT.parent):
            with self.assertRaisesRegex(execution.HarnessError, "outside the checkout"):
                execution.Rehearsal("codex", inside)
        self.assertFalse((ROOT / "scratch").exists())


class Events(unittest.TestCase):
    """A turn is settled by one closing result at the very end of its stream, and by nothing else."""
    INIT = json.dumps(dict(type="system", subtype="init", client="agy"))
    TOOL = json.dumps(dict(type="assistant", message=dict(content=[dict(type="tool_use", id="a", name="Bash", input={})])))
    DONE = json.dumps(dict(type="user", message=dict(content=[dict(type="tool_result", tool_use_id="a", content="")])))
    SAID = json.dumps(dict(type="assistant", message=dict(content=[dict(type="text", text="Done.")])))

    def test_only_one_result_at_the_end_settles_a_turn(self):
        good = result(result="Done.", thread_id="t", usage=dict(output_tokens=4), turn_cost_usd=0.5)
        for lines, outcome in (([self.INIT, self.SAID, good], "answered"), ([self.INIT, self.SAID], "incomplete"), ([], "incomplete"),
                               ([self.INIT, good, good], "ambiguous"), ([self.INIT, good, self.SAID], "ambiguous"),
                               ([self.INIT, good[:-9]], "incomplete"), ([result("error_no_result")], "failed"),
                               ([json.dumps(dict(type="result", subtype="success", is_error=True))], "failed"),
                               ([result("error_cancelled")], "cancelled"), ([result("error_mismatched_thread")], "mismatched"),
                               ([result("error_authentication")], "signed-out")):
            with self.subTest(outcome=outcome, lines=len(lines)):
                summary = execution.summarize(lines)
                self.assertEqual(summary["outcome"], outcome)
                if outcome != "answered":
                    self.assertIsNone(summary["usage"])
        summary = execution.summarize([self.INIT, self.SAID, good])
        self.assertEqual((summary["thread"], summary["reply"], summary["usage"], summary["cost"]), ("t", "Done.", dict(output_tokens=4), 0.5))

    def test_broken_lines_and_open_tools_stay_visible(self):
        summary = execution.summarize([self.INIT, "{cut", "", "[1]", self.TOOL, self.SAID, result()])
        self.assertEqual((summary["unreadable"], summary["tools"]), (2, dict(started=1, finished=0)))
        self.assertEqual(execution.summarize([self.INIT, self.TOOL, self.DONE, result()])["tools"], dict(started=1, finished=1))
        codex = self.INIT.replace("agy", "codex")
        self.assertEqual(execution.summarize([codex, self.TOOL, result()])["tools"], dict(started=1, finished=None))


class Turns(unittest.TestCase):
    def rehearse(self, client, script="ok", **extra):
        self.rehearsal = execution.Rehearsal(client, self.enterContext(tempfile.TemporaryDirectory()), script, extra)
        (self.rehearsal.work / "CLAUDE.md").write_text("First line.\nLast line.\n")
        self.session, self.request = str(uuid.uuid4()), REQUEST[client]
        self.inspect = self.rehearsal.inspect
        self.assertIsNone(json.loads(self.command("binding", "--session", self.session)))
        return self.rehearsal

    def command(self, *args):
        """What agent_client.py itself says, in a process of its own."""
        return subprocess.run([sys.executable, str(execution.COMMAND), *args, "--cwd", str(self.rehearsal.work)],
                              cwd=self.rehearsal.work, env=self.rehearsal.env, capture_output=True, text=True, timeout=60).stdout

    def start(self, prompt="Do it."):
        return self.rehearsal.start(self.session, prompt, *self.request)

    def resume(self, thread, prompt="Go on."):
        return self.rehearsal.resume(self.session, thread, prompt, *self.request)

    def refused(self, call, *args, reason=""):
        """Refused, and no turn reached a client for it."""
        before = self.rehearsal.launches()
        with self.assertRaisesRegex(execution.HarnessError, reason):
            call(*args)
        self.assertEqual(self.rehearsal.launches(), before)

    def lifecycle(self, client):
        rehearsal = self.rehearse(client)
        self.assertEqual(self.inspect(self.session)["status"], "absent")
        self.refused(self.resume, "nobody", reason="is absent")  # a missing conversation never starts another one
        first = self.start().finish()
        self.assertEqual((first["outcome"], first["exit"], first["results"], first["unreadable"]), ("answered", 0, 1, 0), first["said"])
        self.assertTrue(first["reply"] and first["usage"]["output_tokens"])
        thread = first["thread"]
        told = json.loads(self.command("binding", "--session", self.session))
        self.assertEqual({k: told[k] for k in ("client", "thread", "attempts")}, dict(client=client, thread=thread, attempts=1))
        self.assertEqual({k: self.inspect(self.session)[k] for k in ("status", "client", "thread")},
                         dict(status="ready", client=client, thread=thread))
        self.refused(self.start, reason="is ready: a new conversation")
        self.refused(self.resume, str(uuid.uuid4()), reason="and not ready with")
        self.assertEqual((self.resume(thread).finish()["thread"], rehearsal.launches()), (thread, 2))
        # OpenCode isn't stopped here. Its worker misses about 1 of 100 stops and is then cut off after 10 seconds, which holds the
        # session (VF-NEW-lost-stop-of-an-offline-worker). Once that is repaired, it belongs here again.
        if stops := client != "opencode":
            rehearsal.script = "hold" if client in agent_client.OFFLINE_CLIENTS else "hang"
            waiting = self.resume(thread, "Wait.")
            self.assertTrue(waiting.saw(lambda event: event.get("subtype") == "init"))
            stopped = self.rehearsal.cancel(waiting)
            self.assertEqual((stopped["outcome"], stopped["results"], stopped["usage"] or None), ("cancelled", 1, stopped["usage"] or None))
            self.assertIsNotNone(waiting.process.returncode)
            rehearsal.script = "ok"
        after = self.resume(thread, "Carry on.").finish()
        self.assertEqual((after["outcome"], after["thread"], rehearsal.launches()), ("answered", thread, 3 + stops), after["said"])
        # The plan and the turn say the same about what was run.
        plan = harness_plan.propose(client, *self.request)["effective"]
        given = [json.loads(path.read_text()) for path in rehearsal.state.rglob("*.given.json")]
        self.assertEqual({(row["model"], row["effort"]) for row in given}, {(plan["model"], plan["effort"])})
        return thread

    @cost("tool")
    def test_codex_starts_resumes_stops_and_compacts_one_conversation(self):
        self.compacts(self.lifecycle("codex"))

    @cost("tool")
    def test_agy_starts_resumes_and_stops_one_conversation(self):
        self.lifecycle("agy")

    @cost("tool")
    def test_pi_starts_resumes_stops_and_compacts_one_conversation(self):
        self.compacts(self.lifecycle("pi"))

    @cost("tool")
    def test_opencode_starts_resumes_and_compacts_one_conversation(self):
        self.compacts(self.lifecycle("opencode"))

    def compacts(self, thread):
        compact = self.rehearsal.compact
        self.refused(compact, self.session, "another", reason="not ready with another")
        done = compact(self.session, thread)
        self.assertEqual((done["outcome"], done["compactions"], done["results"]), ("answered", 1, 1), done["said"])
        self.assertEqual((self.resume(thread).finish()["thread"], self.inspect(self.session)["status"]), (thread, "ready"))

    # guards: esc-950f3a695cb74196a88dea4d1cf83875
    @cost("tool")
    def test_a_lost_changed_or_damaged_binding_never_becomes_a_new_conversation(self):
        for client in ("codex", "agy", "pi"):
            with self.subTest(client):
                self.rehearse(client)
                thread = self.start().finish()["thread"]
                path = self.rehearsal.state / f"{self.session}.json"
                kept = path.read_text()
                path.write_text("{cut")
                self.assertEqual(self.inspect(self.session)["status"], "damaged")
                if client != "pi":  # the command that the loops use refuses it as well
                    self.assertEqual(self.command("run", "--client", client, "--session", self.session, "--model", self.request[0],
                                                  "--effort", self.request[1], "Go on."), "")
                self.refused(self.resume, thread, reason="is damaged")
                self.refused(self.start, reason="is damaged")
                path.write_text(json.dumps(dict(json.loads(kept), thread="another")))
                self.refused(self.resume, thread, reason="and not ready with")
                for open_turn in ({}, dict(status="pending"), dict(pending=dict(host=None))):  # no turn of this client to settle
                    path.write_text(json.dumps(dict(json.loads(kept), client="claude", **open_turn)))
                    self.assertEqual(self.inspect(self.session)["status"], "damaged")
                self.refused(self.resume, thread, reason="and not ready with")
                path.unlink()
                self.refused(self.resume, thread, reason="is absent|is damaged")
                path.write_text(kept)
                self.assertEqual(self.resume(thread).finish()["thread"], thread)
                self.assertEqual(self.rehearsal.launches(), 2)

    # guards: esc-493826d1720e4ec6a4b029efccdade39
    @cost("tool")
    def test_only_a_readable_first_turn_of_this_client_is_unsettled(self):
        self.rehearse("codex")
        first = self.rehearsal.state / "attempts" / self.session / "first-turn.json"
        first.parent.mkdir(parents=True)
        whole = dict(client="codex", attempts=1, attempt="001.jsonl", pending=dict(host=dict(pid=1), client=None))
        for data, status, client in ((whole, "unsettled", "codex"), (dict(whole, client="agy"), "damaged", "agy"), (dict(whole, pending={}), "damaged", None),
                                     ("{cut", "damaged", None), (None, "damaged", None)):
            with self.subTest(status=status, data=data):
                first.unlink(missing_ok=True)
                first.symlink_to("nowhere") if data is None else first.write_text(data if isinstance(data, str) else json.dumps(data))
                self.assertEqual(self.inspect(self.session), dict(status=status, client=client, thread=None, attempts=1 if client else None))
        first.unlink()
        self.assertEqual(self.inspect(self.session)["status"], "absent")
        path = self.rehearsal.state / f"{self.session}.json"
        for pending, status in ((whole["pending"], "unsettled"), ("text", "damaged"), ({}, "damaged"), (None, "ready")):
            with self.subTest(pending=pending):
                path.write_text(json.dumps(dict(client="codex", thread="t", attempts=1, pending=pending)))
                self.assertEqual(self.inspect(self.session)["status"], status)

    @cost("tool")
    def test_the_binding_is_checked_again_after_this_check(self):
        """It can change between the two. The command refuses then, and starts nothing."""
        for client in ("codex", "agy"):
            with self.subTest(client):
                self.rehearse(client)
                thread = self.start().finish()["thread"]
                path = self.rehearsal.state / f"{self.session}.json"
                ready = self.inspect(self.session)
                for text in (json.dumps(dict(json.loads(path.read_text()), thread="another")), None):
                    path.write_text(text) if text else path.unlink()
                    with patch.object(self.rehearsal, "inspect", return_value=ready):
                        late = self.resume(thread).finish()
                    self.assertEqual((late["outcome"], late["bound"], self.rehearsal.launches()), ("refused", False, 1), late)

    @cost("tool")
    def test_each_bad_ending_is_told_apart_and_keeps_the_conversation(self):
        for client in ("codex", "agy"):
            for script, outcome in (("fail", "failed"), ("truncated", "failed"), ("mismatch", "mismatched")):
                with self.subTest(client=client, script=script):
                    self.rehearse(client)
                    thread = self.start().finish()["thread"]
                    self.rehearsal.script = f"ok,{script}"
                    ended = self.resume(thread).finish()
                    self.assertEqual((ended["outcome"], ended["results"]), (outcome, 1), ended)
                    self.assertNotEqual(ended["exit"], 0)
                    self.assertEqual((self.inspect(self.session)["thread"], self.rehearsal.launches()), (thread, 2))
                    self.assertEqual(self.inspect(self.session)["status"], "ready")  # an end that was seen, good or bad

    @cost("tool")
    def test_a_finished_turn_that_the_host_missed_is_settled_without_another_launch(self):
        for client in ("pi", "opencode"):
            with self.subTest(client):
                self.rehearse(client)
                thread = self.start().finish()["thread"]
                path = self.rehearsal.state / f"{self.session}.json"
                turn = self.resume(thread)
                self.assertTrue(turn.saw(lambda event: event.get("subtype") == "init"))
                pending = path.read_bytes()
                self.assertEqual(json.loads(pending)["status"], "pending")
                self.assertEqual(turn.finish()["outcome"], "answered")
                path.write_bytes(pending)  # as if the host had died just before its last write
                self.assertEqual(self.inspect(self.session)["status"], "unsettled")
                self.refused(self.resume, thread, reason="is unsettled")
                recover = self.rehearsal.recover
                settled = recover(self.session)
                self.assertEqual((settled["status"], settled["recovered"], settled["thread"]), ("ready", True, thread))
                self.assertFalse(recover(self.session)["recovered"])
                self.assertEqual(self.rehearsal.launches(), 2)
                self.assertEqual(self.resume(thread).finish()["thread"], thread)

    @cost("tool")
    def test_a_turn_that_was_cut_off_with_its_host_stays_open_and_is_never_sent_again(self):
        for client in ("pi", "opencode"):
            with self.subTest(client):
                self.rehearse(client)
                thread = self.start().finish()["thread"]
                self.rehearsal.script = "hold"
                lost = self.resume(thread, "Wait.")
                self.assertTrue(lost.saw(lambda event: event.get("type") == "assistant"))
                os.killpg(lost.process.pid, signal.SIGKILL)  # the sandbox dies with it, before any receipt
                self.assertEqual(lost.finish()["outcome"], "incomplete")
                recover = self.rehearsal.recover
                self.refused(recover, self.session, reason="unconfirmed offline completion")
                self.refused(self.resume, thread, reason="is unsettled")
                self.refused(self.start, reason="is unsettled")

    # guards: esc-d18fa8e07f2142d9850329c91e4aa832 esc-93ed27acc9574302aed2c54f1705a722
    @cost("tool")
    def test_a_held_turn_of_an_offline_stand_in_works_until_it_is_stopped(self):
        for client in ("pi", "opencode"):
            with self.subTest(client):
                self.rehearse(client)
                thread = self.start().finish()["thread"]
                self.rehearsal.script = "hold"
                turn = self.resume(thread, "Wait.")
                self.assertTrue(turn.saw(lambda event: event.get("type") == "assistant"))
                time.sleep(1)  # as on a busy machine, where the stop comes late
                self.assertIsNone(turn.process.poll())
                if client == "opencode":  # its worker misses about 1 of 100 stops (VF-NEW-lost-stop-of-an-offline-worker)
                    os.killpg(turn.process.pid, signal.SIGKILL)
                    self.assertEqual(turn.finish()["outcome"], "incomplete")  # so it had not answered by then
                    continue
                self.assertEqual(turn.cancel()["outcome"], "cancelled")
                self.assertEqual(self.rehearsal.settle(self.session)["completion"]["outcome"], "cancelled")

    # guards: esc-8fb31e026f804e918f05b18816822b1a
    @cost("tool")
    def test_after_a_killed_host_the_conversation_waits_for_its_client_and_then_goes_on(self):
        for client in ("codex", "agy"):
            with self.subTest(client):
                self.rehearse(client)
                thread = self.start().finish()["thread"]
                ask = ("run", "--client", client, "--session", self.session, "--model", self.request[0], "--effort", self.request[1], "Go on.")
                recover = self.rehearsal.recover
                self.rehearsal.script = "hang"
                lost = self.resume(thread, "Wait.")
                self.addCleanup(self.end, lost)
                self.assertTrue(lost.saw(lambda event: event.get("subtype") == "init"))
                lost.process.kill()  # the host alone. Its client works on
                self.assertEqual(lost.finish()["outcome"], "incomplete")
                self.rehearsal.script = "ok"
                self.assertEqual(self.inspect(self.session)["status"], "unsettled")
                self.refused(self.resume, thread, reason="is unsettled")
                self.refused(recover, self.session, reason="its client, process [0-9]+, has not ended")
                self.assertEqual((self.command(*ask), self.rehearsal.launches()), ("", 2))  # what the loops run refuses too
                self.end(lost)
                if client == "codex":
                    self.assertEqual(recover(self.session), dict(status="ready", recovered=True, thread=thread))
                    self.assertEqual(self.rehearsal.launches(), 2)
                first, *_, last = map(json.loads, self.command(*ask).splitlines())  # a loop that starts again goes on by itself
                self.assertEqual((first["thread_id"], last["subtype"], self.rehearsal.launches()), (thread, "success", 3))
                self.assertIn(self.session, first["after_missed_end"])
                self.assertNotIn("after_missed_end", json.loads(self.command(*ask).splitlines()[0]))
                self.assertEqual(self.inspect(self.session)["status"], "ready")

    def end(self, attempt):
        """End what is left of a turn's processes, and wait until the system says so."""
        found = next((p for p in (self.rehearsal.state / f"{self.session}.json", self.rehearsal.state / "attempts" / self.session / "first-turn.json") if p.exists()), None)
        client = (json.loads(found.read_text()).get("pending") or {}).get("client") if found else None
        try:
            os.killpg(attempt.process.pid, signal.SIGKILL)
        except ProcessLookupError:
            return
        until(lambda: not client or processes.gone(client))

    @cost("tool")
    def test_a_first_turn_whose_end_was_seen_leaves_its_session_free(self):
        for client, script in (("codex", "not-logged-in"), ("codex", "silent"), ("agy", "silent")):
            with self.subTest(client, script=script):
                self.rehearse(client, f"{script},ok")
                turn = self.start()
                until(lambda: self.rehearsal.launches() == 1)
                ended = self.rehearsal.cancel(turn) if script == "silent" else turn.finish()
                self.assertEqual((ended["outcome"], ended["bound"]), ("cancelled" if script == "silent" else "signed-out", False))
                self.assertEqual(self.inspect(self.session)["status"], "absent")
                self.assertEqual(self.start().finish()["outcome"], "answered")

    # guards: esc-f8b1e6b78ea04a8384a470a42ee2d3e3
    @cost("tool")
    def test_a_host_killed_before_the_conversation_is_named_never_leads_to_a_second_client(self):
        for client in ("codex", "agy"):
            with self.subTest(client):
                self.rehearse(client, "silent,ok")
                ask = ("run", "--client", client, "--session", self.session, "--model", self.request[0], "--effort", self.request[1], "Go on.")
                recover = self.rehearsal.recover
                lost = self.start("Do it.")
                self.addCleanup(self.end, lost)
                until(lambda: self.rehearsal.launches() == 1, lost.process)
                lost.process.kill()  # the host alone. Its client has the text and has named nothing
                self.assertEqual((lost.finish()["outcome"], lost.lines), ("incomplete", []))
                self.assertEqual(self.inspect(self.session)["status"], "unsettled")
                self.refused(self.start, reason="is unsettled")
                self.refused(recover, self.session, reason="may still be running")
                self.assertEqual((self.command(*ask), self.rehearsal.launches()), ("", 1))
                self.end(lost)
                self.assertEqual((self.command(*ask), self.rehearsal.launches()), ("", 1))  # nobody knows what became of the text
                self.assertEqual(recover(self.session), dict(status="absent", recovered=True, thread=None))
                self.assertEqual((self.start().finish()["outcome"], self.rehearsal.launches()), ("answered", 2))
                self.assertEqual(self.inspect(self.session)["status"], "ready")

    @cost("tool")
    def test_a_client_is_recognized_by_its_error_output_or_its_arguments(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        wait = [sys.executable, "-c", "import time; time.sleep(60)"]
        with open(base / "001.stderr", "w") as errors:
            one = ends_with(self, subprocess.Popen(wait, stderr=errors))
        two = ends_with(self, subprocess.Popen([*wait, str(base / "002.last.md")]))
        found = [agent_client.in_sight(attempt and str(base / attempt)) for attempt in ("001.jsonl", "002.jsonl", "003.jsonl", None)]
        self.assertEqual(found, [one.pid, two.pid, None, None])
        one.kill()
        one.wait()
        self.assertIsNone(agent_client.in_sight(str(base / "001.jsonl")))

    # guards: esc-64b3da3c19ee40e2b984b3e2185ec8f2
    @cost("tool")
    def test_a_launcher_killed_while_it_starts_the_client_never_leads_to_a_second_client(self):
        """The launcher is really killed just before the start and just after it, on a first turn and on a later one."""
        names = [name for name, (point, _) in harness_rehearsal.CASES.items() if point in ("marked", "started")]
        cases = [(client, name) for client in ("codex", "agy") for name in names]
        self.assertEqual(len(cases), 8)
        with ThreadPoolExecutor(4) as pool:
            for row in pool.map(lambda case: harness_rehearsal.rehearse(*case), cases):
                with self.subTest(client=row["client"], case=row["case"]):
                    self.assertTrue(row["good"], row)
        self.rehearse("codex")  # and a turn that nobody kills leaves no mark
        self.assertEqual((self.start().finish()["outcome"], self.inspect(self.session)["status"]), ("answered", "ready"))

    @cost("tool")
    def test_of_two_commands_in_the_same_moment_one_starts_its_client(self):
        """Both launchers have looked at the session before either one takes it."""
        cases = [(client, name) for name in harness_rehearsal.AT_ONCE for client in harness_rehearsal.ONLY[name]]
        self.assertEqual(len(cases), 6)
        with ThreadPoolExecutor(6) as pool:
            for row in pool.map(lambda case: harness_rehearsal.rehearse(*case), cases):
                with self.subTest(client=row["client"], case=row["case"]):
                    self.assertTrue(row["good"], row)
        self.rehearse("codex")  # and one after the other, both are let through
        thread = self.start().finish()["thread"]
        self.assertEqual([self.resume(thread).finish()["outcome"] for _ in range(2)], ["answered"] * 2)

    @cost("tool")
    def test_a_compaction_holds_the_conversation_if_its_launcher_is_killed_and_not_if_it_is_stopped(self):
        with ThreadPoolExecutor(3) as pool:
            for row in pool.map(lambda name: harness_rehearsal.rehearse("codex", name), harness_rehearsal.COMPACTIONS):
                with self.subTest(row["case"]):
                    self.assertTrue(row["good"], row)
        self.rehearse("codex", CODEX_STANDIN_COMPACT="hang")
        thread = self.start().finish()["thread"]
        path = self.rehearsal.state / f"{self.session}.json"
        for number in (signal.SIGTERM, signal.SIGINT):
            with self.subTest(number):
                compaction = ends_with(self, subprocess.Popen(
                    [sys.executable, str(execution.COMMAND), "compact", "--client", "codex", "--session", self.session, "--cwd", str(self.rehearsal.work)],
                    cwd=self.rehearsal.work, env=self.rehearsal.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True))
                hanging = self.rehearsal.base / "codex-standin/hanging"
                until(hanging.exists, compaction)
                mark = json.loads(path.read_text())["pending"]
                self.assertFalse(processes.gone(mark["client"]))
                compaction.send_signal(number)
                self.assertNotEqual(compaction.wait(30), 0)
                self.assertTrue(processes.gone(mark["client"]))
                self.assertNotIn("pending", json.loads(path.read_text()))
                hanging.unlink()
        self.assertEqual(self.resume(thread).finish()["outcome"], "answered")

    @cost("tool")
    def test_the_stream_is_the_one_the_loops_read(self):
        def shape(lines):
            """Without what differs from run to run: IDs, times and paths."""
            return [(e["type"], e.get("subtype"), sorted(e), [b.get("type") for b in (e.get("message") or {}).get("content", [])])
                    for e in map(json.loads, lines)]
        for client in ("codex", "agy"):
            with self.subTest(client):
                self.rehearse(client)
                turn = self.start()
                summary = turn.finish()
                other = execution.Rehearsal(client, self.enterContext(tempfile.TemporaryDirectory()))
                self.rehearsal = other
                direct = self.command("run", "--client", client, "--session", self.session, "--model", self.request[0],
                                      "--effort", self.request[1], "Do it.").splitlines()
                self.assertEqual(shape(turn.lines), shape(direct))
                kept = other.base / "stream"
                kept.write_text("".join(turn.lines))
                results, reply = session_costs.turn_end(kept)
                self.assertEqual((len(results), reply), (summary["results"], summary["reply"]))

    @cost("tool")
    def test_checked_sources_are_not_called_rendered_instructions(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for client in agent_client.ADAPTERS:
            with self.subTest(client):
                rehearsal = self.rehearsal = execution.Rehearsal(client, base / client)
                verify = rehearsal.verify
                missing = verify()
                self.assertFalse(missing["complete"])
                self.assertEqual(missing["problems"], json.loads(self.command("instructions", "--client", client))["problems"])
                self.assertTrue(missing["problems"])
                self.assertEqual(missing["evidence"], "rendered" if client == "codex" else "sources")
                if client in ("codex", "claude", "pi"):
                    text = "".join(f"- A made-up rule of this folder, number {n}, long enough to be a marker.\n" for n in range(12))
                    (rehearsal.work / "CLAUDE.md").write_text(text)
                    self.assertIn("CLAUDE.md", " ".join(row["path"] for row in verify()["sources"]))
                    self.assertNotIn("made-up rule", json.dumps(verify()))
                self.assertEqual(rehearsal.launches(), 0)


if __name__ == "__main__":
    unittest.main()
