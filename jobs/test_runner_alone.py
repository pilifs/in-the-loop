"""The runner without the Java project: its real commands in a checkout that has none of that project's files, and no JDK on the path."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "lib/tools"))
from cost_tier import cost  # noqa: E402
from factory.base import layout  # noqa: E402

RUNNER = ("jobs", "factory", "llm-dlc/tools", "engine/python", "core/engine/python", "verification/schema", "verification/layout.py", "verification/capture.py",
          "verification/pipeline.toml", *layout.BUILD_ENTRIES, *(place for place in layout.ROOTS if place == "build"))
TOOLS = ("bash", "sh", "git", "tar", "env", "cat", "echo", "true", "sleep", "uname", "nproc")
PROVED = "20261125-221211-repeat-three-historical-witnesses-on-six"    # a job of the first format, and its receipt as it was collected then
ABOUT = "A job of a runner that has no Java project beside it. It writes one line into a file, which the collector applies."


class Alone(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve() / "checkout"
        old = (f"verification/jobs/2026/11/25/{PROVED}.json", f"verification/results/2026/11/25/{PROVED}")
        listed = subprocess.check_output(["git", "ls-files", "-z", "--", *RUNNER, *old], cwd=ROOT).decode().split("\0")
        for name in filter(None, listed):
            there = (layout.planned(name) or "").startswith("projects/") or Path(name).name.startswith("test_")
            if not there and (ROOT / name).is_file():
                (self.root / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, self.root / name)
        self.path = self.root.parent / "bin"
        self.path.mkdir()
        for tool in TOOLS:
            (self.path / tool).symlink_to(shutil.which(tool))
        (self.path / "python3").symlink_to(sys.executable)
        settings = ('[runner]\nisolation = "none"\nlink = []\nhandover = "off"\nmemory_floor = "0"\ndisk_mode = "off"\n'
                    f'readiness_dir = "{self.root}/verification/.state/readiness"\n[defaults]\nmemory = "64M"\n')
        (self.root.parent / "settings.toml").write_text(settings)
        (self.root / ".gitignore").write_text("verification/.state/\n__pycache__/\n")
        self.git("init", "-q")
        self.commit("The runner alone")

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], cwd=self.root, check=True, capture_output=True)

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-qm", message)

    def say(self, *args, code=0):
        env = {"PATH": str(self.path), "HOME": str(self.root.parent), "VERIFY_CONFIG": str(self.root.parent / "settings.toml"),
               "VERIFY_MACHINE_CONFIG": "", "ITL_ORIGINALS_OFF": "1", "ITL_HOOKS": "off", "TMPDIR": os.environ.get("TMPDIR", tempfile.gettempdir())}
        done = subprocess.run([sys.executable, "-B", "jobs/pipeline.py", *args], cwd=self.root, env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, code, done.stdout[-1500:] + done.stderr[-1500:])
        return done.stdout + done.stderr

    @cost("tool")
    def test_a_generic_job_is_run_collected_and_reported_and_a_proof_waits(self):
        absent = [name for name in layout.JAVA_JOBS if (self.root / f"jobs/{name}.py").exists()]
        self.assertEqual((absent, shutil.which("java", path=str(self.path)), (self.root / "projects").exists()), ([], None, False))

        def submit(title, *more):
            said = self.say("submit", "--title", title, "--description", ABOUT, "--capability", "packing", *more)
            self.commit(title)
            return re.search(r"\d{8}-\d{6}-[a-z0-9-]+", said)[0]

        plain = submit("Pack", "--purpose", "build", "--output", "out.txt", "--run", "echo made > out.txt")
        proof = submit("A proof", "--run", "true")
        said = self.say("run", "--rev", "HEAD")
        self.assertIn(f"{plain}: passed", said, said[-3000:])
        self.assertIn(f"{proof}: unschedulable: its workload 'verification' has no adapter", said)
        said = self.say("collect")
        self.assertIn(f"{plain}: passed: applied 1", said)
        self.assertNotIn("after collect", said, "the examples table is the project's")
        self.assertEqual((self.root / "out.txt").read_text(), "made\n")
        self.assertIn("out.txt", self.say("commit-paths").split())
        self.commit("Collected")
        for known in (plain, PROVED):
            report, = json.loads(self.say("report", "--format", "json", known))["results"]
            self.assertEqual((report["id"], report["status"]), (known, "passed"))
        self.assertIn(plain, self.say("status", plain))
        self.assertIn("0 file(s) with problems", self.say("validate"))


if __name__ == "__main__":
    unittest.main()
