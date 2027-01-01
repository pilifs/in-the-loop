"""What the records of an interrupted turn prove. Every record here is made up, and no client is started."""
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import uuid

from engine.python import itl_plugins
from factory.base import processes
from factory.clients import agent_client, harness_decision, harness_execution as execution, harness_rehearsal, offline_transcript, turn_ledger
from factory.clients.turn_ledger import Ledger, LedgerError, evidence, judge

THREAD = "11111111-2222-4333-8444-555555555555"
GONE = dict(processes.identity(), boot="another boot")  # a process of a machine that was started again since
ENDED = dict(processes.identity(), started=processes.identity()["started"] - 1)  # one that ended since the machine was started


class Disposable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = itl_plugins.load(execution.ROOT)

    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.session = str(uuid.uuid4())

    def rehearse(self, client="codex"):
        made = execution.Rehearsal(client, self.base / client, catalog=self.catalog)
        self.state, self.request = made.state, harness_rehearsal.request(client)
        self.plan = harness_decision.freeze(client, *self.request, catalog=self.catalog)["plan"]
        return made

    def intent(self, rehearsal, prompt="Do it.", thread=None, turn=None):
        """A host that wrote its intent and died."""
        with patch.object(execution, "Attempt", side_effect=SystemExit), self.assertRaises(SystemExit):
            if thread:
                rehearsal.resume(self.session, thread, prompt, *self.request, turn=turn)
            else:
                rehearsal.start(self.session, prompt, *self.request, turn=turn)
        found = rehearsal.ledger(self.session).open()
        self.plan = found["decision"]["plan"]
        return found

    def given(self, prompt="Do it.", number=1, **more):
        folder = self.state / "attempts" / self.session
        folder.mkdir(parents=True, exist_ok=True)
        attempt = folder / f"{number:03d}-x.jsonl"
        plan = self.plan["effective"]
        given = dict(prompt=dict(sha256=turn_ledger.sha256(prompt)), model=plan["model"], effort=plan["effort"], resumed=None)
        attempt.with_suffix(".given.json").write_text(json.dumps(given | more))
        return attempt

    def bind(self, **fields):
        self.state.joinpath(f"{self.session}.json").write_text(json.dumps(dict(client="codex", thread=THREAD, attempts=1) | fields))


class TheLedger(Disposable):
    def reserve(self, ledger, turn=None, prompt="Do it.", client="codex", thread=None, effort="high"):
        return ledger.reserve(client=client, operation="resume" if thread else "fresh", thread=thread, prompt=prompt,
                              decision=dict(call=dict(request=effort)), state=self.base, turn=turn)

    def closed(self, ledger, intent, state, thread=None):
        ledger.add("closed", intent["id"], state=state, turn=intent["turn"], thread=thread, answer=None, trace=[])

    def test_only_a_proven_unsent_turn_is_asked_again(self):
        for state in ("settled", "missed", "unsent"):
            ledger = Ledger(self.base, state)
            first = self.reserve(ledger)
            with self.assertRaisesRegex(LedgerError, "is not settled"):
                self.reserve(ledger)
            self.closed(ledger, first, state)
            self.assertIsNone(ledger.open())
            if state == "unsent":
                for other in (dict(prompt="Do more."), dict(client="agy"), dict(thread=THREAD), dict(effort="low")):
                    with self.assertRaisesRegex(LedgerError, "was another request"):
                        self.reserve(ledger, first["turn"], **other)
                again = self.reserve(ledger, first["turn"])
                self.assertEqual((again["turn"], again["id"] == first["id"]), (first["turn"], False))
                self.closed(ledger, again, "settled")
            with self.assertRaisesRegex(LedgerError, "never sent again"):
                self.reserve(ledger, first["turn"])
            self.assertNotEqual(self.reserve(ledger)["turn"], first["turn"])
            self.assertNotIn("Do it.", ledger.path.read_text())

    def test_a_row_that_was_cut_off_never_counted_and_any_other_damage_holds_the_session(self):
        ledger = Ledger(self.base, "s")
        first = self.reserve(ledger)
        whole = ledger.path.read_bytes()
        for cut in (b"{", whole[:-1], "ü".encode()[:1], b"x" * 5000):
            ledger.path.write_bytes(whole + cut)
            self.assertEqual(ledger.open()["id"], first["id"])
            self.closed(ledger, first, "unsent")
            self.assertEqual([row["row"] for row in ledger.rows()], ["intent", "closed"])
        for damaged in (b"{\n" + whole, b"[]\n", b'{"schema": "other"}\n', whole.replace(b"intent", b"strange")):
            ledger.path.write_bytes(damaged)
            for operation in (ledger.open, lambda: self.reserve(ledger)):
                with self.assertRaisesRegex(LedgerError, "is damaged"):
                    operation()
            self.assertEqual(ledger.path.read_bytes(), damaged)
        ledger.path.unlink()
        ledger.path.symlink_to("nowhere")
        with self.assertRaisesRegex(LedgerError, "is damaged"):
            ledger.open()

    def test_the_launcher_keeps_the_claim_after_its_host_has_gone(self):
        ledger = Ledger(self.base, "s")
        with ledger.claim(passed_on=True) as claim:
            with self.assertRaisesRegex(LedgerError, "is in use"), ledger.claim():
                pass
            launcher = execution.Attempt(["/usr/bin/sleep", "30"], self.base, {}, claim)
        with self.assertRaisesRegex(LedgerError, "is in use"), ledger.claim():
            pass
        os.killpg(launcher.process.pid, signal.SIGKILL)
        launcher.finish()
        with ledger.claim():
            pass

    # guards: esc-1980461bca434515a03dd9b577f6b42c
    def test_a_copy_of_the_lock_in_another_process_holds_nothing_once_it_is_given_up(self):
        ledger = Ledger(self.base, "s")
        with ledger.claim() as claim:
            self.addCleanup(os.close, os.dup(claim))  # as a process that another thread is starting has it for a moment
        with ledger.claim():
            pass


class TheProof(Disposable):
    def test_what_is_not_proven_is_never_called_unsent_or_settled(self):
        nothing = dict(client="codex", held=False, damaged=None, attempt=None, handed=False, mark=None, end=None)
        seen = dict(exit=0, good=True)
        for change, state in ((dict(), "unsent"), (dict(held=True, end=seen), "running"), (dict(damaged="binding", end=seen), "damaged"),
                              (dict(mark="alive", handed=True), "running"), (dict(mark="alive"), "running"), (dict(mark="gone"), "uncertain"),
                              (dict(mark="gone", handed=True), "uncertain"), (dict(mark=turn_ledger.UNNAMED, handed=True), "uncertain"),
                              (dict(handed=True), "uncertain"), (dict(handed=True, end=seen), "settled"), (dict(handed=True, end="missed"), "missed")):
            with self.subTest(change):
                self.assertEqual(judge(nothing | change)[0], state)

    def test_each_step_of_the_launcher_leaves_its_proof(self):
        """The files of one first turn of Codex in the order in which agent_client.launch and its caller write them."""
        intent, first = self.intent(self.rehearse()), None
        def state():
            return judge(evidence(self.state, self.session, intent))[0]
        self.assertEqual(state(), "unsent")
        attempt = self.given()
        first = attempt.with_name("first-turn.json")
        self.assertEqual(state(), "unsent")
        def mark(client, host=GONE):
            first.write_text(json.dumps(dict(client="codex", attempts=1, attempt=str(attempt), pending=dict(host=host, client=client))))
        mark(None)
        self.assertEqual(state(), "uncertain")  # from here on a missing file is no proof. It can be lost
        mark(GONE)
        self.assertEqual(state(), "uncertain")
        attempt.with_suffix(".stderr").touch()
        mark(None)
        self.assertEqual(state(), "uncertain")
        for client in ("starting", None):  # None was written until 2027-01-01
            mark(client, ENDED)
            self.assertEqual(judge(evidence(self.state, self.session, intent)), ("uncertain", "its client was being started, and nobody knows if it runs"))
            mark(client)  # the machine was started again since, so that client has ended
            self.assertEqual(judge(evidence(self.state, self.session, intent)), ("uncertain", "it may have arrived, and no end is on record"))
            mark(client, processes.identity())
            self.assertEqual(state(), "running")
        mark(processes.identity())
        self.assertEqual(state(), "running")
        mark(GONE)
        self.assertEqual(state(), "uncertain")
        attempt.touch()
        self.assertEqual(state(), "uncertain")
        kept = first.read_text()
        first.unlink()  # the launcher saw an end, and the client had named no conversation
        self.assertEqual(state(), "settled")
        attempt.write_text(json.dumps(dict(type="thread.started", thread_id=THREAD)) + "\n")  # it had named one, which was bound
        self.assertEqual(state(), "damaged")
        attempt.unlink()  # or it could not start the client at all. A lost stream looks the same
        self.assertEqual(state(), "damaged")
        attempt.with_name(f"{attempt.stem}.missed.json").write_text(kept)
        self.assertEqual(state(), "missed")
        attempt.touch()
        self.assertEqual(state(), "missed")

    def test_a_bound_turn_is_told_from_the_one_before_and_after_it(self):
        rehearsal = self.rehearse()
        old = self.given("Before.")
        self.bind(attempt=str(old), last=dict(ended="t", exit=0, result=True))
        intent = self.intent(rehearsal, "Go on.", THREAD)
        attempt = self.given("Go on.", 2, resumed=THREAD)
        def found(**fields):
            self.bind(**dict(attempts=2) | fields)
            return judge(evidence(self.state, self.session, intent))[0]
        self.assertEqual(found(attempts=1, attempt=str(old)), "unsent")
        # A start that failed leaves the last end there. So does a turn that ended the same way in the same second.
        before = dict(attempt=str(attempt), last=dict(ended="t", exit=0, result=True))
        self.assertEqual(found(**before), "damaged")
        self.assertEqual(found(attempt=str(attempt), last=dict(ended="later", exit=0, result=True)), "damaged")  # it ended, and its stream is gone
        self.assertEqual(found(attempt=str(attempt), last=dict(ended=None, missed=str(attempt))), "missed")
        attempt.touch()
        self.assertEqual(found(**before), "settled")
        for other in (dict(client="agy"), dict(thread="another")):
            self.assertEqual(found(**before, **other), "damaged")
        alive = dict(host=processes.identity(), client=None)
        self.assertEqual(found(attempt=str(attempt), pending=alive, last=dict(ended=None, missed=str(attempt))), "running")
        self.assertEqual(found(attempt=str(attempt), last=dict(ended=None, missed=str(attempt))), "missed")
        self.assertEqual(found(attempt=str(attempt), pending=dict(host=GONE, client=GONE)), "uncertain")
        self.assertEqual(found(attempt=str(attempt), pending=dict(host="?")), "damaged")
        self.assertEqual(found(attempt="003-x.jsonl", attempts=3, last=dict(ended="t", exit=0, result=True)), "uncertain")
        self.state.joinpath(f"{self.session}.json").write_text("{cut")
        self.assertEqual(judge(evidence(self.state, self.session, intent))[0], "damaged")
        self.state.joinpath(f"{self.session}.json").unlink()
        self.assertEqual(judge(evidence(self.state, self.session, intent)), ("damaged", "the binding is gone"))

    def test_a_first_turn_that_was_bound_had_a_stream(self):
        intent = self.intent(self.rehearse())
        for more in (dict(last=dict(ended="t", exit=0, result=True)), {}):
            self.bind(attempt=str(self.given()), **more)
            state, reason = judge(evidence(self.state, self.session, intent))
            self.assertEqual((state, reason.split(".")[0]), ("damaged", "no stream was kept"))

    def test_records_of_another_request_hold_the_session(self):
        intent = self.intent(self.rehearse())
        for other in (dict(prompt="Something else."), dict(model="another"), dict(effort="low"), dict(resumed=THREAD)):
            attempt = self.given(**other)
            self.assertEqual(judge(evidence(self.state, self.session, intent)), ("damaged", "another request"))
        self.given(number=2)
        self.assertEqual(judge(evidence(self.state, self.session, intent)), ("damaged", "two attempts since"))
        attempt.with_suffix(".given.json").write_text("{cut")
        self.state.joinpath("attempts", self.session, "002-x.given.json").unlink()
        self.assertEqual(judge(evidence(self.state, self.session, intent))[0], "damaged")

    def test_a_lost_request_record_is_no_proof_that_nothing_was_sent(self):
        intent = self.intent(self.rehearse())
        attempt = self.given()
        attempt.with_suffix(".given.json").unlink()
        self.assertEqual(judge(evidence(self.state, self.session, intent))[0], "unsent")
        gone = ("damaged", "the request record is gone")
        for path in (attempt, attempt.with_suffix(".stderr"), attempt.with_name("first-turn.json")):
            path.write_text(json.dumps(dict(client="codex", attempts=1, attempt="x", pending=dict(host=GONE, client=None))))
            self.assertEqual(judge(evidence(self.state, self.session, intent)), gone)
            path.unlink()
        for fields in (dict(attempts=1), dict(attempts=0, pending=dict(host=GONE, client=None))):
            self.bind(**fields)
            self.assertEqual(judge(evidence(self.state, self.session, intent)), gone)

    def test_an_offline_worker_takes_a_turn_back_only_with_proof(self):
        intent = self.intent(self.rehearse("pi"))
        store = self.state / "offline" / self.session
        store.mkdir(parents=True)
        self.assertEqual(judge(evidence(self.state, self.session, intent)), ("damaged", "the request record is gone"))
        store.rmdir()
        attempt = str(self.given())
        self.assertEqual(judge(evidence(self.state, self.session, intent))[0], "unsent")  # bound before it may send
        store.mkdir()
        self.assertEqual(judge(evidence(self.state, self.session, intent)), ("damaged", "the binding is gone"))
        store.rmdir()
        Path(attempt).write_text(json.dumps(dict(type="result", subtype="error_no_result")) + "\n")  # it was refused before it began
        self.assertEqual(judge(evidence(self.state, self.session, intent))[0], "unsent")
        Path(attempt).write_text(json.dumps(dict(type="system", subtype="init")) + "\n")  # the text had been sent
        self.assertEqual(judge(evidence(self.state, self.session, intent)), ("damaged", "the binding is gone"))
        Path(attempt).unlink()
        for fields, state in ((dict(status="pending"), "uncertain"), (dict(status="ready"), "settled"), (dict(status="ready", phase="failed"), "settled"),
                              (dict(status="?"), "damaged"), (dict(status="ready", attempt="002-x.jsonl", attempts=2), "damaged")):
            with self.subTest(fields):
                self.bind(client="pi", **dict(attempt=attempt) | fields)
                facts = evidence(self.state, self.session, intent)
                self.assertEqual(judge(facts)[0], state)
        self.bind(client="pi", attempt=attempt, status="ready", phase="cancelled")
        self.assertEqual(turn_ledger._subtype(evidence(self.state, self.session, intent)["end"]), "error_cancelled")

    def test_the_launcher_writes_its_files_in_the_order_that_the_proof_rests_on(self):
        self.rehearse()
        attempt = self.given()
        turn = agent_client.Turn(self.session, self.base, attempt)
        seen = []
        def popen(*args, **kwargs):
            pending = json.loads(attempt.with_name("first-turn.json").read_text())["pending"]
            seen.append((attempt.with_suffix(".given.json").exists(), attempt.with_suffix(".stderr").exists(), attempt.exists(), pending["client"]))
            raise OSError(2, "made up")
        with (patch.dict(os.environ, AGENT_CLIENT_STATE=str(self.state)), patch.object(agent_client, "root_of", side_effect=lambda cwd: cwd),
              patch.object(agent_client.subprocess, "Popen", side_effect=popen), self.assertRaisesRegex(agent_client.Problem, "could not start")):
            agent_client.launch(turn, 1, None, ["/made-up"], {}, lambda *args: None, {})
        self.assertEqual(seen, [(True, True, False, "starting")])
        self.assertEqual([path.name for path in sorted(attempt.parent.iterdir())], ["001-x.given.json", "001-x.stderr"])

    def setUp(self):
        super().setUp()
        self.state = self.base / "state"
        self.state.mkdir()


class TheNextHost(Disposable):
    """What a host may do that finds a turn of another one."""

    def refused(self, call, reason):
        with patch.object(execution, "Attempt", side_effect=AssertionError("sent")), self.assertRaisesRegex(execution.HarnessError, reason):
            call()

    def test_an_unsent_turn_is_closed_and_may_be_sent_once_more(self):
        rehearsal = self.rehearse()
        intent = self.intent(rehearsal)
        self.refused(lambda: rehearsal.start(self.session, "Do it.", *self.request), "is not settled")
        found = rehearsal.settle(self.session)
        self.assertEqual((found["state"], found["turn"], found["completion"], found["again"]), ("unsent", intent["turn"], None, False))
        self.assertEqual(rehearsal.settle(self.session), found | dict(again=True))
        self.assertEqual(self.intent(rehearsal, turn=intent["turn"])["turn"], intent["turn"])
        self.assertEqual([a["turn"] for a in rehearsal.history(self.session)["attempts"]], [intent["turn"]] * 2)

    def test_a_launcher_that_refused_leaves_the_session_free(self):
        rehearsal, real = self.rehearse(), execution.Attempt
        with patch.object(execution, "Attempt", side_effect=lambda argv, *rest: real(["/bin/sh", "-c", "exit 2"], *rest)):
            turn = rehearsal.start(self.session, "Do it.", *self.request)
            self.assertEqual(rehearsal.settle(self.session)["state"], "running")
            self.assertEqual(turn.finish()["outcome"], "refused")
            self.assertEqual(rehearsal.ledger(self.session).last()["state"], "unsent")
            self.assertEqual(rehearsal.start(self.session, "Do it.", *self.request, turn=turn.turn).finish()["outcome"], "refused")

    def test_a_finished_turn_gives_its_answer_and_is_counted_once(self):
        rehearsal = self.rehearse()
        intent = self.intent(rehearsal)
        attempt = self.given()
        events = [dict(type="thread.started", thread_id=THREAD), dict(type="item.completed", item=dict(type="agent_message", text="Done.")),
                  dict(type="turn.completed", usage=dict(input_tokens=10, cached_input_tokens=4, output_tokens=3))]
        attempt.write_text("".join(json.dumps(event) + "\n" for event in events))
        self.bind(attempt=str(attempt), last=dict(ended="t", exit=0, result=True))
        found = rehearsal.settle(self.session)
        done = found["completion"]
        self.assertEqual((found["state"], done["outcome"], done["thread"], done["reply"]), ("settled", "answered", THREAD, "Done."))
        self.assertEqual(done["used"]["tokens"], dict(input=6, cache_read=4, output=3))
        before = rehearsal.history(self.session)
        attempt.write_text("{cut")  # what was answered once stays the answer
        self.assertEqual(rehearsal.settle(self.session), found | dict(again=True))
        self.assertEqual(rehearsal.history(self.session), before)
        history = rehearsal.history(self.session)
        self.assertEqual((history["used"]["tokens"], history["used"]["complete"], history["gaps"]), (done["used"]["tokens"], True, []))
        self.assertEqual(history["attempts"][0]["evidence"], [dict(what="decision", sha256=intent["decision"]["sha256"])])
        harness_decision.read(intent["decision"])
        self.refused(lambda: rehearsal.resume(self.session, THREAD, "Do it.", *self.request, turn=intent["turn"]), "never sent again")
        self.state.joinpath(f"{self.session}.json").unlink()  # a lost binding is no new session
        attempt.parent.joinpath("first-turn.json").unlink(missing_ok=True)
        self.refused(lambda: rehearsal.start(self.session, "Something else.", *self.request), f"had conversation {THREAD}")
        self.bind(thread="another")
        self.refused(lambda: rehearsal.resume(self.session, "another", "Something else.", *self.request), f"had conversation {THREAD}")

    # guards: esc-763b9ffacdee4b62a254295ef9d6bbb4
    def test_an_answer_that_was_passed_on_in_part_is_completed_and_not_repeated(self):
        """The launcher of an offline worker passes on the tool results, the words and the result in three writes."""
        def row(kind, *blocks, **more):
            return dict(type=kind, thread_id=THREAD, message=dict(content=list(blocks)), **more)
        calls = [dict(type="tool_use", id=name, name="Bash") for name in "ab"]
        ends = [dict(type="tool_result", tool_use_id=name, is_error=name == "b") for name in "ab"]
        amounts = dict(tool_results=[dict(call=1, status="completed"), dict(call=2, status="failed")],
                       usage=dict(input_tokens=5, cache_creation_input_tokens=2, cache_read_input_tokens=1, output_tokens=3))
        whole = [dict(type="system", subtype="init", thread_id=THREAD), *(row("assistant", call) for call in calls), row("user", *ends),
                 row("assistant", dict(type="text", text="Done.")), dict(type="result", subtype="success", thread_id=THREAD, result="Done.", **amounts)]
        def recovered(kept, phase="settled", tail=""):
            self.session = str(uuid.uuid4())
            rehearsal = self.rehearse("pi")
            self.intent(rehearsal)
            attempt = self.given()
            attempt.write_text("".join(json.dumps(event) + "\n" for event in kept) + tail)
            self.bind(client="pi", attempt=str(attempt), attemptId="made-up", status="ready", phase=phase)
            with (patch.object(offline_transcript, "verified", return_value=(None, None, dict(attempt="made-up"), lambda: None)),
                  patch.object(offline_transcript, "replay", return_value=(None, SimpleNamespace(history=whole[:5]))),
                  patch.object(offline_transcript, "result_fields", return_value=amounts)):
                found = rehearsal.settle(self.session)["completion"]
            seen, = rehearsal.history(self.session)["attempts"]
            return found["outcome"], found["reply"], [tool["outcome"] for tool in found["tools"]], seen["messages"], found["used"]["tokens"]
        want = recovered(whole)
        self.assertEqual(want[:4], ("answered", "Done.", ["completed", "failed"], 1))
        for cut in range(3, len(whole)):
            for tail in ("", json.dumps(whole[cut])[:-9]):  # between two writes, and in the middle of one
                with self.subTest(cut, tail=bool(tail)):
                    self.assertEqual(recovered(whole[:cut], tail=tail), want)
        # Of a turn that failed the launcher passes on the result alone. What its open tools did stays unknown.
        bad = whole[-1] | dict(subtype="error_during_execution", is_error=True, result="made up")
        self.assertEqual(recovered(whole[:3], "failed")[2:], recovered([*whole[:3], bad], "failed")[2:])

    def test_an_uncertain_turn_is_held_and_nothing_gives_up_on_a_client_that_may_run(self):
        rehearsal = self.rehearse()
        self.intent(rehearsal)
        attempt = self.given()
        attempt.with_suffix(".stderr").touch()
        mark = dict(client="codex", attempts=1, attempt=str(attempt), pending=dict(host=ENDED, client="starting"))
        for client in ("starting", None):  # None was written until 2027-01-01
            mark["pending"]["client"] = client
            attempt.with_name("first-turn.json").write_text(json.dumps(mark))
            with patch.object(rehearsal, "_ask", side_effect=AssertionError("asked")):
                for _ in range(2):
                    self.assertEqual(rehearsal.settle(self.session)["state"], "uncertain")
                self.refused(lambda: rehearsal.recover(self.session), "nobody knows if that one runs")
                self.refused(lambda: rehearsal.start(self.session, "Do it.", *self.request), "is unsettled")
            with (patch.dict(os.environ, AGENT_CLIENT_STATE=str(self.state)), patch.object(agent_client, "in_sight", return_value=None),
                  self.assertRaisesRegex(agent_client.Problem, "nobody noted whether that client runs")):  # the launcher says the same
                agent_client.cmd_reconcile("codex", self.session, rehearsal.work)
        mark["pending"]["host"] = GONE  # the machine was started again, which ended the client too
        attempt.with_name("first-turn.json").write_text(json.dumps(mark))
        def reconcile(*args, **env):
            with patch.dict(os.environ, AGENT_CLIENT_STATE=str(self.state)), patch.object(agent_client, "print", create=True):
                code = agent_client.cmd_reconcile("codex", self.session, rehearsal.work)
            return subprocess.CompletedProcess(args, code, json.dumps(dict(status="absent", recovered=True)), "")
        with patch.object(rehearsal, "_ask", side_effect=reconcile):
            self.assertEqual(rehearsal.recover(self.session)["status"], "absent")
        self.assertIsNone(rehearsal.ledger(self.session).open())
        self.assertEqual((rehearsal.settle(self.session)["state"], rehearsal.history(self.session)["attempts"][0]["end"]), ("missed", "missed"))

    def test_a_session_with_an_open_turn_is_not_compacted(self):
        rehearsal = self.rehearse()
        self.bind(attempt="000-x.jsonl")
        self.intent(rehearsal, thread=THREAD)
        self.refused(lambda: rehearsal.compact(self.session, THREAD), "is not settled")
        with rehearsal.ledger(self.session).claim():
            self.refused(lambda: rehearsal.compact(self.session, THREAD), "is in use")

    def test_without_a_turn_and_with_a_damaged_ledger(self):
        rehearsal = self.rehearse()
        self.assertEqual(rehearsal.settle(self.session)["state"], "absent")
        path = rehearsal.ledger(self.session).path
        path.write_text("{}\n")
        self.assertEqual(rehearsal.settle(self.session)["state"], "damaged")
        self.refused(lambda: rehearsal.start(self.session, "Do it.", *self.request), "is damaged")
        path.unlink()
        with rehearsal.ledger(self.session).claim():
            self.assertEqual(rehearsal.settle(self.session)["state"], "running")
            self.refused(lambda: rehearsal.start(self.session, "Do it.", *self.request), "is in use")


class TheMoment(Disposable):
    # guards: esc-d9b0f9a1cfa84c6584523629b0011d3b
    def test_a_host_dies_only_after_its_launcher_has_noted_the_client(self):
        rehearsal, kept = SimpleNamespace(state=self.base), self.base / "attempts/s/first-turn.json"
        kept.parent.mkdir(parents=True)
        seen = [harness_rehearsal.noted(rehearsal, "s")]
        for client in ("starting", processes.identity()):
            kept.write_text(json.dumps(dict(pending=dict(host=ENDED, client=client))))
            seen.append(harness_rehearsal.noted(rehearsal, "s"))
        self.assertEqual(seen, [False, False, True])


class TheCommand(unittest.TestCase):
    def test_it_exits_by_what_the_cases_did(self):
        cases = []
        def rehearse(client, name):
            cases.append((client, name))
            return dict(client=client, case=name, steps=["made up"], good=name != bad)
        for bad, code in ((None, 0), ("fails", 1)):
            with patch.object(harness_rehearsal, "rehearse", side_effect=rehearse), patch("builtins.print"):
                self.assertEqual(harness_rehearsal.main([]), code)
        self.assertEqual(len(cases), 2 * (4 * 7 + 2 * 4 + 3 * 2 + 6 + 5 + 2 + 3 + 6))
        with patch.object(harness_rehearsal, "_rehearse", side_effect=execution.HarnessError("made up")):
            self.assertFalse(harness_rehearsal.rehearse("codex", "before send")["good"])


if __name__ == "__main__":
    unittest.main()
