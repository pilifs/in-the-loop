"""Measure one registered original caller on both deployments in an offline job."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / p) for p in ("jobs", "examples/tools", "lib/python")]
import archives
import jvmcontract_io as wire
from targets import public_comparison, runtime


def read(path):
    return json.loads(path.read_bytes())


def original(entries):
    paths = []
    for item in entries:
        path = Path(item["path"]).expanduser()
        if runtime.sha256(path) != item["sha256"]:
            raise ValueError(f"different deployment: {path.name}")
        if item["level"] == "entries" and archives.entries(path) != item["entries"]:
            raise ValueError(f"different archive members: {path.name}")
        paths.append(str(path))
    return os.pathsep.join(paths)


def prepare(source, classes, home, cp, frozen):
    classes.mkdir()
    if source.is_file():
        files = [source]
        flags = ["-proc:none", "-g", "-parameters", "--release", "17"]
    else:
        files = sorted(source.rglob("*.java"))
        flags = ["-parameters"]
    subprocess.run([home / "bin/javac", *flags, "-cp", cp, "-d", classes, *files], check=True, timeout=60)
    if public_comparison.class_digests(classes) != frozen:
        raise ValueError("different caller bytecode")


def jvm_read(spec, home, classes, cp, args):
    command = [home / "bin/java", "-cp", str(classes) + os.pathsep + cp, spec["main"]]
    if spec["main"] == "M05":
        command[1:1] = ["-ea", "-Dfile.encoding=UTF-8"]
    else:
        command.extend(args)
    output = subprocess.run(command, check=True, text=True, capture_output=True, timeout=20).stdout.strip()
    if spec["main"] == "M05":
        found = re.findall(r"^mode=(\d+) bulkMatchesRepeatedPut=(true|false)$", output, re.M)
        if [k for k, _ in found] != ["0", "1", "2", "3"]:
            raise ValueError("incomplete matched caller readback")
        output = dict(found)[args[0]]
    if output not in ("true", "false"):
        raise ValueError("missing original boolean readback")
    return output == "true"


def measure(spec, classes, home, cp, work, assumption, assertion):
    exe = os.environ["JVMCONTRACT"]
    args = [exe, "prove", spec["entry"], "--classes", str(classes), "--classpath", cp,
            "--engine", "native", "--gaps", "strict", "--assume", assumption, "--assert", assertion,
            "--timeout", str(spec["timeout"]), "--unwind", str(spec["unwind"]),
            "--max-array-length", str(spec["array"]), "--json"]
    env = runtime._verifier_env({"home": str(home)})
    work.mkdir()
    usage = {}
    out, err = work / "proof.json", work / "stderr"
    status, rc, seconds = runtime._run_one(args, work, out, err, spec["timeout"] + 40, env, usage)
    result = dict(assume=assumption, assertion=assertion, wall=seconds, exit=rc, status=status,
                  outputSha256=runtime.sha256(out), **usage)
    decoded, end = wire.read(out.read_text(), "prove", rc, rows=1)
    if not end.ok:
        return dict(result, verdict="open", firstBlocker=end.reason or err.read_text()[-300:])
    row, = decoded.outcomes
    facts = wire.facts(row)
    result.update(verdict=facts["verdict"], complete=facts["complete"], vacuity=facts["vacuity"],
                  phases=wire.at(row, "search", "phases"), assumptions=wire.at(row, "stated", "assumptions"),
                  proof=row.get("proof"), runs=wire.at(row, "search", "runs"))
    if (row.get("target") != spec["entry"] or row.get("assume") != assumption or row.get("assert") != assertion
            or wire.at(row, "stated", "gap_mode") != "strict" or wire.at(row, "stated", "checker", "engine") != "native"
            or wire.at(row, "stated", "bounds", "unwind") != spec["unwind"]
            or wire.at(row, "search", "max_array_length") != spec["array"]):
        return dict(result, firstBlocker=row.get("problem") or "statement, engine or bound mismatch")
    if result["verdict"] == "violation":
        inputs = wire.at(row, "counterexample", "inputs") or []
        if not inputs or not all(v.get("type") == "int" and type(v.get("value")) is int for v in inputs):
            return dict(result, firstBlocker="counterexample is missing exact integer arguments")
        args = [str(v["value"]) for v in inputs]
        value = jvm_read(spec, home, classes, cp, args)
        reproduced = {"result": not value, "!result": value, "false": True}[assertion]
        result["jvmReplay"] = dict(args=args, result=value, reproduced=reproduced)
        if not reproduced:
            result["firstBlocker"] = "original JVM disagreed with the checker"
    elif (result["verdict"] != "verified" or not facts["proof"] or not facts["complete"]
          or facts["vacuity"] != "non-vacuous" or facts["assumedGaps"] or facts["contractGaps"]):
        result["firstBlocker"] = row.get("problem") or "no complete non-vacuous strict proof"
    return result


def run(case, spec, work, result):
    home = Path(spec["jdk"]).expanduser()
    if runtime.sha256(home / "release") != spec["jdkReleaseSha256"]:
        raise ValueError("different JDK release")
    sides = spec["sides"]
    classpaths = {side: original(value["jars"]) for side, value in sides.items()}
    classes = work / "caller"
    prepare(ROOT / spec["source"], classes, home, classpaths["fix" if case == "collections-731" else "parent"], spec["caller"])
    params = list(dict.fromkeys(re.findall(r"\b[a-zA-Z_]\w*\b", spec["assume"])))
    for side, cp in classpaths.items():
        readback = [jvm_read(spec, home, classes, cp, args) for args in spec["inputs"]]
        if readback != sides[side]["expected"]:
            raise ValueError(f"JVM control changed on {side}")
        obs = result["sides"][side] = {"jvm": readback}
        point = " && ".join(f"{name} == {arg}" for name, arg in zip(params, spec["inputs"][0], strict=True))
        calls = [("claim", spec["assume"], "result"), ("positive", point, "result" if readback[0] else "!result"),
                 ("negative", point, "false")]
        for role, guard, post in calls:
            if role == "positive" and (guard, post) == (spec["assume"], "result"):
                obs[role] = dict(obs["claim"], sameExecutionAs="claim")
            else:
                obs[role] = measure(spec, classes, home, cp, work / (side + role), guard, post)
        obs["controlsPassed"] = (obs["positive"]["verdict"] == "verified"
                                 and obs["negative"]["verdict"] == "violation"
                                 and all("firstBlocker" not in obs[k] for k in ("positive", "negative")))
        obs["qualified"] = obs["controlsPassed"] and "firstBlocker" not in obs["claim"]


def main(case):
    roster = HERE / "deployments.json"
    spec = read(roster)[case]
    result = {"schema": "jvmcontract-pr-measure/v1", "case": case, "job": os.environ["VERIFY_JOB_ID"],
              "libTree": os.environ["JVMCONTRACT_LIB_TREE"], "checker": runtime.sha256(os.environ["JVMCONTRACT"]),
              "deploymentSha256": runtime.sha256(roster), "sides": {}}
    out = HERE / "gates" / (case + ".json")
    out.parent.mkdir(exist_ok=True)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            run(case, spec, Path(tmp), result)
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        result["firstBlocker"] = str(error)[:500]
        raise
    finally:
        out.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
