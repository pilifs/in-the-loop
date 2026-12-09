"""Execute the registered caller and its independent JVM observation in one routed worker."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import socket
import subprocess
import sys
import time
from urllib.parse import unquote, urlsplit


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def identity(path):
    st = path.stat()
    return [st.st_dev, st.st_ino]


def run(command, **kwargs):
    return subprocess.run(command, text=True, capture_output=True, check=True, timeout=120, **kwargs).stdout


def check_side(case, task, side, contract, jars, jdk, checker, output):
    expected = contract["tasks"][task][side]
    classes = output / "classes"
    driver = output / "driver"
    classes.mkdir(parents=True)
    driver.mkdir()
    cp = os.pathsep.join(map(str, jars))
    args = [jdk / "bin/javac", "-parameters", "-implicit:none"]
    run([*args, "-cp", cp, "-d", classes, *sorted(Path("caller").glob("*.java"))])
    caller_classes = {p.relative_to(classes).as_posix(): digest(p) for p in classes.rglob("*.class")}
    if caller_classes != expected["classes"]:
        raise ValueError(f"{side} caller bytecode differs: {caller_classes}")
    caller = output / "caller.jar"
    jar_args = [item for name in sorted(caller_classes) for item in ("-C", str(classes), name)]
    run([jdk / "bin/jar", "--create", "--file", caller, "--date=2026-01-01T00:00:00Z", "--no-manifest", *jar_args])
    hashes = [digest(p) for p in [caller, *jars]]
    if hashes != expected["ordered"]:
        raise ValueError(f"{side} ordered classpath differs: {hashes}")
    runtime = os.pathsep.join(map(str, [caller, *jars]))
    run([*args, "-cp", runtime, "-d", driver, *sorted(Path("control").glob("*.java"))])
    main, probes = {"lang": ("datawork.Cases", []), "numbers": ("FractionControl", range(55, 63)),
                    "guava": ("ChainControl", range(9))}[case]
    lines = run([jdk / "bin/java", "-XX:-UsePerfData", "-Xmx256m", "-cp", str(driver) + os.pathsep + runtime,
                 main, *map(str, probes)]).splitlines()
    rows = [json.loads(line) for line in lines]
    if case == "lang":
        if rows != expected["direct"]:
            raise ValueError(f"{side} direct decimal observations differ")
    else:
        oracle = next(Path("control").glob("*_oracle.py"))
        if issues := runpy.run_path(str(oracle))["check"](lines):
            raise ValueError(str(issues))
        for row in rows:
            origins = row["origins"]
            if origins["PublicCaller"] != hashes[0] or sorted(origins.values()) != sorted(hashes):
                raise ValueError("the JVM loaded different classes")
    # Replay precisely the historical checker command, with the prepared paths rebound.
    flags = expected["arguments"].copy()
    flags[flags.index("--classes") + 1] = str(caller.resolve())
    flags[flags.index("--classpath") + 1] = cp
    proc = subprocess.run([checker, *flags], cwd=output, capture_output=True, text=True, timeout=155)
    if not proc.stdout.strip():
        raise ValueError(f"checker exited {proc.returncode}: {proc.stderr[-900:]}")
    answers = json.loads(proc.stdout)
    if len(answers) != 1:
        raise ValueError("expected one strict checker conclusion")
    answer = answers[0]
    if proc.returncode != expected["exit"] or answer["verdict"] != expected["verdict"]:
        raise ValueError(f"{side} checker disagreement: {answer['verdict']}, {answer.get('problem')}")
    if (answer["target"], answer["assume"], answer["assert"]) != (flags[1], flags[flags.index("--assume") + 1], flags[flags.index("--assert") + 1]):
        raise ValueError("the checker answered a different entry or predicate")
    witness = answer.get("counterexample") or {}
    if task == "precise" and side == "parent" and witness.get("input") != "precise(code=0)":
        raise ValueError("selector zero was not reproduced")
    if case == "guava" and side == "parent" and "java.lang.Class.forName" not in (answer.get("problem") or ""):
        raise ValueError("parent stopped at a different operation")
    return {"pin": contract["revisions"][side], "classes": caller_classes, "orderedSha256": hashes, "rows": rows,
            "strict": {"verdict": answer["verdict"], "conclusion": expected["conclusion"], "entry": answer["target"],
                       "assume": answer["assume"], "assert": answer["assert"], "problem": answer.get("problem"),
                       "proof": answer.get("proof"), "witness": witness.get("input"), "exit": proc.returncode,
                       "argv": [str(checker), *flags], "stdoutSha256": hashlib.sha256(proc.stdout.encode()).hexdigest()}}


def main(task, repetition):
    contract = json.loads(Path("contract.json").read_bytes())
    op = contract["operation"]
    tmp, work = Path(os.environ["TMPDIR"]), Path.cwd()
    view = Path(os.environ["REPLAY_INPUT"])
    jdk, checker = [Path(r["path"]).expanduser() for r in op["reads"]]
    os.environ.update(JAVA_HOME=str(jdk), PATH=str(jdk / "bin") + os.pathsep + os.environ["PATH"],
                      JVMCONTRACT_JAR_RELEASE=contract["jdkRelease"]["JAVA_VERSION"].split(".")[0], LC_ALL="C.UTF-8", TZ="UTC")
    interfaces = [name for _, name in socket.if_nameindex()]
    if set(interfaces) - {"lo"} or digest(checker) != op["reads"][1]["sha256"]:
        raise ValueError("offline policy or checker identity differs")
    release = dict(line.split("=", 1) for line in (jdk / "release").read_text().splitlines() if "=" in line)
    if any(release[k].strip('"') != v for k, v in contract["jdkRelease"].items()):
        raise ValueError("runtime differs from the registered JDK")
    jars = {"parent": [], "fix": []}
    members = []
    for pin in op["pinned"]:
        p = view / pin["path"]
        if digest(p) != pin["sha256"] or os.access(p, os.W_OK):
            raise ValueError("input is changed or writable")
        if Path(unquote(urlsplit(pin["url"]).path)).exists():
            raise ValueError("the private producer source leaked into the worker")
        side = pin["path"].split("/")[1]
        jars[side].append(p)
        members.append({"member": pin["path"], "sha256": pin["sha256"], "inode": identity(p),
                        "allocatedBytes": p.stat().st_blocks * 512})
    if any(Path(path).exists() for path in contract["excluded"]):
        raise ValueError("a producer path is visible in the consumer")
    ready = {"job": os.environ["VERIFY_JOB_ID"], "attempt": os.environ["VERIFY_ATTEMPT_ID"], "source": os.environ["VERIFY_SOURCE_COMMIT"],
             "input": os.environ["ITL_READINESS_KEY"], "work": str(work), "workInode": identity(work),
             "tmpInode": identity(tmp), "jarMembers": members, "leaseObservedAtNs": time.time_ns()}
    (tmp / "ready.partial").write_text(json.dumps(ready))
    (tmp / "ready.partial").replace(tmp / "reader-ready")
    deadline = time.monotonic() + 120
    while not (tmp / "reader-go").exists():
        if time.monotonic() >= deadline:
            raise TimeoutError("the operator did not release the ready reader")
        time.sleep(.05)
    start = time.time_ns()
    results = {side: check_side(contract["case"], task, side, contract, jars[side], jdk, checker, tmp / side)
               for side in ("parent", "fix")}
    doc = {**ready, "startedNs": start, "finishedNs": time.time_ns(), "offlineInterfaces": interfaces,
           "producerPathsUnavailable": True, "jdk": contract["jdkRelease"], "checkerSha256": digest(checker), "sides": results}
    dest = work / "observations" / repetition / (task + ".json")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(doc, indent=2) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
