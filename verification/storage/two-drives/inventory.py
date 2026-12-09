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
import storage_copy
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
    opened = storage_copy.visible_mount(MOUNT)
    if (opened["target"] != str(MOUNT) or opened["uuid"] != UUID
            or live["target"] != str(MOUNT) or live["fstype"] != "ext4" or live["uuid"] != UUID
            or configured["source"] != "UUID=" + UUID or configured["fstype"] != live["fstype"]
            or MOUNT.stat().st_dev == JOURNAL.stat().st_dev):
        raise storage.Held("data mount identity differs from the registered device or fstab")
    return {"mounted": live, "fstab": configured, "opened": opened}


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


def trace_usage():
    traces = sorted((Path.home() / "code").glob("in-the-loop*/llm-dlc/traces"))
    totals = {name: int(subprocess.check_output(["du", "-scx", flag, "--", *traces]).splitlines()[-1].split()[0])
              for name, flag in (("allocatedBytes", "-B1"), ("inodes", "--inodes"))}
    return {"checkouts": len(traces), **totals}


def original_readers(router):
    """Inventory Git references without traversing objects, dependency caches or source trees."""
    cache = Path.home() / ".cache/in-the-loop"
    candidates = [*cache.glob("*spring*"), cache / "git-mirrors", cache / "readiness/work",
                  cache / "readiness/failed", OLD / "projects", OLD / "scratch"]
    skip = {"target", "src", "build", "out", ".gradle", "node_modules", ".m2", "m2", "toolchains", "modules-2",
            "pool", "objects", "bundles", "expanded", "distributions", "artifacts", "logs", "usr", "jmods"}
    alternates, pointers, missing = {}, [], []
    def visit_error(error):
        missing.append(str(error.filename).replace(str(Path.home()), "~"))
    for base in candidates:
        if not base.is_dir():
            continue
        for folder, dirs, files in os.walk(base, onerror=visit_error):
            d = Path(folder)
            paths = []
            if ".git" in dirs:
                paths.append(d / ".git/objects/info/alternates")
            if "objects" in dirs and "HEAD" in files:
                paths.append(d / "objects/info/alternates")
            if ".git" in files and base.name.startswith("spring"):
                file = d / ".git"
                if not file.is_symlink() and file.stat().st_size < 4096:
                    line = file.read_text(errors="replace").strip()
                    if line.startswith("gitdir: ") and "/spring-boot.git/worktrees/" in line:
                        pointers.append(str(file.relative_to(cache)))
            for f in paths:
                if f.is_file() and not f.is_symlink():
                    for line in f.read_text(errors="replace").splitlines():
                        target = (f.parents[1] / line).resolve()
                        name = str(target).replace(str(Path.home()), "~")
                        alternates.setdefault(name, []).append(str(f).replace(str(Path.home()), "~"))
            dirs[:] = [n for n in dirs if n not in skip and n != ".git" and not (d/n).is_symlink()]
    sample = {}
    if pointers:
        file = cache / sorted(pointers)[0]
        historical = Path(file.read_text().strip().removeprefix("gitdir: "))
        common = (historical / (historical / "commondir").read_text().strip()).resolve()
        import replay_storage
        held = router.lease(REF["key"], "historical-git-reader", os.environ["VERIFY_ATTEMPT_ID"])
        try:
            with router.reader() as db:
                closure = router.live(router.get(db, REF["key"]))
            row, = [r for r in json.loads((closure / "replay.json").read_bytes())["mapped"] if r["logical"].endswith("spring-boot.git")]
            mirror = replay_storage.migrate_mirror(router, REF["project"], closure / row["member"], REF["pins"].values())
        finally:
            router.finish(held)
        trees = {}
        for pin in REF["pins"].values():
            args = ["rev-parse", "--verify", pin + "^{tree}"]
            old = subprocess.check_output(["git", "--git-dir", str(common), *args], text=True).strip()
            copied = subprocess.check_output(["git", "--git-dir", str(mirror), *args], text=True).strip()
            assert old == copied
            trees[pin] = copied
        sample = {"retainedGitfile": str(file.relative_to(cache)), "commonMirror": str(common).replace(str(Path.home()), "~"),
                  "routedMirror": str(mirror.relative_to(router.root)), "verifiedTrees": trees}
    return {"roots": [str(p).replace(str(Path.home()), "~") for p in candidates if p.is_dir()],
            "excludedDirectoryNames": sorted(skip), "retainedAlternateFiles": alternates, "heldUnreadable": missing,
            "springWorktreePointers": len(pointers), "historicalGitfile": sample,
            "unknownReaders": "Keep all legacy source, mirrors and unregistered readers. No legacy path was released."}


def finish():
    from faults import Queue
    import storage_capacity
    mount = checked_mount()
    router = storage.Router(DATA, JOURNAL, mount=str(MOUNT), filesystem_uuid=UUID)
    epoch = os.environ["VERIFY_ATTEMPT_ID"]
    os_area = JOURNAL / "spring-queues" / epoch
    os_area.mkdir(parents=True)
    q = Queue(os_area, DATA, pilot=router)
    jobs = [q.submit("mounted-one"), q.submit("mounted-two")]
    q.cmd("run", "--rev", "HEAD", *jobs)
    results = [q.result(job) for job in jobs]
    assert all(results)
    for field in ("work", "tmp"):
        assert len({tuple(r["observation"][field]) for r in results}) == 2
    assert all(r["observation"]["work"][0] == MOUNT.stat().st_dev for r in results)
    for job, result in zip(jobs, results):
        router.reference(result["attempt"], project=REF["project"], pr="51505", job=job, task="mounted isolated writer")
        q.cmd("collect", job)
        receipt, = q.repo.glob("verification/results/**/" + job + "/result.json")
        collected = json.loads(receipt.read_bytes())
        artifact, = collected["outputs"]
        assert artifact["path"] in collected["collected"]["applied"] and storage.digest_file(q.repo / artifact["path"]) == artifact["sha256"]
        result["collectedOutput"] = {"path": artifact["path"], "sha256": artifact["sha256"]}
    env = {**os.environ, "VERIFY_CONFIG": str(HERE / "pilot.toml")}
    def operator(*args):
        return json.loads(subprocess.check_output([sys.executable, str(ROOT / "jobs/pipeline.py"), "storage", *args], env=env))
    readers = original_readers(router)
    plan = operator("plan")
    project = operator("explain", "--project", REF["project"], "--pr", "51505")
    assert any(r["key"] == REF["key"] for r in project["items"])
    holds = [{"allocation": r["id"], "reason": r["references"]} for r in plan["allocations"] if r["references"]]
    traces = trace_usage()
    write("after", {"attempt": epoch, "mount": mount, **snapshot(router), "planCapacity": plan["capacity"], "holds": holds,
                    "project": project, "legacyReaders": readers, "workspaceTraces": traces,
                    "retainedOsSource": storage_inventory.measure(OLD), "journal": storage_inventory.measure(JOURNAL),
                    "originalsSpool": storage_inventory.measure(Path.home() / ".local/share/in-the-loop/originals/spool"),
                    "dataTotal": storage_capacity.footprint([DATA], ownership=True), "workers": results,
                    "scope": "ordinary pilot; separate restricted access-class canary retained"})


def main():
    mount = checked_mount()
    router = storage.Router(OLD, JOURNAL)
    now = snapshot(router)
    mirror = router.root / "inputs/ordinary" / REF["key"]
    metadata = json.loads((mirror / "replay.json").read_bytes())
    cache = Path.home() / ".cache/in-the-loop"
    legacy = storage_inventory.inventory(ROOT, cache, Path.home() / ".local/share/in-the-loop/originals")
    traces = trace_usage()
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
                     "workspaceTraces": traces,
                     "journal": storage_inventory.measure(JOURNAL), "volume": storage_inventory.measure(OLD),
                     "destinationExisted": DATA.exists(), "attempt": os.environ["VERIFY_ATTEMPT_ID"]})


if __name__ == "__main__":
    finish() if sys.argv[1:] == ["after"] else main()
