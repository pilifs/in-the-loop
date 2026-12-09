"""Exercise the writer and cleanup under concurrent readers on an empty disk directory."""
import concurrent.futures
import hashlib
import json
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
            "before": original, "quarantineFreedBytes": 0, "purgeUnlinkedExclusiveBytes": freed}


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(run(Path(tmp)), indent=2))
