"""The dark run for jobs, from the passes of a real runner in a small repository to the comparison."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "jobs"), str(ROOT / "verification"), str(ROOT / "lib/tools")]
from factory.base import decided  # noqa: E402
from factory.base.problem import Problem  # noqa: E402
from factory.base.refs import PREFIX  # noqa: E402
from factory.briefs import queue_keeping  # noqa: E402
from factory.services import dark_box, dark_jobs, dark_queue, dark_run  # noqa: E402
from factory.test_dark_run import able, git, instead_of_itl  # noqa: E402
import replay  # noqa: E402
from test_formats import Repo  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from build.checks.own_git import setUpModule  # noqa: E402, F401


@unittest.skipUnless(able(), "needs itl and bwrap")
class ARunnersQueue(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.tmp / "saved").mkdir()
        self.enterContext(mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.tmp / "state"), "VERIFY_REPO_STORE": str(self.tmp / "saved")}))
        self.repo = Repo()
        self.addCleanup(shutil.rmtree, self.repo.dir)
        self.enterContext(mock.patch.object(dark_box, "REPO", self.repo.dir))
        self.enterContext(mock.patch.object(decided, "folder", return_value=self.tmp / "saved"))
        self.enterContext(mock.patch.object(dark_queue, "PAUSE", timedelta()))
        self.here = dark_run.folder("jobs")

    def run_jobs(self) -> None:
        subprocess.run(["git", "-C", self.repo.dir, "update-ref", PREFIX + "line", self.repo.commit("jobs")], check=True)
        self.repo.pipeline("run", "--rev", "HEAD")

    def follow(self) -> dict:
        dark_run.follow("jobs", dark_queue)
        return dark_queue.known()

    def journal(self):
        return dark_box.open_journal(self.here / "journal", "test")

    def four_jobs(self) -> tuple[list, dict]:
        """The first two and the last two depend on each other, and the third one fails."""
        first = self.repo.submit2("Runs first", "build", "--run", "true")
        after = self.repo.submit2("Runs once the first passed", "build", "--needs", first, "--run", "true")
        fails = self.repo.submit2("Fails until the file is there", "build", "--run", "test -f there.txt")
        blocked = self.repo.submit2("Needs the one that fails", "build", "--needs", fails, "--run", "true")
        self.run_jobs()
        return [first, after, fails, blocked], self.follow()

    def repaired(self, fails: str) -> str:
        (self.repo.dir / "there.txt").write_text("now\n")
        again = self.repo.pipeline("resubmit", fails).stdout.split("verification/jobs/")[1].split(".json")[0].rsplit("/", 1)[-1]
        self.run_jobs()
        return again

    @cost("tool")
    def test_both_sides_agree_and_the_journal_says_where_each_job_stands(self):
        (first, after, fails, blocked), status = self.four_jobs()
        found, passes = status["compared"]["starts"], len(list(dark_queue.saved(None, None)))
        self.assertNotIn("problem", status)
        self.assertEqual((found["all"], found["same"], found["unexplained"], status["starts"]), (passes, passes, [], 3))
        stands = {job: self.journal().item("job/" + job) for job in (first, after, fails, blocked)}
        self.assertEqual({job for job, one in stands.items() if one["command"]}, {first, after, fails})
        self.assertEqual(stands[blocked]["latest"]["event"]["data"], {"state": "blocked"})
        self.assertEqual(dark_queue.standing(self.journal())[0], {blocked: {"state": "blocked"}})
        with mock.patch.object(dark_run, "box") as box:    # nothing new
            self.assertEqual(self.follow() | {"at": ""}, status | {"at": ""})
        box.assert_not_called()
        subprocess.run(["git", "-C", self.repo.dir, "update-ref", PREFIX + "line", self.repo.commit("lands something")], check=True)
        with mock.patch.object(dark_run, "live", return_value=[]) as live:    # its rules can be others now
            self.follow()
        self.assertTrue(live.called)

        again, status = self.repaired(fails), self.follow()
        found = status["compared"]["starts"]
        self.assertGreater(found["all"], passes)
        self.assertEqual((found["all"] - found["same"], status["starts"], dark_queue.standing(self.journal())[0]), (0, 5, {}))
        self.assertEqual([one["event"]["item"] for one in self.journal().events(kind="StartJob")][-2:], ["job/" + again, "job/" + blocked])
        # A replay gives the same answers from the record of a pass alone, without Git or any other program.
        component, = replay.components(["starts"])
        recorded = list(dark_queue.recorded(self.repo.dir, "starts"))
        self.assertEqual([replay.ask(component, given) for _, given, _ in recorded], [answer for _, _, answer in recorded])

    @cost("tool")
    def keep(self) -> list:
        """One pass of the real keeper, which carries nothing out. What it would have done."""
        with mock.patch.object(queue_keeping, "_handle", side_effect=lambda root, operation, *_: ({}, [{"action": operation.action}])):
            return [one["action"] for one in queue_keeping.keep(self.repo.dir)["outcomes"]]

    @cost("tool")
    def test_the_keeper_wants_the_same_on_both_sides(self):
        self.repo.submit2("Too big even before a runner has looked", "build", "--memory", "64G", "--run", "true")
        first = self.repo.submit2("Runs first", "build", "--run", "true")
        after = self.repo.submit2("Needs the first", "build", "--needs", first, "--run", "true")
        self.repo.commit("jobs")
        self.assertEqual(self.keep(), ["runner"])
        self.run_jobs()
        self.assertEqual(self.keep(), [])    # both passed, and results are collected together
        fails = self.repo.submit2("Fails", "build", "--run", "false")
        self.repo.commit("one more")
        self.assertEqual(self.keep(), ["runner"])
        self.run_jobs()
        self.assertEqual(self.keep(), ["collect"])    # at once, because one failed
        status = self.follow()
        self.assertEqual({part: (found["all"], found["same"]) for part, found in status["compared"].items()}["keeper"], (3, 3), status)
        from factory.commands import dark
        now = datetime.now(timezone.utc)
        self.assertIn("  1 history: agrees or is explained", dark.said_jobs(status, now))
        for part in ("keeper", "starts"):
            with mock.patch.dict(status["compared"][part], {"waiting": 1}):
                self.assertIn("  1 history: not yet", dark.said_jobs(status, now))
        due = [(row["event"]["item"], row["event"]["data"]["names"]) for row in self.journal().events(kind="WorkDue")]
        self.assertEqual(due, [("keeper/runner", [first]), ("keeper/runner", [fails]), ("keeper/collect", sorted([first, after, fails])), ("keeper/runner", [])])
        component, = replay.components(["keeper"])
        recorded = list(dark_queue.recorded(self.repo.dir, "keeper"))
        self.assertEqual([replay.ask(component, given) for _, given, _ in recorded], [answer for _, _, answer in recorded])
        # What the runner wrote about its attempts is no matter of the keeper's.
        self.assertEqual(self.keep(), ["collect"])
        next((self.repo.dir / "verification/.state/attempts").glob("*/*/attempt.json")).write_text("{")
        status = self.follow()
        self.assertEqual((status.get("problem"), status["compared"]["keeper"]["same"]), (None, 4))
        self.assertEqual(len(list(dark_queue.recorded(self.repo.dir, "keeper"))), 4)
        with self.assertRaises(ValueError):
            list(dark_queue.recorded(self.repo.dir, "starts"))

    @cost("tool")
    def test_a_job_that_waits_for_a_brief_starts_on_the_same_commit_on_both_sides(self):
        from factory.base import brief_record
        waits = self.repo.submit2("Waits for a brief", "build", "--after-brief", "first", "--run", "true")
        self.repo.submit2("Waits for nothing", "build", "--run", "true")
        self.repo.commit("jobs")
        self.assertEqual(self.keep(), ["runner"])
        self.run_jobs()
        self.assertEqual(self.keep(), [])    # nobody starts a runner for it
        done = {"briefId": "first", "schema": brief_record.DELIVERY_SCHEMA, "results": {"status": "completed", "resultRevision": (landed := self.repo.commit("lands"))},
                "runs": [{"phase": "domain", "status": "established", "landedRevision": landed}]}
        (brief := self.repo.dir / "briefs/accepted/first.md").parent.mkdir(parents=True)
        brief.write_text(f"{brief_record.DEL_START}\n```json\n{json.dumps(done)}\n```\n{brief_record.DEL_END}\n")
        said = self.repo.commit("says that it has landed")
        (self.repo.dir / "later.txt").write_text("another change\n")
        self.repo.commit("goes on")
        self.assertEqual(self.keep(), ["runner"])
        self.run_jobs()
        status = self.follow()
        self.assertEqual([found["unexplained"] for found in status["compared"].values()], [[], []], status)
        started = {row["event"]["item"]: row["event"]["data"]["source"] for row in self.journal().events(kind="StartJob")}
        self.assertEqual(started[f"job/{waits}"], said, started)

    @cost("tool")
    def test_a_lost_status_or_journal_is_made_again(self):
        jobs, earlier = self.four_jobs()
        self.repaired(jobs[2])
        same, status = lambda status: {key: status[key] for key in ("compared", "starts", "ended", "place", "pass")}, self.follow()
        # A pass that ended after the box and before it could save its status. The next one goes on where the one before had compared.
        (self.here / "status.json").write_text(json.dumps(earlier))
        self.assertEqual(same(self.follow()), same(status))
        self.assertEqual(json.loads((self.here / "journal/facts.json").read_text())["passes"], [])
        # A status that doesn't fit counts for nothing. An empty one comes last, since the journal is made again for it.
        for lost in (status | {"place": earlier["place"]}, status | {"pass": earlier["pass"]}, status | {"pass": "0" * 64}, status | {"place": None}, {}):
            (self.here / "status.json").write_text(json.dumps(lost | {"at": status["at"]}))
            self.assertEqual(same(self.follow()), same(status))
        shutil.rmtree(self.here / "journal")
        self.assertEqual(same(self.follow()), same(status))

    @cost("tool")
    def test_a_pass_that_is_killed_at_any_look_loses_and_doubles_nothing(self):
        first = self.repo.submit2("Runs first", "build", "--run", "true")
        self.run_jobs()
        place = self.follow()["place"]
        self.repo.submit2("Runs later", "build", "--needs", first, "--run", "true")
        self.repo.submit2("Is never started", "build", "--memory", "64G", "--run", "true")
        self.run_jobs()
        with mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.tmp / "undisturbed")}):
            dark_run.follow("jobs", dark_queue)
            whole = [row["event"] for row in dark_box.open_journal(dark_run.folder("jobs") / "journal", "test").events()]
        # Each pass dies when it records its first look: by turns just before that is done, and just after.
        instead_of_itl(self, self.here / "journal", 'if [ $verb = apply ]; then [ -e $at/after ] && real "$@" > /dev/null; kill -9 $PPID; exit; fi')
        after, deaths = self.here / "journal/after", 0
        while "problem" in self.follow():
            deaths += 1
            after.unlink() if after.exists() else after.touch()
            self.assertLess(deaths, 40)
        self.assertEqual(deaths, 2 * len(list(dark_queue.saved(None, place))))
        self.assertEqual([row["event"] for row in self.journal().events()], whole)
        self.assertEqual(dark_queue.known()["compared"]["starts"]["waiting"], 0)

    @cost("tool")
    def test_the_slower_of_two_passes_at_once_is_refused(self):
        from itl_work import Refused
        self.repo.submit2("Runs last", "build", "--needs", self.repo.submit2("Runs first", "build", "--run", "true"), "--run", "true")
        self.run_jobs()
        at = self.here / "journal"
        at.mkdir(parents=True)
        dark_box.prepare(at, dark_queue.KINDS)
        slow, fast = (dark_box.open_journal(at, name) for name in ("slow", "fast"))
        facts = {"attempts": dark_queue.attempts(self.repo.dir), "passes": [
            {"id": id_, "place": place, "part": "starts", "look": dark_queue.look_of(row)} for place, id_, row in dark_queue.saved(None, None)]}
        answer = dark_jobs.answer

        def overtaken(**given):
            with mock.patch.object(dark_jobs, "answer", answer):
                self.assertEqual(dark_queue.decide(fast, facts), len(facts["passes"]))
            return answer(**given)
        with dark_queue.commits_of(self.repo.dir), mock.patch.object(dark_jobs, "answer", overtaken), self.assertRaises(Refused) as no:
            dark_queue.decide(slow, facts)
        self.assertEqual(no.exception.reason, "generationMoved")

    @cost("tool")
    def test_a_job_at_work_on_one_side_only_shows_up_once(self):
        last = ()
        for n in range(4):    # one after the other, so one runner has at least four looks
            last = ("--needs", self.repo.submit2(f"Job {n}", "build", *last, "--run", "true"))
        self.run_jobs()
        path, = decided.files(self.tmp / "saved")
        rows = [json.loads(line) for line in path.read_text().splitlines()][:4]
        # One was at work when the journal began, and nobody saw it end. The other one came from nowhere, and is there to the last.
        for row, there in zip(rows, (["early"], ["early"], ["early", "strange"], ["strange"]), strict=True):
            row["basis"]["running"] += [[job, 0, 0] for job in there]
        path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        looks = [id_ for _, id_, _ in dark_queue.saved(None, None)]
        status = self.follow()
        self.assertEqual([(one["id"], one["what"]) for one in status["compared"]["starts"]["unexplained"]],
                         [(looks[2], ["running: - strange"]), (looks[3], ["running: + early"])])
        self.assertEqual(status["ended"], len({one for row in rows for one in row["basis"]["ended"]}))    # without "early", which itl didn't start

    @cost("tool")
    def test_a_look_whose_commit_is_gone_is_counted_and_holds_nothing_up(self):
        self.repo.submit2("Runs", "build", "--run", "true")
        self.run_jobs()
        path, = decided.files(self.tmp / "saved")
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        rows[0]["basis"]["revs"].append("1" * 40)
        path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        found = self.follow()["compared"]["starts"]
        self.assertEqual((found["all"], found["same"], found["explained"], found["unexplained"]), (len(rows), len(rows) - 1, {dark_queue.LOST: 1}, []))
        self.assertEqual([row["event"]["data"] for row in self.journal().events(kind="QueueLost")], [{"commit": "1" * 40}])
        self.assertEqual(len(list(dark_queue.recorded(self.repo.dir, "starts"))), len(rows) - 1)

    @cost("tool")
    def test_a_long_backlog_is_worked_off_piece_by_piece(self):
        for n in range(3):
            self.repo.submit2(f"Job {n}", "build", "--run", "true")
            self.run_jobs()
        # The clock was fast when the last row was saved. Don't wait for it to catch up.
        path, = decided.files(self.tmp / "saved")
        rows = path.read_bytes().splitlines(keepends=True)
        last = json.loads(rows[-1]) | {"at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()}
        path.write_bytes(b"".join(rows[:-1]) + json.dumps(last).encode() + b"\n")
        passes, seen = len(list(dark_queue.saved(None, None))), []
        with mock.patch.object(dark_queue, "SLICE", 2):
            while not seen or seen[-1][1]:
                self.assertLess(len(seen), passes)
                found = self.follow()["compared"]["starts"]
                seen.append((found["all"], found["waiting"]))
        self.assertEqual(seen, [(min(2 * n, passes), max(passes - 2 * n, 0)) for n in range(1, len(seen) + 1)])
        self.assertGreater(len(seen), 1)
        # An older status can put comparison several passes behind the journal. Count only ends known by each look.
        status = {}
        for n, row in enumerate(dark_queue.saved(None, None), 1):
            status = dark_queue.compare(self.journal(), [row], status)
            self.assertEqual((status["starts"], status["ended"]), (n, n - 1))

    @cost("tool")
    def test_a_difference_waits_for_a_reason(self):
        self.repo.submit2("Runs", "build", "--run", "true")
        self.run_jobs()
        path, = decided.files(self.tmp / "saved")
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        row = next(row for row in rows if row["answer"].get("started"))
        row["answer"]["started"], row["answer"]["jobs"] = [], {row["answer"]["started"][0]: {"state": "deferred", "why": "no room"}}
        path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        status = self.follow()
        one, = status["compared"]["starts"]["unexplained"]
        self.assertIn("gives 1 answer(s) that differ", dark_queue.trouble(status, datetime.now(timezone.utc)))
        with mock.patch.object(replay, "known", return_value={"made up": {one["id"]: one["pin"]}}):
            found = self.follow()["compared"]["starts"]
        self.assertEqual((found["all"], found["explained"], found["unexplained"]), (len(rows), {"made up": 1}, []))

    @cost("tool")
    def test_what_the_box_cannot_see(self):
        (self.here / "journal").mkdir(parents=True)
        (self.repo.dir / ".jj").mkdir()
        seen = [str(self.repo.dir / name) for name in ("verification/jobs", ".jj/repo", "verification/.state/attempts")]
        for name in seen:
            Path(name).mkdir(parents=True, exist_ok=True)
        hidden = self.repo.dir / ".jj", self.repo.dir / "verification/.state"
        done = subprocess.run(dark_run.box(self.here / "journal", "ls", "-d", *seen, hidden=hidden), capture_output=True, text=True)
        self.assertEqual(done.stdout.split(), seen[:1])


class JobsAtWork(unittest.TestCase):
    def test_unread_is_visible_for_one_keeper_look_without_asking_for_work(self):
        dark_box.client()
        events, before = [], {}
        for cause, said in (("first", {"collect": ["job"], "unread": ["other"]}),
                            ("second", {"unread": ["other"]}), ("third", {})):
            events.append({"kind": "QueueSeen", "id": cause, "item": "keeper", "occurred": None, "data": {}})
            changes = [change["record"] for change in dark_queue.to_do(cause, said, before)]
            self.assertEqual(changes[-1]["data"]["due"], int("collect" in said))
            self.assertFalse(any(e["item"] == "keeper/unread" for e in changes))
            events.extend(changes)
            before = said
        work = mock.Mock()
        work.events.return_value = [{"event": event, "recorded": {"at": 1}} for event in events]
        passes, _ = dark_queue.answers(work)
        self.assertEqual([row["answer"] for row in passes.values()],
                         [{"collect": ["job"], "unread": ["other"]}, {"unread": ["other"]}, {}])

    def test_the_runners_list_counts_once_it_was_compared_or_at_once_if_itl_cannot_know(self):
        dark_box.client()
        look = {"began": "2026-12-24T02:00:05.500+00:00", "since": "2026-12-24T02:00:00.100+00:00", "running": [["found", 1, 1]], "jobs": {}}
        working = {"lost": ("2026-12-24T02:00:01.000Z", "1" * 40, "2026-12-24T02:00:00.100Z", "a" * 64)}
        said = {"started": [], "jobs": {}, "order": "b" * 64}
        theirs = [("JobStands", "job/found", {"state": "running"}), ("JobEnded", "job/lost", {"how": "unseen"})]
        for blind in (False, True):
            changes, _, after = dark_queue.follows(look, "c" * 64, said, {}, {}, working, blind)
            events = [(one["kind"], one["item"], one["data"]) for change in changes if (one := change.get("record"))]
            decided_ = events.index(("QueueDecided", "queue", {"order": "b" * 64, "open": 0}))
            self.assertEqual((events[:decided_], events[decided_ + 1:]), (theirs, []) if blind else ([], theirs))
            self.assertEqual((list(after), list(working)), (["found"], ["lost"]))


class SavedRows(unittest.TestCase):
    def test_they_are_read_where_the_runner_saves_them(self):
        import pipeline
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"VERIFY_REPO_STORE": ""}):
            (Path(tmp) / "store").mkdir()
            for n, names in enumerate((None, b"../../store", b"../../gone", b"\xff")):    # outside jj, in a workspace, and in a damaged one
                root = Path(tmp) / str(n)
                (root / "verification/.state").mkdir(parents=True)
                if names:
                    (root / ".jj").mkdir()
                    (root / ".jj/repo").write_bytes(names)
                with self.subTest(names), mock.patch.object(pipeline, "ROOT", root):
                    decided.save(pipeline.decision_folder(root / "verification/.state"), "jobs/start", "queue", {"aside": {}}, {"started": []}, by="a test")
                    self.assertEqual(len(list(dark_queue.saved(root, None))), 1)

    def test_a_place_goes_on_in_the_next_month_and_passes_over_a_torn_row(self):
        with tempfile.TemporaryDirectory() as folder:
            row = lambda n: json.dumps({"decision": "jobs/start", "about": str(n)}).encode() + b"\n"
            older, newer = (Path(folder) / f"itl-decisions-2026-{month}.jsonl" for month in (11, 12))
            older.write_bytes(row(1) + b'{"decision": "to\n' + row(2))
            newer.write_bytes(row(3) + b'{"decision": "jobs/sta')
            read = lambda place: [(place, row["about"]) for place, _, row in decided.after(folder, place)]
            found = read(None)
            self.assertEqual([about for _, about in found], ["1", "2", "3"])
            for n, (place, _) in enumerate(found):
                self.assertEqual(read(place), found[n + 1:])
            newer.write_bytes(newer.read_bytes() + b"\n" + row(4))
            self.assertEqual([about for _, about in read(found[-1][0])], ["4"])
            newer.write_bytes(row(33) * 2)
            with self.assertRaisesRegex(Problem, "isn't the file any more"):
                read(found[-1][0].partition("@")[0] + "@5")


class CommittedResultsReuse(unittest.TestCase):
    def test_one_entry_keyed_by_exact_order_and_isolated_from_mutation(self):
        calls = []

        def fake_results(revs):
            calls.append(tuple(revs))
            if not revs:
                return {}
            return {"job": "passed" if revs[0] == "a" else "failed"}

        cache = dark_queue._CommittedResults()
        with mock.patch.object(dark_jobs, "results", side_effect=fake_results):
            revs = ["a", "b"]
            first = cache.get(revs)
            self.assertEqual(first, {"job": "passed"})
            first["job"] = "mutated"
            revs.reverse()
            # Mutating either the returned dict or the caller's revs list does not corrupt the cache.
            self.assertEqual(cache.get(["a", "b"]), {"job": "passed"})
            self.assertEqual(calls, [("a", "b")])
            # Reordered revisions miss and replace the single cached entry.
            self.assertEqual(cache.get(["b", "a"]), {"job": "failed"})
            self.assertEqual(calls, [("a", "b"), ("b", "a")])
            # Returning to ("a", "b") misses because only one entry is kept.
            self.assertEqual(cache.get(["a", "b"]), {"job": "passed"})
            self.assertEqual(calls, [("a", "b"), ("b", "a"), ("a", "b")])
            # An empty result dict is still a valid cached entry.
            self.assertEqual(cache.get([]), {})
            self.assertEqual(cache.get([]), {})
            self.assertEqual(calls, [("a", "b"), ("b", "a"), ("a", "b"), ()])

    def test_failed_read_invalidates_and_retries_cleanly(self):
        outcomes = iter([{"a": "passed"}, Problem("transient"), {"a": "passed"}, {"a": "passed"}])
        calls = []

        def fake_results(revs):
            calls.append(tuple(revs))
            item = next(outcomes)
            if isinstance(item, Exception):
                raise item
            return item

        cache = dark_queue._CommittedResults()
        with mock.patch.object(dark_jobs, "results", side_effect=fake_results):
            self.assertEqual(cache.get(["r1"]), {"a": "passed"})
            with self.assertRaisesRegex(Problem, "transient"):
                cache.get(["r2"])
            # The failure cleared the prior entry and did not cache the error.
            self.assertEqual(cache.get(["r1"]), {"a": "passed"})
            self.assertEqual(calls, [("r1",), ("r2",), ("r1",)])

        # A failure in dark_jobs.read() inside asked() also clears the cached results.
        look = {"revs": ["r1"], "finished": {}, "uncommitted": {}, "toRelease": {}, "level": 1,
                "running": [], "broken": [], "stagedAway": {}}
        with mock.patch.object(dark_jobs, "results", side_effect=fake_results), \
                mock.patch.object(dark_jobs, "read", side_effect=Problem("read broke")):
            with self.assertRaisesRegex(Problem, "read broke"):
                dark_queue.asked("keeper", look, [], {}, committed=cache)
            self.assertIsNone(cache._key)
            self.assertIsNone(cache._value)

    def test_decide_reuses_within_one_batch_only_and_never_caches_read_or_decisions(self):
        dark_box.client()
        from factory.test_dark_jobs import KEEPS

        def keeper_look(revs, **extra):
            return dark_jobs.keeper_saw({"look": {**KEEPS, "revs": list(revs), **extra}})

        def starts_look(revs, **extra):
            return {"revs": list(revs), "ids": [], "minPriority": None, "rehearsal": None, "permits": None,
                    "drain": None, "handover": None, "watch": True, "settings": {}, "level": 1, "running": [],
                    "began": "2026-12-24T02:00:05.000+00:00", "ended": [], "since": "2026-12-24T02:00:00.000+00:00",
                    "broken": [], "stagedAway": {}, "heard": None, "jobs": {}, **extra}

        results_calls, read_calls, due_calls, answer_calls, gone_calls = [], [], [], [], []
        seen_statuses = []

        def fake_results(revs):
            results_calls.append(tuple(revs))
            return {"committed": "passed" if revs[0] == "r1" else "failed"}

        def fake_read(look, statuses):
            read_calls.append((tuple(look["revs"]), dict(statuses)))
            seen_statuses.append(dict(statuses))
            return {"jobs": [], "priorities": {}, "levels": {}, "problems": {}}

        def fake_due(look, statuses, files):
            due_calls.append((tuple(look["revs"]), dict(statuses), look["drain"]))
            return {"collect": sorted(look["uncommitted"])} if look["uncommitted"] else {}

        def fake_answer(look, statuses, kept, files):
            answer_calls.append((tuple(look["revs"]), dict(statuses)))
            return {"started": [], "jobs": {}, "order": "0" * 64}

        gone_seq = iter([None, None, None, "r1", None, None, None])

        def fake_gone(root, look):
            gone_calls.append(tuple(look["revs"]))
            return next(gone_seq)

        def make_work():
            work = mock.Mock()
            work.value.return_value = (None, 0)
            work.items.return_value = []
            work.events.return_value = []
            return work

        attempts = [{"id": "a1", "job": "local-end", "number": 1, "source": "r1",
                     "startedAt": "2026-12-24T01:59:00+00:00", "status": "cancelled",
                     "finishedAt": "2026-12-24T02:00:00+00:00", "runnerSince": "2026-12-24T01:58:00+00:00"}]
        passes = [
            {"id": "p1", "place": "f@1", "part": "keeper", "look": keeper_look(["r1", "r2"])},
            {"id": "p2", "place": "f@2", "part": "keeper", "look": keeper_look(["r1", "r2"], uncommitted={"fresh": "passed"}, drain={"why": "hold"})},
            {"id": "p3", "place": "f@3", "part": "starts", "look": starts_look(["r1", "r2"], scanClaims=["local-end"])},
            {"id": "p4", "place": "f@4", "part": "keeper", "look": keeper_look(["r1", "r2"])},
            {"id": "p5", "place": "f@5", "part": "keeper", "look": keeper_look(["r1", "r2"])},
            {"id": "p6", "place": "f@6", "part": "keeper", "look": keeper_look(["r2", "r1"])},
        ]
        with mock.patch.object(dark_jobs, "results", side_effect=fake_results), \
                mock.patch.object(dark_jobs, "read", side_effect=fake_read), \
                mock.patch.object(dark_jobs, "due", side_effect=fake_due), \
                mock.patch.object(dark_jobs, "answer", side_effect=fake_answer), \
                mock.patch.object(dark_queue, "gone", side_effect=fake_gone), \
                mock.patch.object(dark_box, "nothing_late"):
            self.assertEqual(dark_queue.decide(make_work(), {"attempts": attempts, "passes": passes}), 6)
            # p1 miss, p2 hit, p3 hit, p4 gone (clears cache), p5 miss, p6 reordered miss.
            self.assertEqual(results_calls, [("r1", "r2"), ("r1", "r2"), ("r2", "r1")])
            # Every non-gone pass re-reads queue files and recomputes decisions afresh.
            self.assertEqual(len(read_calls), 5)
            self.assertEqual(len(due_calls), 4)
            self.assertEqual(len(answer_calls), 1)
            self.assertEqual(len(gone_calls), 6)
            # Current nearby/ended statuses are combined afresh on cached hits.
            self.assertEqual(seen_statuses[0], {"committed": "passed"})
            self.assertEqual(seen_statuses[1], {"committed": "passed", "fresh": "passed"})
            self.assertEqual(seen_statuses[2], {"committed": "passed", "local-end": "cancelled"})
            self.assertEqual(seen_statuses[3], {"committed": "passed"})
            self.assertEqual(seen_statuses[4], {"committed": "failed"})
            # A second batch starts with a fresh cache even for the same revisions.
            self.assertEqual(dark_queue.decide(make_work(), {"attempts": attempts, "passes": [passes[-1]]}), 1)
            self.assertEqual(results_calls, [("r1", "r2"), ("r1", "r2"), ("r2", "r1"), ("r2", "r1")])

    def test_recorded_reuses_within_one_batch_and_clears_on_missing_commit(self):
        from factory.test_dark_jobs import KEEPS

        def row(revs, **extra):
            return {"decision": "keeper/act", "basis": {"again": False, "look": {**KEEPS, "revs": list(revs), **extra},
                                                        "proposal": {"action": "runner", "jobs": []}},
                    "answer": {"others": {}}}

        rows = [("f@1", "id1", row(["r1", "r2"])),
                ("f@2", "id2", row(["r1", "r2"], uncommitted={"u1": "passed"})),
                ("f@3", "id3", row(["r1", "r2"])),
                ("f@4", "id4", row(["r1", "r2"])),
                ("f@5", "id5", row(["r2", "r1"]))]
        results_calls, read_calls = [], []

        def fake_results(revs):
            results_calls.append(tuple(revs))
            return {"c": "passed" if revs[0] == "r1" else "failed"}

        def fake_read(look, statuses):
            read_calls.append(tuple(look["revs"]))
            return {"jobs": [], "priorities": {}, "levels": {}, "problems": {}}

        gone_seq = iter([None, None, "r1", None, None])
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(dark_queue, "saved", return_value=iter(rows)), \
                mock.patch.object(dark_queue, "gone", side_effect=lambda *_: next(gone_seq)), \
                mock.patch.object(dark_jobs, "results", side_effect=fake_results), \
                mock.patch.object(dark_jobs, "read", side_effect=fake_read):
            emitted = list(dark_queue.recorded(Path(tmp), "keeper"))
        self.assertEqual([id_ for id_, _, _ in emitted], ["id1", "id2", "id4", "id5"])
        self.assertEqual(results_calls, [("r1", "r2"), ("r1", "r2"), ("r2", "r1")])
        self.assertEqual(len(read_calls), 4)


class ParsedJobSpecsReuse(unittest.TestCase):
    def _git_repo(self) -> Path:
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        subprocess.run(["git", "-C", root, "init", "-q"], check=True)
        return root

    def _commit(self, root: Path, files: dict[str, str], message: str = "commit") -> str:
        for rel, content in files.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        git(root, "add", "-A")
        parent = git(root, "rev-parse", "--revs-only", "HEAD")
        rev = git(root, "commit-tree", git(root, "write-tree"), *(["-p", parent] if parent else []), data=message)
        git(root, "update-ref", "HEAD", rev)
        return rev

    @cost("tool")
    def test_other_results_belong_to_just_the_named_job_and_look(self):
        from factory.test_dark_jobs import KEEPS, READER, OTHER, files
        root = self._git_repo()
        queue = self._commit(root, {"queue": ""})
        path = "verification/results/undated/reader/result.json"
        passed = self._commit(root, {path: '{"id":"reader","status":"passed"}',
                                     "verification/results/other/result.json": '{"id":"other","status":"passed"}'})
        failed = self._commit(root, {path: '{"id":"reader","status":"failed"}'})
        cancelled = self._commit(root, {path: '{"id":"reader","status":"cancelled"}'})
        wrong = self._commit(root, {path: '{"id":"other","status":"passed"}'})
        broken = self._commit(root, {path: "{"})
        unknown = self._commit(root, {path: '{"id":"reader","status":"unknown"}'})
        after = {"id": "after", "needs": [{"job": "reader"}]}
        cache = dark_queue._CommittedResults()
        look = dark_jobs.keeper_saw({"look": dict(KEEPS, revs=[queue])})

        def answer(head):
            here = dict(look, otherResults={"reader": head}) if head else look
            given = dark_queue.asked("keeper", here, [], {}, committed=cache)
            self.assertNotIn("other", given["statuses"])
            return dark_jobs.due(**given)

        with dark_queue.commits_of(root), mock.patch.object(dark_jobs, "read", return_value=files([READER, after, OTHER])):
            missing = {"runner": ["other"], "unread": ["reader"]}
            self.assertEqual(answer(None), missing)
            self.assertEqual(answer(passed), {"runner": ["after", "other"]})
            self.assertEqual(answer(failed), {"runner": ["other"]})
            self.assertEqual(answer(cancelled), {"runner": ["other"]})
            self.assertEqual(answer(None), missing)
            self.assertIsNone(dark_queue.gone(root, dict(look, otherResults={"reader": passed})))
            self.assertEqual(dark_queue.gone(root, dict(look, otherResults={"reader": "a" * 40})), "a" * 40)
            with self.assertRaises(Problem):
                dark_queue.gone(root, dict(look, otherResults={"reader": "not-a-commit"}))
            for bad in (wrong, broken, queue, unknown):
                with self.subTest(bad=bad):
                    self.assertEqual(answer(bad), missing)
                    # A bad receipt must not discard a good one in the same look.
                    both = dict(look, otherResults={"reader": bad, "other": passed})
                    given = dark_queue.asked("keeper", both, [], {}, committed=cache)
                    self.assertEqual(given["statuses"], {"other": "passed"})
                    self.assertEqual(dark_jobs.due(**given), {"unread": ["reader"]})
            for malformed in (["reader"], {"reader": "HEAD"}):
                with self.subTest(malformed=malformed), self.assertRaises(Problem):
                    dark_queue.asked("keeper", dict(look, otherResults=malformed), [], {}, committed=cache)
            self.assertEqual(answer(passed), {"runner": ["after", "other"]})

    def test_spec_cache_bounds_entries_bytes_eviction_and_mutation_isolation(self):
        a, b, c = "a" * 40, "b" * 40, "c" * 40
        cache = dark_queue._JobSpecs(max_entries=2, max_bytes=100)
        # Non-OID keys and oversized specs are never cached.
        cache.put("not-an-oid", {"id": "x"}, 10)
        self.assertIsNone(cache.get("not-an-oid"))
        spec_a = {"id": "a", "needs": [{"job": "dep"}], "labels": {"k": ["v"]}}
        cache.put(a, spec_a, 40)
        # Mutating the input or returned dict never corrupts the cached copy.
        spec_a["needs"].append({"job": "mutated"})
        got = cache.get(a)
        self.assertEqual(got, {"id": "a", "needs": [{"job": "dep"}], "labels": {"k": ["v"]}})
        got["labels"]["k"].append("mutated")
        self.assertEqual(cache.get(a)["labels"]["k"], ["v"])
        # Oversized spec (> max_bytes) does not evict valid entries.
        cache.put(b, {"id": "huge"}, 101)
        self.assertIsNone(cache.get(b))
        self.assertIsNotNone(cache.get(a))
        # LRU eviction by entry count and byte budget.
        cache.put(b, {"id": "b"}, 40)
        self.assertIsNotNone(cache.get(a))  # touch a so b is LRU
        cache.put(c, {"id": "c"}, 40)       # evicts b (both entry and byte cap)
        self.assertIsNone(cache.get(b))
        self.assertIsNotNone(cache.get(a))
        self.assertIsNotNone(cache.get(c))
        self.assertLessEqual(len(cache._specs), 2)
        self.assertLessEqual(cache._spec_bytes, 100)
        cache.clear()
        self.assertEqual((len(cache._specs), cache._spec_bytes), (0, 0))

    @cost("tool")
    def test_failed_or_malformed_blob_reads_are_never_cached_and_invalidate(self):
        import pipeline
        root = self._git_repo()
        valid = {"id": "ok", "title": "Valid", "steps": [{"name": "s", "run": "true"}]}
        rev = self._commit(root, {
            "verification/jobs/ok.json": json.dumps(valid),
            "verification/jobs/bad.json": "{not json",
            "verification/jobs/list.json": "[]",
            "verification/jobs/numid.json": json.dumps({"id": 123}),
            "verification/jobs/empty.json": json.dumps({"id": ""}),
            "verification/jobs/nested.json": json.dumps({"id": "nested", "submitted": {"at": 7}}),
        })
        specs = dark_queue._JobSpecs()
        orig_show_many = pipeline.show_many
        calls = []

        def spy_show_many(commit, paths, blobs=None):
            calls.append(list(paths))
            return orig_show_many(commit, paths, blobs)

        with mock.patch.object(pipeline, "ROOT", root), mock.patch.object(pipeline, "show_many", side_effect=spy_show_many):
            diag1, diag2 = [], []
            out1 = pipeline.queued_jobs([rev], lambda _: False, diag1, specs=specs)
            out2 = pipeline.queued_jobs([rev], lambda _: False, diag2, specs=specs)
            self.assertEqual(out1, out2)
            # Only ok.json passed the job file type checks and could be cached.
            invalid = [f"verification/jobs/{name}.json" for name in ("bad", "empty", "list", "nested", "numid")]
            self.assertEqual([item["path"] for item in diag1], invalid)
            self.assertIn("id is missing", diag1[1]["problem"])
            self.assertIn("submitted/at", diag1[3]["problem"])
            self.assertEqual(diag1, diag2)
            self.assertEqual(calls, [[*invalid, "verification/jobs/ok.json"], invalid])

        # No part of an incomplete response may enter the cache.
        with mock.patch.object(pipeline, "ROOT", root), mock.patch.object(pipeline, "show_many", return_value={}):
            with self.assertRaisesRegex(Problem, "cannot read job blob"):
                pipeline.queued_jobs([rev], lambda _: False, [], specs=specs)
            self.assertEqual(len(specs._specs), 0)
        # Subsequent recovery re-reads cleanly and matches uncached output.
        with mock.patch.object(pipeline, "ROOT", root):
            recovered = pipeline.queued_jobs([rev], lambda _: False, [], specs=specs)
            uncached = pipeline.queued_jobs([rev], lambda _: False, [])
            self.assertEqual(recovered, uncached)

    @cost("tool")
    def test_a_failed_git_read_cannot_substitute_another_heads_job(self):
        import pipeline
        root = self._git_repo()
        path = "verification/jobs/one.json"
        original, other = (json.dumps({"id": "one", "title": title}) for title in ("first", "second"))
        first = self._commit(root, {path: original})
        second = self._commit(root, {path: other})
        for response in (None, other.encode()):
            specs = dark_queue._JobSpecs()
            with self.subTest(response=response), dark_queue.commits_of(root, specs=specs):
                with mock.patch.object(pipeline, "show_many", return_value={path: response}), self.assertRaisesRegex(Problem, "cannot read job blob"):
                    pipeline.queued_jobs([first, second])
                self.assertEqual(pipeline.queued_jobs([first, second]), [(json.loads(original), path, first)])
                self.assertEqual(pipeline.queued_jobs([second, first]), [(json.loads(other), path, second)])

    @cost("tool")
    def test_wrong_types_allow_a_later_head_and_nested_replays_keep_their_own_specs(self):
        import pipeline
        from factory.test_dark_jobs import KEEPS

        root = self._git_repo()
        path = "verification/jobs/one.json"
        bad = self._commit(root, {path: json.dumps({"id": "one", "priority": "high"})})
        good = self._commit(root, {path: json.dumps({"id": "one", "priority": 1})})
        outer, inner = dark_queue._JobSpecs(), dark_queue._JobSpecs()
        original = pipeline.queued_jobs
        revs = [bad, good]
        diagnostics = []
        with mock.patch.object(pipeline, "ROOT", root):
            fresh = pipeline.queued_jobs(revs, diagnostics=diagnostics)
        self.assertEqual(fresh, [({"id": "one", "priority": 1}, path, good)])
        self.assertEqual([item["revision"] for item in diagnostics], [bad])

        with dark_queue.commits_of(root, specs=outer):
            for _ in range(2):
                problems = []
                self.assertEqual(pipeline.queued_jobs(revs, diagnostics=problems), fresh)
                self.assertEqual(problems, diagnostics)
            self.assertEqual(len(outer._specs), 1)
            with dark_queue.commits_of(root, specs=inner):
                self.assertEqual(pipeline.queued_jobs([good]), fresh)
                self.assertEqual(len(inner._specs), 1)
            # A held result can appear and disappear with identical Git inputs.
            inner.clear()
            with mock.patch.object(pipeline, "validate", return_value=[]), mock.patch.object(pipeline, "project_problems", return_value=[]):
                for resting, expected in (({}, {"runner": ["one"]}), ({"one": "passed"}, {}), ({}, {"runner": ["one"]})):
                    look = dark_jobs.keeper_saw({"look": dict(KEEPS, revs=[good], resting=resting)})
                    given = dark_queue.asked("keeper", look, [], {}, specs=outer)
                    self.assertEqual(dark_jobs.due(**given), expected)
            self.assertFalse(inner._specs)
        self.assertIs(pipeline.queued_jobs, original)

    @cost("tool")
    def test_eligibility_validation_claims_notices_and_reordered_heads_stay_fresh(self):
        import pipeline
        from factory.test_dark_jobs import KEEPS

        root = self._git_repo()
        j_one_v1 = {"id": "one", "format": 2, "title": "One v1", "steps": [{"name": "s", "run": "true"}]}
        j_two = {"id": "two", "title": "Two", "steps": [{"name": "s", "run": "true"}]}
        r1 = self._commit(root, {
            "verification/jobs/one.json": json.dumps(j_one_v1),
            "verification/jobs/two.json": json.dumps(j_two),
        }, "first head")
        # Second branch modifies one.json (different blob OID) and adds three.json.
        git(root, "checkout", "-q", "-b", "other")
        j_one_v2 = {"id": "one", "format": 2, "title": "One v2", "steps": [{"name": "s", "run": "true"}]}
        j_three = {"id": "three", "title": "Three", "steps": [{"name": "s", "run": "true"}]}
        r2 = self._commit(root, {
            "verification/jobs/one.json": json.dumps(j_one_v2),
            "verification/jobs/three.json": json.dumps(j_three),
        }, "second head")
        # Third branch has corrupt one.json on head 0 so head 1 must supply valid one.json (fallback check).
        git(root, "checkout", "-q", "-b", "broken", r1)
        r3 = self._commit(root, {"verification/jobs/one.json": "{corrupt"}, "corrupt head")

        def keeper_look(revs, **extra):
            return dark_jobs.keeper_saw({"look": {**KEEPS, "revs": list(revs), **extra}})

        def notice_for(pid):
            return {"local": {"status": "read", "expectedPid": 22, "pid": pid, "jobs": {"one": {"state": "deferred"}}},
                    "away": {"status": "no-runner"}, "level": 1, "landedLevel": 1, "handsOver": False}

        def starts_look(revs, **extra):
            return {"revs": list(revs), "ids": [], "minPriority": None, "rehearsal": None, "permits": None,
                    "drain": None, "handover": None, "watch": True, "settings": {"cpus": 2, "memory": 1024, "workers": 2},
                    "level": 1, "running": [], "began": "2026-12-24T02:00:05.000+00:00", "ended": [],
                    "since": "2026-12-24T02:00:00.000+00:00", "broken": [], "stagedAway": {}, "heard": None, "jobs": {}, **extra}

        scenarios = [
            # 1-2: Notice PID flip on identical commits (notice-validation control): validation must run afresh!
            ("keeper", keeper_look([r1, r2], level=1, notices=notice_for(21)), {}),
            ("keeper", keeper_look([r1, r2], level=1, notices=notice_for(22)), {}),
            # 3: Level bump on identical commits: format_needed & validate run afresh.
            ("keeper", keeper_look([r1, r2], level=2), {}),
            # 4-5: Held/nearby result and eligibility change on identical commits.
            ("keeper", keeper_look([r1, r2], level=2, uncommitted={"two": "passed"}), {"two": "passed"}),
            ("keeper", keeper_look([r1, r2], level=2, uncommitted={"two": "cancelled"}), {"two": "cancelled"}),
            # 6-7: scanClaims held vs released on identical commits.
            ("starts", starts_look([r1, r2], scanClaims=["two"]), {"two": "cancelled"}),
            ("starts", starts_look([r1, r2], scanClaims=[]), {"two": "cancelled"}),
            # 8: Reordered heads change which blob supplies job 'one'.
            ("keeper", keeper_look([r2, r1], level=2), {}),
            # 9: Corrupt head 0 must fall back to full listing on head 1 and pick up valid 'one'.
            ("keeper", keeper_look([r3, r1], level=2), {}),
        ]

        validate_stub = lambda job, schema: ["unsupported"] if job.get("format") == 2 else []
        orig_show_many = pipeline.show_many
        cached_blobs_read = 0

        def count_show_many(commit, paths, blobs=None):
            nonlocal cached_blobs_read
            cached_blobs_read += len(paths)
            return orig_show_many(commit, paths, blobs)

        # Compute uncached reference inputs & decisions.
        expected = []
        with dark_queue.commits_of(root), mock.patch.object(pipeline, "validate", side_effect=validate_stub), \
                mock.patch.object(pipeline, "project_problems", return_value=[]):
            for part, look, statuses in scenarios:
                files = dark_jobs.read(look, statuses)
                said = dark_jobs.due(look, statuses, files) if part == "keeper" else dark_jobs.answer(look, statuses, {}, files)
                expected.append((files, said))

        # Verify notice-PID flip actually changed problems & decision in the reference itself!
        self.assertEqual(expected[0][0]["problems"], {})
        self.assertEqual(expected[1][0]["problems"], {"one": ["unsupported"]})
        # Verify reordered heads picked up One v2 vs One v1!
        self.assertEqual(dict((j, spec["title"]) for j, spec, _ in expected[2][0]["jobs"])["one"], "One v1")
        self.assertEqual(dict((j, spec["title"]) for j, spec, _ in expected[7][0]["jobs"])["one"], "One v2")
        # Verify corrupt head 0 fell back to head 1's valid 'one'!
        self.assertEqual(dict((j, spec["title"]) for j, spec, _ in expected[8][0]["jobs"])["one"], "One v1")

        # Now run the same 9 scenarios in one batch WITH _JobSpecs and assert 100% parity + reuse!
        specs = dark_queue._JobSpecs()
        val_calls = 0

        def counting_validate(job, schema):
            nonlocal val_calls
            val_calls += 1
            return validate_stub(job, schema)

        actual = []
        with dark_queue.commits_of(root, specs=specs), mock.patch.object(pipeline, "validate", side_effect=counting_validate), \
                mock.patch.object(pipeline, "project_problems", return_value=[]), \
                mock.patch.object(pipeline, "show_many", side_effect=count_show_many):
            for part, look, statuses in scenarios:
                files = dark_jobs.read(look, statuses)
                said = dark_jobs.due(look, statuses, files) if part == "keeper" else dark_jobs.answer(look, statuses, {}, files)
                actual.append((files, said))
        self.assertEqual(actual, expected)
        # Across 9 looks x 3 jobs = 27 job reads, only 4 unique valid blobs + 1 corrupt blob were read from Git!
        self.assertEqual(cached_blobs_read, 5)
        self.assertGreater(val_calls, 10)  # validation ran afresh on every eligible look

    @cost("tool")
    def test_nothing_late_passes_with_job_report_preloaded(self):
        import importlib
        from itertools import chain
        import pipeline
        for name in ("job_report", "project_inputs", "result_inputs", *chain(*dark_queue.RULES.values())):
            importlib.import_module(name)
        pipeline.workload("release_rehearsal")
        self.enterContext(mock.patch.object(dark_box, "named", None))
        dark_box.version(dark_queue.KINDS)
        root = self._git_repo()
        r1 = self._commit(root, {"verification/jobs/a.json": json.dumps({"id": "a"})})
        r2 = self._commit(root, {"verification/jobs/b.json": json.dumps({"id": "b"})})
        specs = dark_queue._JobSpecs()
        with dark_queue.commits_of(root, specs=specs):
            pipeline.queued_jobs([r1, r2], lambda _: False)
            pipeline.queued_jobs([r1, r2], lambda _: False)
        dark_box.nothing_late()


if __name__ == "__main__":
    unittest.main()
