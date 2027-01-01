"""The commands that still ask an older tool: which words it gets, whether it knows them, and what its exit code means here."""
import argparse
import contextlib
import io
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import areas, commands, run  # noqa: E402,F401
from factory.base.problem import Problem  # noqa: E402
from factory.commands import changes, jobs, queue, runs, tests  # noqa: E402

QUEUE, RUNS, JOBS, TESTS, SYNC = "llm-dlc/tools/brief_queue.py", "llm-dlc/tools/single_run.py", "jobs/pipeline.py", "lib/tools/test_costs.py", "llm-dlc/tools/sync.py"
ASKED = {
    "queue next": (QUEUE, "next"),
    "queue next --finished r": (QUEUE, "next --finished r"),
    "queue hold --reason why": (QUEUE, "hold --reason why"),
    "queue hold b --reason why": (QUEUE, "hold b --reason why"),
    "queue resume": (QUEUE, "resume"),
    "run wait a": (RUNS, "wait a --timeout 3300"),
    "run answer a stop --question 1.4 --reason done": (RUNS, "answer a stop --question 1.4 --reason done --confidence high"),
    "run answer a stop --reason done": (RUNS, "answer a stop --reason done --confidence high"),
    "job submit m.json --dry-run": (JOBS, "submit --manifest m.json --dry-run"),
    "job wait i j --timeout 9": (JOBS, "wait --collected i j --timeout 9"),
    "job wait --batch b": (JOBS, "wait --batch b --timeout 540"),
    "test run": (TESTS, "run --changed"),
    "test run --from abc --slow": (TESTS, "run --changed --from abc --slow"),
    "test run --case s/c --mode both --dry-run": (TESTS, "run --case s/c --mode both --dry-run"),
    "test run --strategy s --mode fixture --quick-only --dry-run": (TESTS, "run --strategy s --mode fixture --quick-only --dry-run"),
    "change land abc": (SYNC, "writer land-candidate abc --prepare-on-conflict"),
    "change preview abc": (SYNC, "writer land-candidate abc --dry-run"),
}


class Understood(Exception):
    pass


def only_read(path, words):
    """Let the tool read its command line, and nothing more."""
    read = argparse.ArgumentParser.parse_args

    def then_stop(self, *args, **kwargs):
        read(self, *args, **kwargs)
        raise Understood
    with mock.patch.object(argparse.ArgumentParser, "parse_args", then_stop):
        if path == SYNC:
            areas.load("factory.older.sync")
            areas.load("factory.older.sync_commands.writer").run(None, words[1:])
        else:
            areas.load(Path(path).stem).main(words)


class OlderTools(unittest.TestCase):
    def ask(self, line, code=0, text="{}"):
        asked = []

        def tool(path, *words, **how):
            if "--dry-run" in words and path == SYNC:
                self.assertEqual(how.get("root"), Path("/watcher"))
            asked.append((path, list(words)))
            return areas.Said(code, text, Path("/l"))
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(areas.load("factory.briefs.queue_state"), "watcher_root", return_value=Path("/watcher")))
            for module in (changes, jobs, queue, runs, tests):
                stack.enter_context(mock.patch.object(module, "tool", tool))
            return run.run(line.split(), out=lambda _: None, err=lambda _: None), asked

    def test_every_command_gives_its_tool_words_that_the_tool_knows(self):
        for line, (path, words) in ASKED.items():
            with self.subTest(line):
                self.assertEqual(self.ask(line)[1], [(path, words.split())])
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(Understood):
                    only_read(path, words.split())

    def test_test_add_reuses_the_estimate_then_tags_only_the_named_files(self):
        files = ["jobs/test_view.py", "lib/src/module.rs", "engine/cli/src/module.rs"]
        code, asked = self.ask("test add " + " ".join(files))
        self.assertEqual(code, run.DONE)
        self.assertEqual(asked, [(TESTS, ["estimate", "--reuse"]), (TESTS, ["tag", *files])])
        for path, words in asked:
            with self.subTest(words), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(Understood):
                only_read(path, words)

    def test_what_is_asked_wrongly_reaches_no_tool(self):
        for line in ("queue hold", "run answer a stop", "job wait", "job wait j --batch b", "test add", "test add jobs/pipeline.py", "change commit"):
            self.assertEqual(self.ask(line), (run.WRONG, []), line)
        state = areas.load("factory.briefs.queue_state")
        with (mock.patch.object(state, "watcher_root", side_effect=state.Problem("no watcher")),
              mock.patch.object(changes, "tool") as tool, self.assertRaisesRegex(Problem, "no watcher")):
            changes.preview("abc")
        tool.assert_not_called()

    def test_too_early_is_not_a_failure(self):
        waits = {0: 0, 3: 3, 5: 3, 4: 1}
        for line, codes in {"job wait j": waits, "job wait --batch b": waits,
                            "run wait a": {0: 0, 3: 3, 1: 1}, "queue next": {0: 0, 3: 1}}.items():
            self.assertEqual({code: self.ask(line, code)[0] for code in codes}, codes, line)
        self.assertIn("blocked or invalid rows", run.TABLE["job wait"].text)

    def test_a_long_answer_that_its_caller_needs_is_given_whole(self):
        said = areas.whole(areas.Said(0, '{\n "kind": "ended"\n}\n', Path("/l")))
        self.assertEqual((said.data, said.lines, said.whole), ({"kind": "ended"}, ["{", ' "kind": "ended"', "}"], True))


class Asking(unittest.TestCase):
    def test_all_a_tool_prints_is_kept_and_only_the_newest_answers_stay(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"XDG_CACHE_HOME": tmp}), mock.patch.object(areas, "KEPT", 1):
            os.environ.pop("TMPDIR", None)

            def ran(words, **how):
                Path(tmp, "asked").write_text(f"{words[1:]} {how['env']['TMPDIR']}")
                how["stdout"].write("a\n\nb\n")
                if words[-1] == "long":
                    how["stdout"].flush()
                    os.utime(how["stdout"].fileno(), (1, 1))
                    areas.tool("x/thing.py", "other")
                    areas.tool("x/thing.py", "another")
                return mock.Mock(returncode=3)
            with mock.patch.object(areas.subprocess, "run", ran):
                active = areas.tool("x/thing.py", "long")
                self.assertEqual((active.text, active.log.read_text()), ("a\n\nb\n", "a\n\nb\n"))
                said = [areas.tool("x/thing.py", "do", "it") for _ in range(3)][-1]
                self.assertFalse(active.log.exists())
            self.assertEqual((said.code, said.end(1)), (3, ["  b", f"  all it said: {said.log}"]))
            self.assertEqual(Path(tmp, "asked").read_text(), f"{[str(areas.ROOT / 'x/thing.py'), 'do', 'it']} {tmp}/in-the-loop/agent-tmp/factory")
            self.assertEqual(len(list(Path(tmp).rglob("*.log"))), 2)


if __name__ == "__main__":
    unittest.main()
