"""Handover between the ordinary archive reader and the report-only system cleanup identity."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import pwd
import subprocess
import sys
import tempfile
import time

import storage
import storage_drill

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[(HERE.parent / "__init__.py").is_file()]    # this file is in jobs/ or in the package build/jobs/


def who():
    return {"uid": os.geteuid(), "user": pwd.getpwuid(os.geteuid()).pw_name,
            "invocation": os.environ.get("INVOCATION_ID")}


def provide(duty, router, exchange):
    if duty == "report":
        cmd = [sys.executable, str(ROOT / "jobs/pipeline.py"), "storage", "plan"]
        result = json.loads(subprocess.check_output(cmd))
    else:
        result = storage_drill.run(router, ROOT, evidence=exchange)
    packet = {"duty": duty, "time": time.time(), "provider": who(), "volume": router.verify(), "result": result}
    stage = exchange / "pending.json"
    stage.write_text(json.dumps(packet))
    os.replace(stage, exchange / "receipt.json")


def accept(duty, router, exchange):
    packet = json.loads((exchange / "receipt.json").read_bytes())
    if packet["duty"] != duty or not 0 <= time.time() - packet["time"] < 3600 or packet["volume"] != router.verify():
        raise storage.Held("stale receipt or unexpected bound volume")
    result = packet["result"]
    # Check both handles as the executing account, without opening private payloads or taking writer authority.
    list((router.root / "recycle").iterdir())
    with router.reader() as db:
        if duty == "report":
            expected = {r["id"]: (r["generation"], r["state"]) for r in db.execute(
                "SELECT id,generation,state FROM allocations WHERE access='ordinary'")}
            observed = {r["id"]: (r["generation"], r["state"]) for r in result["allocations"]}
            if expected != observed:
                raise storage.Held("release plan changed before service verification")
            summary = {"registered": len(expected), "holds": sum(bool(r["references"]) for r in result["allocations"]),
                       "capacity": result["capacity"]}
        else:
            ref, = [r for r in storage.published_refs(ROOT, "ordinary") if r["key"] == result["key"]]
            raw = (exchange / "manifest.json").read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            sample = exchange / "sample"
            if (digest != result["manifest"] or digest != ref["archiveManifest"] or sample.stat().st_size != result["bytes"]
                    or storage.digest_file(sample) != result["sha256"] or not any(
                        m.get("sha256") == result["sha256"] and m.get("bytes") == result["bytes"]
                        for m in json.loads(raw)["members"] if m["type"] == "file")):
                raise storage.Held("bounded sample differs from the registered archive manifest")
            summary = result
    return {"duty": duty, "executedBy": who(), "preparedBy": packet["provider"], "purgeEnabled": False,
            "journalReadable": True, "recycleReadable": True, **summary}


def disposable(data_parent, journal_parent):
    """Use a separate volume and journal. Crash after the SQLite intent commits and before the rename."""
    with tempfile.TemporaryDirectory(dir=data_parent) as data, tempfile.TemporaryDirectory(dir=journal_parent) as journal:
        r = storage.Router(Path(data) / "volume", Path(journal) / "control")
        r.initialize()
        alloc = r.allocate("scratch", "cleanup-drill", "disposable service exercise")
        path = Path(alloc["path"])
        (path / "payload").write_bytes(bytes(range(256)) * 4096)
        expected = storage.digest_file(path / "payload")
        r.record_review(alloc["id"], "disposable grant from owner")
        plan, = r.plan()
        assert not plan["references"]
        token = r.lease(alloc["id"], "reader-after-plan")
        try:
            r.release(alloc["id"], alloc["generation"])
        except storage.Held as exc:
            late = str(exc)
        else:
            raise RuntimeError("stale release succeeded")
        assert storage.digest_file(path / "payload") == expected
        r.finish(token)
        script = (
            "import os,sys; from pathlib import Path; import storage\n"
            "r=storage.Router(*sys.argv[1:3]); original=r.recover\n"
            "def interrupt(db):\n"
            " if db.execute(\"SELECT state FROM allocations WHERE id=?\",(sys.argv[3],)).fetchone()[0]=='releasing': os._exit(73)\n"
            " original(db)\n"
            "r.recover=interrupt; r.release(sys.argv[3],sys.argv[4],now=1000)\n")
        args = [sys.executable, "-c", script, str(r.root), str(r.control), alloc["id"], alloc["generation"]]
        stopped = subprocess.run(args, cwd=ROOT / "jobs").returncode
        assert stopped == 73
        fresh = storage.Router(r.root, r.control)
        with fresh.writer() as db:
            row = fresh.get(db, alloc["id"])
            assert row["state"] == "quarantined" and (fresh.bin(row) / "payload").is_file()
            moved = storage.measure(fresh.bin(row))
        fresh.undo(alloc["id"])
        assert storage.digest_file(path / "payload") == expected
        fresh.release(alloc["id"], alloc["generation"], now=1000)
        try:
            fresh.purge(alloc["id"], enabled=True, now=1001)
        except storage.Held as exc:
            grace = str(exc)
        else:
            raise RuntimeError("grace was not honored")
        freed = fresh.purge(alloc["id"], enabled=True, now=1001 + storage.grace_period())
        with fresh.reader() as db:
            end = fresh.get(db, alloc["id"])
            assert end["state"] == "purged" and not fresh.bin(end).exists() and freed == moved["exclusiveBytes"]
            delta = int(db.execute("SELECT detail FROM events WHERE action='purge measured'").fetchone()[0])
        return {"executedBy": who(), "dryRun": plan["id"], "generation": alloc["generation"], "lateLease": late,
                "interruptedExit": stopped, "restartState": "quarantined", "restoredSha256": expected,
                "movedBytes": moved["allocatedBytes"], "quarantineFreedBytes": 0, "earlyPurgeHeld": grace,
                "simulatedGraceSeconds": storage.grace_period(), "purgedExclusiveBytes": freed, "observedFreeDeltaBytes": delta}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=("provide", "accept", "exercise"))
    parser.add_argument("duty", choices=("report", "drill", "disposable"))
    args = parser.parse_args()
    import pipeline
    settings = pipeline.load_config()["runner"]
    router = storage.Router.from_runner(settings)
    if not router or settings.get("storage_purge") or settings["disk_mode"] != "report":
        parser.error("the service requires a bound, report-only configuration with purge disabled")
    router.verify()
    if args.role == "exercise" and args.duty == "disposable":
        result = disposable(Path("/srv/in-the-loop/proof-cleanup-drills"), Path("/var/lib/itl-proof-cleanup"))
    elif args.duty in ("report", "drill") and args.role in ("provide", "accept"):
        exchange = Path("/run/itl-proof-storage-" + args.duty)
        result = provide(args.duty, router, exchange) if args.role == "provide" else accept(args.duty, router, exchange)
    else:
        parser.error("unsupported service operation")
    if result is not None:
        print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
