"""Inspect registered class files without initializing the project or executing native code.

    python3 verification/experiments/pr-intake-routing/inspect_bytecode.py ASSESSMENT-FOLDER    (a job's step: VERIFY_JOB_ID is set)

Reads the question registered in ASSESSMENT-FOLDER/bytecode-question.json: `id`, `url`, `assessment`, `revisions`,
`routingSha256`, `originalLock`, `jdkReleaseSha256`, `setupTask`, `readiness`, `artifacts` (a side: `path` and
`sha256` of the first provider), `classes`, `entry`, `descriptor`, `control` (`class`, `entry`, `descriptor`) and
`method`, one of:
- `bounded class-file inspection` (with `lengthMin`, `lengthMax`): whether, on the merged revision, every path of the
  named method reaches its word read only with eight bytes left, for each array length and position in the bound,
  with the unchanged delegation as the control on both revisions;
- `monitor eligibility`: whether the registered callback's first operation is one the monitor models admit, with a
  class whose entry and receiver they accept as the positive control.

It checks the registration against the original setup's lock, receipt and artifacts first, and refuses a question
that belongs to another assessment. What it finds, instruction rows included, goes to
ASSESSMENT-FOLDER/inspections/JOB/result.json (`project-bytecode-observation/v1`); it prints one line: that file,
its SHA-256 and the status. Nothing of a class is printed."""
import argparse
from collections import Counter
from dataclasses import asdict
import os
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / name) for name in ("llm-dlc/tools", "examples/tools", "lib/python")]
import jvm_disassembly
from project_evidence import digest, load, original_jars, within, write
from targets import monitor_histories, runtime_jar


def original_inputs(directory, spec):
    original = directory.parents[1]
    pair = load(directory / "comparison.json")
    handoff = load(original / "handoff.json")
    if (spec["url"] != pair["url"] or spec["revisions"] != handoff["revisions"]
            or spec["assessment"] != pair["assessment"] or spec["routingSha256"] != pair["routingSha256"]):
        raise ValueError("the bytecode question belongs to a different assessment")
    lock = within(ROOT, spec["originalLock"])
    if digest(lock.read_bytes()) != handoff["lockSha256"]:
        raise ValueError("the archived input lock differs from the original setup")
    jdk = Path(handoff["jdk"]["path"]).expanduser()
    if digest((jdk / "release").read_bytes()) != spec["jdkReleaseSha256"]:
        raise ValueError("the disassembler JDK differs from the registered release")
    task = next(t for t in handoff["tasks"] if t["task"] == spec["setupTask"])
    readiness = load(within(ROOT, task["receipt"]))
    if (readiness["key"] != spec["readiness"] or task["receiptKey"] != spec["readiness"]
            or readiness["state"] != "ready" or task["jobStatus"] != "passed"):
        raise ValueError("the original artifact task lacks its registered readiness receipt")
    jars = original_jars(handoff, task)
    inputs = load(original / "public/inputs.json")
    deployment = load(original / "public/runtime.json")
    paths = {}
    for side, artifact in spec["artifacts"].items():
        first = deployment["deployments"]["pins"]["classpath"][side][0]
        entry = next(f for f in inputs["files"][side] if f["path"] == first)
        jar = Path(entry["source"]).expanduser()
        if (first != artifact["path"] or entry["kind"] != "original"
                or artifact["sha256"] != deployment["sha256"][first]
                or not any(j["name"] == jar.name and j["sha256"] == artifact["sha256"] for j in jars[side])
                or digest(jar.read_bytes()) != artifact["sha256"]):
            raise ValueError(f"{side}: first provider differs from the original artifact receipt")
        paths[side] = jar
    release = next(j for j in load(lock)["entries"] if j["id"] == handoff["jdk"]["id"])
    feature = int(release["release"]["JAVA_VERSION"].split(".")[0])
    return paths, jdk, feature


def class_bytes(jar, owner, feature):
    data = runtime_jar.effective_class(jar, owner, feature)
    if not data or runtime_jar.this_class(data) != owner:
        raise ValueError("missing original class " + owner)
    return data


def inspect_method(jar, jdk, feature, owner, question, work):
    data = class_bytes(jar, owner, feature)
    path = work / (owner.split("/")[-1] + ".class")
    path.write_bytes(data)
    methods, _ = jvm_disassembly.methods(jdk / "bin/javap", path)
    method = methods[(question["entry"], question["descriptor"])]
    if method["handlers"]:
        raise ValueError("an exception handler requires a different control-flow check")
    return digest(data), method["code"]


def guard_choices(code, low, high):
    """Interpret the original signed comparisons up to one of the two identified basic blocks."""
    errors = [i for i, ins in enumerate(code) if ins.op == "new" and
              ins.member == "class java/lang/IndexOutOfBoundsException"]
    boundaries = [i for i, ins in enumerate(code) if ins.op == "invokevirtual" and
                  jvm_disassembly.member_call(ins) == ("sun/misc/Unsafe", "getLong", "(Ljava/lang/Object;J)J")]
    if len(errors) != 1 or len(boundaries) != 1:
        raise ValueError("identify one range-error block and one native-read site on the original method")
    error, boundary = errors[0], boundaries[0]
    error_block = code[error:error + 8]
    if ([ins.op for ins in error_block] != ["new", "dup", "iload_2", "aload_1", "arraylength",
                                           "invokestatic", "invokespecial", "athrow"]
            or not error_block[6].member.startswith('Method java/lang/IndexOutOfBoundsException."<init>":')
            or jvm_disassembly.member_call(error_block[5])[2] != "(II)Ljava/lang/String;"):
        raise ValueError("the short-tail branch does not have the registered range-error shape")
    read = error + len(error_block)
    if [i.op for i in code[read:boundary + 1]] != [
            "invokestatic", "aload_1", "iload_2", "i2l", "invokestatic", "i2l", "ladd", "invokevirtual"]:
        raise ValueError("the full-word branch does not have a straight-line path to the native read site")
    terminals = {code[error].pc: "range-error", code[read].pc: "word-read"}
    indices = {ins.pc: i for i, ins in enumerate(code)}
    def branch(length, start):
        stack = []
        index = 0
        for _ in range(len(code)):
            ins = code[index]
            if ins.pc in terminals:
                return terminals[ins.pc]
            if ins.op == "iload_2":
                stack.append(start)
            elif ins.op == "aload_1":
                stack.append("array")
            elif ins.op == "arraylength" and stack.pop() == "array":
                stack.append(length)
            elif ins.op == "bipush":
                stack.append(int(ins.arg))
            elif ins.op == "isub":
                right = stack.pop()
                stack.append(stack.pop() - right)
            elif ins.op == "iflt":
                if stack.pop() < 0:
                    index = indices[int(ins.arg)]
                    continue
            elif ins.op == "if_icmple":
                right = stack.pop()
                if stack.pop() <= right:
                    index = indices[int(ins.arg)]
                    continue
            else:
                raise ValueError(f"unrepresented guard instruction at bytecode offset {ins.pc}: {ins.op}")
            index += 1
        raise ValueError("guard execution did not terminate within the method")
    counts = Counter()
    for length in range(low, high + 1):
        for start in range(length + 1):
            actual = branch(length, start)
            expected = "word-read" if length - start >= 8 else "range-error"
            if actual != expected:
                raise ValueError(f"branch disagrees with the byte-count oracle at length {length}, position {start}")
            counts[actual] += 1
    return {"cases": dict(counts), "rangeErrorBlock": code[error].pc, "wordReadBlock": code[read].pc,
            "nativeCallSite": code[boundary].pc}


def guard(spec, jars, jdk, feature, work):
    control = {}
    for side, jar in jars.items():
        sha, code = inspect_method(jar, jdk, feature, spec["control"]["class"], spec, work)
        if ([i.op for i in code] != ["getstatic", "aload_1", "iload_2", "invokevirtual", "lreturn"]
                or jvm_disassembly.member_call(code[3]) != ("java/lang/invoke/VarHandle", "get", "([BI)J")):
            raise ValueError(f"{side}: the independent VarHandle delegation control differs")
        control[side] = {"classSha256": sha, "call": code[3].member}
    methods = []
    for owner in spec["classes"]:
        sha, code = inspect_method(jars["fix"], jdk, feature, owner, spec, work)
        methods.append({"owner": owner, "classSha256": sha, "instructions": [asdict(i) for i in code],
                        **guard_choices(code, spec["lengthMin"], spec["lengthMax"])})
    return {"status": "established", "control": control, "methods": methods}


def monitor(spec, jars, feature):
    inspections = {}
    for side, jar in jars.items():
        owner, = spec["classes"]
        data = class_bytes(jar, owner, feature)
        if (spec["entry"], spec["descriptor"]) not in runtime_jar.methods(data):
            raise ValueError(f"{side}: the registered original callback is missing")
        stops = {model: monitor_histories.receiver_problem(data, spec["entry"], spec["descriptor"], model)
                 for model in ("counter", "synchronized-map")}
        c = spec["control"]
        control = class_bytes(jar, c["class"], feature)
        control_stop = monitor_histories.receiver_problem(control, c["entry"], c["descriptor"], "counter")
        if control_stop or not all(stops.values()):
            raise ValueError(f"{side}: callback eligibility or its positive control differs from the registration")
        inspections[side] = {"classSha256": digest(data), "interfaceNames": runtime_jar.interfaces(data),
                             "firstOperation": stops, "controlClassSha256": digest(control),
                             "control": "entry and receiver accepted", "schedulesExplored": 0}
    return {"status": "unsupported", "sides": inspections}


def main(directory):
    registration = directory / "bytecode-question.json"
    spec = load(registration)
    jars, jdk, feature = original_inputs(directory, spec)
    with tempfile.TemporaryDirectory() as tmp:
        if spec["method"] == "bounded class-file inspection":
            outcome = guard(spec, jars, jdk, feature, Path(tmp))
        elif spec["method"] == "monitor eligibility":
            outcome = monitor(spec, jars, feature)
        else:
            raise ValueError("unrecognized registered method")
    job = os.environ["VERIFY_JOB_ID"]
    result = directory / "inspections" / job / "result.json"
    write(result,
          {"schema": "project-bytecode-observation/v1", "id": spec["id"], "job": job,
           "url": spec["url"], "assessment": spec["assessment"], "registrationSha256": digest(registration.read_bytes()),
           "revisions": spec["revisions"], "artifacts": spec["artifacts"], "readiness": spec["readiness"], **outcome})
    print(summary(result, outcome))


def summary(result, outcome):
    """One line in place of what was found: the file, its digest, the status and how much it holds."""
    held = (f"{len(outcome['methods'])} method(s), {sum(len(m['instructions']) for m in outcome['methods'])} instruction row(s)"
            if "methods" in outcome else f"{len(outcome.get('sides') or {})} side(s)")
    return f"{result.relative_to(ROOT) if result.is_relative_to(ROOT) else result} sha256 {digest(result.read_bytes())}: {outcome['status']}, {held}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assessment", help="repository-relative folder containing the registered bytecode question")
    main(within(ROOT, parser.parse_args().assessment))
