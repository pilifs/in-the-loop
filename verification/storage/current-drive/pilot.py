"""Jobs for the first cold replay. All machine paths stay in the private closure."""
import argparse
import base64
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "jobs"))
import replay_storage as replay
import storage
import readiness

HERE = Path(__file__).resolve().parent
SPRING = "verification/merged-pr-links/t01-t10"
PROOF = SPRING + "/t05-effects"
SETUP = "verification/setups/concurrency-transfer-10/cases/"
CASES = {
    "spring": {"key": "1e015abb7d98c48c8e02f8d564a34ee0703f1d88d1c92815e40844c215137625",
               "harness": [PROOF + "/caller", PROOF + "/comparison.json", PROOF + "/replay_t05_effects.py",
                           SPRING + "/measurements/T05.json", SPRING + "/classpath.gradle",
                           "verification/setups/spring-boot-t01-t10/case_task.sh", "examples/tools/targets/public_comparison.py",
                           "examples/tools/targets/upgrade_replay.py", "examples/tools/targets/java/UpgradeObservation.java",
                           "examples/tools/targets/runtime_jdk.py", "examples/tools/targets/upgrade_claims.py"],
               "command": [sys.executable, PROOF + "/replay_t05_effects.py"]},
    "vertx": {"key": "456cc9f17411d487f25e48dba1d2e74621beb7748b841d3a370055f93c99b615",
              "harness": [SETUP + "t5-vertx-6112.json", SETUP + "t5-vertx-6112.rebuild.json", "jobs/case_task.py"],
              "command": [sys.executable, "jobs/case_task.py", SETUP + "t5-vertx-6112.json", "parent",
                          "verification/storage/current-drive/vertx-restored"]}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("seal", "replay"))
    parser.add_argument("case", choices=CASES)
    args = parser.parse_args()
    if not os.environ.get("VERIFY_ATTEMPT_ID"):
        parser.error("this pilot runs as a job")
    case = CASES[args.case]
    ref_file = HERE / (args.case + "-input.json")
    if args.action == "seal":
        pilot = Path.home() / ".local/share/in-the-loop/current-drive-pilot"
        router = storage.Router(pilot / "data", pilot / "journal")
        router.initialize()
        store = readiness.Store(Path.home() / ".cache/in-the-loop/readiness")
        receipt = json.loads((ROOT / f"verification/readiness/receipts/{case['key']}.json").read_bytes())
        ref = replay.prepare(router, ROOT, store, receipt, case["harness"])
        ref_file.write_text(json.dumps(replay.seal(router, ref), indent=2) + "\n")
    else:
        ref = json.loads(ref_file.read_bytes())
        with tempfile.TemporaryDirectory(dir=Path.home() / ".cache/in-the-loop/tmp") as tmp:
            scratch = Path(tmp)
            router = storage.Router(scratch / "data", scratch / "journal")
            router.initialize()
            reader = replay.artifacts.Reader(cache=scratch / "empty-cache")
            said = replay.replay(router, ref, ROOT, case["command"], scratch, reader)
            if args.case == "spring":
                proof = json.loads((ROOT / PROOF / "receipt.json").read_bytes())
                spec = json.loads((ROOT / PROOF / "comparison.json").read_bytes())["questions"][0]
                observations = proof["replay"]["deployments"]["pins"]["observations"]
                for row in observations:
                    assert row["outcome"] == spec["expected"][row["side"]]
                assert [r["prediction"] for r in observations] == ["matched", "matched"]
                said.update(observations=observations, diagnosticBytes=len(base64.b64decode(observations[0]["outcome"]["stdoutBytes"])))
            (HERE / (args.case + "-replay.json")).write_text(json.dumps(said, indent=2) + "\n")


if __name__ == "__main__":
    main()
