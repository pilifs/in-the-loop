"""Retry an original strict target with the state recorded by its initializer on the locked JVM."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

from inspect_bytecode import ROOT, class_bytes, original_inputs
from project_evidence import digest, load, within, write
from targets import interfaces, public_comparison, route, runtime_maven


def run(directory, request, result, out, work):
    original = directory.parents[1]
    asset = original / "public"
    paths, jdk, feature = original_inputs(directory, request)
    side = request["sides"][0]
    jar = paths[side]
    anchor = load(original / "caller-target.json")
    target = load(asset / "target.json")
    task = next(t for t in target["tasks"] if t["id"] == anchor["tasks"][side])
    claim = load(asset / task["claim"])
    prior = anchor["previousReceipts"][side]
    if (task["engine"] != "native" or task["gaps"] != "strict" or claim["bounds"] != anchor["bounds"]
            or len(prior["classpath"]) != 1 or prior["classpath"][0]["sha256"] != digest(jar.read_bytes())):
        raise ValueError("the original strict target or ordered dependency differs")
    for name, expected in request["inputs"].items():
        if digest(within(ROOT, name).read_bytes()) != expected:
            raise ValueError("the frozen startup input differs: " + name)
    copy = work / "subject"
    for name, expected in anchor["targetInputs"].items():
        source = within(asset, name)
        if digest(source.read_bytes()) != expected:
            raise ValueError("the original target input differs: " + name)
        destination = within(copy, name)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
    os.environ.update(JAVA_HOME=str(jdk), TARGETS_JDK_HOME=str(jdk), TARGETS_CACHE=str(work/"cache"),
                      PATH=str(jdk/"bin") + os.pathsep + os.environ["PATH"], LANG="C.UTF-8", TZ="UTC")
    for key in ("_JAVA_OPTIONS", "JDK_JAVA_OPTIONS", "JAVA_TOOL_OPTIONS", "CLASSPATH"):
        os.environ.pop(key, None)
    runtime_maven.CACHE = work / "cache"
    runtime_maven.Cache().store(jar, digest(jar.read_bytes()))
    classes = work / "caller"
    classes.mkdir()
    subprocess.run([jdk/"bin/javac", "-parameters", "-cp", jar, "-d", classes,
                    *sorted((copy/"caller").rglob("*.java"))], check=True)
    if public_comparison.class_digests(classes) != prior["callerClasses"]:
        raise ValueError("the compiled public caller differs from its original strict attempt")
    history = load(within(original, prior["path"]))
    root = request["initializer"]
    class_sha = digest(class_bytes(jar, root.replace(".", "/"), feature))
    argv = list(history["argv"])
    argv[0] = os.environ["JVMCONTRACT"]
    for flag, value in (("--classes", classes), ("--classpath", jar)):
        argv[argv.index(flag) + 1] = str(value)
    argv += ["--observed-initializer", root, "--work", str(work/"capture")]
    capture = subprocess.run(argv, capture_output=True, text=True, timeout=180)
    candidate = json.loads(capture.stdout) if capture.stdout.strip().startswith("[") else []
    write(out/"capture.json", {"argv": argv[1:], "exitCode": capture.returncode,
                               "outcomes": candidate, "diagnostic": capture.stderr.strip()})
    result.update(captureSha256=digest((out/"capture.json").read_bytes()), classSha256=class_sha)
    raw = candidate[0] if len(candidate) == 1 else {}
    prefix = "observed-initializer:" + root + ":" + class_sha + ":"
    states = [a["id"][len(prefix):] for a in (raw.get("stated") or {}).get("assumptions", [])
              if a.get("basis") == "engine" and a.get("kind") == "library" and (a.get("id") or "").startswith(prefix)]
    if len(states) != 1 or not re.fullmatch(r"[a-f0-9]{64}", states[0]):
        result["firstOperation"] = {"capture the original initializer": raw.get("problem") or capture.stderr.strip()
                                    or "the checker did not consume one state bound to the original class bytes"}
        return
    # The original question and oracle stay fixed. Only the repeat's initializer input comes from the first JVM.
    result["stateSha256"] = states[0]
    write(copy / task["claim"], {**claim, "observedInitializers": {root: states[0]}})
    receipt = route.run(copy, {"id": load(directory/"comparison.json")["entry"]}, target, task["id"],
                        work/"target", checker_seconds=anchor["seconds"])
    if isinstance(receipt, interfaces.Unsupported):
        result["firstOperation"] = {"run the target with the captured state": receipt.diagnostic or receipt.describe()}
        return
    attempt = receipt.attempt
    path = copy / receipt.path
    shutil.copytree(path.parent, out/"target"/attempt)
    shutil.copytree(copy/"receipts"/task["id"]/"executions"/attempt, out/"target/executions"/attempt)
    prepared = work/"target"/attempt/"prepare"/side/(side+".jar")
    with zipfile.ZipFile(prepared) as archive:
        compiled = {n: digest(archive.read(n)) for n in archive.namelist() if n.endswith(".class")}
    if compiled != prior["callerClasses"]:
        raise ValueError("the independently prepared target contains different caller bytecode")
    result.update(targetReceipt="target/"+attempt+"/result.json", callerJarSha256=digest(prepared.read_bytes()),
                  callerClasses=compiled)
    conclusion = load(path)["conclusion"]
    if conclusion["status"] == "established" and conclusion["vacuous"] is False:
        result["status"] = "established"
    else:
        result["firstOperation"] = {"qualify the startup-conditioned target": load(path)["evidence"].get("problem")
                                    or conclusion["label"]}


def main(directory, expected_digest):
    path = directory/"bytecode-question.json"
    if digest(path.read_bytes()) != expected_digest:
        raise ValueError("the queued startup target registration differs")
    spec = load(path)
    job = os.environ["VERIFY_JOB_ID"]
    out = directory/"inspections"/job
    out.mkdir(parents=True, exist_ok=False)
    result = {"schema":"project-bytecode-observation/v1", "job":job, "registrationSha256":expected_digest,
              **{k:spec[k] for k in ("url", "assessment", "revisions", "id", "artifacts", "readiness", "jdkReleaseSha256")},
              "status":"open"}
    try:
        with tempfile.TemporaryDirectory() as tmp:
            run(directory, spec, result, out, Path(tmp))
    except Exception as error:
        result["firstOperation"] = {"execute the registered startup target": str(error)}
        raise
    finally:
        write(out/"result.json", result)


if __name__ == "__main__":
    main(within(ROOT, sys.argv[1]), sys.argv[2])
