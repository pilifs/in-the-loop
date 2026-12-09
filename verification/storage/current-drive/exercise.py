"""Exercise the writer and cleanup under concurrent readers on an empty disk directory."""
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import tempfile
import sys
import time
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "jobs"))
import storage


def must_hold(call):
    try:
        call()
    except storage.Held as exc:
        return str(exc)
    raise AssertionError("operation unexpectedly succeeded")


def run(base):
    r = storage.Router(base / "volume", base / "journal")
    r.initialize()
    owner = "github.com/example/spring"
    fork = "github.com/other/spring"
    key = hashlib.sha256(b"exact-pins/task/toolchain/reads/ordinary").hexdigest()
    blob = b"verified input" * 8192

    def prepare(pr):
        with tempfile.TemporaryDirectory(dir=r.root / "staging") as t:
            stage = Path(t) / "verified"
            stage.mkdir()
            (stage / "bundle").write_bytes(blob)
            ref = r.publish(stage, key, "resolver", role="prepared-input")
        r.reference(key, project=owner, pr=pr, job="pr-" + pr, task="compile")
        return ref

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        a, b = pool.map(prepare, ["1", "2"])
    assert a == b and len(r.explain(project=owner)[0]["references"]) == 2
    assert not r.explain(project=fork) and not r.explain(allocation=key, access="blind-other")
    r.rename_project(owner, "github.com/renamed/spring")
    assert r.explain(project=owner) == r.explain(project="github.com/renamed/spring")
    jobs = [r.allocate("work", job, "private build") for job in ("pr-1", "pr-2", "pr-1", "fork", "nightly")]
    for i, job in enumerate(jobs):
        (Path(job["path"]) / "out").write_text(str(i))
    assert [int((Path(j["path"]) / "out").read_text()) for j in jobs] == list(range(5))
    x = r.allocate("scratch", "example", "failed caller")
    path = Path(x["path"])
    (path / "probe").write_bytes(blob)
    original = storage.measure(path, contents=True)
    assert r.plan()[-1]["state"] == "live"
    r.record_review(x["id"], "case retained the assertion and exact result")
    plan = next(p for p in r.plan() if p["id"] == x["id"])
    reader = r.lease(x["id"], "late reader")
    late = must_hold(lambda: r.release(x["id"], plan["generation"]))
    r.finish(reader)
    stale = must_hold(lambda: r.finish(reader, "stale producer"))
    for after in (False, True):
        rename = storage.os.rename
        def crash(src, dst):
            if after:
                rename(src, dst)
            raise InterruptedError()
        try:
            with patch.object(storage.os, "rename", crash):
                r.release(x["id"], x["generation"], now=10)
        except InterruptedError:
            pass
        with r.writer():
            pass  # restart finishes the recorded intent
        recovered = next(p for p in r.plan() if p["id"] == x["id"])
        assert recovered["state"] == "quarantined" and recovered["allocatedBytes"] == original["allocatedBytes"]
        path.mkdir()
        (path / "new").write_text("occupied")
        collision = must_hold(lambda: r.undo(x["id"]))
        assert (path / "new").read_text() == "occupied"
        path.rename(path.with_name("preserved-" + str(after)))
        r.undo(x["id"])
        assert storage.measure(path, contents=True) == original
    r.release(x["id"], x["generation"], now=10)
    early = must_hold(lambda: r.purge(x["id"], enabled=True, now=10 + storage.GRACE - 1))
    freed = r.purge(x["id"], enabled=True, now=10 + storage.GRACE)
    assert freed == original["exclusiveBytes"]
    capacity = admission_drill(r, base)
    lessons = review_drill(r, Path(__file__).resolve().parents[3])
    shared = shared_resolution(r, base) if os.environ.get("VERIFY_JOB_ID") else {"state": "reserved for the isolated runner"}
    download = download_drill(base, Path(__file__).resolve().parents[3]) if os.environ.get("VERIFY_JOB_ID") else None
    import archive_controls
    archive_root = base / "archive-fixture"
    archive_root.mkdir()
    archive_faults = archive_controls.exercise(archive_root)
    attempts = runner_drill(r, base, Path(__file__).resolve().parents[3]) if os.environ.get("VERIFY_JOB_ID") else None
    import shutil
    source = storage.Router(base / "move-source", base / "move-journal")
    source.initialize()
    a = source.allocate("scratch", "relocation", "copy control")
    (Path(a["path"]) / "sample").write_text("fixed")
    copy = storage.Router(base / "move-copy", source.control)
    shutil.copytree(source.root, copy.root)
    copy.bind_copy(source.root)
    assert copy.explain(allocation=a["id"])[0]["generation"] == a["generation"]
    assert "substituted" in must_hold(source.verify)
    before_loss = r.dbfile.with_name("inventory.before-loss")
    r.dbfile.rename(before_loss)
    assert "journal" in must_hold(r.verify)
    r.reconcile([])
    assert all(p["references"] for p in r.plan() if p["state"] == "live")
    moved = base / "disconnected"
    r.root.rename(moved)
    missing = must_hold(lambda: r.allocate("work", "job", "new attempt"))
    assert not r.root.exists()
    r.root.mkdir()
    substitution = must_hold(lambda: r.allocate("work", "job", "new attempt"))
    assert list(r.root.iterdir()) == []
    return {"schema": "storage-exercise/v1", "simultaneousPRs": 2, "publishedGenerations": 1,
            "distinctWritableAttempts": len(jobs), "ownerIsolation": True, "staleHolder": stale,
            "lateLease": late, "missingRoot": missing, "substitutedRoot": substitution,
            "crashBeforeAndAfterRename": True, "collision": collision, "graceHold": early,
            "capacity": capacity, "transferDownload": download, "normalRunner": attempts, "archiveFaults": archive_faults, "review": lessons, "resolution": shared, "journalRecoveryHeld": True, "verifiedCopyPreservedGeneration": True,
            "before": original, "quarantineFreedBytes": 0, "purgeUnlinkedExclusiveBytes": freed}



def admission_drill(r, base):
    """Apply the thresholds to a disposable budget. Reserve the rest of the drive so the test
    allocation consumes its small headroom without filling the machine's actual filesystem."""
    import os
    import storage_capacity
    fs = os.statvfs(r.root)
    device = r.root.stat().st_dev
    available = fs.f_bavail * fs.f_frsize
    floor, recover = 16 << 20, 32 << 20
    allowance = 48 << 20
    reservation = {"device": device, "unusedBytes": available - allowance, "unusedInodes": 0, "owner": "disposable budget"}
    def ask(size, usage=allowance):
        live = os.statvfs(r.root)
        # Account for unrelated writes by the rest of this same shared filesystem.
        reservation["unusedBytes"] = live.f_bavail * live.f_frsize - usage
        return storage_capacity.capacity(r, size, floor, recover, reservations=[reservation], enforce=True)
    assert not ask(1)["deferred"]
    a = r.allocate("scratch", "capacity", "fill only the disposable headroom")
    fill = Path(a["path"]) / "blocks"
    with fill.open("wb") as f:
        os.posix_fallocate(f.fileno(), 0, 36 << 20)
    used = fill.stat().st_blocks * 512
    low = ask(1, allowance - used)
    assert low["deferred"] and ask(1, floor + 1)["deferred"]
    fill.unlink()  # the test producer frees its own disposable filler
    resumed = ask(1)
    assert not resumed["deferred"]
    inode_block = storage_capacity.capacity(r, 0, 0, 0, inodes=fs.f_favail + 1, enforce=True)
    assert inode_block["deferred"]
    return {"incrementalBlocksBytes": used, "floor": floor, "recover": recover, "deferredAt": allowance-used,
            "resumedAt": allowance, "inodeDeferral": True}


def shared_resolution(r, base):
    import os
    import subprocess
    import readiness
    spec = base / "run.toml"
    spec.write_text("[runner]\ndata_root = " + json.dumps(str(r.root)) + "\nstorage_journal = " + json.dumps(str(r.control)) + "\n")
    project, pins = "github.com/made-up/shared", {"parent": "1" * 40, "fix": "2" * 40}
    physical = base / "build-input"
    physical.mkdir()
    (physical / "input").write_text("declared read\n")
    def operation(pr):
        return {"schema": readiness.OPERATION, "level": "builds", "title": "exercise a real resolution", "consumer": pr,
                "describes": {"project": project, "pullRequest": "https://" + project + "/pull/" + pr, "case": pr,
                              "revisions": pins, "task": "compile"}, "base": {"path": str(physical)},
                "reads": [{"path": str(physical / "input"), "sha256": storage.digest_file(physical / "input")}],
                "storage": {"version": 1, "access": "ordinary", "project": project},
                "view": {"env": "PROOF_VIEW"}, "task": {"steps": [{"name": "build", "run": 'cat "$PROOF_VIEW/input" > "$ITL_READINESS_OUT/built"'}]},
                "outputs": [{"path": "built"}]}
    first, second = operation("10"), operation("11")
    k = readiness.key(first)
    assert readiness.key(second) == k
    altered = operation("11")
    altered["reads"][0]["sha256"] = "0" * 64
    assert readiness.key(altered) != k
    archive_env = {"ITL_ORIGINALS_OFF": "", "ITL_ORIGINALS_HOME": str(base / "test-archive"),
                   "ITL_ORIGINALS_STORE": "dir:" + str(base / "test-remote"), "ITL_ORIGINALS_CACHE": str(base / "test-cache"),
                   "ITL_ORIGINALS_RESERVE": "0", "ITL_TRANSFERS_HOME": str(base / "transfer-budget")}
    def run(op):
        work = base / ("pr-" + op["consumer"])
        work.mkdir()
        arg = work / "operation.json"
        arg.write_text(json.dumps(op))
        report = work / "receipt.json"
        started = time.monotonic()
        subprocess.run([sys.executable, readiness.__file__, "resolve", str(arg), "--store", str(base / "legacy"),
                        "--work", str(base / ("resolve-" + op["consumer"])), "--receipt", str(report)],
                       env={**os.environ, **archive_env, "VERIFY_CONFIG": str(spec), "ITL_FETCH_ALLOW": "[]"}, cwd=work,
                       stdout=subprocess.DEVNULL, check=True)
        return {**json.loads(report.read_bytes()), "measuredSeconds": time.monotonic() - started}
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        pair = list(executor.map(run, (first, second)))
    assert all(x["state"] == "ready" for x in pair) and sum(x.get("reused", False) for x in pair) == 1
    # Both tasks bind the same consumer-visible digest. Each public receipt points to the generation.
    assert pair[0]["storageRef"] == pair[1]["storageRef"]
    warm = run(operation("12"))
    assert warm["reused"]
    cold = next(record for record in pair if not record.get("reused"))
    with patch.dict(os.environ, archive_env):
        assert pair[0]["metadata"]["archiveReceipt"] and not any(s in json.dumps(pair[0]) for s in (str(base), "build-input"))
        fresh = storage.Router(base / "new-data", base / "new-journal")
        fresh.initialize()
        repo = base / "fresh-checkout"
        public = repo / readiness.FOLDER / "receipts" / (k + ".json")
        public.parent.mkdir(parents=True)
        public.write_text(json.dumps({key: value for key, value in pair[0].items() if key != "measuredSeconds"}))
        store = readiness.Store(base / "absent-legacy", fresh)
        assert store.restore_ready(k, repo) and not store.verify(k)
        for path in [fresh.root, fresh.control]:
            assert path.is_dir()
    return {"operation": k, "preparations": 1, "consumers": len(pair), "distinctDigestControl": True,
            "publicReceiptBytes": len(public.read_bytes()), "privateMetadataColdRestored": True,
            "coldPrepareSeconds": round(cold["measuredSeconds"], 3), "warmPrepareSeconds": round(warm["measuredSeconds"], 3)}


def review_drill(r, repo):
    sys.path.append(str(repo / "llm-dlc/tools"))
    import project_pr
    import re

    symptom = "diagnostic"
    adjacent = "https://github.com/spring-projects/spring-boot/pull/50194"
    matches = [repo / p for p in project_pr.project_hints(repo, adjacent) if symptom in (repo / p).read_text().lower()]
    lesson = next(p for p in matches if "exception chain" in p.read_text().lower())
    links = [lesson.parent / url for url in re.findall(r"\]\(([^)]+)\)", lesson.read_text())]
    assert all(p.resolve().is_file() for p in links)
    reviewed = []
    for job, outcome in (("20261129-214500-boot-t-public-t05-d69d49b0", "failed"),
                         ("20261201-023714-replay-the-t05-4-stdout-exception-and-fi", "passed")):
        result_file = next((repo / "verification/results").glob("*/*/*/" + job + "/result.json"))
        result = json.loads(result_file.read_bytes())
        assert result["status"] == outcome
        sample = r.allocate("scratch", job, "reviewed T05 caller and receipt", "T05")
        evidence = {"job": job, "status": outcome, "issue": "Caller exited 1" if outcome == "failed" else "matched both sides",
                    "worked": "record stdout, the exception chain and the destination in one call",
                    "reuseWhen": "a command prints a diagnostic before it exits",
                    "evidence": str(result_file.relative_to(repo))}
        (Path(sample["path"]) / "review.json").write_text(json.dumps(evidence) + "\n")
        r.record_review(sample["id"], "lesson retained in " + str(lesson.relative_to(repo)))
        row = next(x for x in r.plan() if x["id"] == sample["id"])
        assert not row["references"]
        reviewed.append({"outcome": outcome, "job": job, "exclusiveBytes": row["exclusiveBytes"], "reason": row["reason"]})
    return {"query": symptom, "consumer": adjacent, "matched": str(lesson.relative_to(repo)),
            "openedEvidence": [str(p.resolve().relative_to(repo)) for p in links], "reviewed": reviewed,
            "application": "T06 inspects the path after dispatch and checks its type separately. It reuses the single-invocation observation method."}


def download_drill(base, repo):
    """Use the real pinned transfer-10 distribution with an isolated downloader and budget."""
    import io
    import threading
    import assembly_capacity as cap
    import readiness
    import pipeline
    from unittest.mock import patch
    lock = json.loads((repo / "verification/setups/vf128-wrapper-readiness/input-lock.json").read_bytes())
    pin = next(e for e in lock["entries"] if e.get("kind") == "maven-distribution" and e.get("sha256"))
    record = json.loads((repo / "verification/setups/vf128-wrapper-readiness/setup-record.json").read_bytes())
    key = next(r["key"] for r in record["ready"] if r["case"] == "x1-flink-29386")
    file = readiness.Store(Path.home() / ".cache/in-the-loop/readiness").bundle(key) / pin["as"]
    assert readiness.digest(file) == pin["sha256"]
    spec = {"path": "maven.zip", "url": pin["url"], "sha256": pin["sha256"]}
    state = base / "ledger"
    (state / "claims").mkdir(parents=True)
    cap.configure(state, {"downloads": 1})
    job = "storage-admission-case"
    claim = state / "claims" / job
    claim.write_text(json.dumps({"generation": "fixture", "resources": cap.demand(0, 0)}))
    occupied = state / "claims/occupied"
    occupied.write_text(json.dumps({"resources": cap.demand(0, 0, download=1)}))
    assert pipeline.download_at_start({"workload": "resolution", "labels": {"download-admission": ["on-miss"]},
                                       "schema": pipeline.JOB_SCHEMA_V2, "steps": [{"network": "fetch"}]}) == 0
    allow = ["https://repo.maven.apache.org/"]
    store = readiness.Store(base / "held")
    store.pool(pin["url"], file, "verified wrapper digest")
    for name in ("warm-stage", "cold-stage"):
        (base / name).mkdir()
    called = threading.Event()
    class Transport:
        def open(self, url, timeout):
            response = io.BytesIO(file.read_bytes())
            response.headers = {}
            response.geturl = lambda: url
            assert json.loads(claim.read_bytes())["resources"]["downloads"] == 1
            called.set()
            return response
    env = {"ITL_DOWNLOAD_STATE": str(state), "VERIFY_JOB_ID": job, "ITL_DOWNLOAD_CLAIM": "fixture",
           "ITL_FETCH_QUEUE": str(base / "fetch.lock")}
    with patch.dict(os.environ, env), patch.object(readiness, "build_opener", return_value=Transport()):
        warm = readiness.fetch_pinned(spec, base / "warm-stage", allow, store)
        assert not called.is_set()
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            waiting = pool.submit(readiness.fetch_pinned, spec, base / "cold-stage", allow, readiness.Store(base / "cold"))
            time.sleep(0.35)
            assert not called.is_set() and not waiting.done()
            occupied.unlink()
            cold = waiting.result(timeout=10)
        assert called.is_set() and cold["bytes"] == warm["bytes"]
        assert readiness.digest(base / "cold-stage/maven.zip") == readiness.digest(base / "warm-stage/maven.zip") == pin["sha256"]
        assert not json.loads(claim.read_bytes())["resources"]["downloads"]
        waited = readiness.NOTICED["downloadWaitSeconds"]
    return {"distribution": pin["id"], "heldInputUsedDownloadSlots": 0, "cacheMissAcquiredSlot": True,
            "downloadWaitSeconds": round(waited, 3), "transport": "local stand-in serving the pinned distribution"}

def runner_drill(r, base, repo):
    # Use the repository's tiny real runner fixture, with a volume shared by the two PR jobs.
    import shutil
    sys.path.append(str(repo / "verification"))
    from test_pipeline import Repo
    with patch.object(tempfile, "tempdir", str(base)), patch.dict(os.environ, {"ITL_ORIGINALS_OFF": "1", "VERIFY_CONFIG": ""}):
        fixture = Repo(data_root=str(r.root), storage_journal=str(r.control), memory_floor="0",
                       disk_mode="report", disk_floor="0", disk_recover="0")
        try:
            shutil.copyfile(repo / "verification/capture.py", fixture.dir / "verification/capture.py")
            peer = r.allocate("scratch", "peer", "access control", access="case-" + "b" * 64)
            sentinel = Path(peer["path"]) / "sentinel"
            sentinel.write_text("fixture")
            jobs = [fixture.submit(f"PR {pr}", "--purpose", "maintenance", "--network", "host" if pr == "10" else "none", "--label", "project:shared",
                                   "--label", "pr:" + pr, "--step", "private output",
                                   f'test ! -e "{sentinel}" && test -w "$TMPDIR" && sleep 2 && echo "$VERIFY_ATTEMPT_ID" > artifact && echo probe > kept-harness.txt',
                                   "--output", "artifact") for pr in ("10", "11")]
            fixture.commit("two proof-storage consumers")
            fixture.pipeline("run", "--rev", "HEAD", *jobs)
            seen = [fixture.result(job, collected=False) for job in jobs]
            assert all(x["status"] == "passed" for x in seen), [x["summary"] for x in seen]
            fixture.pipeline("collect")
            ids = []
            for job in jobs:
                result = fixture.result(job)
                key = result["storage"]["allocation"]
                ids.append(key)
                assert (r.root / "work" / job / key / "work/artifact").read_text().strip() == key
                assert result["storage"]["review"]["members"] >= 1
            assert seen[0]["startedAt"] < seen[1]["finishedAt"] and seen[1]["startedAt"] < seen[0]["finishedAt"]
            return {"parallelJobs": len(jobs), "privateCollectedOutputs": len(set(ids)), "reviewGroups": len(ids),
                    "otherCaseHiddenOnHostNetwork": True, "otherCaseHiddenOffline": True}
        finally:
            fixture.close()


if __name__ == "__main__":
    drive = Path.home() / ".cache/in-the-loop/tmp" if os.environ.get("VERIFY_JOB_ID") else None
    with tempfile.TemporaryDirectory(dir=drive) as tmp:
        print(json.dumps(run(Path(tmp)), indent=2))
