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
        storage.freeze(stage)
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



def transfer_measurements(ref, receipt, manifest, results):
    """Identify the encoder process by the full multiset of its verified object sizes
    within the producing attempt's interval. An ambiguous match is reported as such.
    """
    from collections import Counter, defaultdict
    from datetime import datetime, timedelta
    import transfer_budget
    result_path = next(results.glob("*/*/*/" + ref["producer"]["job"] + "/result.json"), None)
    if result_path is None:
        return {"state": "producing receipt unavailable"}
    job = json.loads(result_path.read_bytes())
    begin = datetime.fromisoformat(job["startedAt"])
    end = datetime.fromisoformat(receipt["captured_at"]) + timedelta(seconds=1)
    named = Counter(o["stored_bytes"] for o in manifest["objects"] if o["role"] != "manifest")
    groups = defaultdict(list)
    day = begin.date()
    while day <= end.date():
        path = transfer_budget.home() / ("requests-" + day.strftime("%Y%m%d") + ".jsonl")
        if path.is_file():
            with path.open() as lines:
                for line in lines:
                    r = json.loads(line)
                    if r["endpoint"] == "r2:" + receipt["custody"]["bucket"] and begin <= datetime.fromisoformat(r["at"]) < end:
                        groups[r["pid"]].append(r)
        day += timedelta(days=1)
    candidates = []
    for rows in groups.values():
        read = Counter(r.get("bytes", 0) for r in rows if r["method"] == "GET" and r["outcome"] == "ok")
        if named and not (named - read):
            puts = [r for r in rows if r["method"] == "PUT" and r["outcome"] in ("ok", "exists")]
            candidates.append({"payloadPutBytes": sum(r["bytes"] for r in puts),
                               "newPayloadPutBytes": sum(r["bytes"] for r in puts if r["outcome"] == "ok"),
                               "readbackBytes": sum(size * count for size, count in read.items()), "putRequests": len(puts)})
    return {"state": "identified", **candidates[0]} if len(candidates) == 1 else {"state": "ambiguous", "candidates": len(candidates)}


def measure_pilot(router):
    import contextlib
    import storage_drill
    result = {"inputs": []}
    with contextlib.closing(replay.artifacts.Archive()) as archive:
        for ref in storage.published_refs(ROOT, "ordinary"):
            with router.writer() as db:
                row = router.get(db, ref["key"])
                path = router.live(row)
                router.check_inode(row, path)
            contents = storage.measure(path)
            doc = replay.verified_receipt(replay.artifacts.Reader(journal=archive), ref)
            spool = archive.object_path("ordinary", doc["inventory"]["sha256"], "gzip")
            metered = transfer_measurements(ref, doc, replay.artifacts.Reader(journal=archive).manifest(doc),
                                             Path(os.environ.get("VERIFY_RUNNER_ROOT", ROOT)) / "verification/results")
            result["inputs"].append({"key": ref["key"], "meteredTransfer": metered, "role": ref["role"], "rawBytes": ref["bytes"],
                "archiveStoredBytes": ref["archiveBytes"], "local": contents,
                "retainedManifestSpoolBytes": spool.stat().st_size, "spoolAllocatedBytes": spool.stat().st_blocks * 512})
    # A full release of a verified, ordinary test generation. This volume has no production consumers.
    ref = json.loads((HERE / "transfer-input.json").read_bytes())
    with tempfile.TemporaryDirectory(dir=Path.home() / ".cache/in-the-loop/tmp") as tmp:
        base = Path(tmp)
        fresh = storage.Router(base / "data", base / "journal")
        fresh.initialize()
        reader = replay.artifacts.Reader(cache=base / "cold-cache")
        dest = replay.restore(fresh, ref, reader)
        before = storage.measure(dest)
        fresh.record_review(ref["key"], "disposable verified restore; complete generation retained by its producer and in the archive")
        def verified(row):
            replay.verified_receipt(reader, ref)
            return None
        plan = fresh.plan(verified, now=0)[0]
        fresh.release(ref["key"], plan["generation"], verified, now=0)
        bin_size = fresh.plan(verified, now=0)[0]["allocatedBytes"]
        assert bin_size == before["allocatedBytes"]
        fresh.undo(ref["key"])
        assert storage.measure(dest) == before
        fresh.release(ref["key"], plan["generation"], verified, now=0)
        freed = fresh.purge(ref["key"], enabled=True, eligible=verified, now=storage.GRACE + 1)
        result["release"] = {"before": before, "quarantinedBytes": bin_size, "quarantineFreedBytes": 0,
                             "afterPurgeBytes": 0, "unlinkedExclusiveBytes": freed}
        assert not dest.exists()
    vertx = json.loads((HERE / "vertx-input.json").read_bytes())
    provenance = json.loads((HERE / "transfer.json").read_bytes())["reconstruction"]
    with tempfile.TemporaryDirectory(dir=Path.home() / ".cache/in-the-loop/tmp") as tmp:
        base = Path(tmp)
        fresh = storage.Router(base / "data", base / "journal")
        fresh.initialize()
        observed = replay.replay(fresh, vertx, ROOT, CASES["vertx"]["command"], base, replay.artifacts.Reader(cache=base / "empty-cache"))
        artifact = json.loads((HERE / "vertx-restored/artifacts-parent.json").read_bytes())
        baseline = json.loads((HERE / "vertx-parent-control.json").read_bytes())
        now = replay.archives.rows_of(artifact)
        bounds = {name: replay.archives.bound(row, now.get(name, {})) for name, row in baseline["jars"].items()}
        if set(now) != set(bounds) or not all(bounds.values()) or artifact["revision"] != baseline["revision"]:
            raise storage.Held("restored parent differs from the pre-migration builds")
        info = json.loads((fresh.root / "inputs/ordinary" / vertx["key"] / "replay.json").read_bytes())
        rebuilt = info["operation"]["describes"]["rebuilt"]
        if (rebuilt["tree"] != provenance["outputDigest"] or
                sorted(r["commit"] for r in rebuilt["inputs"]) != sorted(r["commit"] for r in provenance["inputs"])):
            raise storage.Held("restored parent used different reconstructed inputs")
        result["vertxParent"] = {**observed, "revision": artifact["revision"], "binding": bounds, "rebuiltInputs": provenance}
    result["rotatingDrill"] = storage_drill.run(router, ROOT)
    (HERE / "capacity.json").write_text(json.dumps(result, indent=2) + "\n")


def reopen_key():
    """Recall a quarantined generation, then rebuild the same public key after a real local purge."""
    ref = json.loads((HERE / "transfer-input.json").read_bytes())
    key = ref["key"]
    with tempfile.TemporaryDirectory(dir=Path.home() / ".cache/in-the-loop/tmp") as tmp:
        base = Path(tmp)
        router = storage.Router(base / "data", base / "journal")
        router.initialize()
        reader = replay.artifacts.Reader(cache=base / "cache-one")
        path = replay.restore(router, ref, reader)
        before = router.explain(allocation=key)[0]["generation"]
        def eligible(row):
            replay.verified_receipt(reader, ref)
            return None
        router.release(key, before, eligible, now=0)
        class DuringGrace(replay.artifacts.Reader):
            def fetch(self, *args, **kwargs):
                raise AssertionError("recall during grace requested remote payload bytes")
        assert replay.restore(router, ref, DuringGrace(cache=base / "grace-cache")) == path
        assert router.explain(allocation=key)[0]["generation"] == before
        router.release(key, before, eligible, now=0)
        freed = router.purge(key, enabled=True, eligible=eligible, now=storage.grace_period() + 1)
        started = time.monotonic()
        assert replay.restore(router, ref, replay.artifacts.Reader(cache=base / "cache-two")) == path
        second = time.monotonic() - started
        after = router.explain(allocation=key)[0]["generation"]
        assert before != after and storage.measure(path, contents=True)["digest"] == ref["manifestDigest"]
        try:
            router.release(key, before, eligible)
        except storage.Held:
            pass
        else:
            raise AssertionError("earlier plan released the replacement")
    (HERE / "reopened-key.json").write_text(json.dumps({"key": key, "manifestDigest": ref["manifestDigest"],
        "archiveReceipt": ref["archiveReceipt"], "graceRecallPayloadReads": 0, "purgedExclusiveBytes": freed,
        "postPurgeColdRestoreSeconds": round(second, 3), "newGeneration": True, "stalePlanHeld": True}, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("seal", "replay", "transfer", "measure", "check-pin", "reopen"))
    parser.add_argument("case", choices=CASES)
    args = parser.parse_args()
    if not os.environ.get("VERIFY_ATTEMPT_ID"):
        parser.error("this pilot runs as a job")
    if args.action == "reopen":
        return reopen_key()
    if args.action == "check-pin":
        primary = json.loads((HERE / "vertx-new-pins.json").read_bytes())
        original = json.loads((ROOT / "verification/setups/concurrency-transfer-10/input-lock.json").read_bytes())
        ref = json.loads((HERE / "vertx-input.json").read_bytes())
        by_id = {row["id"]: row for row in original["entries"]}
        assert primary["state"] == "pinned"
        bound = []
        for row in primary["entries"]:
            if row["kind"] == "git-mirror":
                assert row["mirror"] == storage.VIRTUAL + ref["project"] + "/mirror.git" and row["how"] == "held"
            if row["kind"] == "revision":
                old = by_id[row["id"]]
                assert all(row[k] == old[k] for k in ("tree", "commit", "inMirror"))
                assert row["signature"]["state"] == old["signature"]["state"]
                assert row["signature"].get("fingerprint") == old["signature"].get("fingerprint")
                bound.append(row["commit"])
        assert sorted(bound) == sorted(ref["pins"].values())
        return
    case = CASES[args.case]
    ref_file = HERE / (args.case + "-input.json")
    if args.action in ("seal", "transfer", "measure"):
        import tomllib
        router = storage.Router.from_runner(tomllib.loads((HERE / "pilot.toml").read_text())["runner"])
        router.initialize()
        if args.action == "measure":
            return measure_pilot(router)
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
