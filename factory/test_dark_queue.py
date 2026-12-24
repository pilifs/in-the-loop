"""The dark run for jobs, from the passes of a real runner in a small repository to the comparison."""
from datetime import datetime, timezone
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
from factory.services import dark_box, dark_jobs, dark_queue, dark_run  # noqa: E402
from factory.test_dark_run import able  # noqa: E402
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
        self.assertEqual(dark_queue.standing(self.journal()), {blocked: {"state": "blocked"}})
        with mock.patch.object(dark_run, "box") as box:    # nothing new
            self.assertEqual(self.follow() | {"at": ""}, status | {"at": ""})
        box.assert_not_called()

        again, status = self.repaired(fails), self.follow()
        found = status["compared"]["starts"]
        self.assertGreater(found["all"], passes)
        self.assertEqual((found["all"] - found["same"], status["starts"], dark_queue.standing(self.journal())), (0, 5, {}))
        self.assertEqual([one["event"]["item"] for one in self.journal().events(kind="StartJob")][-2:], ["job/" + again, "job/" + blocked])
        # A replay gives the same answers from the record of a pass alone, without Git or any other program.
        component, = replay.components(["starts"])
        recorded = list(dark_queue.recorded(self.repo.dir))
        self.assertEqual([replay.ask(component, given) for _, given, _ in recorded], [answer for _, _, answer in recorded])

    @cost("tool")
    def test_a_lost_status_or_journal_is_made_again(self):
        jobs, earlier = self.four_jobs()
        self.repaired(jobs[2])
        same, status = lambda status: {key: status[key] for key in ("compared", "starts", "place", "pass")}, self.follow()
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
        self.assertEqual(len(list(dark_queue.recorded(self.repo.dir))), len(rows) - 1)

    @cost("tool")
    def test_a_long_backlog_is_worked_off_piece_by_piece(self):
        for n in range(3):
            self.repo.submit2(f"Job {n}", "build", "--run", "true")
            self.run_jobs()
        passes, seen = len(list(dark_queue.saved(None, None))), []
        with mock.patch.object(dark_queue, "SLICE", 2):
            while not seen or seen[-1][1]:
                found = self.follow()["compared"]["starts"]
                seen.append((found["all"], found["waiting"]))
        self.assertEqual(seen, [(min(2 * n, passes), max(passes - 2 * n, 0)) for n in range(1, len(seen) + 1)])
        self.assertGreater(len(seen), 1)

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


class SavedRows(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
