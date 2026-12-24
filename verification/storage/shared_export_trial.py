"""Compare full unpack, a private overlay and a strict filesystem clone offline.

Two concurrent attempts use one source. Compare each attempt with the same job
on a full unpack. Drop every base before restoring from its retained changes.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import contextlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from unittest import mock

import export_trial as trial
from export_cache import Cache
from export_trial import immutable, measure, pipeline, require, storage
import job_copies_until_itl as copies
import sandbox

POLICY = "git-archive-tar/v1"
CASES = ("passed", "failed")


def snapshot(root):
    """Independent of the runner's fingerprint, including empty folders and file contents."""
    rows = {}
    for path in root.rglob("*"):
        info = path.lstat()
        name = path.relative_to(root).as_posix()
        if stat.S_ISREG(info.st_mode):
            rows[name] = ["file", info.st_mode, info.st_mtime_ns, info.st_size, storage.digest_file(path)]
        elif stat.S_ISLNK(info.st_mode):
            rows[name] = ["link", os.readlink(path)]
        elif stat.S_ISDIR(info.st_mode):
            rows[name] = ["directory", info.st_mode]
        else:
            raise ValueError("unexpected member in merged tree")
    return rows


def digest(rows):
    return immutable.digest(immutable.encoded(rows))


def detach(work, target, before, after, source):
    """Keep a portable delta from the merged tree. Never interpret overlay internals."""
    target.mkdir()
    keep = {p for p, entry in before.items() if entry[0] == "file" and
            (entry != after.get(p) or p.startswith("out/"))}
    for name, entry in after.items():
        if entry[0] == "file" and name in before and name not in keep:
            continue
        path = target / name
        if entry[0] == "directory":
            # Parents of retained files are recreated below. Preserve empty folders too.
            if not any((work / name).iterdir()):
                path.mkdir(parents=True, exist_ok=True)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(work / name, path, follow_symlinks=False)
    note = {"source": source, "kept": sorted(keep), "deleted": sorted(before.keys() - after.keys())}
    (target.parent / "delta.json").write_bytes(immutable.encoded(note))
    require(note["deleted"] == ["out/deleted"], "deletion list changed")
    return note


def overlay(folder, lower):
    for leaf in ("upper", "mount-work"):
        (folder / leaf).mkdir()
    return ["bwrap", "--unshare-net", "--unshare-pid", "--die-with-parent", "--ro-bind", "/", "/",
            "--dev", "/dev", "--proc", "/proc", "--bind", str(folder), str(folder),
            "--overlay-src", str(lower), "--overlay", str(folder / "upper"), str(folder / "mount-work"),
            str(folder / "work"), "--chdir", str(folder), "--"]


def clone(source, dest):
    return ["cp", "-a", "--reflink=always", "--", str(source) + "/.", str(dest)]


def probe(root, backend):
    """Exercise the actual filesystem. Never call a plain copy a reflink."""
    tool = "bwrap" if backend == "overlay" else "cp"
    if not shutil.which(tool):
        return f"{tool} unavailable"
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        folder = Path(tmp)
        lower, work = folder / "lower", folder / "work"
        lower.mkdir()
        work.mkdir()
        (lower / "value").write_text("original")
        if backend == "overlay":
            command = overlay(folder, lower) + [sys.executable, "-c", "open('work/value','w').write('private')"]
        else:
            command = clone(lower, work)
        result = subprocess.run(command, capture_output=True, text=True, timeout=10)
        if result.returncode:
            return result.stderr.strip().replace(str(folder), "<trial>")[:200] or f"{tool} failed"
        if backend == "reflink":
            (work / "value").write_text("private")
        private = folder / "upper" if backend == "overlay" else work
        require((private / "value").read_text() == "private" and (lower / "value").read_text() == "original",
                "trial write crossed into the base")
    return None


def read_view(folder, params):
    """Executed in a separate process. All evidence readers see the job's mount."""
    work, root = folder / "work", folder.parent
    source, status = params["source"], folder.name
    require(status in CASES and params["peer"] in CASES and params["peer"] != status, "unknown trial attempt")
    repo, phases = root / "source", {}
    before = json.loads((root / "expected.json").read_bytes())

    def rendezvous():
        (folder / "written").touch()
        until = time.monotonic() + params["timeout"]
        while not (root / params["peer"] / "written").exists():
            if time.monotonic() >= until:
                raise TimeoutError("second attempt did not reach the write barrier")
            time.sleep(.01)
        require((work / "out/added").read_text() == status, "peer overwrote this result")

    with trial.isolated(folder, repo):
        with measure(phases, "checkSource"):
            require(snapshot(work) == before, "source export differs")
        sample = trial.handoff(folder, work, repo, source, params["pin"], status, status, after_step=rendezvous)
        with measure(phases, "detach"):
            after = snapshot(work)
            note = detach(work, folder / "retained", before, after, source)
        sample["phases"].update(phases)
        sample["evidence"].update(tree=digest(after), delta=digest(note))
        return sample


def run_view(root, backend, status, peer, source, pin, cache, timeout):
    folder = root / status
    work = folder / "work"
    work.mkdir(parents=True)
    phases = {}
    lease = cache.lease(source, POLICY) if cache else contextlib.nullcontext(None)
    start = time.monotonic()
    with lease as base:
        phases["baseWaitSeconds"] = round(time.monotonic() - start, 6)
        command = []
        if base is None:
            backend = "unpack"
            with measure(phases, "unpack"):
                pipeline.unpack(source, work)
        elif backend == "reflink":
            with measure(phases, "reflink"):
                subprocess.run(clone(base, work), check=True)
        else:
            command = overlay(folder, base)
        params = {"peer": peer, "source": source, "pin": pin, "timeout": timeout}
        began = time.monotonic()
        result = subprocess.run([*command, sys.executable, "-B", str(Path(__file__).resolve()), "--measure-view"],
                                input=json.dumps(params), cwd=folder, text=True, stdout=subprocess.PIPE,
                                timeout=timeout * 2, check=True)
        sample = json.loads(result.stdout)
        sample.update(workerSeconds=round(time.monotonic() - began, 6), layout=backend,
                      baseWaitSeconds=phases.pop("baseWaitSeconds"))
        sample["phases"].update(phases)
        if base:
            require(base.is_dir(), "lost a leased base")
    private = folder / "upper" if backend == "overlay" else work
    sample["privateTree"] = trial.disk.usage_by_device(private)[private.stat().st_dev]
    sample["retainedBytes"] = trial.disk.used(folder / "retained", folder / "delta.json")
    # Remove only this synthetic attempt's disposable writable view.
    for name in ("work", "upper", "mount-work"):
        if (folder / name).exists():
            sandbox.discard(folder / name)
            require(not (folder / name).exists(), "could not detach the trial view")
    return sample


def run_pair(root, backend, slots, source, pin, expected, timeout):
    stages = {}

    def build(commit, policy, dest):
        require(policy == POLICY, "unknown export policy")
        with measure(stages, "build"):
            pipeline.unpack(commit, dest)
        with measure(stages, "verify"):
            require(digest(snapshot(dest)) == expected, "refuse an incorrect base")

    cache = Cache(root / "bases", slots, build) if backend != "unpack" else None
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(run_view, root, backend, status, peer, source, pin, cache, timeout)
                   for status, peer in zip(CASES, reversed(CASES))]
        samples = [future.result() for future in futures]
    elapsed = time.monotonic() - started
    footprint = {"bytes": 0, "inodes": 0}
    if cache:
        require((cache.builds, cache.joins, cache.bypasses) == (1, 1, 0), "expected one shared source")
        require(all(s["layout"] == backend for s in samples), "unexpected fallback")
        for entry in cache.entries.values():
            base = entry.folder / "tree"
            require(digest(snapshot(base)) == expected, "attempt modified its base")
            footprint = trial.disk.usage_by_device(base)[base.stat().st_dev]
        cache.clear()
    for sample in samples:
        folder = root / sample["status"]
        retained = folder / "retained"
        note = json.loads((folder / "delta.json").read_bytes())
        require(note["source"] == source and digest(note) == sample["evidence"]["delta"], "wrong recovery note")
        with measure(sample["phases"], "restore"):
            copies.put_back(retained, note)
        require(digest(snapshot(retained)) == sample["evidence"]["tree"], "restore differs after eviction")
        shutil.rmtree(folder)
    return {"state": "matched", "fullExports": cache.builds if cache else len(samples),
            "sharedTree": footprint, "basePhases": stages, "pairSeconds": round(elapsed, 6),
            "restoredAfterEviction": len(samples), "trials": samples}


def missing(root, backends):
    """Which methods can't run here, and why. A job's step is in the runner's sandbox, and no second one starts inside it."""
    return {backend: why for backend in backends if (why := probe(root, backend))}


def compare(root, count, backends, slots, unavailable):
    repo = root / "source"
    report = {"schema": "shared-proof-export-trial/v1", "slots": slots, "syntheticFiles": count, "layouts": {}}
    with trial.isolated(root, repo), mock.patch.object(copies, "ROOT", repo):
        source, pin = trial.make_source(repo, count)
        report["source"] = source
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            pipeline.unpack(source, Path(tmp))
            data = immutable.encoded(snapshot(Path(tmp)))
            (root / "expected.json").write_bytes(data)
            expected = immutable.digest(data)
            del data
        reference = None
        for backend in ("unpack", *backends):
            if backend in unavailable:
                report["layouts"][backend] = {"state": "unavailable", "why": unavailable[backend]}
                continue
            pair = run_pair(root, backend, slots, source, pin, expected, 30 if count < 1000 else 1800)
            evidence = [s["evidence"] for s in pair["trials"]]
            if reference is None:
                reference = evidence
            require(evidence == reference, f"{backend} changed the evidence")
            report["layouts"][backend] = pair
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--slots", type=int, choices=(4, 9), default=4, help="maximum simultaneous bases")
    cli.add_argument("--backend", choices=("all", "reflink", "overlay"), default="all")
    cli.add_argument("--scratch", type=Path, help="existing directory for the disposable fixture on the filesystem being measured")
    cli.add_argument("--full", action="store_true", help="queue only, 107,000 data files, two parallel attempts")
    cli.add_argument("--output", type=Path, help="save measurements to a new JSON file")
    args = cli.parse_args()
    queued = os.environ.get("VERIFY_JOB_ID")
    if args.full and not queued:
        cli.error("submit the full-size comparison to the job queue")
    if queued and args.scratch:
        cli.error("queued trials use their own working directory")
    backends = ("overlay", "reflink") if args.backend == "all" else (args.backend,)
    with trial.temporary(args.scratch) as tmp:
        root = Path(tmp).resolve()
        unavailable = missing(root, backends)
        if args.full and len(unavailable) == len(backends):
            # Without one of them hours of unpacking would end in a passed job that compared nothing.
            sys.exit("no method of sharing works here: " + json.dumps(unavailable))
        report = compare(root, 107_000 if args.full else 40, backends, args.slots, unavailable)
    if args.output:
        with args.output.open("x") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
    print(json.dumps(report))


if __name__ == "__main__":
    if sys.argv[1:] == ["--measure-view"]:
        print(json.dumps(read_view(Path.cwd(), json.load(sys.stdin))))
    else:
        main()
