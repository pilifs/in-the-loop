"""The dark run of landings, in a made-up repository: the feed, the box, the comparison, and everything that can go wrong."""
from collections import Counter
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import ROOT  # noqa: E402
from factory.base.problem import Problem  # noqa: E402
from factory.base.refs import PREFIX  # noqa: E402
from factory.commands import dark  # noqa: E402
from factory.landing import commit_writer  # noqa: E402
from factory.rules.files import Files  # noqa: E402
from factory.services import dark_run  # noqa: E402
sys.path.append(str(ROOT / "engine/python"))
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

NOW = datetime(2026, 12, 23, 12, tzinfo=timezone.utc)
FAILED = "verification/results/2026/12/20/20261220-120000-a-job/result.json"
PROBE = """
import os, socket, subprocess, sys
at, repo, private, pid, port = sys.argv[1:]
def tries(name, act):
    try: act()
    except Exception: return
    print(name)
def git(*args): subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True)
tries("own folder", lambda: open(at + "/probe", "w").close())
tries("landed files", lambda: git("cat-file", "-e", "HEAD^{tree}"))
tries("checkout", lambda: open(repo + "/probe", "w").close())
tries("refs", lambda: git("update-ref", "refs/probe", "HEAD"))
tries("ledger", lambda: open(repo + "/.git/itl-writer-v1/events.sqlite").close())
tries("private files", lambda: open(private).close())
tries("sockets", lambda: os.listdir("/run")[0])
tries("processes", lambda: os.kill(int(pid), 0))
tries("network", lambda: socket.create_connection(("127.0.0.1", int(port)), 1))
"""
FULL = """
import sys
from pathlib import Path
from factory.services import dark_run
at = Path(sys.argv[1]); dark_run.REPO = Path(sys.argv[2])
dark_run.prepare(at)
dark_run.prepare = lambda at: None    # or Git would stop first
with (at / "filler").open("wb", buffering=0) as filler:
    try:
        while filler.write(b"0" * 65536): pass
    except OSError: pass
try: dark_run.in_the_box(at)
except Exception as error: print(type(error).__name__, "No space left" in str(error))
(at / "filler").unlink()
inside = dark_run.in_the_box(at)
print(inside["fed"], inside["decided"])
"""


def able() -> bool:
    """Whether this machine has itl and lets a program build the box. A sandbox around the tests may not."""
    return bool(shutil.which("itl") and shutil.which("bwrap")
                and subprocess.run(["bwrap", "--ro-bind", "/", "/", "--unshare-all", "true"], capture_output=True).returncode == 0)


def git(at: Path, *args, data=None) -> str:
    return subprocess.run(["git", "-C", str(at), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                          input=data, capture_output=True, text=True, check=True).stdout.strip()


class Repository:
    """What the commit writer leaves in Git: three landings of the time before the landing record, then the record."""

    def __init__(self, root: Path):
        self.root, self.tips, self.landed = root, {}, 0
        (root / ".git/itl-writer-v1").mkdir()    # the older side's store, which the box hides
        base = self.describe("WriterInitialized", after=self.commit("line", "first"))
        self.git("update-ref", PREFIX + "base", base)
        self.recording = False
        for files in ({"notes.md": "a"}, {"verification/findings.md": "b"}, {FAILED: json.dumps({"id": "20261220-120000-a-job", "status": "failed", "finishedAt": "2026-12-20T12:00:00Z"})}):
            self.land(files)
        self.recording = True
        self.record("LandingRecordStarted", landing=self.tips["journal"], line=self.tips["line"])

    def git(self, *args, data=None) -> str:
        return git(self.root, *args, data=data)

    def commit(self, name: str, text: str) -> str:
        parent = self.tips.get(name)
        self.tips[name] = self.git("commit-tree", self.git("write-tree"), *(["-p", parent] if parent else []), data=text)
        self.git("update-ref", PREFIX + name, self.tips[name])
        if name == "line":
            self.git("update-ref", "HEAD", self.tips[name])
        return self.tips[name]

    def describe(self, kind: str, **said) -> str:
        return self.commit("journal", json.dumps({"schema": "itl-commit-writer/v1", "kind": kind, "repository": "r", "line": "develop", **said}))

    def record(self, kind: str, *inputs, schema="itl-landing-record/v1", **data) -> str:
        return self.commit("record", json.dumps({"schema": schema, "version": 1, "kind": kind, "actor": {"kind": "unknown"}, "inputs": list(inputs),
                                                 "occurred": f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%S.000Z}", "data": data}))

    def land(self, files: dict) -> None:
        self.landed += 1
        before, request = self.tips["line"], {"submission": f"land/brief-{self.landed}/1", "attempt": f"attempt-{self.landed}"}
        for name, text in files.items():
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_text(text)
        self.git("add", "-A")
        after = self.commit("line", f"Landing {self.landed}")
        asked = self.record("LandingRequested", **request, candidate=after, before=before) if self.recording else None
        landing = self.describe("CommitLanded", **request, candidate=after, before=before, after=after, evidence={"changedPaths": sorted(files)})
        if asked:
            self.record("CommitLanded", asked, **request, landing=landing, line=after)


@unittest.skipUnless(able(), "needs itl and bwrap")
class Passes(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        git(self.tmp, "init", "-q", "repo")
        self.repo = Repository(self.tmp / "repo")
        self.enterContext(mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.tmp / "state")}))
        self.enterContext(mock.patch.object(dark_run, "REPO", self.repo.root))
        self.at, self.writer, self.followed = dark_run.folder() / "journal", commit_writer.Authority(self.repo.root), set()
        with self.writer.ledger():
            pass    # makes an empty one

    def run_pass(self) -> dict:
        """One pass as the timer starts it."""
        with mock.patch("sys.stderr"):
            dark_run.main([])
        return dark_run.known()

    def inside(self) -> list[str]:
        self.at.mkdir(parents=True, exist_ok=True)
        return dark_run.box(self.at, sys.executable, "-m", "factory.services.dark_run", "--in-the-box", str(self.at), str(self.repo.root))

    def events(self) -> list:
        """What the journal holds, without when and by which code it was recorded."""
        return [row["event"] for row in dark_run.open_journal(self.at, "test").events()]

    @cost("tool")
    def test_a_pass_copies_what_is_new_and_records_what_follows(self):
        with mock.patch.object(dark_run, "box", side_effect=OSError("no bwrap")):
            self.assertEqual(self.run_pass()["problem"], "OSError: no bwrap")
        self.assertNotIn("problem", self.run_pass())    # it tried again, though nothing was new
        kinds = Counter(event["kind"] for event in self.events())
        self.assertEqual(kinds, {"LandingRequested": 3, "CommitLanded": 3, "LandingRecordStarted": 1, "ProjectionRequested": 2, "JobReceiptObserved": 1, "FollowUpDecided": 3})
        self.repo.land({"verification/findings.md": "c"})
        self.run_pass()
        self.assertEqual(Counter(event["kind"] for event in self.events()) - kinds, {"LandingRequested": 1, "CommitLanded": 1, "ProjectionRequested": 2, "FollowUpDecided": 1})

    @cost("tool")
    def test_the_feed_stops_before_what_nobody_declared(self):
        # A local replacement must not change the record the writer committed.
        substitute = self.repo.git("commit-tree", self.repo.git("write-tree"), data='{"schema":"wrong-version"}')
        self.repo.git("update-ref", "refs/replace/" + self.repo.tips["record"], substitute)
        self.assertIsNone(self.run_pass().get("problem"))
        before = len(self.events())
        self.repo.record("LandingGivenUp", schema="itl-landing-record/v2", submission="x", attempt="y", evidence="z")
        self.assertIn("has the format itl-landing-record/v2, which the feed can't read", self.run_pass()["problem"])
        self.repo.git("update-ref", PREFIX + "record", PREFIX + "record^")
        self.repo.tips["record"] = self.repo.git("rev-parse", PREFIX + "record")
        self.repo.record("SomethingNew", submission="x")
        self.repo.land({"notes.md": "later"})
        status = self.run_pass()
        self.assertIn("SomethingNew", status["problem"])
        self.assertEqual(len(self.events()), before)
        self.assertIn("needs a person: the dark run stopped", dark.line(status, datetime.now(timezone.utc))[0])

    @cost("tool")
    def test_the_box_lets_a_rule_read_and_do_nothing_else(self):
        words = self.inside()
        python = words.index(sys.executable) + 1
        (self.tmp / "private").touch()
        with socket.create_server(("127.0.0.1", 0)) as server:
            probe = ["-c", PROBE, str(self.at), str(self.repo.root), str(self.tmp / "private"), str(os.getpid()), str(server.getsockname()[1])]
            boxed, free = (subprocess.run([*start, *probe], capture_output=True, text=True).stdout.splitlines() for start in (words[:python], [sys.executable]))
        self.assertEqual(boxed, ["own folder", "landed files"])
        self.assertEqual(free, [*boxed, "checkout", "refs", "ledger", "private files", "sockets", "processes", "network"])    # so each probe works

    def older_side(self) -> None:
        """The older side's own code does the follow-up work of every landing that it hasn't seen yet."""
        from factory.briefs import writer_attention
        import writer_projections
        writer = self.writer
        for oid in self.repo.git("rev-list", "--reverse", PREFIX + "journal").split():
            said = json.loads(self.repo.git("log", "-1", "--format=%B", oid))
            if said["kind"] != "CommitLanded" or oid in self.followed:
                continue
            self.followed.add(oid)
            event = {**said, "id": commit_writer.key(["r", oid]), "descriptor": oid}
            with writer.ledger() as ledger:
                ledger.insert_event(event, ["projections", "notify"])
            for worker, act in (("projections", writer_projections.schedule), ("notify", writer_attention.landing)):
                answer = act(writer, event)
                with writer.ledger() as ledger:
                    ledger.db.execute("UPDATE deliveries SET state='done',detail=? WHERE event=? AND consumer=?", (json.dumps(answer), event["id"], worker))

    @cost("tool")
    def test_its_answers_are_compared_with_those_of_the_older_side(self):
        self.older_side()
        status = self.run_pass()
        self.assertEqual((status["landings"], status["same"], status["unexplained"], status["waiting"], status.get("problem")), (3, 3, [], 0, None))
        with mock.patch.object(dark_run, "box", side_effect=OSError("nothing is new, so nobody needs it")):
            self.assertEqual({**self.run_pass(), "at": status["at"]}, status)
        shutil.rmtree(self.at)
        self.at.mkdir()  # the previous pass died before it could repopulate the journal
        self.assertEqual(self.run_pass()["same"], 3)
        self.assertTrue(self.events())
        # A landing that the older side works on later, and one that the two answer differently.
        self.repo.land({"verification/findings.md": "c"})
        self.assertEqual({k: self.run_pass()[k] for k in ("landings", "same", "waiting")}, {"landings": 4, "same": 3, "waiting": 1})
        self.older_side()
        self.assertEqual({k: self.run_pass()[k] for k in ("landings", "same", "waiting")}, {"landings": 4, "same": 4, "waiting": 0})
        # Both layouts can land together. Keep both facts and use the last receipt as the writer did.
        self.repo.land({"verification/results/a/result.json": '{"id":"a","status":"failed"}',
                        "verification/results/undated/a/result.json": '{"id":"a","status":"passed"}'})
        self.older_side()
        status = self.run_pass()
        self.assertEqual((status["same"], status.get("problem")), (5, None))
        self.assertEqual(sum(e["kind"] == "JobReceiptObserved" and e["item"] == "job/a" for e in self.events()), 2)
        with mock.patch("writer_projections.wanted", return_value=([], {"metrics"}, [])):
            self.repo.land({"notes.md": "d"})
            self.older_side()
        status = self.run_pass()
        self.assertEqual((status["same"], status["waiting"]), (5, 0))
        self.assertEqual([row["what"] for row in status["unexplained"]], [["projections: - metrics"]])
        self.assertIn("answers 1 landing(s) differently", dark.line(status, datetime.now(timezone.utc))[0])

    def instead_of_itl(self, does: str) -> None:
        """Put a program in front of the real itl in the box. It counts its calls in $n, and `real` is what it was asked to do."""
        self.at.mkdir(parents=True, exist_ok=True)
        shutil.copy2(dark_run.program(), self.at / "itl")    # the box sees nothing else that isn't bound
        shim = self.tmp / "bin/itl"
        shim.parent.mkdir(exist_ok=True)
        shim.write_text(f'#!/bin/sh\nat={self.at}\n[ -n "$ITL" ] || exec "$at/itl" "$@"\nn=$(($(cat $at/calls 2>/dev/null || echo 0) + 1)); echo $n > $at/calls\n'
                        f'verb=$2\nreal() {{ "$at/itl" "$@"; }}\n{does}\nexec "$at/itl" "$@"\n')
        shim.chmod(0o755)
        self.enterContext(mock.patch.dict(os.environ, {"PATH": f"{shim.parent}:{os.environ['PATH']}"}))

    @cost("tool")
    def test_a_pass_killed_at_any_step_loses_and_doubles_nothing(self):
        self.run_pass()
        whole = self.events()
        shutil.rmtree(self.at)
        # The pass dies at its Nth call of itl, just before that is carried out or just after.
        self.instead_of_itl('if [ $n = "$(cat $at/dies)" ]; then [ -e $at/after ] && real "$@" > /dev/null; kill -9 $PPID; exit; fi')
        deaths = 0
        for step in range(1, 30):
            for after in (False, True):
                (self.at / "calls").unlink(missing_ok=True)
                (self.at / "dies").write_text(str(step))
                (self.at / "after").touch() if after else (self.at / "after").unlink(missing_ok=True)
                status = self.run_pass()
                deaths += "problem" in status
            if "problem" not in status:
                break
        self.assertGreater(deaths, 10)
        self.assertEqual(status["landings"], 3)
        self.assertCountEqual(self.events(), whole)

    @cost("tool")
    def test_the_slower_of_two_feeds_is_refused(self):
        from itl_work import Refused
        self.at.mkdir(parents=True)
        dark_run.prepare(self.at)
        slow, fast = (dark_run.open_journal(self.at, name) for name in ("slow", "fast"))
        happened = dark_run.happened

        def overtaken(after):
            rows = list(happened(after))
            self.repo.land({"notes.md": "in between"})
            with mock.patch.object(dark_run, "happened", happened):
                dark_run.feed(fast)
            return rows
        with mock.patch.object(dark_run, "happened", overtaken), self.assertRaises(Refused) as no:
            dark_run.feed(slow)
        self.assertEqual(no.exception.reason, "generationMoved")
        self.assertEqual((dark_run.feed(slow), len(self.events())), (0, 9))

    @cost("tool")
    def test_a_lost_reply_is_asked_for_again(self):
        self.older_side()
        # Of every two requests to write, this itl carries out the first and dies before it answers.
        self.instead_of_itl('if [ $verb = apply ]; then if [ -e $at/lost ]; then rm $at/lost; else real "$@" > $at/lost; echo x >> $at/losses; exit 9; fi; fi')
        status = self.run_pass()
        self.assertGreaterEqual(len((self.at / "losses").read_text().split()), 3)
        self.assertEqual((status["same"], status["unexplained"], status.get("problem")), (3, [], None))
        self.assertEqual(len(self.events()), 13)

    @cost("tool")
    def test_after_a_full_disk_it_goes_on_from_its_place(self):
        words = self.inside()
        at = words.index("--bind")
        words[at:at + 3] = ["--size", str(8 << 20), "--tmpfs", str(self.at)]    # the journal gets a disk of 8 MB
        script = words.index(sys.executable)
        done = subprocess.run([*words[:script + 1], "-c", FULL, str(self.at), str(self.repo.root)], capture_output=True, text=True)
        self.assertEqual(done.stdout.splitlines(), ["Unrecorded True", "4 3"], done.stderr)

    @cost("tool")
    def test_work_that_a_wrong_clock_holds_until_tomorrow_is_taken_back(self):
        self.run_pass()
        self.repo.land({"verification/findings.md": "c"})
        from itl_work import claim
        work = dark_run.open_journal(self.at, "test")
        dark_run.feed(work)
        self.assertEqual(len(work.one(claim(dark_run.WORKER, 86400))["work"]), 1)
        self.assertEqual(self.run_pass()["landings"], 4)

    @cost("tool")
    def test_a_rule_that_fails_ends_the_pass_after_what_came_before(self):
        self.run_pass()
        for name in "bcd":
            self.repo.land({"verification/findings.md": name})
        work = dark_run.open_journal(self.at, "test", "here")
        dark_run.feed(work)
        follows, asked = dark_run.follows, []

        def fails(files, landing):
            asked.append(landing["data"]["line"])
            if len(asked) == 2:
                raise KeyError("a rule's mistake")
            return follows(files, landing)
        with mock.patch.object(dark_run, "follows", fails), self.assertRaises(Problem) as no:
            dark_run.decide(work, Files(self.repo.root))
        self.assertIn(f"{asked[1][:12]}. KeyError: \"a rule's mistake\"", str(no.exception))
        self.assertEqual([len(asked), dark_run.decide(work, Files(self.repo.root))], [2, 2])
        landing = next(work.events(kind="CommitLanded"))["event"]
        for field in ("line", "submission", "attempt"):
            wrong = {**landing, "data": {**landing["data"], field: "0" * 40}}
            with self.subTest(field=field), self.assertRaisesRegex(Problem, "descriptor disagree"):
                list(follows(Files(self.repo.root), wrong))
        # Never let a second event overwrite the first comparison under the same descriptor.
        duplicate = {**landing, "id": "second"}
        both = mock.Mock()
        both.events.return_value = [{"recorded": {"at": 1000}, "event": event} for event in (landing, duplicate)]
        with self.assertRaisesRegex(Problem, "same Git descriptor"):
            dark_run.answers(both)


class Words(unittest.TestCase):
    """What people see, without a journal."""
    STATUS = {"at": NOW.isoformat(), "landings": 1500, "same": 1490, "explained": {"Old code.": 10}, "unexplained": [], "waiting": 0, "last": NOW.isoformat(), "live": 3, "briefs": 1}

    def test_it_asks_for_a_person_only_if_something_is_wrong(self):
        cases = [({}, "1,500 landings decided beside the older side, no unexplained difference"),
                 ({"problem": "a new kind"}, "needs a person: the dark run stopped: a new kind."),
                 ({"unexplained": [{"line": "a" * 40, "what": ["x"]}]}, "needs a person: the dark run answers 1 landing(s) differently"),
                 ({"at": (NOW - timedelta(minutes=11)).isoformat()}, "needs a person: no dark run since 11:49Z."),
                 ({"at": (NOW + timedelta(days=1)).isoformat()}, "1,500 landings decided")]    # the clock was set back since
        for change, said in cases:
            with self.subTest(said):
                self.assertTrue(dark.line({**self.STATUS, **change}, NOW)[0].startswith(said))
        self.assertEqual(dark.line(None, NOW), [])
        for change in ({"waiting": 1}, {"problem": "not available"}):
            self.assertIn("  1 history: not yet", dark.said({**self.STATUS, **change}, NOW))
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(dark_run, "folder", return_value=Path(folder)):
            self.assertIsNone(dark_run.known())
            for data in ("{", "[]", "{}", '{"at":"2026-12-23","landings":1}', json.dumps({**self.STATUS, "unexplained": [None]})):
                (Path(folder) / "status.json").write_text(data)
                status = dark_run.known()
                self.assertIn("cannot read", dark.line(status, NOW)[0])
                self.assertIn("  1 history: not yet", dark.said(status, NOW))
        self.assertLessEqual(len([line for line in dark.said(self.STATUS, NOW) if not line.startswith("explained")]), 15)

    def test_a_landing_counts_as_live_only_if_landed_rules_of_today_decided_it_soon(self):
        at = NOW.timestamp()
        row = {"occurred": NOW.isoformat(), "at": at + 5, "code": "b" * 12}
        git = {"log": "b" * 40, "rev-list": "d" * 40 + "\n" + "c" * 40}    # b changed a rule after a, then came c and d
        with mock.patch.object(dark_run, "git", side_effect=lambda verb, *_: git[verb]):
            self.assertFalse(dark_run.live([row], [dark_run], at + 1))  # imported when the journal was rebuilt
            self.assertFalse(dark_run.live([row | {"at": at - 1}], [dark_run], at - 2))
            counts = [bool(dark_run.live([row | change], [dark_run], at - 1)) for change in (
                {}, {"code": "d" * 12}, {"code": "a" * 12}, {"code": "b" * 12 + "-changed"}, {"at": at + 7200}, {"at": None}, {"occurred": None})]
        self.assertEqual(counts, [True, True, False, False, False, False, False])

        import replay
        import sqlite3
        component = next(replay.components(["landings"]))
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE commands(kind, state, payload)")
        for run, leg, entry in (("a", "1", "a"), ("a-setup", "1", "a"), ("a-setup", "2", "b")):
            db.execute("INSERT INTO commands VALUES ('ContinueRun','completed',?)", (json.dumps(dict(run=run, leg=leg, entry=entry)),))
        with mock.patch.object(component, "_ledger", return_value=db):
            names = ["land/a-setup/1/change", "land/a/1/change", "land/unbound/1/change", "commit/other"]
            self.assertEqual(component.brief_count(None, names), 1)
            self.assertEqual(component.brief_count(None, [*names, "land/a-setup/2/change"]), 2)


if __name__ == "__main__":
    unittest.main()
