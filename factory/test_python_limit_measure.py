"""python_limit_measure.py with made-up processes and records. rehearse_python_limit.py --measure has real ones."""
import contextlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

from factory.base.problem import Problem
from factory.services import python_limit as limit, python_limit_measure as measure, python_limit_start as start

INK, JET = start.digest("claude", "c-ink"), start.digest("claude", "c-jet")
SECOND, MIB = measure.SECOND, measure.MIB
MARK = {"CLAUDE_CODE_SESSION_ID": "c-ink", "CLAUDE_PID": "7", "HOME": "/h", "PATH": "/usr/bin"}


class Judging(unittest.TestCase):
    """What a program in the window is: a start to count, and why it never asked."""

    def look(self, programs, counts=True, watch=None):
        """PROGRAMS: {pid: (what it runs, its parent, its command line, its environment)}. Process 7 is Claude."""
        programs = {7: ("claude", 1, ["claude"], {}), 8: ("bash", 7, ["bash"], MARK), **programs}
        watch = watch or SimpleNamespace(switch=SimpleNamespace(home=Path("/h")), digest=INK, client="claude", word="c-ink", pid=7, window="/w", here={}, starts=[])
        watch.alone, watch.judge = lambda: None, lambda pid, counts: measure.Watch.judge(watch, pid, counts)
        read = mock.Mock(return_value=" ".join(map(str, programs)))
        with (mock.patch.multiple(start, read=read, stat=lambda pid: (programs[pid][1], "5"), name_of=lambda pid: programs[pid][0], words=lambda pid, what: programs[pid][2],
                                  environment_of=lambda pid: programs[pid][3], managed=lambda pid, environment: "runner" in programs[pid][2],
                                  group=lambda pid: f"/x/{start.UNIT}{pid}.scope", conversations=lambda client, pid, home: {"c-ink"} if pid == 7 else set(programs[pid][3])),
              mock.patch.object(measure.os, "readlink", lambda path: "/usr/bin/" + programs[int(path.split("/")[2])][0])):
            measure.Watch.look(watch, counts)
        return watch

    def why(self, *call, name=measure.PYTHON, environment=None, parent=8):
        return [one["why"] for one in self.look({9: (name, parent, list(call), {**MARK, **(environment or {})})}).starts]

    def test_a_program_that_never_asks_is_counted_with_its_reason(self):
        flags, home = "python3 -I, -s or -S", "another home folder, or Python's user folder switched off"
        for expected, call, more in ((None, ("python3", "x.py", "-I"), {}), (None, ("python3", "-c", "x", "-S"), {}), (None, ("python3", "-Werror", "-m", "s"), {}), (None, ("python3", "-"), {}),
                                     (flags, ("python3", "-I", "x.py"), {}), (flags, ("python3", "-W", "ignore", "-Bs", "x.py"), {}), (flags, ("python3", "-ISc", "x"), {}),
                                     ("another Python version", ("python3.9", "x.py"), {"name": "python3.9"}), (home, ("python3", "x.py"), {"environment": {"HOME": "/other"}}),
                                     (home, ("python3", "x.py"), {"environment": {"PYTHONNOUSERSITE": "1"}}), (None, ("python3", "-E", "x.py"), {"environment": {"PYTHONNOUSERSITE": "1"}}),
                                     (home, ("python3", "-E", "x.py"), {"environment": {"HOME": "/other"}}), ("without the agent's mark", ("python3", "x.py"), {"environment": {"CLAUDE_CODE_SESSION_ID": ""}}),
                                     (measure.ON_PURPOSE, ("python3", "x.py", "runner"), {}), (None, ("python3", "x.py"), {"environment": {"CLAUDE_PID": ""}})):
            with self.subTest(call=call, more=more):
                self.assertEqual(self.why(*call, **more), [expected])
        server = {9: (measure.PYTHON, 7, ["python3", "x.py"], {k: v for k, v in MARK.items() if k != "CLAUDE_PID"})}
        self.assertEqual([one["why"] for one in self.look(server).starts], [measure.ON_PURPOSE], "Claude keeps a tool server itself")

    def test_a_virtual_environment_unless_it_shares_the_systems_packages(self):
        with tempfile.TemporaryDirectory() as folder:
            python = Path(folder, "bin/python3")
            python.parent.mkdir()
            python.touch(0o700)
            for shares, expected in (("false", "a virtual environment"), ("true", None)):
                Path(folder, "pyvenv.cfg").write_text(f"home = /usr/bin\ninclude-system-site-packages = {shares}\n")
                self.assertEqual(self.why(str(python), "x.py"), [expected])

    def test_what_is_no_start_of_this_agent_is_not_counted(self):
        for call, more in ((("python3", "x.py"), {"environment": {"CLAUDE_CODE_SESSION_ID": "c-jet"}}), (("python3", "x.py"), {"environment": {start.DECIDED: f"{JET},{INK}"}}),
                           (("python3", "-ISB", "-c", f"import {limit.MODULE} as m; sys.exit(m.attach(1))"), {}), (("node", "x.js"), {"name": "node"})):
            self.assertEqual(self.why(*call, **more), [], call)

    def test_a_copy_of_a_running_python_and_a_shell_are_looked_at_again(self):
        python = (measure.PYTHON, 8, ["python3", "-I", "x.py"], MARK)
        watch = self.look({9: python, 10: (measure.PYTHON, 9, python[2], MARK), 11: ("bash", 8, ["bash"], MARK)})
        self.assertEqual(len(watch.starts), 1)
        watch = self.look({9: python, 10: (measure.PYTHON, 9, ["python3", "-S", "y.py"], MARK), 11: (measure.PYTHON, 8, ["python3", "z.py"], MARK)}, watch=watch)
        self.assertEqual([one["why"] for one in watch.starts], ["python3 -I, -s or -S", "python3 -I, -s or -S", None])
        self.assertEqual(len(self.look({9: python}, watch=watch).starts), 3, "each is counted once")

    def test_a_program_that_left_the_window_is_known_by_its_scope(self):
        watch = self.look({}, watch=self.look({9: (measure.PYTHON, 8, ["python3", "-I", "x.py"], MARK)}))
        self.assertEqual([one["unit"] for one in watch.starts], [start.UNIT + "9.scope"])

    def test_it_stops_before_it_reads_on_when_the_window_is_not_its_own_any_more(self):
        with self.assertRaisesRegex(measure.Changed, "another agent"):
            self.look({9: ("codex", 8, ["codex"], {"a conversation": ""}), 10: (measure.PYTHON, 9, ["python3"], {})})
        self.assertEqual(self.look({9: ("claude", 7, ["claude", "--ripgrep"], {})}).starts, [], "a helper of the client has no conversation")
        watch = SimpleNamespace(client="claude", word="c-ink", pid=os.getpid(), window="/w", switch=SimpleNamespace(home=Path("/h")), starts=[], gaps=[], broke=None, sample=lambda: None,
                                on=5, enrolled=lambda: 5)
        watch.alone, watch.look = lambda: measure.Watch.alone(watch), lambda: measure.Watch.look(watch)
        for pid, held in ((os.getpid(), {"c-new"}), (os.getpid(), {"c-ink", "c-new"}), (2 ** 22 + 1, {"c-ink"})):
            watch.pid, watch.broke = pid, None
            with mock.patch.object(start, "conversations", lambda *who: held), mock.patch.object(start, "read") as read, mock.patch.object(start, "words") as words:
                measure.Watch.run(watch, 5)
            self.assertEqual((watch.broke, read.call_count, words.call_count), ("the agent has another conversation now, or has ended", 0, 0))
        watch.pid = os.getpid()
        for since in (None, 6):
            watch.broke, watch.enrolled = None, lambda: since
            with mock.patch.object(start, "conversations", lambda *who: {"c-ink"}), mock.patch.object(start, "read") as read:
                measure.Watch.run(watch, 5)
            self.assertEqual((watch.broke, read.call_count), ("the limit was switched off or on again", 0))
        watch.enrolled = lambda: 5
        with mock.patch.object(start, "conversations", side_effect=ValueError("half written")), mock.patch.object(start, "read") as read:
            measure.Watch.run(watch, .05)
        self.assertEqual(read.call_count, 0, "and nothing is read while the client can't be asked")

    def test_what_ran_before_does_not_count(self):
        self.assertEqual([one["counts"] for one in self.look({9: (measure.PYTHON, 8, ["python3", "x.py"], MARK)}, counts=False).starts], [False])


class Counting(unittest.TestCase):
    # guards: esc-c4c9595384ba419f9943c78314c7a4a0
    def test_the_measured_reader_is_first_to_touch_the_file_pages(self):
        from factory.services import rehearse_python_limit as rehearsal

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "file"
            code = rehearsal.file_reader(path, 2)
            self.assertFalse(path.exists())
            # A short read must fail even if the file itself has the expected size.
            with mock.patch("mmap.mmap") as mapped:
                read = mapped.return_value.__enter__.return_value.read
                read.side_effect = [b"x", b""]
                with self.assertRaises(AssertionError):
                    exec(code, {})
                read.assert_called_with(MIB)
            with self.assertRaises(FileExistsError):
                exec(code, {})
            path.unlink()
            exec(code, {})
            self.assertEqual(path.stat().st_size, 2 * MIB)

    def test_starts_and_the_record_are_paired_by_time(self):
        def go(seen, rows):
            silent, unseen = measure.pair([{"at": int(at * SECOND)} for at in seen], [{"began": int(at * SECOND)} for at in rows])
            return [one["at"] / SECOND for one in silent], [row["began"] / SECOND for row in unseen]
        for seen, rows, silent, unseen in (([], [], [], []), ([5], [5.1], [], []), ([5, 5, 9], [5, 5], [9], []), ([5, 20], [20.1], [5], []), ([20], [5, 20], [], [5]),
                                           ([5], [9], [5], [9]), ([9, 5, 7], [7.2, 9.3, 5.4], [], [])):
            self.assertEqual(go(seen, rows), (silent, unseen), (seen, rows))

    def test_the_result_counts_each_start_once_and_takes_the_memory_from_its_own_scopes(self):
        now, unit = 1000 * SECOND, lambda i: start.UNIT + f"{i:024}.scope"
        rows = [{"digest": INK, "at": now - 50 * SECOND + i, "ms": 60, "code": code, "unit": unit(i) if code in (0, 7) else "-", "began": now - 51 * SECOND + i}
                for i, code in enumerate((start.LIMITED, start.NO_ORDER, start.LIMITED, start.TOO_SLOW, None))]
        rows.append({**rows[0], "began": now - 200 * SECOND, "unit": unit(9)})  # asked before
        before = {"at": now - 99 * SECOND, "counts": False}
        seen = [{"at": now - 51 * SECOND, "counts": True, "why": None}] * 5 + [{"at": now - 20 * SECOND, "counts": True, "why": why} for why in (None, "a", "a", measure.ON_PURPOSE)]
        seen[0] = {**seen[0], "why": "it looks as if it never asked", "unit": unit(0)}
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, unit(2)).mkdir()
            watch = SimpleNamespace(starts=[*seen, {**before, "why": None}, {**before, "why": "a"}], asked=lambda: rows, since=now - 100 * SECOND, gaps=[.03, .02], own={unit(0): 5}, broke=None)
            with (mock.patch.object(measure.time, "sleep"), mock.patch.object(measure.time, "time_ns", lambda: now), mock.patch.object(limit, "SCOPES", Path(folder)),
                  mock.patch.object(measure, "ended", lambda units, since: ({unit(0), unit(1)}, {unit(1): 90 * MIB}, {unit(1), "another"}))):
                got = measure.Watch.result(watch)
                watch.own[unit(0)] = 65 * MIB
                self.assertEqual(measure.Watch.result(watch)["unknown"], 1, "systemd should have noted its peak")
        self.assertEqual({k: v for k, v in got.items() if k not in ("minutes", "gap", "broke")}, {
            "with": 3, "alone": 1, "without": {start.WHY[start.TOO_SLOW]: 1, "the helper failed": 1}, "skipped": {"a": 2}, "silent": 1, "unseen": 0,
            "running": 1, "ended": 2, "peaks": [90 * MIB], "unknown": 0, "own": [5], "stopped": 1})
        self.assertEqual(measure.report(got)[:3], ["2 minutes, 8 Python programs of this agent seen to start", "  3 got the limit", "  5 did not (62 % of those seen)"])

    def test_the_report_never_gives_a_number_that_nobody_measured(self):
        got = {"minutes": 60., "broke": None, "gap": [.02, .02, .4], "with": 6, "alone": 0, "without": {}, "skipped": {}, "silent": 0, "unseen": 0, "running": 0, "ended": 6,
               "peaks": [3 << 30, 200 * MIB], "unknown": 1, "own": [70 * MIB, 3 * MIB], "stopped": 0}
        self.assertEqual(measure.report(got)[3:], [
            "  looked every 20 ms, once only after 400 ms. Shorter programs that never asked can be missing, so more can lack the limit",
            "Memory of the 6 with the limit that have ended", "  exact peaks by systemd, with the files they read: 1 up to 256 MiB, 1 up to 4 GiB. The largest 3.0 GiB",
            "    3 without a peak: systemd notes none up to 64 MiB", "    1 unknown: systemd's journal has nothing of them",
            "  their own memory without files, the most that was seen: 1 up to 64 MiB, 1 up to 256 MiB. The largest 70 MiB", "    4 ended before a look",
            "  stopped at the limit, by systemd: 0. Nobody knows for 1"])
        lines = "\n".join(measure.report({**got, "peaks": [], "own": [], "unknown": 6, "broke": "it changed"}))
        self.assertIn("Ended early: it changed", lines)
        self.assertIn("with the files they read: none\n    6 unknown", lines)
        self.assertNotIn("The largest", lines)
        self.assertIn("0 Python programs", measure.report({**got, "with": 0, "ended": 0, "gap": []})[0])

    def test_systemds_journal_is_asked_for_the_own_scopes_only(self):
        lines = "".join(json.dumps(line) + "\n" for line in ({"USER_UNIT": "a", "MEMORY_PEAK": "7"}, {"USER_UNIT": "b", "UNIT_RESULT": "oom-kill"}, {"USER_UNIT": "c", "UNIT_RESULT": "signal"}, {"USER_UNIT": "d"}))
        for said, expected in ((lines, ({"a", "b", "c", "d"}, {"a": 7}, {"b"})), ("", (set(), {}, set()))):
            with mock.patch.object(measure.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, said, "")) as run:
                self.assertEqual(measure.ended(["a", "b", "c", "d"], 5 * SECOND), expected)
            self.assertEqual([word for word in run.call_args.args[0] if word.startswith("USER_UNIT")], ["USER_UNIT=a", "USER_UNIT=b", "USER_UNIT=c", "USER_UNIT=d"])
        with mock.patch.object(measure.subprocess, "run") as run:
            self.assertEqual((measure.ended([], 5), run.call_count), ((set(), {}, set()), 0), "without a scope of its own it would see everybody's")


class Command(unittest.TestCase):
    def test_it_measures_only_the_agent_that_started_it_and_never_a_shared_service(self):
        parents = {50: ("bash", 40), 40: ("claude", 1), 60: ("bash", 1)}

        @contextlib.contextmanager
        def above(first, held, call=("claude",)):
            with (mock.patch.object(measure.os, "getppid", lambda: first), mock.patch.multiple(start, name_of=lambda pid: parents[pid][0], stat=lambda pid: (parents[pid][1], "5"),
                                                                                              conversations=lambda client, pid, home: held, words=lambda pid, what: list(call))):
                yield
        with above(50, {"c-ink"}):
            self.assertEqual(measure.own_client(Path("/h"), MARK), ("claude", "c-ink", 40))
        with above(50, {"c-ink"}, ("codex", "app-server")), self.assertRaisesRegex(Problem, "other conversations"):
            measure.own_client(Path("/h"), MARK)  # also while it has only this one
        for first, held, environment, why in ((60, {"c-ink"}, MARK, "no agent"), (50, {"c-ink"}, {}, "no agent"), (50, {"c-ink", "c-jet"}, MARK, "other conversations"), (50, {"c-jet"}, MARK, "other conversations")):
            with above(first, held), self.assertRaisesRegex(Problem, why):
                measure.own_client(Path("/h"), environment)

    def test_it_refuses_outside_a_tmux_window_before_it_reads_any_program(self):
        with tempfile.TemporaryDirectory() as home:
            switch = limit.Switch(Path(home))
            switch.on("INK", INK)
            for group in ("/", "/user.slice/session-1.scope", "/user.slice/app.slice/some.service"):
                with mock.patch.object(start, "group", lambda pid: group), mock.patch.object(start, "read") as read, self.assertRaisesRegex(Problem, "no tmux window"):
                    measure.Watch(switch, "claude", "c-ink", 7)
                self.assertEqual(read.call_count, 0)

    def test_it_refuses_while_the_limit_is_off_for_this_agent(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.object(limit.Path, "home", lambda: Path(home)), mock.patch.object(measure, "own_client", lambda *who: ("claude", "c-ink", 7)), mock.patch.object(start, "group", lambda pid: "/x/tmux-spawn-1.scope"):
            limit.Switch().on("JET", JET)
            with self.assertRaisesRegex(Problem, "Only a person switches it on"):
                measure.main([])
        for words in (["x"], ["1", "2"]):
            with self.assertRaisesRegex(Problem, "usage"):
                measure.main(words)


if __name__ == "__main__":
    unittest.main()
