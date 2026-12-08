"""Where the frozen monitor route stops on the original `GenericObjectPool.addObject()` (claim T1.12).

T1.12 asks for every sequentially consistent schedule of two already-running callers of `addObject()` on one empty
pool with one idle place: one idle object on the landed class for every schedule, and a two-object schedule on the
parent. The route of the frozen library that covers two workers with one call each on a monitor-protected receiver
is `examples/tools/targets/monitor_histories.py` (registration: *Monitor histories*). This file gives that route the
original class of one pin and keeps what it answers. It supplies bindings only: the class, the entry and the
receiver's name. It adds no transition rule, no summary of a JDK class and no stand-in for the pool.

Three things are kept for a pin, in the route's own order:

1. `entry`: the route's admission of the entry (`monitor_histories.receiver_problem`), for each receiver model the
   route has. Its answer for the default model is the first stop.
2. `program`: the route's program for a counter receiver built on the original methods (`CounterProgram`), and
   then, with the route's admission conditions set aside, the route's own exploration (`explore`) of two workers
   from the initial state until its stepper refuses an instruction. This names the first instruction of the
   original method the frozen stepper does not admit. It is a diagnostic past the first stop, never a verdict.
3. `path`: a reading of the disassembly of the three methods an add runs through (`addObject`, `create`,
   `addIdleObject`): each monitor instruction with the field it locks, each call that leaves the class, each
   exception table and backward branch, by bytecode index. It says where the operations the brief calls open
   (re-entry of `makeObjectCountLock`, the atomic counter, the idle deque) are on this pin.

Standard library and the frozen modules only. Loaded by path from the review job's adapter, or run by hand:

    python3 one_idle_place_coverage.py JDK_HOME JAR OUT.json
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
from targets import monitor_histories, runtime_jar  # noqa: E402

OWNER = "org.apache.commons.pool2.impl.GenericObjectPool"
ENTRY = ("addObject", "()V")
PATH = (("addObject", "()V"), ("create", "(Ljava/time/Duration;)Lorg/apache/commons/pool2/PooledObject;"),
        ("addIdleObject", "(Lorg/apache/commons/pool2/PooledObject;)V"))
FROZEN = ("examples/tools/targets/monitor_histories.py", "examples/tools/targets/monitor_cover.py",
          "examples/tools/targets/runtime_jar.py", "lib/python/proof_coverage.py", "lib/python/jvm_disassembly.py")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def refusal(call):
    """What a frozen function answers: its value, or the reason it gave for refusing."""
    try:
        return {"admitted": True, "value": call()}
    except ValueError as error:
        return {"admitted": False, "reason": str(error)}


def explored(code):
    """The route's own exploration of two workers on the original entry, its admission conditions set aside."""
    program = object.__new__(monitor_histories.CounterProgram)
    method = code[ENTRY]
    program.methods, program.method = code, method
    program.code = {i.pc: i for i in method["code"]}
    program.follow = {i.pc: j.pc for i, j in zip(method["code"], method["code"][1:])}
    program.receiver, program.field = "pool", None
    program.synchronized = "synchronized " in method["header"]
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


def path_reading(code):
    """Monitor instructions, calls that leave the class, handlers and loops of the methods an add runs through."""
    rows = {}
    for key in PATH:
        method = code.get(key)
        if method is None:
            rows["".join(key)] = {"declared": False}
            continue
        monitors, calls, loops, previous = [], [], [], None
        for ins in method["code"]:
            if ins.op in ("monitorenter", "monitorexit"):
                # javac loads the lock, duplicates it and stores the copy before entering: the load is the field read
                # (or local) that names the object.
                monitors.append({"bytecodeIndex": ins.pc, "instruction": ins.op})
            elif ins.op == "getfield" and "makeObjectCountLock" in ins.member:
                monitors.append({"bytecodeIndex": ins.pc, "instruction": "getfield", "field": ins.member})
            elif ins.op.startswith("invoke"):
                found = re.match(r"(?:Interface)?Method (?:(.+)\.)?\"?([\w$<>]+)\"?:(\(.*)", ins.member)
                if found and found[1]:
                    calls.append({"bytecodeIndex": ins.pc, "instruction": ins.op, "owner": found[1], "name": found[2], "descriptor": found[3]})
            elif ins.op == "goto" and ins.arg.isdigit() and int(ins.arg) <= ins.pc:
                loops.append({"bytecodeIndex": ins.pc, "to": int(ins.arg)})
            previous = ins
        rows["".join(key)] = {"declared": True, "synchronizedMethod": "synchronized " in method["header"], "instructions": len(method["code"]),
                             "exceptionTable": method["handlers"], "monitors": monitors, "callsLeavingTheClass": calls, "backwardBranches": loops,
                             "lastIndex": previous.pc if previous else None}
    return rows


def attempt(jar, jdk, listing=None):
    """What the frozen route answers for the pool class in `jar`. `listing`: where to keep the disassembly."""
    data = runtime_jar.read_class(jar, OWNER.replace(".", "/"))
    if data is None:
        raise ValueError(f"{jar} holds no {OWNER}")
    record = {"schema": "one-idle-place-coverage/v1", "claim": "T1.12", "entry": f"{OWNER}#{ENTRY[0]}{ENTRY[1]}",
              "route": "examples/tools/targets/monitor_histories.py", "jarSha256": sha256(Path(jar).read_bytes()), "classSha256": sha256(data),
              "frozenFiles": {name: sha256((ROOT / name).read_bytes()) for name in FROZEN},
              "class": {"superClass": runtime_jar.super_class(data), "interfaces": list(runtime_jar.interfaces(data)),
                        "staticInitializer": ("<clinit>", "()V") in runtime_jar.methods(data)}}
    record["entryAdmission"] = {model: (lambda reason: {"admitted": reason is None, "reason": reason})(
        monitor_histories.receiver_problem(data, *ENTRY, model)) for model in ("counter", "synchronized-map")}
    with tempfile.TemporaryDirectory(prefix="one-idle-place-") as directory:
        file = Path(directory) / "GenericObjectPool.class"
        file.write_bytes(data)
        code, text = jvm_disassembly.methods(Path(jdk) / "bin/javap", file, jvm_options=("-XX:-UsePerfData",))
    if listing is not None:
        Path(listing).write_text(text)
        record["disassembly"] = {"file": Path(listing).name, "sha256": sha256(text.encode()), "lines": len(text.splitlines())}
    fields = sorted({i.member for i in code[ENTRY]["code"] if i.op in ("getfield", "putfield")})
    record["program"] = {"construction": {k: v for k, v in refusal(lambda: monitor_histories.CounterProgram(code, ENTRY) and None).items() if k != "value"},
                         "fieldsOfTheEntry": fields, "explorationPastAdmission": explored(code)}
    record["path"] = path_reading(code)
    first = record["entryAdmission"]["counter"]
    record["firstStop"] = None if first["admitted"] else {
        "class": "operation", "at": "entry admission, before any instruction", "owner": OWNER, "method": "".join(ENTRY), "reason": first["reason"]}
    return record


if __name__ == "__main__":
    jdk_home, archive, out = sys.argv[1:]
    Path(out).write_text(json.dumps(attempt(archive, jdk_home, Path(out).with_suffix(".javap.txt")), indent=1) + "\n")
