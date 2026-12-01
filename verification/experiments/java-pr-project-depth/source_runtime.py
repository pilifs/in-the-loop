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
    whole = config.get("wholeModule", False)
    selected = files if whole else sorted({p for p in files if p in changed or p in config["alsoCompile"]})
    if not selected:
        raise ValueError("the selected original source set is empty")
    implicit = roots if config["sourceClosure"] else config.get("implicitSourceRoots", [])
    if not set(implicit) <= set(roots):
        raise ValueError("the implicit source roots must be declared inputs")
    materialized = sorted(set(selected) | {name for name in files if any(name.startswith(p + "/") for p in implicit)})
    sources = {}
    for name in materialized:
        data = read("show", revision + ":" + name)
        path = work / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        sources[name] = sha(data)
    support = maven_inputs(config["coordinates"][side], work, java)
    resources = {}
    generated = {}
    compilation = [work / name for name in selected]
    if whole:
        # No JAR of the subject module is present in either the compiler or JVM classpath.
        artifact_id = case.rsplit("-", 1)[0]
        support = [jar for jar in support if not jar.name.startswith(artifact_id + "-")]
        pom = read("show", revision + ":pom.xml")
        document = ET.fromstring(pom)
        ns = {"m": "http://maven.apache.org/POM/4.0.0"}
        project = {key: document.findtext("m:" + key, namespaces=ns)
                   or document.findtext("m:parent/m:" + key, namespaces=ns) for key in ("groupId", "artifactId", "version")}
        if project["artifactId"] != artifact_id or not all(project.values()):
            raise ValueError("version information is missing from the original POM")
        sources["pom.xml"] = sha(pom)
        root = "src/main/java/"
        for name in read("ls-tree", "-r", "--name-only", revision, root, "src/main/resources/").decode().splitlines():
            if name.startswith("src/main/resources/"):
                data = read("show", revision + ":" + name)
                resources[name.removeprefix("src/main/resources/")] = data
                sources[name] = sha(data)
            elif name.endswith("/PackageVersion.java.in"):
                template = read("show", revision + ":" + name)
                sources[name] = sha(template)
                package = name.removeprefix(root).rsplit("/", 1)[0].replace("/", ".")
                replacements = {"@package@": package, "@projectgroupid@": project["groupId"],
                                "@projectartifactid@": artifact_id, "@projectversion@": project["version"]}
                value = template.decode()
                for token, replacement in replacements.items():
                    if token not in value:
                        raise ValueError("unrecognized version template: " + token)
                    value = value.replace(token, replacement)
                dest = work / name.removesuffix(".in")
                dest.write_text(value)
                compilation.append(dest)
                generated[name] = {"substitutions": replacements, "javaSha256": sha(dest.read_bytes())}
        if len(generated) != 1:
            raise ValueError("the complete module needs its original version template")
    classes = work / "classes"
    classes.mkdir()
    classpath = os.pathsep.join(str(p) for p in support)
    sourcepath = os.pathsep.join(str(work / p) for p in implicit) if implicit else str(classes)
    subprocess.run([java / "bin/javac", "-J-Xmx768m", "-proc:none", "--release", "17", "-g", "-parameters",
                    "-cp", classpath or str(classes), "-sourcepath", sourcepath, *(["-Xprefer:source"] if implicit else []), "-d", classes,
                    *compilation], check=True)
    bytecode = {p.relative_to(classes).as_posix(): p.read_bytes() for p in sorted(classes.rglob("*.class"))}
    if not bytecode:
        raise ValueError("javac emitted no original classes")
    jar = work / (case + "-exact.jar")
    with zipfile.ZipFile(jar, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in {**bytecode, **resources}.items():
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
    main["members"] = {k: sha(v) for k, v in {**bytecode, **resources}.items()}
    owners = {name.removeprefix(prefix + "/").removesuffix(".java")
              for prefix in roots for name in selected if name in changed and name.startswith(prefix + "/")}
    main["changedClasses"] = {name: main["members"][name] for name in bytecode
                              if name.removesuffix(".class").split("$")[0] in owners}
    if not main["changedClasses"]:
        raise ValueError("the source build contains no class touched by this comparison")
    inventory = {"case": case, "revision": revision, "step": side, "jars": [main],
                 "dependencies": [retain(p) for p in support],
                 "build": {"sourceRoots": roots, "sourceClosure": config["sourceClosure"], "wholeModule": whole,
                           "selected": selected, "implicitSourceRoots": implicit, "sourceSha256": sources,
                           "generated": generated, "resources": {name: sha(data) for name, data in resources.items()},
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
