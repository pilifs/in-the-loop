"""Exercise the ordinary queue and writer against two disposable device fixtures."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from inventory import ROOT, write
import storage


def shell(args, **kw):
    return subprocess.run(args, check=True, capture_output=True, text=True, **kw).stdout.strip()


def until(check, description, log=None):
    stop = time.monotonic() + 90
    while time.monotonic() < stop:
        if value := check():
            return value
        time.sleep(.15)
    raise RuntimeError(description + ("\n" + log.read_text()[-2000:] if log and log.exists() else ""))


class Queue:
    def __init__(self, os_dir, data_dir, pilot=None):
        self.os_dir, self.data_dir = os_dir, data_dir
        self.state, self.repo = os_dir / "state", os_dir / "repo"
        self.router = pilot or storage.Router(data_dir / "volume", os_dir / "journal")
        if pilot:
            self.router.verify()
        else:
            self.router.initialize()
        self.repo.mkdir()
        self.state.mkdir()
        self.log = os_dir / "runner.log"
        self.entry = [sys.executable, str(ROOT / "jobs/pipeline.py")]
        config = os_dir / "fixture.toml"
        settings = {"state_dir": str(self.state), "data_root": str(self.router.root), "storage_journal": str(self.router.control),
                    "readiness_dir": str(os_dir / "ready"), "storage_purge": False, "disk_mode": "enforce",
                    "disk_os_job_bytes": 196608, "disk_os_job_inodes": 64, "disk_job_inodes": 128, "disk_sample_seconds": .2,
                    "memory": "2G", "memory_floor": 0, "workers": 2, "cpus": 2, "poll_seconds": 1, "handover": "off",
                    "after_collect": [], "link": [], "isolation": "none"}
        for path, prefix in ((os_dir, "disk_os_"), (data_dir, "disk_")):
            fs = os.statvfs(path)
            free = fs.f_bavail * fs.f_frsize
            settings.update({prefix + "floor": free - (8 << 20), prefix + "recover": free - (4 << 20),
                             prefix + "inode_floor": fs.f_favail - 5000, prefix + "inode_recover": fs.f_favail - 3000})
        if pilot:
            settings.update(storage_mount=pilot.mount, storage_uuid=pilot.filesystem_uuid, disk_mode="report")
        config.write_text("[runner]\n" + "".join(f"{k} = {json.dumps(v)}\n" for k,v in settings.items()))
        self.env = {**os.environ, "VERIFY_REPO": str(self.repo), "VERIFY_REPO_STORE": "", "VERIFY_MACHINE_CONFIG": "",
                    "VERIFY_CONFIG": str(config), "ITL_ORIGINALS_OFF": "1"}
        self.env.pop("VERIFY_RUNNER_ROOT", None)
        self.env.pop("VERIFY_READINESS_DIR", None)
        shell(["git", "init", "-q", str(self.repo)])
        self.prefix = os.environ["VERIFY_ATTEMPT_ID"].split(".")[-1]
        self.commit_count = 0
        self.private = self.router.allocate("scratch", "spring-51505", "private access control", access="case-fixture")
        if pilot:
            self.router.reference(self.private["id"], project="github.com/spring-projects/spring-boot", pr="51505",
                                  task="access-class control", access="case-fixture")
        (Path(self.private["path"]) / "sentinel").write_text("private")
        (self.repo / "worker.py").write_text(
            "import json,os,sys,time\nfrom pathlib import Path\n"
            f"assert not Path({str(self.router.root / '.volume')!r}).exists()\n"
            f"assert not Path({str(self.router.control / 'inventory.sqlite')!r}).exists()\n"
            f"assert not Path({str(Path(self.private['path']) / 'sentinel')!r}).exists()\n"
            "p=Path.cwd(); t=Path('/tmp'); (t/'own-private-file').write_text(sys.argv[1]); "
            "Path('observation.json').write_text(json.dumps({'case':sys.argv[1], 'work':[p.stat().st_dev,p.stat().st_ino],"
            "'tmp':[t.stat().st_dev,t.stat().st_ino]}))\n"
            "Path('observations').mkdir(); (Path('observations')/(sys.argv[1]+'.json')).write_bytes(Path('observation.json').read_bytes())\n"
            "if sys.argv[1]=='anchor':\n"
            " for i in range(900):\n"
            "  if Path('finish').exists(): break\n"
            "  time.sleep(.5)\n"
            " else: raise RuntimeError('anchor timed out')\n")
        (self.repo / ".gitignore").write_text("verification/results/\n")

    def cmd(self, *args, prefix=()):
        return shell([*prefix, *self.entry, *args], cwd=self.repo, env=self.env)

    def submit(self, case):
        title = "storage-fixture-" + self.prefix + "-" + case
        self.cmd("submit", "--title", title, "--description", "Measure this disposable storage admission and its isolated writable directories.",
                 "--purpose", "test", "--cpus", "1", "--memory", "256M", "--duration", "1m", "--timeout", "12m",
                 "--disk", "512K", "--network", "host", "--step", "Observe the storage view", "python3 worker.py " + case,
                 "--output", "observations/" + case + ".json")
        records = (json.loads(path.read_bytes()) for path in self.repo.glob("verification/jobs/**/*.json"))
        job, = (r["id"] for r in records if r["title"] == title)
        shell(["git", "add", "."], cwd=self.repo)
        tree = shell(["git", "write-tree"], cwd=self.repo)
        parent = ["-p", "HEAD"] if self.commit_count else []
        rev = shell(["git","-c","user.name=Storage fixture","-c","user.email=fixture@localhost","commit-tree",tree,
                     *parent,"-m",title], cwd=self.repo)
        shell(["git", "update-ref", "HEAD", rev], cwd=self.repo)
        self.commit_count += 1
        return job

    def result(self, job):
        path = self.state / "results" / job / "result.json"
        if not path.exists():
            return None
        result = json.loads(path.read_bytes())
        if result["status"] != "passed":
            raise RuntimeError(str([(s["status"], s.get("tail")) for s in result["steps"]]))
        attempts = list((self.state / "attempts" / job).iterdir())
        assert len(attempts) == 1
        row, = self.router.explain(allocation=result["attempt"]["id"])
        with self.router.reader() as db:
            work = self.router.live(self.router.get(db, row["key"])) / "work"
        return {"job": job, "attempt": result["attempt"]["id"], "disk": result["disk"],
                "observation": json.loads((work / "observation.json").read_bytes())}

    def events(self, job):
        path = self.state / "disk-admissions.jsonl"
        return [r for l in path.read_text().splitlines() if (r := json.loads(l))["job"] == job] if path.exists() else []

    def mounts(self):
        job = self.submit("mounted")
        out = {}
        for name in ("missing", "substituted"):
            fallback = self.os_dir / name
            fallback.mkdir()
            if name == "substituted":
                wrong = fallback / "volume"
                wrong.mkdir()
                shutil.copy2(self.router.root / ".volume", wrong / ".volume")
            def census():
                return {str(f.relative_to(fallback)): f.stat().st_size for f in fallback.rglob("*") if f.is_file()}
            before = census()
            mask = ["bwrap", "--dev-bind", "/", "/", "--bind", str(fallback), str(self.data_dir), "--"]
            self.cmd("run", "--rev", "HEAD", job, prefix=mask)
            row, = json.loads(self.cmd("view", "--rev", "HEAD", job, prefix=mask))["jobs"]
            assert row["state"] == "waiting" and not row["attempts"] and census() == before, row
            assert len(list(fallback.iterdir())) == (name == "substituted")
            out[name] = {"state": row["state"], "why": row["why"], "attempts": 0, "newFiles": 0, "newPayloadBytes": 0}
        self.cmd("run", "--rev", "HEAD", job)
        out["restored"] = self.result(job)
        return out

    def pressure(self):
        anchor = self.submit("anchor")
        with self.log.open("w") as log:
            proc = subprocess.Popen([*self.entry, "run", "--rev", "HEAD", "--watch"], cwd=self.repo, env=self.env,
                                    stdout=log, stderr=subprocess.STDOUT)
            try:
                work = until(lambda: next(iter(self.router.root.glob("work/" + anchor + "/*/work/observation.json")), None),
                             "anchor did not run", self.log).parent
                results = []
                for role, folder in (("OS", self.os_dir), ("data", self.data_dir)):
                    for resource in ("bytes", "inodes"):
                        with tempfile.TemporaryDirectory(dir=folder) as tmp:
                            fill = Path(tmp)
                            if resource == "bytes":
                                with (fill / "blocks").open("wb") as f:
                                    os.posix_fallocate(f.fileno(), 0, 12 << 20)
                            else:
                                for n in range(6500):
                                    (fill / str(n)).touch()
                            job = self.submit(role.lower() + "-" + resource)
                            events = until(lambda: self.events(job), "no admission hold for " + job, self.log)
                            hold = events[0]
                            assert hold["decision"] == "deferred" and not (self.state / "attempts" / job).exists()
                            constrained, = [d for d in hold["devices"] if d["wouldDefer"]]
                            assert constrained["role"] == role
                            running, = [r for r in constrained["reservations"] if r["owner"] == anchor]
                            assert running["unusedBytes"] > 0 and running["unusedInodes"] > 0
                            low_bytes = constrained["availableBytes"] - constrained["unusedReservedBytes"] - constrained["requestedBytes"] < constrained["floorBytes"]
                            low_inodes = constrained["availableInodes"] - constrained["unusedReservedInodes"] - constrained["requestedInodes"] < constrained["floorInodes"]
                            assert (low_bytes, low_inodes) == (resource == "bytes", resource == "inodes")
                        passed = until(lambda: self.result(job), "job did not resume", self.log)
                        events = self.events(job)
                        assert [e["decision"] for e in events] == ["deferred", "admitted-after-recovery"]
                        results.append({"role": role, "resource": resource, "events": events, "result": passed})
                (work / "finish").touch()
                anchored = until(lambda: self.result(anchor), "anchor did not finish", self.log)
                views = [r["result"]["observation"] for r in results] + [anchored["observation"]]
                for field in ("work", "tmp"):
                    assert len({tuple(r[field]) for r in views}) == len(views)
                return {"controls": results, "anchor": anchored}
            finally:
                proc.terminate()
                proc.wait(timeout=40)


def main(output="faults"):
    runtime = Path("/run/user") / str(os.getuid())
    with tempfile.TemporaryDirectory(dir=runtime) as a, tempfile.TemporaryDirectory(dir="/dev/shm") as b:
        os_dir, data_dir = Path(a), Path(b)
        assert os_dir.stat().st_dev != data_dir.stat().st_dev
        q = Queue(os_dir, data_dir)
        mounts = q.mounts()
        write(output, {"attempt": os.environ["VERIFY_ATTEMPT_ID"], "mounts": mounts, **q.pressure()})


def physical_mounts():
    """Hide the real mount only inside the job's child namespace; observe the actual OS underlay."""
    from inventory import DATA, JOURNAL, MOUNT, UUID, checked_mount
    checked_mount()
    bound = storage.Router(DATA, JOURNAL, mount=str(MOUNT), filesystem_uuid=UUID)
    with bound.staging("spring-51505", "physical data-mount fault rehearsal") as stage:
        with tempfile.TemporaryDirectory(dir=stage) as data, tempfile.TemporaryDirectory(dir=JOURNAL) as local:
            os_dir = Path(local)
            fixture = storage.Router(Path(data) / "volume", os_dir / "local-journal",
                                     mount=str(MOUNT), filesystem_uuid=UUID)
            fixture.initialize()
            q = Queue(os_dir, Path(data), pilot=fixture)
            job = q.submit("physical-mount-recovery")
            evidence = {}
            for mode in ("absent", "replacement"):
                underlay = os_dir / mode
                underlay.mkdir()
                fallback = underlay / MOUNT.name
                fallback.mkdir()
                mask = ["bwrap", "--dev-bind", "/", "/", "--bind", str(underlay), str(MOUNT.parent)]
                if mode == "replacement":
                    other = os_dir / "wrong-device"
                    other.mkdir()
                    (other / ".volume").write_bytes((fixture.root / ".volume").read_bytes())
                    mask += ["--bind", str(other), str(MOUNT)]
                mask += ["--"]
                inspect = ("import json,os,sys; sys.path.insert(0,sys.argv[1]); from storage_copy import visible_mount; "
                           "print(json.dumps([os.stat(sys.argv[2]).st_dev,visible_mount(sys.argv[2])]))")
                actual_device, actual = json.loads(shell([*mask, sys.executable, "-c", inspect, str(ROOT / "jobs"), str(MOUNT)]))
                assert actual_device == fallback.stat().st_dev == actual["device"] and actual["uuid"] != UUID
                assert (actual["target"] == str(MOUNT)) == (mode == "replacement")
                init = ("import sys; from pathlib import Path; sys.path.insert(0,sys.argv[1]); import storage\n"
                        "r=storage.Router(Path(sys.argv[2])/'unbound-control',sys.argv[3],mount=sys.argv[2],filesystem_uuid=sys.argv[4])\n"
                        "try: r.initialize()\n"
                        "except storage.Held as e: print(e)\n"
                        "else: raise RuntimeError('initialized on fallback')\n")
                absent_journal = os_dir / ("no-journal-" + mode)
                init_reason = shell([*mask, sys.executable, "-c", init, str(ROOT / "jobs"), str(MOUNT), str(absent_journal), UUID])
                assert UUID in init_reason and not absent_journal.exists()
                q.cmd("run", "--rev", "HEAD", job, prefix=mask)
                row, = json.loads(q.cmd("view", "--rev", "HEAD", job, prefix=mask))["jobs"]
                assert row["state"] == "waiting" and UUID in row["why"] and not row["attempts"]
                assert fallback.stat().st_dev == JOURNAL.stat().st_dev and not list(fallback.iterdir())
                if mode == "replacement":
                    assert [p.name for p in other.iterdir()] == [".volume"]
                evidence[mode] = {"visibleMount": actual, "underlayDevice": fallback.stat().st_dev,
                                  "entriesAdded": 0, "payloadBytesAdded": 0, "attempts": 0, "reason": row["why"],
                                  "freshInitHeld": init_reason}
            q.cmd("run", "--rev", "HEAD", job)
            evidence["restored"] = q.result(job)
            assert evidence["restored"] and evidence["restored"]["observation"]["work"][0] == MOUNT.stat().st_dev
            write("physical-mounts", {"attempt": os.environ["VERIFY_ATTEMPT_ID"], "expectedUuid": UUID, **evidence})


if __name__ == "__main__":
    if sys.argv[1:] == ["physical"]:
        physical_mounts()
        main("device-reservations")
    else:
        main()
