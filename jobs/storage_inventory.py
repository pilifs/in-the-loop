"""Measure the legacy proof stores without opening archive members or following links."""
import collections
import json
import os
from pathlib import Path
import subprocess
from urllib.parse import urlsplit


def measure(folder):
    if not folder.is_dir():
        return {"available": False}
    result = {}
    for name, flag in (("allocatedBytes", "-B1"), ("inodes", "--inodes")):
        p = subprocess.run(["du", "-sx", flag, "--", folder], capture_output=True)
        if p.returncode or not p.stdout.split():
            return {"available": True, "incomplete": True}
        result[name] = int(p.stdout.split()[0])
    return result


def inventory(repo, cache, originals):
    aliases = collections.defaultdict(lambda: collections.defaultdict(set))
    for path in sorted((repo / "verification/setups").glob("*/request.json")):
        for source in json.loads(path.read_bytes()).get("sources", []):
            url = urlsplit(source.get("url", ""))
            if url.hostname != "github.com" or not source.get("mirror"):
                continue
            project = url.hostname + url.path.lower().removesuffix(".git").rstrip("/")
            mirror = Path(source["mirror"]).expanduser()
            if mirror.is_relative_to(Path.home()):
                name = "~/" + str(mirror.relative_to(Path.home()))
            else:
                name = "outside-home/" + mirror.name
            aliases[project][name].add(path.parent.name)
    groups = [(cache / "git-mirrors", "pin jobs", "pin jobs and declared mirror reads"),
              (originals / "spool", "originals service", "archive uploader and recovery")]
    ready = cache / "readiness"
    groups.extend((ready / name, "resolver", readers) for name, readers in [
        ("bundles", "jobs holding readiness keys"), ("work", "resolver rounds and later reviews"),
        ("failed", "case review"), ("staging", "in-flight resolutions"), ("produced", "dependent tasks"),
        ("entries", "receipt readers"), ("pool", "later resolutions"), ("snapshots", "repository door")])
    receipts = collections.Counter()
    logical = 0
    distinct = {}
    for path in (ready / "receipts").glob("*.json"):
        record = json.loads(path.read_bytes())
        receipts[record.get("state", "unknown")] += 1
        if record.get("state") == "ready":
            for row in record["bundle"]["files"]:
                logical += row["bytes"]
                distinct[row["sha256"]] = row["bytes"]
    fs = os.statvfs(cache)
    return {"schema": "proof-storage-inventory/v1", "availableBytes": fs.f_bavail * fs.f_frsize,
            "availableInodes": fs.f_favail, "receiptStates": dict(receipts), "listedBytes": logical,
            "distinctListedBytes": sum(distinct.values()), "projects": {
                k: {p: sorted(batches) for p, batches in v.items()} for k, v in sorted(aliases.items())},
            "areas": [{"area": str(p.relative_to(cache)) if p.is_relative_to(cache) else "originals/spool",
                       "owner": owner, "knownReaders": readers, **measure(p)} for p, owner, readers in groups],
            "unknown": "Unregistered paths, shell readers, absolute classpaths and git alternates require individual review. All legacy areas are held."}


if __name__ == "__main__":
    HERE = Path(__file__).resolve().parent
    CHECKOUT = HERE.parents[(HERE.parent / "__init__.py").is_file()]    # this file is in jobs/ or in the package build/jobs/
    print(json.dumps(inventory(CHECKOUT, Path.home() / ".cache/in-the-loop",
                               Path.home() / ".local/share/in-the-loop/originals"), indent=2))
