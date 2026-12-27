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
from factory import run  # noqa: E402
from factory.base import pairing  # noqa: E402
from factory.base.problem import Problem  # noqa: E402
from factory.commands.memory_limit import memory_limit  # noqa: E402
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
        self.assertEqual(switch.off("AXE"), (True, []))
        self.assertEqual((switch.agents()["INK"][0], switch.installed()), (JET, "yes"))
        self.assertEqual(switch.off("AXE"), (False, []))
        self.assertEqual(switch.installed(), "yes")
        switch.copy("# an older version\n")
        self.assertEqual(switch.installed(), "older")
        self.assertEqual(switch.off("INK"), (True, []))
        self.assertEqual((self.files(switch), switch.installed()), (before, "no"))

    def test_a_file_that_is_not_ours_or_was_changed_is_never_replaced_or_removed(self):
        for foreign in ("line", "module"):
            switch = self.home()
            switch.site.mkdir(parents=True)
            getattr(switch, foreign).write_text("# theirs\n")
            before = self.files(switch)
            self.assertEqual(switch.off("unused"), (False, []))
            self.assertFalse(switch.folder.exists(), "off without an earlier on leaves no trace")
            with self.assertRaisesRegex(Problem, "not from this command"):
                switch.on("INK", INK)
            self.assertEqual((switch.off("INK"), self.files(switch)), ((False, []), before))
        switch = self.home()
        switch.on("INK", INK)
        switch.line.write_text(limit.LINE + "# and theirs\n")
        self.assertEqual(switch.installed(), "no")
        self.assertEqual(switch.off("INK"), (True, [str(switch.line)]))
        self.assertEqual((switch.line.exists(), switch.module.exists(), switch.agents()), (True, False, {}))
        for way in ("a link to the folder", ".local", ".local/lib", ".local/state", "a link to the file"):
            switch, elsewhere = self.home(), self.home().home
            if way == "a link to the folder":
                switch.site.parent.mkdir(parents=True)
                switch.site.symlink_to(elsewhere)
            elif way.startswith("."):  # the folder isn't there yet, and one above it leads elsewhere
                (switch.home / way).parent.mkdir(exist_ok=True)
                (switch.home / way).symlink_to(elsewhere)
            else:
                switch.site.mkdir(parents=True)
                (elsewhere / "x").write_text(limit.LINE)
                switch.line.symlink_to(elsewhere / "x")
            kept = {p.name: p.read_text() for p in elsewhere.iterdir()}
            with self.assertRaises(Problem, msg=way):
                switch.on("INK", INK)
            self.assertEqual({p.name: p.read_text() for p in elsewhere.iterdir()}, kept, way)

    def test_after_a_crash_at_any_step_nothing_breaks_and_off_leaves_no_file(self):
        for crashing, first in (("on", lambda s: None), ("off", lambda s: s.on("INK", INK))):
            for steps in range(80):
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

    def ask(self, *above, mark=None, near=(), call=("/x/x.py",), listed=(INK, AXE)):
        """ABOVE: the processes over the script (100), nearest first: name, the marks it was started with, what it has open, its scope."""
        def row(name, marks, held=(), scope=WINDOW):
            return name, marks, held, scope
        rows = {100: row("python3", mark or {}), **{101 + i: row(*one) for i, one in enumerate(above)}, **{200 + i: row(*one) for i, one in enumerate(near)}}
        parents = {pid: pid + 1 if pid + 1 in rows and pid < 200 else 1 for pid in rows}
        with (mock.patch.object(start, "stat", lambda pid: (parents[int(pid)], "0")), mock.patch.object(start, "name_of", lambda pid: rows[int(pid)][0]),
              mock.patch.object(start, "group", lambda pid: rows[int(pid)][3] if int(pid) in rows else "/init.scope"),
              mock.patch.object(start, "program", lambda pid: list(call)),
              mock.patch.object(start, "words", lambda pid, what: rows[int(pid)][1].get("call", ["client"])),
              mock.patch.object(start, "environment_of", lambda pid: rows[int(pid)][1]), mock.patch.object(start, "listed", lambda: dict.fromkeys(listed, "")),
              mock.patch.object(start, "conversations", lambda client, pid: rows[int(pid)][2]),
              mock.patch.object(start, "read", lambda *path: "\n".join(map(str, rows)))):
            return start.verdict(100, rows[100][1])

    def test_the_nearest_client_decides_by_what_it_has_open(self):
        ink, axe = {"CLAUDE_CODE_SESSION_ID": "c-ink", "CLAUDE_PID": "102"}, {"CODEX_SESSION_ID": "t-axe", "CODEX_THREAD_ID": "t-axe-helper"}
        shell, claude, codex = ("bash", ink), ("claude", {}, {"c-ink"}), ("codex", {"call": ["codex", "app-server"]}, {"t-axe", "t-axe-helper", "t-inr"})
        own, not_its, unproven = start.LIMITED, start.NOT_ITS_OWN, start.UNPROVEN
        for expected, why, above, more in (
                (own, "a command of Claude", (shell, claude), {"mark": ink}),
                (own, "a command of a helper conversation on the shared Codex service, which holds both", (("bash", axe), codex), {"mark": axe}),
                (unproven, "a helper's command that says it is the conversation itself", (("bash", axe), codex), {"mark": {**axe, "CODEX_THREAD_ID": "t-axe"}}),
                (unproven, "the service doesn't hold the helper", (("bash", axe), ("codex", {}, {"t-axe"})), {"mark": axe}),
                (own, "the client started it without a shell", (claude,), {"mark": ink}),
                (unproven, "the conversation was cleared since", (shell, ("claude", {}, {"c-new"})), {"mark": ink}),
                (unproven, "the service doesn't hold it", (("bash", axe), ("codex", {}, {"t-inr"})), {"mark": axe}),
                (unproven, "the mark was changed below the client", (("bash", {"CODEX_THREAD_ID": "t-inr"}), codex), {"mark": axe}),
                (own, "a listed agent that another listed one started: the nearest counts", (("bash", {**ink, **axe}), codex, shell, claude), {"mark": {**axe, "CLAUDE_CODE_SESSION_ID": "c-ink"}}),
                (not_its, "another agent that this one started", (("bash", {"CODEX_THREAD_ID": "t-new"}), ("codex", {}, {"t-new"}), shell, claude),
                 {"mark": {**ink, "CODEX_THREAD_ID": "t-new"}}),
                (not_its, "a tool server that Claude keeps", (("npm", {"CLAUDE_CODE_SESSION_ID": "c-ink"}), claude), {"mark": {"CLAUDE_CODE_SESSION_ID": "c-ink"}}),
                (not_its, "the job runner", (shell, claude), {"mark": ink, "call": ("/x/jobs/pipeline.py", "run", "--watch")}),
                (not_its, "the commit writer", (shell, claude), {"mark": ink, "call": ("/x/llm-dlc/tools/sync.py", "writer", "serve", "maintenance")}),
                (not_its, "what looks after managed runs", (shell, claude), {"mark": ink, "call": ("/x/llm-dlc/tools/single_run.py", "wait")}),
                (not_its, "started by a service", (shell, claude), {"mark": {**ink, start.SERVICE: "keeper"}}),
                (own, "another command of the job tool", (shell, claude), {"mark": ink, "call": ("/x/jobs/pipeline.py", "status", "run")}),
                (own, "a script that only names the runner", (shell, claude), {"mark": ink, "call": ("/x/x.py", "/x/jobs/pipeline.py", "run")}),
                (own, "its shell has ended", (), {"mark": ink, "near": (claude,)}),
                (unproven, "its shell has ended, on the shared service", (), {"mark": axe, "near": (codex,)}),
                (unproven, "its shell has ended, and two clients share the window", (), {"mark": ink, "near": (claude, ("codex", {}, {"t"}))}),
                (unproven, "nobody above it and nobody near", (), {"mark": ink})):
            with self.subTest(why):
                code, client = self.ask(*above, **more)
                self.assertEqual(code, expected)
                if code == own:
                    self.assertEqual(client, "claude" if more["mark"].get("CLAUDE_PID") else "codex")

    def test_a_client_itself_is_never_moved(self):
        for client in start.MARKS:
            with mock.patch.object(start, "name_of", lambda pid: client):
                self.assertEqual(start.verdict(100, {}), (start.NOT_ITS_OWN, None))

    def test_a_helper_moves_nothing_if_its_script_has_ended(self):
        parent, began = os.getppid(), start.stat(os.getppid())[1]
        with (mock.patch("signal.alarm"), mock.patch("signal.signal"), mock.patch("signal.pthread_sigmask"), mock.patch.object(start, "scope") as scope,
              mock.patch.object(start, "verdict", return_value=(start.LIMITED, "codex")) as verdict, mock.patch.object(start, "group", lambda pid: "/x")):
            for pid, ticks in ((os.getpid(), began), (parent, "1"), (2 ** 22 + 1, "1")):  # its parent now is another process, or a new one of that number
                self.assertEqual(start.attach(pid, ticks), start.UNPROVEN)
            self.assertEqual((verdict.call_count, scope.call_count), (0, 0))
            scope.side_effect = OSError("no systemd")
            self.assertEqual((start.attach(parent, began), scope.call_count), (start.NO_SCOPE + 2 * start.OF_CLIENT, 1))

    def test_the_program_is_found_behind_pythons_own_options_and_from_any_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder).resolve() / "jobs/pipeline.py"
            file.parent.mkdir()
            file.touch()
            (file.parent / "link.py").symlink_to(file)
            near = os.path.relpath(file)
            for call, found in (([str(file), "run"], [str(file), "run"]), (["-B", "-W", "ignore", "-Xdev", "-u", near, "run"], [str(file), "run"]),
                                (["-Werror", str(file.parent / "link.py"), "run"], [str(file), "run"]), (["-c", "x", str(file), "run"], []),
                                (["-Bc", "x"], []), (["-m", "factory", "now"], []), (["-", "run"], []), ([], [])):
                with mock.patch.object(start, "words", lambda pid, what: ["python3", *call]):
                    self.assertEqual(start.program(os.getpid()), found, call)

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

    def go(self, helper, *, limited=False, group=WINDOW, environment=None, first="systemd"):
        real = start.read
        with (mock.patch.object(start, "read", lambda *path: first if path == ("/proc/1/comm",) else real(*path)),
              tempfile.TemporaryDirectory() as folder, mock.patch.object(start, "FOLDER", folder), mock.patch.object(start, "group", lambda pid="self": group),
              mock.patch.object(start, "limited", mock.Mock(side_effect=limited if isinstance(limited, Exception) else None, return_value=limited)), mock.patch.object(start, "spawn", mock.Mock(side_effect=helper)) as spawn,
              mock.patch.object(start, "warn") as warn, mock.patch.dict(os.environ, environment or {"CLAUDE_CODE_SESSION_ID": "c-ink"}, clear=True)):
            Path(folder, "agents").write_text(f"{INK} INK 5\n{AXE} AXE 5\n")
            start.start()
            ledger = Path(folder, "starts")
            rows = [line.split()[1:3] for line in ledger.read_text().splitlines()] if ledger.exists() else []
            return spawn.call_count, [c.args for c in warn.call_args_list], os.environ.get(start.DECIDED), rows[0] if len(rows) == 1 else rows or None

    def test_a_script_without_its_limit_goes_on_with_one_warning_and_what_it_starts_does_not_ask_again(self):
        for helper, code in ((OSError("no such file"), None), ([start.NO_SCOPE], start.NO_SCOPE), ([start.TOO_SLOW], start.TOO_SLOW), ([1], 1), ([None], None),
                             ([start.LIMITED], start.WRONG_SCOPE)):
            with self.subTest(code):
                self.assertEqual(self.go(helper), (1, [(start.WHY.get(code, "the helper failed"), "INK")], INK, [INK, str(code)]))
        self.assertEqual(self.go([], first="bwrap"), (0, [(start.WHY[start.SANDBOX], "INK")], INK, [INK, str(start.SANDBOX)]))
        lost = self.go([start.LIMITED], limited=OSError("its limits can't be read"))
        self.assertEqual(lost, (1, [(start.WHY[start.WRONG_SCOPE], "INK")], INK, [INK, str(start.WRONG_SCOPE)]))
        with mock.patch.object(start, "OUT_OF_MEMORY", "none"):  # the limit counts, and that it isn't in the kill order is kept
            self.assertEqual(self.go([None], limited=True), (1, [], None, [INK, str(start.NO_ORDER)]))
        self.assertEqual(self.go([start.NOT_ITS_OWN]), (1, [], INK, None))
        self.assertEqual(self.go([], environment={"CLAUDE_CODE_SESSION_ID": "c-ink", start.DECIDED: INK})[:2], (0, []))

    def test_the_agent_and_the_person_are_warned_separately_and_the_person_once_a_minute(self):
        closed = OSError("closed")
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(start, "FOLDER", folder), mock.patch.object(start, "spawn") as tmux:
            with mock.patch.object(start.os, "write", side_effect=closed):
                start.warn("why", "INK")
            self.assertIn("INK: memory limit not confirmed, why", tmux.call_args.args[0][-1])
            tmux.side_effect = closed
            with mock.patch.object(start.os, "write") as output:
                start.warn("why", "INK")
                self.assertEqual((output.call_count, tmux.call_count), (1, 1), "within a minute only the agent is told")
                os.utime(Path(folder, "warned"), (1, 1))
                start.warn("why", "INK")
                self.assertEqual((output.call_count, tmux.call_count), (2, 2))
                start.warn("the list can't be read")
                self.assertEqual((output.call_count, tmux.call_count), (3, 2), "nobody to name")
                with mock.patch.object(start, "FOLDER", folder + "/gone"):
                    start.warn("why", "INK")
                self.assertEqual((output.call_count, tmux.call_count), (4, 3))

    def test_a_script_with_the_marks_of_two_listed_agents_counts_for_the_nearest(self):
        both, claude, codex = {"CLAUDE_CODE_SESSION_ID": "c-ink", "CODEX_THREAD_ID": "t-axe"}, start.OF_CLIENT, 2 * start.OF_CLIENT
        self.assertEqual(self.go([start.LIMITED + codex], limited=True, environment=both), (1, [], None, [AXE, "0"]))
        self.assertEqual(self.go([start.LIMITED + claude], limited=True, environment=both), (1, [], None, [INK, "0"]))
        self.assertEqual(self.go([start.NO_SCOPE + codex], environment=both), (1, [(start.WHY[start.NO_SCOPE], "AXE")], f"{INK},{AXE}", [AXE, str(start.NO_SCOPE)]))
        self.assertEqual(self.go([None], limited=True, environment=both), (1, [], None, None), "credited to nobody")
        self.assertEqual(self.go([start.UNPROVEN], environment=both),
                         (1, [(start.WHY[start.UNPROVEN], "INK or AXE")], f"{INK},{AXE}", [[INK, str(start.UNPROVEN)], [AXE, str(start.UNPROVEN)]]))

    def test_only_a_listed_agents_script_in_a_windows_scope_asks(self):
        for more in ({"environment": {"CLAUDE_CODE_SESSION_ID": "c-jet"}}, {"environment": {"PATH": ""}}, {"group": "/app/run-1.scope"}, {"group": f"/app/{start.UNIT}1.scope"}):
            self.assertEqual(self.go([], **more), (0, [], None, None), more)


class Report(unittest.TestCase):
    def answer(self, *scopes, shared=False):
        """One recorded start per conversation. Each scope lists the marks on its Python programs, or a failed read."""
        names = "ABCDEF"[:len(scopes)]
        digests = {name: start.digest("codex", "word-" + name) for name in names}
        listed = {name: (digest, 1000 * limit.SECOND) for name, digest in digests.items()}
        starts = [dict(digest=d, at=1100 * limit.SECOND, code=start.LIMITED, ms=12, unit="test.scope") for d in digests.values()]
        switch = SimpleNamespace(home=Path("/fake"), agents=lambda: listed, starts=lambda since: starts, installed=lambda: "yes")
        live, entries, contents = {}, {}, {}
        for pid, (name, scope) in enumerate(zip(names, scopes), 10):
            if scope is None:
                continue
            live[digests[name]] = ("codex", 10 if shared else pid, 1050 * limit.SECOND)
            if isinstance(scope, Exception):
                contents[pid] = scope
            else:
                numbers = [str(pid * 100 + n) for n in range(len(scope))]
                entries.update(zip(numbers, scope))
                contents[pid] = " ".join(numbers)

        def read(folder, file):
            self.assertEqual(file, "cgroup.procs")
            result = contents[int(folder.split("/")[-1])]
            if isinstance(result, Exception):
                raise result
            return result

        def exe(path):
            if isinstance(entries[path.split("/")[2]], FileNotFoundError):
                raise FileNotFoundError
            return "/made-up/python3"

        def environment(pid):
            if isinstance(entries[pid], Exception):
                raise entries[pid]
            return {"CODEX_SESSION_ID": "word-" + entries[pid]}

        with (mock.patch("engine.python.itl_work.Work"), mock.patch.object(limit.time, "time_ns", lambda: 1200 * limit.SECOND),
              mock.patch.multiple(limit, Switch=lambda: switch, clients=lambda home, wanted: live, scopes=lambda: {},
                                  stopped=lambda since: set(), loads=lambda home: True,
                                  identity=lambda work, name: {"digest": digests[name], "role": "worker"}),
              mock.patch.object(start, "group", lambda pid: f"/scope/{pid}"), mock.patch.object(start, "read", side_effect=read) as lists,
              mock.patch.object(limit.os, "readlink", exe), mock.patch.object(start, "environment_of", environment)):
            answer = memory_limit()
        self.assertEqual(lists.call_count, len({pid for _, pid, _ in live.values()}))
        return run.render(answer), run.render(answer, full=True), json.loads(run.render(answer, as_json=True))["agents"]

    # guards: esc-4a6298d487c84095a83e35a2212b903e
    def test_a_failed_read_never_looks_like_a_completed_count(self):
        for scope, status, seen, wording in (
                ([], "complete", 0, "none seen (check complete)"),
                (PermissionError(), "unreadable", None, "count unknown (client scope unreadable)"),
                (["A", "A", FileNotFoundError()], "incomplete", 2, "at least 2 seen (incomplete"),
                (["A", "A", "other"], "complete", 2, "2 seen (check complete)"),
                ([ValueError()], "incomplete", None, "count unknown (incomplete"),
                (["A", PermissionError(), "A"], "incomplete", 2, "at least 2 seen (incomplete")):
            with self.subTest(scope=scope):
                short, full, (row,) = self.answer(scope)
                self.assertEqual(short, full)
                self.assertIn("got the limit", short)
                self.assertIn("client scope now: " + wording, short)
                self.assertEqual("check incomplete for A" in short, status != "complete")
                self.assertEqual("works" in short, seen == 0)
                self.assertEqual((row["last"], row["lastLimited"]), ("limited", 1100 * limit.SECOND))
                self.assertEqual((row["scopeCheck"], row["withoutNow"]), (status, seen))

    def test_a_gap_follows_its_scope_even_below_the_short_answer(self):
        for gap in ("A", "B"):
            _, full, rows = self.answer(*[[name, name, PermissionError() if name == gap else "other"] for name in "AB"])
            for row in rows:
                affected = row["name"] == gap
                self.assertEqual((row["scopeCheck"], row["withoutNow"]), ("incomplete" if affected else "complete", 2))
                detail = full.split("\n" + row["name"] + "  ")[1].splitlines()[0]
                self.assertIn("at least 2 seen" if affected else "2 seen (check complete)", detail)
        short, full, rows = self.answer([], [], [], [], [], PermissionError())
        self.assertIn("Client scope check incomplete for F.", short)
        self.assertIn("more lines with --full", short)
        self.assertNotIn("\nF  ", short)
        self.assertIn("\nF  ", full)
        self.assertIn("count unknown", full)
        self.assertEqual((rows[-1]["scopeCheck"], rows[-1]["withoutNow"]), ("unreadable", None))

    def test_a_shared_read_has_no_owner_for_an_unreadable_entry(self):
        short, _, rows = self.answer(["A", PermissionError("private"), "other"], [], shared=True)
        self.assertEqual([(r["scopeCheck"], r["withoutNow"]) for r in rows], [("incomplete", 1), ("incomplete", None)])
        self.assertIn("unread entries cannot be attributed", short)
        for detail in ("word-", "private", "/scope/", '"pid"', '"environment"'):
            self.assertNotIn(detail, short + json.dumps(rows))
        # Two clients share a scope. Only the Codex mark is unreadable.
        live = {INK: ("claude", 7, 5), AXE: ("codex", 8, 5)}
        marks = {"CLAUDE_CODE_SESSION_ID": "c-ink", "CODEX_SESSION_ID": "\udcff"}
        with (mock.patch.object(start, "group", return_value=WINDOW), mock.patch.object(start, "read", return_value="23") as read,
              mock.patch.object(limit.os, "readlink", return_value="/made-up/python3"), mock.patch.object(start, "environment_of", return_value=marks)):
            self.assertEqual(limit.client_scopes(live), {INK: ("complete", 1), AXE: ("incomplete", None)})
            read.assert_called_once_with("/sys/fs/cgroup" + WINDOW, "cgroup.procs")

    def test_works_needs_a_script_of_the_running_client_that_got_its_limit_since_the_switch(self):
        second, unit = limit.SECOND, start.UNIT + "0" * 24 + ".scope"
        with tempfile.TemporaryDirectory() as home:
            switch = limit.Switch(Path(home))
            switch.folder.mkdir(parents=True)
            switch.write({"INK": (INK, 1000 * second)})

            def say(*codes, now=INK, loads=True, at=1100 * second, client=1050, role="worker", installed="yes", stopped=True):
                (switch.folder / "starts").write_text("".join(f"{at} {INK} {code} {unit} 60\n" for code in codes))
                with (mock.patch.object(limit, "clients", lambda home, wanted: {INK: ("claude", 7, client * second)} if client else {}),
                      mock.patch.object(limit, "scopes", lambda: {unit: 3 << 30}), mock.patch.object(switch, "installed", lambda: installed),
                      mock.patch.object(start, "group", return_value=WINDOW), mock.patch.object(start, "read", return_value=""),
                      mock.patch.object(limit, "stopped", lambda since: {unit} if stopped else None), mock.patch.object(limit, "loads", lambda home: loads)):
                    seen = limit.look(switch, 1200 * second, lambda name: {"digest": now, "role": role})
                    return "\n".join(limit.report(seen, 1200 * second))
            self.assertIn("INK  works: its last script got the limit", say(0, 0))
            self.assertIn("since 3 min: 2 with the limit, the last 1 min ago; stopped at the limit: 1", say(0, 0))
            self.assertIn("running with this limit in separate scopes: 1 seen, the largest 3.0 GiB", say(0))
            for lines, word in ((say(0, at=900 * second), "not proven yet"), (say(0, at=1000 * second), "not proven yet"), (say(0, client=1150), "not proven yet"), (say(0, client=1099), "not proven yet"),
                                (say(0, client=0), "no client found"), (say(0, 5), "NOT CONFIRMED"), (say(0, None), "NOT CONFIRMED"), (say(0, now=JET), "NOT PROTECTED"),
                                (say(0, now=None), "NOT PROTECTED"), (say(0, loads=False), "NOT PROTECTED"), (say(0, role="watcher"), "NOT RIGHT"),
                                (say(0, installed="older"), "not this checkout's version"), (say(), "not proven yet")):
                self.assertIn(word, lines)
                self.assertNotIn("works", lines)
            self.assertIn("works: ", say(7, role=None))
            self.assertIn("1 with the limit but not their place in the kill order", say(7))
            self.assertIn("stopped at the limit: unknown", say(7, stopped=False))
            short, _, (row,) = self.answer(None)
            self.assertEqual((row["last"], row["scopeCheck"], row["withoutNow"], row["stopped"]), (None, "noClient", None, 0))
            self.assertIn("not checked (no client found)", short)
            self.assertNotIn("check incomplete", short)
            self.assertIn("stopped at the limit: 0", short)
            self.assertEqual(limit.report({"agents": [], "installed": "no"}, 0), ["The memory limit is off for every agent."])

    def test_with_nobody_on_the_list_the_report_looks_at_no_program(self):
        with tempfile.TemporaryDirectory() as home:
            never = {name: mock.Mock(side_effect=AssertionError(name)) for name in ("processes", "clients", "scopes", "stopped", "loads", "client_scopes", "without", "identity")}
            with mock.patch.multiple(limit, **never):
                self.assertEqual(limit.report(limit.look(limit.Switch(Path(home)), 5, never["identity"]), 5), ["The memory limit is off for every agent."])

    def test_only_the_wanted_conversations_are_looked_for_and_a_client_that_ends_meanwhile_is_not_running(self):
        asked = []

        def began(pid):
            asked.append(pid)
            if pid == 2:
                raise FileNotFoundError
            return 5
        with (mock.patch.object(limit, "processes", lambda: [1, 2, 3, 4]), mock.patch.object(limit, "began", began), mock.patch.object(limit.os, "stat", lambda path: SimpleNamespace(st_uid=os.getuid())),
              mock.patch.object(start, "name_of", lambda pid: "claude" if pid < 4 else "bash"),
              mock.patch.object(start, "conversations", lambda client, pid, home: {1: {"c-ink"}, 2: {"c-jet"}, 3: {"c-other"}}[pid])):
            self.assertEqual(limit.clients(Path("/x"), {INK, JET}), {INK: ("claude", 1, 5)})
        self.assertEqual(asked, [1, 2])
        with mock.patch.object(start, "group", side_effect=FileNotFoundError), mock.patch.object(start, "read") as read:
            self.assertEqual(limit.client_scopes({INK: ("claude", 1, 5)}), {INK: ("unreadable", None)})
            read.assert_not_called()

    def test_when_a_process_started(self):
        with (mock.patch.object(start, "read", return_value="btime 100\n"), mock.patch.object(start, "stat", return_value=(1, "250")),
              mock.patch.object(limit.os, "sysconf", return_value=100)):
            self.assertEqual(limit.began(7), 102_500_000_000)


class Command(unittest.TestCase):
    def test_only_a_person_switches_and_only_an_agent_with_an_open_round_that_is_no_watcher(self):
        session = {name: "pairs/session/" + digest for name, digest in (("INK", INK), ("wat", JET), ("closed", AXE), ("moved", "f" * 64))}
        values = {**{"pairs/owner/" + name: key for name, key in session.items()}, **{key: name for name, key in session.items()},
                  "pairs/active/INK": "worker", "pairs/active/wat": "watcher", "pairs/active/moved": "worker", session["moved"]: "somebody else"}
        work = SimpleNamespace(value=lambda name: (values.get(name), 1), show=lambda row: {"event": {"kind": "PairAssigned", "data": {"role": row}}})
        self.assertEqual(limit.identity(work, "closed"), {"digest": AXE, "role": None})
        with tempfile.TemporaryDirectory() as home:
            switch = limit.Switch(Path(home))
            with mock.patch.object(limit.person, "at_terminal", lambda: False), self.assertRaisesRegex(Problem, "only a person"):
                limit.main(["on", "INK"], switch, work)
            with (mock.patch.object(limit.person, "at_terminal", lambda: True), mock.patch.object(limit.person, "actor", lambda: {"kind": "person", "known": "terminal"}),
                  mock.patch.object(limit.subprocess, "run"), mock.patch.object(limit, "clients", lambda home, wanted: {}), mock.patch.object(limit, "loads") as loads):
                for name, why in (("wat", "job queue"), ("nobody", "no open round"), ("closed", "no open round"), ("moved", "no open round")):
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
