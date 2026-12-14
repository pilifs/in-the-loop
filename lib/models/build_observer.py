"""Build the observer and its optional tracers, reproducibly, from the shipped sources."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
SOURCES = HERE.parent / "src/observed"
NAMES = ("ObservedInitializer", "StartupTrace", "LiveTableTrace", "PropertyLoadTrace")


def build(destination):
    sources = [SOURCES / (name + ".java") for name in NAMES]
    env = os.environ.copy()
    for name in ("JDK_JAVAC_OPTIONS", "JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS", "CLASSPATH"):
        env.pop(name, None)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["javac", "-proc:none", "-Xlint:none", "-nowarn", "-encoding", "UTF-8",
                        "-g:none", "--release", "17", "-classpath", tmp, "-d", tmp, *sources],
                       cwd=tmp, env=env, check=True)
        entries = {p.name: p.read_bytes() for p in sorted(Path(tmp).glob("*.class"))}
        for name in NAMES:
            if name + ".class" not in entries:
                raise ValueError("incomplete observer compilation")
        classes = {name: hashlib.sha256(data).hexdigest() for name, data in entries.items()}
        entries["classes.json"] = json.dumps(classes, sort_keys=True).encode()
        entries["compiler.txt"] = subprocess.check_output(["javac", "-version"], env=env).strip()
        manifest = {p.stem: hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
        entries["sources.json"] = json.dumps(manifest, sort_keys=True).encode()
        with zipfile.ZipFile(destination, "w") as archive:
            for name, data in entries.items():
                entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                entry.external_attr = 0o100644 << 16
                archive.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


if __name__ == "__main__":
    build(HERE / "observer.zip")
