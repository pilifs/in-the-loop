"""python_limit_measure.py with made-up processes and records. rehearse_python_limit.py --measure has real ones."""
import contextlib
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
        watch = watch or SimpleNamespace(switch=SimpleNamespace(home=Path("/h")), digest=INK, client="claude", window="/w", here={}, starts=[])
        watch.judge = lambda pid, counts: measure.Watch.judge(watch, pid, counts)
        read = mock.Mock(return_value=" ".join(map(str, programs)))
        with (mock.patch.multiple(start, read=read, stat=lambda pid: (programs[pid][1], "5"), name_of=lambda pid: programs[pid][0], words=lambda pid, what: programs[pid][2],
                                  environment_of=lambda pid: programs[pid][3], managed=lambda pid, environment: "runner" in programs[pid][2]),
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
                                     (home, ("python3", "x.py"), {"environment": {"PYTHONNOUSERSITE": "1"}}), ("without the agent's mark", ("python3", "x.py"), {"environment": {"CLAUDE_CODE_SESSION_ID": ""}}),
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

    def test_what_ran_before_does_not_count(self):
        self.assertEqual([one["counts"] for one in self.look({9: (measure.PYTHON, 8, ["python3", "x.py"], MARK)}, counts=False).starts], [False])


class Counting(unittest.TestCase):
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
        rows.append({**rows[0], "began": now - 200 * SECOND})  # asked before
        before = {"at": now - 99 * SECOND, "counts": False}
        seen = [{"at": now - 51 * SECOND, "counts": True, "why": None}] * 5 + [{"at": now - 20 * SECOND, "counts": True, "why": why} for why in (None, "a", "a", measure.ON_PURPOSE)]
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, unit(2)).mkdir()
            watch = SimpleNamespace(starts=[*seen, {**before, "why": None}, {**before, "why": "a"}], asked=lambda: rows, since=now - 100 * SECOND, gaps=[.03, .02], own={unit(0): 5})
            with (mock.patch.object(measure.time, "time_ns", lambda: now), mock.patch.object(limit, "SCOPES", Path(folder)),
                  mock.patch.object(measure, "ended", lambda units, since: ({unit(1): 90 * MIB}, {unit(1), "another"}))):
                got = measure.Watch.result(watch)
        self.assertEqual({k: v for k, v in got.items() if k not in ("minutes", "gap")}, {
            "with": 3, "alone": 1, "without": {start.WHY[start.TOO_SLOW]: 1, "the helper failed": 1}, "skipped": {"a": 2}, "silent": 1, "unseen": 0,
            "running": 1, "ended": 2, "peaks": [None, 90 * MIB], "own": [5, None], "stopped": 1})
        self.assertEqual(measure.report(got)[:3], ["2 minutes, 8 Python programs that this agent started itself", "  3 got the limit", "  5 did not (62 %)"])

    def test_the_report_tells_small_unknown_and_too_short_apart(self):
        got = {"minutes": 60., "gap": [.02, .02, .4], "with": 3, "alone": 0, "without": {}, "skipped": {}, "silent": 0, "unseen": 0, "running": 0, "ended": 3,
               "peaks": [None, 3 << 30, 200 * MIB], "own": [None, 70 * MIB, None], "stopped": 0}
        self.assertEqual(measure.report(got)[3:], [
            "  looked every 20 ms, once only after 400 ms. A program that was shorter can be missing", "Memory of the 3 with the limit that have ended",
            "  with the files they read: 1 up to 64 MiB, 1 up to 256 MiB, 1 up to 4 GiB. The largest 3.0 GiB",
            "  without them:             1 up to 64 MiB, 2 up to 256 MiB. The largest 200 MiB",
            "  1 were too short to look at. They count with their files in both lines", "  stopped at the limit: 0"])
        self.assertEqual(measure.report({**got, "peaks": None, "stopped": None})[-1], "  unknown: systemd's journal can't be read")
        self.assertIn("0 Python programs", measure.report({**got, "with": 0, "ended": 0, "peaks": [], "own": [], "gap": []})[0])

    def test_systemds_journal_is_asked_for_the_own_scopes_only(self):
        lines = '{"USER_UNIT":"a","MEMORY_PEAK":"7","UNIT_RESULT":""}\n{"USER_UNIT":"b","UNIT_RESULT":"oom-kill"}\n{"USER_UNIT":"c","UNIT_RESULT":"signal"}\n'
        for code, said, error, expected in ((0, lines, "", ({"a": 7}, {"b"})), (1, "", "", ({}, set())), (1, "", "No journal files were opened", (None, None))):
            with mock.patch.object(measure.subprocess, "run", return_value=subprocess.CompletedProcess([], code, said, error)) as run:
                self.assertEqual(measure.ended(["a", "b", "c"], 5 * SECOND), expected)
            self.assertEqual([word for word in run.call_args.args[0] if word.startswith("USER_UNIT")], ["USER_UNIT=a", "USER_UNIT=b", "USER_UNIT=c"])
        with mock.patch.object(measure.subprocess, "run") as run:
            self.assertEqual((measure.ended([], 5), run.call_count), (({}, set()), 0), "without a scope of its own it would see everybody's")


class Command(unittest.TestCase):
    def test_it_measures_only_the_agent_that_started_it_and_never_a_shared_service(self):
        parents = {50: ("bash", 40), 40: ("claude", 1), 60: ("bash", 1)}

        @contextlib.contextmanager
        def above(first, held):
            with (mock.patch.object(measure.os, "getppid", lambda: first), mock.patch.multiple(start, name_of=lambda pid: parents[pid][0], stat=lambda pid: (parents[pid][1], "5"),
                                                                                              conversations=lambda client, pid, home: held)):
                yield
        with above(50, {"c-ink"}):
            self.assertEqual(measure.own_client(Path("/h"), MARK), (INK, "claude", 40))
        for first, held, environment, why in ((60, {"c-ink"}, MARK, "no agent"), (50, {"c-ink"}, {}, "no agent"), (50, {"c-ink", "c-jet"}, MARK, "other conversations"), (50, {"c-jet"}, MARK, "other conversations")):
            with above(first, held), self.assertRaisesRegex(Problem, why):
                measure.own_client(Path("/h"), environment)

    def test_it_refuses_while_the_limit_is_off_for_this_agent(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.object(limit.Path, "home", lambda: Path(home)), mock.patch.object(measure, "own_client", lambda *who: (INK, "claude", os.getpid())):
            limit.Switch().on("JET", JET)
            with self.assertRaisesRegex(Problem, "Only a person switches it on"):
                measure.main([])
        for words in (["x"], ["1", "2"]):
            with self.assertRaisesRegex(Problem, "usage"):
                measure.main(words)


if __name__ == "__main__":
    unittest.main()
