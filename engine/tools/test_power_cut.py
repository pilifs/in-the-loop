"""Interrupt the simulator at a deterministic point without running itl or compiling anything."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CHECKOUT = Path(__file__).resolve().parents[2]
if CHECKOUT.name == "core" and not (CHECKOUT / "lib/tools").is_dir():
    CHECKOUT = CHECKOUT.parent  # the engine's planned place is core/engine
sys.path.append(str(CHECKOUT / "lib/tools"))
from cost_tier import cost  # noqa: E402

SIMULATOR = Path(__file__).with_name("power_cut.py")  # Only the program below imports it. This name lets a change to it choose this test.
# Run the simulator's signal handlers in a process with no other children.
INTERRUPT = """
import os, signal, subprocess, sys, tempfile
import power_cut

class Disks(tempfile.TemporaryDirectory):
    def cleanup(self):
        try:
            os.waitpid(child.pid, os.WNOHANG)
        except ChildProcessError:
            print('collected before cleanup')
        else:
            child.kill()
        child.wait()
        super().cleanup()

def start(words, **options):
    global child
    if words[0] != 'cc':
        child = subprocess.Popen(['sleep', '4'], cwd=options['cwd'])
        signal.raise_signal(signal.SIGTERM)

tempfile.TemporaryDirectory = Disks
subprocess.run = start
power_cut.main()
"""


@unittest.skipUnless(sys.platform == "linux", "Linux power cut tool")
class Stop(unittest.TestCase):
    # guards: esc-0c51c7c1de9b45ee869e31ec913d6162
    @cost("tool")
    def test_interrupted_start_reaps_before_disk_removal(self):
        self.check_stop(INTERRUPT)

    @cost("tool")
    def test_automatic_reaping_preserves_the_signal_exit(self):
        self.check_stop("import signal\nsignal.signal(signal.SIGCHLD, signal.SIG_IGN)\n" + INTERRUPT)

    def check_stop(self, program):
        with tempfile.TemporaryDirectory() as root:
            result = subprocess.run([sys.executable, "-B", "-c", program, "stand-in", "write", "--folder", root],
                                    cwd=SIMULATOR.parent, capture_output=True, text=True, timeout=8)
            self.assertEqual((result.returncode, result.stderr), (143, ""))
            self.assertEqual(result.stdout.strip(), "collected before cleanup")
            self.assertEqual(list(Path(root).iterdir()), [])
