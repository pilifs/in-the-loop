"""What Git says about every request to land. Throwaway repositories with the writer's own admission code."""
import contextlib
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest import mock

from factory.landing import commit_origin, commit_writer
from factory.landing.commit_writer import Authority, JOURNAL, LINE, WriterError
from factory.base import person
from factory.landing import landing_record
from factory.landing.landing_record import CHAIN, Record, Step
from factory.older.sync_commands import writer

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from build.checks.own_git import setUpModule  # noqa: E402, F401

VARIABLES = (*(name for names in person.CLIENTS.values() for name in names), person.SERVICE)


class Actor(unittest.TestCase):
    def test_serving_once_restores_the_callers_identity(self):
        services = mock.Mock()
        seen = []
        def serve(*_):
            seen.append(person.actor())
            return []

        with (mock.patch.dict(os.environ), mock.patch.object(writer, "Authority"),
              mock.patch("factory.landing.writer_effects.consume", side_effect=serve), contextlib.redirect_stdout(io.StringIO())):
            for name in VARIABLES:
                os.environ.pop(name, None)
            os.environ["CODEX_THREAD_ID"] = "caller"
            self.assertEqual(writer.run(services, ["serve", "notify", "--once"]), 0)
            self.assertEqual(seen, [{"kind": "service", "id": "notify", "known": "process"}])
            self.assertEqual(person.actor()["kind"], "agent")
            person.serve("maintenance")
            with mock.patch("factory.landing.writer_effects.consume", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                writer.run(services, ["serve", "notify", "--once"])
            self.assertEqual(person.actor()["id"], "maintenance")

    def test_only_structured_observations_can_reach_a_receipt(self):
        capture = dict(version=1, basis="observed-call", client="codex", session="1" * 32, journal="2" * 64,
                       head="3" * 64, launch="4" * 32, call="5" * 32, offset=0, turn="6" * 32)
        self.assertEqual(commit_origin.checked(capture), capture)
        for change in [dict(offset=True), dict(head="short"), dict(turn="/file"), dict(call=None), dict(extra="private"),
                       dict(gap="private"), dict(client="private"), dict(basis="observed-session")]:
            self.assertEqual(commit_origin.checked(capture | change), commit_origin.gap("invalid-observation"))
        with mock.patch.object(commit_origin, "observe", side_effect=TimeoutError("private")):
            operation = commit_origin.Operation.start(Path(__file__).resolve().parents[2])
            self.assertEqual(operation.caller, commit_origin.gap("unavailable"))
        with mock.patch.object(commit_origin.subprocess, "run") as cli:
            self.assertEqual(commit_origin.observe(None, {"kind": "service"}), commit_origin.gap("service"))
            cli.assert_not_called()

    def test_who_asks(self):
        def who(*parents, **env):
            with mock.patch.dict(os.environ, env), mock.patch.object(person, "_parents", lambda: iter(parents)):
                return person.actor()

        def agent(client, session):
            return {"kind": "agent", "client": client, "id": session, "known": "session"}

        with mock.patch.dict(os.environ), mock.patch.object(person, "at_terminal", lambda: False):
            for name in VARIABLES:
                os.environ.pop(name, None)
            self.assertEqual(who(), {"kind": "unknown"})
            with mock.patch.object(sys, "stdin", mock.Mock(isatty=mock.Mock(side_effect=ValueError("closed stream")))):
                self.assertEqual(person.actor(), {"kind": "unknown"})
            self.assertEqual(who(CODEX_THREAD_ID="sub-agent", CODEX_SESSION_ID="one"), agent("codex", "one"))
            both = {"CODEX_SESSION_ID": "one", "CLAUDE_CODE_SESSION_ID": "two"}
            self.assertEqual(who("bash", "codex", "bash", "claude", **both), agent("codex", "one"))
            self.assertEqual(who("bash", "claude", "bash", "codex", **both), agent("claude", "two"))
            self.assertEqual(who("bash", "systemd", **both), agent("codex", "one"))
            with mock.patch.object(person, "at_terminal", lambda: True):
                self.assertEqual(who(), {"kind": "person", "known": "terminal"})
            os.environ.update(both)
            person.serve("maintenance")
            service = {"kind": "service", "id": "maintenance", "known": "process"}
            self.assertEqual([who("claude"), who("codex"), who()], [service] * 3)  # whoever started it, and also once they are gone
            self.assertEqual(who("claude", CLAUDE_CODE_SESSION_ID="started by the service"), agent("claude", "started by the service"))

    def test_only_an_ended_process_is_gone(self):
        me = landing_record.process()
        self.assertIsNone(landing_record.gone(me))
        self.assertEqual(landing_record.gone({**me, "started": me["started"] - 1}), "exited")  # its number was given out again
        self.assertEqual(landing_record.gone({**me, "boot": "earlier"}), "restarted")
        self.assertIsNone(landing_record.gone({**me, "host": "another", "boot": "earlier"}))
        self.assertIsNone(landing_record.gone({**me, "space": 1, "pid": 2**22 + 1}))


class Landings(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.git("init", "-q")
        self.git("commit", "-q", "--allow-empty", "-m", "Base")
        self.authority = Authority(self.root)
        self.authority.initialize(self.git("rev-parse", "HEAD"), "record")
        self.enterContext(contextlib.redirect_stderr(io.StringIO()))

    def git(self, *args):
        who = ("-c", "user.name=Test", "-c", "user.email=test@example.invalid")
        return subprocess.run(["git", *who, *args], cwd=self.root, check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, name, *parents):
        parents = parents or [self.authority.ref(LINE)]
        return self.git("commit-tree", parents[0] + "^{tree}", *(arg for p in parents for arg in ("-p", p)), "-m", name)

    def ask(self, name, candidate=None, **how):
        return self.authority.request("commit/" + name, self.authority.ref(LINE), candidate or self.commit(name), **how)

    def land(self, name, candidate=None, *, evaluate=lambda *_: {}, writer=None, **how):
        return (writer or self.authority).admit(self.ask(name, candidate, **how)["attempt"], evaluate)

    def records(self):
        return Authority(self.root).record.read()["records"]

    def story(self):
        """Kind and submission of each record, after making sure that the chain is whole."""
        rows = self.records()
        seen = {}
        prior = set()
        for row in rows:
            self.assertLessEqual(set(row["inputs"]), prior)
            prior.add(row["id"])
            attempt = row["data"].get("attempt")
            if attempt in seen:
                self.assertIn(seen[attempt], row["inputs"])
            seen[attempt or row["id"]] = row["id"]
            self.assertLessEqual(row["data"].keys(), landing_record.KINDS[row["kind"]])
            if row["kind"] not in ("LandingRecordStarted", "CommitPrepared", "LandingRequested"):
                self.assertTrue(row["inputs"])
        landed = [r["data"]["landing"] for r in rows if r["kind"] == "CommitLanded"]
        self.assertEqual(len(landed), len(set(landed)))
        self.assertEqual(rows[-1]["journal"], self.authority.ref(JOURNAL))
        return [(row["kind"], row["data"].get("submission", "").removeprefix("commit/")) for row in rows]

    @contextlib.contextmanager
    def old_code(self):
        """Lands as before there was a record, in the same repository."""
        with (mock.patch.object(Step, "lines", lambda step: self.authority.write(step.objects) or []), mock.patch.object(Record, "ask", lambda *_: False),
              mock.patch.object(Record, "close", lambda *_, **__: None), mock.patch.object(Record, "answers", lambda *_: [])):
            yield Authority(self.root)

    @cost("tool")
    def test_origin_belongs_to_the_frozen_operation_even_after_a_retry(self):
        from factory.services import dark_box
        sys.path.append(str(Path(commit_origin.__file__).parents[2] / "engine/python"))
        self.addCleanup(sys.path.pop)
        candidate = self.commit("made twice")
        def receipt():
            op = commit_origin.Operation("a" * 32, "b" * 64, commit_origin.gap("unavailable"))
            return op.selected(0, candidate, candidate, ["one"], ["two"])
        private = self.ask("private", candidate, origin=receipt(), prepared=True)
        self.assertNotIn("origin", private)
        other = dict(receipt(), operation="c" * 32)
        self.assertEqual(self.ask("private", candidate, origin=other, prepared=True), private)
        self.assertEqual(self.land("direct", candidate, origin=other)["state"], "accepted")
        _, made, asked, landed = self.records()
        self.assertEqual([row["origin"]["operation"] for row in (made, asked)], ["a" * 32, "c" * 32])
        self.assertNotIn("origin", landed)
        for row in (made, asked):
            origin = row["origin"]
            self.assertEqual((origin["candidate"], origin["parents"]), (candidate, [private["before"]]))
            self.assertEqual(origin["tree"], private["tree"])
            self.assertNotIn("origin", row["data"])
            self.assertNotIn("origin", self.authority.read(row["data"]["request"])[0])
            self.assertNotIn("origin", json.dumps(dark_box.from_record(row["id"], row, set())))
        self.assertEqual(landed["inputs"], [asked["id"]])

    @cost("tool")
    def test_direct_origin_survives_refusal_and_lost_landing_reply(self):
        candidate = self.commit("direct")
        op = commit_origin.Operation("a" * 32, "b" * 64, commit_origin.gap("unavailable"))
        origin = op.selected(0, candidate, candidate, [], [])
        request = self.ask("direct", candidate, origin=origin)
        attempt = request["attempt"]
        refused = self.authority.admit(attempt, mock.Mock(side_effect=ValueError("blocked")))
        self.assertEqual(refused["state"], "blocked")
        self.assertEqual(self.ask("direct", candidate, origin=dict(origin, operation="c" * 32)), request)

        # Git has committed the landing before the writer remembers its answer.
        with mock.patch.object(self.authority.record, "landed", side_effect=InterruptedError), self.assertRaises(InterruptedError):
            self.authority.admit(attempt, lambda *_: {})
        receipt = Authority(self.root).admit(attempt, self.fail)
        self.assertEqual((receipt["state"], receipt["after"]), ("accepted", candidate))

        _, first, refusal, retry, landed = self.records()
        rows = [first, refusal, retry, landed]
        self.assertEqual([row["kind"] for row in rows], ["LandingRequested", "LandingRefused", "LandingRequested", "CommitLanded"])
        self.assertEqual([row["inputs"] for row in rows], [[], [first["id"]], [refusal["id"]], [retry["id"]]])
        self.assertEqual({row["data"]["attempt"] for row in rows}, {attempt})
        self.assertEqual(first["origin"]["operation"], op.operation)
        for row in (refusal, retry, landed):
            self.assertNotIn("origin", row)
        pin = first["data"]["request"]
        self.assertEqual(retry["data"]["request"], pin)
        self.assertEqual(self.authority.read(pin)[0], request)
        self.assertEqual(landed["data"]["landing"], receipt["descriptor"])

    @cost("tool")
    def test_batched_reads_reject_invalid_control_and_journal_descriptors(self):
        before = self.authority.ref(LINE)
        self.git("update-ref", commit_writer.CONTROL, before)  # an ordinary commit is valid only for the line
        with self.assertRaisesRegex(WriterError, "invalid authority descriptor"):
            self.ask("bad-control")
        self.assertIsNone(self.authority.ref(CHAIN))
        self.git("update-ref", "-d", commit_writer.CONTROL, before)
        request = self.ask("bad-journal")
        wrong = self.authority.descriptor({"schema": "different", "after": before})
        self.git("update-ref", JOURNAL, wrong)
        with self.assertRaisesRegex(WriterError, "unsupported authority descriptor"):
            self.authority.admit(request["attempt"], lambda *_: {})
        self.assertEqual(self.authority.ref(LINE), before)
        self.assertIsNone(self.authority.receipt(request["submission"]))

    @cost("tool")
    def test_replacement_follows_the_record_even_when_the_clock_runs_backwards(self):
        for name, second in (("first", 2), ("second", 1), ("third", 1)):
            with mock.patch.object(landing_record, "now", return_value=f"2026-01-01T00:00:0{second}.000Z"):
                result = self.land("same", attempt=name, evaluate=mock.Mock(side_effect=ValueError("blocked")))
                self.assertEqual(result["state"], "blocked")
        rows = self.records()
        self.assertEqual(rows[-2]["data"]["replaces"], "second")
        self.assertEqual(rows[-2]["inputs"], [rows[-3]["id"]])

    @cost("tool")
    def test_each_way_a_request_can_end(self):
        base = self.authority.ref(LINE)
        late = self.ask("late")
        self.assertEqual(self.land("first")["state"], "accepted")
        self.assertEqual(self.authority.admit(late["attempt"], self.fail)["state"], "stale")
        again = self.ask("late-renamed", replaces=late["attempt"])
        refused = self.authority.admit(again["attempt"], mock.Mock(side_effect=ValueError("private words")))
        self.assertEqual((refused["state"], refused["reason"]), ("blocked", "private words"))
        self.assertEqual(self.authority.admit(again["attempt"], lambda *_: {})["state"], "accepted")
        self.assertEqual(self.land("there", base)["state"], "satisfied")
        with self.assertRaises(KeyError):
            self.land("broken", evaluate=mock.Mock(side_effect=KeyError))
        self.assertEqual(self.story(), [
            ("LandingRecordStarted", ""), ("LandingRequested", "late"), ("LandingRequested", "first"), ("CommitLanded", "first"),
            ("LandingRestarted", "late"), ("LandingRequested", "late-renamed"), ("LandingRefused", "late-renamed"),
            ("LandingRequested", "late-renamed"), ("CommitLanded", "late-renamed"), ("LandingRequested", "there"),
            ("SubmissionSatisfied", "there"), ("LandingRequested", "broken"), ("LandingRefused", "broken")])
        rows = self.records()
        self.assertEqual(rows[5]["data"]["replaces"], late["attempt"])
        self.assertEqual(rows[5]["inputs"], [rows[4]["id"]])
        self.assertEqual([(r["data"]["reason"], r["data"]["text"]["in"]) for r in (rows[6], rows[12])],
                         [("checks", "refusals"), ("trouble", "refusals")])
        self.assertNotIn("private words", str(rows))
        words = self.authority.directory / "refusals" / rows[6]["data"]["text"]["id"]
        self.assertEqual((words.read_text(), words.stat().st_mode & 0o777), ("private words", 0o600))
        for row in rows:
            self.assertRegex(row["occurred"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$")
        self.assertEqual(self.authority.record.read()["open"], [])

    @cost("tool")
    def test_an_attempt_given_up_while_its_agent_slept_never_lands(self):
        candidate = self.commit("slept")

        def sleeps(*_):
            with mock.patch.object(landing_record, "gone", lambda _: "exited"):
                self.assertEqual(Authority(self.root).record.tend(), 1)
            return {}

        told = self.land("slept", candidate, evaluate=sleeps)
        self.assertEqual((told["state"], self.authority.receipt("commit/slept")), ("stale", None))
        self.assertIn("given up", told["reason"])
        self.assertEqual(self.authority.admit(told["attempt"], self.fail)["state"], "stale")
        latest = landing_record.ENDED + commit_writer.key(told["attempt"])
        given_up = self.authority.ref(latest)
        self.git("update-ref", "-d", latest, given_up)
        with self.assertRaisesRegex(WriterError, "lost its ending ref"):
            Authority(self.root).admit(told["attempt"], self.fail)
        self.git("update-ref", latest, given_up)
        # Git refuses it as well, not only this check.
        with mock.patch.object(Step, "ended", lambda *_: None), mock.patch.object(Record, "refuse"):
            asleep = Authority(self.root)
            asleep.record._asked[told["attempt"]] = self.records()[1]["id"]
            with self.assertRaisesRegex(WriterError, "git update-ref failed"):
                asleep.admit(told["attempt"], lambda *_: {})
        landed = self.land("slept", candidate)  # exactly the same request once more
        self.assertEqual((landed["state"], landed["predecessor"]), ("accepted", told["attempt"]))
        self.assertEqual([kind for kind, _ in self.story()], ["LandingRecordStarted", "LandingRequested", "LandingGivenUp",
                                                              "LandingRequested", "CommitLanded"])

    @cost("tool")
    def test_a_request_is_given_up_once_its_process_has_ended(self):
        self.elsewhere("a.request('commit/lost', *sys.argv[2:])", self.authority.ref(LINE), self.commit("lost"))
        alive = self.ask("alive")
        self.assertEqual(self.land("lost", self.commit("lost, again"))["state"], "accepted")  # by its name this replaces the lost one
        self.assertEqual(self.authority.record.tend(), 0)
        self.assertEqual([r["data"]["attempt"] for r in self.authority.record.read()["open"]], [alive["attempt"]])
        self.assertEqual([kind for kind, name in self.story() if name == "lost"],
                         ["LandingRequested", "LandingGivenUp", "LandingRequested", "CommitLanded"])

    def elsewhere(self, code, *args):
        """Another process does this and ends."""
        subprocess.run([sys.executable, "-c", "import sys; from commit_writer import Authority; a = Authority(sys.argv[1]); " + code,
                        str(self.root), *args], check=True, env={**os.environ, "PYTHONPATH": str(Path(__file__).parent)})

    @cost("tool")
    def test_two_processes_on_one_attempt_are_answered_one_by_one(self):
        for name, answer in (("lands", "accepted"), ("fails", "blocked")):
            candidate = self.commit(name)
            request = self.ask(name, candidate)
            self.elsewhere("a.record.ask(a.saved_attempt(sys.argv[2]))", request["attempt"])
            reader = Authority(self.root).record
            self.assertEqual(len(reader.read()["open"]), 2)
            self.assertEqual(reader.tend(), 0)  # the one that asked last is gone, but this one is at work
            evaluate = mock.Mock(side_effect=ValueError) if answer == "blocked" else lambda *_: {}
            self.assertEqual(self.authority.admit(request["attempt"], evaluate)["state"], answer)
            self.assertEqual(len(reader.read()["open"]), answer == "blocked")
            self.assertEqual(reader.tend(), answer == "blocked")

    @cost("tool")
    def test_nothing_that_happens_to_the_record_stops_a_landing(self):
        self.land("zero")
        line, journal, before = self.authority.ref(LINE), self.authority.ref(JOURNAL), self.commit("again")
        private = self.commit("private", line)
        self.ask("private", private, prepared=True)
        late = self.ask("late", self.commit("late", line))
        self.land("again", before)
        self.land("undone", self.commit("undone", self.authority.ref(LINE), private))
        self.assertEqual(self.authority.admit(late["attempt"], None)["state"], "stale")
        self.git("update-ref", LINE, line)  # Git is set back by hand
        self.git("update-ref", JOURNAL, journal)
        for name in ("again", "undone"):
            self.git("update-ref", "-d", commit_writer.PREFIX + "accepted/" + commit_writer.key("commit/" + name))
        self.authority = Authority(self.root)
        # What had landed, and what had come too late, can land now. The latter as a new attempt.
        self.assertEqual(self.land("again", before)["state"], "accepted")
        self.git("update-ref", LINE, line)
        self.git("update-ref", JOURNAL, journal)
        landed = Authority(self.root)
        request = landed.request("commit/late", line, late["candidate"])
        self.assertEqual((landed.admit(request["attempt"], lambda *_: {})["state"], request["predecessor"]), ("accepted", late["attempt"]))
        brought = self.land("merge", self.commit("merge", self.authority.ref(LINE), private))
        self.assertEqual(Authority(self.root).record.tend(), 1)
        self.assertEqual(self.records()[-1]["data"]["landing"], brought["descriptor"])

        newest = self.authority.ref(CHAIN)
        lost = self.root / ".git/objects" / newest[:2] / newest[2:]
        for damage in (lambda: lost.unlink(), lambda: lost.write_bytes(b"")):
            lost.chmod(0o600)
            damage()
            self.assertEqual(self.land("damaged-" + ("empty" if lost.exists() else "gone"))["state"], "accepted")
            self.assertEqual([r["kind"] for r in self.records()], ["LandingRecordStarted", "LandingRequested", "CommitLanded"])
            newest = self.authority.ref(CHAIN)
            lost = self.root / ".git/objects" / newest[:2] / newest[2:]

    @cost("tool")
    def test_an_attempt_that_has_landed_is_not_asked_for_or_given_up(self):
        request = self.ask("both")
        self.assertEqual(self.authority.admit(request["attempt"], lambda *_: {})["state"], "accepted")
        other = Authority(self.root)  # saw no receipt, then waited for the lock while the first one landed
        self.assertIsNone(other.record.ask(request))
        self.assertEqual(self.story()[1:], [("LandingRequested", "both"), ("CommitLanded", "both")])
        with self.authority.lock():  # an earlier version of this code did ask
            step = self.authority.record.step(request["attempt"])
            step.ask(request, self.authority.ref(commit_writer.PREFIX + "attempts/" + commit_writer.key(request["attempt"])))
            self.authority.transaction(step.lines())
        with mock.patch.object(landing_record, "gone", return_value="exited"):
            self.assertEqual(Authority(self.root).record.tend(), 1)
        self.assertEqual(self.records()[-1]["kind"], "SubmissionSatisfied")
        self.assertIsNone(self.authority.ref(landing_record.ENDED + commit_writer.key(request["attempt"])))

    @cost("tool")
    def test_the_chain_outlives_a_failed_read_and_a_newer_format(self):
        self.elsewhere("a.request('commit/dead', *sys.argv[2:])", self.authority.ref(LINE), self.commit("dead"))
        self.assertEqual(self.authority.record.tend(), 1)
        waiting, usual, failed = self.ask("waiting"), Authority.command, []

        def command(writer, *args, **how):
            if args[:2] == ("cat-file", "--batch") and CHAIN.encode() + b"\n" in how.get("data", b"") and not failed:
                failed.append(args)
                return subprocess.CompletedProcess(args, -9, b"", b"")
            return usual(writer, *args, **how)

        with mock.patch.object(Authority, "command", command):
            self.land("during")
        history = self.authority.record.read()
        self.assertEqual((len(failed), [r["data"]["attempt"] for r in history["open"]]), (1, [waiting["attempt"]]))
        self.assertEqual(sum(r["kind"] == "LandingRecordStarted" for r in history["records"]), 1)

        head = self.authority.ref(CHAIN)
        newer = self.authority.descriptor({"schema": landing_record.FAMILY + "v2", "kind": "SomethingNew"}, [head])
        self.git("update-ref", CHAIN, newer)
        self.authority = Authority(self.root)
        self.assertEqual(self.land("beside")["state"], "accepted")
        self.assertEqual(self.land("refused", evaluate=mock.Mock(side_effect=ValueError))["state"], "blocked")
        self.assertEqual((self.authority.record.tend(), self.authority.ref(CHAIN)), (0, newer))

        self.git("update-ref", CHAIN, head)
        lost = self.root / ".git/objects" / head[:2] / head[2:]
        lost.unlink()
        self.authority = Authority(self.root)
        self.land("after")
        self.assertEqual(self.records()[0]["data"]["lost"], head)
        refs = dict(reversed(row.split()) for row in self.git("for-each-ref", "--format=%(objectname) %(refname)", commit_writer.PREFIX).splitlines())
        landing_record.check(self.authority, refs)  # the clean-up accepts what had ended before
        ended = next(name for name in refs if name.startswith(landing_record.ENDED))
        with self.assertRaisesRegex(WriterError, "isn't the outcome of its attempt"):
            landing_record.check(self.authority, {**refs, ended[:-1] + "x": refs[ended]})

    @cost("tool")
    def test_a_lost_old_record_stops_no_request(self):
        self.land("zero")
        self.land("one")
        with self.old_code() as old:
            again = old.request("commit/pinned", self.authority.ref(LINE), self.commit("pinned"))
        for name in ("first", "second"):  # two attempts of one submission lose the race
            late = self.ask("same", self.commit("same " + name))
            self.land("before-" + name)
            self.assertEqual(self.authority.admit(late["attempt"], None)["state"], "stale")
        self.authority.record.read()
        self.authority.record._note()
        old_record = self.records()[2]["id"]
        (self.root / ".git/objects" / old_record[:2] / old_record[2:]).unlink()
        self.authority = Authority(self.root)
        self.assertEqual(self.land("same")["state"], "accepted")
        self.assertEqual(Authority(self.root).admit(again["attempt"], None)["state"], "stale")

    @cost("tool")
    def test_an_answer_is_saved_later_if_it_cannot_be_saved_at_once(self):
        usual, failed = Authority.transaction, []

        def transaction(writer, lines):
            if not failed:
                failed.append(lines)
                raise WriterError("no space left on device")
            return usual(writer, lines)

        request = self.ask("unsaved")
        with mock.patch.object(Authority, "transaction", transaction), self.assertRaisesRegex(WriterError, "no space"):
            self.authority.admit(request["attempt"], mock.Mock(side_effect=ValueError))
        self.assertEqual((self.story()[-1], self.authority.record.read()["open"]), (("LandingRefused", "unsaved"), []))

        # Line, journal and record are set back by hand, and an outcome from later stays.
        ask = "a.request('commit/' + sys.argv[2], *sys.argv[3:])"
        self.elsewhere(ask, "one", self.authority.ref(LINE), self.commit("one"))
        kept = {name: self.authority.ref(name) for name in (LINE, JOURNAL, CHAIN)}
        self.assertEqual(self.authority.record.tend(), 1)
        for name, oid in kept.items():
            self.git("update-ref", name, oid)
        self.elsewhere(ask, "two", self.authority.ref(LINE), self.commit("two"))
        self.assertEqual(Authority(self.root).record.tend(), 2)
        self.assertEqual(Authority(self.root).record.read()["open"], [])

    @cost("tool")
    def test_a_reader_starts_at_the_note_and_does_not_trust_it(self):
        waiting = self.ask("waiting")
        with mock.patch.object(landing_record, "NOTE_EVERY", 4):
            for n in range(3):
                self.land(f"n{n}")
                self.authority.record.read()
        note = self.authority.directory / landing_record.NOTE
        self.land("after the note".replace(" ", "-"))
        full = Record(self.authority)
        full._recall = lambda: None
        expected = full.read()
        saved = note.read_text()
        changed = json.loads(saved)
        changed["unanswered"][waiting["attempt"]][0]["data"]["process"]["started"] -= 1
        for text in (saved, "{", '{"schema": 1}', saved.replace(changed["head"], "1" * 40), json.dumps(changed)):
            note.write_text(text)
            reader = Record(self.authority)
            with mock.patch.object(reader, "_rows", wraps=reader._rows) as rows:
                self.assertEqual(reader.read(expected["records"][0]["id"])["open"], expected["open"])
            self.assertEqual(rows.call_args_list[0].args[1] is None, text != saved)
        # The last cache entry is valid JSON with a changed start time. The original process is still alive.
        self.assertEqual(Record(self.authority).tend(), 0)
        self.assertEqual([r["data"]["attempt"] for r in expected["open"]], [waiting["attempt"]])

    @cost("tool")
    def test_a_private_commit_is_answered_by_the_landing_that_brings_it_in(self):
        one = self.commit("one")
        two = self.commit("two", one)
        self.ask("one", one, prepared=True)
        self.ask("two", two, prepared=True)
        self.ask("private", prepared=True)
        self.assertEqual(self.authority.record.tend(), 0)
        self.land("other")
        merge = self.land("merge", self.commit("merge", self.authority.ref(LINE), two))
        self.land("later")
        reader = self.authority.record
        with mock.patch.object(landing_record, "BATCH", 1), mock.patch.object(reader, "_rows", wraps=reader._rows) as reads:
            self.assertEqual(reader.tend(), 1)
            self.assertEqual(reader.tend(), 1)
            self.assertFalse(any(call.args[1] is None for call in reads.call_args_list))
        self.assertEqual(self.authority.record.tend(), 0)
        history = self.authority.record.read()
        self.assertEqual({r["data"]["landing"] for r in history["records"][-2:]}, {merge["descriptor"]})
        self.assertEqual([r["data"]["submission"] for r in history["prepared"]], ["commit/private"])
        self.assertEqual((history["open"], sum(kind == "CommitLanded" for kind, _ in self.story())), ([], 3))

    @cost("tool")
    def test_landings_of_old_code_are_added_later_and_say_so(self):
        self.land("new")
        prepared = self.ask("known", prepared=True)
        with self.old_code() as old:
            self.land("known", writer=old, candidate=prepared["candidate"])
            old.admit(old.request("projection/x", old.ref(LINE), self.commit("generated"))["attempt"], lambda *_: {})
            self.land("mine", writer=old, producer="session-1")
        self.land("newer")
        rows = [r for r in self.records() if r["data"].get("late")]
        self.assertEqual([(r["kind"], r["actor"]) for r in rows[::2]], [
            ("LandingRequested", {"kind": "unknown"}),
            ("LandingRequested", {"kind": "service", "id": "maintenance", "known": "stated"}),
            ("LandingRequested", {"kind": "agent", "id": "session-1", "known": "stated"})])
        self.assertTrue(all("occurred" not in r for r in rows))
        self.assertEqual([r["kind"] for r in rows[1::2]], ["CommitLanded"] * 3)
        self.assertEqual(sum(kind == "CommitLanded" for kind, _ in self.story()), 5)
        with self.old_code() as old:
            self.land("last", writer=old)
        # A pause can win the lock after maintenance has observed the gap.
        mode = self.authority.mode
        def pause():
            observed = mode()
            if observed["mode"] == "active":
                Authority(self.root).set_mode("paused")
            return observed
        head = self.authority.ref(CHAIN)
        with mock.patch.object(self.authority, "mode", side_effect=pause):
            self.authority.record.tend()
        self.assertEqual(self.authority.ref(CHAIN), head)
        self.authority.set_mode("active")
        self.authority.record.tend()  # nobody lands, and the gap closes all the same
        self.assertEqual(self.story()[-1], ("CommitLanded", "last"))

        # Catching up and noticing the loss of the original process can happen in the same step.
        waiting = self.ask("handover")
        with self.old_code() as old:
            old.admit(waiting["attempt"], lambda *_: {})
        with mock.patch.object(landing_record, "gone", return_value="exited"):
            self.land("handover", attempt="next", evaluate=self.fail)
        self.assertEqual([kind for kind, name in self.story() if name == "handover"],
                         ["LandingRequested", "CommitLanded", "LandingRequested", "SubmissionSatisfied"])

    @cost("tool")
    def test_reading_goes_on_after_a_given_record(self):
        reader = Authority(self.root).record
        self.assertEqual(reader.read(), {"head": None, "records": [], "open": [], "prepared": []})
        self.land("one")
        first = reader.read()
        self.land("two")
        rest = reader.read(first["head"])
        self.assertEqual(first["records"] + rest["records"], self.records())
        self.assertEqual(reader.read(rest["head"])["records"], [])
        self.assertEqual(Authority(self.root).record.read(first["head"]), rest)
        self.git("update-ref", CHAIN, first["head"])  # Git was set back
        with self.assertRaisesRegex(WriterError, "doesn't contain"):
            reader.read(rest["head"])
        # The next landing goes on, and what the chain had lost is added again.
        self.git("for-each-ref", "refs/itl")
        self.land("three")
        self.assertEqual([r["kind"] for r in reader.read(first["head"])["records"] if r["data"].get("late")],
                         ["LandingRequested", "CommitLanded"])
        self.story()  # no input can refer to the discarded suffix

    @cost("tool")
    def test_a_damaged_ledger_and_a_pause_do_not_hide_how_a_request_ended(self):
        request = self.ask("ledger")
        with mock.patch.object(Authority, "ledger", side_effect=sqlite3.DatabaseError("malformed")):
            with self.assertRaises(sqlite3.DatabaseError):
                self.authority.admit(request["attempt"], mock.Mock(side_effect=OSError("disk full")))
        self.assertEqual((self.records()[-1]["data"]["reason"], self.records()[-1]["data"]["text"]["in"]), ("trouble", "refusals"))
        locked = sqlite3.OperationalError("database is locked")  # just after Git has the request
        with mock.patch.object(Authority, "ledger", side_effect=[self.authority.ledger(), locked]):
            with self.assertRaises(sqlite3.OperationalError):
                self.ask("unlucky")
        self.assertEqual(self.story()[-1], ("LandingRefused", "unlucky"))
        waiting = self.ask("waiting")
        self.authority.set_mode("paused")
        self.assertEqual(self.authority.admit(waiting["attempt"], self.fail)["state"], "blocked")
        self.assertEqual(self.records()[-1]["data"]["reason"], "paused")
        self.assertEqual((self.authority.mode()["actor"], self.authority.mode()["occurred"][:2]), (person.actor(), "20"))
        head = self.authority.ref(CHAIN)
        self.authority.record.turn_away("commit/no", self.authority.ref(LINE), self.commit("no"), "owner")
        self.assertEqual((self.authority.record.tend(), self.authority.ref(CHAIN)), (0, head))  # a pause freezes the refs
        self.authority.set_mode("active")
        for candidate, reason, records in ((self.commit("no"), "owner", 2), (self.commit("no"), None, 2), ("a" * 40, "owner", 0)):
            before, no = len(self.records()), WriterError("reserved", reason=reason)
            with self.assertRaisesRegex(WriterError, "reserved"), self.authority.record.asking("commit/no", candidate):
                raise no
            self.assertEqual(len(self.records()) - before, records)
        self.assertEqual(self.story()[-4:], [("LandingRequested", "no"), ("LandingRefused", "no")] * 2)
        self.assertEqual([r["data"]["reason"] for r in self.records()[-3::2]], ["owner", "trouble"])
        reason = "unreadable path " + os.fsdecode(b"\xff")
        result = self.land("bad-name", evaluate=mock.Mock(side_effect=OSError(reason)))
        self.assertEqual((result["state"], result["reason"]), ("blocked", reason))
        said = self.authority.directory / "refusals" / self.records()[-1]["data"]["text"]["id"]
        self.assertEqual(said.read_text(), "unreadable path \\udcff")

    @cost("tool")
    def test_a_request_names_the_landings_that_led_to_it(self):
        first, second = self.land("first"), self.land("second")
        ids = {row["data"]["line"]: row["id"] for row in self.records() if row["kind"] == "CommitLanded"}
        commit = self.commit("page")
        self.authority.request("projection/page", self.authority.ref(LINE), commit, because={first["after"], second["after"], "a" * 40})
        self.assertEqual(self.records()[-1]["inputs"], sorted([ids[first["after"]], ids[second["after"]]]))
        with mock.patch.object(self.authority.record, "_landed", side_effect=OSError("unavailable")):
            self.assertEqual(self.land("next", because={second["after"]})["state"], "accepted")
        self.assertEqual(self.records()[-2]["inputs"], [])

    @cost("tool")
    def test_itl_declares_the_same_kinds_with_the_same_facts(self):
        declared = tomllib.loads((Path(landing_record.__file__).parents[2] / ".itl/events/landings.toml").read_text())
        for kind, facts in landing_record.KINDS.items():
            named = declared[kind]
            self.assertEqual({*named.get("facts", {}), *named.get("optional", {})}, facts, kind)
        self.assertEqual(set(declared["LandingRefused"]["facts"]["reason"]), set(landing_record.REASONS))


if __name__ == "__main__":
    unittest.main()
