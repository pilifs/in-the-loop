"""Record the agent turn events of a launch. The clients are made up, the journal is a dictionary, and nothing is started."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "llm-dlc/tools")]

from factory.briefs import session_costs  # noqa: E402
from factory.clients import agent_client, managed_worker, turn_recording  # noqa: E402
from factory.clients.turn_recording import itl_turns  # noqa: E402
import claude_events  # noqa: E402
import client_events  # noqa: E402

SESSION, THREAD = "11111111-2222-4333-8444-555555555555", "99999999-2222-4333-8444-555555555555"
SECRET = "made-up words of an agent"


class Journal:
    """What `itl events` keeps, and how it refuses."""

    def __init__(self):
        self.rows, self.calls, self.fails = {}, 0, ()

    def append_batches(self, rows):
        self.calls += 1
        if self.calls in self.fails:
            raise TimeoutError("made-up")
        for row in json.loads(json.dumps(rows)):
            ident = itl_turns.identity(row["source"], row["key"])
            if self.rows.setdefault(ident, {**row, "id": ident}) != {**row, "id": ident}:
                raise ValueError("conflicting occurrence")

    def append(self, rows):
        """Today's record of a turn, which goes beside."""

    def lookup(self, ids):
        return {ident: self.rows[ident] for ident in ids if ident in self.rows}

    def report(self):
        return itl_turns.explain(self.rows.values())


def codex(*events, usage=100, end=True):
    yield {"type": "thread.started", "thread_id": THREAD}
    for event in events:
        yield event() if callable(event) else event
    if end:
        yield {"type": "turn.completed", "usage": {"input_tokens": usage, "cached_input_tokens": 0, "output_tokens": 5}}


def item(kind, ident="1"):
    return {"type": "item." + kind, "item": {"id": ident, "type": "command_execution", "command": SECRET, "exit_code": 0, "status": "completed"}}


def agy(*_, usage=100, end=True):
    yield {"event": "init", "conversation_id": THREAD, "init": {}}
    if end:
        yield {"event": "result", "result": {"conversation_id": THREAD, "status": "SUCCESS", "response": "ok",
                                             "usage": {"input_tokens": usage, "output_tokens": 5}}}


class Killed(BaseException):
    """The host goes, and nothing of it runs any more."""


class Base(unittest.TestCase):
    def setUp(self):
        self.cwd = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.state = self.cwd / "state"
        self.journal = Journal()
        self.enterContext(mock.patch.object(turn_recording.itl_events, "Events", return_value=self.journal))
        self.enterContext(mock.patch.object(agent_client, "after_turn"))
        self.enterContext(mock.patch.object(agent_client, "root_of", return_value=self.cwd))
        self.enterContext(mock.patch.object(agent_client.agy_client, "after_turn_agy"))
        self.enterContext(mock.patch.object(agent_client.signal, "signal"))
        self.enterContext(mock.patch.dict(os.environ, {
            "PATH": os.defpath, "HOME": str(self.cwd), "XDG_CACHE_HOME": str(self.cwd / "cache"), "CODEX_HOME": str(self.cwd / "codex"),
            "AGENT_CLIENT_STATE": str(self.state), "ITL_EVENT_CLI": "/made-up/itl", "ITL_AGENT_TURNS": "codex,agy,claude,pi"}, clear=True))

    def turn(self, events, client="codex", code=0):
        """One turn through the launcher, whose client says EVENTS. Returns its exit status, output and errors."""
        def start(argv, **more):
            self.child_env = more["env"]
            return SimpleNamespace(stdout=(json.dumps(e) + "\n" for e in events), pid=os.getpid(), wait=lambda: code, terminate=lambda: None)
        out, err = io.StringIO(), io.StringIO()
        with (mock.patch.object(agent_client.subprocess, "Popen", side_effect=start), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err)):
            code = agent_client.main(["run", "--client", client, "--session", SESSION, "--model", "claude-opus-5-6", "--effort", "high",
                                      "--cwd", str(self.cwd), "Go on."])
        return code, out.getvalue(), err.getvalue()

    def killed(self, *events, client="codex"):
        def kill():
            raise Killed
        with self.assertRaises(Killed):
            self.turn((codex if client == "codex" else agy)(*events, kill), client)
        self.enterContext(mock.patch.object(agent_client.processes, "gone", return_value=True))

    def log(self, *compacted):
        """Codex's own log of the thread, with a compaction at each of these times."""
        path = self.cwd / f"codex/sessions/2027/01/01/rollout-{THREAD}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as f:
            for at in compacted:
                f.write(json.dumps({"type": "compacted", "timestamp": at, "payload": {"message": SECRET}}) + "\n")

    def notes(self):
        return list((self.state / "turn-events").glob("*/*"))


class Launcher(Base):
    def test_it_is_off_and_then_everything_printed_and_kept_is_the_same(self):
        def plain(said):
            return re.sub(r'"duration_ms": \d+|\d{3}-\d{8}T\d{6}Z-\d+', "", said)
        for client, stream in (("codex", codex), ("agy", agy)):
            kept = []
            for switch in (None, "claude", f"claude,{client}"):
                os.environ.pop("ITL_AGENT_TURNS", None)
                if switch:
                    os.environ["ITL_AGENT_TURNS"] = switch
                code, out, err = self.turn(stream(), client)
                self.assertNotIn("ITL_AGENT_TURNS", self.child_env)
                kept.append((code, plain(out), err, bool(self.journal.rows), (self.state / "turn-events").exists()))
                (self.state / f"{SESSION}.json").unlink()
            self.assertEqual(kept[0][0], 0)
            self.assertEqual(kept[0], kept[1])
            self.assertEqual(kept[2], (*kept[0][:3], True, True))
            self.assertEqual(kept[0][3:], (False, False))
            self.journal.rows.clear()
            (self.state / f"turn-events/{SESSION}").rmdir()
            (self.state / "turn-events").rmdir()

    def test_a_turn_is_reserved_first_and_keeps_its_end_and_no_words(self):
        seen = []
        def look():
            seen.extend(row["kind"] for row in self.journal.rows.values())
            return item("started")
        self.log()
        with mock.patch.object(agent_client.TurnLog, "measure", return_value=(0.25, None)):
            self.assertEqual(self.turn(codex(look, item("completed")))[0], 0)
        self.assertEqual(seen, ["TurnReserved", "TurnLaunched", "ConversationBound"])
        attempt, = self.journal.report()["attempts"]
        self.assertEqual((attempt["end"], attempt["outcome"], attempt["conversation"], attempt["partial"], attempt["notObserved"]),
                         ("confirmed", "answered", THREAD, False, []))
        self.assertEqual((attempt["cost"]["usd"], attempt["compactions"], [t["outcome"] for t in attempt["tools"]]), ("0.25", 0, ["completed"]))
        self.assertTrue(all(row["occurred"] for row in self.journal.rows.values()))
        said = json.dumps(list(self.journal.rows.values()))
        for word in (SECRET, "Go on.", str(self.cwd)):
            self.assertNotIn(word, said)
        self.assertEqual(self.notes(), [])

    def test_a_client_that_cannot_start_has_an_end_as_well(self):
        with (mock.patch.object(agent_client.subprocess, "Popen", side_effect=FileNotFoundError(2, "no such file")),
              contextlib.redirect_stderr(io.StringIO())):
            agent_client.main(["run", "--client", "codex", "--session", SESSION, "--model", "claude-opus-5-6", "--effort", "high",
                               "--cwd", str(self.cwd), "Go on."])
        attempt, = self.journal.report()["attempts"]
        self.assertEqual((attempt["launched"], attempt["outcome"], self.notes()), (False, "not-started", []))

    def test_a_compaction_comes_from_codexs_own_log_and_without_it_nobody_knows(self):
        self.log("2000-01-01T00:00:00Z")
        self.turn(codex(lambda: (self.log("2999-01-01T00:00:00Z"), item("started"))[1]))
        first, = self.journal.report()["attempts"]
        self.assertEqual((first["compactions"], first["partial"]), (1, False))
        (self.cwd / f"codex/sessions/2027/01/01/rollout-{THREAD}.jsonl").unlink()
        self.turn(codex())
        self.assertTrue(self.journal.report()["attempts"][1]["partial"])

    def test_the_next_turn_records_a_killed_one_whole_and_its_end_as_missed(self):
        self.log()
        # Nothing after the binding had reached the journal. The compaction is in Codex's log alone.
        self.killed(item("started"), item("completed"), item("started", "2"), lambda: (self.log("2999-01-01T00:00:00Z"), {"type": "other"})[1])
        self.assertEqual(len(self.notes()), 1)
        self.journal.rows = {k: row for k, row in self.journal.rows.items() if row["kind"] != "ContextCompacted"}
        self.turn(codex(usage=300))
        lost, after = self.journal.report()["attempts"]
        self.assertEqual((lost["end"], lost["partial"], lost["compactions"], [t["outcome"] for t in lost["tools"]]), ("missed", False, 1, ["completed", None]))
        self.assertEqual((after["end"], after["used"]["tokens"]["input"], after["used"]["covers"]),
                         ("confirmed", 300, [lost["attempt"], after["attempt"]]))
        self.assertEqual((self.journal.report()["gaps"], self.notes()), ([], []))

    def test_a_turn_whose_client_was_never_noted_records_nothing_more_until_somebody_settled_it(self):
        """Its launcher was killed just after the start, so nobody knows if that client runs (agent_client.unnoted)."""
        known = agent_client.processes.identity

        def identity(pid=None):
            if pid:
                raise Killed
            return known()
        for client, stream in (("codex", codex), ("agy", agy)):
            with self.subTest(client), contextlib.ExitStack() as patched:
                with mock.patch.object(agent_client.processes, "identity", identity), self.assertRaises(Killed):
                    self.turn(stream(), client)
                patched.enter_context(mock.patch.object(agent_client.processes, "gone", return_value=True))
                patched.enter_context(mock.patch.object(agent_client, "in_sight", return_value=None))
                kept, notes = dict(self.journal.rows), self.notes()
                self.assertEqual(([row["kind"] for row in kept.values()], len(notes)), (["TurnReserved"], 1))
                self.assertEqual(self.turn(stream(), client)[0], 2)
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(agent_client.main(["reconcile", "--client", client, "--session", SESSION, "--cwd", str(self.cwd), "--no-client-runs"]), 0)
                self.assertEqual((self.journal.rows, self.notes()), (kept, notes))
                self.assertEqual(self.turn(stream(), client)[0], 0)
                lost, after = self.journal.report()["attempts"]
                self.assertEqual((lost["end"], lost["outcome"], lost["partial"], after["end"], self.notes()), ("missed", "unknown", True, "confirmed", []))
                self.journal.rows.clear()
                shutil.rmtree(self.state)  # an attempt of the same second and process has the same name

    def test_only_the_part_of_the_log_that_a_killed_turn_wrote_is_counted(self):
        """A compaction can be as old as the second in which the turn began, and a later turn writes into the same log."""
        self.log(agent_client.now())
        self.turn(codex())
        self.log(agent_client.now()[:-1] + ".001Z")
        self.killed(item("started"))
        self.turn(codex())
        lost = self.journal.report()["attempts"][1]
        self.assertEqual((lost["end"], lost["compactions"], lost["partial"]), ("missed", 0, False))
        self.killed(item("started"))
        with mock.patch.dict(os.environ, ITL_AGENT_TURNS=""):
            self.turn(codex())
        self.log("2999-01-01T00:00:00Z")
        self.turn(codex())
        lost = self.journal.report()["attempts"][3]
        self.assertEqual((lost["end"], lost["compactions"], lost["partial"]), ("missed", 0, True))

    def test_a_turn_whose_host_may_still_run_is_left_alone(self):
        folder = self.state / "turn-events" / SESSION
        folder.mkdir(parents=True)
        note = folder / "other.json"
        note.write_text(json.dumps(dict(client="codex", attempt="other", stream=None, host=agent_client.processes.identity())))
        self.turn(codex())
        self.assertEqual((self.notes(), len(self.journal.report()["attempts"])), ([note], 1))

    # guards: esc-d89f90021bc44fb793cd452f0bf40df0
    def test_a_journal_that_fails_changes_no_turn_and_the_next_one_fills_the_gap(self):
        self.log()
        whole = self.turn(codex(item("started"), item("completed")))
        for broken in (2, 3, 4):  # at the launch, at the binding and at the end
            # Reset the binding and the attempt files together. Otherwise a previous
            # attempt 002 can look like a turn between this case's 001 and 002.
            state = self.cwd / f"failure-{broken}"
            with (self.subTest(broken), mock.patch.object(self, "state", state),
                  mock.patch.dict(os.environ, AGENT_CLIENT_STATE=str(state))):
                self.journal.rows, self.journal.calls, self.journal.fails = {}, 0, (broken,)
                code, out, err = self.turn(codex(item("started"), item("completed")))
                self.assertEqual((code, len(out.splitlines())), (0, len(whole[1].splitlines())))
                self.assertEqual(err, "agent turn events unavailable, continuing client\n")
                self.assertEqual(self.journal.report()["attempts"][0]["end"], "open")
                self.turn(codex(usage=200))
                first, second = self.journal.report()["attempts"]
                self.assertEqual((first["end"], first["outcome"], first["partial"], [t["outcome"] for t in first["tools"]]),
                                 ("confirmed", "answered", False, ["completed"]))
                self.assertEqual((second["used"]["tokens"]["input"], self.notes()), (100, []))

    def test_what_cannot_be_found_again_is_marked_as_missing(self):
        def changed(path):
            path.write_text(path.read_text().replace(THREAD, SESSION))
        for name, hurt in (("gone", Path.unlink), ("another", changed)):
            with self.subTest(name):
                self.killed(item("started"))
                hurt(next((self.state / "attempts" / SESSION).glob("*.jsonl")))
                self.turn(codex())
                lost = self.journal.report()["attempts"][0]
                self.assertEqual((lost["end"], lost["partial"], lost["conversation"], self.notes()), ("missed", True, THREAD, []))
                self.journal.rows.clear()
                (self.state / f"{SESSION}.json").unlink()

    def test_an_end_that_is_there_already_is_not_recorded_twice_and_a_bad_note_goes(self):
        self.turn(codex())
        before, attempt = dict(self.journal.rows), self.journal.report()["attempts"][0]["attempt"]
        turn_recording.complete(self.journal, "codex", attempt, [], None, lambda *_: None)
        self.assertEqual(self.journal.rows, before)
        folder = self.state / "turn-events" / SESSION
        (folder / "bad.json").write_text(json.dumps(dict(client="codex", attempt="bad", stream=None, end=dict(code=0), host={})))
        with mock.patch.object(turn_recording, "complete", side_effect=ValueError("made-up")):
            for _ in range(turn_recording.TRIES):
                self.assertEqual(len(self.notes()), 1)
                self.assertEqual(self.turn(codex())[0], 0)
        self.assertEqual((self.notes(), len(self.journal.report()["attempts"])), ([], 1 + turn_recording.TRIES))


class ClaudeCode(Base):
    """The loop runs this client itself and keeps its stream."""

    def launch(self, attempt, resume=False, error=SystemExit):
        argv = ["claude", "-p", "Go on.", "--resume" if resume else "--session-id", SESSION, "--model", "claude-opus-5-6", "--effort", "high"]
        recording = SimpleNamespace(attempt=attempt, failed=lambda: None)
        with (mock.patch("client_events.Recording", return_value=recording), mock.patch.dict(os.environ, ITL_EVENT_INVOCATION=attempt),
              mock.patch.object(claude_events.signal, "signal"), mock.patch.object(claude_events.Path, "cwd", return_value=self.cwd),
              mock.patch("os.execvp", side_effect=error), contextlib.redirect_stderr(io.StringIO())):
            try:
                claude_events.launch("3", "cycle", argv)
            except SystemExit:
                pass
            self.assertNotIn("ITL_AGENT_TURNS", os.environ)

    def settle(self, attempt, status, *events, own=None, observed=True):
        """The loop's display has recorded that the turn's own cost is OWN. ITL has OBSERVED the same bytes, or others, or none (None)."""
        stream = self.cwd / "turn.jsonl"
        stream.write_text("".join(json.dumps({"session_id": SESSION, **event}) + "\n" for event in events))
        if own is not None:
            result = json.loads(stream.read_text().splitlines()[-1])
            row = dict(kind="cycle", schema=session_costs.SCHEMA, key=session_costs.key_of(result, "cycle", "3"), turnUsd=own)
            session_costs.append(session_costs.ledger_path(".", SESSION), row)
        selection, seen = (itl_turns.identity(source, key) for source, key in ((client_events.CLAUDE, attempt + "/selection"), (client_events.STREAM, attempt)))
        rows = {selection: dict(kind="ContextSelected", version=1, inputs=[attempt], data=dict(invocation=attempt, attempt=attempt, session=SESSION, promptSha256="0" * 64))}
        if observed is not None:
            rows[seen] = dict(source=client_events.STREAM, kind="TurnObserved", version=1, key=attempt, inputs=[attempt], stdout=attempt,
                              data=dict(basis="stdout", outcome="completed", sha256=hashlib.sha256(stream.read_bytes() if observed else b"other").hexdigest()))
        history = mock.Mock(wraps=self.journal)
        history.lookup.side_effect = lambda ids: self.journal.lookup(ids) | {i: rows[i] for i in ids if i in rows}
        with (mock.patch.object(claude_events.Path, "cwd", return_value=self.cwd), contextlib.redirect_stderr(io.StringIO()),
              contextlib.nullcontext() if observed else self.assertRaises(ValueError)):
            claude_events.close(history, attempt, status, stream)

    def test_a_turn_is_reserved_at_its_launch_and_told_from_the_kept_stream(self):
        self.launch("a" * 32)
        self.assertEqual([row["kind"] for row in self.journal.rows.values()], ["TurnReserved"])
        init, done = dict(type="system", subtype="init"), dict(type="result", subtype="success", usage=dict(
            input_tokens=10, cache_creation_input_tokens=5, cache_read_input_tokens=70, output_tokens=3), total_cost_usd=7.5)
        self.settle("a" * 32, 0, init, done, own=0.5)
        self.launch("b" * 32, resume=True)
        self.settle("b" * 32, 143, init)
        first, second = self.journal.report()["attempts"]
        self.assertEqual((first["number"], first["end"], first["outcome"], first["basis"], first["resumed"]), (3, "confirmed", "answered", "client", False))
        self.assertEqual((first["used"]["tokens"], first["cost"]["usd"], first["cost"]["basis"]),
                         (dict(input=15, cache_read=70, cache_write=5, output=3), "0.5", "client"))
        self.assertIsNone(second["cost"])
        self.assertEqual((second["outcome"], second["exit"], second["resumed"], second["partial"], self.notes()), ("cancelled", 143, True, False, []))

    def test_a_stream_that_itl_did_not_observe_for_this_turn_says_nothing_about_it(self):
        """The loop writes each turn into the same file, so an old answer can still be there."""
        init, done = dict(type="system", subtype="init"), dict(type="result", subtype="success", usage=dict(output_tokens=3))
        for attempt, observed in (("a" * 32, False), ("b" * 32, None)):
            self.launch(attempt)
            self.settle(attempt, 0, init, done, own=0.5, observed=observed)
        for attempt in self.journal.report()["attempts"]:
            self.assertEqual((attempt["end"], attempt["partial"], attempt["used"], attempt["cost"]), ("missed", True, None, None))
        self.assertEqual(self.notes(), [])

    def test_a_confirmed_turn_is_recorded_later_if_the_journal_fails(self):
        self.launch("a" * 32)
        self.journal.fails = (self.journal.calls + 1,)
        done = dict(type="result", subtype="success", usage=dict(input_tokens=1, cache_creation_input_tokens=0, output_tokens=3), result=SECRET)
        self.settle("a" * 32, 0, dict(type="system", subtype="init"), dict(done, subtype="error", parent_tool_use_id="child"), done, done, own=2.5)
        note, = self.notes()
        self.assertNotIn(SECRET, note.read_text())
        self.assertEqual(self.journal.report()["attempts"][0]["end"], "open")
        self.launch("b" * 32)
        first = self.journal.report()["attempts"][0]
        self.assertEqual((first["end"], first["outcome"], first["cost"]["usd"], first["partial"]), ("confirmed", "answered", "2.5", False))
        self.assertFalse(note.exists())

    def test_a_second_part_without_a_result_leaves_the_end_and_the_numbers_open(self):
        init = dict(type="system", subtype="init")
        done = dict(type="result", subtype="success", usage=dict(input_tokens=1, cache_creation_input_tokens=0, output_tokens=3))
        self.launch("a" * 32)
        self.settle("a" * 32, 143, init, done, init, own=0.5)
        self.launch("b" * 32)
        self.settle("b" * 32, 0, init, done, init, done, own=0.5)
        cut, whole = self.journal.report()["attempts"]
        self.assertEqual((cut["outcome"], cut["basis"], cut["used"]["tokens"], cut["cost"]), ("cancelled", "host", {}, None))
        self.assertEqual((whole["outcome"], whole["basis"], whole["used"]["tokens"]), ("answered", "client", {}))

    def test_a_turn_that_nobody_confirmed_is_missed_and_one_that_never_ran_says_so(self):
        self.launch("a" * 32)
        with mock.patch.object(agent_client.processes, "gone", return_value=True):
            self.launch("b" * 32, resume=True, error=FileNotFoundError())
        lost, never = self.journal.report()["attempts"]
        self.assertEqual((lost["end"], lost["partial"], never["outcome"], self.notes()), ("missed", True, "not-started", []))

    def test_without_the_switch_nothing_is_reserved_or_settled(self):
        os.environ["ITL_AGENT_TURNS"] = "codex"
        self.launch("a" * 32)
        self.settle("a" * 32, 0, dict(type="system", subtype="init"))
        self.assertEqual((self.journal.rows, (self.state / "turn-events").exists()), ({}, False))


class OfflineWorker(Base):
    def run_worker(self, *rows, stream="001.jsonl"):
        """One fresh turn of a worker whose sandbox says ROWS. Its private store is left out."""
        worker = managed_worker
        args = SimpleNamespace(session=SESSION, client="pi", command="run", model="fixture/local", effort="low", skill=[], sandbox="auto",
                               offline_commands="ok,ok", archive=None, compact_at=None, timeout=5, require_thread=False)
        def exchange(argv, request, timeout):
            for row in rows:
                yield {"reservation": request["reservation"], "sha256": worker.sha256(b"Go on."), **row}
        kept = []
        with (mock.patch.multiple(worker, instructions=lambda *_: dict(problems=[], sources=[dict(sha256="0" * 64)]), build_of=lambda *_: {},
                                  command_for=lambda *_: [], exchange=exchange, admit_first=mock.Mock(), release_after_error=mock.Mock()),
              mock.patch.object(worker.shutil, "which", return_value="/made-up/bwrap"),
              mock.patch("factory.clients.offline_transcript.result_fields", return_value=dict(
                  usage=dict(input_tokens=7, cache_creation_input_tokens=0, output_tokens=2), total_cost_usd=None, turn_cost_usd=None,
                  tool_results=[dict(status="completed", exit_code=0)])), contextlib.redirect_stderr(io.StringIO())):
            code = worker.run(args, self.cwd, self.state, "Go on.", emit=kept.append, observer=lambda *_, **__: lambda *_: None,
                              teller=agent_client.turn_teller, resume=lambda *_: None, attempt_path=lambda *_: self.cwd / stream, now=lambda: "now")
        return code, kept

    def test_a_worker_that_fails_keeps_the_results_of_its_tools(self):
        calls = [dict(kind="tool", id=digit * 64) for digit in "ab"]
        code, kept = self.run_worker(dict(kind="prepared"), dict(kind="submitted", operation="prompt"), *calls,
                                     dict(kind="error", subtype="error_provider", reason="made-up"))
        self.assertEqual((code, kept[-1]["subtype"]), (1, "error_provider"))
        attempt, = self.journal.report()["attempts"]
        self.assertEqual((attempt["client"], attempt["end"], attempt["outcome"], attempt["basis"]), ("pi", "confirmed", "failed", "client"))
        self.assertEqual([(t["outcome"], t["exit"]) for t in attempt["tools"]], [("completed", 0), (None, None)])
        self.assertEqual((attempt["used"]["tokens"], self.notes()), (dict(input=7, cache_write=0, output=2), []))

    def test_a_worker_that_sent_nothing_was_not_started(self):
        self.assertEqual(self.run_worker(dict(kind="error", subtype="error_no_run", reason="made-up"))[0], 1)
        attempt, = self.journal.report()["attempts"]
        self.assertEqual((attempt["launched"], attempt["outcome"], self.journal.report()["gaps"], self.notes()), (False, "not-started", [], []))


if __name__ == "__main__":
    unittest.main()
