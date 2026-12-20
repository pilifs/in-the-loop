#!/usr/bin/env python3
"""Tests of jobs/sandbox.py: a command run where the network is off, and the record of how that was shown.

  python3 jobs/test_sandbox.py
"""

import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sandbox  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

ENFORCES = sandbox.probe()["enforced"]   # whether this machine has bubblewrap and lets it make a network namespace
REACH = ("import socket\ns = socket.socket()\ns.settimeout(3)\n"
         "try:\n    s.connect(('1.1.1.1', 443)); print('connected')\nexcept OSError as e:\n    print('refused:', e.strerror)\n")


class NoNetwork(unittest.TestCase):
    def run_in(self, *args, env=None):
        return subprocess.run([sys.executable, str(HERE / "sandbox.py"), *args], capture_output=True, text=True, env=env)

    @cost("tool")
    @unittest.skipUnless(ENFORCES, "this machine cannot take the network away (no bwrap, or user namespaces refused)")
    def test_a_command_in_the_sandbox_has_a_loopback_interface_and_reaches_nothing(self):
        seen = sandbox.probe()
        self.assertEqual((seen["mode"], seen["enforced"], seen["probe"]["interfaces"]), ("none", True, ["lo"]))
        self.assertNotEqual(seen["probe"]["connect"], "connected")
        self.assertNotEqual(seen["probe"]["lookup"], "resolved")
        with tempfile.TemporaryDirectory() as d:
            evidence = Path(d) / "offline.json"
            ran = self.run_in("run", "--evidence", str(evidence), "--", sys.executable, "-c", REACH)
            self.assertEqual((ran.returncode, ran.stdout.strip()), (0, "refused: Network is unreachable"))
            self.assertEqual(json.loads(evidence.read_text())["probe"]["interfaces"], ["lo"])   # written before the command ran
            # A nested command is in the same namespace: a script that ignores a tool's offline flag has no way out.
            nested = self.run_in("run", "--", "bash", "-c", f"{sys.executable} -c \"{REACH}\"")
            self.assertEqual(nested.stdout.strip(), "refused: Network is unreachable")
            self.assertEqual(self.run_in("run", "--", "bash", "-c", "exit 7").returncode, 7)   # the command's own exit

    @cost("tool")
    @unittest.skipUnless(ENFORCES, "this machine cannot take the network away (no bwrap, or user namespaces refused)")
    def test_a_home_of_its_own_hides_the_real_one_and_keeps_what_the_command_caches(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d) / "home"
            home.mkdir()
            ran = self.run_in("run", "--home", str(home), "--", "bash", "-c", "ls -A ~ | wc -l; mkdir -p ~/.m2 && echo cached > ~/.m2/marker")
            self.assertEqual((ran.returncode, ran.stdout.strip()), (0, "0"))        # nothing of the real home is there
            self.assertEqual((home / ".m2/marker").read_text(), "cached\n")          # and what it wrote is in the folder given

    @cost("tool")
    @unittest.skipUnless(ENFORCES, "this machine cannot take the network away (no bwrap, or user namespaces refused)")
    def test_what_a_command_started_ends_with_it_and_no_socket_of_the_hosts_answers_there(self):
        """Review of 2026-11-28: a process a build left behind lived on in the namespace it was started in, and the
        socket files of the host's own services (a container engine, the user's bus) answered a command that had
        "no network"."""
        token = f"86400.{int.from_bytes(os.urandom(4), 'big')}"       # a made-up duration, to find the process by
        quiet = "stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL"      # it holds nothing of this test's open
        leaves = (f"import os, subprocess\nsubprocess.Popen(['sleep', '{token}'], start_new_session=True, {quiet})\n"
                  "print(os.getpid(), sum(1 for n in os.listdir('/proc') if n.isdigit()), len(os.listdir('/run')))\n")
        ran = self.run_in("run", "--", sys.executable, "-c", leaves)
        self.assertEqual(ran.returncode, 0, ran.stderr)
        pid, processes, in_run = map(int, ran.stdout.split())
        self.assertLessEqual(max(pid, processes), 4)      # a process namespace of its own: itself, what it started, the sandbox's first process
        self.assertEqual(in_run, 0)

        def alive():
            found = []
            for entry in Path("/proc").iterdir():
                try:
                    if entry.name.isdigit() and (entry / "cmdline").read_bytes() == f"sleep\0{token}\0".encode():
                        found.append(int(entry.name))
                except OSError:
                    pass
            return found

        def end():      # were it left behind after all, it does not outlive this test by a day
            for pid in alive():
                try:
                    os.kill(pid, signal.SIGKILL)
                except OSError:
                    pass
        self.addCleanup(end)
        for _ in range(20):      # the kernel ends the namespace's processes as its first one exits
            if not alive():
                break
            time.sleep(0.1)
        self.assertEqual(alive(), [])
        seen = sandbox.probe()["probe"]
        self.assertEqual((seen["sockets"], seen["processes"] <= 3), ([], True))
        # A sandbox in which a socket of the host's did answer is not one where the network is off, and is said not to be.
        answers = 'import json\nprint(json.dumps({"interfaces": ["lo"], "connect": "OSError", "lookup": "gaierror", "processes": 2, "sockets": ["/run/docker.sock"]}))\n'
        with mock.patch.object(sandbox, "PROBE", answers):
            leaky = sandbox.probe()
        self.assertEqual((leaky["enforced"], "a socket of the host's that answers" in leaky["why"]), (False, True))
        # A service of the host's that listens on a socket file, where such files are: it answers here, and not there.
        runtime = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
        if runtime.is_dir() and os.access(runtime, os.W_OK):
            path = runtime / f"itl-sandbox-test-{os.urandom(4).hex()}.sock"
            with socket.socket(socket.AF_UNIX) as service:
                service.bind(str(path))
                self.addCleanup(path.unlink, True)
                service.listen(1)
                knock = ("import socket, sys\ns = socket.socket(socket.AF_UNIX)\n"
                         "try:\n    s.connect(sys.argv[1]); print('connected')\nexcept OSError as e:\n    print('refused:', type(e).__name__)\n")
                here = subprocess.run([sys.executable, "-c", knock, str(path)], capture_output=True, text=True)
                there = self.run_in("run", "--", sys.executable, "-c", knock, str(path))
                self.assertEqual((here.stdout.strip(), there.stdout.strip()), ("connected", "refused: FileNotFoundError"))

    @cost("tool")
    @unittest.skipUnless(ENFORCES and sandbox.overlays()["can"], "this machine cannot lay a folder of writes over another (bubblewrap --overlay)")
    def test_a_task_alone_finds_no_folder_the_machine_shares_and_a_tree_it_may_write_in_can_be_left_as_it_was(self):
        with tempfile.TemporaryDirectory() as d:
            root, token = Path(d), os.urandom(6).hex()
            for name in ("work", "inputs", "tree/sub"):
                (root / name).mkdir(parents=True)
            (root / "inputs/a.txt").write_text("prepared\n")
            (root / "tree/a.txt").write_text("as it was\n")
            (root / "tree/sub/b.txt").write_text("as it was\n")
            (root / "told.json").write_text("{}\n")
            box, tmp = sandbox.alone(root / "box", [root / "work"], [root / "inputs", root / "told.json"], {root / "tree": root / "over"})
            writes = f"""
import os
from pathlib import Path
root = Path({str(root)!r})
for shared in ("/var/tmp", "/dev/shm", "/tmp"):
    print(shared, len(os.listdir(shared)))
    Path(shared, "left-{token}").write_text("left behind")
(root / "tree/a.txt").write_text("changed")
(root / "tree/new.txt").write_text("new")
os.unlink(root / "tree/sub/b.txt")
(root / "work/out.txt").write_text("a result")
for told in ("inputs/a.txt", "told.json"):
    try:
        open(root / told, "a").close()
        print("could write", told)
    except OSError as e:
        print("read-only", told)
print(sorted(p.name for p in (root / "tree").iterdir()), (root / "tree/a.txt").read_text())
"""
            ran = subprocess.run([*box, sys.executable, "-c", writes], capture_output=True, text=True)
            self.assertEqual((ran.returncode, ran.stdout.splitlines()), (0, ["/var/tmp 0", "/dev/shm 0", "/tmp 0", "read-only inputs/a.txt", "read-only told.json",
                                                                             "['a.txt', 'new.txt', 'sub'] changed"]), ran.stderr)
            # On the machine: the shared folders have nothing of it, the tree is as it was, and its work is there.
            self.assertEqual([p for p in (Path("/var/tmp") / f"left-{token}", Path("/dev/shm") / f"left-{token}") if p.exists()], [])
            self.assertEqual(((root / "tree/a.txt").read_text(), sorted(p.name for p in (root / "tree").iterdir()), (root / "tree/sub/b.txt").exists()),
                             ("as it was\n", ["a.txt", "sub"], True))
            self.assertEqual(((root / "work/out.txt").read_text(), (root / "over/upper/new.txt").read_text()), ("a result", "new"))
            sandbox.discard(root / "over")
            self.assertFalse((root / "over").exists())

    @cost("tool")
    def test_a_command_with_a_time_limit_is_seen_to_end_when_it_ends_and_killed_when_its_time_is_up(self):
        # Python's own wait with a time limit sleeps in steps of up to 50 ms; this one is told by the kernel and
        # never sleeps. The second pass is a host with no pidfd: Python's wait, with the same answers.
        def no_steps(seconds):
            raise AssertionError(f"the wait slept {seconds} s")
        for pidfd in (None, mock.patch.object(os, "pidfd_open", side_effect=OSError("no pidfd here"), create=True)):
            with pidfd or mock.patch.object(time, "sleep", no_steps):
                self.assertEqual(sandbox.run(["sh", "-c", "sleep 0.02; exit 3"], 30), 3)
                started = subprocess.Popen(["sleep", "30"])
                with self.assertRaises(subprocess.TimeoutExpired) as late:
                    sandbox.wait(started, 0.05)
                self.assertEqual((late.exception.timeout, started.poll()), (0.05, None))       # still running: the caller's to end
                started.kill()
                self.assertEqual(sandbox.wait(started, 30), -signal.SIGKILL)
                with tempfile.TemporaryDirectory() as tmp:
                    with self.assertRaises(subprocess.TimeoutExpired):
                        sandbox.run(["sh", "-c", "echo $$ > pid; exec sleep 30"], 0.2, cwd=tmp)
                    with self.assertRaises(ProcessLookupError):      # killed and waited for before the error left `run`
                        os.kill(int((Path(tmp) / "pid").read_text()), 0)

    @cost("tool")
    def test_where_the_network_cannot_be_taken_away_nothing_is_run_and_the_record_says_why(self):
        with tempfile.TemporaryDirectory() as bare:
            for tool in ("bash", "sh"):
                os.symlink(shutil.which(tool), Path(bare) / tool)
            with mock.patch.dict(os.environ, {"PATH": bare}):
                seen = sandbox.probe()
                self.assertEqual((seen["enforced"], "bwrap" in seen["why"]), (False, True))
            marker = Path(bare) / "ran"
            ran = self.run_in("run", "--", "bash", "-c", f"touch {marker}", env={**os.environ, "PATH": bare})
            self.assertEqual((ran.returncode, marker.exists()), (sandbox.REFUSED, False))
            self.assertIn("nothing was run", ran.stderr)
            self.assertEqual(self.run_in("probe", env={**os.environ, "PATH": bare}).returncode, 1)


if __name__ == "__main__":
    unittest.main()
