"""A real runner and collector, including interruption after receipt creation and before index publication."""
import json
from pathlib import Path
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verification"))
from test_pipeline import Repo
import unittest
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Recovery(unittest.TestCase):
    @cost("tool")
    def test_two_submitters_and_two_observers_survive_interrupted_publication(self):
        repo = Repo()
        self.addCleanup(shutil.rmtree, repo.dir, True)
        cases = ["verification/projects/org/app/1/pins","verification/projects/org/app/2/pins"]
        for case in cases:
            directory = repo.dir / case
            directory.mkdir(parents=True)
            (directory / "comparison.json").write_text(json.dumps({"submittedAt":"2026-12-01T01:00:00Z"}))
        def submit(index):
            case = cases[index]
            command = 'mkdir -p "'+case+'/runs/$VERIFY_JOB_ID" && echo observed > "'+case+'/runs/$VERIFY_JOB_ID/value"'
            return repo.pipeline("submit", "--purpose", "test", "--case", str(index), "--title", "Same title",
                "--description","Publish the comparison's own observation.","--label","proof-line:"+case,
                "--label","proof-generation:"+str(index)*64,"--label","proof-producer:worker-"+str(index),
                "--run",command,"--output",case+"/runs","--memory","128M","--cpus","1").stdout
        with ThreadPoolExecutor(3) as pool:
            list(pool.map(submit,[0,1,0]))
        jobs = list((repo.dir/"verification/jobs").rglob("*.json"))
        self.assertEqual(len(jobs),2)
        repo.commit("Two same-title jobs, each with a different case")
        repo.pipeline("run")
        state = repo.dir/"verification/.state"
        archives = sorted((state/"assembly-attempts").glob("*/*/result.json"))
        self.assertEqual(len(archives),2)
        for p in archives:
            self.assertEqual(json.loads(p.read_bytes())["status"],"passed")
            shutil.rmtree(state/"results"/p.parents[1].name)
        before_seal = archives[0].parent
        staging = state / "assembly-staging" / before_seal.parent.name / before_seal.name
        staging.parent.mkdir(parents=True, exist_ok=True)
        before_seal.rename(staging)
        # Stop the collector at the next write. Its two sealed deliveries have already been applied by then.
        program = ("import argparse,sys;sys.path.insert(0,'jobs');import pipeline;"
                   "pipeline.write_index=lambda:(_ for _ in ()).throw(RuntimeError('fixture interrupt before index'));"
                   "pipeline.cmd_collect(argparse.Namespace(ids=[],json=True,state_dir=None,apply_failed=False))")
        import os, subprocess
        broken = subprocess.run([sys.executable,"-c",program],cwd=repo.dir,capture_output=True,text=True,
                                env={**os.environ,"VERIFY_MACHINE_CONFIG":"","ITL_ORIGINALS_OFF":"1"})
        self.assertIn("fixture interrupt before index",broken.stderr)
        repo.pipeline("collect","--json")
        repo.pipeline("collect","--reindex")
        self.assertEqual(len(list((repo.dir/"verification/assembly/attempts").glob("*/*/manifest.json"))),2)
        for i in range(2):
            notices=list((repo.dir/"verification/assembly/notifications"/("worker-"+str(i))).glob("*.json"))
            self.assertEqual(len(notices),1)
            self.assertEqual(json.loads(notices[0].read_bytes())["case"],cases[i])
        report = json.loads(repo.pipeline("report","--format","json").stdout)
        self.assertEqual([r["status"] for r in report["results"]],["passed","passed"])
        self.assertEqual(len(list((state/"assembly-attempts").glob("*/*/result.json"))),2)

        # A late delivery must retain its own receipt until its admission, even
        # when a later attempt already occupies the result path for that job.
        job = before_seal.parent.name
        current, = (repo.dir / "verification/results").rglob(job + "/result.json")
        newer = json.loads(current.read_bytes())
        newer["attempt"]["number"] += 1
        current.write_text(json.dumps(newer))
        src = state / "results" / job
        shutil.copytree(before_seal, src)
        held = json.loads(repo.pipeline("collect", "--keep-staged", "--json", job).stdout)
        self.assertEqual(held["stagedKept"], [job])
        self.assertNotEqual(repo.pipeline("collect", "--release-staged", job, check=False).returncode, 0)
        self.assertTrue((src / "result.json").is_file())
        repo.commit("Admit earlier attempt alongside the later receipt")
        repo.pipeline("collect", "--release-staged", job)
        self.assertFalse(src.exists())
        self.assertEqual(json.loads(current.read_bytes()), newer)


if __name__ == "__main__":
    unittest.main()
