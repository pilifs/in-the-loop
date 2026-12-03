"""Run the original cold targets and their unchanged oracles on the registered bootstrap image."""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from inspect_bytecode import ROOT, original_inputs
from project_evidence import digest, load, within, write

sys.path.insert(0, str(ROOT / "verification/experiments/java-pr-intake-2026-11-30"))
import qualify_chains


def module_index(path):
    """Read the JIMAGE header and all four index sections independently of the native reader."""
    with path.open("rb") as stream:
        header = stream.read(28)
        endian = "<" if header[:4] == bytes.fromhex("dadafeca") else ">"
        magic, version, _, count, slots, locations, strings = struct.unpack(endian + "7I", header)
        size = slots * 8 + locations + strings
        if magic != 0xCAFEDADA or version != 0x10000 or not 0 < count <= slots or size > path.stat().st_size - 28:
            raise ValueError("unsupported or incomplete JDK module image index")
        index = stream.read(size)
        if len(index) != size:
            raise ValueError("short JDK module image index")
        return digest(header + index)


def model_controls(jdk, directory, spec, work, out):
    classes = work / "classes"
    classes.mkdir()
    subprocess.run([jdk / "bin/javac", "-proc:none", "-d", classes, directory / "BootstrapControl.java"], check=True)
    source = spec["bootstrap"]
    oracle = subprocess.check_output([jdk / "bin/java", "-Xmx128m", "-XX:-UsePerfData", "-cp", classes,
                                      source["controlClass"], source["binaryName"]], text=True, timeout=30)
    values = dict(line.split("=", 1) for line in oracle.splitlines())
    image = {"indexSha256": module_index(jdk / "lib/modules")}
    for name in source["nativeLibraries"]:
        with (jdk / "lib" / name).open("rb") as stream:
            image[name] = hashlib.file_digest(stream, "sha256").hexdigest()
    controls = {"image": image, "jvm": values, "checker": {}}
    write(out / "controls.json", controls)
    if values != source["expectedJvm"] or image != {"indexSha256": source["indexSha256"], **source["nativeLibraries"]}:
        raise ValueError("original bootstrap lookup, class origin, launch or selected runtime image differs")
    for method, expected in source["checkerControls"].items():
        target = source["controlClass"] + "#" + method + "()"
        cmd = [os.environ["JVMCONTRACT"], "prove", target, "--classes", str(classes), "--engine", "native",
               "--gaps", "strict", "--assert", "result", "--work", str(work / method), "--json"]
        run = subprocess.run(cmd, text=True, capture_output=True, timeout=60)
        outcomes = json.loads(run.stdout)
        controls["checker"][method] = {"target": target, "exitCode": run.returncode, "outcomes": outcomes}
        write(out / "controls.json", controls)
        if len(outcomes) != 1 or outcomes[0].get("verdict") != expected:
            raise ValueError("strict checker control differs at " + method)


def main(directory, expected):
    registration = directory / "bytecode-question.json"
    if digest(registration.read_bytes()) != expected:
        raise ValueError("the cold target registration changed")
    req = load(registration)
    job = os.environ["VERIFY_JOB_ID"]
    out = directory / "inspections" / job
    out.mkdir(parents=True, exist_ok=False)
    original = directory.parents[1]
    side_run = original / "runs" / job
    result = {"schema": "project-bytecode-observation/v1", "job": job, "registrationSha256": expected,
              **{k: req[k] for k in ("id", "url", "assessment", "revisions", "artifacts", "readiness")}, "status": "open"}
    operation = "bind the pinned JDK, original Guava artifacts and unchanged target registration"
    try:
        for path, sha in req["inputs"].items():
            if digest(within(ROOT, path).read_bytes()) != sha:
                raise ValueError("registered input differs: " + path)
        _, jdk, _ = original_inputs(directory, req)
        for name in ("JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS", "CLASSPATH", "LD_PRELOAD", "LD_LIBRARY_PATH"):
            os.environ.pop(name, None)
        os.environ.update(JAVA_HOME=str(jdk), TARGETS_JDK_HOME=str(jdk), PATH=str(jdk / "bin") + os.pathsep + os.environ["PATH"],
                          JVMCONTRACT_JAVA_OPTS="-Xmx256m", LANG="C.UTF-8", TZ="UTC")
        operation = "check the original bootstrap lookup and its independent JVM and checker controls"
        with tempfile.TemporaryDirectory() as tmp:
            model_controls(jdk, directory, req, Path(tmp), out)
        operation = "rerun both original strict targets from cold application initialization"
        qualify_chains.main(original, digest((original / "caller-target.json").read_bytes()))
        raw = load(side_run / "execution.json")
        statuses = {r["side"]: load(within(side_run, r["receipt"]))["conclusion"]["status"] for r in raw["rows"]}
        result["targetStatuses"] = statuses
        if statuses == {"parent": "established", "fix": "established"}:
            result["status"] = "established"
    except Exception as exc:
        result["firstOperation"] = {operation: str(exc)}
        raise
    finally:
        if side_run.exists():
            side_run.rename(out / "target")
        write(out / "result.json", result)


if __name__ == "__main__":
    main(within(ROOT, sys.argv[1]), sys.argv[2])
