"""Measure a cacheable Gradle input using each revision's normalization declarations."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile

PINS = {"parent": "edc867e695aa0b086c1444f2d3c2cefbe32fccfb", "fix": "bf7cd196d2c4dd7c687e00cbb13520b1a6e81c55"}
SCRIPT = "build-logic/binary-compatibility/src/main/groovy/gradlebuild.binary-compatibility.gradle"
MIRROR = Path("/home/filip/.cache/in-the-loop/git-mirrors/gradle.git")
JDK = Path("/home/filip/.sdkman/candidates/java/25.0.5.0+8-tem")
VERSION = "9.9.0-milestone-2"
sha = lambda data: hashlib.sha256(data).hexdigest()


def setup_script(side):
    pin = PINS[side]
    text = subprocess.check_output(["git", "--git-dir", MIRROR, "show", pin + ":" + SCRIPT], text=True)
    # Only these declarations are lifted into the fixture. A changed plugin must be reviewed again.
    ignore = re.search(r'normalization \{\s+runtimeClasspath \{\s+ignore\("org/gradle/build-receipt.properties"\)\s+\}\s+\}', text)
    lines = re.search(r'inputs\.files\(currentClasspath\)(?:\s+\.withPropertyName\("currentClasspath"\)\s+\.withNormalizer\(ClasspathNormalizer\))?', text)
    if not lines or bool(ignore) != (side == "fix") or ("withNormalizer" in lines[0]) != bool(ignore):
        raise ValueError("the pinned Gradle script does not contain the registered declarations")
    return (ignore[0] if ignore else ""), lines[0], sha(text.encode())


def packed(path, member, stamp):
    items = {"Demo.class":member, "org/gradle/build-receipt.properties":("buildTimestamp=" + stamp + "\n").encode()}
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in items.items():
            archive.writestr(zipfile.ZipInfo(name, (2000,1,1,0,0,0)), data)
    with zipfile.ZipFile(path) as archive:
        return {name:sha(archive.read(name)) for name in sorted(archive.namelist())}


def measure(gradle, env, workspace, variant):
    cmd = [gradle, "-q", "--version"] if variant is None else [
        gradle, "--console=plain", "--info", "--build-cache", "--max-workers=2", "-Dorg.gradle.caching.debug=true", "inspectInput"]
    if init := os.environ.get("ITL_READINESS_GRADLE_INIT"):
        cmd[1:1] = ["-I",init]
    output = subprocess.check_output(cmd, cwd=workspace, env=env, text=True, stderr=subprocess.STDOUT)
    if variant is None:
        return output
    task = re.search(r"^> Task :inspectInput(?: (FROM-CACHE|UP-TO-DATE|SKIPPED|NO-SOURCE))?\s*$", output, re.M)
    key = re.search(r"Build cache key for task ':inspectInput' is ([0-9a-f]+)", output)
    if not task or not key:
        raise ValueError("task outcome or build-cache key unavailable: " + output[-3400:])
    dest = workspace / "build/result"
    return {"trial":variant,"outcome":task[1] or "EXECUTED","key":key[1],"outputSha256":sha(dest.read_bytes()),
            "stored":bool(re.search(r"Stored cache entry for task ':inspectInput'", output)),
            "loaded":bool(re.search(r"Loaded cache entry for task ':inspectInput'", output))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("side", choices=PINS)
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    ignore, inputs, blob = setup_script(args.side)
    with tempfile.TemporaryDirectory() as scratch:
        temp = Path(scratch)
        dist = temp / "dist"
        archive = Path(os.environ["ITL_READINESS_VIEW"]) / "downloads" / ("gradle-" + VERSION + "-bin.zip")
        subprocess.run(["unzip", "-q", archive, "-d", dist], check=True)
        gradle = dist / ("gradle-" + VERSION) / "bin/gradle"
        env = {**os.environ,"JAVA_HOME":str(JDK),"GRADLE_USER_HOME":str(temp / "gradle-home")}
        a, b = temp / "first", temp / "relocated"
        for folder in (a,b):
            folder.mkdir()
            (folder / "settings.gradle").write_text("rootProject.name='receipt-fixture'\nbuildCache { local { directory = new File(settingsDir.parentFile, 'cache') } }\n")
            (folder / "build.gradle").write_text(ignore + """
def currentClasspath = files("input.jar")
tasks.register("inspectInput") {
    """ + inputs + """
    outputs.file(layout.buildDirectory.file("result"))
    outputs.cacheIf { true }
    doLast {
        def jar = new java.util.zip.ZipFile(file("input.jar"))
        try {
            def contents = jar.getInputStream(jar.getEntry("Demo.class")).bytes
            def output = layout.buildDirectory.file("result").get().asFile
            output.parentFile.mkdirs()
            output.bytes = contents
        } finally { jar.close() }
    }
}
""")
        members = []
        for value in (1,2):
            (temp / "Demo.java").write_text("public class Demo { public int value() { return " + str(value) + "; } }")
            subprocess.run([JDK / "bin/javac","-g:none","-d",temp,temp / "Demo.java"],check=True)
            members.append((temp / "Demo.class").read_bytes())
        experiments = [("warm",a,0,"one",False),("outputs-present",a,0,"one",False),
                       ("unchanged-clean",a,0,"one",True),("timestamp",a,0,"two",True),
                       ("relocation",b,0,"two",True),("class-member",b,1,"two",True)]
        trials = []
        for label, folder, member, stamp, clean in experiments:
            result_file = folder / "build/result"
            if clean: result_file.unlink(missing_ok=True)
            inventory = packed(folder / "input.jar", members[member], stamp)
            result = measure(gradle,env,folder,label)
            if result["outputSha256"] != sha(members[member]):
                raise ValueError("cache returned different inspected class bytes")
            trials.append({**result,"members":inventory,"workspace":folder.name,"cleanOutputs":clean})
        cache_producers = {}
        for row in trials:
            if row["outcome"] == "FROM-CACHE":
                row["producer"] = cache_producers.get(row["key"])
                if not row["producer"] or not row["cleanOutputs"]:
                    raise ValueError("cache hit without a prior producer and clean outputs")
            elif row["outcome"] == "EXECUTED" and row["stored"]:
                cache_producers[row["key"]] = row["trial"]
        contract = {"schema":"guided-gradle-normalization-fixture/v1","side":args.side,"revision":PINS[args.side],
                    "pluginSha256":blob,"gradle":VERSION,"jdkReleaseSha256":sha((JDK/"release").read_bytes()),
                    "task":":inspectInput","normalization":ignore,"inputDeclaration":inputs,"trials":trials}
        args.output.mkdir(exist_ok=True,parents=True)
        (args.output / ("fixture-" + args.side + ".json")).write_text(json.dumps(contract,indent=2)+"\n")


if __name__ == "__main__":
    main()
