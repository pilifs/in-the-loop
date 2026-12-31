"""The small helpers every area shares."""
import contextlib
from datetime import datetime, timedelta, timezone
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import areas, run  # noqa: E402
from factory.base import decided, git_pinned, own_code, person, places, processes, refs  # noqa: E402
from factory.base.headings import headings, section  # noqa: E402
from factory.base.problem import Problem, shown  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Person(unittest.TestCase):
    def setUp(self):
        self.enterContext(mock.patch.dict(os.environ))
        for mark, _ in person.MARKS:
            os.environ.pop(mark, None)

    def terminal(self, stdin=True, stdout=True):
        stack = contextlib.ExitStack()
        for name, tty in (("stdin", stdin), ("stdout", stdout)):
            stack.enter_context(mock.patch.object(sys, name, mock.Mock(isatty=lambda tty=tty: tty)))
        return stack

    def test_a_person_has_a_terminal_on_both_ends_and_no_clients_mark(self):
        with self.terminal():
            self.assertTrue(person.at_terminal())
            for mark, client in person.MARKS:
                with mock.patch.dict(os.environ, {mark: "x"}):
                    self.assertEqual((person.client(), person.at_terminal()), (client, False), mark)
        for ends in ({"stdin": False}, {"stdout": False}):
            with self.terminal(**ends):
                self.assertFalse(person.at_terminal(), ends)

    def test_a_session_is_named_by_the_id_its_client_gives(self):
        self.assertEqual(person.session(), "a session")
        with mock.patch.dict(os.environ, {"CODEX_THREAD_ID": "t1"}):
            self.assertEqual(person.session(), "Codex thread t1")
        me = processes.identity()
        for bad in (None, [], {**me, "boot": ""}, {**me, "boot": None}, {**me, "pid": 0}, {**me, "pid": -1},
                    {**me, "pid": False}, {**me, "pid": True}, {**me, "started": "bad"}, {**me, "started": True},
                    {k: v for k, v in me.items() if k != "started"} | {"pid": 2**22 + 1}):
            self.assertIs(processes.gone(bad), False, bad)
        self.assertIs(processes.gone({**me, "started": None}), True)

    def test_every_tool_asks_this_one_question(self):
        for module in ("decisions_store", "sync", "run_record", "single_run", "prune_workspaces", "pipeline"):
            self.assertIs(areas.load(module).person_at_terminal, person.at_terminal, module)


class Decided(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def save(self, answer="wait", free=1, **more):
        return decided.save(self.folder, "jobs/start", "job-1", {"free": free}, {"state": answer}, **more)

    def test_a_row_is_kept_when_the_answer_or_what_it_looked_at_changes(self):
        for _ in range(2):
            self.assertTrue(self.save(by="Codex thread t1", code="c1"))
            self.assertTrue(decided.save(self.folder, "jobs/start", "job-2", {"free": 1}, {"state": "wait"}))
        self.save(free=2, by="another session")
        self.save("start", free=2)
        rows, me = list(decided.rows(self.folder, "jobs/start")), person.actor()
        self.assertEqual([(r["about"], r["basis"]["free"], r["answer"]["state"], r["by"]) for r in rows],
                         [("job-1", 1, "wait", "Codex thread t1"), ("job-2", 1, "wait", me), ("job-1", 2, "wait", "another session"),
                          ("job-1", 2, "start", me)])
        self.assertRegex(rows[0]["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$")
        [file] = self.folder.iterdir()
        self.assertEqual(file.stat().st_mode & 0o777, 0o600)

    def test_an_unfinished_row_spoils_no_other(self):
        self.save()
        [file] = self.folder.iterdir()
        with file.open("a") as out:
            out.write('{"decision": "jobs/start", "about": "job-1", "at"')
        self.save()
        self.save(free=2)
        self.assertEqual([r["basis"]["free"] for r in decided.rows(self.folder)], [1, 1, 2])

    def test_what_cannot_be_saved_stops_nothing_and_is_counted(self):
        said = io.StringIO()
        with contextlib.redirect_stderr(said), mock.patch.object(decided, "NAME", "missing/{:%Y-%m}.jsonl"):
            self.assertFalse(self.save())
        self.assertIn("jobs/start of job-1: what it looked at was not saved (FileNotFoundError", said.getvalue())
        self.assertEqual([(g["decision"], g["about"], g["error"]) for g in decided.gaps(self.folder)], [("jobs/start", "job-1", "FileNotFoundError")])
        with contextlib.redirect_stderr(said):
            self.assertFalse(decided.save(self.folder / "gone", "queue/next", "b", {}, {}))    # nowhere to count it either
        self.assertEqual(decided.gaps(self.folder / "gone"), [])
        now = datetime.now(timezone.utc)
        self.assertRegex(decided.lately(self.folder, now), r"^1 decision\(s\) .* The last was jobs/start of job-1 \(FileNotFoundError\)")
        self.assertEqual(decided.lately(self.folder, now + timedelta(days=3)), "")
        target = self.folder / "unrelated"
        target.touch()
        path = self.folder / decided.NAME.format(now)
        path.symlink_to(target)
        broken = mock.Mock()
        broken.write.side_effect = BrokenPipeError
        with contextlib.redirect_stderr(broken):
            self.assertFalse(self.save())
            path.unlink()
            os.mkfifo(path)
            self.assertFalse(self.save())
        self.assertEqual(target.read_bytes(), b"")
        self.assertEqual(decided.files(self.folder), [])
        gaps = self.folder / decided.GAPS
        self.assertEqual(gaps.stat().st_mode & 0o777, 0o600)
        with gaps.open("a") as file:
            file.write('null\n{}\n{"at":"?","decision":"job","about":"one","error":"test"}\n')
        self.assertTrue(decided.lately(self.folder, now).startswith("3 decision(s)"))

    def test_a_refusal_is_an_answer_and_every_other_error_is_none(self):
        for error in (Problem("the queue is held"), OSError("no disk")):
            with self.assertRaises(type(error)), decided.answering(self.folder, "runs/start", "r", {"hold": 1}) as answer:
                raise error
        with decided.answering(self.folder, "runs/start", "r", {"hold": 0}) as answer:
            answer["started"] = 7
        self.assertEqual([r["answer"] for r in decided.rows(self.folder)], [{"refused": "the queue is held"}, {"started": 7}])
        with mock.patch.object(decided, "save", side_effect=OSError("full")), contextlib.redirect_stderr(io.StringIO()):
            with decided.answering(self.folder, "runs/start", "r", {}) as answer:
                answer["started"] = 8
            with self.assertRaisesRegex(Problem, "hold"), decided.answering(self.folder, "runs/start", "r", {}):
                raise Problem("hold")
        self.assertEqual(len(decided.gaps(self.folder)), 2)

    def test_a_decision_does_not_fail_because_its_basis_cannot_be_described(self):
        looked = None
        with contextlib.redirect_stderr(io.StringIO()):
            with decided.recording(self.folder, "queue/next", "b"):
                looked = {}["an entry without a name"]
            with decided.answering(self.folder, "queue/next", "b", looked) as answer:
                answer["stop"] = None
        self.assertEqual((looked, list(decided.rows(self.folder))), (None, []))
        self.assertEqual([g["error"] for g in decided.gaps(self.folder)], ["KeyError"])

    def test_who_asks_is_never_in_the_way(self):
        """A process can be started without an input, and one above it can have any bytes as its name."""
        with mock.patch.object(decided, "person", object()):  # loaded before actor existed
            self.assertTrue(self.save())
            self.assertEqual(next(decided.rows(self.folder))["by"], {"kind": "unknown"})
        both = {"CODEX_THREAD_ID": "t1", "CLAUDE_CODE_SESSION_ID": "s1"}
        odd = self.folder / "stat"
        odd.write_bytes(b"7 (caf\xc3) S 0 0")
        with mock.patch.object(sys, "stdin", None), mock.patch.dict(os.environ, clear=True):
            self.assertEqual((person.at_terminal(), person.actor()), (False, {"kind": "unknown"}))
        with mock.patch.dict(os.environ, both, clear=True), mock.patch.object(person, "Path", return_value=odd):
            self.assertEqual(person.actor()["kind"], "agent")

    def test_all_workspaces_of_a_repository_share_one_folder(self):
        (self.folder / "main/.jj/repo").mkdir(parents=True)
        (self.folder / "other/.jj").mkdir(parents=True)
        (self.folder / "other/.jj/repo").write_text("../../main/.jj/repo")
        self.assertEqual(decided.folder(self.folder / "other"), decided.folder(self.folder / "main"))
        self.assertEqual(decided.folder(self.folder), self.folder / "llm-dlc/loop-summaries")
        (self.folder / "other/.jj/repo").write_bytes(b"\xff")
        self.assertEqual(decided.folder(self.folder / "other"), self.folder / "other/llm-dlc/loop-summaries")


class Refs(unittest.TestCase):
    def test_recorded_ids_come_from_these_exact_bytes(self):
        self.assertEqual(refs.encoded({"b": [1, None], "a": "é"}), '{"a":"\\u00e9","b":[1,null]}')
        self.assertEqual(refs.key(["x"]), "cd65ea2c2ad99e94a85b1b6df72efef9cb2ed0ae933a60c32ce16317f7d7d6aa")  # sha256 of ["x"]

    def test_what_is_shown_of_an_error_is_only_what_the_code_itself_spells_out(self):
        def fails(put_in):
            if put_in is None:
                raise refs.WriterError("the ledger changed during the copy")
            if put_in:
                raise OSError(f"could not read the file {put_in}: denied")
            raise ValueError("".join(("private ", "words of another program")))

        def of(put_in):
            try:
                fails(put_in)
            except Exception as exc:
                return shown(exc)

        where = "test_base.of > test_base.fails"
        self.assertEqual(of(None), {"gap": "WriterError", "reason": "the ledger changed during the copy", "where": where})
        self.assertEqual(of("/home/someone/key"), {"gap": "OSError", "reason": "could not read the file …", "where": where})
        self.assertEqual(of(""), {"gap": "ValueError", "where": where})
        self.assertEqual(shown(KeyError("never raised")), {"gap": "KeyError"})

    def test_a_refusal_of_the_writer_is_a_problem_and_still_a_value_error(self):
        self.assertEqual(refs.path_scope(iter(["z", "a/b", "z"])), ["a/b", "z"])
        for wrong in (lambda: refs.full_sha("abc"), lambda: refs.identifier("a b"), lambda: refs.path_scope(["../x"]),
                      lambda: refs.path_scope(iter(["a", "../x"])), lambda: refs.path_scope([1])):
            self.assertRaises(Problem, wrong)
            self.assertRaises(ValueError, wrong)


class Headings(unittest.TestCase):
    def test_what_a_code_block_shows_is_an_example_and_no_heading(self):
        goal, example = "## Stopping point\n\nBoth replays pass.\n", "## Stopping point\n\nAn example.\n"
        for before in (f"```md\n{example}```\n", f"~~~\n{example}```\n~~~\n", f"````md\n```\n{example}```\n````\n", f"```text\n```md\n{example}```\n", f"1. So:\n\n   ```md\n{example}   ```\n"):
            with self.subTest(before):
                self.assertEqual((section(before, "Stopping point"), headings(before)), (None, []))
                self.assertEqual(section(f"{before}{goal}\n## After\n\nMore.\n", "stopping POINT"), "Both replays pass.")
        self.assertEqual(section("```code``` is a word.\n" + goal, "Stopping point"), "Both replays pass.")
        for no in (f"```md\n{goal}", f"````\n```\n{goal}", "##\n\nStopping point\n\nDone.\n", "##Stopping point\nDone.\n", "## Stopping point\u2028Done.\n",
                   "## Stopping point\n\n## After\n\nMore.\n", "## Stopping point\n\n##\n\nMore.\n", "# Stopping point\n\nDone.\n", "## Stopping points\n\nDone.\n"):
            with self.subTest(no):
                self.assertIsNone(section(no, "Stopping point"))

    def test_a_section_holds_its_examples_and_its_deeper_parts(self):
        said = "Run this:\n\n```sh\n## not a heading\n```\n\n#### Not part of it\n\nA seventh.\n\n    ## code, set in by four"
        page = f"# A page\r\n\r\n### Stopping point\n\n{said}\n\n   ### After\n\nMore.\n"
        self.assertEqual([(h.level, h.words) for h in headings(page)], [(1, "A page"), (3, "Stopping point"), (4, "Not part of it"), (3, "After")])
        self.assertEqual((section(page, "Stopping point"), section(page, "Stopping point", (2,)), section(page, "After")), (said, None, "More."))


class PinnedPaths(unittest.TestCase):
    @cost("tool")
    def test_listing_and_reading_round_trip_exact_names_and_binary_contents(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def git(*args):
                return subprocess.check_output(["git", "-C", tmp, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                                                *args], text=True).strip()

            git("init", "-q")
            base = git("commit-tree", git("write-tree"), "-m", "base")
            files = {"multi\nline": b"a\0b\nc", "multi": b"different", 'a"b': b"quotes", "a\tb": b"tab",
                     "café": b"accent", "last": b"last"}
            for name, data in files.items():
                (root / name).write_bytes(data)
            git("add", ".")
            pin = git_pinned.GitPinned(root, git("commit-tree", git("write-tree"), "-p", base, "-m", "files"))
            self.assertEqual(set(pin.list_paths()), set(files))
            self.assertEqual(pin.regular_paths(list(files)), set(files))
            self.assertEqual(pin.diff_paths(base), sorted(files))
            self.assertEqual(pin.read_many(["missing\nname", *files, "last"]), files)
            self.assertEqual(pin.read_many(["last", "missing"]), {"last": b"last"})
            with self.assertRaises(ValueError):
                pin.read_many(["bad\0name"])


class OwnCode(unittest.TestCase):
    @cost("tool")
    def test_a_program_sees_every_uncommitted_change_to_its_own_files_and_no_other(self):
        parts = (("jobs", "*.py"), ("verification", "layout.py"))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def git(*args):
                subprocess.run(["git", "-C", tmp, "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], check=True, capture_output=True)

            for name in ("jobs/run.py", "jobs/test_run.py", "jobs/notes.md", "verification/layout.py", "verification/other.py"):
                (root / name).parent.mkdir(exist_ok=True)
                (root / name).write_text(name)
            git("init", "-q")
            git("add", ".")
            git("commit", "-qm", "one")
            self.assertEqual([p.relative_to(root).as_posix() for p in own_code.files(root, parts)], ["jobs/run.py", "verification/layout.py"])
            self.assertIs(own_code.committed(root, parts), True)
            for old, new, clean in (("jobs/run.py", "jobs/test_moved.py", False), ("jobs/test_run.py", "jobs/moved to.py", False), ("jobs/run.py", "run.py", False),
                                    ("jobs/test_run.py", "jobs/test_moved.py", True), ("jobs/notes.md", "jobs/more.md", True)):
                (root / old).rename(root / new)
                self.assertIs(own_code.committed(root, parts), clean, (old, new))
                git("add", "-A")    # Git names a move only once it knows the new file
                self.assertIs(own_code.committed(root, parts), clean, (old, new))
                (root / new).rename(root / old)
                git("add", "-A")
            (root / "jobs/run.py").write_text("changed")
            self.assertIs(own_code.committed(root, parts), False)
        self.assertIsNone(own_code.committed("/", parts))    # no repository there


class Places(unittest.TestCase):
    def test_scratch_folders_stay_off_the_memory_disk(self):
        with tempfile.TemporaryDirectory(dir=areas.cache("agent-tmp/factory")) as cache, \
                mock.patch.dict(os.environ, {"XDG_CACHE_HOME": cache, "TMPDIR": "/tmp/x"}), places.scratch("a-") as folder:
            self.assertEqual(Path(folder).parent, Path(cache, "in-the-loop/writer-tmp"))


class Refusals(unittest.TestCase):
    def test_an_areas_own_no_ends_a_command_like_the_commands_own(self):
        calls, said = [], io.StringIO()
        with mock.patch.dict(run.TABLE, clear=True):
            @run.command("thing show")
            def show():
                """Show it."""
                raise refs.WriterError("not now")
            code = run.run(["thing", "show"], record=calls.append, err=lambda line: print(line, file=said))
        self.assertEqual((code, said.getvalue(), calls[0]["code"]), (run.NO, "factory thing show: not now\n", run.NO))


if __name__ == "__main__":
    unittest.main()
