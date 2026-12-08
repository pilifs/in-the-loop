"""Where the frozen library stops on the original `NamespacedHierarchicalStore.computeIfAbsent` whose creator asks again.

T6.8 asks for every sequentially consistent path of one actor's `computeIfAbsent(namespace, key, creator)` on an
empty store whose creator calls `computeIfAbsent` for the same key: on the landed classes the inner call throws
`PreconditionViolationException` before the actor waits on anything, and on the parent the actor waits on the task it
is itself running. This file gives the original classes of one pin to the routes of the frozen library that could
carry that claim and keeps what each answers. It supplies bindings only: the classes, the methods on the call's path
and their instruction boundaries. It adds no transition rule, no summary of a JDK class and no stand-in for the store.

Kept for a pin, in this order:

1. `monitorRoute`: the admission of the entry by `monitor_histories.receiver_problem`, for each receiver model that
   route has. It is the one frozen route that starts workers at a method's entry.
2. `frameRoute`: the compiled-interval route (`frame_transfer.py`). Every instruction boundary of every method on
   the path is bound with the route's own `instruction`, and the route's own step function is asked to step it from
   a frame at that boundary. `steps` is its answer for each; `stepped` counts those it took.
3. `domainSteps`: the instructions that are the registered steps of the claim, in the order the one actor first
   executes them: each read and update of the store's map, the start of the task, the creator call, the runner's
   store, read and comparison, the rejection, the wait for the task, the rethrow. Each has its method, bytecode
   index and member, the frame route's answer, and the registration's word for a refusal. The first of them is the
   claim's first stop.
4. `callbackRoute`: the answer of the frozen callback binding (`callback_entry.concrete_method`, the admission of
   the method that makes the guarded interface call) for the method that calls the creator.

The exchange-entry binding and the field-order route are not asked: the claim has no reference-array cell, and it is
registered under sequential consistency with one actor.

Standard library and the frozen modules only. Loaded by path from the review job's adapter, or run by hand:

    python3 pending_value_coverage.py JDK_HOME ENGINE_JAR OUT.json
"""
import hashlib
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[8]
for shared in ("examples/tools", "lib/python"):
    if str(ROOT / shared) not in sys.path:
        sys.path.insert(0, str(ROOT / shared))

import jvm_disassembly  # noqa: E402
from targets import callback_entry, change_inventory, frame_transfer, monitor_histories, runtime_jar  # noqa: E402

STORE = "org/junit/platform/engine/support/store/NamespacedHierarchicalStore"
SUPPLIER, STORED, OPTIONAL = STORE + "$DeferredSupplier", STORE + "$StoredValue", STORE + "$StoredValue$DeferredOptionalValue"
ENTRY = ("computeIfAbsent", "(Ljava/lang/Object;Ljava/lang/Object;Ljava/util/function/Function;)Ljava/lang/Object;")
# The methods one actor enters, in the order it first enters them, from the outer call to the inner call's guard or
# wait. A name without a descriptor is the one method of that name (a lambda's descriptor differs by pin).
PATH = ((STORE, "computeIfAbsent", ENTRY[1]), (STORE, "getStoredValue", None), (STORED, "isNonNullAndPresent", None),
        (STORED, "evaluateIfNotNull", None), (STORE, "lambda$computeIfAbsent$1", None), (OPTIONAL, "execute", None),
        (SUPPLIER, "run", None), (STORE, "lambda$computeIfAbsent$0", None), (OPTIONAL, "isPresent", None),
        (OPTIONAL, "evaluate", None), (SUPPLIER, "get", None), (SUPPLIER, "rejectSimpleDeadlock", None),
        (SUPPLIER, "lambda$rejectSimpleDeadlock$0", None), (SUPPLIER, "getOrThrow", None))
FROZEN = ("examples/tools/targets/monitor_histories.py", "examples/tools/targets/frame_transfer.py",
          "examples/tools/targets/exchange_entry.py", "examples/tools/targets/callback_entry.py",
          "examples/tools/targets/field_order.py", "examples/tools/targets/memory_order.py",
          "examples/tools/targets/change_inventory.py", "examples/tools/targets/runtime_jar.py",
          "lib/python/proof_coverage.py", "lib/python/jvm_disassembly.py")
MAP, TASK = "java/util/concurrent/ConcurrentMap", "java/util/concurrent/FutureTask"
JDK = ("java/", "javax/", "jdk/", "sun/")
# The registered steps: (owner suffix, member name) to the step's name and, where the registration has a word for
# the capability a refusal stands for beyond the unqualified JDK class, that word.
STEPS = {(MAP, "get"): ("read of the store's map for the key", None),
         (MAP, "compute"): ("update of the store's map that installs or keeps the pending value", None),
         (MAP, "computeIfPresent"): ("replacement of the completed value in the store's map", None),
         (TASK, "run"): ("run of the task by the thread that installed it", None),
         (TASK, "get"): ("wait for the task", "wait"),
         (TASK, "isDone"): ("read of the task's completion", None),
         ("java/util/function/Function", "apply"): ("call of the creator", "operation"),
         ("java/lang/Thread", "currentThread"): ("read of the current thread", None),
         ("org/junit/platform/commons/util/Preconditions", "condition"): ("rejection through Commons' precondition, which throws", "exception"),
         ("org/junit/platform/commons/util/ExceptionUtils", "throwAsUncheckedException"): ("rethrow of the creator's failure", "exception")}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def frame_answer(site):
    """What the frozen frame route answers when asked to step this one instruction from a frame standing at it.

    Both frames hold one reference on the operand stack, which is all the route's `astore_n` step asks for, so a
    refusal here is the route's own "unsupported frame transfer" or an operand condition of a step it does have.
    """
    probe = frame_transfer.Ref("probe")
    frame = frame_transfer.Frame(site.pc, (None,) * 8, (probe,))
    pair = frame_transfer.Pair((frame, frame), (None,))
    cell = frame_transfer.Cell(frame_transfer.Ref("handle"), frame_transfer.Ref("array"), 0)
    try:
        frame_transfer.successors(pair, ((site,), (site,)), cell, "fresh")
    except ValueError as error:
        return {"stepped": False, "reason": str(error)}
    return {"stepped": True}


def stop_class(member, word):
    """The registration's word for a refused instruction: its own word, an unqualified JDK class, or a bytecode with no step."""
    return word or ("jdk-summary" if member and member[0].startswith(JDK) else "operation")


def step_name(owner, method, op, member, last):
    """The registered step an instruction is, with the registration's word for it, or (None, None).

    `last`: no later instruction of the method names the same member.
    """
    if member is not None and (member[0], member[1]) in STEPS:
        # The supplier's two reads also name the current thread and the rethrow in their handler for an
        # interruption, which the claim's domain leaves out: those are not steps of the claim.
        if member[1] == "currentThread" and method not in ("run", "rejectSimpleDeadlock"):
            return None, None
        if member[1] == "throwAsUncheckedException" and not (method == "getOrThrow" and last):
            return None, None
        return STEPS[(member[0], member[1])]
    if member is not None and member[0] == SUPPLIER and member[1] == "runner":
        return ("read of the supplier's runner" if op == "getfield" else "store of the supplier's runner"), None
    if owner == SUPPLIER and method == "rejectSimpleDeadlock" and op == "if_acmpeq":
        return "comparison of the supplier's runner with the current thread", None
    return None, None


def reading(data, method, body, names):
    """Every instruction boundary of one method, bound by the frozen route and put to its step function."""
    rows = []
    for pc, _ in change_inventory.instructions(body):
        op, operand = names.get(pc, (None, None))
        try:
            site = frame_transfer.instruction(data, *method, pc)
        except ValueError as error:
            rows.append({"bytecodeIndex": pc, "instruction": op, "operand": operand, "member": None, "bound": False, "stepped": False, "reason": str(error)})
            continue
        rows.append({"bytecodeIndex": pc, "opcode": f"0x{site.opcode:02x}", "instruction": op, "operand": operand,
                     "member": list(site.member) if site.member else None, "bound": True, **frame_answer(site)})
    return rows


def attempt(jar, jdk, listing=None):
    """What the frozen routes answer for the store's classes in `jar`. `listing`: where to keep the disassembly."""
    classes = {name: runtime_jar.read_class(jar, name) for name in (STORE, SUPPLIER, STORED, OPTIONAL)}
    for name, data in classes.items():
        if data is None or runtime_jar.this_class(data) != name:
            raise ValueError(f"{jar} holds no {name}")
    record = {"schema": "pending-value-coverage/v1", "claims": ["T6.8"], "class": STORE.replace("/", "."), "entry": "".join(ENTRY),
              "jarSha256": sha256(Path(jar).read_bytes()), "classSha256": {name + ".class": sha256(data) for name, data in classes.items()},
              "frozenFiles": {name: sha256((ROOT / name).read_bytes()) for name in FROZEN},
              "classShape": {"superClass": runtime_jar.super_class(classes[STORE]), "interfaces": list(runtime_jar.interfaces(classes[STORE]))}}
    record["monitorRoute"] = {"route": "examples/tools/targets/monitor_histories.py", "entryAdmission": {
        model: (lambda reason: {"admitted": reason is None, "reason": reason})(monitor_histories.receiver_problem(classes[STORE], *ENTRY, model))
        for model in ("counter", "synchronized-map")}}

    listings, steps, domain, absent = [], {}, [], []
    with tempfile.TemporaryDirectory(prefix="pending-value-") as directory:
        disassembled = {}
        for name, data in classes.items():
            file = Path(directory) / (name.rsplit("/", 1)[1] + ".class")
            file.write_bytes(data)
            disassembled[name] = jvm_disassembly.methods(Path(jdk) / "bin/javap", file, jvm_options=("-XX:-UsePerfData",))
            listings.append(disassembled[name][1])
    if listing is not None:
        text = "\n".join(listings)
        Path(listing).write_text(text)
        record["disassembly"] = {"file": Path(listing).name, "sha256": sha256(text.encode()), "lines": len(text.splitlines())}
    for owner, name, descriptor in PATH:
        _, bodies, _ = runtime_jar._declarations(classes[owner], with_code=True)
        found = [key for key in bodies if key[0] == name and (descriptor is None or key[1] == descriptor) and bodies[key][1]]
        label = owner.rsplit("/", 1)[1] + "." + name
        if len(found) != 1:
            absent.append({"method": label, "declared": len(found)})
            continue
        method = found[0]
        names = {i.pc: (i.op, i.member or i.arg) for i in disassembled[owner][0][method]["code"]}
        rows = steps[label + method[1]] = reading(classes[owner], method, bodies[method][1], names)
        for position, row in enumerate(rows):
            last = not any(later["member"] == row["member"] for later in rows[position + 1:])
            step, word = step_name(owner, name, row["instruction"], tuple(row["member"]) if row["member"] else None, last)
            if step:
                member = row["member"]
                domain.append({"step": step, "owner": owner.replace("/", "."), "method": name + method[1], "bytecodeIndex": row["bytecodeIndex"],
                               "instruction": row["instruction"], "member": f"{member[0]}.{member[1]}:{member[2]}" if member else None,
                               "stepped": row["stepped"], "reason": row.get("reason"),
                               "class": None if row["stepped"] else stop_class(member, word)})
    record["frameRoute"] = {"route": "examples/tools/targets/frame_transfer.py", "methods": list(steps), "absent": absent, "steps": steps,
                            "instructions": {name: len(rows) for name, rows in steps.items()},
                            "stepped": {name: sum(r["stepped"] for r in rows) for name, rows in steps.items()},
                            "firstRefusedFromEntry": next(({k: r[k] for k in ("bytecodeIndex", "instruction", "operand", "reason")}
                                                           for r in steps["NamespacedHierarchicalStore." + "".join(ENTRY)] if not r["stepped"]), None)}
    record["domainSteps"] = domain

    _, bodies, _ = runtime_jar._declarations(classes[STORE], with_code=True)
    (around,) = [key for key in bodies if key[0] == "lambda$computeIfAbsent$0"]
    call = next(r for r in steps["NamespacedHierarchicalStore." + "".join(around)] if r["member"] and r["member"][1] == "apply")
    try:
        callback_entry.concrete_method(classes[STORE], *around)
        answer = {"admitted": True}
    except ValueError as error:
        answer = {"admitted": False, "reason": str(error)}
    record["callbackRoute"] = {"route": "examples/tools/targets/callback_entry.py", "caller": "".join(around),
                               "creatorCall": {"bytecodeIndex": call["bytecodeIndex"], "member": ".".join(call["member"][:2]) + ":" + call["member"][2]},
                               "callerAdmission": answer}

    def first(*wanted):
        row = next((r for r in domain if (not wanted or r["step"] in wanted) and not r["stepped"]), None)
        return None if row is None else {k: row[k] for k in ("class", "owner", "method", "bytecodeIndex", "instruction", "member", "step", "reason")}

    # The first registered step the actor executes is the outer call's read of the map: the entry calls
    # getStoredValue before its own map update. The wait and the rejection are the steps the claim is about; the
    # guard is the step the change adds.
    entry = steps["NamespacedHierarchicalStore." + "".join(ENTRY)]
    through = next(r for r in entry if r["member"] and r["member"][1] == "getStoredValue")
    before = next(r for r in entry if r["member"] and r["member"][0] == MAP)
    if through["bytecodeIndex"] >= before["bytecodeIndex"]:
        raise ValueError("the entry updates the store's map before it reads it: the first registered step is another one")
    record["firstStop"] = {"first": {**first("read of the store's map for the key"), "reachedThrough": {
                               "method": "".join(ENTRY), "bytecodeIndex": through["bytecodeIndex"], "instruction": through["instruction"]}},
                           "taskWait": first("wait for the task"),
                           "rejection": first("rejection through Commons' precondition, which throws"),
                           "guard": first("read of the supplier's runner", "comparison of the supplier's runner with the current thread")}
    record["coverage"] = {"states": 0, "transitions": 0, "paths": 0, "witness": None}
    return record


if __name__ == "__main__":
    jdk_home, archive, out = sys.argv[1:]
    Path(out).write_text(json.dumps(attempt(archive, jdk_home, Path(out).with_suffix(".javap.txt")), indent=1) + "\n")
