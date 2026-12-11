#!/usr/bin/env python3
"""Tests for landing.py: a workspace's commits brought to the default line, an idle workspace moved onto the line,
and a merge tried without being made. Run: python3 llm-dlc/tools/test_landing.py
Everything is made up: a jj repository in a temporary directory with a workspace beside it, and a stand-in for
sync.py whose one generated file, llm-dlc/index.json, lists the session files as the trace files list sessions."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

import landing
import run_common

TOOLS = Path(__file__).resolve().parent
sys.path.append(str(TOOLS.parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

# sync.py's stand-in: llm-dlc/index.json (one of the files it generates) lists the session files, as the trace files
# list sessions; `commit` commits.
FAKE_SYNC = textwrap.dedent('''\
    import os, subprocess, sys
    from pathlib import Path
    if len(sys.argv) >= 4 and sys.argv[1:4] == ["check", "--trace-inputs", "--json"]:
        open(os.environ["STATUSES"] + "/adopted", "a").write(os.getcwd() + "\\n")
        if os.environ.get("STANDIN_ADOPTION") == "crash":
            sys.exit("Traceback: the made-up adoption fell over")
        at = sys.argv[5] if len(sys.argv) >= 6 and sys.argv[4] == "--at" else "@-"
        missing = os.environ.get("STANDIN_ADOPTION") == "missing"
        if os.environ.get("STANDIN_ADOPTION") == "preexisting":
            print('{"counts": {"sessions": 1}, "warnings": [], "problems": ["s: log pre-existing missing"]}')
            sys.exit(1)
        if os.environ.get("STANDIN_ADOPTION") == "new-on-merge":
            probs = '["s: log pre-existing missing"]' if at != "@-" else '["s: log pre-existing missing", "s2: log introduced by merge"]'
            print('{"counts": {"sessions": 1}, "warnings": [], "problems": %s}' % probs)
            sys.exit(1)
        print('{"counts": {"sessions": 1}, "warnings": [], "problems": %s}'
              % ('["s: log %s has no verified copy"]' % ("cd" * 32) if missing else "[]"))
        sys.exit(1 if missing else 0)
    if sys.argv[1] == "decisions":  # asked of a workspace's line before it is landed
        open(os.environ["STATUSES"] + "/decisions-asked", "a").write(" ".join(sys.argv[2:]) + "\\n")
        if os.environ.get("STANDIN_DECISIONS"):
            print(os.environ["STANDIN_DECISIONS"])
            sys.exit(1)
        sys.exit(0)
    if sys.argv[1] == "regenerate" and os.environ.get("STANDIN_REGENERATE") == "fails":
        sys.exit("the made-up regeneration fell over before it wrote anything")
    Path("llm-dlc/index.json").write_text("".join(sorted(p.name + "\\n" for p in Path("sessions").glob("*"))))
    if os.environ.get("STANDIN_LATE") == "1":  # another session writes into the working copy meanwhile
        Path("verification").mkdir(exist_ok=True)
        Path("verification/late.txt").write_text("a result collected during the merge\\n")
    if sys.argv[1] == "commit":
        args = sys.argv[2:]
        paths = args[1:args.index("-m")] if args[0] == "--only" else []
        message = "\\n\\n".join(args[i + 1] for i, a in enumerate(args) if a == "-m")  # each -m a paragraph, as sync.py takes them
        if os.environ.get("STANDIN_COMMIT") == "reports" and not paths:  # the commit stands, and the check after it failed
            subprocess.run(["jj", "commit", "-m", message])
            sys.exit("the made-up check found an error")
        if os.environ.get("STANDIN_COMMIT") == "reports-preexisting" and not paths:
            subprocess.run(["jj", "commit", "-m", message])
            print("ERROR s: log pre-existing missing")
            sys.exit(1)
        if os.environ.get("STANDIN_COMMIT") == "reports-new" and not paths:
            subprocess.run(["jj", "commit", "-m", message])
            print("ERROR s: log pre-existing missing")
            print("ERROR s2: log introduced by merge")
            sys.exit(1)
        sys.exit(subprocess.run(["jj", "commit", "-m", message, *paths]).returncode)
''')
MESSAGE = ("Merge the run made-up into the line", "Its agent worked in a workspace of its own while this line moved on.")


class Fixture(unittest.TestCase):
    """A made-up checkout: a jj repository with sync.py's stand-in, and the directory of a run named made-up."""
    FILES: dict[str, str] = {}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name).resolve()
        self.root = base / "root"
        self.statuses = base / "statuses"
        self.statuses.mkdir()
        (base / "jj-config.toml").write_text("")
        env = {"JJ_USER": "Made Up", "JJ_EMAIL": "made-up@example.com", "JJ_CONFIG": str(base / "jj-config.toml"),
               "STATUSES": str(self.statuses), "XDG_STATE_HOME": str(base / "state")}
        self.env = mock.patch.dict(os.environ, env)
        self.env.start()
        for key in ("STANDIN_DECISIONS", "STANDIN_LATE", "STANDIN_ADOPTION", "STANDIN_REGENERATE", "STANDIN_COMMIT"):
            os.environ.pop(key, None)
        files = {".gitignore": "llm-dlc/loop-summaries/\n", "llm-dlc/tools/sync.py": FAKE_SYNC, "sessions/base": "",
                 "llm-dlc/index.json": "base\n", "lib.txt": "one\n", **self.FILES}
        for path, text in files.items():
            (self.root / path).parent.mkdir(parents=True, exist_ok=True)
            (self.root / path).write_text(text)
        self.jj(self.root, "git", "init", "--colocate")
        self.jj(self.root, "commit", "-m", "base: a made-up checkout")
        self.run = run_common.Run(self.root, self.root / "llm-dlc" / "loop-summaries" / "single-made-up")
        self.run.name = "made-up"

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def jj(self, where: Path, *args: str) -> str:
        r = subprocess.run(["jj", *args], cwd=where, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def write(self, path: str, text: str, where: Path | None = None, message: str | None = None) -> None:
        where = where or self.root
        (where / path).parent.mkdir(parents=True, exist_ok=True)
        (where / path).write_text(text)
        if message:
            self.jj(where, "commit", "-m", message)

    def workspace(self, name: str = "ws") -> Path:
        folder = self.root.parent / f"root-{name}"
        self.jj(self.root, "workspace", "add", "--name", name, "-r", "@-", str(folder))
        return folder

    def work(self, name: str = "ws") -> Path:
        """A workspace with one commit of work in it, as a run's agent leaves one: a file of its own, its session's
        file, and the generated index that names the session."""
        folder = self.workspace(name)
        self.write("lib-work.txt", "shared\n", folder)
        self.write("sessions/work", "", folder)
        self.write("llm-dlc/index.json", "base\nwork\n", folder, "the run's work: a shared piece")
        return folder

    def head(self, template: str = "commit_id") -> str:
        return self.jj(self.root, "log", "--no-graph", "-r", "@-", "-T", template)


@cost("tool")
class Landing(Fixture):
    @cost("tool")
    def test_a_queue_read_during_a_merge_uses_one_committed_parent_for_every_kind_of_evidence(self):
        import brief_queue
        root, base = self.root, self.head()
        review = "verification/projects/made/up/7/edition/review.json"
        pull = "https://github.com/made/up/pull/7"
        self.write(review, '{"side":"first"}')
        (root / "asset.zip").write_bytes(bytes([255, 0, 1]))
        self.jj(root, "commit", "-m", "first parent evidence")
        first = self.head()
        self.jj(root, "new", base)
        self.write(review, '{"side":"second"}')
        self.write("other", "second", message="second parent evidence")
        second = self.head()
        self.jj(root, "new", first, second)
        self.assertEqual(landing.commit_id(root, "@-"), first)
        with self.assertRaisesRegex(landing.Problem, "names 2 commits"):
            landing.commit_id(root, f"{first} | {second}")
        self.assertEqual(brief_queue.Landed(root).json(review), {"side": "first"})
        self.assertEqual(brief_queue.landed_reviews(root, pull), [review])
        self.assertEqual(brief_queue.landed_bytes(root, "asset.zip"), bytes([255, 0, 1]))
        self.assertTrue(brief_queue.landed_is_file(root, "asset.zip"))
        self.assertFalse(brief_queue.landed_is_file(root, "other"))
        self.assertFalse(brief_queue.landed_holds(root, second))

    @cost("tool")
    def test_a_conflicted_producer_cannot_move_the_line_or_deny_an_independent_landing(self):
        bad = self.workspace("bad")
        common = self.jj(bad,"log","--no-graph","-r","@-","-T","commit_id").strip()
        self.write("verification/fixture-output.json","left",bad,"first input")
        left = self.jj(bad,"log","--no-graph","-r","@-","-T","commit_id").strip()
        self.jj(bad,"new",common)
        self.write("verification/fixture-output.json","right",bad,"second input")
        right = self.jj(bad,"log","--no-graph","-r","@-","-T","commit_id").strip()
        self.jj(bad,"new",left,right)
        self.jj(bad,"commit","-m","A producer with both conflicting inputs")
        with self.assertRaisesRegex(run_common.Problem,"unresolved conflict.*fixture-output.json"):
            landing.land(self.run,"bad",MESSAGE)
        self.assertEqual(self.jj(self.root,"log","-r","@-","--no-graph","-T","commit_id").strip(),common)
        self.work("good")
        self.assertIn("moved forward",landing.land(self.run,"good",MESSAGE)["landed"])

    @cost("tool")
    def test_its_commits_move_the_line_forward_when_the_line_has_not_moved(self):
        folder = self.work()
        (self.root / "theirs.txt").write_text("another session's, uncommitted\n")
        out = landing.land(self.run, "ws", MESSAGE)
        self.assertIn("moved forward", out["landed"])
        self.assertNotIn("scriptInventory", out)  # this made-up checkout has no jobs/script_inventory.py: nothing to render
        self.assertIn("the run's work: a shared piece", out["commit"])
        self.assertEqual((self.root / "lib-work.txt").read_text(), "shared\n")
        self.assertIn("the run's work: a shared piece", self.head("description"))
        self.assertIn("theirs.txt", self.jj(self.root, "diff", "-r", "@", "--name-only"))  # still uncommitted, on top
        self.assertEqual((self.statuses / "adopted").read_text(), f"{self.root}\n")  # the line took the logs it now names
        self.assertIn("nothing to land", landing.land(self.run, "ws", MESSAGE)["landed"])
        self.assertTrue(landing.merged_in(self.root, "ws"))
        self.assertTrue(folder.is_dir())  # the workspace is left as it was

    @cost("tool")
    def test_a_line_that_moved_takes_them_by_a_merge_with_the_generated_files_regenerated(self):
        self.work()
        self.write("sessions/collector", "")
        self.write("llm-dlc/index.json", "base\ncollector\n", message="the line moves: a result is collected")
        out = landing.land(self.run, "ws", MESSAGE)
        self.assertIn("merged", out["landed"])
        self.assertEqual((self.root / "llm-dlc/index.json").read_text(), "base\ncollector\nwork\n")
        self.assertIn(MESSAGE[0], self.head("description"))
        self.assertEqual(self.jj(self.root, "diff", "-r", "@", "--name-only"), "")

    @cost("tool")
    def test_a_landing_returns_the_trace_input_check_and_reports_a_failed_check(self):
        self.work()
        out = landing.land(self.run, "ws", MESSAGE)
        self.assertEqual((out["logs"]["complete"], out["logs"]["counts"]["sessions"], out["logs"]["problems"]), (True, 1, []))
        # A log nothing holds does not undo the landing: the result names it, in full, for whoever reads the landing.
        with mock.patch.dict(os.environ, {"STANDIN_ADOPTION": "missing"}):
            out = landing.land(self.run, "ws", MESSAGE)
        self.assertIn("nothing to land", out["landed"])
        self.assertEqual((out["logs"]["complete"], out["logs"]["problems"]), (False, [f"s: log {'cd' * 32} has no verified copy"]))
        # The command itself failing was dropped until 2026-12-02; it is said, and landing again asks again.
        with mock.patch.dict(os.environ, {"STANDIN_ADOPTION": "crash"}):
            with self.assertRaises(run_common.Problem) as raised:
                landing.land(self.run, "ws", MESSAGE)
        self.assertIn("the integrated trace check failed", str(raised.exception))
        self.assertIn("the made-up adoption fell over", str(raised.exception))
        self.assertTrue(landing.land(self.run, "ws", MESSAGE)["logs"]["complete"])

    @cost("tool")
    def test_a_merge_whose_generated_files_cannot_be_regenerated_is_taken_back(self):
        self.work()
        self.write("lib.txt", "two\n", message="the line moves, in a file the workspace did not touch")
        before = self.head()
        with mock.patch.dict(os.environ, {"STANDIN_REGENERATE": "fails"}):  # no conflict is left to say so for it
            with self.assertRaises(run_common.Problem) as raised:
                landing.land(self.run, "ws", MESSAGE)
        self.assertIn("could not be regenerated", str(raised.exception))
        self.assertIn("the made-up regeneration fell over", str(raised.exception))
        self.assertEqual(self.head(), before)  # the line is where it was, and no merge is left behind
        self.assertEqual(self.jj(self.root, "diff", "-r", "@", "--name-only"), "")
        self.assertIn("merged", landing.land(self.run, "ws", MESSAGE)["landed"])  # with the tool working, it lands

    @cost("tool")
    def test_a_merge_made_without_words_of_its_own_names_the_workspace(self):
        self.work()
        self.write("lib.txt", "two\n", message="the line moves")
        self.assertIn("merged", landing.land(self.run, "ws")["landed"])
        self.assertIn("Merge the workspace ws into the line", self.head("description"))

    @cost("tool")
    def test_a_line_that_changes_what_only_a_person_decides_is_not_landed(self):
        self.work()
        with mock.patch.dict(os.environ, {"STANDIN_DECISIONS": "allowlist.json: abcd1234 (public-ip) is a decision in the file that no person took"}):
            with self.assertRaises(run_common.Problem) as refused:
                landing.land(self.run, "ws", MESSAGE)
        self.assertIn("is not landed: it changes what only a person decides", str(refused.exception))
        self.assertIn("abcd1234 (public-ip)", str(refused.exception))
        self.assertFalse((self.root / "lib-work.txt").exists())  # the line is where it was
        asked = (self.statuses / "decisions-asked").read_text().split()
        self.assertEqual((asked[0], asked[1]), ("--at", "ws@-"))  # the workspace's last commit, before any merge
        landing.land(self.run, "ws", MESSAGE)  # settled by a person: it lands
        self.assertTrue((self.root / "lib-work.txt").exists())

    @cost("tool")
    def test_a_file_written_after_the_landings_look_at_a_clean_working_copy_stays_on_disk(self):
        """The merge used to be a new change when the working copy was clean at the landing's look. A file another
        session wrote a moment later was then snapshotted into the change left behind, and left the disk with it."""
        self.work()
        self.write("lib.txt", "two\n", message="the line moves")
        real, written = landing.jj, []

        def jj(root, *args, **kw):
            done = real(root, *args, **kw)
            if args[:3] == ("diff", "-r", "@") and not written:   # the look is over: now another session writes
                (self.root / "advisor-note.md").write_text("written after the look\n")
                written.append(True)
            return done
        with mock.patch.object(landing, "jj", jj):
            out = landing.land(self.run, "ws", MESSAGE)
        self.assertEqual(out["leftUncommitted"], ["advisor-note.md"])
        self.assertEqual((self.root / "advisor-note.md").read_text(), "written after the look\n")
        self.assertEqual(self.jj(self.root, "diff", "-r", "@", "--name-only").split(), ["advisor-note.md"])
        self.assertEqual(self.jj(self.root, "log", "--no-graph", "-r", "heads(all()) ~ @ ~ ws@", "-T", 'change_id ++ "\n"').split(), [],
                         "no change is left beside the line")
        self.assertEqual(len(self.jj(self.root, "log", "--no-graph", "-r", "parents(@-)", "-T", 'commit_id ++ "\n"').split()), 2)

    @cost("tool")
    def test_a_working_copy_that_is_a_merge_in_progress_is_named_and_nothing_lands_on_it(self):
        self.work()
        self.write("lib.txt", "two\n", message="the line moves")
        ours = self.head()
        theirs = self.jj(self.root, "log", "--no-graph", "-r", "ws@-", "-T", "commit_id").strip()
        self.jj(self.root, "new", ours, theirs)   # a landing whose commit was never made, or another session's merge
        import brief_queue
        self.assertIn("merge in progress", brief_queue.conflict_refusal(self.root, "next")["refused"])
        with self.assertRaisesRegex(landing.Problem, "the default working copy is a merge in progress"):
            landing.land(self.run, "ws", MESSAGE)
        self.assertEqual(len(self.jj(self.root, "log", "--no-graph", "-r", "parents(@)", "-T", 'commit_id ++ "\n"').split()), 2, "left as it was")

    @cost("tool")
    def test_landing_commits_only_its_runs_appended_watcher_decisions(self):
        import io
        import json
        import decisions
        import test_decisions
        self.work()
        folder = self.root / "llm-dlc/decisions"
        name = "single-" + self.run.name
        with mock.patch("sys.stdout", io.StringIO()):
            code = decisions.main(["record", name], root=folder, stdin=io.StringIO(json.dumps(test_decisions.decided())))
        self.assertEqual(code, 0)
        self.write("another-author.md", "keep this draft")
        landing.land(self.run, "ws", MESSAGE)
        self.assertEqual(self.jj(self.root, "diff", "--name-only").split(), ["another-author.md"])
        self.assertTrue(self.jj(self.root, "file", "show", "-r", "@-", f"llm-dlc/decisions/{name}.jsonl").strip())
        record = folder / (name + ".jsonl")
        record.write_text(record.read_text().replace("Runtime adapts", "Changed after landing"))
        with self.assertRaisesRegex(landing.Problem, "previously recorded decisions"):
            landing.commit_pending_decisions(self.run)

    @cost("tool")
    def test_what_another_session_wrote_during_the_merge_stays_uncommitted(self):
        self.work()
        self.write("lib.txt", "two\n", message="the line moves")
        with mock.patch.dict(os.environ, {"STANDIN_LATE": "1"}):
            out = landing.land(self.run, "ws", MESSAGE)
        self.assertEqual(out["leftUncommitted"], ["verification/late.txt"])
        self.assertNotIn("verification/late.txt", self.jj(self.root, "diff", "-r", "@-", "--name-only"))
        self.assertEqual(self.jj(self.root, "diff", "-r", "@", "--name-only").split(), ["verification/late.txt"])
        self.assertTrue((self.root / "verification/late.txt").exists())

    @cost("tool")
    def test_a_merge_that_conflicts_in_real_work_is_taken_back(self):
        self.work()
        self.write("lib-work.txt", "the line's own\n", message="the line adds the same file")
        before = self.head()
        with self.assertRaises(run_common.Problem) as refused:
            landing.land(self.run, "ws", MESSAGE)
        self.assertIn("conflicts in lib-work.txt: taken back", str(refused.exception))
        self.assertEqual(self.head(), before)
        self.assertEqual((self.root / "lib-work.txt").read_text(), "the line's own\n")
        self.assertEqual(self.jj(self.root, "log", "--no-graph", "-r", "heads(all()) & conflicts()", "-T", "commit_id"), "")

    @cost("tool")
    def uncommitted(self) -> list[str]:
        return self.jj(self.root, "diff", "-r", "@", "--name-only").split()

    def in_a_commit(self, path: str) -> str:
        """The commits, the working copy apart, that hold a change to PATH."""
        return self.jj(self.root, "log", "--no-graph", "-r", f'files("{path}") ~ @', "-T", 'description.first_line() ++ "\n"')

    @cost("tool")
    def test_a_merge_does_not_wait_for_another_sessions_uncommitted_files_and_leaves_them_as_they_were(self):
        """Until 2026-12-04 this landing was refused ("wait for their session's commit, and land again"), and in a
        wave, where almost every landing is a merge, an advisor's open note held every one of them up."""
        self.work()
        self.write("lib.txt", "two\n", message="the line moves")
        self.write("theirs.txt", "another session's, uncommitted\n")
        self.write("lib.txt", "two\nand a line its session has not committed\n")  # a file the line has, changed
        times = {p: (self.root / p).stat().st_mtime_ns for p in ("theirs.txt", "lib.txt")}
        out = landing.land(self.run, "ws", MESSAGE)
        self.assertIn("merged", out["landed"])
        self.assertEqual(sorted(out["leftUncommitted"]), ["lib.txt", "theirs.txt"])
        self.assertEqual(sorted(self.uncommitted()), ["lib.txt", "theirs.txt"], "still uncommitted, and nothing else is")
        self.assertEqual(((self.root / "theirs.txt").read_text(), (self.root / "lib.txt").read_text()),
                         ("another session's, uncommitted\n", "two\nand a line its session has not committed\n"))
        self.assertEqual(times, {p: (self.root / p).stat().st_mtime_ns for p in times}, "no file of theirs was written")
        self.assertEqual(self.in_a_commit("theirs.txt"), "", "and it is in no commit")
        self.assertEqual(self.jj(self.root, "file", "show", "-r", "@-", "lib.txt"), "two\n", "the merge holds the line's own")
        self.assertIn(MESSAGE[0], self.head("description"))
        self.assertTrue((self.root / "lib-work.txt").exists())

    @cost("tool")
    def test_a_merge_whose_commit_reports_a_problem_still_returns_another_sessions_files(self):
        self.work()
        self.write("lib.txt", "two\n", message="the line moves")
        self.write("theirs.txt", "another session's, uncommitted\n")
        with mock.patch.dict(os.environ, {"STANDIN_COMMIT": "reports"}):  # sync.py's check failed: its commit stands
            with self.assertRaises(run_common.Problem) as raised:
                landing.land(self.run, "ws", MESSAGE)
        self.assertRegex(str(raised.exception), r"(?s)the merge is made but its commit reported: .*the made-up check found an error")
        self.assertIn(MESSAGE[0], self.head("description"))
        self.assertEqual((self.uncommitted(), self.in_a_commit("theirs.txt")), (["theirs.txt"], ""))

    @cost("tool")
    def test_a_preexisting_trace_error_on_ours_does_not_fail_an_unrelated_merge_landing(self):
        self.work()
        self.write("lib.txt", "two\n", message="the line moves")
        with mock.patch.dict(os.environ, {"STANDIN_COMMIT": "reports-preexisting", "STANDIN_ADOPTION": "preexisting"}):
            out = landing.land(self.run, "ws", MESSAGE)
        self.assertIn("merged", out["landed"])
        self.assertEqual(out["preExistingCheckErrors"], ["s: log pre-existing missing"])

    @cost("tool")
    def test_a_new_trace_error_introduced_by_the_merge_still_fails_the_landing(self):
        self.work()
        self.write("lib.txt", "two\n", message="the line moves")
        with mock.patch.dict(os.environ, {"STANDIN_COMMIT": "reports-new", "STANDIN_ADOPTION": "new-on-merge"}):
            with self.assertRaises(run_common.Problem) as raised:
                landing.land(self.run, "ws", MESSAGE)
        self.assertIn("log introduced by merge", str(raised.exception))

    @cost("tool")
    def test_a_merge_taken_back_leaves_on_disk_what_another_session_had_and_what_it_wrote_meanwhile(self):
        """Until 2026-12-04 the take-back abandoned the merge, and a file written into the working copy while the
        merge was in progress left the disk with it."""
        self.work()
        self.write("lib-work.txt", "the line's own\n", message="the line adds the same file")
        self.write("theirs.txt", "another session's, uncommitted\n")
        before = self.head()
        with mock.patch.dict(os.environ, {"STANDIN_LATE": "1"}):  # and another writes a result during the merge
            with self.assertRaises(run_common.Problem) as refused:
                landing.land(self.run, "ws", MESSAGE)
        self.assertIn("conflicts in lib-work.txt: taken back", str(refused.exception))
        self.assertEqual(self.head(), before)
        self.assertEqual(sorted(self.uncommitted()), ["theirs.txt", "verification/late.txt"])
        self.assertEqual(((self.root / "theirs.txt").read_text(), (self.root / "verification/late.txt").read_text()),
                         ("another session's, uncommitted\n", "a result collected during the merge\n"))
        self.assertEqual(((self.root / "lib-work.txt").read_text(), (self.root / "llm-dlc/index.json").read_text()),
                         ("the line's own\n", "base\n"), "what the merge itself wrote is as the line has it")
        self.assertEqual(self.jj(self.root, "log", "--no-graph", "-r", "heads(all()) & conflicts()", "-T", "commit_id"), "")

    @cost("tool")
    def test_another_sessions_file_that_meets_the_incoming_line_is_a_conflict_taken_back_with_the_file_as_it_was(self):
        self.work()
        self.write("lib.txt", "two\n", message="the line moves")
        self.write("lib-work.txt", "another session's, uncommitted\n")  # the run added it too
        before = self.head()
        with self.assertRaises(run_common.Problem) as refused:
            landing.land(self.run, "ws", MESSAGE)
        self.assertIn("conflicts in lib-work.txt: taken back", str(refused.exception))
        self.assertEqual((self.head(), self.uncommitted()), (before, ["lib-work.txt"]))
        self.assertEqual((self.root / "lib-work.txt").read_text(), "another session's, uncommitted\n")

    @cost("tool")
    def test_a_merge_waits_for_the_workspaces_own_uncommitted_files(self):
        folder = self.work()
        self.write("lib.txt", "two\n", message="the line moves")
        self.write("unfinished.txt", "the agent's, not committed\n", folder)
        self.jj(folder, "status")  # jj has seen it
        with self.assertRaises(run_common.Problem) as refused:
            landing.land(self.run, "ws", MESSAGE)
        self.assertIn("the workspace ws has uncommitted changes (unfinished.txt)", str(refused.exception))
        self.assertIn("merged", landing.land(self.run, "ws", MESSAGE, at_work=True)["landed"])  # its session is still at work
        self.assertEqual((folder / "unfinished.txt").read_text(), "the agent's, not committed\n")

    @cost("tool")
    def test_trace_output_left_uncommitted_neither_holds_a_merge_back_nor_comes_along(self):
        self.work()
        self.write("lib.txt", "two\n", message="the line moves")
        self.write("llm-dlc/index.json", "stale\n")  # what a sync.py run left here, nobody's work
        self.write("llm-dlc/traces/sessions/made-up/summary.md", "a summary\n")
        self.jj(self.root, "describe", "-m", "Record session traces")
        out = landing.land(self.run, "ws", MESSAGE)
        self.assertIn("merged", out["landed"])
        self.assertEqual(sorted(out["dropped"]), ["llm-dlc/index.json", "llm-dlc/traces/sessions/made-up/summary.md"])
        self.assertEqual((self.root / "llm-dlc/index.json").read_text(), "base\nwork\n")  # written again
        self.assertEqual(self.jj(self.root, "diff", "-r", "@", "--name-only"), "")
        self.assertEqual(self.jj(self.root, "log", "--no-graph", "-r", 'heads(all()) & description("Record session traces")',
                                 "-T", "change_id"), "")  # the working copy it emptied is not left behind

    @cost("tool")
    def test_a_move_forward_drops_trace_output_and_is_taken_back_when_anothers_files_conflict(self):
        self.work()
        before = self.head()
        self.write("llm-dlc/traces/loops.md", "stale\n")
        self.write("lib-work.txt", "another session's, uncommitted\n")  # the run added it too
        with self.assertRaises(run_common.Problem) as refused:
            landing.land(self.run, "ws", MESSAGE)
        self.assertIn("conflict with ws's line in lib-work.txt: the line is left where it was", str(refused.exception))
        self.assertEqual(self.head(), before)
        self.assertEqual((self.root / "lib-work.txt").read_text(), "another session's, uncommitted\n")
        (self.root / "lib-work.txt").unlink()
        out = landing.land(self.run, "ws", MESSAGE)
        self.assertIn("moved forward", out["landed"])
        self.assertNotIn("dropped", out)  # dropped the first time
        self.assertFalse((self.root / "llm-dlc/traces/loops.md").exists())
        self.assertEqual((self.root / "lib-work.txt").read_text(), "shared\n")

    @cost("tool")
    def test_of_llm_dlc_readme_only_a_change_to_its_session_table_is_trace_output(self):
        table = f"# Changes\n\n{landing.INDEX_BEGIN}\n| a session |\n{landing.INDEX_END}\n\nWritten by people.\n"
        self.write("llm-dlc/README.md", table, message="the page with its table")
        self.write("llm-dlc/README.md", table.replace("| a session |", "| a session |\n| another |"))
        self.assertTrue(landing.regenerable(self.root, "llm-dlc/README.md"))
        self.write("llm-dlc/README.md", table.replace("Written by people.", "Edited by a session."))
        self.assertFalse(landing.regenerable(self.root, "llm-dlc/README.md"))
        self.assertTrue(landing.regenerable(self.root, "llm-dlc/decisions/made-up.md"))
        self.assertFalse(landing.regenerable(self.root, "llm-dlc/decisions/made-up.jsonl"))
        self.assertFalse(landing.regenerable(self.root, "llm-dlc/loops/made-up.md"))


# The repository's own jobs/script_inventory.py with its render wrapped: each render is recorded, and one can be made
# to fail. What it lists as a script, and what a render writes, are the real tool's.
REAL_INVENTORY = (TOOLS.parents[1] / "jobs" / "script_inventory.py").read_text()
RECORDED_RENDER = textwrap.dedent('''
    _render = inventory


    def inventory(root=ROOT):
        open(os.environ["STATUSES"] + "/rendered", "a").write("rendered\\n")
        if os.environ.get("STANDIN_RENDER") == "fails":
            sys.exit("the made-up render fell over")
        return _render(root)


    if __name__ == "__main__":''')


# A comparison as `prove` records one, made up, and where its review is published.
PAIR = {"schema": "project-pr-comparison/v1", "url": "https://github.com/example/library/pull/17", "kind": "landed",
        "title": "Keep the printed column aligned", "before": "1" * 40, "after": "2" * 40,
        "compare": "https://github.com/example/library/compare/" + "1" * 40 + "..." + "2" * 40, "entry": "pr-library-17-made-up"}
CASE = "verification/projects/example/library/17/" + "1" * 40 + "-" + "2" * 40
REVIEW = "# Proof Workflow review\n\nThe run's own review, in full.\n"


@cost("tool")
class ASubmissionsOwnReviews(Fixture):
    """The landing of a run that submitted pull requests from inside itself (the brief queue's `prove`). The watcher's
    line holds the submission; the run published its reviews at the same paths in its own workspace. On 2026-12-03
    three of three such landings were taken back and resolved by hand (03:10Z, 14:36Z and 21:16Z)."""

    def submitted(self, review: str | None, more: dict[str, str] | None = None) -> None:
        """The watcher's line after a submission: the comparison, and what stands at the review's path."""
        import json
        self.write(f"{CASE}/comparison.json", json.dumps(PAIR, indent=2) + "\n")
        for name, text in (more or {}).items():
            self.write(name, text)
        if review is not None:
            self.write(f"{CASE}/review.md", review)
        self.jj(self.root, "commit", "-m", "Queue a brief to be generated from 1 pull requests")

    def published(self, folder: Path, more: dict[str, str] | None = None) -> None:
        """The run's line: the submission's record taken as it is, and the review published beside it."""
        import json
        self.write(f"{CASE}/comparison.json", json.dumps(PAIR, indent=2) + "\n", folder)
        for name, text in (more or {}).items():
            self.write(name, text, folder)
        self.write(f"{CASE}/review.md", REVIEW, folder, "Publish the review")

    @cost("tool")
    def test_a_placeholder_the_line_holds_gives_way_to_the_runs_review_and_any_other_text_does_not(self):
        import project_pr
        folder = self.work()
        self.published(folder)
        self.submitted(project_pr.queued_placeholder(PAIR))
        out = landing.land(self.run, "ws", MESSAGE)
        self.assertIn("merged", out["landed"])
        self.assertEqual(out["submissionReviews"], [f"{CASE}/review.md"])
        self.assertEqual((self.root / CASE / "review.md").read_text(), REVIEW)
        self.assertIn(f"{CASE}/review.md", self.head("description"), "the merge says which file it took, and why")
        self.assertIn("placeholder", self.head("description"))
        self.assertEqual(self.jj(self.root, "diff", "-r", "@", "--name-only"), "", "and the review is in the merge, not left on top")

    @cost("tool")
    def test_what_a_landed_review_found_is_on_the_list_of_candidates_in_a_commit_of_its_own(self):
        """Nobody carries a review's finding to the register's candidates: the landing renders the page from the
        landed reviews (review_candidates.py) and commits it alone. A landing whose reviews found nothing makes no
        page and no commit, which the tests above rest on."""
        import json
        import project_pr
        import review_candidates
        from test_review_findings import INTENT, REGRESSED, review
        folder = self.work()
        self.published(folder, {f"{CASE}/review.json": json.dumps(review(INTENT, REGRESSED))})
        self.submitted(project_pr.queued_placeholder(PAIR))
        out = landing.land(self.run, "ws", MESSAGE)
        self.assertIn("merged", out["landed"])
        ident, = out["reviewCandidates"]["new"]
        self.assertEqual(out["reviewCandidates"], {"changed": True, "new": [ident]})
        self.assertEqual(self.head("description").splitlines()[0], "Bring the review candidates up to the landed reviews")
        self.assertEqual(self.jj(self.root, "diff", "-r", "@-", "--name-only").split(), [review_candidates.PAGE])
        self.assertEqual(self.jj(self.root, "diff", "-r", "@", "--name-only"), "", "and nothing is left uncommitted")
        page = (self.root / review_candidates.PAGE).read_text()
        self.assertIn(f"**`{ident}`** · [acme/widgets #7](https://github.com/acme/widgets/pull/7) · `q6` (Remaining defect)", page)
        self.assertIn("## Regression candidates on a merged revision", page)
        self.assertNotIn("reviewCandidates", landing.land(self.run, "ws", MESSAGE))     # landing again: the page is up to date

    @cost("tool")
    def test_a_page_of_candidates_that_both_lines_rendered_does_not_stop_the_landing(self):
        """A run that classifies a candidate in its own workspace commits the page it rendered (review_candidates.py
        classify), and the line renders its own at each landing. Two renderings of one generated page are nobody's
        work: the landing merges, and renders the page from the merged records."""
        import json
        import project_pr
        import review_candidates
        from test_review_findings import INTENT, LEFT, REGRESSED, review
        record = f"{CASE}/review.json"
        self.write(record, json.dumps(review(INTENT, REGRESSED)))
        self.write(review_candidates.PAGE, review_candidates.render(self.root), message="A review, and the page of its one candidate")
        folder = self.work()
        self.write(review_candidates.PAGE, "# The page as the run rendered it\n\n1 candidate, classified.\n", folder, "Classify a candidate")
        self.write(record, json.dumps(review(INTENT, REGRESSED, LEFT)))                  # the line moved on: another finding landed
        self.write(review_candidates.PAGE, review_candidates.render(self.root), message="Bring the review candidates up to the landed reviews")
        out = landing.land(self.run, "ws", MESSAGE)
        self.assertIn("merged", out["landed"])
        self.assertEqual((self.root / review_candidates.PAGE).read_text(), review_candidates.render(self.root))
        self.assertEqual(self.jj(self.root, "diff", "-r", "@", "--name-only"), "", "nothing is left uncommitted")
        self.assertEqual(self.jj(self.root, "log", "--no-graph", "-r", "::@ & conflicts()", "-T", "commit_id"), "")
        # An uncommitted copy on the line is nobody's work either: it neither stops a landing nor stays behind.
        (self.root / review_candidates.PAGE).write_text("# A rendering nobody committed\n")
        self.write("lib.txt", "two\n", folder, "More work in the workspace")
        again = landing.land(self.run, "ws", MESSAGE)
        self.assertEqual((self.root / review_candidates.PAGE).read_text(), review_candidates.render(self.root))
        self.assertEqual(self.jj(self.root, "diff", "-r", "@", "--name-only"), "", str(again))

    @cost("tool")
    def test_a_page_of_candidates_a_workspace_rendered_and_did_not_commit_does_not_stop_its_landing(self):
        """`render` by hand, or `classify --no-commit`, leaves the generated page uncommitted in a workspace. The
        run is told it has nothing uncommitted (single_run.uncommitted leaves generated files out), so the landing
        must not refuse it for that file: it lands what is committed and renders the page itself. Decisions that
        are not committed are somebody's work, and still stop it."""
        import json
        import review_candidates
        import single_run
        from test_review_findings import INTENT, REGRESSED, review
        folder = self.work()
        self.published(folder, {f"{CASE}/review.json": json.dumps(review(INTENT, REGRESSED))})
        (folder / review_candidates.PAGE).parent.mkdir(parents=True, exist_ok=True)
        (folder / review_candidates.PAGE).write_text("# The page as the workspace rendered it\n")
        self.assertEqual(single_run.uncommitted(folder), [])
        self.assertIn("reviewCandidates", landing.land(self.run, "ws", MESSAGE))
        self.assertEqual((self.root / review_candidates.PAGE).read_text(), review_candidates.render(self.root))
        self.write("lib.txt", "two\n", folder, "More work in the workspace")
        (folder / review_candidates.DECISIONS).write_text('{"schema": "review-candidates/v1", "decisions": {}}\n')
        self.assertEqual(single_run.uncommitted(folder), [review_candidates.DECISIONS])
        with self.assertRaisesRegex(landing.Problem, "uncommitted changes .*review-candidates.json"):
            landing.land(self.run, "ws", MESSAGE)

    @cost("tool")
    def test_a_placeholder_another_session_has_an_uncommitted_edit_of_is_not_overwritten(self):
        """The line's committed bytes are the placeholder, and what is on disk there is another session's unfinished
        words: the run's side is not restored over them. It is a conflict, taken back with the file as it was."""
        import project_pr
        folder = self.work()
        self.published(folder)
        self.submitted(project_pr.queued_placeholder(PAIR))
        words = project_pr.queued_placeholder(PAIR) + "\nA note its session has not committed.\n"
        (self.root / CASE / "review.md").write_text(words)
        with self.assertRaisesRegex(landing.Problem, "conflicts in .*review.md.*taken back"):
            landing.land(self.run, "ws", MESSAGE)
        self.assertEqual((self.root / CASE / "review.md").read_text(), words)
        self.assertEqual(self.jj(self.root, "diff", "-r", "@", "--name-only").split(), [f"{CASE}/review.md"])
        self.assertEqual(self.jj(self.root, "log", "--no-graph", "-r", "::@ & conflicts()", "-T", "commit_id"), "")

    @cost("tool")
    def test_a_review_the_line_holds_that_is_not_the_submissions_own_is_a_conflict_as_before(self):
        import project_pr
        folder = self.work()
        self.published(folder)
        # One word off the placeholder: somebody's text, whoever wrote it.
        self.submitted(project_pr.queued_placeholder(PAIR).replace("Queued for", "Waiting for"))
        before = self.head()
        with self.assertRaises(run_common.Problem) as refused:
            landing.land(self.run, "ws", MESSAGE)
        self.assertIn(f"conflicts in {CASE}/review.md: taken back", str(refused.exception))
        self.assertEqual(self.head(), before)
        self.assertIn("Waiting for", (self.root / CASE / "review.md").read_text())

    @cost("tool")
    def test_a_review_prove_rendered_at_submission_gives_way_by_the_digest_the_queues_log_recorded(self):
        import hashlib
        import json
        import project_pr
        first, later = '{"state": "reported", "claims": 1}\n', '{"state": "reported", "claims": 2}\n'
        event = {"time": "2026-12-03T01:28:56Z", "action": "wrote", "name": PAIR["entry"], "project": CASE,
                 "files": {"review.json": hashlib.sha256(first.encode()).hexdigest(),
                           "review.md": hashlib.sha256(b"# Proof Workflow review\n\nFrom the registered evidence.\n").hexdigest()}}
        folder = self.work()
        self.published(folder, {f"{CASE}/review.json": later})
        self.submitted("# Proof Workflow review\n\nFrom the registered evidence.\n",
                       {f"{CASE}/review.json": first, project_pr.SUBMISSION_LOG: json.dumps(event) + "\n"})
        out = landing.land(self.run, "ws", MESSAGE)
        self.assertEqual(out["submissionReviews"], [f"{CASE}/review.json", f"{CASE}/review.md"])
        self.assertEqual(((self.root / CASE / "review.json").read_text(), (self.root / CASE / "review.md").read_text()), (later, REVIEW))
        self.assertIn("rendered at submission", self.head("description"))

    @cost("tool")
    def test_a_review_the_log_does_not_vouch_for_and_a_file_that_is_no_review_are_conflicts(self):
        import json
        import project_pr
        folder = self.work()
        # The same shape with no line of the log for these bytes, and a plan both lines wrote differently.
        self.published(folder, {f"{CASE}/review.json": '{"claims": 2}\n', f"{CASE}/plan.json": '{"rows": 2}\n'})
        self.submitted(project_pr.queued_placeholder(PAIR), {f"{CASE}/review.json": '{"claims": 1}\n', f"{CASE}/plan.json": '{"rows": 1}\n',
                                                             project_pr.SUBMISSION_LOG: json.dumps({"action": "wrote", "project": CASE, "files": {"review.json": "0" * 64}}) + "\n"})
        before = self.head()
        with self.assertRaises(run_common.Problem) as refused:
            landing.land(self.run, "ws", MESSAGE)
        self.assertIn(f"{CASE}/plan.json", str(refused.exception))
        self.assertIn(f"{CASE}/review.json", str(refused.exception))
        self.assertNotIn(f"{CASE}/review.md", str(refused.exception), "what the landing could settle is not named as the conflict")
        self.assertEqual(self.head(), before, "and nothing of the merge is kept, the settled file included")
        self.assertEqual((self.root / CASE / "review.md").read_text(), project_pr.queued_placeholder(PAIR))


class WhatASubmissionWrote(unittest.TestCase):
    """project_pr.submission_wrote: the one rule for which content at a review's path is a submission's own."""

    def test_only_the_exact_placeholder_or_a_logged_digest_at_a_reviews_path_counts(self):
        import hashlib
        import json
        import project_pr
        placeholder = project_pr.queued_placeholder(PAIR).encode()
        line = {f"{CASE}/comparison.json": json.dumps(PAIR).encode(), f"{CASE}/review.md": placeholder,
                f"{CASE}/review.json": b'{"claims": 1}\n', f"{CASE}/plan.json": placeholder, "notes/review.md": placeholder}
        self.assertIn("placeholder", project_pr.submission_wrote(line.get, f"{CASE}/review.md"))
        self.assertIsNone(project_pr.submission_wrote(line.get, f"{CASE}/review.json"), "no line of the log names these bytes")
        self.assertIsNone(project_pr.submission_wrote(line.get, f"{CASE}/plan.json"), "a plan is nobody's placeholder")
        self.assertIsNone(project_pr.submission_wrote(line.get, "notes/review.md"), "nor a review outside the projects")
        self.assertIsNone(project_pr.submission_wrote(line.get, f"{CASE}/assessments/one/review.md"), "nor a file the line lacks")
        for other in (placeholder + b"\n", placeholder[:-1], placeholder.replace(b"landed", b"proposed")):
            self.assertIsNone(project_pr.submission_wrote({**line, f"{CASE}/review.md": other}.get, f"{CASE}/review.md"))
        self.assertIsNone(project_pr.submission_wrote({**line, f"{CASE}/comparison.json": b"not json"}.get, f"{CASE}/review.md"))
        # A comparison whose revisions were not found has its own placeholder, and a logged digest vouches for its file alone.
        stopped = {"url": PAIR["url"], "blocker": "the pull request has no merge base"}
        folder = "verification/projects/example/library/17/unresolved"
        opened = {f"{folder}/comparison.json": json.dumps(stopped).encode(), f"{folder}/review.md": project_pr.open_placeholder(stopped).encode()}
        self.assertIn("without revisions", project_pr.submission_wrote(opened.get, f"{folder}/review.md"))
        digest = hashlib.sha256(line[f"{CASE}/review.json"]).hexdigest()
        log = b"not a line\n" + json.dumps({"action": "wrote", "project": CASE, "time": "T", "files": {"review.json": digest}}).encode() + b"\n"
        self.assertIn("rendered at submission", project_pr.submission_wrote({**line, project_pr.SUBMISSION_LOG: log}.get, f"{CASE}/review.json"))
        elsewhere = json.dumps({"action": "wrote", "project": CASE + "/assessments/one", "files": {"review.json": digest}}).encode()
        self.assertIsNone(project_pr.submission_wrote({**line, project_pr.SUBMISSION_LOG: elsewhere}.get, f"{CASE}/review.json"))
        named_md = json.dumps({"action": "wrote", "project": CASE, "files": {"review.md": digest}}).encode()
        self.assertIsNone(project_pr.submission_wrote({**line, project_pr.SUBMISSION_LOG: named_md}.get, f"{CASE}/review.json"))


@cost("tool")
class TheScriptInventory(Fixture):
    """A landing brings the inventory of the scripts under verification/ up to the landed tree when a script was
    added or removed, and only then (VF-097 item 8). The made-up checkout has the repository's own
    jobs/script_inventory.py, copied in, so these fail when its command or its listing changes: it reads the tracked
    files from Git's index, which is why the landing's follow-up commit and not the landing holds the render."""
    FILES = {"jobs/script_inventory.py": REAL_INVENTORY.replace('\nif __name__ == "__main__":', RECORDED_RENDER),
             "verification/old/kept.sh": "#!/bin/sh\necho kept\n", "verification/old/gone.sh": "#!/bin/sh\necho gone\n",
             "verification/README.md": "Run `old/kept.sh` and `old/gone.sh` from here.\n"}
    SUMMARY = "Bring the script inventory up to the landed scripts"

    def setUp(self):
        super().setUp()
        self.assertIn("_render = inventory", self.FILES["jobs/script_inventory.py"], "the real tool still ends as the wrapper expects")
        os.environ.pop("STANDIN_RENDER", None)
        subprocess.run([sys.executable, "jobs/script_inventory.py", "--write"], cwd=self.root, check=True, capture_output=True)
        self.jj(self.root, "commit", "-m", "base: the inventory of the two scripts there are")
        self.assertEqual(landing.listed_scripts(self.root), {"verification/old/kept.sh", "verification/old/gone.sh"})
        (self.statuses / "rendered").unlink()  # the base's own render

    def renders(self) -> int:
        """How often the inventory was rendered since the base was made."""
        return len((self.statuses / "rendered").read_text().splitlines()) if (self.statuses / "rendered").exists() else 0

    def tracked_scripts(self) -> set[str]:
        """What jobs/test_script_inventory.py holds the inventory to: the scripts Git tracks under verification/."""
        files = subprocess.run(["git", "ls-files"], cwd=self.root, check=True, capture_output=True, text=True).stdout.splitlines()
        return {f for f in files if f.startswith("verification/") and f.endswith((".py", ".sh"))}

    def scripted(self, name: str = "ws") -> Path:
        """A run's work that adds a script of its own under verification/ and removes one."""
        folder = self.work(name)
        self.write("verification/made-up/probe.sh", "#!/bin/sh\necho probe\n", folder)
        (folder / "verification/old/gone.sh").unlink()
        self.write("verification/made-up/README.md", "`probe.sh` asks the made-up question.\n", folder, "the run's own script")
        return folder

    @cost("tool")
    def test_a_landed_runs_new_script_has_its_row_in_a_commit_of_its_own_after_the_landing(self):
        self.scripted()
        out = landing.land(self.run, "ws", MESSAGE)
        self.assertIn("moved forward", out["landed"])
        self.assertEqual(out["scriptInventory"], {"changed": True, "added": ["verification/made-up/probe.sh"], "removed": ["verification/old/gone.sh"]})
        self.assertEqual(self.head("description").splitlines()[0], self.SUMMARY)
        self.assertEqual(self.jj(self.root, "diff", "-r", "@-", "--name-only").split(), ["verification/scripts.json", "verification/scripts.md"])
        self.assertIn("the run's own script", self.jj(self.root, "log", "--no-graph", "-r", "@--", "-T", "description"))
        self.assertEqual(self.jj(self.root, "diff", "-r", "@", "--name-only"), "")  # nothing is left for anyone's hand
        self.assertEqual(landing.listed_scripts(self.root), {"verification/old/kept.sh", "verification/made-up/probe.sh"})
        self.assertEqual(landing.listed_scripts(self.root), self.tracked_scripts(), "what the inventory's own test compares")
        self.assertEqual(landing.listed_scripts(self.root, committed=True), self.tracked_scripts(), "and the line's last commit holds it")
        page = (self.root / "verification/scripts.md").read_text()
        self.assertIn("| `made-up/probe.sh` | made-up |", page)
        self.assertNotIn("old/gone.sh", page)
        self.assertEqual(self.renders(), 1)
        again = landing.land(self.run, "ws", MESSAGE)  # and landing again finds the sets equal: nothing is rendered
        self.assertIn("nothing to land", again["landed"])
        self.assertEqual((again["scriptInventory"], self.renders()), ({"changed": False, "added": [], "removed": []}, 1))

    @cost("tool")
    def test_a_landing_that_adds_no_script_renders_nothing_and_a_merged_one_that_adds_one_gets_it_after_the_merge(self):
        self.work("plain")
        # No script is added or removed: the render is not run at all. Had it been, it would have failed the landing.
        with mock.patch.dict(os.environ, {"STANDIN_RENDER": "fails"}):
            out = landing.land(self.run, "plain", MESSAGE)
        self.assertEqual((out["scriptInventory"], self.renders()), ({"changed": False, "added": [], "removed": []}, 0))
        self.assertIn("the run's work: a shared piece", self.head("description"))  # the landing's own commit is the last
        self.assertEqual(self.jj(self.root, "log", "--no-graph", "-r", f'description(substring:"{self.SUMMARY}")', "-T", "change_id"), "")
        self.assertEqual(self.jj(self.root, "diff", "-r", "@", "--name-only"), "")
        # Nor is it for a row that is merely out of date: a page that names a script changes who calls it, not the set.
        self.write("docs/usage.md", "Run `verification/old/kept.sh` first.\n", message="the line gains a caller of a listed script")
        self.scripted()  # made after that, and then the line moves on: its commits come in by a merge
        self.write("lib.txt", "two\n", message="the line moves")
        self.assertEqual(self.renders(), 0)
        out = landing.land(self.run, "ws", MESSAGE)
        self.assertIn("merged", out["landed"])
        self.assertEqual((out["scriptInventory"]["added"], self.renders()), (["verification/made-up/probe.sh"], 1))
        self.assertEqual(self.head("description").splitlines()[0], self.SUMMARY)
        self.assertIn(MESSAGE[0], self.jj(self.root, "log", "--no-graph", "-r", "@--", "-T", "description"))
        self.assertEqual(landing.listed_scripts(self.root), self.tracked_scripts())
        self.assertIn("docs/usage.md", (self.root / "verification/scripts.json").read_text(), "a render brings the other rows up to date too")

    @cost("tool")
    def test_a_render_that_fails_is_a_problem_the_landing_stands_and_landing_again_renders_it(self):
        self.scripted()
        with mock.patch.dict(os.environ, {"STANDIN_RENDER": "fails"}):
            with self.assertRaises(run_common.Problem) as raised:
                landing.land(self.run, "ws", MESSAGE)
        self.assertIn("source landed, the script inventory is still due", str(raised.exception))
        self.assertIn("the made-up render fell over", str(raised.exception))
        self.assertTrue((self.root / "verification/made-up/probe.sh").exists())  # the landing stands
        self.assertIn("the run's own script", self.head("description"))
        self.assertNotEqual(landing.listed_scripts(self.root), self.tracked_scripts())
        out = landing.land(self.run, "ws", MESSAGE)  # the render works again: landing again finds the row still missing
        self.assertIn("nothing to land", out["landed"])
        self.assertEqual(out["scriptInventory"], {"changed": True, "added": ["verification/made-up/probe.sh"], "removed": ["verification/old/gone.sh"]})
        self.assertEqual((landing.listed_scripts(self.root, committed=True), self.renders()), (self.tracked_scripts(), 2))
        # A tool that cannot even list its scripts is said the same way, and nothing is taken for unchanged.
        self.write("jobs/script_inventory.py", "import sys\nsys.exit('the made-up tool fell over')\n", message="the tool is broken on the line")
        with self.assertRaises(run_common.Problem) as raised:
            landing.land(self.run, "ws", MESSAGE)
        self.assertIn("the script inventory is still due: its scripts could not be listed", str(raised.exception))
        self.assertIn("the made-up tool fell over", str(raised.exception))

    @cost("tool")
    def test_script_inventory_still_updates_when_merge_commit_fails_check_and_tolerates_preexisting_errors(self):
        # Commons Text #768 (oopyyzlk): if the merge commit lands on HEAD and then fails post-commit check,
        # landing.integrate() still updates verification/scripts.{json,md} before raising.
        self.scripted()
        self.write("lib.txt", "two\n", message="the line moves so landing merges")
        with mock.patch.dict(os.environ, {"STANDIN_COMMIT": "reports"}):
            with self.assertRaises(run_common.Problem) as raised:
                landing.land(self.run, "ws", MESSAGE)
        self.assertIn("the merge is made but its commit reported", str(raised.exception))
        self.assertEqual(landing.listed_scripts(self.root, committed=True), self.tracked_scripts(),
                         "script inventory must still be updated even when post-commit check failed")
        # Collections #701 retry: when script_inventory()'s own commit lands while an unrelated pre-existing
        # trace error causes sync.py commit to exit 1, script_inventory() succeeds instead of dead-lettering.
        ws2 = self.work("ws2")
        self.write("verification/made-up/second.sh", "#!/bin/sh\necho two\n", ws2, "second script")
        pre_err = "change abcdef123456: pre-existing trace error"
        real_run = subprocess.run
        def fake_run(cmd, *args, **kwargs):
            proc = real_run(cmd, *args, **kwargs)
            if isinstance(cmd, list) and any(str(a).endswith("sync.py") for a in cmd) and "verification/scripts.json" in cmd:
                return subprocess.CompletedProcess(cmd, 1, proc.stdout, f"ERROR {pre_err}\n")
            return proc
        with mock.patch.object(landing.subprocess, "run", side_effect=fake_run), \
                mock.patch.object(landing, "check_logs", return_value={"problems": [pre_err]}):
            out = landing.land(self.run, "ws2", MESSAGE)
        self.assertEqual(out["scriptInventory"]["changed"], True)
        self.assertIn("verification/made-up/second.sh", landing.listed_scripts(self.root, committed=True))


@cost("tool")
class OntoTheLine(Fixture):
    @cost("tool")
    def test_an_idle_workspace_is_moved_to_the_lines_last_commit(self):
        self.assertEqual(landing.onto_line(self.root, "later"), "made by the run's start")  # no such workspace yet
        folder = self.workspace()
        self.assertEqual(landing.onto_line(self.root, "ws"), "on the line already")
        self.write("lib.txt", "two\n", message="the line moves")
        self.write("llm-dlc/index.json", "stale\n", folder)  # trace output a sync.py run left in the workspace
        self.jj(folder, "status")
        self.assertTrue(landing.onto_line(self.root, "ws").startswith("moved onto "))
        self.assertEqual((folder / "lib.txt").read_text(), "two\n")
        self.assertEqual((folder / "llm-dlc/index.json").read_text(), "base\n")

    @cost("tool")
    def test_a_workspace_with_work_the_line_lacks_or_uncommitted_files_is_not_moved(self):
        folder = self.work()
        self.write("lib.txt", "two\n", message="the line moves")
        with self.assertRaises(run_common.Problem) as refused:
            landing.onto_line(self.root, "ws")
        self.assertIn("has commits the line lacks: land its run first", str(refused.exception))
        landing.land(self.run, "ws", MESSAGE)
        self.write("unfinished.txt", "not committed\n", folder)
        self.jj(folder, "status")
        with self.assertRaises(run_common.Problem) as refused:
            landing.onto_line(self.root, "ws")
        self.assertIn("has uncommitted files (unfinished.txt)", str(refused.exception))


@cost("tool")
class ATrialMerge(Fixture):
    @cost("tool")
    def test_it_names_the_files_two_lines_meet_in_and_changes_nothing(self):
        a, b = self.workspace("a"), self.workspace("b")
        self.write("llm-dlc/index.json", "base\na\n", a)
        self.write("lib.txt", "a's\n", a, "a: the shared file")
        self.write("llm-dlc/index.json", "base\nb\n", b)
        self.write("lib.txt", "b's\n", b, "b: the shared file")
        self.write("left.txt", "not committed\n", b)
        self.write("other.txt", "the line's own\n", message="the line moves, elsewhere")
        every = lambda: self.jj(self.root, "log", "--no-graph", "-r", "all()", "-T", 'commit_id ++ "\\n"')
        before = every()
        self.assertEqual(sorted(landing.trial_merge(self.root, "a@-", "b@-")), ["lib.txt", "llm-dlc/index.json"])
        self.assertEqual(landing.trial_merge(self.root, "@-", "a@-"), [])  # lines that do not meet
        self.assertEqual(every(), before)
        self.assertEqual((b / "left.txt").read_text(), "not committed\n")
        self.assertTrue(landing.generated("llm-dlc/index.json") and not landing.generated("lib.txt"))


class TheSyncLock(unittest.TestCase):
    def test_it_is_the_lock_sync_py_takes_on_the_repository(self):
        sys.path.insert(0, str(TOOLS))
        import sync
        with mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(sync.STATE.parent)}):
            self.assertEqual(landing.sync_lock_path(sync.REPO), sync.Operation("check").lock_path)


class ConflictListing(unittest.TestCase):
    """What jj 0.47 prints for `jj resolve --list`: a path is padded to a column only up to 35 characters, so a
    longer one, which every trace file's is, is followed by a single space."""

    LONG = "llm-dlc/traces/2dca147d-0000-4000-8000-00000000made/manifest.json"
    LISTING = ("llm-dlc/index.json                     2-sided conflict\n"
               f"{LONG} 2-sided conflict\n"
               "a file with  two spaces.txt 3-sided conflict including 1 deletion\n")

    def test_a_long_path_is_read_as_a_short_one_is(self):
        self.assertEqual(landing.listed_conflicts(self.LISTING), ["llm-dlc/index.json", self.LONG, "a file with  two spaces.txt"])

    def test_a_merge_where_only_one_sessions_trace_files_met_is_listed_and_not_called_unrecognized(self):
        # The same session committed on both lines, and nothing else met: every conflicted path is a long one. Until
        # 2026-12-03 this ended the landing before anything was regenerated.
        answer = subprocess.CompletedProcess([], 0, f"{self.LONG} 2-sided conflict\n", "")
        with mock.patch.object(landing, "jj", return_value=answer):
            self.assertEqual(landing.conflicted(Path(".")), [self.LONG])
        strange = subprocess.CompletedProcess([], 0, f"{self.LONG} 2-sided conflict\nsomething jj never printed before\n", "")
        with mock.patch.object(landing, "jj", return_value=strange), self.assertRaisesRegex(landing.Problem, "unrecognized jj conflict listing"):
            landing.conflicted(Path("."))
        none = subprocess.CompletedProcess([], 2, "", "Error: No conflicts found at this revision")
        with mock.patch.object(landing, "jj", return_value=none):
            self.assertEqual(landing.conflicted(Path(".")), [])


JOURNAL_LINE = '{{"time": "2026-12-07T22:{:02d}:00Z", "action": "{}", "name": "made-up"}}\n'
PAGE = "# Findings\n\n## Open\n\n### VF-001: a made-up finding\n\n- **Status**: open\n"


@cost("tool")
class MetOnlyWhereRulesSettle(Fixture):
    """Since 2026-12-07 a landing settles by rule what needs no judgment beyond the generated trace files: the frozen
    queue log and the findings page (merge_resolution.settle). Until then both took the merge back."""
    FILES = {"llm-dlc/loops/queue.jsonl": JOURNAL_LINE.format(0, "add"), "verification/findings.md": PAGE}

    def both_lines(self, folder):
        entry = lambda key: f"### {key}: found on one line\n\n- **Status**: open\n\n"
        self.write("llm-dlc/loops/queue.jsonl", JOURNAL_LINE.format(0, "add") + JOURNAL_LINE.format(14, "set"), folder)
        self.write("verification/findings.md", PAGE.replace("## Open\n\n", "## Open\n\n" + entry("VF-NEW-from-the-run")), folder,
                   "the run logs a line and raises a finding")
        self.write("llm-dlc/loops/queue.jsonl", JOURNAL_LINE.format(0, "add") + JOURNAL_LINE.format(13, "delegate"))
        self.write("verification/findings.md", PAGE.replace("## Open\n\n", "## Open\n\n" + entry("VF-NEW-from-the-line")),
                   message="the line logs a line and raises a finding")

    @cost("tool")
    def test_a_merge_that_meets_only_where_rules_settle_lands_and_says_so(self):
        self.both_lines(self.work())
        out = landing.land(self.run, "ws", MESSAGE)
        self.assertIn("merged", out["landed"])
        self.assertEqual(sorted(out["settledByRule"]), ["llm-dlc/loops/queue.jsonl", "verification/findings.md"])
        self.assertEqual([l.split('"action": "')[1].split('"')[0] for l in (self.root / "llm-dlc/loops/queue.jsonl").read_text().splitlines()],
                         ["add", "delegate", "set"], "both sides' lines, in time order")
        page = (self.root / "verification/findings.md").read_text()
        # Both entries, numbered by the landing as any landed finding is (finding_numbers.at_landing).
        self.assertEqual((page.count(": found on one line"), "<<<<<<<" in page, "VF-NEW-" in page), (2, False, False), page)
        merge = self.jj(self.root, "log", "--no-graph", "-r", "latest(merges())", "-T", "description")
        self.assertIn("settled by its rule (merge_resolution.py)", merge)
        self.assertEqual(self.jj(self.root, "diff", "-r", "@", "--name-only"), "", "the settled files are the merge's own")

    @cost("tool")
    def test_with_real_work_in_conflict_too_the_merge_is_taken_back_with_what_was_settled(self):
        folder = self.work()
        self.both_lines(folder)
        self.write("lib-work.txt", "the line's own\n", message="the line adds the same file")
        before = self.head()
        with self.assertRaises(run_common.Problem) as refused:
            landing.land(self.run, "ws", MESSAGE)
        self.assertIn("conflicts in lib-work.txt: taken back", str(refused.exception))
        self.assertEqual(self.head(), before)
        self.assertEqual(self.jj(self.root, "diff", "-r", "@", "--name-only"), "", "nothing the merge wrote is left behind")
        self.assertIn("VF-NEW-from-the-line", (self.root / "verification/findings.md").read_text())
        self.assertNotIn("VF-NEW-from-the-run", (self.root / "verification/findings.md").read_text())


if __name__ == "__main__":
    unittest.main()
