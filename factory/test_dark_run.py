"""The dark run of landings, in a made-up repository: the feed, the box, the comparison, and everything that can go wrong."""
from collections import Counter
import contextlib
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import ROOT  # noqa: E402
from factory.base.problem import Problem  # noqa: E402
from factory.base.refs import PREFIX, key  # noqa: E402
from factory.commands import dark  # noqa: E402
from factory.landing import commit_writer  # noqa: E402
from factory.rules import findings  # noqa: E402
from factory.rules.files import Files  # noqa: E402
from factory.services import dark_box, dark_run, effects  # noqa: E402
sys.path.append(str(ROOT / "engine/python"))
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from build.checks.own_git import setUpModule  # noqa: E402, F401

NOW = datetime(2026, 12, 23, 12, tzinfo=timezone.utc)
PAIR = {"url": "https://github.com/fixture/project/pull/4", "schema": "project-pr-comparison/v1", "kind": "landed", "entry": "fixture", "before": "1" * 40, "after": "2" * 40}
CASE = f"verification/projects/fixture/project/4/{PAIR['before']}-{PAIR['after']}"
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
from factory.services import dark_box
at = Path(sys.argv[1]); dark_box.REPO = Path(sys.argv[2])
dark_box.prepare(at)
dark_box.prepare = lambda at: None    # or Git would stop first
work = dark_box.open_journal(at, "test")
from itl_work import put
work.apply(*(put(f"room/{n}", n, 0) for n in range(4000)))    # uses up what an itl sets aside for small writes
with (at / "filler").open("wb", buffering=0) as filler:
    try:
        while filler.write(b"0" * 65536): pass
    except OSError: pass
try: dark_box.in_the_box(at)
except Exception as error: print(type(error).__name__, "No space left" in str(error))
(at / "filler").unlink()
inside = dark_box.in_the_box(at)
print(inside["fed"], inside["decided"])
"""


def able() -> bool:
    """Whether this machine has itl and lets a program build the box. A sandbox around the tests may not."""
    return bool(shutil.which("itl") and shutil.which("bwrap")
                and subprocess.run(["bwrap", "--ro-bind", "/", "/", "--unshare-all", "true"], capture_output=True).returncode == 0)


def git(at: Path, *args, data=None) -> str:
    return subprocess.run(["git", "-C", str(at), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                          input=data, capture_output=True, text=True, check=True).stdout.strip()


def instead_of_itl(test, at: Path, does: str) -> None:
    """Put a program in front of the real itl in the box of the journal AT. It counts its calls in $n, and `real` is what it was asked to do."""
    at.mkdir(parents=True, exist_ok=True)
    shutil.copy2(dark_box.program(), at / "itl")    # the box sees nothing else that isn't bound
    shim = test.tmp / "bin/itl"
    shim.parent.mkdir(exist_ok=True)
    shim.write_text(f'#!/bin/sh\nat={at}\n[ -n "$ITL" ] || exec "$at/itl" "$@"\nn=$(($(cat $at/calls 2>/dev/null || echo 0) + 1)); echo $n > $at/calls\n'
                    f'verb=$2\nreal() {{ "$at/itl" "$@"; }}\n{does}\nexec "$at/itl" "$@"\n')
    shim.chmod(0o755)
    test.enterContext(mock.patch.dict(os.environ, {"PATH": f"{shim.parent}:{os.environ['PATH']}"}))


class Repository:
    """What the commit writer leaves in Git: four landings of the time before the landing record, then the record."""

    def __init__(self, root: Path):
        self.root, self.tips, self.landed = root, {}, 0
        (root / ".git/itl-writer-v1").mkdir()    # the older side's store, which the box hides
        base = self.describe("WriterInitialized", after=self.commit("line", "first"))
        self.git("update-ref", PREFIX + "base", base)
        self.recording = False
        for files in ({"notes.md": "a"}, {"verification/findings.md": "b"}, {FAILED: json.dumps({"id": "20261220-120000-a-job", "status": "failed", "finishedAt": "2026-12-20T12:00:00Z"})},
                      {CASE + "/comparison.json": json.dumps(PAIR)}):
            self.land(files)
        self.recording = True
        self.record("LandingRecordStarted", landing=self.tips["journal"], line=self.tips["line"])
        turned_away = {"submission": "commit/x", "candidate": base}
        self.record("LandingRefused", self.record("LandingRequested", **turned_away, before=base), **turned_away, reason="parent", text={"in": "nowhere"})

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

    def land(self, files: dict, *because, logs=(), submission="", **evidence) -> str:
        self.landed += 1
        before, request = self.tips["line"], {"submission": submission or f"land/brief-{self.landed}/1", "attempt": f"attempt-{self.landed}"}
        for name, text in files.items():
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_text(text)
        self.git("add", "-A")
        after = self.commit("line", f"Landing {self.landed}")
        asked = self.record("LandingRequested", *because, **request, candidate=after, before=before) if self.recording else None
        landing = self.describe("CommitLanded", **request, candidate=after, before=before, after=after, evidence={
            "changedPaths": sorted(files), "bindings": [{"session": session, "sha256": log} for session, log in logs], **evidence})
        if asked:
            self.record("CommitLanded", asked, **request, landing=landing, line=after)
        return landing


@unittest.skipUnless(able(), "needs itl and bwrap")
class Passes(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        git(self.tmp, "init", "-q", "repo")
        self.repo = Repository(self.tmp / "repo")
        self.enterContext(mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.tmp / "state"), "ITL_ORIGINALS_HOME": str(self.tmp)}))
        self.enterContext(mock.patch.object(dark_box, "REPO", self.repo.root))
        self.at, self.writer, self.followed = dark_run.folder() / "journal", commit_writer.Authority(self.repo.root), set()
        with self.writer.ledger():
            pass    # makes an empty one

    def run_pass(self) -> dict:
        """One pass as the timer starts it."""
        with mock.patch("sys.stderr"):
            dark_run.main()
        return dark_run.known()

    def requests(self) -> dict:
        """Each request for a review, and what became of it."""
        return {row["event"]["id"]: row["command"]["state"] for row in dark_box.open_journal(self.at, "test").events(kind="PrepareReview")}

    def inside(self) -> list[str]:
        self.at.mkdir(parents=True, exist_ok=True)
        return dark_run.box(self.at, sys.executable, "-m", "factory.services.dark_box", str(self.at), str(self.repo.root))

    def events(self) -> list:
        """What the journal holds, without when and by which code it was recorded."""
        return [row["event"] for row in dark_box.open_journal(self.at, "test").events()]

    @cost("tool")
    def test_a_pass_copies_what_is_new_and_records_what_follows(self):
        with mock.patch.object(dark_run, "box", side_effect=OSError("no bwrap")):
            self.assertEqual(self.run_pass()["problem"], "OSError: no bwrap")
        self.assertNotIn("problem", self.run_pass())    # it tried again, though nothing was new
        kinds = Counter(event["kind"] for event in self.events())
        self.assertEqual(kinds, {"LandingRequested": 5, "LandingRefused": 1, "CommitLanded": 4, "LandingRecordStarted": 1, "ProjectionRequested": 3, "FindingsNumbered": 1,
                                 "JobReceiptObserved": 1, "ReviewEvidenceAvailable": 1, "ReviewWaiting": 1, "FollowUpDecided": 4})
        self.repo.land({"verification/findings.md": "c"}, self.repo.tips["record"])
        self.run_pass()
        self.assertEqual(Counter(event["kind"] for event in self.events()) - kinds, {"LandingRequested": 1, "CommitLanded": 1, "ProjectionRequested": 2, "FindingsNumbered": 1, "FollowUpDecided": 1})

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
    def test_a_kind_that_changed_without_a_new_version_is_a_clear_problem(self):
        self.at.mkdir(parents=True)
        dark_box.prepare(self.at)
        shared, own = dark_box.KINDS
        changed = self.tmp / own.name
        changed.write_text(own.read_text().replace('follows = "number"', 'follows = "name"'))
        with mock.patch.object(dark_box, "KINDS", (shared, changed)), self.assertRaisesRegex(Problem, "work kinds update` says: .*FollowUpDecided 1 is in the journal with other facts"):
            dark_box.prepare(self.at)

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
        import writer_reviews
        writer = self.writer
        for oid in self.repo.git("rev-list", "--reverse", PREFIX + "journal").split():
            said = json.loads(self.repo.git("log", "-1", "--format=%B", oid))
            if said["kind"] != "CommitLanded" or oid in self.followed:
                continue
            self.followed.add(oid)
            event = {**said, "id": commit_writer.key(["r", oid]), "descriptor": oid}
            with writer.ledger() as ledger:
                ledger.insert_event(event, ["projections", "notify", "private-transfer"])
            self.settle(event["id"], "private-transfer", {"occurrences": [self.upload(**cut) for cut in said["evidence"]["bindings"]]})
            for worker, act in (("projections", writer_projections.schedule), ("notify", writer_attention.landing)):
                self.settle(event["id"], worker, act(writer, event))
        for id_, asked in self.pending("finding-numbers"):    # the only finding so far gets the first number, in a commit of its own
            revision = json.loads(asked)["revision"]
            new = "VF-NEW-" in self.repo.git("show", revision + ":verification/findings.md")
            if new:
                self.repo.land({findings.MAP: json.dumps({"numbered": {"VF-NEW-slow-start": "VF-001"}}), "verification/findings.md": "## VF-001: Slow start\n"})
            self.settle(id_, "finding-numbers", {"files": {findings.MAP: "x"} if new else {}, "revision": self.repo.tips["line"] if new else revision})
        for id_, evidence in self.pending("review-intake"):
            try:
                self.settle(id_, "review-intake", writer_reviews.intake(writer, json.loads(evidence)))
            except commit_writer.WriterError as no:
                self.settle(id_, "review-intake", {"state": "blocked", "reason": str(no)})

    def pending(self, worker: str) -> list:
        with self.writer.ledger() as ledger:
            return ledger.db.execute("SELECT id, payload FROM events JOIN deliveries ON event = id WHERE consumer = ? AND state = 'pending'", (worker,)).fetchall()

    def upload(self, session: str, sha256: str, verified="2026-12-23T12:00:00Z") -> str:
        """What the private archive writes down about a log."""
        with contextlib.closing(sqlite3.connect(self.tmp / "journal.sqlite")) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS occurrences (id PRIMARY KEY, session, logical, verified_at, state, kind, access)")
            db.execute("CREATE TABLE IF NOT EXISTS needs (occurrence PRIMARY KEY, digest, encoding)")
            db.execute("INSERT OR REPLACE INTO occurrences VALUES (?, ?, ?, ?, ?, 'trace-log', 'ordinary')", (
                session + sha256[:4], session, f"llm-dlc/traces/{session}/logs/{sha256}.jsonl.gz", verified, "remote_verified" if verified else "locally_sealed"))
            db.execute("INSERT OR REPLACE INTO needs VALUES (?, ?, 'gzip')", (session + sha256[:4], sha256))
        return session + sha256[:4]

    def settle(self, event: str, worker: str, answer: dict) -> None:
        with self.writer.ledger() as ledger:
            ledger.db.execute("UPDATE deliveries SET state=?,detail=? WHERE event=? AND consumer=?",
                              (answer["state"] if answer.get("state") in ("waiting", "blocked") else "done", json.dumps(answer), event, worker))

    def counts(self, status: dict) -> list[tuple]:
        """Of landings and of evidence: all, the same, explained, unexplained, not finished on the older side."""
        return [self.count(status["compared"][name]) for name in ("landings", "reviews")]

    def count(self, found: dict) -> tuple:
        return found["all"], found["same"], sum(found["explained"].values()), len(found["unexplained"]), found["waiting"]

    @cost("tool")
    def test_its_answers_are_compared_with_those_of_the_older_side(self):
        self.older_side()
        status = self.run_pass()
        self.assertEqual((self.counts(status), status.get("problem")), ([(4, 4, 0, 0, 0), (1, 1, 0, 0, 0)], None))
        with mock.patch.object(dark_run, "box", side_effect=OSError("nothing is new, so nobody needs it")):
            self.assertEqual({**self.run_pass(), "at": status["at"]}, status)
        # Handing work over is new, although nothing lands.
        for works in (["uploads"], []):
            self.writer.hand_over(works)
            self.assertEqual([name for name, one in self.run_pass()["effects"].items() if one["itl"]], works)
        shutil.rmtree(self.at)
        self.at.mkdir()  # interrupted just after creating the directory
        self.assertEqual(self.counts(self.run_pass()), self.counts(status))
        self.assertTrue(self.events())
        # The case gets its plan, so both pieces of evidence are ready here, while the older side still has to look.
        self.repo.land({CASE + "/plan.json": "{}"})
        self.assertEqual(self.counts(self.run_pass()), [(5, 4, 0, 0, 1), (2, 0, 0, 0, 2)])
        self.older_side()
        self.assertEqual(self.counts(self.run_pass()), [(5, 5, 0, 0, 0), (2, 2, 0, 0, 0)])
        # A landing that the two answer differently, so only one has its evidence. And a review that the older side gave up.
        with mock.patch("writer_projections.wanted", return_value=([{"case": CASE}], {"metrics"}, [])):
            self.repo.land({"notes.md": "d"})
            self.older_side()
        with self.writer.ledger() as ledger:
            ledger.db.execute("""UPDATE deliveries SET state = 'blocked', detail = '{}' WHERE consumer = 'review-intake'
                                 AND event = (SELECT event FROM deliveries JOIN events ON id = event WHERE consumer = 'review-intake' ORDER BY seq LIMIT 1)""")
        status = self.run_pass()
        self.assertEqual((self.counts(status)[0], self.counts(status)[1][3:]), ((6, 5, 0, 1, 0), (0, 0)))
        self.assertEqual({why.split(".")[0] for why in status["compared"]["reviews"]["explained"]},
                         {"Only the older side has this evidence", "The older side gave up while requesting the review, or a review had the evidence already"})
        self.assertIn("gives 1 answer(s) that differ", dark.line(status, datetime.now(timezone.utc))[0])
        # Somebody explains it, and the next pass sees that although nothing has landed.
        row, = status["compared"]["landings"]["unexplained"]
        self.assertEqual(len(row["what"]), 2)
        with mock.patch("replay.agreement", return_value="pin"), mock.patch("replay.known", return_value={"The rule was wrong.": {row["id"]: "pin"}}):
            self.assertEqual(self.counts(self.run_pass())[0], (6, 5, 1, 0, 0))

        # The same job can land in two layouts with different receipts for the same case.
        job = {"id": "a", "job": {"spec": {"labels": {"proof-case": [CASE]}}}}
        self.repo.land({"verification/results/a/result.json": json.dumps(dict(job, status="failed")),
                        "verification/results/undated/a/result.json": json.dumps(dict(job, status="passed"))})
        self.older_side()
        self.assertEqual(self.counts(self.run_pass()), [(7, 6, 0, 1, 0), (5, 3, 2, 0, 0)])
        self.assertEqual([e["data"]["reason"] for e in self.events() if e["kind"] == "ReviewRefused"], ["copies-differ"] * 2)
        self.assertEqual(sum(e["kind"] == "JobReceiptObserved" and e["item"] == "job/a" for e in self.events()), 2)
        # A missing review with no matching explanation for its landing must remain visible.
        older = dark_run.older_side()
        line = self.repo.tips["line"]
        key = dark_run.of_evidence(line, CASE, {"job": "absent"})
        older["reviews"][1][key] = "extra", line, {"waitsFor": None, "member": None}
        changed = dark_run.compare(dark_box.open_journal(self.at, "test"), older)
        self.assertEqual(self.counts(changed)[1], (6, 3, 2, 1, 0))

    @cost("tool")
    def test_a_review_waits_until_its_case_is_complete(self):
        self.run_pass()
        said = [(event["kind"], event["data"].get("missing")) for event in self.events() if event["item"] == "review/" + CASE]
        self.assertEqual(said, [("ReviewEvidenceAvailable", None), ("ReviewWaiting", "plan.json")])
        # What was ready once is not asked about again.
        for text in ("{}", "{ }"):
            self.repo.land({CASE + "/plan.json": text})
        self.run_pass()
        first, waits, second, *more = (event for event in self.events() if event["item"] == "review/" + CASE)
        names = [event["id"] for event in more if event["kind"] == "PrepareReview"]
        self.assertEqual([(event["kind"], event["inputs"], event["data"].get("request")) for event in more], [
            ("PrepareReview", [first["id"]], None), ("ReviewReady", [first["id"]], names[0]), ("ReviewReady", [second["id"]], names[0]),
            ("ReviewEvidenceAvailable", second["inputs"][:0] + more[3]["inputs"], None),
            ("PrepareReview", [more[3]["id"]], None), ("ReviewReady", [more[3]["id"]], names[1])])
        self.assertEqual(self.requests(), {names[0]: "cancelled", names[1]: "recorded"})    # only the latest counts

        # A caller's comparison can be missing after the assessment itself is ready.
        case = CASE + "/assessments/a"
        job = {"id": "a", "status": "passed", "job": {"spec": {"case": PAIR["entry"],
               "labels": {"proof-case": [case + "/callers/b"]}}}}
        self.repo.land({case + "/comparison.json": json.dumps(dict(PAIR, assessment="a")), case + "/plan.json": "{}",
                        "verification/results/a/result.json": json.dumps(job)})
        self.older_side()
        self.assertEqual(self.counts(self.run_pass())[1], (5, 5, 0, 0, 0))

    @cost("tool")
    def test_reviews_are_requested_and_settled_as_on_the_older_side(self):
        """The older side's own code makes the requests. Only the reviews are made up."""
        def result(job: str) -> dict:
            return {f"verification/results/{job}/result.json": json.dumps(
                {"id": job, "status": "passed", "sourceCommit": "c" * 40, "outputs": [], "job": {"spec": {"labels": {"proof-case": [CASE]}}}})}

        def both(*files: dict) -> tuple:
            for file in files:
                self.repo.land(file)
                self.older_side()
            status = self.run_pass()
            self.assertIsNone(status.get("problem"))
            return self.count(status["compared"]["reviews"]), self.count(status["compared"]["requests"])

        def in_force() -> str:
            name, = (name for name, state in self.requests().items() if state == "recorded")
            return name

        def published(name: str) -> dict:
            landing = self.repo.land({CASE + "/review.json": json.dumps(name)}, submission="review/" + name)
            with self.writer.ledger() as ledger, ledger.transaction():
                ledger.answer(name, "completed", {"submission": "review/" + name, "revision": self.repo.tips["line"]})
            return {"landing": landing, "line": self.repo.tips["line"]}
        self.assertEqual(both({CASE + "/plan.json": "{}"}), ((2, 2, 0, 0, 0), (1, 1, 0, 0, 0)))
        there = published(name := in_force())
        self.assertEqual((both({})[1], self.requests()), ((1, 1, 0, 0, 0), {name: "completed"}))
        # Another attempt finds the review there already. That settles nothing a second time.
        late, line = {"submission": "review/" + name, "attempt": "late"}, there["line"]
        self.repo.record("SubmissionSatisfied", self.repo.record("LandingRequested", **late, candidate=line, before=line), **late, **there)
        self.assertEqual(both({CASE + "/plan.json": "{ }"})[1], (2, 2, 0, 0, 0))
        self.assertEqual(sum(event["kind"] == "ReviewSettled" for event in self.events()), 1)
        # A review for a plan that has changed since would be a difference.
        name = in_force()
        self.repo.land({CASE + "/plan.json": "{  }"})
        published(name)
        self.assertEqual(both({})[1], (3, 2, 0, 1, 0))
        self.assertEqual([row["what"] for row in dark_run.known()["compared"]["requests"]["unexplained"]], [["current: null → false"]])
        # The second result alone would make a review without the first, so both sides refuse it.
        self.assertEqual(both(result("a"), result("b")), ((6, 6, 0, 0, 0), (3, 2, 0, 1, 0)))
        self.assertEqual([event["data"]["jobs"] for event in self.events() if event["kind"] == "ReviewRefused"], [["a"]])
        # With a new plan it can count. The older side doesn't ask again once it has given up, and that shows.
        self.assertEqual(both({CASE + "/plan.json": "{   }"})[1], (4, 1, 0, 2, 1))

    @cost("tool")
    def test_another_form_starts_a_journal_of_its_own(self):
        """Otherwise older landings would lack what the rules now say about each, and all of them would differ."""
        self.run_pass()
        (self.at / "older").touch()
        self.run_pass()
        self.assertTrue((self.at / "older").exists())
        # The status can be lost independently of the journal. A second checkout must never rebuild over it.
        status = self.at.parent / "status.json"
        saved = status.read_bytes()
        with mock.patch.object(dark_box, "REPO", self.tmp / "other"), mock.patch.object(dark_run, "one_pass") as run:
            for content in (saved, b"{", None):
                if content is None:
                    status.unlink()
                else:
                    status.write_bytes(content)
                with self.assertRaisesRegex(Problem, "belongs to"):
                    dark_run.main()
            run.assert_not_called()
        status.write_bytes(saved)
        with mock.patch.object(dark_box, "FORM", 0):
            with mock.patch.object(shutil, "rmtree", side_effect=PermissionError("journal busy")):
                self.assertIn("journal busy", self.run_pass()["problem"])
            self.assertTrue((self.at / "older").exists())
            self.assertNotIn("problem", self.run_pass())
            self.assertEqual(((self.at / "older").exists(), len(self.events()) > 0), (False, True))

    @cost("tool")
    def test_the_version_speaks_for_all_code_that_a_rule_uses(self):
        """A rule that loads something of ours later could otherwise run changed code under the name of the landed one."""
        late = "import sys\nfrom pathlib import Path\nfrom factory.services import dark_box\ndark_box.REPO, rule = Path(sys.argv[2]), dark_box.decided\n" \
               "def decided(*given):\n    if sum(1 for _ in given[2].waiting): import retired\n    return rule(*given)\ndark_box.decided = decided\n" \
               "try: dark_box.in_the_box(Path(sys.argv[1]))\nexcept Exception as no: print(no)"
        self.at.mkdir(parents=True)
        self.repo.land({"notes.md": "d"})
        done = subprocess.run(dark_run.box(self.at, sys.executable, "-c", late, str(self.at), str(self.repo.root)), capture_output=True, text=True)
        self.assertRegex(done.stdout, "a rule loaded .*retired.py.* after the version was named", done.stderr)
        # What it decided then isn't recorded, and the next pass decides it again. What came before stays.
        decided = sum(event["kind"] == "FollowUpDecided" for event in self.events())
        self.assertEqual((decided, self.run_pass().get("problem")), (4, None))
        self.assertEqual(sum(event["kind"] == "FollowUpDecided" for event in self.events()), 5)

    @cost("tool")
    def test_the_effects_of_a_landing_are_compared_too(self):
        """Which logs went to the private archive, and which number a new finding got."""
        with self.assertRaises(commit_writer.WriterError):
            findings.landed(Files(self.repo.root), "a" * 40)
        self.repo.land({"notes.md": "e", "verification/findings.md": "## VF-NEW-slow-start: Slow start\n"}, logs=[("one", "a" * 64), ("two", "b" * 64)])
        self.older_side()
        self.older_side()    # and once more for the landing that wrote the number
        status = self.run_pass()
        self.assertEqual(([self.count(status["compared"][name]) for name in ("uploads", "numbers")], status.get("problem")), ([(6, 6, 0, 0, 0), (3, 3, 0, 0, 0)], None))
        self.assertEqual([e["data"]["numbers"] for e in self.events() if e["kind"] == "FindingsNumbered"], [{}, {"VF-NEW-slow-start": "VF-001"}, {}])
        self.assertEqual([len(e["data"]["logs"]) for e in self.events() if e["kind"] == "LogsNeeded"], [2])
        self.upload("two", "b" * 64, verified=None)    # as if the archive had never confirmed one of them
        self.repo.land({"notes.md": "f"})
        found = self.run_pass()["compared"]["uploads"]
        self.assertEqual(["not confirmed" in str(row["what"]) for row in found["unexplained"]], [True])

    @cost("tool")
    def test_what_itl_cannot_do_holds_nothing_up_and_a_person_hears_of_it(self):
        """Also if everything takes long, since each pass has to end."""
        from itl_work import claim, settle
        for session in ("bad", "one", "two"):
            self.repo.land({"notes.md": session}, logs=[(session, "a" * 64)])
        self.writer.hand_over(["uploads"])
        did, there, clock, takes = [], set(), [0], [0]

        def act(_authority, _work, event):
            did.append(event["data"]["logs"][0]["session"])
            clock[0] += takes[0]
            if did[-1] == "bad":
                raise ValueError("no")
            there.add(event["id"])
        seen = lambda _authority, events: [event for event in events if event["id"] in there]  # noqa: E731
        self.enterContext(mock.patch.dict(effects.WORKS, uploads=(seen, act)))
        self.enterContext(mock.patch.object(effects, "time", mock.Mock(monotonic=lambda: clock[0])))
        for tried, open_, failed in (("bad", 3, None), ("one two bad", 1, None), ("bad", 1, "ValueError: no"),
                                     ("three", 2, "ValueError: no"), ("four", 1, "ValueError: no"), ("bad", 1, "ValueError: no")):
            if tried == "three":
                takes[0] = effects.SPEND
                for session in ("three", "four"):
                    self.repo.land({"notes.md": session}, logs=[(session, "a" * 64)])
            with self.subTest(tried):
                did.clear()
                status = self.run_pass()
                self.assertEqual((" ".join(did), status["effects"]["uploads"]), (tried, {"itl": True, "open": open_, "failed": failed}))
                self.assertEqual("gives everything back" in dark.line(status, datetime.now(timezone.utc))[0], bool(failed))
        self.writer.hand_over([])
        self.assertFalse(self.run_pass()["effects"]["uploads"]["itl"])
        self.assertNotIn("itl can't", dark.line(dark_run.known(), datetime.now(timezone.utc))[0])
        rows = dark_box.open_journal(self.at, "test").events(consumer="uploads", data=False)
        self.assertEqual([one["try"] for row in rows for one in row["consumers"] if one["consumer"] == "uploads"], [4, 1, 1, 1, 1])
        # It does nothing that it can't claim.
        work = dark_box.open_journal(self.at, "test")
        held = work.one(claim("uploads", 60))
        work.apply(settle("uploads", held["work"][0]["event"]["id"], held["claim"], "retry", after=3600))
        self.writer.hand_over(["uploads"])
        did.clear()
        self.assertEqual((self.run_pass().get("problem"), did), (None, []))

    def instead_of_itl(self, does: str) -> None:
        instead_of_itl(self, self.at, does)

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
        self.assertCountEqual(self.events(), whole)

    @cost("tool")
    def test_the_slower_of_two_feeds_is_refused(self):
        from itl_work import Refused
        self.at.mkdir(parents=True)
        dark_box.prepare(self.at)
        slow, fast = (dark_box.open_journal(self.at, name) for name in ("slow", "fast"))
        happened = dark_box.happened

        def overtaken(after):
            rows = list(happened(after))
            self.repo.land({"notes.md": "in between"})
            with mock.patch.object(dark_box, "happened", happened):
                dark_box.feed(fast)
            return rows
        with mock.patch.object(dark_box, "happened", overtaken), self.assertRaises(Refused) as no:
            dark_box.feed(slow)
        self.assertEqual(no.exception.reason, "generationMoved")
        self.assertEqual((dark_box.feed(slow), len(self.events())), (0, 13))

    @cost("tool")
    def test_a_lost_reply_is_asked_for_again(self):
        self.older_side()
        self.run_pass()
        shutil.rmtree(self.at)
        # Of every two requests to write, this itl carries out the first and dies before it answers.
        self.instead_of_itl('if [ $verb = apply ]; then if [ -e $at/lost ]; then rm $at/lost; else real "$@" > $at/lost; echo x >> $at/losses; exit 9; fi; fi')
        status = self.run_pass()
        self.assertGreaterEqual(len((self.at / "losses").read_text().split()), 3)
        self.assertEqual((self.counts(status), status.get("problem")), ([(4, 4, 0, 0, 0), (1, 1, 0, 0, 0)], None))
        self.assertEqual(len(self.events()), 22)

    @cost("tool")
    def test_after_a_full_disk_it_goes_on_from_its_place(self):
        words = self.inside()
        at = words.index("--bind")
        words[at:at + 3] = ["--size", str(8 << 20), "--tmpfs", str(self.at)]    # the journal gets a disk of 8 MB
        script = words.index(sys.executable)
        done = subprocess.run([*words[:script + 1], "-c", FULL, str(self.at), str(self.repo.root)], capture_output=True, text=True)
        self.assertEqual(done.stdout.splitlines(), ["Unrecorded True", "7 4"], done.stderr)

    @cost("tool")
    def test_work_that_a_wrong_clock_holds_until_tomorrow_is_taken_back(self):
        self.run_pass()
        self.repo.land({"verification/findings.md": "c"})
        from itl_work import claim
        work = dark_box.open_journal(self.at, "test")
        dark_box.feed(work)
        self.assertEqual(len(work.one(claim(dark_box.WORKER, 86400))["work"]), 1)
        with self.assertRaisesRegex(Problem, "1 landing"):
            dark_run.answers(work)
        status = self.run_pass()
        self.assertEqual((self.counts(status)[0][0], status.get("problem")), (5, None))

    @cost("tool")
    def test_a_rule_that_fails_ends_the_pass_after_what_came_before(self):
        self.run_pass()
        for name in "bcd":
            self.repo.land({"verification/findings.md": name})
        work = dark_box.open_journal(self.at, "test", "here")
        dark_box.feed(work)
        follows, asked = dark_box.follows, []

        def fails(files, landing, event):
            asked.append(landing["data"]["line"])
            if len(asked) == 2:
                raise KeyError("a rule's mistake")
            return follows(files, landing, event)
        with mock.patch.object(dark_box, "follows", fails), self.assertRaises(Problem) as no:
            dark_box.decide(work, Files(self.repo.root))
        self.assertIn(f"{asked[1][:12]}. KeyError: \"a rule's mistake\"", str(no.exception))
        self.assertEqual([len(asked), dark_box.decide(work, Files(self.repo.root))], [2, 2])
        landing = next(work.events(kind="CommitLanded"))["event"]
        for field in ("line", "submission", "attempt"):
            wrong = {**landing, "data": {**landing["data"], field: "0" * 40}}
            with self.subTest(field=field), self.assertRaisesRegex(Problem, "descriptor disagree"):
                dark_box.descriptor(Files(self.repo.root), wrong)
        # Never let a second event overwrite the first comparison under the same descriptor.
        duplicate = {**landing, "id": "second"}
        both = mock.Mock()
        both.events.return_value = [{"recorded": {"at": 1000}, "event": event} for event in (landing, duplicate)]
        with self.assertRaisesRegex(Problem, "same Git descriptor"):
            dark_run.answers(both)
        # A landing-only journal cannot establish a review outcome.
        evidence = {"id": "r", "kind": "ReviewEvidenceAvailable", "inputs": [landing["id"]],
                    "item": "review/" + CASE, "data": {"line": landing["data"]["line"]}}
        both.events.return_value = [{"recorded": {"at": 1000}, "event": event} for event in (landing, evidence)]
        with self.assertRaisesRegex(Problem, "no recorded decision"):
            dark_run.answers(both)


class Settled(unittest.TestCase):
    """Which request a landed review answers, without a journal."""

    def setUp(self):
        self.reviews = dark_box.Reviews(mock.Mock(**{"events.return_value": []}))
        for case in "ab":
            for name in ("older", "latest"):
                self.reviews.keep(f"review/{case}", key([case, name]), "recorded", {"plan": "p", "registration": "r", "jobs": []})

    def answered(self, *names: str, cases="ab") -> list:
        """The requests that a batch with reviews of these names answers. It brings one review for each of the CASES."""
        reviews = {"review/" + name: "d" * 64 for name in names}
        event = {"submission": "review-batch/" + key(sorted(reviews)), "before": "1" * 40, "after": "2" * 40,
                 "evidence": {"preparedReviews": reviews, "changedPaths": [f"{case}/review.json" for case in cases]}}
        with mock.patch("factory.rules.review_inputs.outdated", return_value=None):
            changes = self.reviews.settle(None, {"id": "landed"}, event)
        return sorted(change["answer"]["command"] for change in changes if "answer" in change)

    def test_a_batch_answers_the_request_of_each_name(self):
        both = sorted([key(["a", "latest"]), key(["b", "older"])])
        self.assertEqual((self.answered(*both), self.answered(*both)), (both, []))    # and only once

    def test_a_name_that_older_code_gave_stands_for_the_one_case_that_is_left(self):
        self.assertEqual(self.answered(key(["a", "latest"]), "f" * 64), sorted([key(["a", "latest"]), key(["b", "latest"])]))

    def test_nobody_guesses_between_two_names(self):
        self.assertEqual(self.answered("e" * 64, "f" * 64, cases="a"), [])
        self.assertEqual(self.answered("e" * 64, "f" * 64), [])

    def test_a_request_can_be_satisfied_by_a_batch_that_landed_before(self):
        names = ["review/" + name * 64 for name in "ef"]
        batch = {"schema": dark_box.OLDER, "kind": "CommitLanded", "submission": "review-batch/" + key(names), "attempt": "1", "after": "2" * 40,
                 "evidence": {"preparedReviews": dict.fromkeys(names, "d" * 64)}}
        asked = {"kind": "SubmissionSatisfied", "data": {"submission": names[0], "attempt": "2", "landing": "3" * 40, "line": "2" * 40}}
        for change, wrong in (({}, False), ({"attempt": "2"}, True), ({"kind": "LandingRefused"}, True), ({"after": "4" * 40}, True),
                              ({"submission": "commit/x", "evidence": {}}, True)):
            files = mock.Mock(**{"call.return_value": b"\n\n" + json.dumps(batch | change).encode()})
            with self.subTest(change), self.assertRaisesRegex(Problem, "descriptor disagree") if wrong else contextlib.nullcontext():
                self.assertIsNone(dark_box.descriptor(files, asked))


class Words(unittest.TestCase):
    """What people see, without a journal."""
    FINE = {"all": 9, "same": 9, "explained": {}, "unexplained": [], "waiting": 0, "ahead": []}
    STATUS = {"at": NOW.isoformat(), "last": NOW.isoformat(), "live": 3, "briefs": 1, "broughtIn": 2, "form": dark_box.FORM, "compared": {
        **dict.fromkeys(dark_run.COMPARED, FINE),
        "landings": FINE | {"all": 1500, "same": 1490, "explained": {"Old code.": 10}},
        "reviews": FINE | {"all": 300, "same": 298, "waiting": 2, "ahead": [{"id": "ahead-1", "pin": "p1"}, {"id": "ahead-2", "pin": "p2"}]}}}
    DIFFERS = {"id": "d" * 64, "pin": "p3", "line": "a" * 40, "what": ["x"]}

    def test_it_asks_for_a_person_only_if_something_is_wrong(self):
        cases = [({}, "1,500 landings decided beside the older side, no unexplained difference"),
                 ({"problem": "a new kind"}, "needs a person: the dark run stopped: a new kind."),
                 ({"compared": {**self.STATUS["compared"], "reviews": {**self.STATUS["compared"]["reviews"], "unexplained": [self.DIFFERS]}}},
                  "needs a person: the dark run gives 1 answer(s) that differ"),
                 ({"at": (NOW - timedelta(minutes=11)).isoformat()}, "needs a person: no dark run since 11:49Z."),
                 ({"at": (NOW + timedelta(days=1)).isoformat()}, "1,500 landings decided")]    # the clock was set back since
        for change, said in cases:
            with self.subTest(said):
                self.assertTrue(dark.line({**self.STATUS, **change}, NOW)[0].startswith(said))
        for given, said in (([], []), (["uploads"], ["needs a person: itl has to do the uploads, and there is no dark run on this machine"])):
            with mock.patch.object(dark_run, "given", return_value=given):
                self.assertEqual([line.split(". ")[0] for line in dark.line(None, NOW)], said)
        self.assertEqual(["changed code" in str(dark.said(self.STATUS | {"code": code}, NOW)) for code in ("1234", "1234-changed")], [False, True])
        for change in ({}, {"problem": "not available"}):
            self.assertIn("  1 history: not yet", dark.said({**self.STATUS, **change}, NOW))
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(dark_run, "folder", return_value=Path(folder)):
            self.assertIsNone(dark_run.known())
            broken = [self.STATUS["compared"] | {"reviews": self.STATUS["compared"]["reviews"] | bad} for bad in (
                {"ahead": 1}, {"ahead": [{"id": "open"}]}, {"unexplained": [{**self.DIFFERS, "pin": None}]})]
            for data in ("{", "[]", "{}", '{"at":"2026-12-23","landings":1}', json.dumps(self.STATUS | {"code": None}),
                         *(json.dumps(self.STATUS | {"effects": bad}) for bad in (None, [], "invalid", {"uploads": {}})),
                         *(json.dumps({**self.STATUS, "compared": compared}) for compared in ({"reviews": {}, "landings": {}}, *broken))):
                (Path(folder) / "status.json").write_text(data)
                status = dark_run.known()
                self.assertIn("cannot read", dark.line(status, NOW)[0])
                self.assertIn("  1 history: not yet", dark.said(status, NOW))
        self.assertLessEqual(len([line for line in dark.said(self.STATUS, NOW) if not line.startswith("explained")]), 15)

    def test_explaining_a_missing_review_never_excuses_a_different_answer_for_its_case(self):
        import replay
        mine = {name: {} for name in dark_run.COMPARED}
        older = {name: (mock.Mock(WATCH=[], still_open=lambda *_: 0, brief_count=lambda *_: 0), {}) for name in mine}
        for name in ("paired", "new", "newer"):
            mine["reviews"][name] = {"about": CASE, "answer": {"waitsFor": None}}
        older["reviews"][1]["paired"] = "prior", "a" * 40, {"waitsFor": "more evidence"}
        pins, found = {}, []
        with (mock.patch.object(dark_run, "answers", return_value=(mine, set(), None)),
              mock.patch.object(replay, "known", return_value={"Only itl saw this.": pins})):
            for _ in range(3):    # each time somebody explains one more
                now = dark_run.compare(None, older)["compared"]["reviews"]
                found.append((now["waiting"], [row["id"] for row in now["ahead"]], sum(now["explained"].values()), [row["id"] for row in now["unexplained"]]))
                pins |= {row["id"]: row["pin"] for row in now["ahead"][:1]}
        self.assertEqual(found, [(3, ["new", "newer"], 0, []), (2, ["newer"], 1, []), (0, [], 2, ["prior"])])

    def test_a_person_explains_exactly_the_differences_that_they_name(self):
        import replay
        from factory.run import Refused
        self.enterContext(mock.patch.object(dark_run, "known", return_value={**self.STATUS, "compared": {
            **self.STATUS["compared"], "reviews": {**self.STATUS["compared"]["reviews"], "unexplained": [self.DIFFERS]}}}))
        with mock.patch.object(replay, "explain") as explain:
            dark.explain("reviews", "dddd", "ahead-2", why="Because.")
        self.assertEqual((explain.call_args.args[0].name, *explain.call_args.args[1:]), ("reviews", "Because.", {"d" * 64: "p3", "ahead-2": "p2"}))
        for part, ids, why, said in (("reviews", ["ahead"], "Because.", "2 open differences"), ("reviews", ["zz"], "Because.", "no open differences"),
                                     ("landings", ["dddd"], "Because.", "no open differences"), ("reviews", [], "Because.", "give the IDs"),
                                     ("reviews", ["dddd"], " ", "give the IDs"), ("jobs", ["dddd"], "Because.", "compares no jobs")):
            with self.subTest(said), mock.patch.object(replay, "explain") as explain, self.assertRaisesRegex(Refused, said):
                dark.explain(part, *ids, why=why)
            explain.assert_not_called()

    def test_a_landing_counts_as_live_only_if_landed_rules_of_today_decided_it_soon(self):
        at = NOW.timestamp()
        row = {"occurred": NOW.isoformat(), "at": at + 5, "code": "b" * 12}
        git = {"log": "b" * 40, "rev-list": "d" * 40 + "\n" + "c" * 40}    # b changed a rule after a, then came c and d
        with mock.patch.object(dark_run, "git", side_effect=lambda verb, *_: git[verb]):
            self.assertFalse(dark_run.live([row], [dark_run], at + 1))
            self.assertFalse(dark_run.live([row | {"at": at - 1}], [dark_run], at - 2))
            counts = [bool(dark_run.live([row | change], [dark_run], at - 1)) for change in (
                {}, {"code": "d" * 12}, {"code": "a" * 12}, {"code": "b" * 12 + "-changed"}, {"at": at + 7200}, {"occurred": None})]
        self.assertEqual(counts, [True, True, False, False, False, False])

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
