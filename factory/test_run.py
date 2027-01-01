"""What every command keeps to, on commands made up for the test and on the real table."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import calls, commands, run  # noqa: E402,F401
from factory.run import CHANGE, PERSON, Answer, Refused  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


NEW = ("result hold", "result answer", "result check", "upstream", "upstream show", "parity show", "dark show", "dark explain")
NEW += ("store", "store status", "store init", "store ingest", "store actions", "store changes")
NEW += ("store result", "store compare", "store rebuild")
NEW += ("store open",)
NEW += ("store now",)
NEW += ("redaction", "redaction list", "redaction show", "redaction impact")
NEW += ("store pairs", "store pairs-access", "store serve-pairs")
NEW += ("test", "test failures", "test escapes", "test strategy", "test guards", "test compare", "test named", "test added")
NEW += ("test handoff", "test sessions", "test pin-session")
NEW += ("change explain", "change callers")
NEW += ("memory-limit", "lint", "tools", "tools show", "tools install", "tools sync", "tools upgrade", "tools rollback", "tools plugin")
NEW += ("scripts", "scripts run")

PAIR_COMMANDS = ("pairs", "pairs desk", "pairs changes", "pairs updates", "pairs join", "pairs leave", "pairs check", "pairs inbox", "pairs decide", "pairs withdraw",
                 "pairs status", "pairs sync", "pairs close", "pairs finish", "pairs briefing", "pairs collect", "pairs receive", "pairs mailbox",
                 "pairs merge-mode", "pairs merge-watch")
DISPATCH_COMMANDS = ("dispatch", "dispatch list", "dispatch send", "dispatch group", "dispatch show", "dispatch overview", "dispatch draft", "dispatch withdraw", "dispatch status", "dispatch inbox", "dispatch wait",
                     "dispatch read", "dispatch ack", "dispatch relay", "dispatch relayed", "dispatch example", "dispatch demo")
DISPATCH_COMMANDS += ("dispatch release", "dispatch holds", "dispatch ready", "dispatch window")
DISPATCH_COMMANDS += ("dispatch decisions", "dispatch park", "dispatch resume")


class MadeUp(unittest.TestCase):
    def setUp(self):
        table = mock.patch.dict(run.TABLE, clear=True)
        table.start()
        self.addCleanup(table.stop)
        self.kept, self.asked = [], []

        @run.command("thing show", replaces=["old.py status"])
        def show(name, *more, deep=False, last=5, since=None):
            """One thing.

            And more about it."""
            self.asked.append((name, more, deep, last, since))
            if name == "secret-name":
                raise Refused("no such thing", next="thing list")
            return Answer([f"line {n}" for n in range(last)], {"name": name}, next="thing list")

        @run.command("thing list")
        def listing():
            """All things."""
            return Answer(["a long text"] * 40, whole=True)

        @run.command("thing allow", PERSON, person="python3 old.py allow NAME")
        def allow(name):
            """Allow it."""
            self.fail("a person's command ran")

        @run.command("thing change", CHANGE)
        def change(*, why, m: "TEXT" = (), from_: "REV" = None):
            """Change it."""
            self.asked.append((why, m, from_))
            return Answer([why], code=run.LATER)

    def ask(self, *words):
        out, err = [], []
        code = run.run(list(words), record=self.kept.append, out=out.append, err=err.append)
        return code, "\n".join(out), "\n".join(err)

    def test_words_become_arguments_as_the_function_declares_them(self):
        self.assertEqual(self.ask("thing", "show", "x", "y", "z", "--deep", "--last", "2", "--since=now")[0], 0)
        self.ask("thing", "change", "--why", "w", "-m", "a b", "-m", "c", "--from", "r")
        self.assertEqual(self.asked, [("x", ("y", "z"), True, 2, "now"), ("w", ["a b", "c"], "r")])
        for wrong in (["thing", "show"], ["thing", "show", "x", "--dep"], ["thing", "show", "x", "--last", "two"], ["thing", "change"]):
            code, out, err = self.ask(*wrong)
            self.assertEqual((code, out), (2, ""), wrong)
            self.assertIn("\nuse: python3 factory thing ", err)
        self.assertEqual(len(self.asked), 2)

    def test_an_answer_is_short_unless_all_of_it_is_asked_for_or_it_is_a_text(self):
        code, out, _ = self.ask("thing", "show", "x", "--last", "20")
        self.assertEqual(out.splitlines()[-3:], ["line 14", "... 5 more lines with --full", "next: python3 factory thing list"])
        self.assertEqual(len(self.ask("thing", "show", "x", "--last", "20", "--full")[1].splitlines()), 21)
        self.assertEqual(json.loads(self.ask("--json", "thing", "show", "x")[1]), {"name": "x"})
        self.assertEqual(len(self.ask("thing", "list")[1].splitlines()), 40)

    def test_a_no_is_said_in_words_and_with_its_own_code(self):
        self.assertEqual(self.ask("thing", "show", "secret-name"), (1, "", "factory thing show: no such thing\nnext: python3 factory thing list"))
        self.assertEqual(self.ask("thing", "change", "--why", "busy")[:2], (3, "busy"))
        code, out, err = self.ask("thing", "allow", "x")
        self.assertEqual((code, out), (4, ""))
        self.assertIn("python3 old.py allow NAME", err)
        self.assertEqual(self.ask("thing", "shwo"), (2, "", "factory: no command `thing shwo`. There is: thing show, thing list, thing allow, thing change"))
        self.assertEqual(self.ask("nothing")[2], "factory: no command `nothing`. There is: thing")

    def test_ctrl_c_ends_a_command_that_keeps_answering_without_a_traceback(self):
        ended = []

        @run.command("thing follow")
        def follow():
            """All things to come."""
            def pages():
                try:
                    yield Answer(["one"])
                    raise KeyboardInterrupt
                finally:
                    ended.append(True)
            return pages()

        @run.command("thing once")
        def once():
            """One thing, slowly."""
            raise KeyboardInterrupt

        self.assertEqual(self.ask("thing", "follow"), (run.STOPPED, "one", ""))
        self.assertEqual((ended, self.kept[-1]["code"]), ([True], run.STOPPED))
        self.assertRaises(KeyboardInterrupt, self.ask, "thing", "once")

    def test_the_line_kept_of_a_call_holds_no_argument_and_no_answer(self):
        self.ask("thing", "show", "secret-name")
        self.ask("thing", "show", "x")
        self.assertEqual([(c["command"], c["code"], c["characters"] > 0) for c in self.kept], [("thing show", 1, False), ("thing show", 0, True)])
        self.assertEqual({key for c in self.kept for key in c}, {"command", "seconds", "code", "characters"})
        with tempfile.TemporaryDirectory() as state, mock.patch.dict(os.environ, {"XDG_STATE_HOME": state, "CODEX_THREAD_ID": "t"}, clear=True):
            calls.keep(self.kept[0])
            file, = Path(state).rglob("*.jsonl")
            self.assertEqual({k: v for k, v in json.loads(file.read_text()).items() if k != "at"}, {"client": "codex", **self.kept[0]})
            os.environ["XDG_STATE_HOME"] = str(file)    # no folder can be made there
            calls.keep(self.kept[0])

    def test_help_says_what_the_function_says(self):
        code, out, _ = self.ask("thing", "show", "--help")
        self.assertEqual((code, out.splitlines()[0]), (0, "python3 factory thing show NAME [MORE ...] [--deep] [--last LAST] [--since SINCE]"))
        self.assertIn("And more about it.", out)
        self.assertIn("Answers for: old.py status", out)
        self.assertIn("thing change --why WHY [-m TEXT ...] [--from REV]", self.ask("thing", "change", "-h")[1])
        self.assertIn("\n  thing show NAME [MORE ...]     One thing.", self.ask()[1])
        self.assertEqual((self.asked, self.kept), ([], []))


class TheTable(unittest.TestCase):
    # guards: esc-04c76833ce8648e490efab033909cc8b
    def test_every_command_explains_itself_and_a_persons_never_runs(self):
        for name, entry in run.TABLE.items():
            with self.subTest(name):
                self.assertRegex(entry.summary, r"^[A-Z].{8,95}\.$")
                self.assertLessEqual(len(name.split()), 2)
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(run.run([*name.split(), "--help"]), 0)
                self.assertTrue(out.getvalue().startswith(f"python3 factory {name}"))
                if entry.kind == PERSON:
                    self.assertTrue(entry.person)
                    self.assertEqual(run.run([*name.split(), "x"], err=lambda _: None), run.PERSONS)
                else:
                    self.assertEqual(bool(entry.replaces), name not in NEW + PAIR_COMMANDS + DISPATCH_COMMANDS)    # nothing older did these
        self.assertLess(len(run.overview()), 60)
        pairs = "\n".join(run.explain(run.TABLE["pairs"]))
        full = "\n".join(run.overview(full=True))
        for name in PAIR_COMMANDS:
            self.assertIn(name, pairs)
            self.assertIn(name, full)
        self.assertNotIn("pairs join", "\n".join(run.overview()))

    @cost("tool")
    def test_a_reader_that_already_closed_the_pipe_is_done(self):
        read, write = os.pipe()
        os.close(read)
        with os.fdopen(write, "wb") as out:
            result = subprocess.run([sys.executable, "factory", "--help"], cwd=Path(__file__).resolve().parents[1],
                                    stdout=out, stderr=subprocess.PIPE)
        self.assertEqual((result.returncode, result.stderr), (0, b""))


if __name__ == "__main__":
    unittest.main()
