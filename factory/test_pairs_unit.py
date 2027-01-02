"""Exercise the Pairs service startup boundary with a tiny Git tree and two stand-ins."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
from threading import Event
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import ROOT
from factory.operational import revision
from factory.services import pairs_unit
from cost_tier import cost


UNIT = ROOT / "build/orchestration/pairs/itl-pairs@.service"
LAUNCHER = ROOT / "build/orchestration/pairs/pairs_unit.py"
CODE = Path(revision.__file__).resolve().parent.relative_to(ROOT).as_posix()    # where the folder factory/operational lies now


class Units(unittest.TestCase):
    def test_only_the_two_observers_and_no_automatic_permission_or_board_logging(self):
        entries = [line for line in UNIT.read_text().splitlines() if line.startswith("Exec")]
        self.assertEqual(entries, ["ExecStart=/usr/bin/python3 -IB %h/.local/lib/itl/pairs_unit.py %i"])
        data = dict(line.split("=", 1) for line in UNIT.read_text().splitlines() if "=" in line)
        for key, value in dict(WorkingDirectory="%h/code/in-the-loop", RuntimeDirectory="itl-pairs-%i",
                               RuntimeDirectoryMode="0700", Restart="always", RestartSec="5s", StartLimitIntervalSec="0",
                               KillSignal="SIGINT", KillMode="mixed", StandardOutput="null", StandardError="null",
                               WantedBy="default.target").items():
            self.assertEqual(data[key], value, key)


    def test_listener_retires_a_read_in_progress_when_the_watched_code_moves(self):
        from factory.operational import pairs_read
        from factory.services import pairs_provider

        reading, stop = Event(), Event()
        code = Mock()
        code.verify.side_effect = revision.database.Error("restart-required")

        def read(root):
            reading.set()
            self.assertTrue(stop.wait(1))
            return 200, b"made-up board"

        def serve(path, guard, stopped):
            self.assertEqual(guard(), pairs_read.WITHHELD)
            self.assertTrue(stopped.is_set())

        def tick(seconds):
            self.assertEqual(seconds, 3)
            return not reading.wait(1)

        control = Mock(wraps=stop)
        control.wait.side_effect = tick
        with (patch.object(pairs_unit, "Event", return_value=control), patch.object(pairs_unit.signal, "signal"),
              patch.object(pairs_read, "read", read), patch.object(pairs_provider, "serve", serve)):
            pairs_unit.listen(None, Path(tempfile.gettempdir()) / "trial.sock", code)
        code.verify.assert_called_once_with(force=True)


class Launch(unittest.TestCase):
    """No real user manager, store, listener, work journal, credentials or services."""
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.root = self.home / "repo"
        self.root.mkdir()
        self.runtime = self.home / "runtime"
        self.runtime.mkdir(mode=0o700)
        self.env = dict(HOME=str(self.home), PATH="/usr/bin:/bin", TMPDIR=str(self.home),
                        XDG_STATE_HOME=str(self.home / "state"), RUNTIME_DIRECTORY=str(self.runtime),
                        GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null", ITL_HOOKS="off")
        self.git("init", "-q")
        for name in revision.FILES + revision.PAIR_FILES + revision.LOCAL_FILES + revision.BRIEFING_FILES:
            if name != "factory/operational":
                self.put(name, "")
        for name in ("factory/__init__.py", "build/__init__.py", f"{CODE}/__init__.py", f"{CODE}/revision.py", "llm-dlc/tools/git_objects.py",
                     "llm-dlc/tools/measure.py"):
            self.put(name, (ROOT / name).read_text())
        # The real revision reader imports git_objects, which in turn imports measure.
        # The old files remain launchers after their move, so the small tree needs both.
        for name in ("build/libs/__init__.py", "build/libs/git_objects.py", "build/libs/measure.py"):
            if (ROOT / name).is_file():
                self.put(name, (ROOT / name).read_text())
        self.put("factory/base/refs.py", f"LINE = {pairs_unit.LINE!r}")
        self.put(f"{CODE}/database.py", """
from pathlib import Path
from types import SimpleNamespace
class Error(Exception): pass
def config(root):
    return SimpleNamespace(sources=("writer", "briefing"), path=Path.home() / "state/store")
""")
        self.put(f"{CODE}/pairs_policy.py", """
class Denied(Exception): pass
def tool(): return "fixture"
""")
        self.put(f"{CODE}/pairs_read.py", """
WITHHELD = 403, b"no"
def read(root):
    return (200, b"made-up board") if (root / "allowed").exists() else WITHHELD
""")
        self.put("factory/services/pairs_provider.py", """
from pathlib import Path
def serve(path, read, stop):
    assert path == Path.home() / ".cache/in-the-loop/pairs-provider/board.sock"
    status, payload = read()
    (Path.home() / "seen").write_text(str(status))
    return {"private": payload}
""")
        self.put(f"{CODE}/follow.py", """
from pathlib import Path
from factory import ROOT
from .version import VALUE
def ingest(root, *, follow, pairs):
    assert pairs and follow and root == Path.home() / "repo" and ROOT != root
    assert Path(__file__).is_relative_to(ROOT) and Path(__file__).with_name("version.py").is_file()
    (Path.home() / "seen").write_text(VALUE)
    if (root / "crash").exists():
        raise RuntimeError("made-up board")
    yield {"state": "restart-required", "private": "made-up board"}
""")
        # The service starts through the old names, as the installed copy does. Each is the real one and leads to the stand-in.
        for name in ("__init__", "revision", "database", "pairs_policy", "pairs_read", "follow"):
            if CODE != "factory/operational":
                self.put(f"factory/operational/{name}.py", (ROOT / f"factory/operational/{name}.py").read_text())
        self.module = f"{CODE}/version.py"
        self.put(self.module, "VALUE='first'")
        self.seen = self.home / "seen"
        self.land()

    def put(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def git(self, *args, data=None):
        return subprocess.run(["git", *args], input=data, capture_output=True, cwd=self.root, env=self.env,
                              check=True).stdout.decode().strip()

    def land(self):
        self.git("add", "-A")
        tree = self.git("write-tree")
        commit = self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                          "commit-tree", tree, data=b"synthetic")
        self.git("update-ref", pairs_unit.LINE, commit)

    def attempt(self, role, code=0):
        self.seen.unlink(missing_ok=True)
        proc = subprocess.run([sys.executable, "-IB", str(LAUNCHER), role], cwd=self.root, env=self.env,
                              capture_output=True, timeout=5)
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (code, b"", b""))
        self.assertEqual(list(self.runtime.iterdir()), [])
        return self.seen.read_text() if self.seen.exists() else None

    # guards: esc-8fd5259f47ed47a987b5c5a951c287f1 esc-e9e1cf4ed78e49bf80d1da098418eb5d
    @cost("tool")
    def test_only_landed_code_runs_even_during_import_and_after_a_crash(self):
        self.assertEqual(self.attempt("follower"), "first")
        self.put("factory/__init__.py", "from pathlib import Path\n(Path.home()/'unlanded').touch()\n")
        self.assertIsNone(self.attempt("follower", os.EX_TEMPFAIL))
        self.assertFalse((self.home / "unlanded").exists())
        self.put("factory/__init__.py", (ROOT / "factory/__init__.py").read_text())
        self.put(self.module, "VALUE='next'")
        self.land()
        self.put("crash", "")
        self.assertEqual(self.attempt("follower", os.EX_TEMPFAIL), "next")
        (self.root / "crash").unlink()
        self.assertEqual(self.attempt("follower"), "next")

    @cost("tool")
    def test_an_absent_writer_line_and_a_linked_checkout_cannot_start_a_reader(self):
        tip = self.git("rev-parse", pairs_unit.LINE)
        self.git("update-ref", "-d", pairs_unit.LINE)
        self.assertIsNone(self.attempt("listener", os.EX_TEMPFAIL))
        self.git("update-ref", pairs_unit.LINE, tip)
        (self.root / ".git").rename(self.home / "git")
        self.put(".git", "gitdir: ../git\n")
        self.assertIsNone(self.attempt("listener", os.EX_TEMPFAIL))

    # guards: esc-8fd5259f47ed47a987b5c5a951c287f1 esc-e9e1cf4ed78e49bf80d1da098418eb5d
    @cost("tool")
    def test_listener_observes_the_same_permission_after_restart_and_never_grants_one(self):
        self.assertEqual(self.attempt("listener"), "403")
        self.put("allowed", "existing")
        permit = self.root / "allowed"
        before = permit.stat()
        self.assertEqual(self.attempt("listener"), "200")
        self.assertEqual(self.attempt("listener"), "200")
        self.assertEqual((permit.read_text(), permit.stat().st_mtime_ns), ("existing", before.st_mtime_ns))
        permit.unlink()
        self.assertEqual(self.attempt("listener"), "403")
        self.assertFalse(permit.exists())


if __name__ == "__main__":
    unittest.main()
