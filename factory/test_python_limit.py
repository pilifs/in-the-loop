"""The memory limit for agents' own Python scripts, without a scope, a client or a real home folder.

What needs those is tried by `python3 -B -m factory.services.rehearse_python_limit`.
"""
import contextlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base import pairing  # noqa: E402
from factory.base.problem import Problem  # noqa: E402
from factory.services import python_limit as limit, python_limit_start as start  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

INK, JET, AXE = (start.digest(*who) for who in (("claude", "c-ink"), ("claude", "c-jet"), ("codex", "t-axe")))
WINDOW, OTHER = "/app/tmux-spawn-1.scope", "/app/tmux-spawn-2.scope"


class Crash(BaseException):
    """The switch is stopped here, as by a kill."""


@contextlib.contextmanager
def crash_after(steps):
    left = [steps]

    def counted(real):
        def step(*args, **kwargs):
            if not left[0]:
                raise Crash
            left[0] -= 1
            return real(*args, **kwargs)
        return step
    with (mock.patch.object(Path, "replace", counted(Path.replace)), mock.patch.object(Path, "unlink", counted(Path.unlink)),
          mock.patch.object(Path, "mkdir", counted(Path.mkdir)), mock.patch.object(Path, "write_text", counted(Path.write_text)),
          mock.patch.object(limit.os, "rmdir", counted(os.rmdir))):
        yield left


class Files(unittest.TestCase):
    def home(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return limit.Switch(Path(folder.name).resolve())

    def files(self, switch):
        """Everything under the home folder but the folder of the record."""
        return {str(p.relative_to(switch.home)): p.read_text() if p.is_file() else None for p in switch.home.rglob("*")
                if not switch.folder.is_relative_to(p)}

    def test_each_agent_is_switched_by_itself_and_somebody_elses_files_stay(self):
        switch = self.home()
        switch.site.mkdir(parents=True)
        for name in ("usercustomize.py", "theirs.pth"):
            (switch.site / name).write_text("# theirs\n")
        before = self.files(switch)
        switch.on("INK", INK)
        switch.on("AXE", AXE)
        self.assertEqual({n: d for n, (d, _) in switch.agents().items()}, {"INK": INK, "AXE": AXE})
        self.assertEqual(switch.installed(), "yes")
        switch.on("INK", JET)  # its conversation has changed
        self.assertTrue(switch.off("AXE"))
        self.assertEqual((switch.agents()["INK"][0], switch.installed()), (JET, "yes"))
        self.assertFalse(switch.off("AXE"))
        self.assertEqual(switch.installed(), "yes")
        switch.module.write_text("# an older version\n")
        self.assertEqual(switch.installed(), "older")
        self.assertTrue(switch.off("INK"))
        self.assertEqual((self.files(switch), switch.installed()), (before, "no"))

    def test_after_a_crash_at_any_step_nothing_breaks_and_off_leaves_no_file(self):
        for crashing, first in (("on", lambda s: None), ("off", lambda s: s.on("INK", INK))):
            for steps in range(60):
                switch = self.home()
                before = self.files(switch)
                first(switch)
                with crash_after(steps) as left:
                    try:
                        switch.on("INK", INK) if crashing == "on" else switch.off("INK")
                        done = True
                    except Crash:
                        done = False
                if switch.line.exists():  # a Python that starts now finds all it needs
                    self.assertTrue(switch.module.exists() and switch.list.exists(), (crashing, steps))
                if steps % 2:
                    switch.on("INK", INK)
                    self.assertEqual((switch.installed(), list(switch.agents())), ("yes", ["INK"]))
                switch.off("INK")
                self.assertEqual(self.files(switch), before, (crashing, steps))
                if done:
                    break
            self.assertTrue(done and left[0] >= 0 and steps > 5, (crashing, steps))

    @cost("tool")
    def test_the_line_loads_the_copy_only_for_a_program_with_an_agents_mark(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / f"{limit.MODULE}.py").write_text("def start():\n    print('asked')\n")
            for environment, said in (({}, ""), *(({name: "x"}, "asked\n") for name in limit.NAMES)):
                ran = subprocess.run([sys.executable, "-ISc", f"import sys; sys.path.insert(0, {folder!r})\n" + limit.LINE], env=environment,
                                     capture_output=True, text=True)
                self.assertEqual((ran.stdout, ran.stderr, ran.returncode), (said, "", 0), environment)
            (Path(folder) / f"{limit.MODULE}.py").unlink()
            with mock.patch.dict(os.environ, {limit.NAMES[0]: "x"}):
                exec(limit.LINE)  # without the copy nothing happens


class Whose(unittest.TestCase):
    """Whether a script is a listed agent's own, on made-up processes."""

    def ask(self, *above, mark=None, near=(), call=("python3", "x.py"), listed=(INK, AXE)):
        """ABOVE: the processes over the script (100), nearest first: name, the marks it was started with, what it has open, its scope."""
        def row(name, marks, held=(), scope=WINDOW):
            return name, marks, held, scope
        rows = {100: row("python3", mark or {}), **{101 + i: row(*one) for i, one in enumerate(above)}, **{200 + i: row(*one) for i, one in enumerate(near)}}
        parents = {pid: pid + 1 if pid + 1 in rows and pid < 200 else 1 for pid in rows}
        with (mock.patch.object(start, "stat", lambda pid: (parents[int(pid)], "0")), mock.patch.object(start, "name_of", lambda pid: rows[int(pid)][0]),
              mock.patch.object(start, "group", lambda pid: rows[int(pid)][3] if int(pid) in rows else "/init.scope"),
              mock.patch.object(start, "words", lambda pid, what: list(call) if int(pid) == 100 else rows[int(pid)][1].get("call", ["client"])),
              mock.patch.object(start, "environment_of", lambda pid: rows[int(pid)][1]), mock.patch.object(start, "listed", lambda: dict.fromkeys(listed, "")),
              mock.patch.object(start, "conversations", lambda client, pid: rows[int(pid)][2]),
              mock.patch.object(start, "read", lambda *path: "\n".join(map(str, rows)))):
            return start.verdict(100, rows[100][1])

    def test_the_nearest_client_decides_by_what_it_has_open(self):
        ink, axe = {"CLAUDE_CODE_SESSION_ID": "c-ink", "CLAUDE_PID": "102"}, {"CODEX_SESSION_ID": "t-axe", "CODEX_THREAD_ID": "t-axe-helper"}
        shell, claude, codex = ("bash", ink), ("claude", {}, {"c-ink"}), ("codex", {"call": ["codex", "app-server"]}, {"t-axe", "t-inr"})
        own, not_its, unproven = start.LIMITED, start.NOT_ITS_OWN, start.UNPROVEN
        for expected, why, above, more in (
                (own, "a command of Claude", (shell, claude), {"mark": ink}),
                (own, "a command on the shared Codex service, also of a helper of that conversation", (("bash", axe), codex), {"mark": axe}),
                (own, "the client started it without a shell", (claude,), {"mark": ink}),
                (unproven, "the conversation was cleared since", (shell, ("claude", {}, {"c-new"})), {"mark": ink}),
                (unproven, "the service doesn't hold it", (("bash", axe), ("codex", {}, {"t-inr"})), {"mark": axe}),
                (unproven, "the mark was changed below the client", (("bash", {"CODEX_THREAD_ID": "t-inr"}), codex), {"mark": axe}),
                (not_its, "another agent that this one started", (("bash", {"CODEX_THREAD_ID": "t-new"}), ("codex", {}, {"t-new"}), shell, claude),
                 {"mark": {**ink, "CODEX_THREAD_ID": "t-new"}}),
                (not_its, "a tool server that Claude keeps", (("npm", {"CLAUDE_CODE_SESSION_ID": "c-ink"}), claude), {"mark": {"CLAUDE_CODE_SESSION_ID": "c-ink"}}),
                (not_its, "the job runner", (shell, claude), {"mark": ink, "call": ("python3", "/x/jobs/pipeline.py", "run", "--watch")}),
                (own, "another command of the job tool", (shell, claude), {"mark": ink, "call": ("python3", "jobs/pipeline.py", "status")}),
                (own, "its shell has ended", (), {"mark": ink, "near": (claude,)}),
                (unproven, "its shell has ended, on the shared service", (), {"mark": axe, "near": (codex,)}),
                (unproven, "its shell has ended, and two clients share the window", (), {"mark": ink, "near": (claude, ("codex", {}, {"t"}))}),
                (unproven, "nobody above it and nobody near", (), {"mark": ink})):
            with self.subTest(why):
                self.assertEqual(self.ask(*above, **more), expected)

    def test_the_digest_is_the_one_in_the_journal(self):
        for client in start.MARKS:
            self.assertEqual("pairs/session/" + start.digest(client, "0199-ab"), pairing.session({"kind": "agent", "client": client, "id": "0199-ab"}))

    def test_a_reused_process_number_proves_no_conversation(self):
        with tempfile.TemporaryDirectory() as home:
            kept = Path(home, ".claude/sessions", f"{os.getpid()}.json")
            kept.parent.mkdir(parents=True)
            for began, found in ((start.stat(os.getpid())[1], {"c-ink"}), ("1", set())):
                kept.write_text(json.dumps({"pid": os.getpid(), "procStart": began, "sessionId": "c-ink"}))
                self.assertEqual(start.conversations("claude", os.getpid(), home), found)


class Start(unittest.TestCase):
    """The step before the script. Whatever happens in it, it returns, and the script runs."""

    def go(self, helper, *, limited=False, group=WINDOW, environment=None):
        with (tempfile.TemporaryDirectory() as folder, mock.patch.object(start, "FOLDER", folder), mock.patch.object(start, "group", lambda pid="self": group),
              mock.patch.object(start, "limited", lambda: limited), mock.patch.object(start, "spawn", mock.Mock(side_effect=helper)) as spawn,
              mock.patch.object(start, "warn") as warn, mock.patch.dict(os.environ, environment or {"CLAUDE_CODE_SESSION_ID": "c-ink"}, clear=True)):
            Path(folder, "agents").write_text(f"{INK} INK 5\n")
            start.start()
            ledger = Path(folder, "starts")
            return spawn.call_count, [c.args for c in warn.call_args_list], os.environ.get(start.DECIDED), ledger.read_text().split()[1:3] if ledger.exists() else None

    def test_a_script_without_its_limit_goes_on_with_one_warning_and_what_it_starts_does_not_ask_again(self):
        for helper, code in ((OSError("no such file"), None), ([start.NO_SCOPE], start.NO_SCOPE), ([start.TOO_SLOW], start.TOO_SLOW), ([1], 1), ([None], None),
                             ([start.LIMITED], start.WRONG_SCOPE)):
            with self.subTest(code):
                self.assertEqual(self.go(helper), (1, [(start.WHY.get(code, "the helper failed"), "INK")], INK, [INK, str(code)]))
        self.assertEqual(self.go([start.NOT_ITS_OWN]), (1, [], INK, [INK, str(start.NOT_ITS_OWN)]))
        self.assertEqual(self.go([], environment={"CLAUDE_CODE_SESSION_ID": "c-ink", start.DECIDED: INK})[:2], (0, []))

    def test_only_a_listed_agents_script_in_a_windows_scope_asks(self):
        for more in ({"environment": {"CLAUDE_CODE_SESSION_ID": "c-jet"}}, {"environment": {"PATH": ""}}, {"group": "/app/run-1.scope"}, {"group": f"/app/{start.UNIT}1.scope"}):
            self.assertEqual(self.go([], **more), (0, [], None, None), more)


class Report(unittest.TestCase):
    def test_protected_needs_a_script_that_got_its_limit_since_the_switch(self):
        with tempfile.TemporaryDirectory() as home:
            switch = limit.Switch(Path(home).resolve())
            with mock.patch.object(limit.time, "time", lambda: 1000):
                switch.on("INK", INK)
            unit = start.UNIT + "0" * 24 + ".scope"

            def say(*codes, now=INK, loads=True, at=1100):
                (switch.folder / "starts").write_text("".join(f"{at} {INK} {code} {unit} 60\n" for code in codes))
                with (mock.patch.object(limit, "clients", lambda home: {}), mock.patch.object(limit, "scopes", lambda: {unit: 3 << 30}),
                      mock.patch.object(limit, "stopped", lambda since: {unit}), mock.patch.object(limit, "loads", lambda home: loads)):
                    return limit.report(limit.look(switch, 1200, {"INK": now}.get), 1200)
            self.assertEqual(say(0, 0)[1:4], ["INK  protected  (not running now)", "    since 3 min: 2 with the limit, the last 1 min ago; stopped at the limit: 1",
                                              "    now: 1 with the limit, the largest 3.0 GiB; 0 Python programs without"])
            for lines, word in ((say(0, at=900), "not proven yet"), (say(0, 5), "NOT CONFIRMED"), (say(0, None), "NOT CONFIRMED"), (say(0, now=JET), "NOT PROTECTED"),
                                (say(0, loads=False), "NOT PROTECTED"), (say(0, 3), "INK  protected")):
                self.assertIn(word, lines[1])
            switch.off("INK")
            self.assertEqual(limit.report({"agents": [], "installed": "no"}, 0), ["The memory limit is off for every agent."])


class Command(unittest.TestCase):
    def test_only_a_person_switches_and_only_a_known_agent_that_is_no_watcher(self):
        values = {"pairs/owner/INK": "pairs/session/" + INK, "pairs/active/INK": "a", "pairs/owner/wat": "pairs/session/" + JET, "pairs/active/wat": "b"}
        work = SimpleNamespace(value=lambda name: (values.get(name), 1),
                               show=lambda row: {"event": {"kind": "PairAssigned", "data": {"role": {"a": "worker", "b": "watcher"}[row]}}})
        with tempfile.TemporaryDirectory() as home:
            switch = limit.Switch(Path(home).resolve())
            with mock.patch.object(limit.person, "at_terminal", lambda: False), self.assertRaisesRegex(Problem, "only a person"):
                limit.main(["on", "INK"], switch, work)
            with (mock.patch.object(limit.person, "at_terminal", lambda: True), mock.patch.object(limit.person, "actor", lambda: {"kind": "person", "known": "terminal"}),
                  mock.patch.object(limit.subprocess, "run"), mock.patch.object(limit, "clients", lambda home: {}), mock.patch.object(limit, "loads") as loads):
                for name, why in (("wat", "job queue"), ("nobody", "knows no agent")):
                    with self.assertRaisesRegex(Problem, why):
                        limit.main(["on", name], switch, work)
                loads.return_value = False
                with self.assertRaisesRegex(Problem, "taken back"):
                    limit.main(["on", "INK"], switch, work)
                self.assertEqual((switch.agents(), switch.installed()), ({}, "no"))
                loads.return_value = True
                self.assertIn("is on", limit.main(["on", "INK"], switch, work)[0])
                self.assertEqual(switch.agents()["INK"][0], INK)
                self.assertIn("off for every agent", " ".join(limit.main(["off", "INK"], switch, work)))


if __name__ == "__main__":
    unittest.main()
