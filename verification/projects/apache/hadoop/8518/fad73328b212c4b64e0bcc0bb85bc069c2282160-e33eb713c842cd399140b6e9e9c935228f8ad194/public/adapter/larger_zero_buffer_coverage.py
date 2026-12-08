"""Where the frozen library stops on the original `CoderUtil.getEmptyChunk(int)` (claim T4.7).

T4.7 asks for every sequentially consistent history of two already-running callers of `getEmptyChunk`, one asking
for 8,194 bytes and one for 4,097, from the class's 4,096-byte array: on the landed class each caller gets at least
what it asked for and the cache ends at 8,194; on the parent a history exists in which the cache shrinks and the
larger caller is handed the shorter array. The route of the frozen library that covers two workers with one call
each on a monitor-protected receiver is `examples/tools/targets/monitor_histories.py` (registration: *Monitor
histories*). This file gives that route the original class of one pin and keeps what it answers. It supplies
bindings only: the class and the entry. It adds no transition rule, no summary of a JDK class and no stand-in for
the helper.

Kept for a pin, in the route's own order:

1. `entryAdmission`: the route's admission of the entry (`monitor_histories.receiver_problem`), for each receiver
   model the route has. Its answer for the default model is the first stop.
2. `program`: the route's program built on the original method (`CounterProgram`), and then, with the route's
   admission conditions set aside, the route's own exploration (`explore`) of two workers from the initial state
   until its stepper refuses an instruction. This names the first instruction of the original method the frozen
   stepper does not admit. It is a diagnostic past the first stop, never a verdict.
3. `instructions`: every instruction of the entry by bytecode index, with what it does to the shared state (a read
   or store of the static array field, the array's length, the allocation, the class monitor) and what the frozen
   stepper answers when it is asked about that instruction alone. It says which of the operations the card calls
   open are on this pin, and where.
4. `memoryModelRoute`: what the frozen read-source route (`field_order.py`) answers for the same class, since the
   entry reads the static field outside the monitor.

Standard library and the frozen modules only. Loaded by path from the review job's adapter, or run by hand:

    python3 larger_zero_buffer_coverage.py JDK_HOME JAR OUT.json
"""
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[8]
for shared in ("examples/tools", "lib/python"):
    if str(ROOT / shared) not in sys.path:
        sys.path.insert(0, str(ROOT / shared))

import jvm_disassembly  # noqa: E402
from targets import field_order, monitor_histories, runtime_jar  # noqa: E402

OWNER = "org.apache.hadoop.io.erasurecode.rawcoder.CoderUtil"
ENTRY = ("getEmptyChunk", "(I)[B")
FIELD = "emptyChunk:[B"
FROZEN = ("examples/tools/targets/monitor_histories.py", "examples/tools/targets/monitor_cover.py", "examples/tools/targets/field_order.py",
          "examples/tools/targets/runtime_jar.py", "lib/python/proof_coverage.py", "lib/python/jvm_disassembly.py")
# What an instruction of the entry does, for a reader of the record. The frozen stepper is asked separately.
READING = {"getstatic": "reads the static array field", "putstatic": "stores the static array field", "arraylength": "takes an array's length",
           "newarray": "allocates an array", "ldc": "loads the class object the monitor belongs to", "monitorenter": "enters the class monitor",
           "monitorexit": "leaves the class monitor", "areturn": "returns an array reference", "athrow": "rethrows from the monitor's handler",
           "if_icmplt": "compares a length with the request", "if_icmpge": "compares a length with the request"}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def refusal(call):
    """What a frozen function answers: admitted, or the reason it gave for refusing."""
    try:
        call()
        return {"admitted": True}
    except ValueError as error:
        return {"admitted": False, "reason": str(error)}


def unconstructed(code):
    """The route's program on the original entry with its construction conditions set aside (a diagnostic)."""
    program = object.__new__(monitor_histories.CounterProgram)
    method = code[ENTRY]
    program.methods, program.method = code, method
    program.code = {i.pc: i for i in method["code"]}
    program.follow = {i.pc: j.pc for i, j in zip(method["code"], method["code"][1:])}
    program.receiver, program.field = "the route's receiver", None
    program.synchronized = "synchronized " in method["header"]
    return program


def explored(program):
    """The route's own exploration of two workers on the original entry, its admission conditions set aside."""
    try:
        result = monitor_histories.explore(program, "overlap")
    except ValueError as error:
        reason = str(error)
        at = re.match(r"worker-(\d) at PC (-?\d+): (.*)", reason)
        stop = {"admitted": False, "reason": reason}
        if at and int(at[2]) in program.code:
            ins = program.code[int(at[2])]
            stop.update(worker=int(at[1]), bytecodeIndex=ins.pc, instruction=ins.op, operand=ins.member or ins.arg, stepperReason=at[3])
        return stop
    return {"admitted": True, "visited": result["visited"], "transitions": result["transitions"]}


def asked_alone(program, ins):
    """What the frozen stepper answers for one instruction, a worker standing there with every local and four
    operands bound to a value that is neither the receiver nor a number the instruction could need."""
    worker = monitor_histories.Worker(ins.pc, locals=("a bound value",) * 9, stack=("a bound value",) * 4)
    state = monitor_histories.State(4, (worker, monitor_histories.Worker(-3)), ((-1, 0),), (0,), ())
    try:
        program.step(state, 0)
        return {"admitted": True}
    except ValueError as error:
        return {"admitted": False, "reason": str(error)}


def entry_reading(code, program):
    """Each instruction of the entry: index, what it does to the shared state, and the stepper's answer for it alone."""
    method = code[ENTRY]
    rows = []
    for ins in method["code"]:
        row = {"bytecodeIndex": ins.pc, "instruction": ins.op, "stepper": asked_alone(program, ins)}
        if ins.member or ins.arg:
            row["operand"] = ins.member or ins.arg
        if ins.op in READING and (ins.op not in ("getstatic", "putstatic") or FIELD in (ins.member or "")):
            row["reading"] = READING[ins.op]
        rows.append(row)
    refused = [r for r in rows if not r["stepper"]["admitted"]]
    return {"instructions": rows, "count": len(rows), "admittedAlone": len(rows) - len(refused),
            "refusedAlone": [{"bytecodeIndex": r["bytecodeIndex"], "instruction": r["instruction"], "reason": r["stepper"]["reason"]} for r in refused],
            "exceptionTable": method["handlers"], "synchronizedMethod": "synchronized " in method["header"],
            "staticFieldReads": [r["bytecodeIndex"] for r in rows if r["instruction"] == "getstatic"],
            "staticFieldStores": [r["bytecodeIndex"] for r in rows if r["instruction"] == "putstatic"],
            "monitorEnters": [r["bytecodeIndex"] for r in rows if r["instruction"] == "monitorenter"],
            "monitorExits": [r["bytecodeIndex"] for r in rows if r["instruction"] == "monitorexit"],
            "arrayLengths": [r["bytecodeIndex"] for r in rows if r["instruction"] == "arraylength"],
            "allocations": [r["bytecodeIndex"] for r in rows if r["instruction"] == "newarray"],
            "returns": [r["bytecodeIndex"] for r in rows if r["instruction"] == "areturn"]}


def attempt(jar, jdk, listing=None):
    """What the frozen route answers for the helper class in `jar`. `listing`: where to keep the disassembly."""
    data = runtime_jar.read_class(jar, OWNER.replace(".", "/"))
    if data is None:
        raise ValueError(f"{jar} holds no {OWNER}")
    record = {"schema": "larger-zero-buffer-coverage/v1", "claim": "T4.7", "entry": f"{OWNER}#{ENTRY[0]}{ENTRY[1]}",
              "route": "examples/tools/targets/monitor_histories.py", "jarSha256": sha256(Path(jar).read_bytes()), "classSha256": sha256(data),
              "frozenFiles": {name: sha256((ROOT / name).read_bytes()) for name in FROZEN},
              "class": {"superClass": runtime_jar.super_class(data), "interfaces": list(runtime_jar.interfaces(data)),
                        "final": bool(runtime_jar.class_flags(data) & 0x10), "staticInitializer": ("<clinit>", "()V") in runtime_jar.methods(data)}}
    record["entryAdmission"] = {model: (lambda reason: {"admitted": reason is None, "reason": reason})(
        monitor_histories.receiver_problem(data, *ENTRY, model)) for model in ("counter", "synchronized-map")}
    with tempfile.TemporaryDirectory(prefix="larger-zero-buffer-") as directory:
        file = Path(directory) / "CoderUtil.class"
        file.write_bytes(data)
        code, text = jvm_disassembly.methods(Path(jdk) / "bin/javap", file, jvm_options=("-XX:-UsePerfData",))
    if listing is not None:
        Path(listing).write_text(text)
        record["disassembly"] = {"file": Path(listing).name, "sha256": sha256(text.encode()), "lines": len(text.splitlines())}
    program = unconstructed(code)
    record["program"] = {"construction": refusal(lambda: monitor_histories.CounterProgram(code, ENTRY)),
                         "explorationPastAdmission": explored(program)}
    record["entryReading"] = entry_reading(code, program)
    record["memoryModelRoute"] = {"route": "examples/tools/targets/field_order.py",
                                  **refusal(lambda: field_order.actors_from_class(data, OWNER.replace(".", "/"), ("".join(ENTRY), "".join(ENTRY))))}
    first = record["entryAdmission"]["counter"]
    record["firstStop"] = None if first["admitted"] else {
        "class": "operation", "at": "entry admission, before any instruction", "owner": OWNER, "method": "".join(ENTRY), "reason": first["reason"]}
    return record


if __name__ == "__main__":
    jdk_home, archive, out = sys.argv[1:]
    Path(out).write_text(json.dumps(attempt(archive, jdk_home, Path(out).with_suffix(".javap.txt")), indent=1) + "\n")
