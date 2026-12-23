"""What the first questions say, on data in the form the areas give."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import commands, words  # noqa: E402,F401
from factory.commands import changes, jobs, now, queue, runs  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

LONG = "2020-01-02T03:04:05Z"


def brief(name, state, **more):
    return {"name": name, "state": state, "nextStep": "domain-start", "agent": "claude a-model high, session new", "runs": {}, "source": "~/b.md", **more}


class Queue(unittest.TestCase):
    def test_unreadable_queue_and_missing_watcher_are_reported_as_refusals(self):
        from factory import run
        with (tempfile.TemporaryDirectory() as tmp, mock.patch.object(queue, "ROOT", Path(tmp)),
              mock.patch.object(runs, "ROOT", Path(tmp))):
            state = runs.load("queue_state")
            file = Path(tmp) / state.QUEUE
            file.parent.mkdir(parents=True)
            file.write_text("{")
            with mock.patch.object(state, "watcher_root", side_effect=state.Problem("no watcher")):
                for words in (["queue", "list"], ["run", "show"], ["run", "show", "a"]):
                    calls, errors = [], []
                    code = run.run(words, out=self.fail, err=errors.append, record=calls.append)
                    self.assertEqual((code, len(errors), len(calls)), (run.NO, 1, 1))
                    self.assertIn("cannot read" if words[0] == "queue" else "no watcher", errors[0])

    def test_what_is_at_work_and_what_waits_is_said_and_the_finished_are_only_counted(self):
        view = {"queue": [brief("old", "done", nextStep=None), brief("a", "domain"), brief("b", "queued"), brief("stuck", "setup")],
                "deadLetter": [{"name": "stuck", "since": LONG, "blocker": {"why": "its client\nrefused"}}],
                "needsAPerson": [{"run": "a", "reason": "sign in"}], "hold": {"at": LONG, "reason": "the user decides"}}
        self.assertEqual(queue.said(view), [
            "on hold since 2 Jan 2020: the user decides", "at work: 1", "  a  domain, next domain-start  (claude a-model high)",
            "waiting: 1", "  b  queued, next domain-start  (claude a-model high)", "needs a person: a: sign in",
            "set aside: stuck  since 2 Jan 2020: its client refused", "finished: 1"])
        self.assertEqual(queue.said(view, short=True)[1:], ["at work: a. Waiting: 1, first b", "needs a person: a: sign in"])
        self.assertEqual(queue.said({"queue": [], "deadLetter": [], "needsAPerson": []}, short=True), ["the queue is running", "at work: nothing. Waiting: 0"])

    def test_one_brief_says_what_its_runs_cost_and_how_a_step_ended(self):
        said = queue.one(brief("a", "done", nextStep=None, runs={"domain": "a (stopped)"}, costs={"domain": {"usd": 1.5}},
                               finalNote={"status": "skipped", "at": LONG, "reason": "nothing changed"}))
        self.assertEqual(said, ["a  done", "  agent: claude a-model high, session new", "  domain run: a (stopped)  $1.50",
                                "  last changes: skipped 2 Jan 2020: nothing changed", "  text: ~/b.md"])


class Runs(unittest.TestCase):
    def run_(self, **more):
        return {"name": "a", "running": False, "elapsed": "2 h", "ended": LONG, "client": "claude", "model": "m", "effort": None, "workspace": "w",
                "session": "s", "cycle": {"cycle": 2, "state": "ended"}, "question": None, "spent": None, "turnCosts": None, "commits": [], **more}

    def test_a_run_at_work_says_what_it_asks_and_one_that_ended_whether_it_landed(self):
        working = runs.said(self.run_(running=True, question={"n": 3, "type": "stop"}, spent=2.0, turnCosts={"turns": 4}, commits=["abc Do it"]))
        self.assertEqual(working, ["a  running for 2 h", "  claude m  in w, session s", "  asks (question 3): stop",
                                   "  cycle 2 ended, $2.00 in 4 turns", "  commits: 1, last: Do it"])
        self.assertIn("ended 2 Jan 2020, not landed", runs.said(self.run_())[0])
        self.assertIn("landed as 0123456789ab", runs.said(self.run_(landed="0123456789abcdef"))[0])
        self.assertEqual(runs.said(self.run_(workspaceGone=True))[1:], ["  claude m  in w (gone), session s", "  cycle 2 ended"])

    def test_the_runs_at_work_are_named_and_who_needs_a_person_comes_first(self):
        rows = [{"name": "a", "running": False, "needs": "sign in"}, {"name": "b", "running": True, "started": LONG, "workspace": "w"}]
        self.assertEqual(runs.at_work(rows), ["needs a person: a: sign in", "b  since 2 Jan 2020, in w"])
        self.assertEqual(runs.at_work([]), ["none at work"])


class Jobs(unittest.TestCase):
    def view(self, *rows, **more):
        return {"jobs": [{"id": f"j{n}", "state": state, "why": why} for n, (state, why) in enumerate(rows)],
                "runner": {"atWork": False, "elsewhere": None}, **more}

    def test_open_jobs_are_grouped_by_the_kind_of_reason(self):
        view = self.view(("collected", None), ("superseded", "j9 did it"), ("blocked", "input b4f90595d171 was withheld (absent): x: y"),
                         ("blocked", "input 7eb2de810b59aa was withheld (absent): z"), ("queued", None))
        self.assertEqual(jobs.said(view), ["3 open (2 blocked, 1 queued), the runner is not running",
                                           "  2 blocked: input was withheld (absent)  (like j3)", "  1 queued: no reason given  (like j4)"])
        self.assertEqual(jobs.said(view, "queued")[1:], ["  1 queued: no reason given  (like j4)"])
        self.assertEqual(jobs.said(view, groups=1)[1:], ["  2 blocked: input was withheld (absent)"])

    def test_a_stop_and_a_source_nobody_allowed_are_said(self):
        view = self.view(drain={"at": LONG, "reason": "a move"}, sources={"asked": [{"url": "https://x.example/", "wantedBy": ["a", "b"]}]})
        view["runner"]["elsewhere"] = {"root": "/w"}
        self.assertEqual(jobs.said(view), ["0 open, the runner is at work in /w", "no new job starts since 2 Jan 2020: a move",
                                           "needs a person: https://x.example/ is not an allowed source, wanted by 2 job(s)"])

    def test_now_keeps_runs_and_holds_in_json_and_asks_once_per_stopped_run(self):
        view = self.view(("queued", None), drain={"at": LONG, "reason": "a move"},
                         sources={"asked": [{"url": "https://x.example/", "wantedBy": ["j0"]}]})
        activity = [{"name": "a", "running": False, "needs": "sign in again"},
                    {"name": "b", "running": True, "workspace": "w", "started": LONG}]
        briefs = {"queue": [], "deadLetter": [], "needsAPerson": [{"run": "a", "reason": "sign in"}]}
        with (mock.patch.object(queue, "view", return_value=briefs), mock.patch.object(jobs, "view", return_value=view),
              mock.patch.object(changes, "line", return_value={"last": None, "maintenance": {"state": None}}),
              mock.patch.object(runs, "known", return_value=activity) as known):
            answer = now.now()
        known.assert_called_once_with()
        self.assertEqual(answer.data["runs"], activity)
        for key in ("jobs", "runner", "drain", "sources"):
            self.assertEqual(answer.data[key], view[key])
        self.assertEqual([s for s in answer.lines if s.startswith("needs a person: a:")], ["needs a person: a: sign in again"])
        self.assertTrue(any("b  since" in s for s in answer.lines))

    def test_one_job_says_its_result_and_what_asked_again_for_it(self):
        row = {"id": "j", "state": "collected", "title": "A proof", "supersededBy": ["k"],
               "result": {"status": "failed", "summary": "1 failed", "attention": ["look"], "finishedAt": LONG, "host": "vm", "path": "results/j"}}
        self.assertEqual(jobs.one(row), ["j  collected, failed", "  A proof", "  result: 1 failed", "  needs attention: look",
                                         "  finished 2 Jan 2020 on vm", "  files: results/j", "  asked again as: k"])


class Changes(unittest.TestCase):
    @cost("tool")
    def test_a_question_uses_the_writers_history_and_never_creates_its_ledger(self):
        from factory.run import LATER, Refused
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(changes, "ROOT", Path(tmp)):
            def git(*args):
                return subprocess.check_output(["git", "-C", tmp, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                                                *args], text=True).strip()

            git("init", "-q")
            self.assertEqual(changes.said_line(changes.line()), ["no commit yet"])
            tree = git("write-tree")
            empty = git("commit-tree", tree, "-m", "")
            other = git("commit-tree", tree, "-m", "local replacement")
            git("update-ref", "HEAD", empty)
            git("replace", empty, other)
            self.assertEqual(changes.show().data["summary"], "")
            git("update-ref", changes.LINE, empty)
            database = Path(tmp) / ".git/itl-writer-v1/events.sqlite"
            with self.assertRaises(Refused) as missing:
                changes.show()
            self.assertEqual(missing.exception.code, LATER)
            self.assertFalse(database.exists())
            with changes.load("writer_ledger").Ledger(database) as ledger:
                ledger.insert_event({"id": "one", "kind": "CommitAccepted", "after": empty}, ["notify"])
                row, = changes.show().data["followUp"]
                self.assertEqual((row["consumer"], row["state"]), ("notify", "pending"))

    def test_a_commit_says_where_it_landed_and_only_what_is_left_to_follow(self):
        data = {"commit": "0123456789abcdef", "summary": "Do it", "made": LONG, "on": {"the line": True, "develop": False},
                "followUp": [{"consumer": "notify", "state": "done"}, {"consumer": "metrics", "state": "pending"}]}
        self.assertEqual(changes.said(data), ["0123456789ab  Do it", "  made 2 Jan 2020, on the line", "  follow-up work: 1 done, 1 pending",
                                              "    metrics is pending"])
        self.assertEqual(changes.said({**data, "on": {"the line": False}})[1:], ["  made 2 Jan 2020, not landed"])
        self.assertEqual(changes.said_line({"last": data, "maintenance": {"state": "active", "restart": "new code"}})[1],
                         "maintenance is active, needs a restart: new code")


class Words(unittest.TestCase):
    def test_a_time_is_as_long_as_it_has_to_be(self):
        from datetime import datetime, timezone
        now = datetime(2026, 12, 23, 10, tzinfo=timezone.utc)
        for stamp, said in (("2026-12-23T09:30:12Z", "09:30Z"), ("2026-12-23T01:30:00+02:00", "22 Dec 23:30Z"), (LONG, "2 Jan 2020"), (None, "?"), ("soon", "soon")):
            self.assertEqual(words.when(stamp, now), said)
        self.assertEqual((words.cut("a  b\nc"), words.cut("x" * 9, 5)), ("a b c", "xxxx…"))


if __name__ == "__main__":
    unittest.main()
