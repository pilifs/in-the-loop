"""Operate one disposable replay namespace with the ordinary queue, storage commands and collector."""
import argparse
import datetime
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
from urllib.parse import unquote, urlsplit

from prepare import CONFIG, HERE, ROOT, readiness, replay_storage, storage, usage, write
import storage_capacity

PIPELINE = ROOT / "jobs/pipeline.py"
CASES = {"lang": ("apache/commons-lang", "1635"), "numbers": ("apache/commons-numbers", "225"),
         "guava": ("google/guava", "8921")}


def load(path):
    return json.loads(path.read_bytes())


def checked(args, **kwargs):
    return subprocess.run(args, check=True, stdout=subprocess.PIPE, text=True, **kwargs).stdout.strip()


def materialize(repo, case, op, excluded):
    project, pr = CASES[case]
    case_root, = (ROOT / "verification/projects" / project / pr).glob("*/original-deployment.json")
    deployment = load(case_root)
    folder = case_root.parent
    assert op["describes"]["revisions"] == deployment["revisions"]
    caller, control = repo / "caller", repo / "control"
    caller.mkdir()
    control.mkdir()
    if case == "lang":
        asset = ROOT / "examples/375-commons-lang-decimal-precision"
        shutil.copy2(asset / "adapter/datawork/Decimals.java", caller)
        shutil.copy2(asset / "driver/datawork/Cases.java", control)
        shutil.copy2(ROOT / "examples/tools/targets/java/org/intheloop/controls/Grid.java", control)
        tasks = {c["id"]: c["tasks"] for c in load(folder / "plan.json")["claims"]}
    else:
        reg = load(folder / "caller-target.json")
        for name, sha in reg["targetInputs"].items():
            path = folder / "public" / name
            assert storage.digest_file(path) == sha
            if path.suffix == ".java" or path.name.endswith("_oracle.py") or path.name == "libraries.json":
                shutil.copy2(path, (caller if name.startswith("caller/") else control) / path.name)
        tasks = {reg["claim"]: reg["tasks"]}
    facts = {}
    for task, sides in tasks.items():
        facts[task] = {}
        for side, original in sides.items():
            path, = folder.glob(f"runs/*/receipts/{original}/*/records/verifier.json")
            v = load(path)["record"]
            h = v["identities"]
            alias, = h["classpath"]
            ordered = [a["sha256"] for a in h["classpath"][alias]]
            assert [a["sha256"] for a in deployment["orderedClasspaths"]["pins"][side]] == ordered[1:]
            assert h["jvmcontract"] == op["reads"][1]["sha256"]
            if case == "lang":
                classes = {"datawork/Decimals.class": h["entryBindings"][alias]["classSha256"]}
            else:
                classes = reg["previousReceipts"][side]["callerClasses"]
            source = path.parent.parent / "result.json"
            baseline = {"arguments": v["argv"][1:], "classes": classes, "ordered": ordered, "exit": v["exitCode"],
                        "conclusion": load(source)["conclusion"]["status"], "verdict": v["observations"][0]["verdict"],
                        "historicalReceipt": str(source.relative_to(ROOT)), "historicalReceiptSha256": storage.digest_file(source)}
            if case == "lang":
                lines = next(path.parent.glob("control-*.stdout")).read_text().splitlines()
                baseline["direct"] = [json.loads(line) for line in lines]
            facts[task][side] = baseline
    write(repo / "contract.json", {"case": case, "operation": op, "revisions": deployment["revisions"],
                                  "excluded": list(map(str, excluded)), "jdkRelease": h["jdkRelease"], "tasks": facts})
    shutil.copy2(HERE / "caller.py", repo)
    return list(tasks)


def geometry(router, query, project):
    """Count physical blocks once and distinguish links whose other owners are outside the query."""
    rows = {}
    reclaimed = 0
    with router.reader() as db:
        for item in query["items"]:
            count = db.execute("SELECT freed FROM allocations WHERE id=? AND access=?", (item["key"], item["access"])).fetchone()
            if count:
                reclaimed += count["freed"]
            if item["local"] in ("live", "quarantined"):
                row = router.get(db, item["key"])
                rows[row["id"]] = router.live(row) if row["state"] == "live" else router.bin(row)
    mirror = router.mirror(project)
    if mirror.is_dir():
        rows["project mirror"] = mirror
    per_key = {k: storage_capacity.footprint([p], ownership=True) for k, p in rows.items()}
    return {"perKey": per_key, "unlinkedPayloadBytes": reclaimed, **query["occupancy"]}


class Replay:
    def __init__(self, case):
        self.case = case
        self.op = load(HERE / "operations" / (case + ".json"))
        self.ready = load(HERE / (case + "-ready.json"))
        self.key = readiness.key(self.op)
        assert self.ready["key"] == self.key
        self.outer = replay_storage.producer()
        if not self.outer["attempt"]:
            raise ValueError("the storage exercise requires an outer runner reservation")
        os.environ["VERIFY_CONFIG"] = str(CONFIG)
        self.primary = storage.configured()
        self.primary.verify()
        # Earlier producer jobs retained the resolution log before its stage was indexed by PR.
        store = readiness.Store(self.primary.root / "inputs/ordinary/readiness", self.primary)
        original = store.receipt(self.key)
        producer = self.ready["storageRef"]["producer"]["job"]
        assert original["resolvedBy"]["job"] == producer
        stage = Path(original["offline"]["log"]).parent.parent
        if stage.parent == self.primary.root / "staging/storage-hardening" and stage.is_dir():
            with self.primary.reader() as db:
                record = self.primary.get(db, stage.name)
                assert record["owner"] == "storage-hardening" and self.primary.live(record) == stage
            self.associate(self.primary, stage.name, producer, "input preparation")
        self.out = HERE / "runs" / case
        self.out.mkdir(parents=True, exist_ok=True)
        self.before = usage(ROOT, CONFIG, self.op)
        self.before["blocks"] = geometry(self.primary, self.before, self.op["storage"]["project"])
        write(self.out / "before.json", self.before)
        area = self.primary.allocate("scratch", "storage-hardening", "retain the disposable replay queue and its records", self.outer["attempt"])
        self.base = Path(area["path"])
        self.namespace = area["id"]
        self.associate(self.primary, self.namespace, self.outer["job"], "replay namespace")
        self.repo = self.base / "repo"
        self.repo.mkdir()
        self.state = self.base / "runner"
        self.config = self.base / "pilot.toml"
        self.router = self.primary
        self.mask = []
        if case == "numbers":
            self.router = storage.Router(self.base / "cold-data", self.base / "cold-journal")
            self.router.initialize()
            self.mask = [self.primary.root / "inputs", self.primary.root / "work", self.primary.root / "staging", self.primary.control,
                         *{Path(unquote(urlsplit(p["url"]).path)).parent for p in self.op["pinned"]}]
        self.cache = self.base / "empty-archive-cache"
        self.cache.mkdir()
        settings = {"data_root": str(self.router.root), "storage_journal": str(self.router.control), "state_dir": str(self.state),
                    "readiness_dir": str(self.base / "empty-readiness-cache"), "storage_purge": False, "disk_mode": "report",
                    "after_collect": [], "link": [], "workers": 2, "cpus": 4, "memory": "4G", "job_memory_max": "2G",
                    "handover": "off", "poll_seconds": 1, "isolation": "none"}
        self.config.write_text("[runner]\n" + "".join(f"{k} = {json.dumps(v)}\n" for k, v in settings.items()))
        self.env = {**os.environ, "VERIFY_REPO": str(self.repo), "VERIFY_CONFIG": str(self.config),
                    "ITL_ARTIFACTS": str(ROOT / "llm-dlc/tools/artifacts.py"), "ITL_ORIGINALS_CACHE": str(self.cache)}
        # A separately registered disposable queue contains no jobs from another project.
        self.env.pop("VERIFY_REPO_STORE", None)
        self.env.pop("ITL_ORIGINALS_OFF", None)
        self.env.pop("VERIFY_RUNNER_ROOT", None)
        self.pipeline = [sys.executable, str(PIPELINE)]
        excluded = [self.primary.control / "binding.json"]
        if self.mask:
            excluded.append(self.primary.root / "inputs/ordinary" / self.key)
        self.tasks = materialize(self.repo, case, self.op, excluded)
        (self.repo / ".gitignore").write_text("observations/\nverification/results/\nverification/.state/\n")
        self.copy_ref(self.ready, self.repo / "verification/readiness/receipts" / (self.key + ".json"))
        for field in ("storageRef", "metadata"):
            ref = self.ready[field]
            self.copy_ref(ref, self.repo / "verification/storage/references/ordinary" / (ref["key"] + ".json"))
        self.call_git("init", "-q")
        self.commit("Snapshot the registered caller, controls and public input key")
        self.proofs = {}
        self.jobs = {}
        self.snapshots = {}

    @staticmethod
    def copy_ref(ref, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        write(path, ref)

    def associate(self, router, allocation, job, task):
        desc = self.op["describes"]
        router.reference(allocation, project=desc["project"], pr=CASES[self.case][1], job=job, task=task,
                         parent=desc["revisions"]["parent"], landed=desc["revisions"]["fix"])

    def call_git(self, *argv):
        return checked(["git", *argv], cwd=self.repo)

    def commit(self, message):
        self.call_git("add", "--", ".")
        tree = self.call_git("write-tree")
        parent = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=self.repo, capture_output=True, text=True)
        args = ["git", "-c", "user.name=Storage replay", "-c", "user.email=replay@localhost", "commit-tree", tree]
        if parent.returncode == 0:
            args.extend(["-p", parent.stdout.strip()])
        rev = checked([*args, "-m", message], cwd=self.repo)
        self.call_git("update-ref", "HEAD", rev)
        return rev

    def command(self, *args):
        return checked([*self.pipeline, *args], cwd=self.repo, env=self.env)

    def submit(self, tasks, repetition):
        # A new outer job keeps its own nested IDs even when repeating the same exercise.
        name = f"storage-{self.case}-{repetition}-" + self.outer["attempt"].split(".")[-1]
        manifest = {"schema": "itl-job-batch/v1", "batch": name,
                    "created": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                    "template": {"title": f"Replay {self.case} {{row}} on its original two pins",
                                 "description": "Execute the registered original-JVM control and strict native caller from the shared verified input.",
                                 "purpose": "verify", "needs": [{"readiness": self.key}], "environment": {"network": "none"},
                                 "labels": {"capability": ["target:replay", "proof-storage"]},
                                 "resources": {"cpus": 2, "memory": "2G", "duration": "1m", "timeout": "6m"},
                                 "steps": [{"name": "Run the registered caller on both pins", "run": f"python3 caller.py {{row}} {repetition}", "phase": "proof"}],
                                 "outputs": [f"observations/{repetition}/{{row}}.json"]}, "rows": [{"row": t} for t in tasks]}
        path = self.repo / (name + ".json")
        write(path, manifest)
        self.command("submit", "--manifest", str(path))
        self.commit("Queue " + ", ".join(tasks))
        return {t: r["current"] for t, r in load(self.repo / "verification/batches" / (name + ".json"))["rows"].items()}

    def footprint(self):
        seen = usage(self.repo, self.config, self.op)
        return {**seen, "blocks": geometry(self.router, seen, self.op["storage"]["project"])}

    def start(self, jobs, label, interrupt=False):
        # Keep the parent pipeline's reservation for all readers; only this disposable runner receives the signal.
        cmd = [*self.pipeline, "run", "--rev", "HEAD", *jobs.values()]
        started = time.monotonic()
        old = set(self.state.glob("attempts/*/*/attempt.json"))
        log = self.base / (label + ".log")
        with log.open("w") as output, subprocess.Popen(cmd, cwd=self.repo, env=self.env, stdout=output, stderr=subprocess.STDOUT) as runner:
            try:
                ready = {}
                while len(ready) != len(jobs):
                    for file in set(self.state.glob("attempts/*/*/attempt.json")) - old:
                        rec = load(file)
                        if rec["job"] not in jobs.values() or not rec.get("storage"):
                            continue
                        tmp = Path(rec["storage"]["path"]) / "box/1/tmp"
                        if (tmp / "reader-ready").is_file():
                            ready[rec["job"]] = (tmp, rec, load(tmp / "reader-ready"))
                    if runner.poll() is not None or time.monotonic() - started > 105:
                        raise RuntimeError("reader did not start: " + self.diagnostic(jobs, log))
                    time.sleep(.05)
                with self.router.reader() as db:
                    leases = [dict(r) for r in db.execute("SELECT allocation,holder,attempt,generation FROM leases WHERE allocation=?", (self.key,))]
                if not set(jobs.values()) <= {r["holder"] for r in leases if r["attempt"]}:
                    raise ValueError("runner did not lease the shared input to every reader")
                self.snapshots[label] = {"leases": leases, "readers": [hit for _, _, hit in ready.values()]}
                if interrupt:
                    plan = json.loads(self.command("storage", "plan"))
                    row, = [r for r in plan["allocations"] if r["id"] == self.key]
                    assert set(jobs.values()) <= set(row["references"]) and row["state"] == "live"
                    self.snapshots[label]["protectedPlan"] = row
                    runner.send_signal(signal.SIGTERM)
                else:
                    for tmp, _, _ in ready.values():
                        (tmp / "reader-go").touch()
                runner.wait(timeout=240)
            finally:
                if runner.poll() is None:
                    runner.terminate()
                    runner.wait(timeout=45)
        for task, job in jobs.items():
            rec = ready[job][1]
            directory = self.out / label / task
            directory.mkdir(parents=True, exist_ok=True)
            result = self.state / "results" / job / "result.json"
            data = load(result)
            shutil.copy2(result, directory / "attempt-result.json")
            afile, = [p for p in self.state.glob(f"attempts/{job}/*/attempt.json") if load(p)["id"] == rec["id"]]
            shutil.copy2(afile, directory / "attempt.json")
            self.associate(self.router, rec["id"], job, task)
            if alloc := data.get("storage", {}).get("review", {}).get("allocation"):
                self.associate(self.router, alloc, job, "scratch review")
            if data["status"] != ("cancelled" if interrupt else "passed"):
                raise ValueError(self.diagnostic(jobs, log))
            if not interrupt:
                self.command("collect", job)
                collected, = self.repo.glob(f"verification/results/**/{job}/result.json")
                shutil.copy2(collected, directory / "collected.json")
                outputs = load(collected)["outputs"]
                artifact, = [v for v in outputs if v["path"].endswith("/" + task + ".json")]
                relative = artifact["path"]
                assert relative in load(collected)["collected"]["applied"]
                source, expected = self.repo / relative, artifact["sha256"]
                assert storage.digest_file(source) == expected
                self.proofs[label, task] = load(source)
                shutil.copy2(source, directory / "proof.json")
            self.jobs[label, task] = job

    def diagnostic(self, jobs, log):
        text = log.read_text(errors="replace")[-900:]
        for job in jobs.values():
            for p in (self.state / "results" / job / "logs").glob("*.log"):
                text += "\n" + p.read_text(errors="replace")[-1500:]
        return text

    def run(self):
        self.excluded = [str(self.primary.control / "binding.json"), str(self.primary.root / "inputs/ordinary" / self.key),
                         str(self.primary.root / "staging/storage-hardening"),
                         *[unquote(urlsplit(r["url"]).path) for r in self.op["pinned"]]]
        jobs = self.submit(self.tasks, "first")
        self.snapshots["consumerBefore"] = self.footprint()
        recovery = {}
        if self.case == "numbers":
            with self.router.reader() as db:
                assert not db.execute("SELECT 1 FROM allocations WHERE kind='inputs'").fetchone()
            assert not any(self.cache.iterdir())
            mask = ["bwrap", "--dev-bind", "/", "/", *[v for p in self.mask for v in ("--tmpfs", str(p))], "--"]
            cold = checked([*mask, sys.executable, __file__, "restore", self.key, *self.excluded], cwd=self.repo, env=self.env)
            recovery.update(emptyArchiveCache=True, initialInputAllocations=0, hiddenDuringRestore=self.excluded,
                            coldRestore=json.loads(cold))
        if self.case == "guava":
            self.command("storage", "review", self.key, "--disposition", "disposable replay, both pins verified off machine")
            self.start(jobs, "interrupted", interrupt=True)
        self.start(jobs, "retry" if self.case == "guava" else "first")
        if self.case == "lang":
            a, b = self.proofs.values()
            overlap = min(a["finishedNs"], b["finishedNs"]) - max(a["startedNs"], b["startedNs"])
            if overlap <= 0 or a["jarMembers"] != b["jarMembers"] or a["workInode"] == b["workInode"] or a["tmpInode"] == b["tmpInode"]:
                raise ValueError("the two active callers did not share immutable bytes with private writes")
            with self.router.reader() as db:
                count, = db.execute("SELECT count(*) FROM allocations WHERE id=? AND state='live'", (self.key,)).fetchone()
            assert count == 1
            recovery.update(overlapSeconds=overlap / 1e9, liveGenerations=count,
                            jarBlocksSharedByReaders=sum(m["allocatedBytes"] for m in a["jarMembers"]))
        elif self.case == "numbers":
            with self.router.reader() as db:
                recovery["restores"] = [dict(r) for r in db.execute("SELECT action,subject,detail FROM events WHERE action='restore verified'")]
            assert {self.key, self.ready["metadata"]["key"]} == {r["subject"] for r in recovery["restores"]}
        else:
            recovery = self.recycle()
        self.snapshots["consumerAfter"] = self.footprint()
        after = usage(ROOT, CONFIG, self.op)
        after["blocks"] = geometry(self.primary, after, self.op["storage"]["project"])
        write(self.out / "after.json", after)
        write(self.out / "exercise.json", {"case": self.case, "product": self.outer, "namespace": self.namespace,
              "payloadKey": self.key, "metadataKey": self.ready["metadata"]["key"], "archiveReceipt": self.ready["storageRef"]["archiveReceipt"],
              "jobs": {k + "/" + t: v for (k, t), v in self.jobs.items()}, "storage": self.snapshots, "checks": recovery})

    def recycle(self):
        def sample():
            with self.router.reader() as db:
                row = self.router.get(db, self.key)
                p = self.router.live(row) if row["state"] == "live" else self.router.bin(row)
                self.router.check_inode(row, p)
                return {"allocation": row["id"], "generation": row["generation"], "state": row["state"], "freed": row["freed"],
                        "inode": storage.identity(p), **storage.measure(p, contents=True)}
        before = sample()
        self.command("storage", "release", self.key, "--generation", before["generation"])
        recycled = sample()
        self.command("storage", "undo", self.key)
        undone = sample()
        assert [r["state"] for r in (before, recycled, undone)] == ["live", "quarantined", "live"]
        for field in ("digest", "inode", "allocatedBytes", "exclusiveBytes", "generation", "freed"):
            assert before[field] == recycled[field] == undone[field], field
        task, = self.tasks
        self.start(self.submit([task], "undo"), "after-undo")
        first, again = (self.proofs[label, task] for label in ("retry", "after-undo"))
        for side in first["sides"]:
            lhs, rhs = (doc["sides"][side] for doc in (first, again))
            assert lhs["orderedSha256"] == rhs["orderedSha256"] and lhs["rows"] == rhs["rows"]
            assert lhs["strict"]["verdict"] == rhs["strict"]["verdict"]
        return {"before": before, "recycled": recycled, "undone": undone, "payloadBytesReclaimed": recycled["freed"] - before["freed"]}


if __name__ == "__main__":
    if sys.argv[1] == "restore":
        key = sys.argv[2]
        if any(Path(p).exists() for p in sys.argv[3:]):
            raise ValueError("producer path visible during cold restore")
        router = storage.configured()
        cache = Path(os.environ["ITL_ORIGINALS_CACHE"])
        if any(cache.iterdir()):
            raise ValueError("archive reader cache already contains an object")
        started = time.monotonic()
        store = readiness.Store(Path(os.environ["VERIFY_CONFIG"]).parent / "empty-readiness-cache", router)
        if not store.restore_ready(key, Path.cwd()) or store.verify(key):
            raise ValueError("the restored bundle could not serve its registered key")
        print(json.dumps({"key": key, "seconds": time.monotonic() - started, "bundle": store.receipt(key)["bundle"]["digest"]}))
        sys.exit(0)
    parser = argparse.ArgumentParser()
    parser.add_argument("case", choices=CASES)
    Replay(parser.parse_args().case).run()
