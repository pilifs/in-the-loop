"""Resolve only frozen inputs. Neither discovery nor a local Maven cache owns a measurement."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REG = json.loads((HERE / "registration.json").read_bytes())
CODEC = ROOT / "examples/652-codec-streaming-xxh32"
LZ4 = ROOT / "examples/649-lz4-streaming-xxh32"


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def checked(path, expected):
    path = Path(path).expanduser()
    require(sha(path) == expected, f"changed input {path.name}, expected {expected}")
    return path


def original(name):
    entry = REG["files"][name]
    ref = REG["setup"][entry["task"]]
    receipt = json.loads(checked(ROOT / ref["file"], ref["sha256"]).read_bytes())
    job = json.loads(checked(ROOT / ref["collector"], ref["collectorSha256"]).read_bytes())
    require(receipt["state"] == "ready" and receipt["bundle"]["digest"] == ref["bundle"]
            and receipt["level"] == ref["level"] and job["status"] == ref["status"], "stale setup")
    if "report" in entry:
        require(any(row["path"] == entry["report"] and row["sha256"] == entry["reportSha256"]
                    for row in job["outputs"]), "missing setup report")
    return checked(entry["path"], entry["sha256"])


def jdk():
    home = Path(REG["jdk"]["path"]).expanduser()
    checked(home / "lib/modules", REG["modules"])
    return home


def compile_at(home, classes, paths, *sources):
    classes.mkdir(parents=True, exist_ok=False)
    for source in sources:
        if digest := REG["sources"].get(str(source.relative_to(ROOT))):
            checked(source, digest)
    args = [home / "bin/javac", "-J-XX:-UsePerfData", *REG["compile"], "-proc:none",
            "-d", classes, "-cp", os.pathsep.join(map(str, paths)), *sources]
    subprocess.run(args, check=True, timeout=30)
    return {str(p.relative_to(classes)): sha(p) for p in sorted(classes.rglob("*.class"))}


def java(home, paths, main, *args, timeout=30):
    return subprocess.run([home / "bin/java", "-Xmx256m", "-XX:-UsePerfData", "-XX:ActiveProcessorCount=1",
                           "-cp", os.pathsep.join(map(str, paths)), main, *args],
                          check=True, stdout=subprocess.PIPE, timeout=timeout, text=True).stdout.splitlines()


def write(path, doc):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
