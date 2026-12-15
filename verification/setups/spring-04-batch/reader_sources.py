"""Supplemental build for the two readers whose original Gradle plugin is unavailable.

Resolve the selected external modules in a separate Gradle project. Compile the
reader and its transitive Batch sources from the pin with javac 8. No Batch
dependency, released or otherwise, may supply a missing class.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "jobs"))
import case_task as task

MODULE = "spring-batch-infrastructure"
ITEM = "org/springframework/batch/item/"
ROOTS = {
    "J09": ["json/JsonItemReader", "json/JacksonJsonObjectReader"],
    "J10": ["file/builder/FlatFileItemReaderBuilder"],
}


def dependencies(case, build):
    def version(key):
        values = re.findall(r"^\s*" + key + r"\s*=\s*'([^']+)'", build, re.M)
        if len(values) != 1:
            raise ValueError(f"Expected one {key} in the pin")
        return values[0]

    spring = version("springVersionDefault")
    if case == "J09":
        if spring != "5.2.4.BUILD-SNAPSHOT" or version("jackson2Version") != "2.10.1":
            raise ValueError("J09 dependency declarations changed")
        # Both pins allow a springVersion override. Keep this choice explicit.
        return ["org.springframework:spring-core:5.2.4.RELEASE",
                "com.fasterxml.jackson.core:jackson-databind:2.10.1"]
    if case != "J10" or spring != "5.2.0.RELEASE":
        raise ValueError("Expected the J10 declarations")
    return [f"org.springframework:spring-context:{spring}"]


def resolve(spec, tree, jdk, work, scratch, view):
    wrapper = (tree / "gradle/wrapper/gradle-wrapper.properties").read_text()
    version = re.search(r"distributionUrl=.*gradle-([0-9.]+)-all\.zip", wrapper)[1]
    task.extract_gradle(view / f"downloads/gradle-{version}-all.zip", work, version)
    project = work / "dependencies"
    project.mkdir()
    (project / "settings.gradle").write_text("rootProject.name = 'reader-dependencies'\n")
    coords = dependencies(spec["case"], (tree / "build.gradle").read_text())
    (project / "build.gradle").write_text(
        "apply plugin: 'java'\nrepositories { mavenCentral() }\ndependencies {\n"
        + "".join(f"  implementation '{coord}'\n" for coord in coords) + "}\n")
    init = work / "runtime.init.gradle"
    init.write_text(task.GRADLE_RUNTIME)
    env = dict(os.environ, JAVA_HOME=str(jdk), ITL_RUNTIME_OUT=str(work),
               GRADLE_USER_HOME=str(scratch / ("gradle-home-" + spec["case"] + "-readers")))
    subprocess.run(["bash", work / f"gradle-{version}/bin/gradle", "--no-daemon", "--max-workers=2",
                    "-I", env["ITL_READINESS_GRADLE_INIT"], "-I", init, "itlRuntimeClasspath"],
                   check=True, env=env, cwd=project)
    lines = task.gradle_runtime(work / "_.txt")
    if not set(coords) <= {c for kind, c, path in lines if kind == "module"}:
        raise ValueError("Selected versions absent from the resolved runtime")
    for kind, coord, path in lines:
        with zipfile.ZipFile(path) as jar:
            if kind != "module" or any(n.startswith("org/springframework/batch/") for n in jar.namelist()):
                raise ValueError(f"Unexpected Batch provider or non-module dependency {coord}")
    return lines


def build(spec, side, out, work):
    case = spec["case"]
    pin = spec["revisions"][side]
    view = Path(os.environ["ITL_READINESS_VIEW"])
    scratch = Path(os.environ.get("ITL_READINESS_SCRATCH", work))
    jdk = task.jdk_home(spec["jdks"][0], view, scratch)
    tree = work / "pin"
    task.checkout(os.path.expanduser(spec["mirror"]), pin, tree)
    lines = resolve(spec, tree, jdk, work, scratch, view)
    src = tree / MODULE / "src/main"
    classes = work / "classes"
    classes.mkdir()
    roots = [ITEM + name for name in ROOTS[case]]
    subprocess.run([jdk / "bin/javac", "-g", "-proc:none", "-encoding", "UTF-8",
                    "-d", classes, "-sourcepath", src / "java",
                    "-classpath", os.pathsep.join(str(p) for _, _, p in lines),
                    *(src / "java" / (name + ".java") for name in roots)], check=True)
    keep = Path(os.environ.get("CASE_JARS_TO", work / "jars")) / side
    keep.mkdir(parents=True, exist_ok=True)
    jar = keep / f"{MODULE}-{case}-readers.jar"
    with zipfile.ZipFile(jar, "w") as archive:
        for folder in (classes, src / "resources"):
            for entry in sorted(p for p in folder.rglob("*") if p.is_file()):
                name = entry.relative_to(folder).as_posix()
                archive.writestr(zipfile.ZipInfo(name), entry.read_bytes())
    record = task.inventory(case, side, pin, keep, roots[:1],
                            "JDK 8 javac on reader roots and their pinned source dependencies only")
    if any(root + ".class" not in record["jars"][0]["members"] for root in roots):
        raise ValueError("A reader is missing from the compiled archive")
    record["readerRoots"] = {root: hashlib.sha256((src / "java" / (root + ".java")).read_bytes()).hexdigest()
                             for root in roots}
    record["runtime"] = {MODULE: {"own": [jar.name], "entries": task.runtime_rows(lines, keep)}}
    record["bindingControl"] = task.binding_control(record, keep, work)
    if not record["bindingControl"]["holds"]:
        raise ValueError("A changed member did not break the archive binding")
    (out / f"artifacts-{side}.json").write_text(json.dumps(record, sort_keys=True, indent=1) + "\n")


if __name__ == "__main__":
    spec_path, side, expected_digest = sys.argv[1:]
    if hashlib.sha256(Path(__file__).read_bytes()).hexdigest() != expected_digest:
        raise ValueError("Request a new operation for the changed source adapter")
    destination = Path(os.environ["ITL_READINESS_OUT"]).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination) as temp:
        build(json.loads(Path(spec_path).read_text()), side, destination, Path(temp))
