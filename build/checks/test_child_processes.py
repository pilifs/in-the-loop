#!/usr/bin/env python3
"""child_processes.py, over real short-lived processes. Run: python3 lib/tools/test_costs.py run build/checks/test_child_processes.py"""
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from build.checks import child_processes  # noqa: E402
from build.checks.child_processes import ends_with, running, until  # noqa: E402
from build.checks.cost_tier import cost  # noqa: E402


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
        until(lambda: len(running(hangs)) == 2, hangs)
        with self.assertRaisesRegex(AssertionError, "not ready after 0.02 s"):
            until(lambda: False, hangs, seconds=0.02)
        plain = ends_with(test, subprocess.Popen(["sleep", "60"]))  # in the group of the test itself
        with mock.patch.object(child_processes.os, "killpg", wraps=child_processes.os.killpg) as groups:
            test.doCleanups()
        self.assertEqual([p.returncode for p in (ended, hangs, plain)], [7, -signal.SIGKILL, -signal.SIGKILL])
        self.assertEqual([call.args[0] for call in groups.call_args_list], [hangs.pid], "no signal to a group that isn't the test's")
        until(lambda: not running(hangs))
        broken = subprocess.CompletedProcess([], 2, "", "made up")
        with mock.patch.object(child_processes.subprocess, "run", return_value=broken), self.assertRaisesRegex(AssertionError, "made up"):
            running(hangs)


if __name__ == "__main__":
    unittest.main()
