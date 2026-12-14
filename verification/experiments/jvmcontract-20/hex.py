"""Example 109 on the registered ASCII domain, including an independently replayed mutation."""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
REG = HERE.parent / "proof-backlog-sweep/hex"
PRIOR = REG / "runs/20261213-192542-example-109-strict-ascii-check-from-comp-5df886e28cb4/receipt.json"
sys.path[:0] = [str(REG), str(HERE.parents[2] / "lib/python")]
import jvmcontract_io as wire
from step5 import HEX, READ_SOURCES, sha


def load(path):
    return json.loads(path.read_bytes())


def compile_pair(work, home, plan, prior, env):
    op = load(HERE.parents[2] / "verification/readiness" / (READ_SOURCES + ".json"))
    if (env["ITL_READINESS_KEY"] != READ_SOURCES or op["describes"]["revisions"] != plan["revisions"]
            or op["reads"][1]["sha256"] != plan["jdk"]["treeSha256"]
            or prior["jdkRelease"] != sha(home / "release") or prior["registration"] != sha(REG / "registration.json")):
        raise ValueError("wrong Example 109 source, registration or JDK")
    git = ["git", "-C", Path(op["reads"][0]).expanduser()]
    inputs = {}
    for side in ("parent", "fix", "mutant"):
        root = work / ("src-" + side)
        pin = plan["revisions"]["fix" if side == "mutant" else side]
        data = subprocess.check_output([*git, "archive", pin, "src/main/java"], env=env)
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            archive.extractall(root, filter="data")
        if side == "mutant":
            src = root / "src/main/java" / Path(HEX).with_suffix(".java")
            original = src.read_text()
            stmt = "digit = ch - '0';"
            if original.count(stmt) != 1:
                raise ValueError("missing unique decimal conversion")
            src.write_text(original.replace(stmt, "digit = ch == '0' ? 1 : ch - '0';"))
        classes = work / side
        subprocess.run([home / "bin/javac", "-proc:none", "-parameters", "-g", "-nowarn",
                        "-d", classes, *sorted(root.rglob("*.java"))], env=env, check=True)
        files = {str(p.relative_to(classes)): sha(p) for p in sorted(classes.rglob("*.class"))}
        digest = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
        inputs[side] = dict(pin=pin, hex=files[HEX], sha256=digest)
        if side != "mutant" and digest != prior["inputs"][side]["sha256"]:
            raise ValueError("compiled inventory differs on " + side)
    if inputs["mutant"]["hex"] == inputs["fix"]["hex"]:
        raise ValueError("mutation absent")
    return inputs


def replay(work, home, env, outcome):
    chars, index = outcome["counterexample"]["inputs"]
    if ([chars["type"], index["type"]] != ["char", "int"] or chars["value"] != 48
            or type(index["value"]) is not int or not -(2**31) <= index["value"] < 2**31):
        raise ValueError("witness does not exercise the mutation")
    java = work / "Replay.java"
    java.write_text("""package org.apache.commons.codec.binary;
public class Replay {
    public static void main(String[] a) throws Exception {
        System.out.println(Hex.toDigit((char)Integer.parseInt(a[0]), Integer.parseInt(a[1])));
    }
}
""")
    subprocess.run([home / "bin/javac", "-proc:none", "-cp", "fix", "-d", "probe", java],
                   cwd=work, env=env, check=True)
    values = {}
    for side in ("parent", "fix", "mutant"):
        values[side] = int(subprocess.check_output([
            home / "bin/java", "-cp", "probe" + os.pathsep + side, "org.apache.commons.codec.binary.Replay",
            str(chars["value"]), str(index["value"])], cwd=work, env=env))
    if values != dict(parent=0, fix=0, mutant=1):
        raise ValueError("the JVM did not confirm the exact witness")
    return dict(inputs=[chars, index], returns=values)


def main():
    plan, prior = load(REG / "registration.json"), load(PRIOR)
    home = Path(plan["jdk"]["path"]).expanduser()
    env = dict(os.environ, JAVA_HOME=str(home), PATH=str(home / "bin") + os.pathsep + os.environ["PATH"],
               GIT_NO_LAZY_FETCH="1")
    out = HERE / "hex"
    out.mkdir(exist_ok=True)
    report = dict(job=env["VERIFY_JOB_ID"], libTree=env["JVMCONTRACT_LIB_TREE"], prior=sha(PRIOR),
                  checker=sha(Path(env["JVMCONTRACT"])), checks={})
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        report["inputs"] = compile_pair(work, home, plan, prior, env)
        for label, engine, after in (("native", "native", "fix"), ("auto", "auto", "fix"),
                                     ("mutation", "native", "mutant")):
            command = plan["command"].copy()
            for flag, value in (("--engine", engine), ("--after", after), ("--work", label)):
                command[command.index(flag) + 1] = value
            result = subprocess.run([env["JVMCONTRACT"], *command], cwd=work, capture_output=True, env=env)
            row = json.loads(result.stdout)
            (out / (label + ".json")).write_bytes(result.stdout)
            facts, search = wire.facts(row), row.get("search") or {}
            record = report["checks"][label] = dict(command=command, facts=facts, engine=search.get("engine"))
            if (row["target"] != plan["target"] or search.get("gap_mode") != "strict"
                    or search.get("unwind") != 16 or search.get("max_array_length") != 8
                    or result.returncode != int(facts["verdict"] != "verified") or not facts["fresh"]
                    or facts["assumedGaps"] or facts["contractGaps"]):
                raise ValueError("statement or bound changed")
            if after == "fix":
                record["originalHarness"] = all(sha(work / label / name) == expected
                                                for name, expected in plan["archive"].items())
                if not record["originalHarness"]:
                    raise ValueError("harness or relocated class changed")
            if facts["verdict"] == "violation":
                record["jvm"] = replay(work, home, env, row)
            if not (search.get("engine") == "native" and (
                    (after == "fix" and facts["verdict"] == "verified" and facts["complete"]
                     and facts["proof"] and facts["vacuity"] == "non-vacuous") or
                    (after == "mutant" and "jvm" in record))):
                record["firstBlocker"] = row.get("problem") or "missing strict result or JVM control"
            (out / "receipt.json").write_text(json.dumps(report, indent=2) + "\n")
    if any("firstBlocker" in item for item in report["checks"].values()):
        raise ValueError("see hex/receipt.json for the first unsupported operation")


if __name__ == "__main__":
    main()
