"""Replay T05.4 through the shared comparison on both pinned builds, inside the prepared job."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "examples/tools"))
from targets import public_comparison, upgrade_replay

BASELINE = public_comparison.read(HERE.parent / "measurements/T05.json")
OWNER = "org.springframework.boot.jarmode.tools.ToolsJarMode"
SHA = upgrade_replay.sha


def write(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def sbom_fixture(original, dest):
    location = "META-INF/build/a.cdx.json"
    with zipfile.ZipFile(original) as source, zipfile.ZipFile(dest, "w") as fixture:
        if location in source.namelist():
            raise ValueError("original already has the SBOM fixture")
        for item in source.infolist():
            data = source.read(item)
            if item.filename == "META-INF/MANIFEST.MF":
                main, sep, sections = data.partition(b"\r\n\r\n")
                if not sep or b"sbom-location:" in main.lower():
                    raise ValueError("unexpected original manifest")
                data = main + b"\r\nSbom-Location: " + location.encode() + sep + sections
            fixture.writestr(item, data)
        fixture.writestr(zipfile.ZipInfo(location), b'{"id":"A",\r\n"version":1}\r\n')


def collect(case, side, revision, classpath, work, tree, gradle):
    """Called by case_task.sh before the fresh build directory is removed."""
    original = BASELINE["sides"][side]
    if case != "T05" or revision != original["revision"] or gradle != original["gradle"]:
        raise ValueError("unexpected build for the registered comparison")
    jars = [Path(p) for p in Path(classpath).read_text().splitlines() if Path(p).is_file()]
    expected = [entry for entry in original["classpath"] if "jar" in entry]
    if [p.name for p in jars] != [e["jar"] for e in expected] or len(set(p.name for p in jars)) != len(jars):
        raise ValueError("runtime JAR order differs from the original measurement")
    binding = original["bindings"][OWNER]
    if jars[0] != Path(tree) / binding["provider"]:
        raise ValueError("wrong provider for ToolsJarMode")
    with zipfile.ZipFile(jars[0]) as jar:
        if hashlib.sha256(jar.read(OWNER.replace(".", "/") + ".class")).hexdigest() != binding["sha256"]:
            raise ValueError("fresh ToolsJarMode.class differs from the original measurement")
    dest = Path(work) / side
    dest.mkdir()
    built = {}
    for index, (path, entry) in enumerate(zip(jars, expected)):
        digest = SHA(path)
        if not path.is_relative_to(tree) and digest != entry["sha256"]:
            raise ValueError(f"changed external dependency {path.name}")
        built[path.name] = digest
        if index == 0:
            sbom_fixture(path, dest / path.name)
        else:
            shutil.copyfile(path, dest / path.name)
    write(dest / "build.json", {"jars": built, "subjectClassSha256": binding["sha256"],
                                "jdkReleaseSha256": SHA(Path(os.environ["JAVA_HOME"]) / "release")})


def verify():
    if not os.environ.get("ITL_READINESS_DOOR"):
        raise ValueError("requires the prepared T05 job environment")
    spec = public_comparison.read(HERE / "comparison.json")
    if spec["revisions"] != BASELINE["pins"]:
        raise ValueError("registered pins differ from T05")
    jdk = Path.home() / ".sdkman/candidates/java/25.0.5.0+8-tem"
    mirror = Path.home() / ".cache/in-the-loop/git-mirrors/spring-boot.git"
    with tempfile.TemporaryDirectory(dir=os.environ.get("ITL_READINESS_SCRATCH")) as tmp:
        work = Path(tmp)
        env = dict(os.environ, CASE_MIRROR=str(mirror), CASE_FIX=spec["revisions"]["fix"],
                   CASE_PARENT=spec["revisions"]["parent"], T_TEST_PROJECT="loader:spring-boot-jarmode-tools",
                   ITL_READINESS_SCRATCH=tmp)
        classpaths, hashes, builds = {}, {}, {}
        for side in public_comparison.SIDES:
            subprocess.run(["bash", ROOT / "verification/setups/spring-boot-t01-t10/case_task.sh", "T05",
                            "public-" + side, work, Path(__file__).resolve()], check=True, env=env)
            builds[side] = public_comparison.read(work / side / "build.json")
            if builds[side]["jdkReleaseSha256"] != SHA(jdk / "release"):
                raise ValueError("build and replay JDK releases differ")
            classpaths[side] = [side + "/" + jar for jar in builds[side]["jars"]]
            hashes.update({name: SHA(work / name) for name in classpaths[side]})
        case = work / "comparison"
        shutil.copytree(HERE / "caller", case / "caller")
        shutil.copyfile(HERE / "comparison.json", case / "comparison.json")
        runtime = {"cache": "t05", "jdk": jdk.name, "jdkReleaseSha256": SHA(jdk / "release"), "sha256": hashes,
                   "deployments": {"pins": {"classpath": classpaths, "providers": {OWNER: 0}}}}
        write(case / "runtime.json", runtime)
        os.environ.update(PUBLIC_COMPARISON_CACHE=tmp, PUBLIC_COMPARISON_JDK=str(jdk))
        result = public_comparison.replay(case, record=True, authored=True)
        write(HERE / "receipt.json", {"revisions": spec["revisions"], "readiness": BASELINE["readiness"],
                                      "builds": builds, "runtime": runtime, "replay": result})
        rows = result["deployments"]["pins"]["observations"]
        if [(row["side"], row["prediction"]) for row in rows] != [("parent", "matched"), ("fix", "matched")]:
            raise ValueError("the original JVM refuted the T05.4 registration")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        collect(*sys.argv[1:])
