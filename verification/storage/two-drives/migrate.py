"""Run the registered cutover, positive and negative writes and rollback through the ordinary CLI."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from inventory import DATA, HERE, JOURNAL, MOUNT, OLD, REF, ROOT, UUID, checked_mount, devices, snapshot, write
import immutable
import storage

PAYLOAD = b"Spring Boot 51505 disposable post-cutover generation\n"
KEY = hashlib.sha256(PAYLOAD).hexdigest()


def switch(source, dest, config, label):
    env = {**os.environ, "VERIFY_CONFIG": str(config)}
    start = time.monotonic()
    command = [sys.executable, str(ROOT / "jobs/pipeline.py"), "storage", "bind-copy", "--from", str(source.root), "--copy"]
    result = subprocess.run(command, env=env, text=True, capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    receipt = json.loads(result.stdout)
    if set(receipt["areas"]) != set(storage.AREAS) or not dest.verify():
        raise RuntimeError("missing whole-volume verification")
    try:
        source.allocate("scratch", "superseded", "must be fenced", allocation="refused-" + label)
    except storage.Held as error:
        receipt["supersededWrite"] = str(error)
    else:
        raise RuntimeError("superseded writer admitted")
    receipt["seconds"] = round(time.monotonic() - start, 3)
    receipt["writerDevice"] = dest.root.stat().st_dev
    return receipt


def reopen(router, both):
    got = {}
    for key in ((REF["key"], KEY) if both else (REF["key"],)):
        lease = router.lease(key, "spring-cutover-control")
        try:
            with router.reader() as db:
                row = router.get(db, key)
                loc = router.live(row)
                router.check_inode(row, loc)
                if key == KEY:
                    assert (loc / "payload").read_bytes() == PAYLOAD
                else:
                    assert row["digest"] == REF["manifestDigest"] and row["archive"] == REF["archiveReceipt"]
                    assert json.loads((loc / "replay.json").read_bytes())["readiness"] == REF["operation"]
                got[key] = {"generation": row["generation"], "digest": row["digest"], "device": loc.stat().st_dev}
        finally:
            router.finish(lease)
    return got


def main():
    attempt = os.environ["VERIFY_ATTEMPT_ID"]
    checked_mount()
    old = storage.Router(OLD, JOURNAL)
    new = storage.Router(DATA, JOURNAL, mount=str(MOUNT), filesystem_uuid=UUID)
    old_config = HERE.parent / "current-drive/pilot.toml"
    record = JOURNAL / "two-drive-spring-switches.json"
    # Make each completed switch available even if the runner is interrupted before collection.
    history = json.loads(record.read_bytes()) if record.is_file() else {}
    def save():
        with (new if not new.wait_reason() else old).writer() as db:
            stage = record.with_suffix(".next")
            stage.write_bytes(immutable.encoded(history))
            with stage.open("rb") as f:
                os.fsync(f.fileno())
            os.replace(stage, record)
            storage.sync_dir(JOURNAL)
    if "forward" not in history:
        before = snapshot(old)
        assert not before["leases"]
        # Recover a recorded rename through the normal journal writer before taking the drain lock.
        with old.writer():
            pass
        needed = sum(a["allocatedBytes"] for a in before["areas"].values()) + REF["bytes"] * 3
        if devices()["data"]["availableBytes"] < needed or devices()["os"]["availableBytes"] < 2 ** 30:
            raise storage.Held("copy or rollback staging headroom is insufficient")
        history.update(beforeDevices=devices(), estimatedStagingBytes=needed, sourceKeys=reopen(old, False))
        history["forward"] = switch(old, new, HERE / "pilot.toml", "forward")
        save()
    if "disposable" not in history:
        with new.input_writer(KEY, "Spring rollback control"):
            with new.staging("spring-cutover", "publish disposable rollback input") as temp:
                stage = temp / "key"
                stage.mkdir()
                (stage / "payload").write_bytes(PAYLOAD)
                history["disposable"] = new.publish(stage, KEY, "spring-cutover", role="rollback-control")
        new.reference(KEY, project=REF["project"], pr="51505", task="disposable rollback control")
        history["afterWrite"] = reopen(new, True)
        save()
    if "rollback" not in history:
        history["rollback"] = switch(new, old, old_config, "rollback")
        history["reopenedOnOS"] = reopen(old, True)
        save()
    if "final" not in history:
        history["final"] = switch(old, new, HERE / "pilot.toml", "final")
        history["reopenedOnData"] = reopen(new, True)
        save()
    assert new.verify() and old.wait_reason()
    for key in (KEY, REF["key"]):
        assert len({history[stage][key]["generation"] for stage in ("afterWrite", "reopenedOnOS", "reopenedOnData")}) == 1
    new.reference(REF["key"], project=REF["project"], pr="51505", task=REF["task"], job=REF["producer"]["job"],
                  parent=REF["pins"]["parent"], landed=REF["pins"]["fix"])
    write("migration", {**history, "finalSnapshot": snapshot(new), "attempt": attempt})


if __name__ == "__main__":
    main()
