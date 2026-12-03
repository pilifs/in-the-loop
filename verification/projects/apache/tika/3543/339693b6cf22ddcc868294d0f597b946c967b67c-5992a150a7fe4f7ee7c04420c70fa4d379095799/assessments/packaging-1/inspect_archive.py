"""Inspect tika-core's attached test artifact on the two original, prepared Maven projects."""
import os
from pathlib import Path
import subprocess
import tempfile
import sys
import zipfile

CASE = Path(__file__).resolve().parent
ROOT = next(p for p in CASE.parents if (p / "llm-dlc/tools/project_pr.py").is_file())
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
from project_evidence import digest, load, write


def git(tree, *args):
    return subprocess.check_output(["git", "-C", str(tree), *args], text=True).strip()


def inspect(side, revision, work, mirror, maven, jdk, consumer, request):
    tree = work / side
    subprocess.run(["git", "-c", "init.defaultBranch=pin", "init", "--quiet", tree], check=True)
    git(tree, "fetch", "--quiet", "--no-tags", "--depth=1",
        "--upload-pack=git -c uploadpack.allowAnySHA1InWant=true upload-pack", str(mirror), revision)
    git(tree, "-c", "advice.detachedHead=false", "checkout", "--quiet", "--detach", "FETCH_HEAD")
    if git(tree, "rev-parse", "HEAD") != revision:
        raise ValueError("the prepared checkout differs from the registered revision")
    sources = request["sourceBlobs"][side]
    if any(git(tree, "rev-parse", "HEAD:" + name) != blob for name, blob in sources.items()):
        raise ValueError("the pinned test source or its packaging POM changed")
    skip = ["rat.skip", "checkstyle.skip", "spotbugs.skip", "pmd.skip", "cpd.skip", "japicmp.skip", "maven.javadoc.skip",
            "jacoco.skip", "animal.sniffer.skip", "cyclonedx.skip", "spdx.skip", "enforcer.skip", "spotless.check.skip",
            "spotless.apply.skip", "revapi.skip", "license.skip", "forbiddenapis.skip", "bnd.baseline.skip", "gpg.skip",
            "maven.source.skip", "sortpom.skip", "impsort.skip"]
    cmd = [str(maven / "bin/mvn"), "-B", "--no-transfer-progress", "-pl", "tika-core", "-am",
           *["-D" + key + "=true" for key in skip], "-Dtest=MimeTypesReaderTest", "-Dsurefire.failIfNoSpecifiedTests=false",
           "-DincludeScope=test", "package", "dependency:copy-dependencies"]
    if not os.environ.get("ITL_READINESS_DOOR"):
        cmd.insert(1, "-o")
    subprocess.run(cmd, cwd=tree, check=True, env={**os.environ, "JAVA_HOME":str(jdk),
                   "PATH":str(jdk / "bin") + os.pathsep + os.environ["PATH"], "MAVEN_OPTS":"-Xmx2g"})
    target = tree / "tika-core/target"
    archive, = target.glob("tika-core-*-tests.jar")
    main = target / (archive.name.removesuffix("-tests.jar") + ".jar")
    member = request["testClass"].replace(".", "/") + ".class"
    with zipfile.ZipFile(archive) as tests, zipfile.ZipFile(main) as product:
        if member in product.namelist() or tests.namelist().count(member) != 1:
            raise ValueError("the changed tester is not exclusive to the attached archive")
        data = tests.read(member)
        if data != (target / "test-classes" / member).read_bytes():
            raise ValueError("the packaged tester differs from the class compiled on this revision")
    cp = [consumer, archive, main, *sorted((target / "dependency").glob("*.jar"))]
    output = subprocess.check_output([jdk / "bin/java", "-Xmx128m", "-cp", os.pathsep.join(map(str, cp)), "ArchiveConsumer",
                                      archive, request["testClass"], request["entry"], request["control"]["entry"]], text=True)
    methods = dict(line.split("=", 1) for line in output.splitlines())
    if methods != request["expected"][side]:
        raise ValueError(f"{side}: the registered archive consumer observed {methods!r}")
    return {"revision":revision, "testArchive":archive.name, "testArchiveSha256":digest(archive.read_bytes()),
            "mainJarSha256":digest(main.read_bytes()), "member":member, "classSha256":digest(data),
            "mainContainsTester":False, "methods":methods, "sourceBlobs":sources}


def main():
    question = CASE / "bytecode-question.json"
    req = load(question)
    if not os.environ.get("ITL_READINESS_VIEW"):
        raise ValueError("run with the registered Tika offline readiness bundle")
    handoff = load(CASE.parents[1] / "handoff.json")
    lock = ROOT / handoff["lock"]
    if digest(lock.read_bytes()) != handoff["lockSha256"] or handoff["revisions"] != req["revisions"]:
        raise ValueError("the Tika comparison or input lock differs from its original handoff")
    tools = {e["id"]:Path(e["path"]).expanduser() for e in load(lock)["entries"] if e.get("path")}
    jdk, maven = tools[handoff["jdk"]["id"]], tools["tool:maven-3.10.0"]
    mirror = Path(next(s["mirror"] for s in load(ROOT / handoff["setup"]["request"])["sources"] if s["name"] == "tika")).expanduser()
    source = CASE / "ArchiveConsumer.java"
    if digest(source.read_bytes()) != req["consumerSha256"] or digest((jdk / "release").read_bytes()) != req["jdkReleaseSha256"]:
        raise ValueError("the downstream consumer or JDK differs from registration")
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        classes = work / "consumer"
        classes.mkdir()
        subprocess.run([jdk / "bin/javac", "-proc:none", "-d", classes, source], check=True)
        sides = {side:inspect(side, req["revisions"][side], work, mirror, maven, jdk, classes, req) for side in req["sides"]}
    job = os.environ["VERIFY_JOB_ID"]
    write(CASE / "inspections" / job / "result.json", {"schema":"project-bytecode-observation/v1",
          **{k:req[k] for k in ("id","url","assessment","revisions","artifacts","readiness")}, "job":job,
          "registrationSha256":digest(question.read_bytes()), "consumerSha256":req["consumerSha256"], "status":"established",
          "sides":sides})


if __name__ == "__main__":
    main()
