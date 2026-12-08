"""Where the frozen library stops on the original `SemaphoreBulkhead` when a cancel and a release contend for one request.

X4.6 asks for every sequentially consistent interleaving of `W1.cancel(false)` and the holder's `releasePermission()`
on the landed classes, with two requests queued behind one permit, and X4.7 asks the same route to tell the landed
drain from one that keeps the permit it reserved for a request that lost its grant. This file gives the original
classes of the fix to the routes of the frozen library that could carry those claims and keeps what each answers. It
supplies bindings only: the classes, the methods on each actor's path and their instruction boundaries. It adds no
transition rule, no summary of a JDK class and no stand-in for the semaphore, the queue or the future.

Kept, in this order:

1. `monitorRoute`: the admission of each actor's entry by `monitor_histories.receiver_problem`, for each receiver
   model that route has. It is the one frozen route that starts two workers at a method's entry.
2. `frameRoute`: the compiled-interval route (`frame_transfer.py`). Every instruction boundary of every method on
   the actors' paths is bound with the route's own `instruction`, and the route's own step function is asked to step
   it from a frame at that boundary. `steps` is its answer for each; `stepped` counts those it took.
3. `domainSteps`: the instructions that are the registered steps of the claims, by actor, in the order that actor
   first executes them (a method of the path that is called by name is taken at its first call; one reached through
   an interface call or a completion comes after): the holder's return of the permit, the drain's entry, its read of the queue, its reservation,
   its poll, the request's decision, the return of a reserved permit, the event, the completion, the drain's exit and
   its rethrow; the canceller's decision and completion; the expiry's decision and completion. Each has its method,
   bytecode index and member, the frame route's answer, and the registration's word for a refusal.
4. `firstStop`: for each actor the first registered step the route refuses, and `reservedPermitReturn`, the
   instruction X4.7's diagnostic class leaves out.

The exchange-entry and callback bindings, the field-order route and the permission-per-installation route are not
asked: the claims have no reference-array cell and no typed callback at an entry, they are registered under
sequential consistency, and the last route's model is one slot whose permission moves slot, local, spent, for which
this bulkhead would need a model written by hand.

Standard library and the frozen modules only. Loaded by path from the review job's adapter, or run by hand:

    python3 permit_handoff_coverage.py JDK_HOME BULKHEAD_JAR OUT.json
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
from targets import change_inventory, frame_transfer, monitor_histories, runtime_jar  # noqa: E402

SEMAPHORE = "io/github/resilience4j/bulkhead/internal/SemaphoreBulkhead"
PENDING = SEMAPHORE + "$PendingPermission"
ENTRIES = {"holder": (SEMAPHORE, "releasePermission", "()V"), "canceller": (PENDING, "cancel", "(Z)Z"),
           "expiry": (SEMAPHORE, "lambda$acquirePermissionAsync$3", None)}
# The methods each actor enters, in the order it first enters them. A name without a descriptor is the one method of
# that name.
PATHS = {"holder": ((SEMAPHORE, "releasePermission", "()V"), (SEMAPHORE, "grantPendingPermissions", "()V"), (PENDING, "tryGrant", "()Z"),
                    (SEMAPHORE, "publishBulkheadEvent", None), (SEMAPHORE, "lambda$grantPendingPermissions$7", None),
                    (SEMAPHORE, "lambda$acquirePermissionAsync$5", None)),
         "canceller": ((PENDING, "cancel", "(Z)Z"),),
         "expiry": ((SEMAPHORE, "lambda$acquirePermissionAsync$3", None), (PENDING, "tryExpire", "()Z"))}
FROZEN = ("examples/tools/targets/monitor_histories.py", "examples/tools/targets/frame_transfer.py",
          "examples/tools/targets/exchange_entry.py", "examples/tools/targets/callback_entry.py",
          "examples/tools/targets/field_order.py", "examples/tools/targets/memory_order.py",
          "examples/tools/targets/change_inventory.py", "examples/tools/targets/runtime_jar.py",
          "lib/python/proof_coverage.py", "lib/python/jvm_disassembly.py")
JUC = "java/util/concurrent/"
JDK = ("java/", "javax/", "jdk/", "sun/")
# The registered steps: (method it is in, owner of the member, member name) to the step's name and, where the
# registration has a word for the capability a refusal stands for beyond the unqualified JDK class, that word.
STEPS = {("releasePermission", JUC + "Semaphore", "release"): ("the holder's return of the permit to the semaphore", None),
         ("grantPendingPermissions", JUC + "atomic/AtomicInteger", "getAndIncrement"): ("entry to the drain, or its fold into a drain already running", "lock"),
         ("grantPendingPermissions", JUC + "ConcurrentLinkedQueue", "isEmpty"): ("the drain's read of the queue of requests", None),
         ("grantPendingPermissions", JUC + "Semaphore", "tryAcquire"): ("the drain's reservation of a permit", None),
         ("grantPendingPermissions", JUC + "ConcurrentLinkedQueue", "poll"): ("the drain's poll of the oldest request", None),
         ("tryGrant", JUC + "atomic/AtomicInteger", "compareAndSet"): ("the grant decision of the polled request", None),
         ("grantPendingPermissions", JUC + "Semaphore", "release"): ("the drain's return of a permit reserved for a request that lost its grant", None),
         ("grantPendingPermissions", PENDING, "complete"): ("completion of the granted future, which runs its dependents on the granting thread", "jdk-summary"),
         ("grantPendingPermissions", "java/lang/RuntimeException", "addSuppressed"): ("keeping a second listener failure", "exception"),
         ("grantPendingPermissions", JUC + "atomic/AtomicInteger", "addAndGet"): ("exit from the drain, or another round for a folded call", "lock"),
         ("publishBulkheadEvent", SEMAPHORE + "$BulkheadEventProcessor", "consumeEvent"): ("publication of the event to the listeners", "operation"),
         ("lambda$acquirePermissionAsync$5", JUC + "ScheduledFuture", "cancel"): ("cancellation of the settled request's timeout task", None),
         ("lambda$acquirePermissionAsync$5", JUC + "ConcurrentLinkedQueue", "remove"): ("removal of a failed request from the queue", None),
         ("cancel", JUC + "atomic/AtomicInteger", "compareAndSet"): ("the canceller's decision", None),
         ("cancel", JUC + "CompletableFuture", "cancel"): ("completion of the withdrawn future", None),
         ("tryExpire", JUC + "atomic/AtomicInteger", "compareAndSet"): ("the expiry's decision", None),
         ("lambda$acquirePermissionAsync$3", PENDING, "completeExceptionally"): ("completion of the expired future", "jdk-summary")}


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
    """What the frozen routes answer for the bulkhead's classes in `jar`. `listing`: where to keep the disassembly."""
    classes = {name: runtime_jar.read_class(jar, name) for name in (SEMAPHORE, PENDING)}
    for name, data in classes.items():
        if data is None or runtime_jar.this_class(data) != name:
            raise ValueError(f"{jar} holds no {name}")
    record = {"schema": "permit-handoff-coverage/v1", "claims": ["X4.6", "X4.7"], "class": SEMAPHORE.replace("/", "."),
              "entries": {actor: f"{owner.rsplit('/', 1)[1]}.{name}{descriptor or ''}" for actor, (owner, name, descriptor) in ENTRIES.items()},
              "jarSha256": sha256(Path(jar).read_bytes()), "classSha256": {name + ".class": sha256(data) for name, data in classes.items()},
              "frozenFiles": {name: sha256((ROOT / name).read_bytes()) for name in FROZEN},
              "classShape": {"superClass": runtime_jar.super_class(classes[SEMAPHORE]), "interfaces": list(runtime_jar.interfaces(classes[SEMAPHORE]))}}
    record["monitorRoute"] = {"route": "examples/tools/targets/monitor_histories.py", "entryAdmission": {
        actor: {model: (lambda reason: {"admitted": reason is None, "reason": reason})(monitor_histories.receiver_problem(classes[owner], name, descriptor, model))
                for model in ("counter", "synchronized-map")}
        for actor, (owner, name, descriptor) in ENTRIES.items() if descriptor}}

    listings, disassembled = [], {}
    with tempfile.TemporaryDirectory(prefix="permit-handoff-") as directory:
        for name, data in classes.items():
            file = Path(directory) / (name.rsplit("/", 1)[1] + ".class")
            file.write_bytes(data)
            disassembled[name] = jvm_disassembly.methods(Path(jdk) / "bin/javap", file, jvm_options=("-XX:-UsePerfData",))
            listings.append(disassembled[name][1])
    if listing is not None:
        text = "\n".join(listings)
        Path(listing).write_text(text)
        record["disassembly"] = {"file": Path(listing).name, "sha256": sha256(text.encode()), "lines": len(text.splitlines())}

    steps, domain, absent, bound = {}, {}, [], {}
    for actor, path in PATHS.items():
        for owner, name, descriptor in path:
            _, bodies, _ = runtime_jar._declarations(classes[owner], with_code=True)
            found = [key for key in bodies if key[0] == name and (descriptor is None or key[1] == descriptor) and bodies[key][1]]
            label = owner.rsplit("/", 1)[1] + "." + name
            if len(found) != 1:
                absent.append({"method": label, "declared": len(found)})
                continue
            method = found[0]
            names = {i.pc: (i.op, i.member or i.arg) for i in disassembled[owner][0][method]["code"]}
            steps[label + method[1]] = bound[(actor, owner, name)] = (method, reading(classes[owner], method, bodies[method][1], names))

    def walk(actor, owner, name, seen, out):
        """The registered steps of one method in the order its instructions stand, a method of the path it calls by
        name taken at its first call."""
        seen.add((owner, name))
        method, rows = bound[(actor, owner, name)]
        for row in rows:
            member = row["member"]
            if member is not None and (actor, member[0], member[1]) in bound and (member[0], member[1]) not in seen:
                walk(actor, member[0], member[1], seen, out)
            if row["instruction"] == "athrow" and name == "grantPendingPermissions" and row is [r for r in rows if r["instruction"] == "athrow"][-1]:
                step, word = "the drain's rethrow of a listener failure", "exception"
            elif member is not None and (name, member[0], member[1]) in STEPS:
                step, word = STEPS[(name, member[0], member[1])]
            else:
                continue
            refused = None if row["stepped"] else (word or ("jdk-summary" if member and member[0].startswith(JDK) else "operation"))
            out.append({"step": step, "owner": owner.replace("/", "."), "method": name + method[1], "bytecodeIndex": row["bytecodeIndex"],
                        "instruction": row["instruction"], "member": f"{member[0]}.{member[1]}:{member[2]}" if member else None,
                        "stepped": row["stepped"], "reason": row.get("reason"), "class": refused})

    for actor, path in PATHS.items():
        domain[actor], seen = [], set()
        for owner, name, _ in path:   # a method reached through an interface call or a completion comes after, in the path's order
            if (actor, owner, name) in bound and (owner, name) not in seen:
                walk(actor, owner, name, seen, domain[actor])
    steps = {label: rows for label, (_, rows) in steps.items()}
    record["frameRoute"] = {"route": "examples/tools/targets/frame_transfer.py", "methods": list(steps), "absent": absent, "steps": steps,
                            "instructions": {name: len(rows) for name, rows in steps.items()},
                            "stepped": {name: sum(r["stepped"] for r in rows) for name, rows in steps.items()},
                            "firstRefusedFromEntry": {actor: next(({k: r[k] for k in ("bytecodeIndex", "instruction", "operand", "reason")}
                                                                  for r in steps.get(f"{owner.rsplit('/', 1)[1]}.{name}{descriptor or '(L' + PENDING + ';)V'}", [])
                                                                  if not r["stepped"]), None)
                                                      for actor, (owner, name, descriptor) in ENTRIES.items()}}
    record["domainSteps"] = domain

    def first(actor, *wanted):
        row = next((r for r in domain[actor] if (not wanted or r["step"] in wanted) and not r["stepped"]), None)
        return None if row is None else {k: row[k] for k in ("class", "owner", "method", "bytecodeIndex", "instruction", "member", "step", "reason")}

    record["firstStop"] = {**{actor: first(actor) for actor in PATHS},
                           "reservedPermitReturn": first("holder", "the drain's return of a permit reserved for a request that lost its grant")}
    record["coverage"] = {"states": 0, "transitions": 0, "paths": 0, "witness": None}
    return record


if __name__ == "__main__":
    jdk_home, archive, out = sys.argv[1:]
    Path(out).write_text(json.dumps(attempt(archive, jdk_home, Path(out).with_suffix(".javap.txt")), indent=1) + "\n")
