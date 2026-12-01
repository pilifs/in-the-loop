"""Put the two Git blobs on the caller's classpath without interpreting the workflows."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main(side, out, parser):
    adapter = Path(__file__).resolve().parent
    pair = json.loads((adapter.parent / "comparison.json").read_bytes())
    revision = pair[{"fix": "after", "parent": "before"}[side]]
    mirror = Path.home() / ".cache/in-the-loop/git-mirrors/kafka.git"
    jdk = Path.home() / ".sdkman/candidates/java/17.0.21.0+9-tem"
    jars = out / ("runtime-" + side) / "jars"
    jars.mkdir(parents=True, exist_ok=True)
    archive = jars / "kafka-workflow-documents.jar"
    sources = {}
    with tempfile.TemporaryDirectory(dir=out) as temp, zipfile.ZipFile(archive, "w") as z:
        subprocess.run([jdk / "bin/javac", "-proc:none", "-d", temp, adapter / "WorkflowDocuments.java"], check=True)
        name = "intake/workflow/WorkflowDocuments.class"
        z.writestr(zipfile.ZipInfo(name), (Path(temp) / name).read_bytes())
        for basename in ("build.yml", "ci-complete.yml"):
            path = ".github/workflows/" + basename
            data = subprocess.check_output(["git", "-C", mirror, "show", revision + ":" + path])
            sources[path] = sha(data)
            z.writestr(zipfile.ZipInfo(path), data)
    dep = jars / parser.name
    shutil.copyfile(parser, dep)
    def info(p):
        return {"name": p.name, "sha256": sha(p.read_bytes()), "bytes": p.stat().st_size}
    (out / ("artifacts-" + side + ".json")).write_text(json.dumps({
        "case": "kafka-24438", "step": side, "revision": revision, "gitResources": sources,
        "jars": [{**info(archive), "changedClasses": {}}], "dependencies": [info(dep)],
        "classpath": [archive.name, dep.name]}, indent=2) + "\n")


if __name__ == "__main__":
    main(sys.argv[1], Path(os.environ["ITL_READINESS_OUT"]), Path(sys.argv[2]).expanduser())
