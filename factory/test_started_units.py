"""The command line of an installed unit, started in a made-up checkout: what counts is what it wrote, not how it ended.
A module that moved and left only a name behind would end well and do nothing. So each one is also started after its move."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from factory.base import layout  # noqa: E402
from factory.landing import commit_writer  # noqa: E402
from factory.services import rehearse_readers  # noqa: E402
from factory.test_backup import ONE, record  # noqa: E402
from factory.test_dark_run import Repository, able, git  # noqa: E402
from cost_tier import cost  # noqa: E402
from build.checks.own_git import setUpModule  # noqa: E402, F401

UNITS = "factory/services", "build/observability"    # before the move and after it
CODE = (".itl/events", "factory", "build", "planning/briefs", "planning/intake", "llm-dlc/tools", "jobs", "lib/tools", "engine/python", "core/engine/python",
        "projects/java-proof-workflow/workloads", "lib/python", "examples/tools", "replays")


def link(source, target):
    """The code finds its checkout by its own place, so it has to be a file there and no symlink."""
    try:
        os.link(source, target)
    except OSError:
        shutil.copyfile(source, target)


class Started(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root, self.state = self.tmp / "repo", self.tmp / "state"
        for folder in ("state", "home", "bin", "repo"):
            (self.tmp / folder).mkdir()
        git(self.root, "init", "-q")
        self.repo = Repository(self.root)
        self.repo.git("update-ref", "refs/remotes/origin/develop", git(self.root, "rev-list", "--max-parents=0", self.repo.tips["line"]))
        with commit_writer.Authority(self.root).ledger() as ledger, ledger.db:
            ledger.db.execute("INSERT INTO events(id, kind, payload) VALUES ('one', 'MadeUp', '{}')")    # an empty one counts as a problem
        for folder in CODE:
            if (ROOT / folder).is_dir():
                shutil.copytree(ROOT / folder, self.root / folder, copy_function=link, symlinks=True, dirs_exist_ok=True,
                                ignore=shutil.ignore_patterns("__pycache__", "test_*", "target", "*.sqlite*"))
        for file in ("verification/layout.py", "verification/capture.py", "verification/pipeline.py"):
            link(ROOT / file, self.root / file)

    def move(self, *names) -> None:
        """Move these files in the made-up checkout as their commit will. The old name of a module stays and leads to it."""
        for old in (f"factory/services/{name}" for name in names):
            if (new := self.root / layout.planned(old)).exists():
                continue    # the real one has moved
            new.parent.mkdir(parents=True, exist_ok=True)
            if not (new.parent / "__init__.py").exists():
                (new.parent / "__init__.py").touch()
            (self.root / old).rename(new)    # the old file may be a link to the real one, so never write into it
            if old.endswith(".py"):
                rehearse_readers.leave(self.root, old, layout.planned(old))

    def start(self, unit: str, **places):
        """What systemd would run, with this Python."""
        text = next(path for folder in UNITS if (path := ROOT / folder / unit).is_file()).read_text()
        words = shlex.split(next(line for line in text.splitlines() if line.startswith("ExecStart=")).partition("=")[2])
        self.assertEqual((words[0], words[1]), ("/usr/bin/python3", "-m"))
        return self.python(*(str(places.get(word, word)) for word in words[1:]))

    def python(self, *args):
        """In the made-up checkout, with nothing of the real home, state or archive."""
        env = {"PATH": f"{self.tmp / 'bin'}:/usr/bin:/bin", "HOME": str(self.tmp / "home"), "XDG_STATE_HOME": str(self.state), "TMPDIR": str(self.tmp),
               "ITL_ORIGINALS_OFF": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        return subprocess.run([sys.executable, *args], cwd=self.root, env=env,
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)

    @cost("tool")
    def test_the_backup_unit_writes_a_copy_to_both_disks(self):
        if not os.path.isdir("/dev/shm") or os.stat("/dev/shm").st_dev == self.tmp.stat().st_dev:
            self.skipTest("needs a second disk for the second copy")
        other = Path(self.enterContext(tempfile.TemporaryDirectory(dir="/dev/shm")))
        record(self.state / "itl" / ONE, "first.")
        (self.tmp / "bin/itl").write_text("#!/bin/sh\nexit 0\n")    # it only says that the copy can be read
        (self.tmp / "bin/itl").chmod(0o755)
        seen = []
        for moved in ((), ("backup.py",)):
            self.move(*moved)
            done = self.start("itl-backup.service", **{"/srv/in-the-loop": other})
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            for place in (self.state, other):
                copy = max((place / "itl-backups").glob("*.tar.zst"))
                self.assertNotIn(copy.name, seen)
                self.assertNotIn(".problem", copy.name, done.stdout)
                with tarfile.open(copy) as tar:
                    self.assertEqual(tar.extractfile(f"itl/{ONE}/events").read(), b"first.")
                    self.assertIn("writer/events.sqlite", tar.getnames())
            seen.append(copy.name)
            # `factory now` asks the same module what it finds. The next start compares its copy with this one.
            said = self.python("-c", "from datetime import datetime, timezone\nfrom factory.services import backup\n"
                               "names = sorted(backup.known())\nprint(names, backup.overdue(names, names[-1], datetime.now(timezone.utc)))")
            self.assertEqual((said.stdout, said.stderr), (f"{sorted(seen)} []\n", ""))
            while f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}" in copy.name:
                time.sleep(0.05)    # a copy is named by its second

    @cost("tool")
    @unittest.skipUnless(able(), "needs itl and bwrap")
    def test_the_dark_run_unit_records_the_landings(self):
        (self.tmp / "bin/itl").symlink_to(shutil.which("itl"))
        for moved in ((), ("dark_run.py", "dark_box.py", "dark_queue.py", "dark-run.toml", "dark-jobs.toml")):
            self.move(*moved)
            done = self.start("itl-dark-run.service")
            self.assertEqual((done.returncode, done.stderr), (0, ""))    # it also ends with 0 when it has stopped
            status = json.loads((self.state / "in-the-loop/dark-run/status.json").read_text())
            self.assertNotIn("problem", status)
            self.assertEqual(status["repository"], str(self.root))
            self.assertTrue(status["journal"])
            self.assertEqual(status["compared"]["landings"]["all"], self.repo.landed)
            shown = self.python("-m", "factory", "dark", "show")    # what a person and `factory now` read
            self.assertEqual(shown.returncode, 0, shown.stdout + shown.stderr)
            self.assertIn(f"{self.repo.landed} landings: ", shown.stdout)
            shutil.rmtree(self.state / "in-the-loop")    # the next start begins anew


if __name__ == "__main__":
    unittest.main()
