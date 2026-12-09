"""Read-only evidence for the Spring pilot. Ask the mounted filesystem before touching its child."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "jobs"))
import storage
import storage_inventory

MOUNT = Path("/srv/in-the-loop")
DATA = MOUNT / "proof-data"
PILOT = Path.home() / ".local/share/in-the-loop/current-drive-pilot"
OLD = PILOT / "data"
JOURNAL = PILOT / "journal"
UUID = "ec939b2e-3289-4f32-90ad-2db84899bffc"
REF = json.loads((HERE.parent / "current-drive/spring-input.json").read_bytes())


def checked_mount():
    def find(*flags):
        output = subprocess.check_output(["findmnt", "--json", *flags, "--mountpoint", str(MOUNT),
                                          "--output", "TARGET,SOURCE,FSTYPE,UUID"])
        return json.loads(output)["filesystems"][0]
    live, configured = find(), find("--fstab")
    if (live["target"] != str(MOUNT) or live["fstype"] != "ext4" or live["uuid"] != UUID
            or configured["source"] != "UUID=" + UUID or configured["fstype"] != live["fstype"]
            or MOUNT.stat().st_dev == JOURNAL.stat().st_dev):
        raise storage.Held("data mount identity differs from the registered device or fstab")
    return {"mounted": live, "fstab": configured}


def devices():
    out = {}
    for name, folder in (("os", JOURNAL), ("data", MOUNT)):
        fs = os.statvfs(folder)
        out[name] = {"device": folder.stat().st_dev, "blockBytes": fs.f_frsize,
                     "allocatedBlocks": fs.f_blocks - fs.f_bfree, "availableBytes": fs.f_bavail * fs.f_frsize,
                     "filesystemReservedBytes": (fs.f_bfree - fs.f_bavail) * fs.f_frsize,
                     "usedInodes": fs.f_files - fs.f_ffree, "availableInodes": fs.f_favail}
    return out


def snapshot(router):
    with router.reader() as db:
        allocations = [dict(r) for r in db.execute(
            "SELECT id,generation,kind,owner,access,state,rel,disposition,digest,reserved,reserved_inodes FROM allocations ORDER BY id")]
        leases = [dict(r) for r in db.execute("SELECT allocation,holder,attempt FROM leases ORDER BY allocation,holder")]
        return {"devices": devices(), "areas": {a: storage_inventory.measure(router.root / a) for a in storage.AREAS},
                "allocations": allocations, "leases": leases, "unregistered": router.unknown(db),
                "collectReservedBytes": sum(int(r[0]) for r in db.execute("SELECT value FROM settings WHERE key LIKE 'collect/%'")),
                "releaseDays": db.execute("SELECT count(DISTINCT CAST(at/86400 AS INTEGER)) FROM events "
                                          "WHERE action='release bytes' AND at>=strftime('%s','now')-1209600").fetchone()[0]}


def write(name, record):
    (HERE / (name + ".json")).write_text(json.dumps(record, indent=2) + "\n")


def main():
    mount = checked_mount()
    router = storage.Router(OLD, JOURNAL)
    now = snapshot(router)
    mirror = router.root / "inputs/ordinary" / REF["key"]
    metadata = json.loads((mirror / "replay.json").read_bytes())
    cache = Path.home() / ".cache/in-the-loop"
    legacy = storage_inventory.inventory(ROOT, cache, Path.home() / ".local/share/in-the-loop/originals")
    traces = sorted((Path.home() / "code").glob("in-the-loop*/llm-dlc/traces"))
    # du counts a shared inode once, even when two checkouts contain hard links to the same log.
    trace_totals = {name: int(subprocess.check_output(["du", "-scx", flag, "--", *traces]).splitlines()[-1].split()[0])
                    for name, flag in (("allocatedBytes", "-B1"), ("inodes", "--inodes"))}
    baseline = json.loads((HERE.parent / "hardening/jobs.json").read_bytes())
    reader = json.loads((HERE.parent / "hardening/reader.json").read_bytes())
    checked = {}
    for row in baseline["jobs"]:
        if row["phase"] == "rechecks":
            data = (ROOT / row["result"]).read_bytes()
            assert hashlib.sha256(data).hexdigest() == row["resultSha256"] and json.loads(data)["status"] == "passed"
            checked[row["case"]] = {"job": row["job"], "sha256": row["resultSha256"]}
    assert len(checked) == 3 and not now["leases"]
    write("before", {"mount": mount, **now, "hardening": checked, "hardeningReaderSchema": reader.get("schema"),
                     "legacy": legacy, "springLegacyMappings": metadata["mapped"],
                     "workspaceTraces": {"checkouts": len(traces), **trace_totals},
                     "journal": storage_inventory.measure(JOURNAL), "volume": storage_inventory.measure(OLD),
                     "destinationExisted": DATA.exists(), "attempt": os.environ["VERIFY_ATTEMPT_ID"]})


if __name__ == "__main__":
    main()
