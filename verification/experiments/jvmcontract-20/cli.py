"""VF-092. Rebuild the exact dependency-free deployment, then check the explicit output premise."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PROJECT = ROOT / "verification/projects/apache/commons-cli/443"
PINS = PROJECT / "340b50c30ef3774403518e4210c17bbf61572635-b263d66d990f30200ed9e647f7f227d9db784330"
REG = PINS / "runs/20261130-001320-pr-commons-cli-443-4-review-fa3238f9"
BUILD = ROOT / "verification/setups/pr-commons-cli-443-4dde07de0306/build.py"
sys.path.insert(0, str(ROOT / "lib/python"))
import jvmcontract_io as wire


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def prove(work, cp, env, entry, guard, post, sink=True):
    flags = ["--assume-system-out-sink"] if sink else []
    command = [env["JVMCONTRACT"], "prove", entry, "--classes", "caller", "--classpath", str(cp),
               "--engine", "native", "--gaps", "strict", "--assume", guard, "--assert", post,
               "--timeout", "60", "--unwind", "32", "--max-array-length", "96", *flags, "--json"]
    proc = subprocess.run(command, env=env, cwd=work, capture_output=True, timeout=105)
    response = json.loads(proc.stdout)
    if sink:
        scope, row = response["scope"], response["outcome"]
        if (response["schema"] != "jvmcontract-scoped-proof/v1" or response["wholeMethodProof"] is not False
                or scope["systemOutSink"] is not True or scope["stopAt"] or scope["abstractCall"]
                or "--assume-system-out-sink" not in scope["statement"]
                or scope["statement"] not in [a["text"] for a in row["stated"]["assumptions"]]):
            raise ValueError("missing scope or unexpected relaxation")
    else:
        row, = response
        scope = None
    facts = wire.facts(row)
    if (proc.returncode != int(row["verdict"] != "verified") or row["target"] != entry
            or row["assume"] != guard or row["assert"] != post or row["search"]["engine"] != "native"
            or row["search"]["gap_mode"] != "strict" or row["search"]["unwind"] != 32
            or row["search"]["max_array_length"] != 96 or facts["assumedGaps"] or facts["contractGaps"]):
        raise ValueError("different checker, statement or bounds")
    if facts["verdict"] == "verified" and not (facts["complete"] and facts["proof"]
                                               and facts["vacuity"] == "non-vacuous"):
        raise ValueError("incomplete positive proof")
    return dict(command=command[1:], scope=scope, facts=facts, verdict=row["verdict"],
                counterexample=row.get("counterexample"), problem=row.get("problem"),
                outcomeSha256=hashlib.sha256(proc.stdout).hexdigest())


def run(work, report):
    deploy = json.loads((PINS / "original-deployment.json").read_bytes())
    if deploy["readiness"] != os.environ["ITL_READINESS_KEY"]:
        raise ValueError("wrong CLI lock")
    op = json.loads((ROOT / "verification/readiness" / (deploy["readiness"] + ".json")).read_bytes())
    home = Path(deploy["jdk"]["path"]).expanduser()
    env = dict(os.environ, JAVA_HOME=str(home), PATH=str(home / "bin") + os.pathsep + os.environ["PATH"],
               PR_MIRROR=op["reads"][0], PR_JDK=str(home), GIT_NO_LAZY_FETCH="1",
               PR_BEFORE=deploy["revisions"]["parent"], PR_AFTER=deploy["revisions"]["fix"])
    subprocess.run([sys.executable, BUILD, work / "deploy", work], env=env, check=True)
    src = work / "Output.java"
    src.write_text("""public class Output {
    public static boolean write(int n) { System.out.print(n); return true; }
    public static boolean observed(int n) { write(n); return !System.out.checkError(); }
    public static void main(String[] args) {
        if (!observed(Integer.parseInt(args[0]))) throw new AssertionError();
    }
}""")
    subprocess.run([home / "bin/javac", "-parameters", "-cp", work / "parent/original.jar",
                    "-d", work / "caller", PINS / "public/caller/PublicCaller.java", src], env=env, check=True)

    def launch(cp, main, n):
        return subprocess.check_output([home / "bin/java", "-cp", "caller" + os.pathsep + str(cp),
                                        main, str(n)], cwd=work, env=env, text=True, timeout=15).strip()

    cp = work / "parent/original.jar"
    controls = report["outputControls"] = {}
    controls["observedBytes"] = launch(cp, "Output", 7)
    for key, method, sink in [("default", "write", False), ("explicit", "write", True),
                              ("observable", "observed", True)]:
        controls[key] = prove(work, cp, env, "Output#" + method + "(int)", "n == 7", "result", sink)
    if (controls["observedBytes"] != "7" or controls["default"]["verdict"] != "unverifiable"
            or "System.out" not in controls["default"]["problem"] or controls["explicit"]["verdict"] != "verified"
            or controls["observable"]["verdict"] != "unverifiable"
            or "checkError" not in controls["observable"]["problem"]):
        raise ValueError("output boundary control failed")

    report["jdkRelease"] = digest(home / "release")
    report["deployment"] = digest(PINS / "original-deployment.json")
    for side in ("parent", "fix"):
        cp = work / side / "original.jar"
        prior = json.loads((REG / ("native-" + side + ".json")).read_bytes())
        data = report["sides"][side] = dict(pin=deploy["revisions"][side], jar=digest(cp),
                                            caller=digest(work / "caller/PublicCaller.class"))
        if (data["jar"] != deploy["orderedClasspaths"]["pins"][side][0]["sha256"]
                or data["caller"] != prior["callerClassSha256"]["PublicCaller.class"]):
            raise ValueError("changed deployment")
        data["jvm"] = [launch(cp, "PublicCaller", n) for n in range(3, 9)]
        if data["jvm"] != [str(row["value"]).lower() for row in prior["jvmReadbacks"]]:
            raise ValueError("padding control changed")
        for role, guard, post in [("claim", "padding >= 3 && padding <= 8", "result"),
                                  ("positive", "padding == 5", "result"), ("negative", "padding == 5", "false")]:
            item = data[role] = prove(work, cp, env, "PublicCaller#aligned(int)", guard, post)
            if item["verdict"] == "violation":
                arg, = item["counterexample"]["inputs"]
                n = arg["value"]
                if arg["type"] != "int" or not 3 <= n <= 8 or (role != "claim" and n != 5):
                    raise ValueError("invalid padding witness")
                item["jvmReplay"] = launch(cp, "PublicCaller", n)
                if post == "result" and item["jvmReplay"] != "false":
                    raise ValueError("JVM disagrees with the witness")
            if item["verdict"] == "unverifiable":
                item["firstBlocker"] = item["problem"]
        data["qualified"] = [data[k]["verdict"] for k in ("claim", "positive", "negative")] == [
            "violation", "verified", "violation"]
        if not data["qualified"] and not any(data[k].get("firstBlocker") for k in ("claim", "positive", "negative")):
            raise ValueError("unexpected CLI proof or control verdict")


if __name__ == "__main__":
    receipt = dict(job=os.environ["VERIFY_JOB_ID"], libTree=os.environ["JVMCONTRACT_LIB_TREE"],
                   checker=digest(Path(os.environ["JVMCONTRACT"])), sides={})
    try:
        with tempfile.TemporaryDirectory() as tmp:
            run(Path(tmp), receipt)
    finally:
        (HERE / "commons-cli.json").write_text(json.dumps(receipt, indent=2) + "\n")
