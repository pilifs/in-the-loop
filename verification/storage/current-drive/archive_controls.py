"""Exercise failed readback, interrupted sealing and cold restore with a private store fixture."""
import contextlib
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "jobs"))
import replay_storage as replay
import storage


def exercise(tmp):
    router = storage.Router(tmp / "volume", tmp / "inventory")
    router.initialize()
    stage = router.root / "staging/probe"
    stage.mkdir()
    (stage / "tool").write_bytes(b"test distribution" * 100000)
    storage.freeze(stage)
    key = storage.digest_file(stage / "tool")
    ref = router.publish(stage, key, "resolver", role="toolchain")
    ref["producer"] = {"revision": None, "job": None, "attempt": None}
    with patch.dict(os.environ, {"ITL_ORIGINALS_HOME": str(tmp / "archive"), "ITL_ORIGINALS_CACHE": str(tmp / "cache"),
                                 "ITL_ORIGINALS_STORE": "dir:" + str(tmp / "remote"), "ITL_ORIGINALS_RESERVE": "0",
                                 "ITL_TRANSFERS_HOME": str(tmp / "budget")}):
        os.environ.pop("ITL_ORIGINALS_OFF", None)
        archives = replay.artifacts
        original_put = archives.DirStore.put_if_absent
        def interrupted(self, *a, **kw):
            original_put(self, *a, **kw)
            raise InterruptedError("transfer interrupted before readback")
        try:
            with patch.object(archives.DirStore, "put_if_absent", interrupted):
                replay.seal(router, ref)
        except InterruptedError:
            pass
        assert router.explain(allocation=key)[0]["archiveReceipt"] is None
        good = replay.seal(router, ref)
        with contextlib.closing(archives.Archive()) as journal:
            local_count, streamed_count, bad = journal.verify_spool([good["archiveReceipt"]])
            assert local_count >= 1 and streamed_count >= 1 and not bad
            reader = archives.Reader(cache=tmp / "consumer-cache", journal=journal)
            doc = replay.verified_receipt(reader, good)
            manifest = reader.manifest(doc)
            part = next(obj for obj in manifest["objects"] if obj["role"] != "manifest")
            path = tmp / "remote" / archives.BUCKETS["ordinary"] / archives.object_key(part["digest"], part["encoding"])
            local = tmp / "archive/spool"
            spool = sum(p.stat().st_size for p in local.rglob("*") if p.is_file())
            assert spool < good["bytes"] and not journal.object_path("ordinary", part["digest"], part["encoding"]).exists()
            clean = storage.Router(tmp / "fresh-volume", tmp / "fresh-journal")
            clean.initialize()
            saved = path.read_bytes()
            for i, corrupt in enumerate((False, True)):
                if corrupt:
                    path.write_bytes(b"damaged fixture")
                else:
                    path.unlink()
                failed = False
                try:
                    replay.restore(clean, good, archives.Reader(cache=tmp / f"cold-{i}"))
                except archives.Unavailable:
                    failed = True
                assert failed and not clean.explain(allocation=key)
            path.write_bytes(saved)
            dest = replay.restore(clean, good, archives.Reader(cache=tmp / "cold-good"))
            assert storage.digest_file(dest / "tool") == key
            old = clean.explain(allocation=key)[0]["generation"]
            def eligible(row):
                replay.verified_receipt(reader, good)
                return None
            clean.release(key, old, eligible, now=0)
            assert replay.restore(clean, good, reader) == dest
            clean.release(key, old, eligible, now=0)
            clean.purge(key, eligible=eligible, enabled=True, now=storage.GRACE + 1)
            assert replay.restore(clean, good, reader) == dest and storage.digest_file(dest / "tool") == key
            assert clean.explain(allocation=key)[0]["generation"] != old
            try:
                clean.release(key, old, eligible)
            except storage.Held:
                pass
            else:
                raise AssertionError("a plan for the purged generation released its replacement")
    return {"schema": "storage-archive-controls/v1", "interruptedUploadKeptSource": True,
            "missingAndCorruptedObjectHeldPublication": True, "freshJournalRestored": True,
            "spoolAudit": {"local": local_count, "remoteOnly": streamed_count, "damaged": 0}, "recallDuringGrace": True, "sameKeyRestoredAfterPurge": True, "rawBytes": good["bytes"], "verifiedStoredBytes": good["archiveBytes"], "retainedSpoolBytes": spool}


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(exercise(Path(tmp)), indent=2))
