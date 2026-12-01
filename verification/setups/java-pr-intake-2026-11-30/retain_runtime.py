"""Retain the exact archives of a successful offline Gradle export without rebuilding them."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main(name, side):
    request = json.loads(Path(__file__).with_name("request.json").read_bytes())
    case = next(c for c in request["cases"] if c["case"] == name)
    task = next(t for t in case["tasks"] if t["name"] == "retained-runtime")
    source = task["describes"]["offlineExport"]
    base = Path(source["root"]).expanduser()
    manifest = base / ("artifacts-" + side + ".json")
    if checksum(manifest) != source["inventories"][side]:
        raise ValueError("the original offline inventory differs from its receipt")
    inventory = json.loads(manifest.read_bytes())
    if (inventory["revision"], inventory["case"], inventory["step"]) != (case["revisions"][side], name, side):
        raise ValueError("the offline export belongs to a different project revision")
    entries = {r["name"]: r for r in inventory["jars"] + inventory["dependencies"]}
    if set(entries) != set(inventory["classpath"]) or len(entries) != len(inventory["classpath"]):
        raise ValueError("the inventory does not describe the ordered classpath")
    out = Path(os.environ["ITL_READINESS_OUT"])
    relative = Path("runtime-" + side) / "jars"
    (out / relative).mkdir(parents=True, exist_ok=True)
    for filename in inventory["classpath"]:
        if Path(filename).name != filename:
            raise ValueError("expected a runtime archive basename")
        src, dest = base / relative / filename, out / relative / filename
        shutil.copyfile(src, dest)
        if checksum(dest) != entries[filename]["sha256"]:
            raise ValueError("the retained archive differs from the offline export: " + filename)
    shutil.copyfile(manifest, out / manifest.name)


if __name__ == "__main__":
    main(*sys.argv[1:])
