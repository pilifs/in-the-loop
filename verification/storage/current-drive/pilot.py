"""Jobs for the first cold replay. All machine paths stay in the private closure."""
import argparse
import base64
import json
import os
import subprocess
import time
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


def transfer(router):
    import catalog_inputs
    import setup
    import template

    def load(batch, record):
        return json.loads((ROOT / "verification/setups" / batch / record).read_bytes())

    batch = "concurrency-transfer-10"
    request, lock = load(batch, "request.json"), load(batch, "input-lock.json")
    cases = []
    start = time.monotonic()
    for case in request["cases"]:
        source = setup.source_of(request, case["source"])
        old = Path(source["mirror"]).expanduser()
        pin = case["revisions"]
        opts = template.options_of(case) or {}
        def choices(mirror):
            return {side: template.detect(mirror, sha, opts.get("base", "")) for side, sha in pin.items()}
        before = choices(old)
        mirror = replay.migrate_mirror(router, storage.project_id(source["url"]), old, pin.values())
        after = choices(mirror)
        if after != before:
            raise ValueError("setup decisions changed in the new mirror: " + case["case"])
        cases.append({"case": case["case"], "pins": pin, "before": before, "after": after})
    migrated = time.monotonic() - start
    start = time.monotonic()
    for case in request["cases"]:
        source = setup.source_of(request, case["source"])
        replay.migrate_mirror(router, storage.project_id(source["url"]), Path(source["mirror"]).expanduser(), case["revisions"].values())
    warm = time.monotonic() - start
    store = readiness.Store(Path.home() / ".cache/in-the-loop/readiness")
    wrapper = load("vf128-wrapper-readiness", "input-lock.json")
    wrapper_key = next(r["key"] for r in load("vf128-wrapper-readiness", "setup-record.json")["ready"] if r["case"] == "x1-flink-29386")
    rx = load("transfer-10-rxjava-jdk26", "input-lock.json")
    with tempfile.TemporaryDirectory(dir=router.root / "staging") as tmp:
        stage = Path(tmp) / "closure"
        stage.mkdir()
        catalog = catalog_inputs.capture_tools(ROOT, store, stage, request, lock, wrapper, wrapper_key, rx)
        before = catalog_inputs.verify(stage, Path(tmp) / "before")
        case = next(c for c in request["cases"] if c["case"] == "t5-vertx-6112")
        ready = store.receipt(CASES["vertx"]["key"])
        rebuilt = ready["operation"]["describes"]["rebuilt"]
        reconstruction = setup.rebuilt_manifest(request, case, lock, {"key": rebuilt["receipt"], "sha256": rebuilt["tree"]})
        for i, entry in enumerate(reconstruction["inputs"]):
            named = next(r for r in request["sources"] if storage.project_id(r["url"]) == entry["repository"])
            dest = stage / "rebuild" / str(i)
            dest.parent.mkdir(exist_ok=True)
            replay.git_snapshot(Path(named["mirror"]).expanduser(), [entry["commit"]], dest)
            entry["member"] = str(dest.relative_to(stage))
        recipe = ROOT / SETUP / "t5-vertx-6112.rebuild.json"
        replay.copy_input(recipe, stage / "rebuild/recipe.json")
        reconstruction["recipeSha256"] = storage.digest_file(recipe)
        (stage / "rebuild/manifest.json").write_bytes(replay.immutable.encoded(reconstruction))
        replay.frozen(stage)
        key = replay.immutable.digest(replay.immutable.encoded({"role": "setup-tools", "manifest": storage.measure(stage, contents=True)["digest"]}))
        ref = {**router.publish(stage, key, "pin-job", role="setup-tools"), "producer": replay.producer(),
               "project": "github.com/eclipse-vertx/vert.x", "pr": "6112"}
        ref = replay.seal(router, ref)
    with tempfile.TemporaryDirectory(dir=Path.home() / ".cache/in-the-loop/tmp") as tmp:
        scratch = Path(tmp)
        fresh = storage.Router(scratch / "data", scratch / "journal")
        fresh.initialize()
        restored = replay.restore(fresh, ref, replay.artifacts.Reader(cache=scratch / "empty-cache"))
        after = catalog_inputs.verify(restored, scratch / "gpg")
        if before != after:
            raise ValueError("signature coverage or tool pins changed after restore")
        for entry in reconstruction["inputs"]:
            subprocess.run(["git", "-C", restored / entry["member"], "cat-file", "-e", entry["commit"] + "^{tree}"], check=True)
    (HERE / "transfer-input.json").write_text(json.dumps(ref, indent=2) + "\n")
    (HERE / "transfer.json").write_text(json.dumps({"cases": cases, "coldMirrorAndDetectionSeconds": migrated,
        "warmPinCheckSeconds": warm, "reconstruction": reconstruction, "sourceRepositories": setup.repository_map(request),
        "toolAndSignatureControl": after}, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("seal", "replay", "transfer"))
    parser.add_argument("case", choices=CASES)
    args = parser.parse_args()
    if not os.environ.get("VERIFY_ATTEMPT_ID"):
        parser.error("this pilot runs as a job")
    case = CASES[args.case]
    ref_file = HERE / (args.case + "-input.json")
    if args.action in ("seal", "transfer"):
        pilot = Path.home() / ".local/share/in-the-loop/current-drive-pilot"
        router = storage.Router(pilot / "data", pilot / "journal")
        router.initialize()
        if args.action == "transfer":
            return transfer(router)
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
