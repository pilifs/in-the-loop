"""The installed release rehearsal is an explicit single operator action, including on a routed runner."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from test_formats import Repo, pipeline
from test_pipeline import SYSTEMD
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


rehearsal = pipeline.workload("release_rehearsal")


def job_for(base, head):
    command = (f"ionice -c 2 -n 7 nice -n 10 python3 -B {rehearsal.SCRIPT} --stock {base} {head} "
               f"--initialized --output {rehearsal.OUTPUT}")
    return {"schema": "itl-job/v2", "case": "event-driven-commits", "purpose": "verify",
            "labels": {"capability": ["commit-writer:promotion"]}, "workload": rehearsal.NAME,
            "steps": [{"name": rehearsal.STEP, "run": command, "cwd": "."}], "outputs": [rehearsal.OUTPUT]}


class Operator(unittest.TestCase):
    def test_the_job_cannot_choose_host_code_paths_arguments_or_environment(self):
        job = job_for("a" * 40, "b" * 40)
        step, = job["steps"]
        self.assertEqual(rehearsal.selection(job), ("a" * 40, "b" * 40))
        for change in ({"environment": {"variables": {"PYTHONPATH": "work"}}}, {"outputs": ["elsewhere"]},
                       {"steps": [step, step]}, {"steps": [dict(step, cwd="inner")]},
                       {"steps": [dict(step, run=step["run"] + " --keep")]},
                       {"steps": [dict(step, expectExit=1)]}, {"source": {"revision": "other"}},
                       {"needs": [{"job": "other"}]}, {"workload": "generic"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                rehearsal.selection({**job, **change})
        self.assertIn("legacy", pipeline.rehearsal_hold(dict(job, workload="generic")))
        self.assertIsNone(pipeline.rehearsal_hold({"schema": "itl-job/v2", "steps": [step]}))
        with mock.patch.object(pipeline, "person_at_terminal", return_value=True):
            args = mock.Mock(ids=[], watch=False, rev=None, min_priority=None, state_dir=None)
            with self.assertRaisesRegex(SystemExit, "systemd"):
                rehearsal.admit(args, "none")
            args.ids = ["another"]
            with self.assertRaisesRegex(SystemExit, "one job"):
                rehearsal.admit(args, "systemd")

    @unittest.skipUnless(SYSTEMD, "requires user resource scopes")
    @cost("tool")
    def test_operator_runs_one_installed_program_with_an_empty_output_tree_and_the_job_limits(self):
        # A disposable checkout with its own fake rehearsal. No host release tool or archive is used.
        disk = Path(self.enterContext(tempfile.TemporaryDirectory()))
        router = pipeline.storage.Router(disk / "volume", disk / "journal")
        with mock.patch.object(pipeline.storage, "check_folder"):
            router.initialize()
        repo = Repo(isolation="systemd", data_root=str(router.root), storage_journal=str(router.control),
                    disk_mode="off", memory_floor="0")
        self.addCleanup(repo.close)
        base = repo.git("rev-parse", "HEAD")
        program = repo.dir / rehearsal.SCRIPT
        program.parent.mkdir(parents=True)
        program.write_text(
            "import json, os, sys\nfrom pathlib import Path\n"
            "out = Path(sys.argv[-1])\n"
            "assert sys.flags.isolated and Path.cwd() == Path(__file__).resolve().parents[3]\n"
            "assert not out.exists() and not (out.parent / 'rehearse.py').exists()\n"
            "assert Path(os.environ['XDG_CACHE_HOME']).is_relative_to(out.parents[4])\n"
            "assert not os.environ.get('PYTHONPATH') and not os.environ.get('VERIFY_REPO')\n"
            "out.write_text(json.dumps([os.environ['VERIFY_CPUS'], os.environ['VERIFY_SOURCE_COMMIT']]))\n")
        head = repo.commit("Install stand-in")
        job = job_for(base, head)
        ident = repo.submit2("Release rehearsal", "verify", "--workload", rehearsal.NAME, "--case", job["case"],
                             "--capability", "commit-writer:promotion", "--step", rehearsal.STEP, job["steps"][0]["run"],
                             "--output", rehearsal.OUTPUT, "--cpus", "1", "--memory", "128M", "--memory-limit", "256M")
        tip = repo.commit("Rehearsal job")
        repo.git("update-ref", "refs/itl/writer/v1/line", tip)
        subprocess.run(["jj", "git", "init", "--colocate"], cwd=repo.dir, capture_output=True, check=True)
        self.assertIn("operator selection", repo.pipeline("run", ident).stdout)
        self.assertIn("terminal", repo.pipeline("run", "--release-rehearsal", ident, check=False).stderr)
        view = json.loads(repo.pipeline("view", ident).stdout)
        self.assertEqual((view["jobs"][0]["state"], view["jobs"][0]["attempts"]), ("held", []))
        # Exercise the normal runner with a simulated terminal in the temporary checkout alone.
        operator = ("from unittest.mock import patch\nimport pipeline\n"
                    "with patch.object(pipeline, 'person_at_terminal', return_value=True):\n"
                    f"    raise SystemExit(pipeline.main(['run','--release-rehearsal','{ident}']))")
        ran = subprocess.run([sys.executable, "-c", operator], cwd=repo.dir, text=True, capture_output=True,
                             env=dict(os.environ, PYTHONPATH=str(repo.dir / "jobs"), ITL_ORIGINALS_OFF="1"),
                             timeout=30)
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        result = repo.result(ident, collected=False)
        self.assertEqual((result["status"], result["limits"]["memoryLimitBytes"]), ("passed", 256 << 20))
        out = repo.dir / "verification/.state/results" / ident / "outputs" / rehearsal.OUTPUT
        self.assertEqual(json.loads(out.read_text()), ["1.0", tip])
