"""Build a registered exact-source projection inside a setup job, retaining both inputs and output identities."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def maven_inputs(coordinates, work, java):
    if not coordinates:
        return []
    project = ET.Element("project")
    for key, value in (("modelVersion", "4.0.0"), ("groupId", "local.verification"), ("artifactId", "runtime"), ("version", "1")):
        ET.SubElement(project, key).text = value
    dependencies = ET.SubElement(project, "dependencies")
    for item in coordinates:
        dep = ET.SubElement(dependencies, "dependency")
        for key, word in zip(("groupId", "artifactId", "version"), item.split(":"), strict=True):
            ET.SubElement(dep, key).text = word
    pom = work / "pom.xml"
    ET.ElementTree(project).write(pom, encoding="utf-8")
    cp = work / "classpath"
    mvn = Path.home() / ".sdkman/candidates/maven/3.10.0/bin/mvn"
    subprocess.run([mvn, "-B", "-ntp", "-f", pom, "org.apache.maven.plugins:maven-dependency-plugin:3.9.0:build-classpath",
                    "-DincludeScope=runtime", f"-Dmdep.outputFile={cp}"], env={**os.environ, "JAVA_HOME": str(java)}, check=True)
    return [Path(p) for p in cp.read_text().strip().split(os.pathsep) if p]


def build(config, case, side, revisions, out, work):
    revision = revisions[side]
    java = Path.home() / ".sdkman/candidates/java/21.0.13.0+9-tem"
    mirror = Path.home() / ".cache/in-the-loop/git-mirrors" / (case.rsplit("-", 1)[0] + ".git")
    git = ["git", "--git-dir", str(mirror)]
    def read(*args):
        return subprocess.check_output([*git, *args])
    if read("rev-parse", revision + "^{commit}").decode().strip() != revision:
        raise ValueError("source revision differs from the registered pin")
    roots = sorted(set(config["sourceRoots"]))
    files = sorted({p for prefix in roots for p in read("ls-tree", "-r", "--name-only", revision, prefix).decode().splitlines()
                    if p.endswith(".java") and not p.endswith("/module-info.java")})
    changed = set(read("diff", "--name-only", revisions["parent"], revisions["fix"]).decode().splitlines())
    selected = sorted({p for p in files if p in changed or p in config["alsoCompile"]})
    if not selected:
        raise ValueError("the selected original source set is empty")
    materialized = files if config["sourceClosure"] else selected
    sources = {}
    for name in materialized:
        data = read("show", revision + ":" + name)
        path = work / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        sources[name] = sha(data)
    support = maven_inputs(config["coordinates"][side], work, java)
    classes = work / "classes"
    classes.mkdir()
    classpath = os.pathsep.join(str(p) for p in support)
    sourcepath = os.pathsep.join(str(work / p) for p in roots) if config["sourceClosure"] else str(classes)
    subprocess.run([java / "bin/javac", "-J-Xmx768m", "-proc:none", "--release", "17", "-g", "-parameters",
                    "-cp", classpath or str(classes), "-sourcepath", sourcepath, "-d", classes,
                    *[work / name for name in selected]], check=True)
    bytecode = {p.relative_to(classes).as_posix(): p.read_bytes() for p in sorted(classes.rglob("*.class"))}
    if not bytecode:
        raise ValueError("javac emitted no original classes")
    jar = work / (case + "-exact.jar")
    with zipfile.ZipFile(jar, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in bytecode.items():
            archive.writestr(zipfile.ZipInfo(name), data, compress_type=zipfile.ZIP_DEFLATED)
    keep = out / ("runtime-" + side) / "jars"
    keep.mkdir(parents=True, exist_ok=True)
    def retain(path):
        data = path.read_bytes()
        dest = keep / path.name
        if dest.exists() and sha(dest.read_bytes()) != sha(data):
            raise ValueError("ambiguous runtime JAR " + path.name)
        if not os.environ.get("DEPTH_INVENTORY_ONLY"):
            shutil.copyfile(path, dest)
        return {"name": path.name, "bytes": len(data), "sha256": sha(data)}
    main = retain(jar)
    main["changedClasses"] = {k: sha(v) for k, v in bytecode.items()}
    inventory = {"case": case, "revision": revision, "step": side, "jars": [main],
                 "dependencies": [retain(p) for p in support],
                 "build": {"sourceRoots": roots, "sourceClosure": config["sourceClosure"],
                           "selected": selected, "sourceSha256": sources,
                           "supportCoordinates": config["coordinates"][side],
                           "jdkReleaseSha256": sha((java / "release").read_bytes())}}
    (out / ("artifacts-" + side + ".json")).write_text(json.dumps(inventory, indent=2) + "\n")


def main():
    name, side, parent, fix = sys.argv[1:]
    registry = json.loads(Path(__file__).with_name("source-cases.json").read_bytes())
    config = registry[name]
    out = Path(os.environ["ITL_READINESS_OUT"]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=os.environ.get("ITL_READINESS_SCRATCH") or out) as tmp:
        build(config, name, side, {"parent": parent, "fix": fix}, out, Path(tmp))


if __name__ == "__main__":
    main()
