"""The starter that a person installs once."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Starter(unittest.TestCase):
    @cost("tool")
    def test_a_reader_that_already_closed_the_pipe_is_done(self):
        read, write = os.pipe()
        os.close(read)
        with os.fdopen(write, "wb") as out:
            result = subprocess.run([sys.executable, str(HERE), "--help"], stdout=out, stderr=subprocess.PIPE)
        self.assertEqual((result.returncode, result.stderr), (0, b""))

    @cost("tool")
    def test_it_runs_the_code_of_the_checkout_one_stands_in_and_no_other_repositorys(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp).resolve()
            git = lambda where, *words: subprocess.run(["git", "-C", str(where), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *words],
                                                       check=True, capture_output=True)

            def made(name, says):
                top = tmp / name
                (top / "factory").mkdir(parents=True)
                (top / "inside").mkdir()
                (top / "factory/__main__.py").write_text(f"import sys\nprint({says!r}, *sys.argv[1:])\nraise SystemExit(3)\n")
                (top / "factory/install.sh").write_bytes((HERE / "install.sh").read_bytes())
                (top / "inside/file").write_text("")
                git(tmp, "init", "-q", str(top))
                git(top, "add", ".")
                git(top, "commit", "-qm", "one")
                return top
            ours, theirs = made("our team's $HOME", "ours"), made("theirs", "theirs")
            git(ours, "worktree", "add", "-q", str(tmp / "second"))
            (tmp / "second/factory/__main__.py").write_text("print('second')\n")
            subprocess.run(["sh", str(ours / "factory/install.sh"), str(tmp / "bin")], check=True, capture_output=True)

            def ask(where, *words):
                r = subprocess.run([str(tmp / "bin/factory"), *words], cwd=where, capture_output=True, text=True)
                return r.returncode, r.stdout.strip(), r.stderr.strip()
            self.assertEqual(ask(ours / "inside", "job", "show", "a b"), (3, "ours job show a b", ""))
            self.assertEqual(ask(tmp / "second"), (0, "second", ""))
            for elsewhere in (theirs, tmp):
                self.assertEqual(ask(elsewhere), (2, "", f"factory: stand in a checkout of {ours} first"))
            (ours / "factory/__main__.py").unlink()
            self.assertEqual(ask(ours), (2, "", f"factory: {ours} has no factory/ yet. Its code is older"))


if __name__ == "__main__":
    unittest.main()
