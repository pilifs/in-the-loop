"""Where the frozen library stops on the original `RangeEntryCacheManagerImpl.triggerEvictionWhenNeeded()`.

T2.9 asks for every sequentially consistent schedule of two already-running callers of the trigger on one manager
above its threshold: one shared pending future and one admitted job on the landed class for every schedule, and a
two-job schedule on the parent. T2.10 asks for the same ownership rule over any number of eviction epochs. This file
gives the original class of one pin to the routes of the frozen library that could carry either claim and keeps
what each answers. It supplies bindings only: the class, the methods, the field that holds the marker and
instruction boundaries. It adds no transition rule, no summary of a JDK class and no stand-in for the manager.

Kept for a pin, in this order:

1. `monitorRoute`: the admission of the entry by `monitor_histories.receiver_problem`, for each receiver model that
   route has. It is the one frozen route that starts two workers at a method's entry.
2. `frameRoute`: the compiled-interval route (`frame_transfer.py`), the one frozen route with an installing
   compare-and-set on a shared reference. Every instruction boundary of the methods a trigger and its queued work run
   through is bound with the route's own `instruction`, and the route's own step function is asked to step it from a
   frame at that boundary. `steps` is its answer for each; `stepped` counts those it took.
3. `domainSteps`: the instructions that are the registered steps of the two claims (the size read, the marker
   read, the conditional update, the submission, the completion, the clearing, the return), each by class, method,
   bytecode index and member, with the frame route's answer. The first of them in the order a trigger executes is the
   first stop of T2.9; the installation is the first stop of T2.10.
4. `publicEntry`: the answer of the frozen public-entry binding (`exchange_entry.bind`) for this entry.

Standard library and the frozen modules only. Loaded by path from the review job's adapter, or run by hand:

    python3 shared_eviction_coverage.py JDK_HOME JAR OUT.json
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
from targets import change_inventory, exchange_entry, frame_transfer, monitor_histories, runtime_jar  # noqa: E402

OWNER = "org.apache.bookkeeper.mledger.impl.cache.RangeEntryCacheManagerImpl"
INTERNAL = OWNER.replace(".", "/")
ENTRY = ("triggerEvictionWhenNeeded", "()Ljava/util/Optional;")
SUBMIT = ("triggerEvictionToMakeSpace", "(Ljava/util/concurrent/CompletableFuture;)V")
MARKER = "evictionInProgress"
FROZEN = ("examples/tools/targets/monitor_histories.py", "examples/tools/targets/frame_transfer.py",
          "examples/tools/targets/exchange_entry.py", "examples/tools/targets/callback_entry.py",
          "examples/tools/targets/change_inventory.py", "examples/tools/targets/runtime_jar.py",
          "lib/python/proof_coverage.py", "lib/python/slot_permission.py", "lib/python/slot_refinement.py",
          "lib/python/jvm_disassembly.py")
ATOMIC = "java/util/concurrent/atomic/AtomicReference"
# The registered steps of T2.9 and T2.10, each recognised by the member its instruction names.
DOMAIN = (("size read", ("java/util/concurrent/atomic/AtomicLong", "get")),
          ("marker read", (ATOMIC, "get")),
          ("conditional update", (ATOMIC, "updateAndGet")),
          ("conditional update", (ATOMIC, "compareAndSet")),
          ("submission", ("java/util/concurrent/ScheduledExecutorService", "execute")),
          ("submission", ("java/util/concurrent/Executor", "execute")),
          ("completion", ("java/util/concurrent/CompletableFuture", "complete")),
          ("clearing", (ATOMIC, "set")),
          ("return", ("java/util/Optional", "of")))
JDK = ("java/", "javax/", "jdk/", "sun/")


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


def stop_class(member):
    """The registration's word for a refused instruction: an unqualified JDK class, or a bytecode with no step."""
    return "jdk-summary" if member and member[0].startswith(JDK) else "operation"


def reading(data, bodies, method):
    """Every instruction boundary of one method, bound by the frozen route and put to its step function."""
    rows = []
    for pc, _ in change_inventory.instructions(bodies[method][1]):
        site = frame_transfer.instruction(data, *method, pc)
        answer = frame_answer(site)
        rows.append({"bytecodeIndex": pc, "opcode": f"0x{site.opcode:02x}", "member": list(site.member) if site.member else None, **answer})
    return rows


def attempt(jar, jdk, listing=None):
    """What the frozen routes answer for the manager class in `jar`. `listing`: where to keep the disassembly."""
    data = runtime_jar.read_class(jar, INTERNAL)
    if data is None:
        raise ValueError(f"{jar} holds no {OWNER}")
    record = {"schema": "shared-eviction-coverage/v1", "claims": ["T2.9", "T2.10"], "entry": f"{OWNER}#{ENTRY[0]}{ENTRY[1]}",
              "jarSha256": sha256(Path(jar).read_bytes()), "classSha256": sha256(data),
              "frozenFiles": {name: sha256((ROOT / name).read_bytes()) for name in FROZEN},
              "class": {"superClass": runtime_jar.super_class(data), "interfaces": list(runtime_jar.interfaces(data))}}
    with tempfile.TemporaryDirectory(prefix="shared-eviction-") as directory:
        file = Path(directory) / "RangeEntryCacheManagerImpl.class"
        file.write_bytes(data)
        code, text = jvm_disassembly.methods(Path(jdk) / "bin/javap", file, jvm_options=("-XX:-UsePerfData",))
    if listing is not None:
        Path(listing).write_text(text)
        record["disassembly"] = {"file": Path(listing).name, "sha256": sha256(text.encode()), "lines": len(text.splitlines())}
    names = {i.pc: (i.op, i.member or i.arg) for i in code[ENTRY]["code"]}

    record["monitorRoute"] = {"route": "examples/tools/targets/monitor_histories.py", "entryAdmission": {
        model: (lambda reason: {"admitted": reason is None, "reason": reason})(monitor_histories.receiver_problem(data, *ENTRY, model))
        for model in ("counter", "synchronized-map")}}

    _, bodies, _ = runtime_jar._declarations(data, with_code=True)
    worker = sorted(key for key in bodies if key[0].startswith("lambda$" + SUBMIT[0]))
    path = [ENTRY, SUBMIT, *worker]
    steps = {"".join(method): reading(data, bodies, method) for method in path}
    entry = steps["".join(ENTRY)]
    for row in entry:
        row["instruction"], row["operand"] = names.get(row["bytecodeIndex"], (None, None))
    record["frameRoute"] = {"route": "examples/tools/targets/frame_transfer.py", "methods": ["".join(m) for m in path], "steps": steps,
                            "instructions": {name: len(rows) for name, rows in steps.items()},
                            "stepped": {name: sum(r["stepped"] for r in rows) for name, rows in steps.items()},
                            "firstRefusedFromEntry": next(({k: r[k] for k in ("bytecodeIndex", "instruction", "operand", "reason")}
                                                           for r in entry if not r["stepped"]), None)}

    domain = []
    for method in path:
        for row in steps["".join(method)]:
            member = row["member"]
            for step, (owner, name) in DOMAIN:
                if member and (member[0], member[1]) == (owner, name):
                    domain.append({"step": step, "method": "".join(method), "bytecodeIndex": row["bytecodeIndex"],
                                   "member": f"{member[0]}.{member[1]}:{member[2]}", "stepped": row["stepped"], "reason": row.get("reason"),
                                   "class": None if row["stepped"] else stop_class(member)})
    record["domainSteps"] = domain

    try:
        exchange_entry.bind(data, owner=INTERNAL, method=ENTRY[0], descriptor=ENTRY[1], handle=MARKER, array=MARKER, index=MARKER,
                            returned="Ljava/util/concurrent/CompletableFuture;")
        record["publicEntry"] = {"route": "examples/tools/targets/exchange_entry.py", "admitted": True}
    except ValueError as error:
        record["publicEntry"] = {"route": "examples/tools/targets/exchange_entry.py", "admitted": False, "reason": str(error),
                                 "supplied": {"handle": MARKER, "array": MARKER, "index": MARKER}}

    def first(*wanted):
        row = next((r for r in domain if r["step"] in wanted and r["method"] == "".join(ENTRY) and not r["stepped"]), None)
        return None if row is None else {"class": row["class"], "owner": OWNER, "method": row["method"], "bytecodeIndex": row["bytecodeIndex"],
                                         "member": row["member"], "step": row["step"], "reason": row["reason"]}

    # T2.9 holds the size fixed above the threshold, so its first registered step is the marker read. T2.10's
    # per-installation rule starts at the installation.
    record["firstStop"] = {"T2.9": first("marker read"), "T2.10": first("conditional update")}
    record["coverage"] = {"states": 0, "transitions": 0, "schedules": 0, "witness": None}
    return record


if __name__ == "__main__":
    jdk_home, archive, out = sys.argv[1:]
    Path(out).write_text(json.dumps(attempt(archive, jdk_home, Path(out).with_suffix(".javap.txt")), indent=1) + "\n")
