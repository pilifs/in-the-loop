"""One rotating verified restore with its private cache on the registered disk."""
import fcntl
from pathlib import Path
import shutil
import tempfile
import time

import replay_storage
import storage


def run(router, repo, *, evidence=None):
    refs = [ref for ref in storage.published_refs(repo, "ordinary") if ref["role"] in ("setup-tools", "readiness-replay")]
    if not refs:
        raise storage.Held("no published ordinary restore candidates")
    refs.sort(key=lambda ref: ref["key"])
    # Check the pinned member counts and digests with an empty cache; keep the reader's remote withdrawal check.
    with (router.control / "drill.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with router.writer() as db:
            row = db.execute("SELECT value FROM settings WHERE key='last-drill-key'").fetchone()
            ref = next((r for r in refs if row and r["key"] > row[0]), refs[0])
            index_at = "drill-index/" + ref["key"]
            count = db.execute("SELECT value FROM settings WHERE key=?", (index_at,)).fetchone()
            index = int(count[0]) if count else 0
            router.event(db, "drill started", ref["key"])
        started = time.monotonic()
        with tempfile.TemporaryDirectory(dir=router.root / "staging", prefix="restore-drill-") as tmp:
            root = Path(tmp)
            reader = replay_storage.artifacts.Reader(cache=root / "cache")
            receipt = replay_storage.verified_receipt(reader, ref)
            result = {"key": ref["key"], **reader.sample_input(ref["archiveReceipt"], root, index),
                      "seconds": round(time.monotonic() - started, 3)}
            if evidence is not None:
                manifest = replay_storage.artifacts.canonical(reader.manifest(receipt))
                (evidence / "manifest.json").write_bytes(manifest)
                shutil.copyfile(root / "sample", evidence / "sample")
        with router.writer() as db:
            db.execute("INSERT OR REPLACE INTO settings VALUES('last-drill-key',?)", (ref["key"],))
            db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (index_at, str(index + 1)))
            router.event(db, "drill verified", ref["key"], str(result["seconds"]))
        return result
