#!/usr/bin/env python3
"""child_processes.py, over real short-lived processes. Run: python3 -m unittest lib/tools/test_child_processes.py"""
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import unittest

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from child_processes import ends_with, until  # noqa: E402


class ChildProcesses(unittest.TestCase):
    @cost("tool")
    def test_a_wait_ends_with_the_sign_of_readiness_and_not_before(self):
        sign, looks = Path(self.enterContext(tempfile.TemporaryDirectory())) / "ready", []
        p = ends_with(self, subprocess.Popen(["bash", "-c", 'read -r; touch "$0"', str(sign)], stdin=subprocess.PIPE))

        def look():
            looks.append(sign.exists())
            if len(looks) == 3:  # the gate opens. The process gives its sign and has ended before the wait looks at it again
                p.communicate(b"\n", timeout=30)
            return looks[-1] and "ready"
        self.assertEqual(until(look, p), "ready")
        self.assertEqual(looks, [False, False, False, True])

    @cost("tool")
    def test_a_wait_without_a_sign_fails_and_nothing_stays_behind(self):
        test = unittest.TestCase()
        self.addCleanup(test.doCleanups)
        ended = ends_with(test, subprocess.Popen(["bash", "-c", "exit 7"]))
        with self.assertRaisesRegex(AssertionError, "bash -c ended with status 7 before it was ready"):
            until(lambda: False, ended)
        hangs = ends_with(test, subprocess.Popen(["bash", "-c", "sleep 60 & wait"], start_new_session=True))
        group = lambda: subprocess.run(["pgrep", "-g", str(hangs.pid)], capture_output=True, text=True).stdout.split()
        until(lambda: len(group()) == 2, hangs)
        with self.assertRaisesRegex(AssertionError, "not ready after 0.02 s"):
            until(lambda: False, hangs, seconds=0.02)
        plain = ends_with(test, subprocess.Popen(["sleep", "60"]))  # in the group of the test itself
        test.doCleanups()
        self.assertEqual([p.returncode for p in (ended, hangs, plain)], [7, -signal.SIGKILL, -signal.SIGKILL])
        until(lambda: not group())


if __name__ == "__main__":
    unittest.main()
