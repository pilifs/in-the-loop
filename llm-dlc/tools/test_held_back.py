"""While one result is held, the results of the other jobs go on, and nothing of the held one gets out with them.

The collector, the keeper and the writer's journal are the real ones, on a small repository of made-up jobs. Only the commit is made
here, and it asks what the writer asks, where the writer asks it."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

from factory.briefs import keeper_receipts, machine_budget, queue_keeping
from factory.landing import commit_writer
from factory.services import dark_jobs
import held_results
import run_common
sys.path += [str(Path(__file__).resolve().parents[2] / name) for name in ("jobs", "lib/tools")]
import held_back  # noqa: E402
import pipeline  # noqa: E402
from cost_tier import cost  # noqa: E402
from build.checks.own_git import setUpModule  # noqa: E402, F401
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))

DAY = "verification/results/2026/12/24"
HELD, SECOND, THIRD = (f"20261224-00000{n}-{name}" for n, name in enumerate(("secretive", "second", "third")))
# Whatever a commit says of the held job has one of these.
TRACES = (HELD, "SECRET")
SHARED = "made/shared.txt"
KEY = "ab" * 32
RESOLUTION = "verification/jobs/2026/12/24/20261224-000009-resolve.json", f"verification/readiness/{KEY}.json"
TABLE = """import json, pathlib
made = {p.name: p.read_text() for p in sorted(pathlib.Path("made").glob("*"))}
for name, text in {"index.json": json.dumps(made), "README.md": " ".join(made), "gap-inventory.md": str(made)}.items():
    pathlib.Path("examples", name).write_text(text)
"""
COSTS = """import json, pathlib
found = pathlib.Path("verification/test-costs/observations").glob("*")
pathlib.Path("lib/tests/costs.json").write_text(json.dumps(sorted(p.read_text() for p in found)))
"""


class Checkout(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root, self.spool = base / "checkout", base / "checkout/verification/.state"
        self.enterContext(mock.patch.dict(os.environ, {
            "XDG_STATE_HOME": str(base / "state"), "VERIFY_MACHINE_CONFIG": "", "ITL_ORIGINALS_OFF": "1", "ITL_EVENT_CLI": "",
            **{f"GIT_{who}_{what}": "t@example.invalid" for who in ("AUTHOR", "COMMITTER") for what in ("NAME", "EMAIL")}}))
        for name, text in {
                ".gitignore": "verification/.state/\nllm-dlc/loop-summaries/\n.jj/\n", "examples/tools/build.py": TABLE, "lib/tools/test_costs.py": COSTS,
                "examples/index.json": json.dumps({"shared.txt": "as it was"}), "examples/README.md": "shared.txt",
                "examples/gap-inventory.md": str({"shared.txt": "as it was"}), "lib/tests/costs.json": "[]", SHARED: "as it was", "verification/results/index.json": "",
                "verification/pipeline.toml": '[runner]\nisolation = "none"\ndisk_mode = "off"\nafter_collect = ["python3 examples/tools/build.py --index-only"]\n',
                **{f"verification/jobs/2026/12/24/{job}.json": "{}" for job in (HELD, SECOND, THIRD)}}.items():
            self.write(name, text)
        (self.root / ".jj").mkdir()
        (self.root / SHARED).chmod(0o755)
        self.enterContext(mock.patch.object(pipeline, "ROOT", self.root))
        self.git("init", "-q")
        pipeline.write_index()
        self.git("add", "-A")
        self.git("commit", "-qm", "start")
        self.source = self.git("rev-parse", "HEAD")
        self.writer = commit_writer.Authority(self.root)
        self.writer.directory.mkdir()
        self.writer.initialize(self.source, "made-up")
        self.asks = False    # whether a job waits for a resolution
        self.said = []    # each command of the pipeline
        self.asked = []    # how the writer answered each request
        self.then = {}    # what happens once: right after a collect, before a request, or when the writer has it
        self.enterContext(mock.patch.object(keeper_receipts.writer_workspace, "refresh", side_effect=lambda authority: self.refresh()))
        self.enterContext(mock.patch.object(run_common, "working_parents", side_effect=lambda root: [self.git("rev-parse", "HEAD")]))
        for where, name, stand_in in ((queue_keeping, "pipeline", self.pipeline), (run_common, "view", lambda root: self.view()),
                                      (keeper_receipts.queue_state, "watcher_root", lambda root: self.root),
                                      (keeper_receipts, "subprocess", SimpleNamespace(run=self.commit, DEVNULL=None))):
            self.enterContext(mock.patch.object(where, name, side_effect=stand_in) if name != "subprocess" else mock.patch.object(where, name, stand_in))

    def write(self, name, text):
        (self.root / name).parent.mkdir(parents=True, exist_ok=True)
        (self.root / name).write_text(text)

    def git(self, *args, **env):
        return subprocess.run(["git", *args], cwd=self.root, env={**os.environ, **env}, check=True, capture_output=True, text=True).stdout.strip()

    def finished(self, job, status="passed", at="2026-12-24T00:00:00+00:00", **outputs):
        """The staged result of a JOB, with OUTPUTS by path. What the held one says has a word that must not get out."""
        word = "SECRET" if job == HELD else "plain"
        folder = self.spool / "results" / job
        for name, text in {"logs/1-run.log": f"{word} log", "changes.diff": f"{word} diff", **{f"outputs/{path}": text for path, text in outputs.items()}}.items():
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_text(text)
        spec = {"id": job, "title": f"{word} title", "purpose": "verify"}
        (folder / "result.json").write_text(json.dumps({
            "id": job, "status": status, "summary": f"{word} summary", "title": spec["title"], "job": {"spec": spec}, "sourceCommit": self.source,
            "finishedAt": at, "attention": [], "steps": [], "collected": None,
            "outputs": [{"path": path, "change": "added", "sha256": pipeline.sha256(text.encode())} for path, text in outputs.items()]}))

    def resolve(self):
        """`pipeline.py resolve`: a job for the request, unless one is written already."""
        job, operation = (self.root / name for name in RESOLUTION)
        if job.exists():
            return {"written": [], "skipped": [{"key": KEY, "why": "a resolution job for it is written and not committed yet"}]}
        for path in (job, operation):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("{}")
        return {"written": [{"key": KEY, "job": job.stem, "path": RESOLUTION[0], "operation": RESOLUTION[1], "wantedBy": ["asks"]}], "skipped": []}

    def view(self):
        """The two lists are the pipeline's own. The jobs are listed here, because the made-up ones have no real specification."""
        back = {path.name: json.loads((path / "result.json").read_text()) for path in sorted((self.spool / "results").glob("*"))}
        lying = pipeline.layout.results(self.root)
        open_ = not self.git("ls-tree", "-r", "--name-only", self.writer.ref(commit_writer.LINE), "--", RESOLUTION[0])
        return {"readiness": [{"key": KEY, "unanswered": open_, "wantedBy": ["asks"]}] if self.asks else [],
                "jobs": [{"id": "asks", "state": "waiting"}] * self.asks + [{"id": job, "state": "collected" if job in lying else "finished", "labels": {"proof-producer": ["a-run"]},
                          "result": {"where": "staged", "status": row["status"], "finishedAt": row["finishedAt"]}} for job, row in back.items()],
                "collectedNotCommitted": pipeline.collected_not_committed(self.spool), "snapshot": {"stateDir": str(self.spool)},
                "stagedForRelease": sorted(job for job in back if (self.spool / "results" / job / pipeline.AWAITING_ADMISSION).is_file())}

    def pipeline(self, root, *args):
        self.said.append(args)
        if args[0] == "resolve":
            return subprocess.CompletedProcess(args, 0, json.dumps(self.resolve()), "")
        out, code, err = io.StringIO(), 1, ""
        with contextlib.redirect_stdout(out):
            try:
                code = pipeline.main(list(args)) or 0
            except (ValueError, held_results.Problem) as error:
                err = str(error)
        if "--keep-staged" in args and code == 0:
            self.then.pop("collected", lambda: None)()
        return subprocess.CompletedProcess(args, code, out.getvalue(), err)

    def refresh(self):
        """The checkout moves to the line's tip and keeps its uncommitted files, or refuses as the real one does."""
        before, tip = self.git("rev-parse", "HEAD"), self.writer.ref(commit_writer.LINE)
        landed = self.git("diff", "--name-only", before, tip).splitlines()
        for name in set(landed).intersection(self.changed()):
            if not (self.root / name).is_file() or self.git("hash-object", name) != self.git("rev-parse", f"{tip}:{name}"):
                raise queue_keeping.OverlappingEdits("integration workspace has overlapping uncommitted edits")
        self.git("reset", "-q", tip)
        self.git("checkout", "-q", tip, "--", *landed)

    def make_again(self):
        """The hooks, without a process for each."""
        with contextlib.chdir(self.root):
            exec(TABLE, {})
            exec(COSTS, {})

    def changed(self):
        return [*self.git("diff", "--name-only", "HEAD").splitlines(), *self.git("ls-files", "--others", "--exclude-standard").splitlines()]

    def somebody_lands(self, *names, **files):
        """Another commit reaches the line, from another workspace: with NAMES as they are here, and FILES as given."""
        tip = self.writer.ref(commit_writer.LINE)
        index = {"GIT_INDEX_FILE": str(self.root / ".git/other")}
        self.git("read-tree", tip, **index)
        for name, text in (files or {} if names else {f"other-{len(self.asked)}": "", **files}).items():
            (self.root / ".git/text").write_text(text)
            self.git("update-index", "--add", "--cacheinfo", f"100644,{self.git('hash-object', '-w', '.git/text')},{name}", **index)
        if names:
            self.git("add", "--", *names, **index)
        other = self.git("commit-tree", self.git("write-tree", **index), "-p", tip, "-m", "other work")
        self.assertEqual(self.writer.admit(self.writer.request(f"other/{other}", tip, other)["attempt"], lambda *_: {})["state"], "accepted")

    def commit(self, command, **_):
        """`sync.py commit` for the keeper: one candidate of exactly these files, and the writer's journal decides."""
        submission, expected = command[command.index("--submission") + 1], command[command.index("--expected") + 1]
        self.then.pop("early", lambda: None)()
        if expected != self.writer.ref(commit_writer.LINE):
            self.asked.append("turned away")
            return subprocess.CompletedProcess(command, 1, "", f"stale integration parent {expected}. Current canonical tip is {self.writer.ref(commit_writer.LINE)}")
        paths, (title, body) = command[command.index("--only") + 1:command.index("-m")], [command[n + 1] for n, word in enumerate(command) if word == "-m"]
        index = {"GIT_INDEX_FILE": str(self.root / ".git/candidate")}
        parent = self.git("rev-parse", "HEAD")
        self.git("read-tree", parent, **index)
        self.git("add", "--", *paths, **index)
        if not self.git("diff", "--cached", "--name-only", parent, **index):
            return subprocess.CompletedProcess(command, 1, "", "no path named after --only has a change that a commit could take")
        candidate = self.git("commit-tree", self.git("write-tree", **index), "-p", parent, "-m", title, "-m", body)
        request = self.writer.request(submission, expected, candidate, paths=paths)
        self.then.pop("asked", lambda: None)()

        def evaluate(request, satisfied):
            if why := self.then.pop("refused", None) or held_results.before_landing(self.root, request["paths"]):
                raise commit_writer.WriterError("candidate refused: " + " | ".join(why))
            return {}
        result = self.writer.admit(request["attempt"], evaluate)
        self.asked.append(result["state"])
        if landed := result["state"] == "accepted":
            self.git("reset", "-q", candidate)
        self.then.pop("answered", lambda: None)()
        return subprocess.CompletedProcess(command, int(not landed), json.dumps(result), "")

    def hold(self, case=f"{DAY}/{HELD}"):
        held_results.add(self.root, case, "a made-up reason", sessions=["s1"])

    def decide(self, state, **more):
        with mock.patch.object(held_results.person, "at_terminal", return_value=True):
            held_results.decide(self.root, held_results.holds(self.root)[-1]["id"], state, "looked at it", **more)

    def keep(self, action="collect"):
        """One look of the keeper, and how many commands it gave the pipeline."""
        before = len(self.said)
        return queue_keeping.keep(self.root, actions=(action,)), len(self.said) - before

    def line(self):
        """Every file on the line, with what it holds."""
        tip = self.writer.ref(commit_writer.LINE)
        return {name: self.git("show", f"{tip}:{name}") for name in self.git("ls-tree", "-r", "--name-only", tip).splitlines()}

    def on_the_line(self, *jobs):
        """These jobs have landed, each with its row in the index, and nothing that has landed or waits here tells of the held one."""
        files = self.line()
        self.assertEqual({job for job in (HELD, SECOND, THIRD) if f"{DAY}/{job}/result.json" in files}, set(jobs))
        if jobs:
            self.assertEqual({row["id"] for row in json.loads(files[f"{DAY}/index.json"])["results"]}, set(jobs))
        if HELD in jobs:
            return files
        said = self.git("log", "--format=%B", f"{self.source}..{self.writer.ref(commit_writer.LINE)}")
        here = {path.relative_to(self.root).as_posix(): path.read_text() for top in ("made", "examples", "lib", "verification") for path in (self.root / top).rglob("*")
                if path.is_file() and self.spool not in path.parents}
        for where in ({"the message": said}, files, here):
            for name, text in where.items():
                if not name.startswith("verification/jobs/"):
                    self.assertFalse([word for word in TRACES if word in name or word in text], name)
        self.assertEqual(self.git("status", "--porcelain"), "", "nothing is left that another commit could take")
        return files


OBSERVED = "verification/test-costs/observations"


@cost("tool")
class OthersGoOn(Checkout):
    def setUp(self):
        super().setUp()
        # The held job passed, and what it wrote is in the way of the second one's.
        self.finished(HELD, **{"made/new.txt": "SECRET output", SHARED: "SECRET change", f"{OBSERVED}/held.json": "SECRET cost"})
        self.finished(SECOND, **{"made/second.txt": "plain output", SHARED: "plain change", f"{OBSERVED}/second.json": "plain cost"})
        self.finished(THIRD, status="failed", **{"made/third.txt": "kept"})

    def others_landed(self, report):
        self.assertEqual(report["collected"], sorted([SECOND, THIRD]))
        self.assertNotIn("collectionError", report)
        files = self.on_the_line(SECOND, THIRD)
        self.assertEqual(files[SHARED], "plain change", "as if the held job had never been there")
        self.assertEqual(json.loads(files[f"{DAY}/{SECOND}/result.json"])["collected"]["conflicts"], [])
        self.assertEqual(json.loads(files["examples/index.json"]), {"second.txt": "plain output", "shared.txt": "plain change"})
        self.assertEqual(json.loads(files["lib/tests/costs.json"]), ["plain cost"])
        self.assertIn("1 passed, 1 failed", self.git("log", "-1", "--format=%s", self.writer.ref(commit_writer.LINE)))
        self.assertEqual({path.name for path in (self.spool / "results").iterdir()}, {HELD}, "only its staged copy is left")

    def quiet(self):
        for _ in range(2):
            self.assertEqual(self.keep(), ({"outcomes": []}, 0))
        self.assertFalse(queue_keeping.keeper_pending(self.root) or queue_keeping.keeper_issues(self.root))
        queue_keeping.require_clear_keeper(self.root)

    @cost("tool")
    def test_held_before_the_results_are_chosen_and_cleared_later(self):
        self.hold()    # it is only staged by then
        self.assertTrue((held_results.home() / "H1/case/logs/1-run.log").is_file())
        report, commands = self.keep()
        self.others_landed(report)
        self.assertEqual(commands, 2, "one collect and one release")
        self.assertFalse(any(HELD in args for args in self.said))
        self.quiet()
        self.hold()    # a second session can still join it
        self.decide(held_results.CLEARED)
        self.assertEqual(self.keep()[0]["collected"], [HELD])
        files = self.on_the_line(HELD, SECOND, THIRD)
        self.assertEqual((files["made/new.txt"], files[SHARED]), ("SECRET output", "plain change"))
        self.assertEqual(json.loads(files[f"{DAY}/{HELD}/result.json"])["collected"]["conflicts"], [SHARED])
        self.quiet()

    @cost("tool")
    def test_held_once_the_collect_has_written_it_and_kept_for_good(self):
        self.then["collected"] = self.hold
        self.others_landed(self.keep()[0])
        self.assertEqual(self.asked, ["accepted"], "the keeper asked before it handed anything over")
        self.quiet()
        self.decide(held_results.KEPT)
        self.quiet()
        self.decide(held_results.KEPT, may_go=["logs"])
        self.quiet()
        self.on_the_line(SECOND, THIRD)
        self.decide(held_results.KEPT, may_go=["result.json", "logs", "changes.diff", "outputs"])
        self.assertEqual(self.keep()[0]["collected"], [HELD], "the person let all of it go")

    @cost("tool")
    def test_held_while_the_writer_checks(self):
        self.then["asked"] = self.hold
        self.others_landed(self.keep()[0])
        self.assertEqual(self.asked, ["blocked", "accepted"])
        self.quiet()

    @cost("tool")
    def test_a_keeper_that_was_stopped_after_the_refusal_starts_over_and_other_refusals_stay_uncertain(self):
        def cut():
            raise KeyboardInterrupt
        self.then.update(asked=self.hold, answered=cut)
        with self.assertRaises(KeyboardInterrupt):
            self.keep()
        pending = keeper_receipts.read(self.root)["pending"]["collect"]
        self.assertEqual([one["state"] for one in self.writer.pending_receipt(pending["submission"])["attempts"]], ["blocked"])
        self.assertTrue(keeper_receipts.over(self.root, pending))
        for other in ({"state": "blocked", "reason": "candidate refused: something else"}, {"state": "recorded"}):
            with mock.patch.object(commit_writer.Authority, "pending_receipt", return_value={
                    "attempts": [{"state": "blocked", "reason": f"candidate refused: {held_results.STOPPED} (H1)"}, other]}):
                self.assertFalse(keeper_receipts.over(self.root, pending))
                self.assertEqual(self.keep()[0]["outcomes"][0]["state"], "uncertain")
        with mock.patch.object(commit_writer.Authority, "pending_receipt", return_value={"attempts": []}):
            self.assertFalse(keeper_receipts.over(self.root, {**pending, "before": "0" * 40}), "its command may still be at work")
        self.assertEqual(self.writer.ref(commit_writer.LINE), self.source)
        self.others_landed(self.keep()[0])
        self.quiet()

    def test_a_refusal_for_another_reason_stops_and_so_do_holds_that_nobody_can_read(self):
        self.then["refused"] = [f"{held_results.STOPPED} (H8). Only a person can let it go: {held_results.TOOL} show H8", "something else"]
        self.assertIn("something else", self.keep()[0]["collectionError"])
        for _ in range(2):
            report, commands = self.keep()
            self.assertEqual((report["outcomes"][0]["state"], commands), ("uncertain", 0))
        with self.assertRaisesRegex(queue_keeping.Problem, "unresolved collect"):
            queue_keeping.require_clear_keeper(self.root)
        state = keeper_receipts.read(self.root)
        state["pending"] = {}
        keeper_receipts.save(self.root, state)
        self.hold()
        (held_results.home() / "H1/hold.json").write_text("{")
        self.assertIn("cannot read the held results", self.keep()[0]["collectionError"])
        self.assertEqual(self.writer.ref(commit_writer.LINE), self.source)

    @cost("tool")
    def test_all_results_are_held(self):
        for job in (SECOND, THIRD):
            pipeline.shutil.rmtree(self.spool / "results" / job)
        self.then["collected"] = self.hold
        self.keep()
        self.on_the_line()
        self.quiet()


@cost("tool")
class TakenOut(Checkout):
    def collect(self, *args):
        done = self.pipeline(self.root, "collect", "--json", *(args or ("--keep-staged",)))
        return json.loads(done.stdout) if done.returncode == 0 else done.stderr

    def files(self):
        return {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file() and not {".git", "publication.lock"}.intersection(path.parts)}

    @cost("tool")
    def test_nothing_changes_if_it_cannot_be_put_back_exactly(self):
        self.finished(HELD, **{"made/new.txt": "SECRET output"})
        self.collect()
        self.hold()
        staged, output, note = self.spool / "results" / HELD, self.root / "made/new.txt", self.root / DAY / HELD / "note.md"

        def refused(why):
            before = self.files()
            said = self.collect()
            self.assertIn(why, said)
            self.assertIn("(H1)", said)
            self.assertFalse([word for word in (*TRACES, "made") if word in said])
            self.assertEqual(self.files(), before)
        output.write_text("edited since")
        refused("one of its outputs has changed since")
        other = self.root / "other.txt"
        other.write_text("SECRET output")
        output.unlink()
        output.symlink_to(other)
        refused("regular file of its own")
        self.assertTrue(output.is_symlink())
        output.unlink()
        other.unlink()
        output.write_text("SECRET output")
        for name, text in (("note.md", "only here"), ("pipeline-error.json", "null")):
            note = note.with_name(name)
            note.write_text(text)
            refused("its staged copy isn't complete")
            note.unlink()
        kept = (staged / "logs/1-run.log").read_bytes()
        (staged / "logs/1-run.log").write_text("another run")
        refused("its staged copy isn't complete")
        (staged / "logs/1-run.log").write_bytes(kept)
        self.collect()
        self.assertFalse(output.exists() or (self.root / DAY / HELD).exists())
        self.assertEqual(self.git("status", "--porcelain"), "")

    @cost("tool")
    def test_removing_a_held_result_never_overwrites_other_edits(self):
        self.finished(HELD, **{SHARED: "job output"})
        self.collect()
        self.hold()
        for name in (f"{DAY}/index.json", "verification/results/2026/12/23/index.json",
                     f"{DAY}/{HELD}/result.json", f"{DAY}/{HELD}/changes.stat"):
            with self.subTest(name=name):
                path = self.root / name
                old = path.read_bytes() if path.exists() else None
                if name.endswith("result.json"):
                    pipeline.write_json(path, {**json.loads(old), "summary": "edited after collection"})
                else:
                    self.write(name, "local edit")
                before = self.files()
                refusal = self.collect()
                self.assertIsInstance(refusal, str)
                self.assertIn("(H1)", refusal)
                self.assertNotIn(name, refusal)
                self.assertEqual(self.files(), before)
                if old is None:
                    path.unlink()
                else:
                    path.write_bytes(old)
        self.assertIsInstance(self.collect(), dict)
        self.assertEqual((self.root / SHARED).read_text(), "as it was")

    @cost("tool")
    def test_what_was_made_again_since_is_no_edit(self):
        self.finished(HELD, **{"made/new.txt": "SECRET output"})
        self.collect()
        self.hold()
        # Another session adds its own file and makes the table again, as each collect does.
        self.write("made/local.txt", "theirs")
        subprocess.run([sys.executable, "examples/tools/build.py"], cwd=self.root, check=True)
        self.assertIsInstance(self.collect(), dict)
        self.assertEqual(json.loads((self.root / "examples/index.json").read_text()), {"local.txt": "theirs", "shared.txt": "as it was"})
        self.assertEqual(sorted(self.changed()), ["examples/README.md", "examples/gap-inventory.md", "examples/index.json", "made/local.txt"])

    @cost("tool")
    def test_nothing_is_written_through_a_link(self):
        self.finished(HELD, **{SHARED: "SECRET change", f"{OBSERVED}/held.json": "SECRET cost"})
        self.collect()
        self.hold()
        other = self.root / "other.json"
        for name in ("examples/index.json", "examples/README.md", "examples/gap-inventory.md", "lib/tests/costs.json",
                     "verification/results/index.json", f"{DAY}/index.json"):
            path = self.root / name
            made = path.read_bytes()
            for link in ("hard", "symbolic"):
                with self.subTest(name=name, link=link):
                    if link == "hard":
                        os.link(path, other)
                    else:
                        other.write_text("somebody else's")
                        path.unlink()
                        path.symlink_to(other)
                    before = self.files()
                    self.assertIn("regular file of its own", self.collect())
                    self.assertEqual(self.files(), before)
                    path.unlink()
                    path.write_bytes(made)
                    other.unlink()
        self.assertIsInstance(self.collect(), dict)
        self.assertEqual(self.git("status", "--porcelain"), "")

    @cost("tool")
    def test_no_note_in_the_state_folder_is_written_through_a_link(self):
        self.finished(HELD, **{SHARED: "SECRET change"})
        self.finished(SECOND)
        self.collect()
        self.hold()
        pipeline.shutil.rmtree(self.spool / "results" / SECOND)    # it stays, so the list of pending results is written again
        others = {}
        for name in ("collected-not-committed.json", "last-collect.json"):
            other = self.root / f"other-{name}"
            os.link(self.spool / name, other)
            others[other] = other.read_bytes()
        self.collect()
        self.assertEqual({other: other.read_bytes() for other in others}, others)
        self.assertEqual(json.loads((self.spool / "collected-not-committed.json").read_text()), [SECOND])
        # Even a link with the name of the temporary file stays as it is.
        path, other = self.spool / "note.json", next(iter(others))
        (link := path.with_name(f"note.json.{bytes(6).hex()}.tmp")).symlink_to(other)
        with mock.patch.object(pipeline.os, "urandom", bytes), self.assertRaises(FileExistsError):
            pipeline.write_json(path, "text")
        self.assertEqual((link.is_symlink(), path.exists(), other.read_bytes()), (True, False, others[other]))

    @cost("tool")
    def test_all_come_out_and_a_cut_anywhere_changes_nothing_in_the_end(self):
        self.cut_off_anywhere("all come out")

    @cost("tool")
    def test_a_held_one_comes_out_and_a_cut_anywhere_changes_nothing_in_the_end(self):
        self.cut_off_anywhere("one is held")

    @cost("tool")
    def test_another_one_stays_and_a_cut_anywhere_changes_nothing_in_the_end(self):
        self.cut_off_anywhere("another one stays")

    @cost("tool")
    def test_one_without_its_folder_comes_out_and_a_cut_anywhere_changes_nothing_in_the_end(self):
        self.cut_off_anywhere("its folder was deleted")

    @cost("tool")
    def test_all_come_out_and_what_has_landed_since_a_cut_anywhere_stays(self):
        self.cut_off_anywhere("all come out", landed="take-out")

    @cost("tool")
    def test_the_keeper_releases_what_has_landed_since_a_cut_anywhere(self):
        self.cut_off_anywhere("all come out", landed="keeper")

    @cost("tool")
    def test_outputs_that_somebody_writes_again_after_a_cut_anywhere_stay(self):
        self.cut_off_anywhere("one is held", rewritten=True)

    @cost("tool")
    def test_what_lands_while_the_list_is_read_stays(self):
        self.finished(SECOND, **{"made/second.txt": "plain output"})
        self.collect()
        read, before = pipeline.collected_not_committed, self.files()

        def lands_just_after(*args, **more):
            noted = read(*args, **more)
            if not self.git("diff", "--name-only", self.source, self.writer.ref(commit_writer.LINE)):
                self.somebody_lands(*self.changed())
            return noted
        with mock.patch.object(pipeline, "collected_not_committed", side_effect=lands_just_after):
            held_back.take_out(pipeline, pipeline.load_config(), everything=True)
        self.assertEqual(self.files(), before)

    @cost("tool")
    def test_what_lands_after_a_cut_stays_though_the_checkout_does_not_follow_yet(self):
        self.finished(SECOND, **{"made/second.txt": "plain output"})
        self.collect()
        mine = {path: path.read_bytes() for path in (self.root / "made/second.txt", self.root / DAY / SECOND / "result.json")}
        with mock.patch.object(held_back, "_put", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.collect("--take-out")
        self.somebody_lands(*self.changed())
        self.collect("--take-out")
        self.assertEqual({path: path.read_bytes() for path in mine}, mine)
        self.keep()
        self.assertEqual((self.changed(), self.view()["jobs"]), ([], []))

    @cost("tool")
    def test_a_folder_that_was_moved_after_a_cut_is_not_followed(self):
        self.finished(HELD, **{SHARED: "SECRET change"})
        self.collect()
        self.hold()
        with mock.patch.object(held_back, "_put", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.collect()
        (self.root / "made").rename(self.root / "moved")
        (self.root / "made").symlink_to(self.root / "moved")
        self.assertIn("since it was put back", self.collect())
        self.assertEqual((self.root / "moved/shared.txt").read_text(), "SECRET change")

    @cost("tool")
    def test_a_version_that_git_cannot_read_is_not_taken_for_a_missing_one(self):
        self.finished(HELD, **{SHARED: "SECRET change"})
        self.collect()
        self.hold()
        git, replace, fails = pipeline.git, pipeline.replace_file, [True]

        def broken(*args, **more):
            if fails and {"ls-tree", "cat-file"}.intersection(args):
                raise RuntimeError(f"git: cannot read {SHARED}")
            return git(*args, **more)

        def then_broken(path, *more):
            replace(path, *more)
            fails.append(path.name)
        for resumed in (False, True):
            if resumed:
                with mock.patch.object(held_back, "_put", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                    self.collect()
            before = self.files()
            with mock.patch.object(pipeline, "git", broken):
                refusal = self.collect()
            self.assertIn("Git can't read", refusal)
            self.assertNotIn(SHARED, refusal)
            self.assertEqual(self.files(), before)
        # Once the first file is written, every version has been read, and Git isn't asked again.
        fails.clear()
        with mock.patch.object(pipeline, "git", broken), mock.patch.object(pipeline, "replace_file", then_broken):
            self.assertIsInstance(self.collect(), dict)
        self.assertEqual(fails[0], held_back.UNFINISHED)
        self.on_the_line()

    @cost("tool")
    def test_an_edit_during_the_way_out_is_left_alone(self):
        self.finished(HELD, **{SHARED: "SECRET change"})
        self.collect()
        self.hold()
        replace, note = pipeline.replace_file, self.root / DAY / HELD / "note.md"
        for path in (self.root / "verification/results/index.json", self.root / SHARED, note):
            with self.subTest(path=path.name):
                old = path.read_bytes() if path.exists() else None

                def edited(target, *more):
                    replace(target, *more)
                    if target.name == held_back.UNFINISHED:
                        path.write_text("an edit")
                with mock.patch.object(pipeline, "replace_file", side_effect=edited):
                    self.assertIn("left alone", self.collect())
                self.assertEqual(path.read_text(), "an edit")
                self.assertIsInstance(self.collect(), str)
                self.assertEqual(path.read_text(), "an edit")
                path.unlink() if path == note else path.write_text("as it was") if path.name == "shared.txt" else path.write_bytes(old)
        self.assertIsInstance(self.collect(), dict)
        self.on_the_line()

    @cost("tool")
    def test_an_ignored_output_comes_back_only_whole_and_never_over_another_file(self):
        name = "llm-dlc/loop-summaries/out.txt"
        self.finished(SECOND, **{name: "for its reader"})
        self.collect()
        self.somebody_lands(*self.changed())
        self.refresh()
        path, staged, ignored = self.root / name, self.spool / "results" / SECOND, pipeline.ignored_untracked
        path.unlink()
        (staged / "outputs" / name).write_text("for its")
        self.assertIn("damaged", self.collect("--release-staged", SECOND))
        self.assertTrue(staged.exists() and not path.exists())
        (staged / "outputs" / name).write_text("for its reader")

        def another_writes(names):
            found = ignored(names)
            path.write_text("newer")
            return found
        with mock.patch.object(pipeline, "ignored_untracked", side_effect=another_writes):
            self.collect("--release-staged", SECOND)
        self.assertEqual((path.read_text(), staged.exists(), path.stat().st_nlink, [*path.parent.glob("*.tmp")]), ("newer", False, 1, []))

    @cost("tool")
    def test_a_local_return_to_the_version_of_the_jobs_commit_comes_back(self):
        self.write(SHARED, "newer")
        self.git("commit", "-qam", "a newer version")
        self.write(SHARED, "as it was")
        self.finished(HELD, **{SHARED: "SECRET change"})
        self.collect()
        self.hold()
        self.assertIsInstance(self.collect(), dict)
        self.assertEqual((self.root / SHARED).read_text(), "as it was")

    @cost("tool")
    def test_an_earlier_result_of_the_same_job_in_a_commit_stops_it(self):
        self.finished(HELD)
        self.collect()
        self.git("add", "-A")
        self.git("commit", "-qm", "its first result")
        self.git("update-ref", commit_writer.LINE, "HEAD")
        pipeline.shutil.rmtree(self.spool / "results" / HELD)
        self.finished(HELD, at="2026-12-24T01:00:00+00:00")
        self.collect()
        self.hold()
        before = self.files()
        self.assertIn("earlier result of the same job", self.collect())
        self.assertEqual(self.files(), before)

    @cost("tool")
    def test_an_output_that_is_back_is_not_taken_a_second_time(self):
        self.finished(HELD, **{"made/new.txt": "SECRET output", SHARED: "SECRET change"})
        self.collect()
        self.hold()
        with mock.patch.object(held_back.shutil, "rmtree", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.collect()
        for name, text in (("made/new.txt", "SECRET output"), ("made/new.txt", "theirs"), (SHARED, "SECRET change"), (SHARED, "theirs")):
            with self.subTest(name=name, text=text):
                path = self.root / name
                old = path.read_bytes() if path.exists() else None
                path.write_text(text)
                before = self.files()
                self.assertIn("since it was put back", self.collect())
                self.assertEqual(self.files(), before)
                path.unlink() if old is None else path.write_bytes(old)
        self.assertIsInstance(self.collect(), dict)
        self.on_the_line()

    def cut_off_anywhere(self, case, landed=None, rewritten=False):
        """Cut a way out off before each of its steps, and let the next one go on: every file has to be as after a whole one. With
        LANDED somebody else lands the very files between the two, and then all of them have to be there. It says who goes on. If
        the outputs are REWRITTEN between the two, with the same bytes, they are somebody else's, and nothing may change."""
        self.write("made/there.txt", "since the job's commit")
        self.make_again()
        self.git("add", "-A")
        self.git("commit", "-qm", "the same output from somebody else")
        self.write("notes/local.txt", "somebody's edit, so this output is not applied")
        deleted = case == "its folder was deleted"
        self.finished(HELD, **{"made/new.txt": "SECRET output", SHARED: "SECRET change", "notes/local.txt": "SECRET", f"{OBSERVED}/held.json": "SECRET cost",
                               **({} if deleted else {"made/there.txt": "since the job's commit", "made/both.txt": "the same"})})
        # Git ignores the last one, so no commit of the results has it.
        self.finished(SECOND, **{"made/second.txt": "plain output", "made/both.txt": "the same", "llm-dlc/loop-summaries/out.txt": "for its reader"})
        self.collect()
        if deleted:
            pipeline.shutil.rmtree(self.root / DAY / HELD)
        start = self.root.with_name("start")
        pipeline.shutil.copytree(self.root, start, ignore=pipeline.shutil.ignore_patterns(".git"))

        def way_out(everything, cut=0):
            """Every step that changes a file counts, and the one with number CUT doesn't happen any more."""
            steps, config = [], pipeline.load_config()

            def step(name):
                steps.append(name)
                if len(steps) == cut:
                    raise KeyboardInterrupt
            remove, replace, unlink = pipeline.shutil.rmtree, pipeline.replace_file, Path.unlink

            def again(*_):
                step("make again")
                self.make_again()
                return []

            def folder(path):
                for file in sorted(path.rglob("*"), reverse=everything):    # its receipt goes early or late
                    if file.is_file():
                        step(f"remove {file.name}")
                        unlink(file)
                step("remove a folder")
                remove(path)
            with (mock.patch.object(held_back.shutil, "rmtree", folder),
                  mock.patch.object(pipeline, "replace_file", lambda path, *more: (step(f"write {path.name}"), replace(path, *more))),
                  mock.patch.object(Path, "unlink", lambda path, **more: (step(f"unlink {path.name}"), unlink(path, **more))),
                  mock.patch.object(pipeline, "regenerate", again),
                  contextlib.suppress(KeyboardInterrupt)):
                held_back.take_out(pipeline, config, everything=everything)
            return steps
        def line(commit):
            self.git("update-ref", commit_writer.LINE, commit)
            self.refresh()
        parent, files = self.git("rev-parse", "HEAD"), {name: (self.root / name).read_text() for name in [
            *self.changed(), "llm-dlc/loop-summaries/out.txt"]}
        self.git("update-ref", commit_writer.LINE, parent)
        if landed:
            index = {"GIT_INDEX_FILE": str(self.root / ".git/all")}
            self.git("read-tree", parent, **index)
            self.git("add", "-A", **index)
            all_ = self.git("commit-tree", self.git("write-tree", **index), "-p", parent, "-m", "the very same files")
        everything, whole, steps, cut = case == "all come out", None, [], 0
        if not everything:
            self.hold()
        if case == "another one stays":    # a plain collect has released its staged copy
            pipeline.shutil.rmtree(start / "verification/.state/results" / SECOND)
        while cut <= len(steps):
            for path in self.root.iterdir():
                if path.name != ".git":    # nothing here changes it
                    pipeline.shutil.rmtree(path) if path.is_dir() else path.unlink()
            pipeline.shutil.copytree(start, self.root, dirs_exist_ok=True)
            if cut and landed:
                self.git("update-ref", commit_writer.LINE, parent)
                self.git("reset", "-q", parent)
                way_out(everything, cut)
                line(all_)
                way_out(everything) if landed == "take-out" else self.keep()
                self.assertEqual((self.changed(), (self.spool / held_back.UNFINISHED).exists()), ([], False), f"cut off before: {steps[cut - 1]}")
                if landed == "take-out":
                    self.keep()
                self.assertEqual(self.writer.ref(commit_writer.LINE), all_)
                self.assertEqual((self.view()["jobs"], self.keep()), ([], ({"outcomes": []}, 0)), "both staged copies are released")
                self.assertEqual({name: (self.root / name).read_text() for name in files}, files)
            elif cut and rewritten:
                way_out(everything, cut)
                if not (self.spool / held_back.UNFINISHED).exists():
                    cut += 1
                    continue    # nothing had begun
                for name in ("made/new.txt", SHARED):
                    (self.root / name).unlink(missing_ok=True)
                    (self.root / name).write_text(files[name])
                for deleted in (False, True):    # the new one may be gone, but not the one that was there before
                    if deleted:
                        (self.root / "made/new.txt").unlink()
                        (self.root / SHARED).unlink()
                    before = self.files()
                    with self.assertRaisesRegex(ValueError, "since it was put back", msg=f"cut off before: {steps[cut - 1]}"):
                        way_out(everything)
                    self.assertEqual(self.files(), before)
            elif cut:
                way_out(everything, cut)
                way_out(everything)
                self.assertEqual(self.files(), whole, f"cut off before: {steps[cut - 1]}")
            else:
                steps, whole, held = way_out(everything), self.files(), self.spool / "results" / HELD
                self.assertGreater(len(steps), 15)
                left = [self.spool / held_back.UNFINISHED, self.root / DAY / HELD, held / held_back.MARKS[0], *([] if everything else [held / held_back.MARKS[1]])]
                self.assertEqual([path for path in left if path.exists()], [])
            cut += 1

    @cost("tool")
    def test_the_keeper_finishes_a_way_out_that_was_cut_off_though_nothing_else_is_due(self):
        self.finished(HELD, at=pipeline.iso(pipeline.now()), **{SHARED: "SECRET change"})
        self.collect()
        self.hold()
        with mock.patch.object(pipeline, "regenerate", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.collect()
        self.assertIn("SECRET", (self.root / "examples/index.json").read_text())
        self.assertEqual([self.keep()[1] for _ in range(3)], [1, 0, 0])
        self.on_the_line()

    @cost("tool")
    def test_an_index_that_somebody_deleted_is_not_brought_back(self):
        earlier = "verification/results/2026/12/23/index.json"
        self.write(earlier, "{}")
        self.git("add", earlier)
        self.git("commit", "-qm", "an earlier day")
        self.finished(HELD, **{SHARED: "SECRET change"})
        self.collect()
        self.hold()
        (self.root / earlier).unlink()
        before = self.files()
        self.assertIn("(H1)", self.collect())
        self.assertEqual(self.files(), before)

    @cost("tool")
    def test_checksums_of_an_earlier_collect_do_not_stop_the_way_out(self):
        self.finished(SECOND, **{"made/second.txt": "plain output"})
        self.keep()
        self.finished(HELD, **{"made/new.txt": "SECRET output"})
        for diff_limit in (pipeline.DIFF_MAX_BYTES, 5):    # with 5 its diff is kept as a summary
            with mock.patch.object(pipeline, "DIFF_MAX_BYTES", diff_limit):
                # Everything is written, and only the note of the checksums is missing.
                with mock.patch.object(held_back, "generated", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                    self.collect()
                self.assertEqual((self.root / DAY / HELD / "changes.stat").exists(), diff_limit == 5)
                self.hold()
                self.assertIsInstance(self.collect(), dict)
                self.on_the_line(SECOND)
                self.decide(held_results.CLEARED)
        # A whole collect, a way out that is cut off and finished later, and a second collect that is cut off: its receipt is a new one.
        self.collect()
        with mock.patch.object(pipeline, "regenerate", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.collect("--take-out")
        self.collect("--take-out")
        with (mock.patch.object(pipeline, "iso", return_value="2026-12-24T09:00:00+00:00"),
              mock.patch.object(held_back, "generated", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt)):
            self.collect()
        self.hold()
        self.assertIsInstance(self.collect(), dict)
        self.on_the_line(SECOND)

    @cost("tool")
    def test_a_job_that_matched_a_local_edit_did_not_write_it(self):
        self.write(SHARED, "already here")
        self.finished(HELD, **{SHARED: "already here"})
        self.collect()
        self.hold()
        before = self.files()
        self.assertIn("(H1)", self.collect())
        self.assertEqual(self.files(), before)
        # The local edit is still somebody else's if a person has removed the receipt by hand.
        pipeline.shutil.rmtree(self.root / DAY / HELD)
        before = self.files()
        self.assertIn("(H1)", self.collect())
        self.assertEqual(self.files(), before)

    @cost("tool")
    def test_a_failed_refresh_alone_cannot_remove_pending_results(self):
        self.finished(SECOND)
        self.collect()
        path = self.root / DAY / SECOND / "result.json"
        receipt = path.read_bytes()
        with mock.patch.object(keeper_receipts, "follow", side_effect=commit_writer.WriterError("different parent")):
            self.assertIn("different parent", self.keep()[0]["collectionError"])
        self.assertEqual(path.read_bytes(), receipt)
        self.assertFalse(any("--take-out" in args for args in self.said))

    @cost("tool")
    def test_what_somebody_deleted_by_hand_leaves_nothing_behind(self):
        now = pipeline.iso(pipeline.now())    # so recent that a passed job would still wait for others
        self.finished(HELD, at=now, **{"made/new.txt": "SECRET output", SHARED: "SECRET change"})
        self.collect()
        self.hold()
        pipeline.shutil.rmtree(self.root / DAY / HELD)
        self.assertEqual([self.keep()[1] for _ in range(3)], [1, 0, 0])
        self.on_the_line()

    @cost("tool")
    def test_a_collect_that_is_cut_off_on_the_way_is_finished_by_the_next(self):
        self.finished(HELD, **{"made/new.txt": "SECRET output", SHARED: "SECRET change"})
        self.collect()
        self.hold()
        for step in ("regenerate", "write_json", "uncommitted_indexes"):
            with mock.patch.object(pipeline, step, side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                self.collect()
        self.collect()
        self.on_the_line()

    @cost("tool")
    def test_one_that_was_half_written_comes_out_too_and_one_that_has_landed_stays(self):
        self.finished(HELD, **{"made/new.txt": "SECRET output"})
        with mock.patch.object(pipeline, "note_collected", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.collect()
        (self.root / DAY / HELD / "result.json").unlink()
        self.hold()
        self.collect()
        self.assertFalse((self.root / "made/new.txt").exists() or (self.root / DAY / HELD).exists())
        self.decide(held_results.CLEARED)
        self.assertEqual(self.keep()[0]["collected"], [HELD])
        self.finished(HELD)
        (self.spool / "results" / HELD / pipeline.COLLECTED_MARK).touch()
        self.decide(held_results.KEPT)
        before = self.files()
        self.assertEqual([row["released"] for row in self.collect("--release-staged", HELD)["released"]], [False])
        self.assertEqual(self.files(), before)

    @cost("tool")
    def test_a_plain_collect_leaves_it_out_and_says_only_the_number(self):
        self.finished(HELD, **{"made/new.txt": "SECRET output"})
        self.finished(SECOND)
        self.hold()
        said = self.pipeline(self.root, "collect").stdout
        self.assertIn("left out (H1)", said)
        self.assertFalse([word for word in TRACES if word in said])
        self.assertEqual({path.name for path in (self.spool / "results").iterdir()}, {HELD})
        self.assertFalse((self.root / DAY / HELD).exists())


class RealReceipts(unittest.TestCase):
    """The runner itself wrote the staged receipt, and the collector the one in the checkout. Only Git and the job's own work are made up,
    so a field that one of the two writes in its own way can't be forgotten here."""

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.spool, self.staged, self.folder = (self.root / name for name in ("verification/.state", f"verification/.state/results/{SECOND}", f"{DAY}/{SECOND}"))
        job = {"schema": pipeline.JOB_SCHEMA, "id": SECOND, "steps": [{"run": "true"}], "outputs": ["made"], "resources": {}}
        for name, text in {"verification/pipeline.toml": "[runner]\nafter_collect = []\n", f"verification/jobs/2026/12/24/{SECOND}.json": json.dumps(job)}.items():
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_text(text)

        def git(*args, **_):    # no commit has anything of this
            here = self.results()
            status = [*(f"?? {name}" for name in here), *(f" D {name}" for name in self.seen - here)] if "status" in args else []
            return SimpleNamespace(stdout="\0".join(status), returncode=1)

        def work(runner, job, folder, run_dir, result, entry):
            for path in (folder / "made/new.txt", run_dir / "logs/1-run.log"):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("plain")
            result["steps"].append({"index": 1, "name": "run", "status": "passed", "log": {"path": "logs/1-run.log", "lines": 1}})
        self.enterContext(mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.spool), "VERIFY_MACHINE_CONFIG": "", "ITL_ORIGINALS_OFF": "1", "ITL_EVENT_CLI": ""}))
        self.enterContext(mock.patch.object(os, "fsync"))
        self.enterContext(mock.patch.object(held_back, "jobs", return_value=set()))
        self.enterContext(mock.patch.multiple(pipeline, ROOT=self.root, git=git, repo_store=lambda: None, default_rev=lambda: "tip", show=lambda *_: None,
                                              admitted_receipts=lambda files: {}, environment=lambda *_: {}))
        self.enterContext(mock.patch.multiple(pipeline.Runner, prepare=lambda runner, job, source, folder, *_: folder.mkdir(parents=True), run_steps=work))
        config = pipeline.load_config()
        with contextlib.redirect_stdout(io.StringIO()):
            pipeline.Runner(config, "none")._execute(job, "", "0" * 40, pipeline.plan(job, config), {"cpus": 1, "assignment": None})
        self.before, self.seen = self.files(), set()    # which files jj has listed in Git's index
        self.assertIsNone(self.collect("--keep-staged"))
        self.assertEqual((self.root / "made/new.txt").read_text(), "plain")

    def files(self):
        return {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file() and self.spool not in path.parents}

    def results(self):
        return {path.relative_to(self.root).as_posix() for path in (self.root / "verification/results").rglob("*") if path.is_file()}

    def collect(self, *args):
        """Why it refuses, if it does."""
        with contextlib.redirect_stdout(io.StringIO()):
            try:
                self.assertEqual(pipeline.main(["collect", *args]), 0)
            except ValueError as error:
                return str(error)

    def comes_out(self):
        self.assertIsNone(self.collect("--take-out"))
        self.assertEqual(self.files(), self.before)
        self.assertTrue((self.staged / "result.json").is_file())

    def stays_with(self, path, data):
        """Nothing comes out while this file has other DATA, or is gone."""
        with self.subTest(path=path.relative_to(self.root), data=data):
            old = path.read_bytes() if path.exists() else None
            path.unlink() if data is None else path.write_bytes(data)
            before = self.files()
            self.assertIn("its staged copy isn't complete", self.collect("--take-out") or "it came out")
            self.assertEqual(self.files(), before)
            path.unlink() if old is None else path.write_bytes(old)

    # guards: esc-6e50a4c2c2824ec9ba7f263015cef9ae
    def test_a_collected_result_comes_out_of_the_checkout_again(self):
        self.comes_out()

    def test_it_stays_if_its_two_receipts_differ_in_another_field(self):
        path = self.folder / "result.json"
        receipt = json.loads(path.read_bytes())
        self.stays_with(path, pipeline.json_bytes({**receipt, "collected": {**receipt["collected"], "applied": []}}))    # its saved checksum tells
        (self.spool / "last-collect.json").unlink()    # a collect that was cut off has saved none, so the fields alone have to tell
        self.assertIsNone(receipt["title"], "the made-up job has none, and an empty field that is gone is a difference too")
        for other in ({**receipt, "summary": "edited"}, {**receipt, "note": "only here"}, {key: value for key, value in receipt.items() if key != "title"}):
            self.stays_with(path, pipeline.json_bytes(other))
        no_difference = set()
        for name in receipt:    # the same question without the way there, which would take too long for each
            path.write_text(json.dumps({**receipt, name: "edited"}))
            if held_back._complete(pipeline, self.staged, self.folder, SECOND, {}):
                no_difference.add(name)
        self.assertEqual(no_difference, {"$schema", "attention", "changesDiff"})
        path.write_text(json.dumps(receipt))
        self.comes_out()

    def test_it_stays_if_the_digest_is_of_another_staged_receipt(self):
        path = self.staged / "result.json"
        self.stays_with(path, path.read_bytes() + b"\n")    # every field is the same
        self.comes_out()

    def test_it_stays_if_a_file_is_missing_in_the_staged_copy(self):
        for name in ("logs/1-run.log", "outputs/made/new.txt", "changes.diff", "result.json"):
            self.stays_with(self.staged / name, None)
        self.stays_with(self.folder / "note.md", b"only here")
        self.comes_out()

    def goes_on(self, chosen):
        """A collect for the job CHOSEN goes on after it has taken out a held result, though Git still lists the files. Once the hold is
        cleared, the next one writes them again."""
        self.seen = self.results()
        with mock.patch.object(held_back, "jobs", return_value={SECOND}):
            self.assertIsNone(self.collect("--keep-staged", "--keeper", chosen))
        self.assertEqual(self.files(), self.before)
        self.assertIsNone(self.collect("--keep-staged", "--keeper", SECOND))
        self.assertEqual(self.results(), self.seen)

    # guards: esc-579593cf8e7348df8099282fbe35e5c5
    def test_a_collect_goes_on_after_its_own_removal(self):
        self.goes_on(SECOND)    # the keeper still chooses a held result while it lies in the checkout

    # guards: esc-579593cf8e7348df8099282fbe35e5c5
    def test_a_collect_for_another_job_goes_on_after_its_own_removal(self):
        self.goes_on(THIRD)

    # guards: esc-579593cf8e7348df8099282fbe35e5c5
    def test_a_removal_that_was_cut_off_is_finished_though_git_still_lists_the_files(self):
        self.seen = self.results()
        with mock.patch.object(held_back.shutil, "rmtree", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.collect("--take-out")
        self.assertLess(self.results(), self.seen, "the indexes are gone, and the receipt isn't")
        self.comes_out()


@cost("tool")
class WhatNoCommitHas(unittest.TestCase):
    """What the pipeline takes for uncommitted results, asked of the real Git."""

    @cost("tool")
    def test_a_new_file_that_is_gone_is_none_and_every_index_that_somebody_left_is_one(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        committed, new, receipt = (root / "verification/results/2026/12" / name for name in ("23/index.json", "24/index.json", f"24/{SECOND}/result.json"))
        self.enterContext(mock.patch.object(pipeline, "ROOT", root))

        def git(*args):
            return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout

        def write(path, text):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)

        def refused(why="an uncommitted result index needs inspection"):
            with self.assertRaisesRegex(ValueError, why):
                pipeline.keeper_scope(root, set())
        write(committed, "as it was")
        git("init", "-q")
        git("add", "-A")
        git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "start")
        write(new, "new")
        write(receipt, "{}")
        git("add", "--intent-to-add", "-A")    # as jj lists them
        self.assertEqual(set(pipeline.uncommitted_results()), {path.relative_to(root).as_posix() for path in (new, receipt)})
        refused("unrelated uncommitted receipt")
        new.unlink()
        receipt.unlink()
        self.assertIn(" D verification/results/2026/12/24/index.json", git("status", "--porcelain").splitlines())
        self.assertEqual(pipeline.uncommitted_results(), [])
        pipeline.keeper_scope(root, set())
        committed.write_text("edited")
        refused()
        committed.unlink()
        refused()
        committed.write_text("as it was")
        for left in (new, root / "verification/results/2026/12/25/index.json"):    # listed as a new file, and not listed yet
            write(left, "somebody left it")
            refused()
            left.unlink()
        pipeline.keeper_scope(root, set())
        write(left, "somebody staged it")
        git("add", "-A")
        left.unlink()
        refused()    # Git's index still has its contents


@cost("tool")
class LineMovedOn(Checkout):
    """Somebody else lands while the keeper's commit is made. The writer calls it stale, and nothing of it has landed."""

    @cost("tool")
    def test_a_lost_answer_is_still_uncertain_when_someone_else_lands(self):
        self.finished(SECOND)

        def lost(command, **kwargs):
            self.somebody_lands()
            return subprocess.CompletedProcess(command, 1, "", "no reply")

        with mock.patch.object(keeper_receipts.subprocess, "run", side_effect=lost) as ask:
            self.assertEqual(self.keep()[0]["outcomes"][0]["state"], "uncertain")
            self.assertEqual(ask.call_count, 1)
        report, commands = self.keep()
        self.assertEqual((report["outcomes"][0]["state"], commands), ("uncertain", 0))
        # Then somebody commits the same files by hand. There is nothing left to ask for.
        self.somebody_lands(*self.changed())
        self.keep()
        self.assertEqual((self.keep(), keeper_receipts.read(self.root)["pending"]), (({"outcomes": []}, 0), {}))
        self.on_the_line(SECOND)

    @cost("tool")
    def test_the_same_results_are_asked_for_again_at_once(self):
        for job, when, first in ((SECOND, "asked", "stale"), (THIRD, "early", "turned away")):
            self.finished(job)
            self.then[when], self.asked = self.somebody_lands, []
            self.assertEqual(self.keep()[0]["collected"], [job])
            self.assertEqual(self.asked, [first, "accepted"])
        self.on_the_line(SECOND, THIRD)

    @cost("tool")
    def test_what_stays_stale_goes_on_at_the_next_look_and_a_written_resolution_is_not_written_twice(self):
        self.asks = True
        self.finished(SECOND)
        for action in ("resolve", "collect"):
            self.asked = []
            with mock.patch.dict(self.then), mock.patch.object(self.writer, "request", side_effect=self.writer.request) as request:
                request.side_effect = lambda *args, real=type(self.writer).request, **more: (
                    real(self.writer, *args, **more), args[0].startswith("keeper/") and self.somebody_lands())[0]
                report = self.keep(action)[0]
            self.assertEqual((self.asked, report["outcomes"][0]["state"]), (["stale"] * 3, "uncertain"), "there is a limit")
            self.asked = []
            report, commands = self.keep(action)
            self.assertEqual((self.asked, report["outcomes"][0]["state"]), (["accepted"], "confirmed"))
            self.assertEqual(queue_keeping.keeper_issues(self.root), [])
        self.assertEqual([args[0] for args in self.said].count("resolve"), 1)
        files = self.on_the_line(SECOND)
        self.assertTrue(set(RESOLUTION) <= set(files))
        self.assertIn(f"{KEY[:12]} for asks", self.git("log", "--format=%B", self.writer.ref(commit_writer.LINE)))


    @cost("tool")
    def test_a_file_that_the_line_changed_is_made_again_on_the_new_tip(self):
        self.finished(SECOND, **{"made/second.txt": "plain output", SHARED: "plain change"})
        theirs = json.dumps({"shared.txt": "theirs", "theirs.txt": "1"})
        self.then["asked"] = lambda: self.somebody_lands(**{SHARED: "theirs", "made/theirs.txt": "1", "examples/index.json": theirs})
        self.assertEqual(self.keep()[0]["collected"], [SECOND])
        self.assertEqual(self.asked, ["stale", "accepted"])
        files = self.on_the_line(SECOND)
        self.assertEqual(files[SHARED], "theirs", "nothing of the other commit is undone")
        self.assertEqual(json.loads(files[f"{DAY}/{SECOND}/result.json"])["collected"]["conflicts"], [SHARED])
        self.assertEqual(json.loads(files["examples/index.json"]), {"second.txt": "plain output", "shared.txt": "theirs", "theirs.txt": "1"})
        self.assertEqual(self.keep(), ({"outcomes": []}, 0))

    @cost("tool")
    def test_files_that_another_commit_has_brought_are_settled_and_changed_ones_stop(self):
        self.asks = True
        self.finished(SECOND)
        for action in ("resolve", "collect"):
            self.then["asked"] = lambda: self.somebody_lands(*self.changed())
            self.keep(action)
            self.keep(action)
            self.assertEqual((self.keep(action), keeper_receipts.read(self.root)["pending"]), (({"outcomes": []}, 0), {}))
        self.on_the_line(SECOND)

    @cost("tool")
    def test_a_written_resolution_that_somebody_changed_is_not_asked_for_again(self):
        self.asks = True

        def changed():
            self.somebody_lands()
            self.write(RESOLUTION[0], "edited")
        self.then["asked"] = changed
        for _ in range(3):
            self.assertEqual(self.keep("resolve")[0]["outcomes"][0]["state"], "uncertain")
        self.assertEqual(self.asked, ["stale"])


class WhatTheHookWrites(unittest.TestCase):
    def test_every_file_of_the_real_examples_hook_belongs_to_a_collection(self):
        with (mock.patch.object(sys, "path", [str(pipeline.CODE / "examples/tools"), *sys.path]),
              tempfile.TemporaryDirectory() as folder):
            import example_build as build
            examples = Path(folder)
            (examples / "tags.json").write_bytes((build.EXAMPLES / "tags.json").read_bytes())
            (examples / "README.md").write_text("".join(f"<!-- {name}:{end} -->\n" for name in ("examples", "tags") for end in ("begin", "end")))
            for file in examples.iterdir():
                os.utime(file, (0, 0))
            with mock.patch.object(build, "EXAMPLES", examples):
                build.render_index([])
            self.assertEqual({f"examples/{file.name}" for file in examples.iterdir() if file.stat().st_mtime},
                             set(pipeline.hook_outputs(["python3 examples/tools/build.py --index-only"])))


class WhatACaseStops(Checkout):
    @cost("tool")
    def test_a_job_is_kept_back_for_what_it_changes_in_a_held_case_but_not_for_what_it_measured_there(self):
        case = "verification/projects/acme/tool/7/before-after"
        self.write(f"{case}/plan.json", "{}")
        self.finished(HELD, **{f"{case}/review.json": "{}"})
        self.finished(SECOND, **{f"{case}/runs/{SECOND}/observations.json": "{}"})
        self.finished(THIRD, status="failed", **{f"{case}/review.json": "{}"})
        ids = {HELD, SECOND, THIRD}
        self.assertEqual(held_back.jobs(self.root, self.spool, ids), set())
        self.hold(case)
        self.assertEqual(held_back.jobs(self.root, self.spool, ids), {HELD})
        original = self.view()
        view = held_back.mark(self.root, original)
        self.assertFalse(any("heldBack" in row for row in original["jobs"]))
        self.assertEqual([row["id"] for row in view["jobs"] if queue_keeping._local_finish(row)], [SECOND, THIRD])
        self.assertEqual(queue_keeping.left(view), 2)
        # The dark run knows how it ended, so it neither starts nor collects it.
        look = queue_keeping._look(view, True, {})
        self.assertEqual(([*look["finished"]], look["away"], look["resting"], dark_jobs.nearby(look)[HELD]), ([SECOND, THIRD], {}, {HELD: "passed"}, "passed"))

    @cost("tool")
    def test_no_run_waits_for_a_result_that_a_person_keeps(self):
        self.finished(HELD)
        view = self.view()
        for row in view["jobs"]:
            row["attempts"] = [{"finishedAt": "2026-12-24T00:00:00+00:00"}]
        self.assertEqual(machine_budget.jobs_of(view["jobs"], 0)["outstanding"], [HELD])
        self.hold()
        said = machine_budget.jobs_of(view["jobs"], 0, resting=held_back.resting(self.root, view))
        self.assertEqual((said["outstanding"], said["returnedSince"]), ([], [HELD]))

    @cost("tool")
    def test_a_file_in_a_jobs_folder_holds_the_whole_folder_and_a_staged_job_is_held_under_its_later_name_only(self):
        self.finished(HELD)
        for name in (f"verification/results/{HELD}", f"verification/results/2026/12/23/{HELD}", f"{DAY}/{THIRD}"):
            with self.assertRaisesRegex(held_results.Problem, "job's own folder"):
                self.hold(name)
        self.write(f"{DAY}/{SECOND}/logs/1.log", "")
        self.hold(f"{DAY}/{SECOND}/logs/1.log")
        self.assertEqual(held_results.waiting(self.root)[0]["case"], f"{DAY}/{SECOND}")


if __name__ == "__main__":
    unittest.main()
