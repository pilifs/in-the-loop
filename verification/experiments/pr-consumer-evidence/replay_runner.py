"""Exercise admission, preparation, interpretation, failure and retrieval in an isolated pipeline repository."""
import argparse
import json
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "jobs"))
from test_formats import Repo, pipeline


def replay():
    repo = Repo()
    try:
        # Only the workload boundary is a stand-in. Use the runner's real held-tree translation,
        # admission, export, evidence reader, attempt store, collector and public commands.
        adapter = repo.dir / "jobs/workloads/generic.py"
        with adapter.open("a") as f:
            f.write('''
def prepare(runner, job, source, work, result, entry):
    if job["title"] == "broken preparation":
        raise KeyError("private-fixture-marker")
    if job["title"] in ("read prepared tree", "prepare without a reader promise"):
        config, = entry["doors"]
        held, = core.json.loads(core.Path(config["config"]).read_bytes())["held"]
        original = core.readiness.door.held_file(held, "sample/1/input")
        (work / "prepared.txt").write_bytes(original.read_bytes())
''')
        sample = repo.dir / "declared-tree/sample/1/input"
        sample.parent.mkdir(parents=True)
        sample.write_text("from the declared tree")
        (repo.dir / "counts.py").write_text(
            'from pathlib import Path\nassert Path("prepared.txt").read_text() == "from the declared tree"\n'
            'for i in range(47): print(f"ok   file{i}.py: Ran {19 if i < 46 else 6} tests in 0.1s, OK")\n')
        modern = repo.submit2("read prepared tree", "test", "--tests", "880", "--test-reader",
                              "repository-test-runner", "--run", "python3 counts.py")
        prepared = repo.submit2("prepare without a reader promise", "build", "--run",
                                "test \"$(cat prepared.txt)\" = 'from the declared tree'")
        # The resolver is the stand-in. The actual runner verifies this tiny bundle and the
        # declared external tree, constructs the overlay and translates the door configuration.
        base = repo.dir / "empty-base"
        base.mkdir()
        tree = repo.dir / "declared-tree"
        operation = {"base": {"path": str(base)}, "reads": [{"path": str(tree), "sha256": pipeline.readiness.read_digest(tree)[0]}],
                     "door": {"held": [{"layout": "maven", "read": str(tree), "owns": True}]}}
        key = pipeline.readiness.key(operation)
        pipeline.write_json(repo.dir / pipeline.readiness.FOLDER / (key + ".json"), operation)
        store = pipeline.readiness.Store(repo.dir / "verification/.state/readiness")
        store.bundle(key).mkdir(parents=True)
        pipeline.write_json(store.receipt_path(key), {"schema": pipeline.readiness.RECEIPT, "key": key, "state": "ready",
                            "operation": operation, "bundle": {"files": [], "digest": pipeline.readiness.tree_digest([])}})
        for job_id, level in ((modern, 5), (prepared, 4)):
            spec = repo.job(job_id)
            spec["needs"] = [{"readiness": key}]
            spec["environment"] = {"network": "none"}
            with patch.object(pipeline, "ROOT", repo.dir):
                pipeline.stamp_format(spec)
            assert spec["format"] == level
            pipeline.write_json(repo.job_path(job_id), spec)
        legacy = repo.submit2("legacy input", "build", "--run", "true")
        table = repo.dir / "jobs/schema/job-format.json"
        current = table.read_bytes()
        old = json.loads(current)
        old["level"] = 3
        old["operation"] = {}
        old.pop("readers", None)
        old["introduced"].pop("steps.promises.tests.reader")
        table.write_text(json.dumps(old))
        repo.commit("older runner stand-in")
        held = repo.pipeline("run", "--rev", "HEAD", check=False).stdout
        assert modern + ": held:" in held and "repository-test-runner" in held and not list((repo.dir / "verification/.state/attempts" / modern).glob("*")), held
        assert prepared + ": held:" in held and not list((repo.dir / "verification/.state/attempts" / prepared).glob("*")), held
        repo.pipeline("collect")
        old_result = json.loads((repo.collected(legacy) / "result.json").read_bytes())
        assert old_result["status"] == "passed"
        table.write_bytes(current)
        failed = repo.submit2("broken preparation", "test", "--run", "false")
        consumer = repo.submit2("consumer exits nonzero", "test", "--tests", "2", "--test-reader", "repository-test-runner",
                                "--run", "echo 'ok   consumer.py: Ran 1 test in 0.1s, OK'; exit 1")
        repo.commit("compatible runner stand-in")
        compatible = repo.pipeline("run", "--rev", "HEAD", check=False)
        repo.pipeline("collect")
        results = json.loads(repo.pipeline("report", "--format", "json", modern, prepared, failed, consumer).stdout)["results"]
        by_id = {r["id"]: r for r in results}
        assert modern in by_id and prepared in by_id, compatible.stdout + compatible.stderr
        counted, stopped, exited = (by_id[i] for i in (modern, failed, consumer))
        assert by_id[prepared]["status"] == "passed" and "door.held.read" in by_id[prepared]["runnerRoles"]["capabilities"]
        tests, = counted["steps"][0]["evidence"]
        assert (counted["status"], tests["files"], tests["executed"]) == ("passed", 47, 880), counted["summary"]
        assert exited["status"] == "failed" and exited["steps"][0]["evidence"][0]["executed"] == 1
        assert any("exited 1, expected 0" in detail for detail in exited["attention"])
        assert stopped["status"] == "error" and not stopped["steps"]
        raw = json.loads((repo.collected(failed) / "result.json").read_bytes())
        failure = json.loads((repo.collected(failed) / raw["pipelineError"]["record"]).read_bytes())
        assert failure == raw["pipelineError"] and failure["stage"] == "prepare workload"
        assert "private-fixture-marker" not in json.dumps(raw) and failure["traceback"]
        saved = json.loads((Path(raw["attempt"]["folder"]) / "attempt.json").read_bytes())
        assert saved["pipelineError"] == failure and saved["runnerRoles"] == stopped["runnerRoles"]
        status = json.loads(repo.pipeline("status", failed, modern, "--rev", "HEAD", "--json").stdout)
        assert all(j["result"]["runnerRoles"] == by_id[j["id"]]["runnerRoles"] for j in status["jobs"])
        return {"kind": "isolated stand-ins", "held": next(l for l in held.splitlines() if modern + ": held:" in l),
                "preparationHeld": next(l for l in held.splitlines() if prepared + ": held:" in l),
                "oldAttemptCountForNewJob": 0, "legacy": old_result["runnerRoles"],
                "attempts": [{k: r[k] for k in ("id", "sourceCommit", "status", "runnerRoles", "pipelineError") if k in r}
                             for r in results], "counted": tests, "retrieved": ["attempt.json", "status", "report", "pipeline-error.json"]}
    finally:
        repo.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", type=Path)
    args = parser.parse_args()
    data = json.dumps(replay(), indent=2) + "\n"
    if args.record:
        args.record.write_text(data)
    else:
        print(data)
