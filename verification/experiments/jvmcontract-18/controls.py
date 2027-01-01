"""Carry one prepared comparison or independent proof-method control in an offline job."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "lib/python"))
import jvmcontract_lrat as lrat
import jvm_protocol


def guard(work, slot):
    # Only the fixed release is timed. The immutable execution supplies all arguments.
    import measure
    pin = json.loads((HERE / "guard.json").read_bytes())
    record = ROOT / pin["receipt"]
    measure.check(record, pin["receiptSha256"])
    deployment = pin[slot]
    checker = Path(deployment["path"]).expanduser()
    measure.check(checker, deployment["sha256"])
    row = measure.read(record)["records"][-1]
    identity = row["identities"]
    jdk = Path(identity["jdkHome"])
    if measure.runtime_jdk.identity(jdk)["release"] != identity["jdkRelease"]:
        raise ValueError("different JDK release")
    (revision, jars), = identity["classpath"].items()
    if revision != "fixed-release":
        raise ValueError("unexpected deployment")
    import shutil
    for jar in jars:
        source = measure.runtime_maven.Cache().path(jar["sha256"])
        measure.check(source, jar["sha256"])
        dest = work / "prepare" / revision / jar["path"]
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(source, dest)
    sample = measure.launch([str(checker), *row["argv"][1:]], work, jdk, "measure")
    return dict(checker=deployment["sha256"],tree=deployment["tree"],receiptSha256=pin["receiptSha256"],
                measurements=[{k:v for k,v in sample.items() if k not in ("assumptions","target")}])


def controls(work):
    checker = os.environ["JVMCONTRACT"]
    jdk = Path.home() / ".sdkman/candidates/java/21.0.13.0+9-tem"
    tools = Path.home() / ".cache/in-the-loop/trusted-kernel/src"
    os.environ.update(JAVA_HOME=str(jdk), KERNEL_CADICAL=str(tools/"cadical-1.9.5/build/cadical"),
                      KERNEL_CAKE=str(tools/"cake_lpr-033aad53/cake_lpr"))
    evidence = work / "evidence"
    evidence.mkdir()
    stream = work / "original.icnf"
    stream.write_bytes(b"p inccnf\n1 2 0\na -1 0\nc answer sat\nc model 1 01\n2 0\na -2 0\nc answer unsat\nc end: 2 clauses, 2 calls; Verified\n")
    request = {"schema":"native-sat-request/v1", "run":"original-units"}
    boundary = {"schema":"native-sat-boundary/v1", "requestSha256":lrat.identity(request),
                "ordinary":{"status":"established", "execution":request["run"]},
                "passes":[dict(id="1-proof",calls="SFU",ending="verified",clauses=2,transcriptSha256=lrat.digest(stream.read_bytes()))]}
    lrat.save(evidence/"request.json", request)
    checked = lrat.complete(evidence,request,boundary,[stream],checker=checker)
    old = lrat.verify(request,boundary,evidence / "evidence.zip")
    (evidence / "evidence.zip").rename(evidence / "native.zip")
    lrat.issue(request,boundary,[stream],evidence / "evidence.zip")
    other = lrat._native(checker,"verify-lrat",evidence)
    if old != other or old["passes"] != checked["passes"] or old["answers"] != {"sat":1,"unsat":1,"constant-false":1}:
        raise ValueError("independent LRAT readers disagree")
    # Capture two real native passes without parsing any human summary.
    classes = work / "classes"
    classes.mkdir()
    (classes / "Arithmetic.java").write_text("public class Arithmetic { public static int identity(int n) { return n; } }")
    subprocess.run([jdk / "bin/javac","-parameters","Arithmetic.java"],cwd=classes,check=True)
    native = work / "native"
    traces = work / "traces"
    traces.mkdir()
    done = subprocess.run([checker,"prove","Arithmetic#identity","--classes",classes,"--engine","native","--gaps","strict",
                          "--assert","result == n","--work",native,"--json"], cwd=work,
                          env=dict(os.environ,JVMCONTRACT_TRANSCRIPTS=str(traces),JVMCONTRACT_LRAT_MODELS="1"),
                          capture_output=True, check=True)
    row, = json.loads(done.stdout)
    runs = row["search"]["runs"]
    if row["verdict"] != "verified" or not runs or not all(run.get("nativePass") for run in runs):
        raise ValueError("no native pass metadata")
    captured, streams = lrat.capture(request,boundary["ordinary"],native,traces,runs)
    result = dict(lrat=old,structured=len(captured["passes"]))
    model = work / "protocol"
    model.mkdir()
    (model / "Steps.tla").write_text("---- MODULE Steps ----\nEXTENDS Naturals\nVARIABLE x\nInit == x = 0\nNext == x < 2 /\\ x' = x+1\nSpec == Init /\\ [][Next]_x\nSmall == x <= 2\n====\n")
    (model / "Steps.cfg").write_text("SPECIFICATION Spec\nCHECK_DEADLOCK FALSE\nINVARIANTS Small\n")
    args = ["-workers","1","-fp","0","-metadir","metadata","-dump","reachable.txt","-config","Steps.cfg","Steps.tla"]
    code, output, dump = jvm_protocol.run(checker, model, jdk, Path.home()/"tools/tla2tools.jar", args)
    if code or "3 distinct states found" not in output or not all(f"x = {n}" in dump for n in range(3)):
        raise ValueError("the TLC dump does not account for all three states")
    result.update(states=3,dumpSha256=hashlib.sha256(dump.encode()).hexdigest())
    return result


def induction(case):
    example, contract = case.split("-",1)
    os.environ["JAVA_HOME"] = str(Path.home()/".sdkman/candidates/java/25.0.5.0+8-tem")
    os.environ["JVMCONTRACT_Z3"] = str(Path.home()/"tools/z3/z3-5.3.3-x64-glibc-2.39/bin/z3")
    sys.path.insert(0,str(ROOT/"examples/tools"))
    import example_build as build
    from targets import array_induction_native, sidecar
    folder, = build.EXAMPLES.glob(example + "-*")
    target = sidecar.load(folder,build.load_example(folder))
    spec, = [s for s in target["arrayContracts"] if s["id"]==contract]
    evidence = {}
    repeated = array_induction_native.run(folder,target,spec,60,compare=True,measurement=evidence)
    if not repeated:
        raise ValueError("no historical induction record matched the native result")
    return dict(repeated=True,**evidence)


def main(case):
    out = HERE / "controls" / (case+".json")
    out.parent.mkdir(exist_ok=True)
    result = dict(case=case,job=os.environ["VERIFY_JOB_ID"],schema="jvmcontract-controls/v1")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            result.update(controls(work) if case=="certificate" else guard(work,case)
                          if case in ("before","after") else induction(case))
    except Exception as error:
        result["firstBlocker"] = str(error)[:350]
        raise
    finally:
        out.write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    main(sys.argv[1])
