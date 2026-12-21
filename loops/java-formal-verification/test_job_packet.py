"""A real disposable submission, followed by a receiver with only the disclosed bytes."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "verification")]
import job_packet
import protection
import test_pipeline
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Recipient(unittest.TestCase):
    @cost("tool")
    def test_the_submitting_workspace_can_disappear(self):
        repo = test_pipeline.Repo()
        repo.ENTRY = "jobs/pipeline.py"
        self.addCleanup(repo.close)
        base = Path(self.enterContext(TemporaryDirectory()))
        case = next(iter(protection.cohort()["reviews"]))
        scope = job_packet.digest(b"single-packet\0" + os.fsencode(repo.dir.resolve()))
        group = base / "group"
        group.write_text("0::/feature-loop-single-packet.scope/sub\n")
        questions = {}
        for key in ("uniform", "formal"):
            name = protection.identity(case, key)
            path = key + ".json"
            (repo.dir / path).write_text(json.dumps(dict(question=name, observation="fixture")))
            questions[name] = ([path], "evidence/" + path)
        job = repo.submit("Retain two question observations", "--purpose", "build", "--session", "fixture",
                          "--output", "evidence", "--run", "mkdir evidence && cp uniform.json formal.json evidence/",
                          env=dict(VERIFY_CGROUP_FILE=str(group), ITL_JOB_TURN=scope + ":2:7"))
        original = repo.commit("Submit the two observations")
        repo.pipeline("run", "--rev", "HEAD")
        repo.pipeline("collect")
        (repo.dir / "uniform.json").write_text("later inputs")
        packet = base / "private"
        pin = job_packet.capture(repo.dir, repo.collected(job) / "result.json", packet, questions)
        repo.close()
        reader = base / "read.py"
        shutil.copy(HERE / "job_packet.py", reader)

        def read(code):
            process = subprocess.run([sys.executable, "-IS", reader, packet, pin], cwd=base, capture_output=True,
                                     env={"PATH": "", "HOME": str(base)})
            self.assertEqual(process.returncode, code, process.stderr)
            return json.loads(process.stdout)

        replay = read(0)
        self.assertEqual(replay["source"], "original inputs verified")
        self.assertEqual(replay["sourceCommit"], original)
        self.assertEqual(replay["attribution"], dict(run="single-packet", turn=dict(leg=2, cycle=7)))
        self.assertEqual(replay["answers"], {k: dict(supported=True, gaps=[],
                         evidence=job_packet.digest(json.dumps(dict(question=k, observation="fixture")).encode()))
                         for k in questions})
        first, other = questions
        with self.assertRaises(ValueError):
            job_packet.replay(packet, "0" * 64)
        for i, damage, reason in [(2, None, "missing input"), (2, b"wrong", "damaged input"),
                                  (4, b"wrong", "damaged output"), (0, None, "missing receipt"), (6, None, "unverified Git origin")]:
            path = packet / str(i)
            saved = path.read_bytes()
            if damage is None:
                path.unlink()
            else:
                path.write_bytes(damage)
            answers = read(1)["answers"]
            self.assertFalse(answers[first]["supported"])
            self.assertIn(reason, answers[first]["gaps"][0])
            self.assertEqual(answers[other]["supported"], i not in (0, 6))
            path.write_bytes(saved)

    def test_matching_maven_descriptions_do_not_restore_source_identity(self):
        cases = [case for case in protection.cohort()["reviews"] if "apache/maven/12744/" in case]
        self.assertEqual(len(cases), 2)
        for case in cases:
            attempt, = json.loads((ROOT / case / "review.json").read_bytes())["attempts"]
            record = protection.review_order.receipt(ROOT, attempt)
            spec = (ROOT / record["job"]["path"]).read_bytes()
            answer = job_packet.reconstruct(record, spec, "the public job describes the absent private revision")
            self.assertEqual(answer["source"], "checked reconstruction")
            self.assertEqual(answer["attribution"]["turn"], "unknown")
            self.assertFalse(answer["supported"])
            self.assertEqual(job_packet.reconstruct(record, b"damaged", "same job")["source"], "unavailable")


if __name__ == "__main__":
    unittest.main()
