"""Measure and prepare the three historical deployments on the configured pilot."""
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CONFIG = HERE.parent / "current-drive/pilot.toml"
sys.path.insert(0, str(ROOT / "jobs"))
import readiness
import replay_storage
import storage


def write(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def usage(repo, config, op):
    project = op["storage"]["project"]
    pr = op["describes"]["pullRequest"].split("/")[-1]
    env = {**os.environ, "VERIFY_CONFIG": str(config), "VERIFY_REPO": str(repo)}
    query = subprocess.check_output([sys.executable, ROOT / "jobs/pipeline.py", "storage", "explain",
                                     "--project", project, "--pr", pr], env=env, cwd=repo)
    return json.loads(query)


def main(case):
    if not os.environ.get("VERIFY_ATTEMPT_ID"):
        raise SystemExit("prepare runs as a verification job")
    op_file = HERE / "operations" / (case + ".json")
    op = json.loads(op_file.read_bytes())
    os.environ["VERIFY_CONFIG"] = str(CONFIG)
    router = storage.configured()
    router.verify()
    before = usage(ROOT, CONFIG, op)
    receipt = HERE / (case + "-ready.json")
    with router.staging("storage-hardening", "verify original archive inputs in a disposable resolver workspace") as scratch:
        desc = op["describes"]
        router.reference(scratch.name, project=desc["project"], pr=desc["pullRequest"].split("/")[-1],
                         job=os.environ["VERIFY_JOB_ID"], task="input preparation", parent=desc["revisions"]["parent"],
                         landed=desc["revisions"]["fix"])
        subprocess.run([sys.executable, ROOT / "jobs/readiness.py", "resolve", op_file, "--work", scratch / "resolve",
                        "--receipt", receipt], cwd=ROOT, check=True)
    public = json.loads(receipt.read_bytes())
    if public.get("state") != "ready":
        raise ValueError("the resolver withheld the original deployment")
    for field in ("storageRef", "metadata"):
        replay_storage.verified_receipt(replay_storage.artifacts.Reader(), public[field])
    write(HERE / (case + "-preparation.json"), {
        "producer": replay_storage.producer(), "project": op["storage"]["project"],
        "key": readiness.key(op), "before": before, "prepared": usage(ROOT, CONFIG, op),
        "verified": {name: public[name]["archiveReceipt"] for name in ("storageRef", "metadata")},
    })


if __name__ == "__main__":
    main(sys.argv[1])
