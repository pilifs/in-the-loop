"""Time a disposable proof export from unpack through handoff. Queue --full.

The synthetic job exercises the real result exporter, collector, local archive,
fingerprint, disk sampler and review inventory. No queue or uploader is started.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / name) for name in ("jobs", "verification", "llm-dlc/tools")]
import artifacts
import attempts
import capture
import disk
import immutable
import pipeline
import result_inputs
import storage
import storage_review
from factory.base.places import scratch

INPUT = "20261201-000000-prepared"
DIRECTORY = f"verification/results/{INPUT}"
JOB = {"id": "20261201-000001-export", "schema": pipeline.JOB_SCHEMA_V2, "outputs": ["out"]}
STAMP = 1_800_000_000


def require(condition, why):
    if not condition:
        raise ValueError(why)


@contextlib.contextmanager
def measure(phases, name):
    """Record wall time, CPU including waited-for children, and Linux I/O counters."""
    def sample():
        cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
        io = dict(line.split(": ") for line in Path("/proc/self/io").read_text().splitlines())
        return (time.perf_counter(), time.process_time() + cpu.ru_utime + cpu.ru_stime,
                int(io["rchar"]), int(io["read_bytes"]), int(io["write_bytes"]))
    before = sample()
    yield
    wall, cpu, read, fetched, written = (a - b for a, b in zip(sample(), before))
    phases[name] = {"seconds": round(wall, 6), "cpuSeconds": round(cpu, 6),
                    "readChars": read, "readBytes": fetched, "writeBytes": written}


def make_source(repo, count):
    """Create a source commit and a separate writer tip holding one pinned input."""
    repo.mkdir()
    def git(*args):
        return subprocess.check_output(["git", "-c", "user.name=trial", "-c", "user.email=trial@example.invalid", *args],
                                       cwd=repo, text=True).strip()

    def commit(*parents):
        git("add", "-A")
        return git("commit-tree", git("write-tree"), "-m", "disposable", *parents)

    git("init", "-q")
    (repo / "out").mkdir()
    for leaf in ("same", "edited", "deleted"):
        (repo / "out" / leaf).write_text(leaf)
    (repo / "tool").write_text("executable")
    (repo / "tool").chmod(0o755)
    (repo / "link").symlink_to("tool")
    # The Git fixture shares a few blobs. Exported regular files are independent.
    blobs = []
    for i in range(count):
        folder = repo / f"data/{i // 100}/{i // 10 % 10}/{i % 10 // 4}"
        folder.mkdir(parents=True, exist_ok=True)
        dest = folder / f"f-{i}"
        if i < 32:
            dest.write_bytes(bytes([i]) * 38_000)
            blobs.append(dest)
        else:
            os.link(blobs[i % 32], dest)
    source = commit()
    data = b"pinned input"
    item = {"path": "argument", "bytes": len(data), "sha256": immutable.digest(data), "change": "added"}
    raw = immutable.encoded({"id": INPUT, "sourceCommit": source, "outputs": [item]})
    (repo / DIRECTORY / "outputs").mkdir(parents=True)
    (repo / DIRECTORY / "outputs/argument").write_bytes(data)
    (repo / DIRECTORY / "result.json").write_bytes(raw)
    tip = commit("-p", source)
    git("update-ref", result_inputs.LINE, tip)
    return source, {"job": INPUT, "canonicalCommit": tip, "receiptSha256": immutable.digest(raw)}


class Sampler(disk.Peak):
    """Separate the last synchronous scan from waiting for the sampler to stop."""
    def __init__(self, folder, phases):
        super().__init__(lambda: [folder], by_device=True)
        self.owner = threading.current_thread()
        self.phases = phases

    def sample(self):
        if threading.current_thread() != self.owner:
            return super().sample()
        with measure(self.phases, "lastDiskScan"):
            return super().sample()


def step(work, marker):
    require((work / DIRECTORY / "outputs/argument").read_bytes() == b"pinned input", "input missing")
    require((work / "out/edited").read_text() == "edited" and not (work / "out/added").exists(), "shared writes")
    (work / "out/deleted").unlink()
    (work / "out/edited").write_text("amended")
    (work / "out/added").write_text(marker)
    (work / "diagnostic").write_text("a file outside the declared output")
    (work / "empty").mkdir()
    # Equal timestamps let independent trials compare the runner's fingerprints.
    for path in [work / "out/added", work / "out/edited", work / "diagnostic",
                 *work.glob("verification/**/*")]:
        if path.is_file():
            os.utime(path, (STAMP, STAMP))


def handoff(folder, work, repo, source, pin, status, marker, after_step=None):
    """Use the same view for preparation, steps and every reader after the step."""
    phases = {}
    router = storage.Router(folder / "volume", folder / "control")
    router.initialize()
    run = folder / "run"
    (run / "logs").mkdir(parents=True)
    (run / "logs/step").write_text("synthetic step")
    result = {"status": status, "steps": [{"status": status, "log": {"path": "logs/step"}}],
              "outputs": [], "attention": []}
    attempt = SimpleNamespace(id="trial", work_dir=work, record={"source": source, "storage": {"access": storage.ORDINARY}})
    sampler = Sampler(work, phases).start()
    try:
        with measure(phases, "pinnedInput"):
            result_inputs.export(repo, source, work, [pin])
        with measure(phases, "step"):
            step(work, marker)
        if after_step:
            with measure(phases, "waitForPeer"):
                after_step()
        with measure(phases, "outputs"):
            pipeline.Runner.collect_outputs(None, JOB, work, source, run, result)
        with measure(phases, "seal"):
            with contextlib.closing(artifacts.Archive(folder / "archive")) as local:
                sealed = capture._parts(local, JOB, 1, source, run, work, result, repo, "complete")
                manifests = {r["kind"]: r["inventory"]["sha256"] for r in local.rows()}
        with measure(phases, "fingerprint"):
            fingerprint = attempts.fingerprint(work)
            attempts.fingerprint(run)
    finally:
        with measure(phases, "stopSampler"):
            usage = sampler.stop()
    with measure(phases, "review"):
        review = storage_review.handoff(router, attempt, JOB, capture, repo)
    with measure(phases, "retainedSize"):
        size = disk.used(work, run)
    members = json.loads((router.root / "scratch" / JOB["id"] / review["allocation"] / "review.json").read_bytes())["members"]
    changes = {o["path"]: o["change"] for o in result["outputs"]}
    require(changes == {"out/added": "added", "out/edited": "modified", "out/deleted": "deleted"}, "wrong output changes")
    require(set(sealed) == ({"logs", "outputs", "diff"} | ({"workdir"} if status == "failed" else set())), "wrong archive parts")
    require("diagnostic" in {m["path"] for m in members}, "review lost the diagnostic")
    require(os.readlink(work / "link") == "tool" and os.access(work / "tool", os.X_OK), "link or executable changed")
    evidence = {"fingerprint": fingerprint, "outputs": result["outputs"], "declared": result["declared"],
                "manifests": manifests, "review": immutable.digest(immutable.encoded(members))}
    return {"status": status, "phases": phases, "evidence": evidence, "samples": usage["samples"],
            "visibleBlocksBytes": size, "samplerWaitSeconds": round(max(0, phases["stopSampler"]["seconds"]
                                                                      - phases["lastDiskScan"]["seconds"]), 6)}


@contextlib.contextmanager
def isolated(root, repo):
    """Keep Git, temporary files, and the local-only spool inside this fixture."""
    env = {"TMPDIR": str(root), "ITL_ORIGINALS_HOME": str(root / "archive"), "ITL_ORIGINALS_UPLOAD": "manual",
           "ITL_ORIGINALS_STORE": f"dir:{root / 'store'}", "ITL_ORIGINALS_RESERVE": "0",
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
           "GIT_AUTHOR_DATE": "@1767225600 +0000", "GIT_COMMITTER_DATE": "@1767225600 +0000"}
    with mock.patch.dict(os.environ, env), mock.patch.object(pipeline, "ROOT", repo):
        for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_COMMON_DIR",
                     "GIT_ALTERNATE_OBJECT_DIRECTORIES", "ITL_ORIGINALS_OFF"):
            os.environ.pop(name, None)
        yield


def baseline(root, count, statuses):
    repo = root / "source"
    trials = []
    with isolated(root, repo):
        source, pin = make_source(repo, count)
        for status in statuses:
            with tempfile.TemporaryDirectory(dir=root) as directory:
                folder = Path(directory)
                work = folder / "work"
                work.mkdir()
                timing = {}
                with measure(timing, "unpack"):
                    pipeline.unpack(source, work)
                sample = handoff(folder, work, repo, source, pin, status, status)
                sample["phases"].update(timing)
                trials.append(sample)
    return {"schema": "proof-export-timing/v1", "syntheticFiles": count, "source": source, "trials": trials}


def temporary(parent=None):
    if parent is not None or os.environ.get("VERIFY_JOB_ID"):
        return tempfile.TemporaryDirectory(dir=parent or Path.cwd())
    return scratch("proof-export-")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--full", action="store_true", help="queue only, 107,000 synthetic data files, about 4 GB per export")
    cli.add_argument("--status", choices=["passed", "failed", "both"], default="both")
    cli.add_argument("--output", type=Path, help="save the JSON measurements to a new file")
    args = cli.parse_args()
    queued = os.environ.get("VERIFY_JOB_ID")
    if args.full and not queued:
        cli.error("submit the full-size measurement to the job queue")
    statuses = ["passed", "failed"] if args.status == "both" else [args.status]
    with temporary() as directory:
        report = baseline(Path(directory).resolve(), 107_000 if args.full else 40, statuses)
    if args.output:
        with args.output.open("x") as output:
            json.dump(report, output, indent=2)
            output.write("\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
