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
from factory.test_dark_run import able, instead_of_itl  # noqa: E402
import replay  # noqa: E402
from test_formats import Repo  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
