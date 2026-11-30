"""Build the whole original dependency-free CLI production source tree in a setup job."""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import zipfile


def digest(data):
    return hashlib.sha256(data).hexdigest()


def build(output, keep=None):
    revisions = {"parent": os.environ["PR_BEFORE"], "fix": os.environ["PR_AFTER"]}
    jdk = Path(os.environ["PR_JDK"]).expanduser()
    mirror = Path(os.environ["PR_MIRROR"]).expanduser()
    output.mkdir(parents=True, exist_ok=True)
    document = {"case": "pr-443", "jdk": "jdk-21", "jdkReleaseSha256": digest((jdk / "release").read_bytes()),
                "build": "All original src/main/java and src/main/resources, javac --release 8 on JDK 21", "sides": {}}
    for side, revision in revisions.items():
        with tempfile.TemporaryDirectory() as scratch:
            work = Path(scratch)
            archive = subprocess.check_output(["git", "-C", mirror, "archive", revision, "src/main"])
            with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
                tar.extractall(work, filter="data")
            classes = work / "classes"
            classes.mkdir()
            sources = sorted((work / "src/main/java").rglob("*.java"))
            subprocess.run([jdk / "bin/javac", "-encoding", "UTF-8", "--release", "8", "-d", classes, *sources], check=True)
            jar = work / "original.jar"
            with zipfile.ZipFile(jar, "w", zipfile.ZIP_DEFLATED) as out:
                for tree in (classes, work / "src/main/resources"):
                    for path in sorted(tree.rglob("*")):
                        if path.is_file():
                            entry = zipfile.ZipInfo(path.relative_to(tree).as_posix(), (1980, 1, 1, 0, 0, 0))
                            out.writestr(entry, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
            data = jar.read_bytes()
            if keep:
                (keep / side).mkdir(parents=True, exist_ok=True)
                (keep / side / "original.jar").write_bytes(data)
            document["sides"][side] = {"revision": revision, "classpath": [{"name": "original.jar", "sha256": digest(data),
                "bytes": len(data)}], "formatterSha256": digest((classes / "org/apache/commons/cli/HelpFormatter.class").read_bytes())}
    (output / "deployment.json").write_text(json.dumps(document, indent=2) + "\n")
    return document


if __name__ == "__main__":
    keep = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("CASE_JARS_TO")
    build(Path(sys.argv[1]), Path(keep) if keep else None)
