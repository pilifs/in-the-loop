"""Where the frozen library stops on the original `StripedLockFreePool.releasePooled` and `acquirePooled`.

T5.7 asks for every sequentially consistent schedule of one release and one acquire on a one-stripe pool that
already holds a recycler: on the landed class the acquired recycler and the chain left reachable hold both
recyclers once each on every schedule, and on the parent a schedule strands the older one. T5.8 asks the same of
the Java 21 class under `META-INF/versions/21`. T5.9 asks whether the landed order (the plain store to `Node.next`,
then the publishing compare-and-set) is a safe publication under the Java memory model. This file gives the
original class of one pin and one binding to the routes of the frozen library that could carry those claims and
keeps what each answers. It supplies bindings only: the class, the two methods, the fields and instruction
boundaries. It adds no transition rule, no summary of a JDK class and no stand-in for the pool.

Kept for a pin and a binding, in this order:

1. `monitorRoute`: the admission of each entry by `monitor_histories.receiver_problem`, for each receiver model
   that route has. It is the one frozen route that starts two workers at a method's entry.
2. `frameRoute`: the compiled-interval route (`frame_transfer.py`), the one frozen route with a compare-and-set on
   a shared reference cell. Every instruction boundary of the two methods is bound with the route's own
   `instruction`, and the route's own step function is asked to step it from a frame at that boundary. `steps` is
   its answer for each; `stepped` counts those it took.
3. `domainSteps`: the instructions that are the registered steps of the claims (the stripe selection, each head
   read, the link read, each compare-and-set, each link store, the level read and store, each return), by method,
   bytecode index and member, with the frame route's answer. The first of them a release executes is the first
   stop of the release actor, and the first an acquire executes that of the acquire actor.
4. `publicEntry`: the answer of the frozen public-entry binding (`exchange_entry.bind`) for the acquire.
5. `memoryModelRoute`: the answer of the frozen read-source route (`field_order.actors_from_class`) for the two
   entries on this class, which is the route T5.9 would go by.

Standard library and the frozen modules only. Loaded by path from the review job's adapter, or run by hand:

    python3 published_link_coverage.py JDK_HOME JAR ordinary|v3 OUT.json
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
from targets import change_inventory, exchange_entry, field_order, frame_transfer, monitor_histories, runtime_jar  # noqa: E402

POOL = "HybridJacksonPool$StripedLockFreePool"
BINDINGS = {  # the class as the JVM names it, where the archive keeps it, and the recycler type of its two entries
    "ordinary": ("io/vertx/core/json/jackson/" + POOL, "", "Lcom/fasterxml/jackson/core/util/BufferRecycler;"),
    "v3": ("io/vertx/core/json/jackson/v3/" + POOL, "META-INF/versions/21/", "Ltools/jackson/core/util/BufferRecycler;")}
FROZEN = ("examples/tools/targets/monitor_histories.py", "examples/tools/targets/frame_transfer.py",
          "examples/tools/targets/exchange_entry.py", "examples/tools/targets/callback_entry.py",
          "examples/tools/targets/field_order.py", "examples/tools/targets/memory_order.py",
          "examples/tools/targets/change_inventory.py", "examples/tools/targets/runtime_jar.py",
          "lib/python/proof_coverage.py", "lib/python/jvm_disassembly.py")
ARRAY = "java/util/concurrent/atomic/AtomicReferenceArray"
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


def refusal(call):
    """What a frozen function answers: admitted, or the reason it gave for refusing."""
    try:
        call()
        return {"admitted": True}
    except ValueError as error:
        return {"admitted": False, "reason": str(error)}


def stop_class(member):
    """The registration's word for a refused instruction: an unqualified JDK class, or a bytecode with no step."""
    return "jdk-summary" if member and member[0].startswith(JDK) else "operation"


def step_name(method, op, member, seen):
    """The registered step an instruction is, or None: recognised by its opcode and the member it names."""
    if member is None:
        return {"areturn": "return of the acquired recycler", "return": "return of the release"}.get(op)
    owner, name = member[0], member[1]
    if (owner, name) == (ARRAY, "get"):
        seen["reads"] = seen.get("reads", 0) + 1
        return "head read" if seen["reads"] == 1 else "head read again after a failed compare-and-set"
    if (owner, name) == (ARRAY, "compareAndSet"):
        return "publishing compare-and-set" if method == "releasePooled" else "removing compare-and-set"
    if name == "index" and owner.endswith("XorShiftThreadProbe"):
        return "stripe selection"
    if owner.endswith("$Node") and name == "next":
        if op == "getfield":
            return "plain read of the head's link"
        return "plain store of the new head's link" if method == "releasePooled" else "plain clearing of the removed head's link"
    if owner.endswith("$Node") and name == "level":
        return "plain read of the old head's level" if op == "getfield" else "plain store of the new head's level"
    if owner.endswith("$Node") and name == "value":
        return "read of the removed head's recycler"
    if name == "slot":
        return None
    return None


def reading(data, bodies, method, names):
    """Every instruction boundary of one method, bound by the frozen route and put to its step function."""
    rows = []
    for pc, _ in change_inventory.instructions(bodies[method][1]):
        site = frame_transfer.instruction(data, *method, pc)
        op, operand = names.get(pc, (None, None))
        rows.append({"bytecodeIndex": pc, "opcode": f"0x{site.opcode:02x}", "instruction": op, "operand": operand,
                     "member": list(site.member) if site.member else None, **frame_answer(site)})
    return rows


def attempt(jar, jdk, binding, listing=None):
    """What the frozen routes answer for one binding's pool class in `jar`. `listing`: where to keep the disassembly."""
    internal, prefix, recycler = BINDINGS[binding]
    release, acquire = ("releasePooled", f"({recycler})V"), ("acquirePooled", f"(){recycler}")
    data = runtime_jar.read_class(jar, prefix + internal)
    node = runtime_jar.read_class(jar, prefix + internal + "$Node")
    if data is None or node is None:
        raise ValueError(f"{jar} holds no {prefix}{internal} with its Node")
    if runtime_jar.this_class(data) != internal:
        raise ValueError(f"the entry {prefix}{internal} holds the class {runtime_jar.this_class(data)}")
    record = {"schema": "published-link-coverage/v1", "binding": binding, "claims": ["T5.7", "T5.9"] if binding == "ordinary" else ["T5.8"],
              "class": internal.replace("/", "."), "archiveEntry": prefix + internal + ".class",
              "entries": {"release": "".join(release), "acquire": "".join(acquire)},
              "jarSha256": sha256(Path(jar).read_bytes()), "classSha256": sha256(data), "nodeClassSha256": sha256(node),
              "frozenFiles": {name: sha256((ROOT / name).read_bytes()) for name in FROZEN},
              "classShape": {"superClass": runtime_jar.super_class(data), "interfaces": list(runtime_jar.interfaces(data))}}
    with tempfile.TemporaryDirectory(prefix="published-link-") as directory:
        file = Path(directory) / "StripedLockFreePool.class"
        file.write_bytes(data)
        code, text = jvm_disassembly.methods(Path(jdk) / "bin/javap", file, jvm_options=("-XX:-UsePerfData",))
    if listing is not None:
        Path(listing).write_text(text)
        record["disassembly"] = {"file": Path(listing).name, "sha256": sha256(text.encode()), "lines": len(text.splitlines())}

    record["monitorRoute"] = {"route": "examples/tools/targets/monitor_histories.py", "entryAdmission": {
        "".join(entry): {model: (lambda reason: {"admitted": reason is None, "reason": reason})(monitor_histories.receiver_problem(data, *entry, model))
                         for model in ("counter", "synchronized-map")} for entry in (release, acquire)}}

    _, bodies, _ = runtime_jar._declarations(data, with_code=True)
    steps, domain = {}, []
    for entry in (release, acquire):
        names = {i.pc: (i.op, i.member or i.arg) for i in code[entry]["code"]}
        rows = steps["".join(entry)] = reading(data, bodies, entry, names)
        seen = {}
        for row in rows:
            step = step_name(entry[0], row["instruction"], row["member"], seen)
            if step:
                member = row["member"]
                domain.append({"step": step, "method": "".join(entry), "bytecodeIndex": row["bytecodeIndex"], "instruction": row["instruction"],
                               "member": f"{member[0]}.{member[1]}:{member[2]}" if member else None, "stepped": row["stepped"],
                               "reason": row.get("reason"), "class": None if row["stepped"] else stop_class(member)})
    record["frameRoute"] = {"route": "examples/tools/targets/frame_transfer.py", "methods": list(steps), "steps": steps,
                            "instructions": {name: len(rows) for name, rows in steps.items()},
                            "stepped": {name: sum(r["stepped"] for r in rows) for name, rows in steps.items()},
                            "firstRefusedFromEntry": {name: next(({k: r[k] for k in ("bytecodeIndex", "instruction", "operand", "reason")}
                                                                  for r in rows if not r["stepped"]), None) for name, rows in steps.items()}}
    record["domainSteps"] = domain

    try:
        exchange_entry.bind(data, owner=internal, method=acquire[0], descriptor=acquire[1], handle="topStacks", array="topStacks",
                            index="stripesCount", returned=recycler)
        record["publicEntry"] = {"route": "examples/tools/targets/exchange_entry.py", "admitted": True}
    except ValueError as error:
        record["publicEntry"] = {"route": "examples/tools/targets/exchange_entry.py", "admitted": False, "reason": str(error),
                                 "supplied": {"handle": "topStacks", "array": "topStacks", "index": "stripesCount"}}
    record["memoryModelRoute"] = {"route": "examples/tools/targets/field_order.py", "entries": ["".join(release), "".join(acquire)],
                                  **refusal(lambda: field_order.actors_from_class(data, internal, ("".join(release), "".join(acquire))))}

    def first(method, *wanted):
        row = next((r for r in domain if r["method"] == "".join(method) and (not wanted or r["step"] in wanted) and not r["stepped"]), None)
        return None if row is None else {"class": row["class"], "owner": internal.replace("/", "."), "method": row["method"],
                                         "bytecodeIndex": row["bytecodeIndex"], "instruction": row["instruction"], "member": row["member"],
                                         "step": row["step"], "reason": row["reason"]}

    # The release is the actor the change is in: its first registered step is the head read. The link store is the
    # step the change moves, and the step the memory-model claim is about.
    record["firstStop"] = {"release": first(release), "acquire": first(acquire),
                           "linkStore": first(release, "plain store of the new head's link"),
                           "linkRead": first(acquire, "plain read of the head's link")}
    record["coverage"] = {"states": 0, "transitions": 0, "schedules": 0, "witness": None}
    return record


if __name__ == "__main__":
    jdk_home, archive, which, out = sys.argv[1:]
    Path(out).write_text(json.dumps(attempt(archive, jdk_home, which, Path(out).with_suffix(".javap.txt")), indent=1) + "\n")
